"""A small, single-player Qt Tetris. Run with Python 3.10+ and PySide6."""

from __future__ import annotations

import sys

from PySide6.QtCore import QElapsedTimer, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QFont, QKeyEvent, QKeySequence, QPainter, QPen
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLayout,
    QMainWindow,
    QMessageBox,
    QPlainTextEdit,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from tetris_engine import HEIGHT, HIDDEN_ROWS, SHAPES, WIDTH, GameEngine, GameState
from sound_manager import ASSET_DIRECTORY, SoundManager
from version import APP_VERSION


COLORS = {
    "I": "#56d7e5", "J": "#6298ed", "L": "#f4ad61", "O": "#efcf62",
    "S": "#79c994", "T": "#b599eb", "Z": "#ed7d8e",
}
STYLE = """
QMainWindow, QWidget#central { background: #111722; color: #e7edf7; }
QLabel { color: #e7edf7; background: transparent; }
QLabel#title { font-size: 28px; font-weight: 700; }
QLabel#subtitle, QLabel#caption { color: #9aa9bc; font-size: 12px; }
QLabel#state { color: #78d5b5; background: #1d302e; padding: 7px 12px; border-radius: 4px; }
QFrame#card { background: #1a2331; border: 1px solid #2c394b; border-radius: 6px; }
QLabel#score { font-size: 32px; font-weight: 700; }
QLabel#stat { font-size: 21px; font-weight: 600; }
QLabel#key { color: #d5e1f2; font-size: 12px; }
QLabel#hint { color: #a9b8cc; font-size: 12px; }
QMenuBar { background: #1a2331; color: #e7edf7; padding: 5px 8px; border-bottom: 1px solid #2c394b; }
QMenuBar::item { padding: 7px 13px; background: transparent; }
QMenuBar::item:selected { background: #34445b; border-radius: 3px; }
QMenuBar::item:disabled { color: #68758a; }
QStatusBar { background: #1a2331; color: #a9b8cc; padding: 4px 8px; }
QStatusBar::item { border: none; }
QScrollArea { background: transparent; border: none; }
QScrollBar:vertical { background: #111722; width: 8px; margin: 0; }
QScrollBar::handle:vertical { background: #40516a; min-height: 28px; border-radius: 3px; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
"""


def paint_block(painter: QPainter, rect: QRectF, kind: str) -> None:
    """Flat squares: no animation, particles, or other visual effects."""
    painter.fillRect(rect.adjusted(1, 1, -1, -1), QColor(COLORS[kind]))


