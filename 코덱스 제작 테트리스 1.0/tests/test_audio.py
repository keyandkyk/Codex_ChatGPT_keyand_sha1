"""Audio assets and playback lifecycle; never require a speaker or sound server."""

from array import array
import hashlib
import math
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import wave

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication
from PySide6.QtMultimedia import QMediaPlayer

from sound_manager import ASSET_DIRECTORY, EFFECT_NAMES, SoundManager
from tetris_engine import GameState
from tools.generate_audio import generate


class AudioAssetTests(unittest.TestCase):
    def read_asset(self, name):
        with wave.open(str(ASSET_DIRECTORY / f"{name}.wav")) as source:
            self.assertEqual((source.getnchannels(), source.getsampwidth(), source.getframerate()),
                             (1, 2, 22050))
            self.assertGreater(source.getnframes(), 0)
            samples = array("h", source.readframes(source.getnframes()))
        self.assertGreater(max(abs(value) for value in samples), 0)
        self.assertLess(max(abs(value) for value in samples), 32767)
        return samples

    def test_all_assets_are_valid_non_silent_pcm_and_distinct(self):
        hashes = []
        for name in ("bgm", *EFFECT_NAMES):
            with self.subTest(name=name):
                samples = self.read_asset(name)
                hashes.append(hashlib.sha256(samples.tobytes()).hexdigest())
        self.assertEqual(len(set(hashes)), len(hashes))

    def test_soft_drop_is_quieter_than_hard_drop(self):
        def rms(samples):
            return math.sqrt(sum(value * value for value in samples) / len(samples))
        self.assertLess(rms(self.read_asset("soft_drop")) * 2, rms(self.read_asset("hard_drop")))

    def test_music_has_click_free_loop_boundaries(self):
        samples = self.read_asset("bgm")
        self.assertEqual(samples[0], 0)
        self.assertEqual(samples[-1], 0)
        self.assertAlmostEqual(len(samples) / 22050, 32, places=3)
        # The new full phrase retains headroom without relying on WAV clipping.
        self.assertLess(max(abs(value) for value in samples), int(0.8 * 32767))

    def test_generator_reproduces_committed_assets(self):
        with tempfile.TemporaryDirectory() as directory:
            generate(Path(directory))
            for name in ("bgm", *EFFECT_NAMES):
                with self.subTest(name=name):
                    self.assertEqual((Path(directory) / f"{name}.wav").read_bytes(),
                                     (ASSET_DIRECTORY / f"{name}.wav").read_bytes())


class SoundManagerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.devices = patch("sound_manager.QMediaDevices").start()
        self.devices.defaultAudioOutput.return_value.isNull.return_value = False
        self.player_type = patch("sound_manager.QMediaPlayer").start()
        self.player_type.Loops = QMediaPlayer.Loops
        self.player_type.PlaybackState = QMediaPlayer.PlaybackState
        self.player_type.Error = QMediaPlayer.Error
        patch("sound_manager.QAudioOutput").start()
        self.effect_type = patch("sound_manager.QSoundEffect", side_effect=lambda *_: MagicMock()).start()
        self.player = self.player_type.return_value
        self.playback = QMediaPlayer.PlaybackState.StoppedState
        self.player.playbackState.side_effect = lambda: self.playback
        self.player.play.side_effect = lambda: setattr(self, "playback", QMediaPlayer.PlaybackState.PlayingState)
        self.player.pause.side_effect = lambda: setattr(self, "playback", QMediaPlayer.PlaybackState.PausedState)
        self.player.stop.side_effect = lambda: setattr(self, "playback", QMediaPlayer.PlaybackState.StoppedState)
        self.manager = SoundManager()

    def tearDown(self):
        self.manager.close()
        patch.stopall()

    def test_music_starts_once_and_pause_resumes_without_reloading(self):
        self.manager.set_state(GameState.RUNNING)
        for _ in range(20):
            self.manager.set_state(GameState.RUNNING)
        self.assertEqual(self.player.play.call_count, 1)
        self.manager.set_state(GameState.PAUSED)
        self.player.pause.assert_called_once()
        self.manager.set_state(GameState.RUNNING)
        self.assertEqual(self.player.play.call_count, 2)
        self.player.setSource.assert_called_once()
        self.assertEqual(self.player.stop.call_count, 0)

    def test_all_effects_are_routed_and_suppressed_outside_game(self):
        self.manager.play("hard_drop")
        self.manager._effects["hard_drop"].play.assert_not_called()
        self.manager.set_state(GameState.RUNNING)
        for name in EFFECT_NAMES:
            self.manager.play(name)
            self.manager._effects[name].play.assert_called_once()
        self.manager.set_state(GameState.PAUSED)
        self.manager.play("hard_drop")
        self.assertEqual(self.manager._effects["hard_drop"].play.call_count, 1)
        self.manager.play("unknown")  # Unknown/optional events are harmless.

    def test_mute_and_independent_toggles(self):
        self.manager.set_state(GameState.RUNNING)
        self.manager.set_muted(True)
        self.assertEqual(self.playback, QMediaPlayer.PlaybackState.PausedState)
        self.manager.play("clear_4")
        self.manager._effects["clear_4"].play.assert_not_called()
        self.manager.set_muted(False)
        self.assertEqual(self.playback, QMediaPlayer.PlaybackState.PlayingState)
        self.manager.set_music_enabled(False)
        self.assertEqual(self.playback, QMediaPlayer.PlaybackState.PausedState)
        self.manager.play("clear_4")
        self.manager._effects["clear_4"].play.assert_called_once()
        self.manager.set_effects_enabled(False)
        self.manager.play("clear_4")
        self.assertEqual(self.manager._effects["clear_4"].play.call_count, 1)
        self.manager.set_music_enabled(True)
        self.assertEqual(self.playback, QMediaPlayer.PlaybackState.PlayingState)

    def test_stop_game_over_and_close_end_music(self):
        for state in (GameState.STOPPED, GameState.GAME_OVER):
            self.manager.set_state(GameState.RUNNING)
            self.manager.set_state(state)
            self.assertEqual(self.playback, QMediaPlayer.PlaybackState.StoppedState)
        self.manager.set_state(GameState.RUNNING)
        self.manager.close()
        self.assertEqual(self.playback, QMediaPlayer.PlaybackState.StoppedState)
        self.manager.set_state(GameState.RUNNING)
        self.assertEqual(self.playback, QMediaPlayer.PlaybackState.StoppedState)

    def test_rapid_soft_drop_does_not_accumulate_voices(self):
        self.manager.set_state(GameState.RUNNING)
        with patch("sound_manager.time.monotonic", side_effect=[1, 1.01, 1.06]):
            for _ in range(3):
                self.manager.play("soft_drop")
        self.assertEqual(self.manager._effects["soft_drop"].play.call_count, 2)
        self.assertEqual(self.effect_type.call_count, len(EFFECT_NAMES))

    def test_no_audio_device_has_silent_fallback(self):
        self.devices.defaultAudioOutput.return_value.isNull.return_value = True
        self.player_type.reset_mock()
        silent = SoundManager()
        self.assertFalse(silent.audio_available)
        self.assertTrue(silent.error_message)
        silent.set_state(GameState.RUNNING)
        silent.play("hard_drop")
        silent.set_muted(True)
        silent.close()
        self.player_type.assert_not_called()

    def test_missing_assets_do_not_prevent_gameplay(self):
        with tempfile.TemporaryDirectory() as directory:
            with patch("sound_manager.ASSET_DIRECTORY", Path(directory)):
                silent = SoundManager()
                self.assertTrue(silent.error_message)
                silent.set_state(GameState.RUNNING)
                silent.play("clear_4")
                silent.close()


if __name__ == "__main__":
    unittest.main()
