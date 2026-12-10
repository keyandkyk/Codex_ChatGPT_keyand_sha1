"""Qt-independent Tetris 1.0 rules, timing, scoring, and sound events."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto
import random


WIDTH = 10
HEIGHT = 20
HIDDEN_ROWS = 2
BOARD_HEIGHT = HEIGHT + HIDDEN_ROWS
PREVIEW_COUNT = 5
LOCK_DELAY_MS = 500
MAX_LOCK_RESETS = 15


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


@dataclass(frozen=True)
class ClearResult:
    lines: int
    spin: str | None
    points: int
    combo: int
    back_to_back: bool


class GameEngine:
    def __init__(self, rng: random.Random | None = None):
        self._rng = rng if rng is not None else random.Random()
        self._bag: list[str] = []
        self.board: list[list[str | None]] = self._empty_board()
        self.active: Piece | None = None
        self.next_queue: list[str] = []
        self.hold_kind: str | None = None
        self._hold_used = False
        self.score = 0
        self.lines = 0
        self.combo = -1
        self.back_to_back = False
        self.last_clear: ClearResult | None = None
        self.last_clear_text = ""
        self.state = GameState.IDLE
        self._events: list[str] = []
        self._reset_piece_timing()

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

    @property
    def next_kind(self) -> str:
        return self.next_queue[0] if self.next_queue else "T"

    @next_kind.setter
    def next_kind(self, kind: str) -> None:
        if kind not in SHAPES:
            raise ValueError(f"Unknown piece: {kind}")
        if self.next_queue:
            self.next_queue[0] = kind
        else:
            self.next_queue.append(kind)

    @property
    def can_hold(self) -> bool:
        return (self.state is GameState.RUNNING and self.active is not None
                and not self._hold_used)

    @property
    def grounded(self) -> bool:
        p = self.active
        return p is not None and not self._fits(Piece(p.kind, p.rotation, p.x, p.y + 1))

    def active_cells(self) -> tuple[tuple[int, int], ...]:
        return self.active.cells() if self.active is not None else ()

    def ghost_cells(self) -> tuple[tuple[int, int], ...]:
        if self.active is None:
            return ()
        p = self.active
        while self._fits(Piece(p.kind, p.rotation, p.x, p.y + 1)):
            p = Piece(p.kind, p.rotation, p.x, p.y + 1)
        return p.cells()

    def drain_events(self) -> list[str]:
        events, self._events = self._events, []
        return events

    def _draw_kind(self) -> str:
        if not self._bag:
            self._bag = list(SHAPES)
            self._rng.shuffle(self._bag)
        return self._bag.pop()

    def _fill_queue(self) -> None:
        while len(self.next_queue) < PREVIEW_COUNT:
            self.next_queue.append(self._draw_kind())

    def _reset_piece_timing(self) -> None:
        self._gravity_elapsed = 0
        self._lock_elapsed = 0
        self._lock_resets = 0
        self._last_rotation_kick: int | None = None

    def start(self) -> None:
        self.board = self._empty_board()
        self.active = None
        self.score = self.lines = 0
        self.combo = -1
        self.back_to_back = False
        self.last_clear = None
        self.last_clear_text = ""
        self.hold_kind = None
        self._hold_used = False
        self._bag.clear()
        self.next_queue.clear()
        self._events.clear()
        self.state = GameState.RUNNING
        self._spawn()

    def stop(self) -> None:
        if self.state in (GameState.RUNNING, GameState.PAUSED):
            self.state = GameState.STOPPED
            self.active = None
            self._events.clear()

    def toggle_pause(self) -> None:
        if self.state is GameState.RUNNING:
            self.state = GameState.PAUSED
        elif self.state is GameState.PAUSED:
            self.state = GameState.RUNNING

    def _fits(self, piece: Piece) -> bool:
        return all(0 <= x < WIDTH and 0 <= y < BOARD_HEIGHT
                   and self.board[y][x] is None for x, y in piece.cells())

    def _spawn(self, kind: str | None = None) -> None:
        if kind is None:
            self._fill_queue()
            kind = self.next_queue.pop(0)
            self._fill_queue()
        self._reset_piece_timing()
        # Spawn straddles the hidden and visible area so every shape is visible.
        candidate = Piece(kind, 0, (WIDTH - 4) // 2, HIDDEN_ROWS - 1)
        if not self._fits(candidate):
            self.active = None
            self.state = GameState.GAME_OVER
        else:
            self.active = candidate

    def hold(self) -> bool:
        if not self.can_hold:
            return False
        outgoing = self.active.kind
        incoming = self.hold_kind
        self.hold_kind = outgoing
        self._hold_used = True
        self._spawn(incoming)
        self._events.append("hold")
        return True

    def _reset_lock_after_input(self, was_grounded: bool) -> None:
        if was_grounded and self._lock_resets < MAX_LOCK_RESETS:
            self._lock_elapsed = 0
            self._lock_resets += 1

    def move(self, dx: int, dy: int) -> bool:
        if self.state is not GameState.RUNNING or self.active is None:
            return False
        if (dx, dy) not in ((-1, 0), (1, 0), (0, 1)):
            return False
        p = self.active
        candidate = Piece(p.kind, p.rotation, p.x + dx, p.y + dy)
        if not self._fits(candidate):
            return False
        was_grounded = self.grounded
        self.active = candidate
        self._last_rotation_kick = None
        if dx:
            self._reset_lock_after_input(was_grounded)
        elif self._lock_resets < MAX_LOCK_RESETS:
            # An ordinary descent starts a fresh landing delay. After the
            # reset budget is exhausted, keep the elapsed lock time even
            # across floor kicks and landings so rotating cannot bypass it.
            self._lock_elapsed = 0
        return True

    def rotate(self, clockwise: bool = True) -> bool:
        if self.state is not GameState.RUNNING or self.active is None:
            return False
        p = self.active
        rotation = (p.rotation + (1 if clockwise else -1)) % 4
        kicks = (((0, 0),) if p.kind == "O" else
                 (_I_KICKS if p.kind == "I" else _JLSTZ_KICKS)[p.rotation, rotation])
        for kick_index, (dx, dy) in enumerate(kicks):
            candidate = Piece(p.kind, rotation, p.x + dx, p.y - dy)
            if self._fits(candidate):
                was_grounded = self.grounded
                self.active = candidate
                self._last_rotation_kick = kick_index
                self._reset_lock_after_input(was_grounded)
                return True
        return False

    def tick(self, elapsed_ms: int | None = None) -> None:
        """Advance active play time; paused time and input never accelerate it.

        The Qt UI supplies elapsed milliseconds from a monotonic clock. With no
        argument, advance one gravity interval (convenient for simple clients).
        """
        remaining = self.gravity_ms if elapsed_ms is None else max(0, elapsed_ms)
        while remaining > 0 and self.state is GameState.RUNNING and self.active is not None:
            if self.grounded:
                step = min(remaining, LOCK_DELAY_MS - self._lock_elapsed)
                self._lock_elapsed += step
                remaining -= step
                if self._lock_elapsed >= LOCK_DELAY_MS:
                    self._lock()
            else:
                step = min(remaining, self.gravity_ms - self._gravity_elapsed)
                self._gravity_elapsed += step
                remaining -= step
                if self._gravity_elapsed >= self.gravity_ms:
                    self._gravity_elapsed = 0
                    self.move(0, 1)

    def soft_drop(self) -> bool:
        if self.move(0, 1):
            self.score += 1
            self._events.append("soft_drop")
            return True
        return False

    def hard_drop(self) -> int:
        if self.state is not GameState.RUNNING or self.active is None:
            return 0
        distance = 0
        while self.move(0, 1):
            distance += 1
        self.score += distance * 2
        self._events.append("hard_drop")
        self._lock()
        return distance

    def _spin_kind(self) -> str | None:
        p = self.active
        if p is None or p.kind != "T" or self._last_rotation_kick is None:
            return None

        def occupied(x: int, y: int) -> bool:
            return not (0 <= x < WIDTH and 0 <= y < BOARD_HEIGHT) or self.board[y][x] is not None

        corners = [occupied(p.x + dx, p.y + dy)
                   for dx, dy in ((0, 0), (2, 0), (0, 2), (2, 2))]
        if sum(corners) < 3:
            return None
        front = ((0, 1), (1, 3), (2, 3), (0, 2))[p.rotation % 4]
        if all(corners[index] for index in front) or self._last_rotation_kick == 4:
            return "full"
        return "mini"

    def _award_clear(self, cleared: int, spin: str | None) -> None:
        level = self.level  # The level before this clear supplies the multiplier.
        if spin == "full":
            base = (400, 800, 1200, 1600)[cleared]
        elif spin == "mini":
            base = (100, 200, 400)[cleared]
        else:
            base = (0, 100, 300, 500, 800)[cleared]
        difficult = cleared > 0 and (cleared == 4 or spin is not None)
        bonus_b2b = difficult and self.back_to_back
        if bonus_b2b:
            base = base * 3 // 2
        if cleared:
            self.combo += 1
            self.back_to_back = difficult
        else:
            self.combo = -1
            # A lock without a clear does not break the back-to-back chain.
        points = base * level + (50 * self.combo * level if self.combo > 0 else 0)
        self.score += points
        self.lines += cleared
        self.last_clear = ClearResult(cleared, spin, points, self.combo, bonus_b2b)
        if cleared or spin:
            name = ("T스핀" if spin == "full" else "T스핀 미니" if spin == "mini"
                    else "테트리스" if cleared == 4 else "줄 삭제")
            details = [name]
            if cleared:
                details.append(f"{cleared}줄")
            if bonus_b2b:
                details.append("백투백")
            if self.combo > 0:
                details.append(f"{self.combo} 콤보")
            self.last_clear_text = " · ".join(details) + f"  +{points:,}"
        else:
            self.last_clear_text = ""

    def _lock(self) -> None:
        if self.active is None:
            return
        spin = self._spin_kind()
        for x, y in self.active.cells():
            self.board[y][x] = self.active.kind
        self.active = None
        remaining = [row for row in self.board if any(cell is None for cell in row)]
        cleared = BOARD_HEIGHT - len(remaining)
        self.board = [[None] * WIDTH for _ in range(cleared)] + remaining
        self._award_clear(cleared, spin)
        if cleared:
            self._events.append(f"clear_{cleared}")
        self._hold_used = False
        if any(cell is not None for row in self.board[:HIDDEN_ROWS] for cell in row):
            self.state = GameState.GAME_OVER
        else:
            self._spawn()
