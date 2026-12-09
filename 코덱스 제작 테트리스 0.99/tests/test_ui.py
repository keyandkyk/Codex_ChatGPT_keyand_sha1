"""Headless Qt integration checks for menus, user input, and timer lifecycle."""

import os
from pathlib import Path
import random
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QCoreApplication, QEvent, QPoint, QRect, Qt
from PySide6.QtGui import QFont, QFontDatabase
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QLabel, QMessageBox

from main import MainWindow
from tetris_engine import BOARD_HEIGHT, WIDTH, GameEngine, GameState, Piece


class WindowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        cls.app.setQuitOnLastWindowClosed(False)
        cls.app.setStyle("Fusion")
        # Windows' offscreen backend does not discover installed fonts itself.
        # Load real fonts so layout checks use the same metrics as the live app.
        if not QFontDatabase.families():
            for filename in ("malgun.ttf", "malgunbd.ttf"):
                font_path = Path("C:/Windows/Fonts") / filename
                if font_path.exists():
                    QFontDatabase.addApplicationFont(str(font_path))
        cls.app.setFont(QFont("Malgun Gothic", 10))

    def setUp(self):
        self.window = MainWindow(show_startup_message=False, engine=GameEngine(random.Random(7)))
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
        QTest.mouseClick(menu, Qt.MouseButton.LeftButton, pos=menu.actionGeometry(action).center())
        self.app.processEvents()

    def snapshot(self):
        engine = self.window.engine
        return (tuple(tuple(row) for row in engine.board), engine.active,
                engine.next_kind, engine.score, engine.lines)

    def test_initial_message_requires_explicit_menu_start(self):
        self.window.close()
        self.window.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
        self.window = MainWindow()
        self.window.show()
        self.app.processEvents()
        message = self.window.startup_message
        self.assertTrue(message.isVisible())
        self.assertIn("상단 메뉴바", message.text())
        self.assertIn("게임시작", message.text())
        self.assertEqual(self.window.engine.state, GameState.IDLE)
        self.assertFalse(self.window.timer.isActive())
        QTest.mouseClick(message.button(QMessageBox.StandardButton.Ok), Qt.MouseButton.LeftButton)
        self.app.processEvents()
        self.assertFalse(message.isVisible())
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        QTest.qWait(30)
        self.assertEqual(self.window.engine.state, GameState.IDLE)
        self.click_menu(self.window.start_action)
        self.assertEqual(self.window.engine.state, GameState.RUNNING)
        self.assertTrue(self.window.timer.isActive())

    def test_initial_menu_state_and_start_click(self):
        self.assertEqual([a.text() for a in self.window.menuBar().actions()],
                         ["게임시작", "일시정지", "게임중단", "종료"])
        self.assertTrue(self.window.start_action.isEnabled())
        self.assertFalse(self.window.pause_action.isEnabled())
        self.assertFalse(self.window.stop_action.isEnabled())
        self.click_menu(self.window.start_action)
        self.assertEqual(self.window.engine.state, GameState.RUNNING)
        self.assertIsNotNone(self.window.engine.active)
        self.assertFalse(self.window.start_action.isEnabled())
        self.assertTrue(self.window.pause_action.isEnabled())
        self.assertTrue(self.window.stop_action.isEnabled())
        self.assertTrue(self.window.timer.isActive())
        self.assertEqual(self.window.timer.interval(), self.window.engine.gravity_ms)

    def test_pause_halts_timer_and_inputs_then_menu_resumes(self):
        self.click_menu(self.window.start_action)
        self.click_menu(self.window.pause_action)
        self.assertEqual(self.window.engine.state, GameState.PAUSED)
        self.assertEqual(self.window.pause_action.text(), "계속하기")
        self.assertFalse(self.window.timer.isActive())
        frozen = self.snapshot()
        for key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Down,
                    Qt.Key.Key_Up, Qt.Key.Key_Z, Qt.Key.Key_Space):
            QTest.keyClick(self.window.board_widget, key)
        QTest.qWait(self.window.engine.gravity_ms + 40)
        self.assertEqual(self.snapshot(), frozen)
        self.click_menu(self.window.pause_action)
        self.assertEqual(self.window.engine.state, GameState.RUNNING)
        self.assertTrue(self.window.timer.isActive())
        self.assertEqual(self.window.pause_action.text(), "일시정지")

    def test_keyboard_movement_rotation_and_hard_drop(self):
        self.click_menu(self.window.start_action)
        engine = self.window.engine
        engine.active = Piece("T", 0, 3, 3)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Left)
        self.assertEqual(engine.active.x, 2)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Right)
        self.assertEqual(engine.active.x, 3)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Down)
        self.assertEqual(engine.active.y, 4)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Up)
        self.assertEqual(engine.active.rotation, 1)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Z)
        self.assertEqual(engine.active.rotation, 0)
        next_kind = engine.next_kind
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        self.assertEqual(sum(cell is not None for row in engine.board for cell in row), 4)
        self.assertEqual(engine.active.kind, next_kind)
        self.assertEqual(engine.score, 0)

    def test_keyboard_shortcuts_start_pause_resume_and_stop(self):
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_F2)
        self.assertEqual(self.window.engine.state, GameState.RUNNING)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_P)
        self.assertEqual(self.window.engine.state, GameState.PAUSED)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_P)
        self.assertEqual(self.window.engine.state, GameState.RUNNING)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_F4)
        self.assertEqual(self.window.engine.state, GameState.STOPPED)

    def test_stop_preserves_result_and_restart_resets(self):
        self.click_menu(self.window.start_action)
        engine = self.window.engine
        engine.score, engine.lines = 600, 6
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        board = [row[:] for row in engine.board]
        self.click_menu(self.window.stop_action)
        self.assertEqual(engine.state, GameState.STOPPED)
        self.assertFalse(self.window.timer.isActive())
        self.assertEqual(engine.board, board)
        self.assertEqual(self.window.score_label.text(), "600")
        self.assertFalse(self.window.pause_action.isEnabled())
        self.assertFalse(self.window.stop_action.isEnabled())
        frozen = self.snapshot()
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        self.assertEqual(self.snapshot(), frozen)
        self.click_menu(self.window.start_action)
        self.assertEqual(engine.state, GameState.RUNNING)
        self.assertEqual((engine.score, engine.lines), (0, 0))
        self.assertTrue(all(cell is None for row in engine.board for cell in row))
        self.assertEqual(self.window.score_label.text(), "0")

    def test_gravity_timer_moves_piece(self):
        self.click_menu(self.window.start_action)
        original_y = self.window.engine.active.y
        self.window.timer.setInterval(20)
        QTest.qWait(60)
        self.assertEqual(self.window.engine.active.y, original_y + 1)
        self.assertEqual(self.window.timer.interval(), self.window.engine.gravity_ms)

    def test_line_clear_updates_score_level_and_timer(self):
        self.click_menu(self.window.start_action)
        engine = self.window.engine
        engine.lines, engine.score = 9, 900
        engine.board[-1] = ["J"] * WIDTH
        for x in range(3, 7):
            engine.board[-1][x] = None
        engine.active = Piece("I", 0, 3, BOARD_HEIGHT - 3)
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        self.assertEqual((engine.lines, engine.score, engine.level), (10, 1000, 2))
        self.assertEqual(self.window.score_label.text(), "1,000")
        self.assertEqual(self.window.stats_label.text(), "10 / 2")
        self.assertEqual(self.window.timer.interval(), 640)

    def test_game_over_stops_timer_and_enables_restart(self):
        self.click_menu(self.window.start_action)
        engine = self.window.engine
        engine.active = Piece("O", 0, 3, 0)
        engine.board[2][4] = "J"
        engine.board[2][5] = "J"
        self.window.advance()
        self.assertEqual(engine.state, GameState.GAME_OVER)
        self.assertFalse(self.window.timer.isActive())
        self.assertTrue(self.window.start_action.isEnabled())
        self.assertFalse(self.window.pause_action.isEnabled())
        self.assertFalse(self.window.stop_action.isEnabled())
        self.assertEqual(self.window.state_label.text(), "게임 오버")
        frozen = self.snapshot()
        QTest.keyClick(self.window.board_widget, Qt.Key.Key_Space)
        self.assertEqual(self.snapshot(), frozen)

    def test_quit_menu_closes_window_and_stops_timer(self):
        self.click_menu(self.window.start_action)
        self.click_menu(self.window.quit_action)
        self.assertFalse(self.window.isVisible())
        self.assertFalse(self.window.timer.isActive())

    def test_minimum_window_keeps_controls_readable_and_scrollable(self):
        self.window.resize(560, 660)
        self.app.processEvents()
        controls = [label for label in self.window.findChildren(QLabel)
                    if label.objectName() == "key"]
        self.assertEqual(len(controls), 6)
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
