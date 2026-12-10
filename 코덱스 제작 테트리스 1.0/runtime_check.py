"""Noninteractive checks for a source checkout or a frozen release executable.

Run through ``main.py --smoke-test REPORT_PATH``. The JSON report, rather than
stdout, also works with PyInstaller's Windows windowed bootloader. This checks
rendering and bundled files; it cannot verify what a person hears on speakers.
"""

from __future__ import annotations

import json
from pathlib import Path
import platform
import sys
import time
from typing import Callable
import wave

from PySide6.QtCore import Qt, QTimer, QUrl, qVersion
from PySide6.QtMultimedia import QAudioDecoder, QMediaPlayer, QSoundEffect
from PySide6.QtWidgets import QApplication, QPlainTextEdit

from sound_manager import ASSET_DIRECTORY, EFFECT_NAMES
from tetris_engine import GameState
from version import APP_VERSION


BUNDLE_ROOT = Path(__file__).resolve().parent


def inspect_assets(bundle_root: Path = BUNDLE_ROOT,
                   audio_directory: Path = ASSET_DIRECTORY) -> tuple[dict, list[str]]:
    """Check actual packaged files, including PCM payloads and license notices."""
    assets: dict[str, dict] = {}
    errors: list[str] = []
    for name in ("bgm", *EFFECT_NAMES):
        path = audio_directory / f"{name}.wav"
        try:
            if not path.is_file():
                raise FileNotFoundError(path)
            with wave.open(str(path), "rb") as source:
                channels = source.getnchannels()
                sample_width = source.getsampwidth()
                sample_rate = source.getframerate()
                frames = source.getnframes()
                payload = source.readframes(frames)
                if (channels, sample_width, sample_rate) != (1, 2, 22050):
                    raise ValueError("expected 22,050 Hz, 16-bit mono PCM")
                if frames <= 0 or len(payload) != frames * channels * sample_width:
                    raise ValueError("empty or truncated PCM data")
                if not any(payload):
                    raise ValueError("PCM data is silent")
            assets[path.name] = {"path": str(path), "frames": frames,
                                 "sample_rate": sample_rate, "valid": True}
        except (OSError, EOFError, ValueError, wave.Error) as exc:
            assets[path.name] = {"path": str(path), "valid": False}
            errors.append(f"{path.name}: {type(exc).__name__}: {exc}")

    notices = (
        (bundle_root / "LICENSE", ("GNU GENERAL PUBLIC LICENSE", "Version 3")),
        (audio_directory / "CREDITS.txt",
         ("Korobeiniki", "Коробейники", "GPL-3.0-only", "퍼블릭 도메인")),
    )
    for path, expected in notices:
        try:
            if not path.is_file():
                raise FileNotFoundError(path)
            text = path.read_text(encoding="utf-8")
            if not all(token in text for token in expected):
                raise ValueError("required license or attribution text is missing")
            assets[path.name] = {"path": str(path), "valid": True}
        except (OSError, UnicodeError, ValueError) as exc:
            assets[path.name] = {"path": str(path), "valid": False}
            errors.append(f"{path.name}: {type(exc).__name__}: {exc}")
    return assets, errors