class BoardWidget(QWidget):
    key_pressed = Signal(int, bool)

    def __init__(self, engine: GameEngine, parent: QWidget | None = None):
        super().__init__(parent)
        self.engine = engine
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMinimumSize(220, 440)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAccessibleName("테트리스 게임 보드")

    def sizeHint(self) -> QSize:
        return QSize(300, 600)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (
            Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Down,
            Qt.Key.Key_Up, Qt.Key.Key_X, Qt.Key.Key_Z, Qt.Key.Key_Space,
            Qt.Key.Key_C, Qt.Key.Key_Shift,
        ):
            self.key_pressed.emit(event.key(), event.isAutoRepeat())
            event.accept()
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event) -> None:
        painter = QPainter(self)
        cell = min((self.width() - 2) / WIDTH, (self.height() - 2) / HEIGHT)
        left = (self.width() - cell * WIDTH) / 2
        top = (self.height() - cell * HEIGHT) / 2
        board_rect = QRectF(left, top, cell * WIDTH, cell * HEIGHT)
        painter.fillRect(board_rect, QColor("#0c111a"))
        painter.setPen(QPen(QColor("#1b2534"), 1))
        for x in range(WIDTH + 1):
            painter.drawLine(int(left + x * cell), int(top), int(left + x * cell), int(top + HEIGHT * cell))
        for y in range(HEIGHT + 1):
            painter.drawLine(int(left), int(top + y * cell), int(left + WIDTH * cell), int(top + y * cell))
        for y, row in enumerate(self.engine.visible_board):
            for x, kind in enumerate(row):
                if kind:
                    paint_block(painter, QRectF(left + x * cell, top + y * cell, cell, cell), kind)
        if self.engine.active:
            painter.setPen(QPen(QColor(COLORS[self.engine.active.kind]), 1.5))
            for x, y in self.engine.ghost_cells():
                if HIDDEN_ROWS <= y < HEIGHT + HIDDEN_ROWS:
                    rect = QRectF(left + x * cell, top + (y - HIDDEN_ROWS) * cell, cell, cell)
                    painter.drawRect(rect.adjusted(3, 3, -3, -3))
            for x, y in self.engine.active_cells():
                if HIDDEN_ROWS <= y < HEIGHT + HIDDEN_ROWS:
                    paint_block(painter, QRectF(left + x * cell, top + (y - HIDDEN_ROWS) * cell, cell, cell), self.engine.active.kind)
        painter.setPen(QPen(QColor("#3b4d65"), 1))
        painter.drawRect(board_rect)
        overlays = {
            GameState.IDLE: ("게임을 시작해 주세요", "상단 메뉴바의 [게임시작] 클릭"),
            GameState.PAUSED: ("일시정지", "상단 [계속하기] 또는 P 키"),
            GameState.STOPPED: ("게임이 중단되었습니다", "상단 [게임시작]으로 새 게임"),
            GameState.GAME_OVER: ("게임 오버", "상단 [게임시작]으로 다시 도전"),
        }
        if self.engine.state in overlays:
            title, hint = overlays[self.engine.state]
            painter.fillRect(board_rect, QColor(12, 17, 26, 210))
            painter.setPen(QColor("#edf3fc"))
            title_font = QFont(self.font())
            title_font.setPointSize(14)
            title_font.setBold(True)
            painter.setFont(title_font)
            painter.drawText(QRectF(left, top + cell * 8, cell * WIDTH, 45), Qt.AlignmentFlag.AlignCenter, title)
            hint_font = QFont(self.font())
            hint_font.setPointSize(10)
            painter.setFont(hint_font)
            painter.setPen(QColor("#aebed3"))
            painter.drawText(QRectF(left, top + cell * 8 + 45, cell * WIDTH, 35), Qt.AlignmentFlag.AlignCenter, hint)


class PreviewWidget(QWidget):
    def __init__(self, engine: GameEngine, *, hold: bool = False):
        super().__init__()
        self.engine = engine
        self.hold = hold
        self.setFixedHeight(52 if hold else 170)
        self.setAccessibleName("홀드 블록" if hold else "다음 블록 5개 · 위에서부터 순서대로")

    def paintEvent(self, event) -> None:
        if self.engine.state in (GameState.IDLE, GameState.STOPPED, GameState.GAME_OVER):
            return
        painter = QPainter(self)
        kinds = ([self.engine.hold_kind] if self.hold else self.engine.next_queue)
        row_height = self.height() / max(1, len(kinds))
        for index, kind in enumerate(kinds):
            if kind is None:
                continue
            cells = SHAPES[kind][0]
            min_x, max_x = min(x for x, _ in cells), max(x for x, _ in cells)
            min_y, max_y = min(y for _, y in cells), max(y for _, y in cells)
            cell = min(24 if self.hold else 16, self.width() / 6)
            left = (self.width() - (max_x - min_x + 1) * cell) / 2
            top = index * row_height + (row_height - (max_y - min_y + 1) * cell) / 2
            if not self.hold:
                painter.setPen(QColor("#9aa9bc"))
                painter.drawText(QRectF(0, index * row_height, 22, row_height),
                                 Qt.AlignmentFlag.AlignCenter, str(index + 1))
            painter.setOpacity(0.45 if self.hold and not self.engine.can_hold else 1)
            for x, y in cells:
                paint_block(painter, QRectF(left + (x - min_x) * cell, top + (y - min_y) * cell, cell, cell), kind)
            painter.setOpacity(1)


