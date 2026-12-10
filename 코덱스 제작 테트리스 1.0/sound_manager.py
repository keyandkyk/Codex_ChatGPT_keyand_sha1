"""Local GPL-3.0 synthesized arrangement/effects with a silent no-device fallback.

SPDX-License-Identifier: GPL-3.0-only
"""

from __future__ import annotations

from pathlib import Path
import time

from PySide6.QtCore import QObject, QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaDevices, QMediaPlayer, QSoundEffect

from tetris_engine import GameState

ASSET_DIRECTORY = Path(__file__).resolve().parent / "assets" / "audio"
EFFECT_NAMES = ("soft_drop", "hard_drop", "clear_1", "clear_2", "clear_3", "clear_4", "hold")


class SoundManager(QObject):
    """One music player and one voice per effect; no downloads or audio threads.

    Missing devices/assets affect sound only. The game can keep running silently.
    QtMultimedia is supplied by the existing PySide6 dependency.
    """

    def __init__(self, parent: QObject | None = None):
        super().__init__(parent)
        self.music_enabled = True
        self.effects_enabled = True
        self.muted = False
        self.audio_available = not QMediaDevices.defaultAudioOutput().isNull()
        self.error_message = "" if self.audio_available else "오디오 출력 장치 없음 · 무음 모드"
        self._state = GameState.IDLE
        self._closed = False
        self._last_soft_drop = float("-inf")
        self._player: QMediaPlayer | None = None
        self._output: QAudioOutput | None = None
        self._effects: dict[str, QSoundEffect] = {}
        if not self.audio_available:
            return

        music_path = ASSET_DIRECTORY / "bgm.wav"
        if music_path.is_file():
            self._output = QAudioOutput(self)
            self._output.setVolume(0.55)
            self._player = QMediaPlayer(self)
            self._player.setAudioOutput(self._output)
            self._player.setLoops(QMediaPlayer.Loops.Infinite)
            self._player.errorOccurred.connect(self._music_error)
            self._player.setSource(QUrl.fromLocalFile(str(music_path)))
        else:
            self.error_message = "배경음악 파일을 찾을 수 없습니다"

        for name in EFFECT_NAMES:
            path = ASSET_DIRECTORY / f"{name}.wav"
            if not path.is_file():
                self.error_message = "일부 사운드 파일을 찾을 수 없습니다"
                continue
            effect = QSoundEffect(self)
            effect.setLoopCount(1)
            effect.setVolume(0.55 if name == "soft_drop" else 0.75)
            effect.setSource(QUrl.fromLocalFile(str(path)))
            self._effects[name] = effect

    def _music_error(self, error, message: str = "") -> None:
        if error != QMediaPlayer.Error.NoError:
            self.error_message = f"배경음악 재생 불가: {message}" if message else "배경음악 재생 불가"

    def _sync_music(self) -> None:
        if self._player is None:
            return
        playing = self._player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
        should_play = (not self._closed and self._state is GameState.RUNNING
                       and self.music_enabled and not self.muted)
        if should_play:
            if not playing:
                self._player.play()
        elif self._closed or self._state in (GameState.IDLE, GameState.STOPPED, GameState.GAME_OVER):
            self._player.stop()
        elif playing:
            # Pause and mute keep the current music position for a smooth resume.
            self._player.pause()

    def _stop_effects(self) -> None:
        for effect in self._effects.values():
            effect.stop()

    def set_state(self, state: GameState) -> None:
        if self._closed or state is self._state:
            return
        self._state = state
        if state is not GameState.RUNNING:
            self._stop_effects()
        self._sync_music()

    def play(self, name: str) -> None:
        if (self._closed or self._state is not GameState.RUNNING
                or not self.effects_enabled or self.muted):
            return
        effect = self._effects.get(name)
        if effect is None:
            return
        if name == "soft_drop":
            now = time.monotonic()
            if now - self._last_soft_drop < 0.04:
                return
            self._last_soft_drop = now
        # Repeated calls restart this single voice instead of accumulating players.
        if effect.isPlaying():
            effect.stop()
        effect.play()

    def set_music_enabled(self, enabled: bool) -> None:
        enabled = bool(enabled)
        if enabled != self.music_enabled:
            self.music_enabled = enabled
            self._sync_music()

    def set_effects_enabled(self, enabled: bool) -> None:
        self.effects_enabled = bool(enabled)
        if not self.effects_enabled:
            self._stop_effects()

    def set_muted(self, muted: bool) -> None:
        muted = bool(muted)
        if muted != self.muted:
            self.muted = muted
            if muted:
                self._stop_effects()
            self._sync_music()

    def close(self) -> None:
        self._closed = True
        self._stop_effects()
        self._sync_music()
