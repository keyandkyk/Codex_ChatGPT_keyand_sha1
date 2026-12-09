"""Qt-independent Tetris rules with SRS rotation and flat line scoring."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
import random


WIDTH = 10
HEIGHT = 20
HIDDEN_ROWS = 2
BOARD_HEIGHT = HEIGHT + HIDDEN_ROWS


class GameState(Enum):
    IDLE = auto()
    RUNNING = auto()
    PAUSED = auto()
    STOPPED = auto()
    GAME_OVER = auto()


def _rotations(cells: tuple[tuple[int, int], ...], size: int):
    result = [cells]
    for _ in range(3):
        result.append(tuple((size - 1 - y, x) for x, y in result[-1]))
    return tuple(result)


SHAPES = {
    "I": _rotations(((0, 1), (1, 1), (2, 1), (3, 1)), 4),
    "J": _rotations(((0, 0), (0, 1), (1, 1), (2, 1)), 3),
    "L": _rotations(((2, 0), (0, 1), (1, 1), (2, 1)), 3),
    "O": (((1, 0), (2, 0), (1, 1), (2, 1)),) * 4,
    "S": _rotations(((1, 0), (2, 0), (0, 1), (1, 1)), 3),
    "T": _rotations(((1, 0), (0, 1), (1, 1), (2, 1)), 3),
    "Z": _rotations(((0, 0), (1, 0), (1, 1), (2, 1)), 3),
}

# Standard SRS offsets use upward-positive y; convert them when applying.
_JLSTZ_KICKS = {
    (0, 1): ((0, 0), (-1, 0), (-1, 1), (0, -2), (-1, -2)),
    (1, 0): ((0, 0), (1, 0), (1, -1), (0, 2), (1, 2)),
    (1, 2): ((0, 0), (1, 0), (1, -1), (0, 2), (1, 2)),
    (2, 1): ((0, 0), (-1, 0), (-1, 1), (0, -2), (-1, -2)),
    (2, 3): ((0, 0), (1, 0), (1, 1), (0, -2), (1, -2)),
    (3, 2): ((0, 0), (-1, 0), (-1, -1), (0, 2), (-1, 2)),
    (3, 0): ((0, 0), (-1, 0), (-1, -1), (0, 2), (-1, 2)),
    (0, 3): ((0, 0), (1, 0), (1, 1), (0, -2), (1, -2)),
}
_I_KICKS = {
    (0, 1): ((0, 0), (-2, 0), (1, 0), (-2, -1), (1, 2)),
    (1, 0): ((0, 0), (2, 0), (-1, 0), (2, 1), (-1, -2)),
    (1, 2): ((0, 0), (-1, 0), (2, 0), (-1, 2), (2, -1)),
    (2, 1): ((0, 0), (1, 0), (-2, 0), (1, -2), (-2, 1)),
    (2, 3): ((0, 0), (2, 0), (-1, 0), (2, 1), (-1, -2)),
    (3, 2): ((0, 0), (-2, 0), (1, 0), (-2, -1), (1, 2)),
    (3, 0): ((0, 0), (1, 0), (-2, 0), (1, -2), (-2, 1)),
    (0, 3): ((0, 0), (-1, 0), (2, 0), (-1, 2), (2, -1)),
}


@dataclass(frozen=True)
class Piece:
    kind: str
    rotation: int
    x: int
    y: int

    def cells(self) -> tuple[tuple[int, int], ...]:
        return tuple((self.x + x, self.y + y)
                     for x, y in SHAPES[self.kind][self.rotation % 4])


class GameEngine:
    def __init__(self, rng: random.Random | None = None):
        self._rng = rng if rng is not None else random.Random()
        self._bag: list[str] = []
        self.board: list[list[str | None]] = self._empty_board()
        self.active: Piece | None = None
        self.next_kind = "T"
        self.score = 0
        self.lines = 0
        self.state = GameState.IDLE

    @staticmethod
    def _empty_board() -> list[list[str | None]]:
        return [[None] * WIDTH for _ in range(BOARD_HEIGHT)]

    @property
    def visible_board(self) -> list[list[str | None]]:
        return self.board[HIDDEN_ROWS:]

    @property
    def level(self) -> int:
        return self.lines // 10 + 1

    @property
    def gravity_ms(self) -> int:
        return max(100, 700 - (self.level - 1) * 60)

    def active_cells(self) -> tuple[tuple[int, int], ...]:
        return self.active.cells() if self.active is not None else ()

    def _draw_kind(self) -> str:
        if not self._bag:
            self._bag = list(SHAPES)
            self._rng.shuffle(self._bag)
        return self._bag.pop()

    def start(self) -> None:
        self.board = self._empty_board()
        self.active = None
        self.score = self.lines = 0
        self._bag.clear()
        self.state = GameState.RUNNING
        self.next_kind = self._draw_kind()
        self._spawn()

    def stop(self) -> None:
        if self.state in (GameState.RUNNING, GameState.PAUSED):
            self.state = GameState.STOPPED
            self.active = None

    def toggle_pause(self) -> None:
        if self.state is GameState.RUNNING:
            self.state = GameState.PAUSED
        elif self.state is GameState.PAUSED:
            self.state = GameState.RUNNING

    def _fits(self, piece: Piece) -> bool:
        return all(0 <= x < WIDTH and 0 <= y < BOARD_HEIGHT
                   and self.board[y][x] is None for x, y in piece.cells())

    def _spawn(self) -> None:
        # Spawn straddles the hidden and visible area so every shape is visible.
        candidate = Piece(self.next_kind, 0, (WIDTH - 4) // 2, HIDDEN_ROWS - 1)
        self.next_kind = self._draw_kind()
        if not self._fits(candidate):
            self.active = None
            self.state = GameState.GAME_OVER
        else:
            self.active = candidate

    def move(self, dx: int, dy: int) -> bool:
        if self.state is not GameState.RUNNING or self.active is None:
            return False
        if (dx, dy) not in ((-1, 0), (1, 0), (0, 1)):
            return False
        p = self.active
        candidate = Piece(p.kind, p.rotation, p.x + dx, p.y + dy)
        if not self._fits(candidate):
            return False
        self.active = candidate
        return True

    def rotate(self, clockwise: bool = True) -> bool:
        if self.state is not GameState.RUNNING or self.active is None:
            return False
        p = self.active
        rotation = (p.rotation + (1 if clockwise else -1)) % 4
        kicks = (((0, 0),) if p.kind == "O" else
                 (_I_KICKS if p.kind == "I" else _JLSTZ_KICKS)[p.rotation, rotation])
        for dx, dy in kicks:
            candidate = Piece(p.kind, rotation, p.x + dx, p.y - dy)
            if self._fits(candidate):
                self.active = candidate
                return True
        return False

    def tick(self) -> None:
        self.soft_drop()

    def soft_drop(self) -> None:
        if self.state is GameState.RUNNING and self.active is not None:
            if not self.move(0, 1):
                self._lock()

    def hard_drop(self) -> int:
        if self.state is not GameState.RUNNING or self.active is None:
            return 0
        distance = 0
        while self.move(0, 1):
            distance += 1
        self._lock()
        return distance

    def _lock(self) -> None:
        if self.active is None:
            return
        for x, y in self.active.cells():
            self.board[y][x] = self.active.kind
        self.active = None
        remaining = [row for row in self.board if any(cell is None for cell in row)]
        cleared = BOARD_HEIGHT - len(remaining)
        self.board = [[None] * WIDTH for _ in range(cleared)] + remaining
        self.lines += cleared
        self.score += cleared * 100
        if any(cell is not None for row in self.board[:HIDDEN_ROWS] for cell in row):
            self.state = GameState.GAME_OVER
        else:
            self._spawn()