def run_smoke_test(report_path: str | Path, application_factory: Callable,
                   window_factory: Callable) -> int:
    """Exercise the real Qt window and write a bounded, machine-readable result."""
    report_path = Path(report_path).expanduser().resolve()
    report = {
        "success": False,
        "errors": [],
        "platform": platform.platform(),
        "python": platform.python_version(),
        "app_version": APP_VERSION,
        "qt_version": qVersion(),
        "frozen": bool(getattr(sys, "frozen", False)),
        "bundle_root": str(BUNDLE_ROOT),
        "checks": {},
        "audio": {
            "device_available": False,
            "audible_playback_verified": False,
            "decoding_verified": False,
            "backend_playback_verified": False,
            "decoded_files": {},
            "status": "unverified",
        },
    }
    app: QApplication | None = None
    window = None
    finished = False
    watchdog = None
    decoder = None
    audio_names = ("bgm", *EFFECT_NAMES)
    decode_index = 0
    decoded_bytes = 0
    playback_started = 0.0
    initial_position = 0

    def require(condition: bool, message: str) -> None:
        if not condition:
            raise AssertionError(message)

    def write_report() -> None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                               encoding="utf-8")

    def finish(error: Exception | None = None) -> None:
        nonlocal finished
        if finished:
            return
        finished = True
        if watchdog is not None:
            watchdog.stop()
        if decoder is not None:
            decoder.stop()
        if error is not None:
            report["errors"].append(f"{type(error).__name__}: {error}")
        if window is not None:
            try:
                available = bool(window.sound.audio_available)
                report["audio"].update({
                    "device_available": available,
                    "status": ("muted-backend-verified" if report["audio"]["backend_playback_verified"]
                               else "unverified-no-output-device" if not available
                               else "backend-not-verified"),
                    "backend_message": window.sound.error_message,
                })
                window.close()
                require(not window.timer.isActive(), "game timer survived window close")
                report["checks"]["shutdown"] = True
            except Exception as exc:
                report["errors"].append(f"shutdown: {type(exc).__name__}: {exc}")
        report["success"] = not report["errors"]
        try:
            write_report()
        except OSError as exc:
            report["success"] = False
            report["errors"].append(f"report write: {type(exc).__name__}: {exc}")
            # Windowed Windows executables may not have stderr at all.
            if sys.stderr is not None:
                print(report["errors"][-1], file=sys.stderr)
        if app is not None:
            app.exit(0 if report["success"] else 1)

    def finish_gameplay() -> None:
        if finished:
            return
        try:
            dialog = window.about_dialog
            require(dialog is not None and dialog.isVisible(), "credits dialog did not open")
            require(not dialog.grab().isNull(), "credits dialog failed to render")
            credits = dialog.findChild(QPlainTextEdit, "creditsText")
            require(credits is not None and credits.isReadOnly(), "credits are not read-only")
            expected = (ASSET_DIRECTORY / "CREDITS.txt").read_text(encoding="utf-8")
            require(credits.toPlainText().strip() == expected.strip(),
                    "credits dialog does not display the bundled credits")
            report["checks"]["credits_render"] = True
            dialog.reject()
            require(window.engine.state is GameState.RUNNING,
                    "closing credits did not resume the game")
            window.stop_game()
            require(window.engine.state is GameState.STOPPED, "stop did not stop the game")
            window.start_game()
            require(window.engine.state is GameState.RUNNING and window.engine.score == 0,
                    "restart did not reset the game")
            require(window.engine.hold_kind is None, "restart did not reset hold")
            report["checks"]["restart"] = True
            start_audio_decode()
        except Exception as exc:
            finish(exc)

    def complete_checks() -> None:
        try:
            # Closing an open credits dialog must not resume a closing game.
            window.show_about()
            require(window.engine.state is GameState.PAUSED,
                    "credits did not pause the restarted game")
            finish()
        except Exception as exc:
            finish(exc)

    def check_audio_playback() -> None:
        if finished:
            return
        try:
            player = window.sound._player
            effects = window.sound._effects
            require(player is not None, "BGM player is missing despite an output device")
            require(player.error() == QMediaPlayer.Error.NoError,
                    f"BGM backend error: {player.errorString()}")
            require(set(effects) == set(EFFECT_NAMES), "one or more effect players are missing")
            require(all(effect.status() != QSoundEffect.Status.Error for effect in effects.values()),
                    "an effect failed to load in the Qt audio backend")
            playing = player.playbackState() == QMediaPlayer.PlaybackState.PlayingState
            progressed = player.position() > initial_position
            ready = all(effect.status() == QSoundEffect.Status.Ready for effect in effects.values())
            if not (playing and progressed and ready):
                require(time.monotonic() - playback_started < 2.5,
                        "BGM did not advance or effects did not become Ready within 2.5 seconds")
                QTimer.singleShot(100, check_audio_playback)
                return
            window.sound.play("hard_drop")
            require(effects["hard_drop"].isPlaying(), "ready hard-drop effect did not start")
            report["audio"].update({
                "backend_playback_verified": True,
                "bgm_position_ms": player.position(),
                "effects_ready": sorted(effects),
            })
            report["checks"]["audio_playback"] = True
            complete_checks()
        except Exception as exc:
            finish(exc)

    def start_audio_playback() -> None:
        nonlocal playback_started, initial_position
        try:
            if not window.sound.audio_available:
                report["checks"]["audio_playback"] = "skipped-no-output-device"
                complete_checks()
                return
            require(window.sound._player is not None and window.sound._output is not None,
                    "Qt music player/output was not constructed")
            # Mute at the output layer: the real playback backend still runs,
            # but a diagnostic launch never emits sound through CI speakers.
            window.sound._output.setMuted(True)
            for effect in window.sound._effects.values():
                effect.setMuted(True)
            initial_position = window.sound._player.position()
            playback_started = time.monotonic()
            window.mute_action.setChecked(False)
            QTimer.singleShot(100, check_audio_playback)
        except Exception as exc:
            finish(exc)

    def decode_next() -> None:
        nonlocal decoded_bytes, decoder
        if finished:
            return
        if decode_index == len(audio_names):
            report["audio"]["decoding_verified"] = True
            report["checks"]["audio_decode"] = True
            start_audio_playback()
            return
        decoded_bytes = 0
        if decoder is not None:
            decoder.bufferReady.disconnect()
            decoder.finished.disconnect()
            decoder.error.disconnect()
            decoder.stop()
            decoder.deleteLater()
        decoder = QAudioDecoder(app)
        require(decoder.isSupported(), "Qt audio decoding backend is unavailable")
        decoder.bufferReady.connect(read_decoded_buffer)
        decoder.finished.connect(decoded_file_finished)
        decoder.error.connect(lambda error: finish(RuntimeError(
            f"Qt audio decoding failed: {decoder.errorString()}")))
        decoder.setSource(QUrl.fromLocalFile(str(ASSET_DIRECTORY / f"{audio_names[decode_index]}.wav")))
        decoder.start()

    def read_decoded_buffer() -> None:
        nonlocal decoded_bytes
        if finished:
            return
        try:
            buffer = decoder.read()
            require(buffer.isValid(), "Qt decoder returned an invalid audio buffer")
            decoded_bytes += buffer.byteCount()
        except Exception as exc:
            finish(exc)

    def decoded_file_finished() -> None:
        nonlocal decode_index
        if finished:
            return
        try:
            while decoder.bufferAvailable():
                read_decoded_buffer()
            require(decoded_bytes > 0, f"Qt decoder produced no PCM for {audio_names[decode_index]}")
            report["audio"]["decoded_files"][audio_names[decode_index]] = decoded_bytes
            decode_index += 1
            QTimer.singleShot(0, decode_next)
        except Exception as exc:
            finish(exc)

    def start_audio_decode() -> None:
        try:
            decode_next()
        except Exception as exc:
            finish(exc)

    def exercise_gameplay() -> None:
        if finished:
            return
        try:
            report["checks"]["event_loop"] = True
            require(window.engine.state is GameState.IDLE, "game started without a start action")
            require(not window.board_widget.grab().isNull(), "initial board failed to render")
            require(window.startup_message is None, "smoke mode opened a startup prompt")
            window.start_game()
            require(window.engine.state is GameState.RUNNING and window.timer.isActive(),
                    "start did not run the game timer")
            require(len(window.engine.next_queue) == 5, "next queue does not contain five pieces")
            original_kind = window.engine.active.kind
            window.handle_key(Qt.Key.Key_C)
            require(window.engine.hold_kind == original_kind and not window.engine.can_hold,
                    "hold did not store the active piece")
            report["checks"]["start_hold"] = True
            window.handle_key(Qt.Key.Key_Down)
            require(window.engine.score == 1, "soft drop did not award its point")
            window.handle_key(Qt.Key.Key_Space)
            require(any(cell is not None for row in window.engine.board for cell in row),
                    "hard drop did not lock a piece")
            require(window.engine.score > 1, "hard drop did not award distance points")
            require(not window.board_widget.grab().isNull(), "active board failed to render")
            require(not window.hold_widget.grab().isNull(), "hold preview failed to render")
            require(not window.preview_widget.grab().isNull(), "next preview failed to render")
            report["checks"]["drop_render"] = True
            window.toggle_pause()
            require(window.engine.state is GameState.PAUSED and not window.timer.isActive(),
                    "pause did not stop the game timer")
            frozen = (window.engine.active, window.engine.score)
            window.advance(elapsed_ms=1000)
            require((window.engine.active, window.engine.score) == frozen,
                    "paused game continued to advance")
            window.toggle_pause()
            require(window.engine.state is GameState.RUNNING and window.timer.isActive(),
                    "pause did not resume the game")
            report["checks"]["pause_resume"] = True
            window.show_about()
            require(window.engine.state is GameState.PAUSED,
                    "opening credits did not pause the game")
            # Let Qt deliver layout/paint events for the newly opened dialog.
            QTimer.singleShot(50, finish_gameplay)
        except Exception as exc:
            finish(exc)

    try:
        report["assets"], asset_errors = inspect_assets()
        report["errors"].extend(asset_errors)
        report["checks"]["bundled_assets"] = not asset_errors
        app = application_factory()
        app.setQuitOnLastWindowClosed(False)
        window = window_factory(show_startup_message=False)
        # Verify the real multimedia integration without surprising CI speakers.
        window.mute_action.setChecked(True)
        window.show()
        watchdog = QTimer(app)
        watchdog.setSingleShot(True)
        watchdog.timeout.connect(lambda: finish(TimeoutError("smoke test exceeded 5 seconds")))
        watchdog.start(5000)
        QTimer.singleShot(0, exercise_gameplay)
        app.exec()
        if not finished:
            finish(RuntimeError("Qt event loop exited before checks completed"))
    except Exception as exc:
        finish(exc)
    return 0 if report["success"] else 1
