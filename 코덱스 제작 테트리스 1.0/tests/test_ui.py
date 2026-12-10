"""Offscreen Qt integration checks for gameplay, timing, and sound routing."""

import os
from pathlib import Path
import random
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QRect, Qt
from PySide6.QtGui import QFont, QFontDatabase, QKeyEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QDialogButtonBox, QLabel, QMessageBox, QPlainTextEdit

from main import MainWindow
from tetris_engine import BOARD_HEIGHT, LOCK_DELAY_MS, WIDTH, GameEngine, GameState, Piece
from version import APP_VERSION


class FakeSoundManager:
    """Records the UI's audio contract without opening an audio device."""

    def __init__(self):
        self.music_enabled = True
        self.effects_enabled = True
        self.muted = False
        self.state = GameState.IDLE
        self.states = []
        self.played = []
        self.closed = False

    def set_state(self, state):
        self.state = state
        self.states.append(state)

    def play(self, name):
        self.played.append(name)

    def set_music_enabled(self, enabled):
        self.music_enabled = enabled

    def set_effects_enabled(self, enabled):
        self.effects_enabled = enabled

    def set_muted(self, muted):
        self.muted = muted

    def close(self):
        self.closed = True


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)
        cls.app.setStyle("Fusion")
        # Windows' offscreen backend may need explicitly loaded installed fonts.
        if not QFontDatabase.families():
            for filename in ("malgun.ttf", "malgunbd.ttf"):
                font_path = Path("C:/Windows/Fonts") / filename
                if font_path.exists():
                    QFontDatabase.addApplicationFont(str(font_path))
        cls.app.setFont(QFont("Malgun Gothic", 10))

    def setUp(self):
        self.sound = FakeSoundManager()
        self.window = MainWindow(show_startup_message=False,
                                 engine=GameEngine(random.Random(7)),
                                 sound_manager=self.sound)
        self.window.show()
        self.window.activateWindow()
        self.app.processEvents()

    def tearDown(self):
        if self.window.startup_message:
            self.window.startup_message.accept()
        self.window.close()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.app.processEvents()

    def click_menu(self, action):
        menu = self.window.menuBar()
        QTest.mouseClick(menu, Qt.MouseButton.LeftButton,
                         pos=menu.actionGeometry(action).center())
        self.app.processEvents()

    def snapshot(self):
        engine = self.window.engine
        return (tuple(tuple(row) for row in engine.board), engine.active,
                tuple(engine.next_queue), engine.hold_kind,
                engine.score, engine.lines)

    def repeat_key(self, key):
        event = QKeyEvent(QEvent.Type.KeyPress, key,
                          Qt.KeyboardModifier.NoModifier, "", True, 1)
        QApplication.sendEvent(self.window.board_widget, event)

    def test_initial_message_requires_explicit_menu_start(self):
        self.window.close()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.sound = FakeSoundManager()
        self.window = MainWindow(sound_manager=self.sound)
        self.window.show()
        self.app.processEvents()
        message = self.window.startup_message
        self.assertTrue(message.isVisible())
        self.assertIn("상단 메뉴바", message.text())
        self.assertIn("게임시작", message.text())
        self.assertEqual(self.window.engine.state, GameState.IDLE)
        self.assertFalse(self.window.timer.isActive())
        self.assertEqual(self.sound.state, GameState.IDLE)
        self.assertEqual(self.sound.played, [])
        QTest.mouseClick(message.button(QMessageBox.StandardButton.Ok),
                         Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertFalse(message.isVisible())
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        self.assertEqual(self.window.engine.state, GameState.IDLE)
        self.click_menu(self.window.start_action)
        self.assertEqual(self.window.engine.state, GameState.RUNNING)
        self.assertTrue(self.window.timer.isActive())
        self.assertEqual(self.sound.state, GameState.RUNNING)

    def test_initial_menu_state_and_start_click(self):
        self.assertEqual([a.text() for a in self.window.menuBar().actions()],
                         ["게임시작", "일시정지", "게임중단", "사운드", "정보", "종료"])
        self.assertIn(APP_VERSION, self.window.windowTitle())
        self.assertTrue(self.window.start_action.isEnabled())
        self.assertFalse(self.window.pause_action.isEnabled())
        self.assertFalse(self.window.stop_action.isEnabled())
        self.click_menu(self.window.start_action)
        self.assertEqual(self.window.engine.state, GameState.RUNNING)
        self.assertIsNotNone(self.window.engine.active)
        self.assertEqual(len(self.window.engine.next_queue), 5)
        self.assertFalse(self.window.start_action.isEnabled())
        self.assertTrue(self.window.pause_action.isEnabled())
        self.assertTrue(self.window.stop_action.isEnabled())
        self.assertTrue(self.window.timer.isActive())
        self.assertGreater(self.window.timer.interval(), 0)
        self.assertLessEqual(self.window.timer.interval(), 50)

    def test_pause_halts_timer_inputs_and_audio_then_resumes(self):
        self.click_menu(self.window.start_action)
        self.click_menu(self.window.pause_action)
        self.assertEqual(self.window.engine.state, GameState.PAUSED)
        self.assertEqual(self.window.pause_action.text(), "계속하기")
        self.assertFalse(self.window.timer.isActive())
        self.assertEqual(self.sound.state, GameState.PAUSED)
        frozen = self.snapshot()
        self.sound.played.clear()
        for key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Down,
                    Qt.Key.Key_Up, Qt.Key.Key_Z, Qt.Key.Key_Space,
                    Qt.Key.Key_C, Qt.Key.Key_Shift):
            QTest.keyClick(self.window.board_widget, key)
        self.window.advance(elapsed_ms=5000)
        self.assertEqual(self.snapshot(), frozen)
        self.assertEqual(self.sound.played, [])
        self.click_menu(self.window.pause_action)
        self.assertEqual(self.window.engine.state, GameState.RUNNING)
        self.assertTrue(self.window.timer.isActive())
        self.assertEqual(self.window.pause_action.text(), "일시정지")
        self.assertEqual(self.sound.state, GameState.RUNNING)
        self.window.advance(elapsed_ms=1)
        self.assertEqual(self.snapshot(), frozen)

    def test_keyboard_movement_rotation_and_drop_sound(self):
        self.click_menu(self.window.start_action)
        engine = self.window.engine
        engine.active = Piece("T", 0, 3, 3)
        self.sound.played.clear()
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Left)
        self.assertEqual(engine.active.x, 2)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Right)
        self.assertEqual(engine.active.x, 3)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Down)
        self.assertEqual(engine.active.y, 4)
        self.assertEqual(engine.score, 1)
        self.assertEqual(self.sound.played, ["soft_drop"])
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Up)
        self.assertEqual(engine.active.rotation, 1)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Z)
        self.assertEqual(engine.active.rotation, 0)
        next_kind = engine.next_kind
        distance = min(y for _, y in engine.ghost_cells()) - min(y for _, y in engine.active_cells())
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        self.assertEqual(sum(cell is not None for row in engine.board for cell in row), 4)
        self.assertEqual(engine.active.kind, next_kind)
        self.assertEqual(engine.score, 1 + 2 * distance)
        self.assertEqual(self.sound.played, ["soft_drop", "hard_drop"])
        self.window._sync()
        self.assertEqual(self.sound.played, ["soft_drop", "hard_drop"])

    def test_keyboard_shortcuts_start_pause_resume_and_stop(self):
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_F2)
        self.assertEqual(self.window.engine.state, GameState.RUNNING)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_P)
        self.assertEqual(self.window.engine.state, GameState.PAUSED)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_P)
        self.assertEqual(self.window.engine.state, GameState.RUNNING)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_F4)
        self.assertEqual(self.window.engine.state, GameState.STOPPED)
        self.assertEqual(self.sound.state, GameState.STOPPED)

    def test_hold_keys_once_per_piece_and_auto_repeat_is_ignored(self):
        self.click_menu(self.window.start_action)
        engine = self.window.engine
        original_kind, next_kind = engine.active.kind, engine.next_kind
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_C)
        self.assertEqual(engine.hold_kind, original_kind)
        self.assertEqual(engine.active.kind, next_kind)
        self.assertFalse(engine.can_hold)
        held = self.snapshot()
        self.sound.played.clear()
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Shift)
        self.repeat_key(Qt.Key.Key_C)
        self.repeat_key(Qt.Key.Key_Shift)
        self.repeat_key(Qt.Key.Key_Space)
        self.assertEqual(self.snapshot(), held)
        self.assertEqual(self.sound.played, [])
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        self.assertTrue(engine.can_hold)
        replacement = engine.active.kind
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Shift)
        self.assertEqual(engine.active.kind, original_kind)
        self.assertEqual(engine.hold_kind, replacement)
        self.assertFalse(engine.can_hold)
        self.assertFalse(self.window.hold_widget.grab().isNull())
        self.assertFalse(self.window.preview_widget.grab().isNull())

    def test_sound_menu_and_mute_shortcut_preserve_gameplay(self):
        self.click_menu(self.window.start_action)
        frozen = self.snapshot()
        self.assertTrue(self.window.music_action.isChecked())
        self.assertTrue(self.window.effects_action.isChecked())
        self.assertFalse(self.window.mute_action.isChecked())
        self.window.music_action.trigger()
        self.assertFalse(self.sound.music_enabled)
        self.window.effects_action.trigger()
        self.assertFalse(self.sound.effects_enabled)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_M)
        self.assertTrue(self.sound.muted)
        self.assertTrue(self.window.mute_action.isChecked())
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_M)
        self.assertFalse(self.sound.muted)
        self.assertFalse(self.sound.music_enabled)
        self.assertFalse(self.sound.effects_enabled)
        self.assertEqual(self.snapshot(), frozen)

    def test_stop_preserves_result_and_restart_resets(self):
        self.click_menu(self.window.start_action)
        engine = self.window.engine
        engine.score, engine.lines = 600, 6
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        score = engine.score
        board = [row[:] for row in engine.board]
        self.click_menu(self.window.stop_action)
        self.assertEqual(engine.state, GameState.STOPPED)
        self.assertFalse(self.window.timer.isActive())
        self.assertEqual(engine.board, board)
        self.assertEqual(self.window.score_label.text(), f"{score:,}")
        self.assertFalse(self.window.pause_action.isEnabled())
        self.assertFalse(self.window.stop_action.isEnabled())
        frozen = self.snapshot()
        self.sound.played.clear()
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        self.assertEqual(self.snapshot(), frozen)
        self.assertEqual(self.sound.played, [])
        self.assertEqual(self.sound.state, GameState.STOPPED)
        self.click_menu(self.window.start_action)
        self.assertEqual(engine.state, GameState.RUNNING)
        self.assertEqual((engine.score, engine.lines), (0, 0))
        self.assertTrue(all(cell is None for row in engine.board for cell in row))
        self.assertIsNone(engine.hold_kind)
        self.assertEqual(self.window.score_label.text(), "0")

    def test_gravity_advances_without_drop_sound_or_points(self):
        self.click_menu(self.window.start_action)
        engine = self.window.engine
        original_y = engine.active.y
        self.sound.played.clear()
        self.window.advance(elapsed_ms=engine.gravity_ms)
        self.assertEqual(engine.active.y, original_y + 1)
        self.assertEqual(engine.score, 0)
        self.assertEqual(self.sound.played, [])

    def test_realtime_timer_uses_elapsed_time(self):
        self.click_menu(self.window.start_action)
        engine = self.window.engine
        engine.lines = 1000  # Reach the minimum gravity interval for a short check.
        original_y = engine.active.y
        QTest.qWait(180)
        self.assertGreater(engine.active.y, original_y)
        self.assertEqual(engine.score, 0)
        self.assertEqual(self.sound.played, [])

    def test_grounded_soft_drop_is_silent_and_respects_lock_delay(self):
        self.click_menu(self.window.start_action)
        engine = self.window.engine
        piece = Piece("O", 0, 3, BOARD_HEIGHT - 2)
        engine.active = piece
        self.sound.played.clear()
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Down)
        self.assertEqual(engine.active, piece)
        self.assertEqual(engine.score, 0)
        self.assertEqual(self.sound.played, [])
        self.window.advance(elapsed_ms=LOCK_DELAY_MS - 100)
        self.assertEqual(engine.active, piece)
        self.window.advance(elapsed_ms=100)
        self.assertEqual(engine.board[-1][4:6], ["O", "O"])
        self.assertEqual(self.sound.played, [])

    def test_each_line_count_routes_one_distinct_clear_sound(self):
        for count, points in enumerate((100, 300, 500, 800), 1):
            with self.subTest(lines=count):
                self.window.start_game()
                engine = self.window.engine
                for y in range(BOARD_HEIGHT - count, BOARD_HEIGHT):
                    engine.board[y] = ["J"] * WIDTH
                    engine.board[y][5] = None
                engine.active = Piece("I", 1, 3, BOARD_HEIGHT - 4)
                self.sound.played.clear()
                QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
                self.assertEqual(engine.lines, count)
                self.assertEqual(engine.score, points)
                self.assertEqual(self.sound.played, ["hard_drop", f"clear_{count}"])
                self.assertEqual(self.window.last_clear_label.text(), engine.last_clear_text)
                self.assertEqual(self.window.score_label.text(), f"{points:,}")
                self.window._sync()
                self.assertEqual(self.sound.played, ["hard_drop", f"clear_{count}"])

    def test_line_clear_updates_score_level_and_status(self):
        self.click_menu(self.window.start_action)
        engine = self.window.engine
        engine.lines, engine.score = 9, 900
        engine.board[-1] = ["J"] * WIDTH
        for x in range(3, 7):
            engine.board[-1][x] = None
        engine.active = Piece("I", 0, 3, BOARD_HEIGHT - 2)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        self.assertEqual((engine.lines, engine.score, engine.level), (10, 1000, 2))
        self.assertEqual(self.window.score_label.text(), "1,000")
        self.assertEqual(self.window.stats_label.text(), "10 / 2")
        self.assertEqual(self.window.last_clear_label.text(), engine.last_clear_text)
        self.assertTrue(self.window.timer.isActive())

    def test_game_over_stops_timer_audio_and_enables_restart(self):
        self.click_menu(self.window.start_action)
        engine = self.window.engine
        engine.active = Piece("O", 0, 3, 0)
        engine.board[2][4] = "J"
        engine.board[2][5] = "J"
        self.window.advance(elapsed_ms=LOCK_DELAY_MS)
        self.assertEqual(engine.state, GameState.GAME_OVER)
        self.assertFalse(self.window.timer.isActive())
        self.assertTrue(self.window.start_action.isEnabled())
        self.assertFalse(self.window.pause_action.isEnabled())
        self.assertFalse(self.window.stop_action.isEnabled())
        self.assertEqual(self.window.state_label.text(), "게임 오버")
        self.assertEqual(self.sound.state, GameState.GAME_OVER)
        frozen = self.snapshot()
        self.sound.played.clear()
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        self.assertEqual(self.snapshot(), frozen)
        self.assertEqual(self.sound.played, [])

    def test_quit_menu_closes_window_timer_and_audio(self):
        self.click_menu(self.window.start_action)
        self.click_menu(self.window.quit_action)
        self.assertFalse(self.window.isVisible())
        self.assertFalse(self.window.timer.isActive())
        self.assertTrue(self.sound.closed)

    def close_about_dialog(self):
        dialog = self.window.about_dialog
        buttons = dialog.findChild(QDialogButtonBox)
        self.assertIsNotNone(buttons)
        close_button = buttons.button(QDialogButtonBox.StandardButton.Close)
        self.assertIsNotNone(close_button)
        QTest.mouseClick(close_button, Qt.MouseButton.LeftButton)
        self.app.processEvents()

    def test_info_dialog_displays_bundled_music_credits_read_only(self):
        self.click_menu(self.window.about_action)
        dialog = self.window.about_dialog
        self.assertIsNotNone(dialog)
        self.assertTrue(dialog.isVisible())
        self.assertEqual(dialog.windowModality(), Qt.WindowModality.WindowModal)
        credits = dialog.findChild(QPlainTextEdit, "creditsText")
        self.assertIsNotNone(credits)
        self.assertTrue(credits.isReadOnly())
        bundled = (Path(__file__).resolve().parents[1] /
                   "assets" / "audio" / "CREDITS.txt").read_text(encoding="utf-8")
        self.assertEqual(credits.toPlainText().strip(), bundled.strip())
        for text in ("Korobeiniki", "Коробейники", "GPL-3.0-only", "퍼블릭 도메인"):
            self.assertIn(text, credits.toPlainText())
        self.assertGreater(credits.height(), 100)
        self.assertNotEqual(credits.verticalScrollBarPolicy(),
                            Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.close_about_dialog()
        self.assertEqual(self.window.engine.state, GameState.IDLE)
        self.assertFalse(self.window.timer.isActive())

    def test_info_dialog_pauses_game_and_music_then_resumes(self):
        self.click_menu(self.window.start_action)
        self.click_menu(self.window.about_action)
        self.assertEqual(self.window.engine.state, GameState.PAUSED)
        self.assertEqual(self.sound.state, GameState.PAUSED)
        self.assertFalse(self.window.timer.isActive())
        frozen = self.snapshot()
        self.sound.played.clear()
        self.window.advance(elapsed_ms=5000)
        self.assertEqual(self.snapshot(), frozen)
        self.assertEqual(self.sound.played, [])
        self.close_about_dialog()
        self.assertEqual(self.window.engine.state, GameState.RUNNING)
        self.assertEqual(self.sound.state, GameState.RUNNING)
        self.assertTrue(self.window.timer.isActive())
        self.assertEqual(self.snapshot(), frozen)
        self.window.advance(elapsed_ms=1)
        self.assertEqual(self.snapshot(), frozen)

    def test_info_dialog_keeps_preexisting_inactive_state(self):
        for state in (GameState.IDLE, GameState.PAUSED, GameState.STOPPED,
                      GameState.GAME_OVER):
            with self.subTest(state=state):
                engine = self.window.engine
                engine.start()
                engine.state = state
                if state is not GameState.PAUSED:
                    engine.active = None
                engine.score, engine.lines = 321, 4
                self.window._sync()
                frozen = self.snapshot()
                self.click_menu(self.window.about_action)
                self.assertEqual(engine.state, state)
                self.assertFalse(self.window.timer.isActive())
                self.close_about_dialog()
                self.assertEqual(engine.state, state)
                self.assertEqual(self.sound.state, state)
                self.assertFalse(self.window.timer.isActive())
                self.assertEqual(self.snapshot(), frozen)

    def test_closing_window_with_info_dialog_does_not_resume_game_or_audio(self):
        self.click_menu(self.window.start_action)
        self.click_menu(self.window.about_action)
        self.assertEqual(self.window.engine.state, GameState.PAUSED)
        state_count = len(self.sound.states)
        self.window.close()
        self.app.processEvents()
        self.assertFalse(self.window.isVisible())
        self.assertFalse(self.window.timer.isActive())
        self.assertTrue(self.sound.closed)
        self.assertNotIn(GameState.RUNNING, self.sound.states[state_count:])
        self.assertNotEqual(self.window.engine.state, GameState.RUNNING)

    def test_minimum_window_keeps_controls_readable_and_scrollable(self):
        self.window.resize(560, 660)
        self.app.processEvents()
        controls = [label for label in self.window.findChildren(QLabel)
                    if label.objectName() == "key"]
        self.assertEqual(len(controls), 8)
        for label in controls:
            self.assertGreaterEqual(label.height(), label.sizeHint().height())
            self.assertGreaterEqual(label.width(), label.sizeHint().width())
        scroll = self.window.sidebar_scroll
        self.assertGreater(scroll.verticalScrollBar().maximum(), 0)
        scroll.ensureWidgetVisible(controls[-1], 0, 0)
        self.app.processEvents()
        last_control_rect = QRect(controls[-1].mapTo(scroll.viewport(), QPoint(0, 0)),
                                  controls[-1].size())
        self.assertTrue(scroll.viewport().rect().contains(last_control_rect))
        self.assertGreaterEqual(self.window.board_widget.height(), 440)


if __name__ == "__main__":
    unittest.main()