class MainWindow(QMainWindow):
    def __init__(self, *, show_startup_message: bool = True, engine: GameEngine | None = None,
                 sound_manager: SoundManager | None = None):
        super().__init__()
        self.engine = engine if engine is not None else GameEngine()
        self.sound = sound_manager if sound_manager is not None else SoundManager(self)
        self.startup_message: QMessageBox | None = None
        self.about_dialog: QDialog | None = None
        self._closing = False
        self.setWindowTitle(f"테트리스 {APP_VERSION} · Python + Qt")
        self.setMinimumSize(560, 660)
        self.resize(640, 810)
        self.setStyleSheet(STYLE)
        self.timer = QTimer(self)
        self.timer.setTimerType(Qt.TimerType.PreciseTimer)
        self.timer.setInterval(16)
        self.timer.timeout.connect(self.advance)
        self.clock = QElapsedTimer()
        self._build_menu()
        self._build_content()
        self._sync()
        if show_startup_message:
            QTimer.singleShot(0, self.show_startup_message)

    def _build_menu(self) -> None:
        menu = self.menuBar()
        menu.setNativeMenuBar(False)
        self.start_action = QAction("게임시작", self)
        self.start_action.setShortcut(QKeySequence("F2"))
        self.start_action.triggered.connect(self.start_game)
        self.pause_action = QAction("일시정지", self)
        self.pause_action.setShortcut(QKeySequence("P"))
        self.pause_action.triggered.connect(self.toggle_pause)
        self.stop_action = QAction("게임중단", self)
        self.stop_action.setShortcut(QKeySequence("F4"))
        self.stop_action.triggered.connect(self.stop_game)
        self.quit_action = QAction("종료", self)
        self.quit_action.setShortcut(QKeySequence("Ctrl+Q"))
        self.quit_action.triggered.connect(self.close)
        for action in (self.start_action, self.pause_action, self.stop_action):
            action.setAutoRepeat(False)
            menu.addAction(action)
        audio_menu = menu.addMenu("사운드")
        self.music_action = QAction("배경음악", self, checkable=True)
        self.music_action.setChecked(self.sound.music_enabled)
        self.music_action.toggled.connect(self.sound.set_music_enabled)
        self.effects_action = QAction("효과음", self, checkable=True)
        self.effects_action.setChecked(self.sound.effects_enabled)
        self.effects_action.toggled.connect(self.sound.set_effects_enabled)
        self.mute_action = QAction("전체 음소거", self, checkable=True)
        self.mute_action.setChecked(self.sound.muted)
        self.mute_action.setShortcut(QKeySequence("M"))
        self.mute_action.setAutoRepeat(False)
        self.mute_action.toggled.connect(self.sound.set_muted)
        audio_menu.addActions([self.music_action, self.effects_action, self.mute_action])
        self.about_action = QAction("정보", self)
        self.about_action.setAutoRepeat(False)
        self.about_action.triggered.connect(self.show_about)
        menu.addAction(self.about_action)
        self.quit_action.setAutoRepeat(False)
        menu.addAction(self.quit_action)

    def _build_content(self) -> None:
        central = QWidget()
        central.setObjectName("central")
        self.setCentralWidget(central)
        layout = QVBoxLayout(central)
        layout.setContentsMargins(24, 20, 24, 20)
        layout.setSpacing(18)
        header = QHBoxLayout()
        title_column = QVBoxLayout()
        title_column.setSpacing(4)
        title = QLabel("테트리스")
        title.setObjectName("title")
        subtitle = QLabel(f"홀드 · T스핀 · 코로베이니키 · v{APP_VERSION}")
        subtitle.setObjectName("subtitle")
        title_column.addWidget(title)
        title_column.addWidget(subtitle)
        self.audio_status_label = QLabel()
        self.audio_status_label.setObjectName("hint")
        title_column.addWidget(self.audio_status_label)
        header.addLayout(title_column)
        header.addStretch()
        self.state_label = QLabel()
        self.state_label.setObjectName("state")
        header.addWidget(self.state_label, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)
        body = QHBoxLayout()
        body.setSpacing(22)
        self.board_widget = BoardWidget(self.engine)
        self.board_widget.key_pressed.connect(self.handle_key)
        body.addWidget(self.board_widget, 1)
        sidebar = QVBoxLayout()
        sidebar.setSpacing(10)
        score_card, score_layout = self._card("점수")
        self.score_label = QLabel("0")
        self.score_label.setObjectName("score")
        score_layout.addWidget(self.score_label)
        self.last_clear_label = QLabel("줄을 지워 점수를 올리세요")
        self.last_clear_label.setObjectName("hint")
        self.last_clear_label.setWordWrap(True)
        score_layout.addWidget(self.last_clear_label)
        sidebar.addWidget(score_card)
        stats_card, stats_layout = self._card("지운 줄 / 레벨")
        self.stats_label = QLabel("0 / 1")
        self.stats_label.setObjectName("stat")
        stats_layout.addWidget(self.stats_label)
        sidebar.addWidget(stats_card)
        hold_card, hold_layout = self._card("홀드 · C / Shift")
        self.hold_widget = PreviewWidget(self.engine, hold=True)
        hold_layout.addWidget(self.hold_widget)
        self.hold_status_label = QLabel("블록당 한 번 교체")
        self.hold_status_label.setObjectName("hint")
        hold_layout.addWidget(self.hold_status_label)
        sidebar.addWidget(hold_card)
        next_card, next_layout = self._card("다음 블록 · 5개")
        self.preview_widget = PreviewWidget(self.engine)
        next_layout.addWidget(self.preview_widget)
        sidebar.addWidget(next_card)
        controls_card, controls_layout = self._card("조작 방법")
        for text in ("←  →    좌우 이동", "↓          소프트드롭", "↑ / X    오른쪽 회전", "Z          왼쪽 회전", "Space   하드드롭", "C / Shift  홀드", "P          일시정지 / 계속", "M          전체 음소거"):
            label = QLabel(text)
            label.setObjectName("key")
            controls_layout.addWidget(label)
        sidebar.addWidget(controls_card)
        note = QLabel("윤곽선은 블록의 착지 위치입니다.\nT스핀·콤보·백투백으로 추가 점수!\n10줄마다 레벨이 올라갑니다.")
        note.setObjectName("hint")
        note.setWordWrap(True)
        sidebar.addWidget(note)
        sidebar.addStretch()
        side_widget = QWidget()
        side_widget.setObjectName("sidebar")
        side_widget.setMinimumWidth(190)
        side_widget.setStyleSheet("QWidget#sidebar { background: #111722; }")
        side_widget.setLayout(sidebar)
        sidebar.setContentsMargins(0, 0, 0, 0)
        sidebar.setSizeConstraint(QLayout.SizeConstraint.SetMinimumSize)
        self.sidebar_scroll = QScrollArea()
        self.sidebar_scroll.setFixedWidth(206)
        self.sidebar_scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.sidebar_scroll.setWidgetResizable(True)
        self.sidebar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.sidebar_scroll.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.sidebar_scroll.setWidget(side_widget)
        body.addWidget(self.sidebar_scroll)
        layout.addLayout(body, 1)
        self.statusBar().setSizeGripEnabled(False)

    @staticmethod
    def _card(caption: str) -> tuple[QFrame, QVBoxLayout]:
        frame = QFrame()
        frame.setObjectName("card")
        box = QVBoxLayout(frame)
        box.setContentsMargins(14, 10, 14, 10)
        box.setSpacing(6)
        label = QLabel(caption)
        label.setObjectName("caption")
        box.addWidget(label)
        return frame, box

    def show_startup_message(self) -> None:
        self.startup_message = QMessageBox(self)
        self.startup_message.setWindowTitle("게임 시작 안내")
        self.startup_message.setIcon(QMessageBox.Icon.Information)
        self.startup_message.setText("상단 메뉴바의 [게임시작]을 눌러 게임을 시작하세요.")
        self.startup_message.setInformativeText("방향키로 이동·회전, Space로 하드드롭, C 또는 Shift로 홀드합니다.\n시작하면 음악이 재생됩니다. M으로 음소거할 수 있습니다.")
        self.startup_message.setStandardButtons(QMessageBox.StandardButton.Ok)
        self.startup_message.button(QMessageBox.StandardButton.Ok).setText("확인")
        self.startup_message.setStyleSheet("QLabel { color: #20242b; } QMessageBox { background: #f4f6fa; }")
        self.startup_message.finished.connect(lambda _: self.board_widget.setFocus())
        self.startup_message.open()

    def start_game(self) -> None:
        self.timer.stop()
        self.engine.start()
        self._sync()
        self.board_widget.setFocus()

    def show_about(self) -> None:
        if self.about_dialog is not None:
            self.about_dialog.raise_()
            self.about_dialog.activateWindow()
            return
        resume_game = self.engine.state is GameState.RUNNING
        if resume_game:
            self.toggle_pause()
        dialog = QDialog(self)
        self.about_dialog = dialog
        dialog.setObjectName("aboutDialog")
        dialog.setWindowTitle("정보 · 음악 출처와 라이선스")
        dialog.setWindowModality(Qt.WindowModality.WindowModal)
        dialog.resize(600, 480)
        dialog.setStyleSheet("""
            QDialog#aboutDialog { background: #111722; }
            QPlainTextEdit { background: #0c111a; color: #e7edf7;
                             border: 1px solid #40516a; padding: 10px; }
            QPushButton { background: #2c394b; color: #e7edf7;
                          padding: 7px 20px; border: 1px solid #40516a; }
            QPushButton:focus { border: 1px solid #78d5b5; }
        """)
        layout = QVBoxLayout(dialog)
        title = QLabel(f"테트리스 {APP_VERSION} · 음악 출처와 라이선스")
        title.setWordWrap(True)
        layout.addWidget(title)
        credits = QPlainTextEdit()
        credits.setObjectName("creditsText")
        credits.setAccessibleName("음악 출처와 라이선스")
        credits.setReadOnly(True)
        try:
            text = (ASSET_DIRECTORY / "CREDITS.txt").read_text(encoding="utf-8")
        except (OSError, UnicodeError):
            text = ("음악 출처 안내 파일을 읽을 수 없습니다.\n"
                    "배포본의 assets/audio/CREDITS.txt와 LICENSE를 확인해 주세요.")
        credits.setPlainText(text)
        layout.addWidget(credits, 1)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.button(QDialogButtonBox.StandardButton.Close).setText("닫기")
        buttons.rejected.connect(dialog.reject)
        layout.addWidget(buttons)

        def finished(_result: int) -> None:
            self.about_dialog = None
            dialog.deleteLater()
            if not self._closing:
                if resume_game and self.engine.state is GameState.PAUSED:
                    self.toggle_pause()
                self.board_widget.setFocus()

        dialog.finished.connect(finished)
        dialog.open()

    def toggle_pause(self) -> None:
        if self.engine.state is GameState.RUNNING:
            self.advance()
        self.engine.toggle_pause()
        self._sync()
        self.board_widget.setFocus()

    def stop_game(self) -> None:
        self.engine.stop()
        self._sync()
        self.board_widget.setFocus()

    def advance(self, elapsed_ms: int | None = None) -> None:
        if elapsed_ms is None:
            elapsed_ms = min(250, self.clock.restart()) if self.clock.isValid() else 0
        else:
            self.clock.restart()
        self.engine.tick(elapsed_ms)
        self._sync()

    def handle_key(self, key: int, auto_repeat: bool = False) -> None:
        if self.engine.state != GameState.RUNNING:
            return
        self.advance()
        if self.engine.state != GameState.RUNNING:
            return
        if key == Qt.Key.Key_Left:
            self.engine.move(-1, 0)
        elif key == Qt.Key.Key_Right:
            self.engine.move(1, 0)
        elif key == Qt.Key.Key_Down:
            self.engine.soft_drop()
        elif not auto_repeat:
            if key in (Qt.Key.Key_Up, Qt.Key.Key_X):
                self.engine.rotate(clockwise=True)
            elif key == Qt.Key.Key_Z:
                self.engine.rotate(clockwise=False)
            elif key == Qt.Key.Key_Space:
                self.engine.hard_drop()
            elif key in (Qt.Key.Key_C, Qt.Key.Key_Shift):
                self.engine.hold()
        self._sync()

    def _sync(self) -> None:
        state = self.engine.state
        playing = state in (GameState.RUNNING, GameState.PAUSED)
        self.start_action.setEnabled(not playing)
        self.pause_action.setEnabled(playing)
        self.pause_action.setText("계속하기" if state == GameState.PAUSED else "일시정지")
        self.stop_action.setEnabled(playing)
        statuses = {
            GameState.IDLE: ("시작 대기", "상단 메뉴바의 [게임시작]을 눌러 주세요.  ·  F2로도 시작할 수 있습니다."),
            GameState.RUNNING: ("플레이 중", "← → 이동 · ↑ 회전 · ↓ 내리기 · Space 드롭 · C 홀드 · P 정지 · M 음소거"),
            GameState.PAUSED: ("일시정지", "[계속하기] 또는 P 키를 누르면 이어서 진행합니다."),
            GameState.STOPPED: ("게임 중단", "게임을 중단했습니다. [게임시작]을 누르면 점수를 초기화하고 새로 시작합니다."),
            GameState.GAME_OVER: ("게임 오버", f"게임이 끝났습니다. 최종 점수 {self.engine.score:,}점 · [게임시작]으로 다시 시작하세요."),
        }
        title, message = statuses[state]
        self.state_label.setText(title)
        self.statusBar().showMessage(message)
        self.score_label.setText(f"{self.engine.score:,}")
        self.stats_label.setText(f"{self.engine.lines} / {self.engine.level}")
        self.last_clear_label.setText(self.engine.last_clear_text or "줄을 지워 점수를 올리세요")
        if state is GameState.RUNNING:
            hold_status = "교체 가능" if self.engine.can_hold else "다음 블록부터 교체 가능"
        else:
            hold_status = "블록당 한 번 교체"
        self.hold_status_label.setText(hold_status)
        for sound in self.engine.drain_events():
            self.sound.play(sound)
        self.sound.set_state(state)
        audio_error = getattr(self.sound, "error_message", "")
        self.audio_status_label.setText(audio_error)
        self.audio_status_label.setVisible(bool(audio_error))
        if state == GameState.RUNNING:
            if not self.timer.isActive():
                self.clock.start()
                self.timer.start()
        else:
            self.timer.stop()
        self.board_widget.update()
        self.preview_widget.update()
        self.hold_widget.update()

    def closeEvent(self, event) -> None:
        self._closing = True
        if self.about_dialog is not None:
            self.about_dialog.reject()
        self.timer.stop()
        self.sound.close()
        super().closeEvent(event)


def _create_application(arguments: list[str]) -> QApplication:
    app = QApplication(arguments)
    app.setApplicationName("테트리스")
    app.setApplicationVersion(APP_VERSION)
    app.setStyle("Fusion")
    app.setFont(QFont("Malgun Gothic", 10))
    return app


def main() -> int:
    # Keep Qt's own command-line options intact while consuming the developer
    # check flag before QApplication or any interactive startup dialog exists.
    import argparse

    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--smoke-test", metavar="REPORT_PATH")
    arguments, qt_arguments = parser.parse_known_args(sys.argv[1:])
    application_arguments = [sys.argv[0], *qt_arguments]
    if arguments.smoke_test is not None:
        # A static import lets PyInstaller collect this check in both builds.
        from runtime_check import run_smoke_test
        return run_smoke_test(arguments.smoke_test,
                              lambda: _create_application(application_arguments),
                              MainWindow)
    app = _create_application(application_arguments)
    window = MainWindow()
    screen = app.primaryScreen()
    if screen:
        available = screen.availableGeometry()
        window.resize(min(640, available.width()), min(810, available.height() - 60))
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
