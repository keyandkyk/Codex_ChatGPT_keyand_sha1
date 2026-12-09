"""Regression tests for game rules, independent of Qt and a display server."""

import random
import unittest

from tetris_engine import BOARD_HEIGHT, HEIGHT, HIDDEN_ROWS, WIDTH, SHAPES
from tetris_engine import GameEngine, GameState, Piece


class EngineTests(unittest.TestCase):
    def setUp(self):
        self.game = GameEngine(random.Random(1234))
        self.game.start()

    def test_board_and_seven_bag(self):
        self.assertEqual(len(self.game.visible_board), HEIGHT)
        self.assertEqual(len(self.game.board), HEIGHT + HIDDEN_ROWS)
        kinds = []
        for _ in range(14):
            kinds.append(self.game.active.kind)
            self.game.hard_drop()
            # Remove the stack so this test isolates the randomizer.
            self.game.board = [[None] * WIDTH for _ in range(BOARD_HEIGHT)]
        self.assertEqual(set(kinds[:7]), set(SHAPES))
        self.assertEqual(set(kinds[7:]), set(SHAPES))

    def test_deterministic_randomizer(self):
        other = GameEngine(random.Random(1234))
        other.start()
        for _ in range(10):
            self.assertEqual(self.game.active, other.active)
            self.assertEqual(self.game.next_kind, other.next_kind)
            self.game.hard_drop()
            other.hard_drop()

    def test_walls_and_stack_collision(self):
        self.game.active = Piece("O", 0, -1, 4)
        self.assertFalse(self.game.move(-1, 0))
        self.assertTrue(self.game.move(1, 0))
        self.game.board[6][1] = "I"
        before = self.game.active
        self.assertFalse(self.game.move(0, 1))
        self.assertEqual(self.game.active, before)
        self.game.active = Piece("O", 0, 7, 4)
        self.assertFalse(self.game.move(1, 0))

    def test_input_cannot_teleport_or_move_upward(self):
        before = self.game.active
        for delta in ((2, 0), (0, -1), (0, 2), (1, 1)):
            self.assertFalse(self.game.move(*delta))
            self.assertEqual(self.game.active, before)

    def test_four_rotations_and_reverse(self):
        for kind in SHAPES:
            with self.subTest(kind=kind):
                self.game.active = Piece(kind, 0, 3, 5)
                original = self.game.active
                for _ in range(4):
                    self.assertTrue(self.game.rotate())
                self.assertEqual(self.game.active, original)
                self.assertTrue(self.game.rotate(False))
                self.assertTrue(self.game.rotate(True))
                self.assertEqual(self.game.active, original)

    def test_wall_kicks(self):
        self.game.active = Piece("T", 1, -1, 5)
        self.assertTrue(self.game.rotate(False))
        self.assertEqual(self.game.active, Piece("T", 0, 0, 5))
        self.game.active = Piece("I", 1, -2, 5)
        self.assertTrue(self.game.rotate(False))
        self.assertEqual(self.game.active, Piece("I", 0, 0, 5))

    def test_floor_kicks(self):
        self.game.active = Piece("T", 0, 3, BOARD_HEIGHT - 2)
        self.assertTrue(self.game.rotate())
        self.assertEqual(self.game.active, Piece("T", 1, 2, BOARD_HEIGHT - 3))
        self.game.active = Piece("I", 0, 3, BOARD_HEIGHT - 2)
        self.assertTrue(self.game.rotate())
        self.assertEqual(self.game.active, Piece("I", 1, 4, BOARD_HEIGHT - 4))

    def test_blocked_rotation_preserves_piece(self):
        self.game.board = [["J"] * WIDTH for _ in range(BOARD_HEIGHT)]
        piece = Piece("T", 0, 3, 8)
        self.game.active = piece
        for x, y in piece.cells():
            self.game.board[y][x] = None
        self.assertFalse(self.game.rotate())
        self.assertEqual(self.game.active, piece)

    def _prepare_clear(self, count):
        self.game.board = [[None] * WIDTH for _ in range(BOARD_HEIGHT)]
        for y in range(BOARD_HEIGHT - count, BOARD_HEIGHT):
            self.game.board[y] = ["J"] * WIDTH
            self.game.board[y][5] = None
        self.game.active = Piece("I", 1, 3, BOARD_HEIGHT - 4)

    def test_multiline_clear_has_flat_score(self):
        for count in range(1, 5):
            with self.subTest(count=count):
                self.game.start()
                self._prepare_clear(count)
                self.game.hard_drop()
                self.assertEqual(self.game.lines, count)
                self.assertEqual(self.game.score, count * 100)
                self.assertEqual(sum(cell is not None for row in self.game.board for cell in row), 4 - count)

    def test_compaction_preserves_rows_and_cells(self):
        self._prepare_clear(2)
        self.game.board[BOARD_HEIGHT - 3][0] = "Z"
        self.game.hard_drop()
        self.assertEqual(self.game.board[-1][0], "Z")
        self.assertEqual(self.game.board[-1][5], "I")
        self.assertTrue(all(cell is None for row in self.game.board[:2] for cell in row))

    def test_consecutive_clears_do_not_receive_bonus(self):
        self._prepare_clear(4)
        self.game.hard_drop()
        self._prepare_clear(4)
        self.game.hard_drop()
        self.assertEqual(self.game.score, 800)
        self.assertEqual(self.game.lines, 8)

    def test_drops_do_not_award_points(self):
        self.game.soft_drop()
        self.assertGreater(self.game.hard_drop(), 0)
        self.assertEqual(self.game.score, 0)
        self.assertEqual(self.game.lines, 0)
        self.assertEqual(sum(cell is not None for row in self.game.board for cell in row), 4)

    def test_tick_locks_at_floor(self):
        self.game.active = Piece("O", 0, 3, BOARD_HEIGHT - 2)
        self.game.tick()
        self.assertEqual(self.game.board[-1][4:6], ["O", "O"])
        self.assertIsNotNone(self.game.active)

    def test_pause_resume_and_stop(self):
        self.game.toggle_pause()
        self.assertEqual(self.game.state, GameState.PAUSED)
        before = self.game.active
        self.game.tick()
        self.game.soft_drop()
        self.assertFalse(self.game.move(-1, 0))
        self.assertFalse(self.game.rotate())
        self.assertEqual(self.game.hard_drop(), 0)
        self.assertEqual(self.game.active, before)
        self.game.toggle_pause()
        self.assertEqual(self.game.state, GameState.RUNNING)
        self.assertTrue(self.game.move(0, 1))
        self.game.stop()
        self.assertEqual(self.game.state, GameState.STOPPED)
        self.assertIsNone(self.game.active)
        self.game.toggle_pause()
        self.game.tick()
        self.assertEqual(self.game.state, GameState.STOPPED)
        self.assertFalse(self.game.move(1, 0))
        self.assertFalse(self.game.rotate())

    def test_idle_and_game_over_ignore_gameplay(self):
        for state in (GameState.IDLE, GameState.GAME_OVER):
            self.game.state = state
            before = self.game.active
            self.game.tick()
            self.game.soft_drop()
            self.game.toggle_pause()
            self.assertFalse(self.game.move(0, 1))
            self.assertFalse(self.game.rotate())
            self.assertEqual(self.game.hard_drop(), 0)
            self.assertEqual(self.game.active, before)
            self.assertEqual(self.game.state, state)

    def test_hidden_cells_trigger_top_out(self):
        self.game.active = Piece("O", 0, 3, 0)
        self.game.board[2][4] = "J"
        self.game.tick()
        self.assertEqual(self.game.state, GameState.GAME_OVER)
        self.assertIsNone(self.game.active)

    def test_spawn_collision_triggers_game_over(self):
        self.game.next_kind = "I"
        self.game.board[2][3] = "J"
        self.game.active = Piece("O", 0, 6, BOARD_HEIGHT - 2)
        self.game.hard_drop()
        self.assertEqual(self.game.state, GameState.GAME_OVER)
        self.assertIsNone(self.game.active)

    def test_line_clear_resolves_hidden_cells_before_top_out(self):
        self.game.board[1] = ["J"] * WIDTH
        self.game.active = Piece("O", 0, 3, BOARD_HEIGHT - 2)
        self.game.hard_drop()
        self.assertEqual(self.game.state, GameState.RUNNING)
        self.assertEqual(self.game.lines, 1)

    def test_restart_resets_entire_game(self):
        self.game.score = 1200
        self.game.lines = 12
        self.game.board[-1][0] = "I"
        self.game.state = GameState.GAME_OVER
        self.game.start()
        self.assertEqual((self.game.score, self.game.lines, self.game.level), (0, 0, 1))
        self.assertEqual(self.game.state, GameState.RUNNING)
        self.assertIsNotNone(self.game.active)
        self.assertTrue(all(cell is None for row in self.game.board for cell in row))

    def test_level_and_gravity_floor(self):
        self.game.lines = 9
        self.assertEqual((self.game.level, self.game.gravity_ms), (1, 700))
        self.game.lines = 10
        self.assertEqual((self.game.level, self.game.gravity_ms), (2, 640))
        self.game.lines = 1000
        self.assertEqual(self.game.gravity_ms, 100)


if __name__ == "__main__":
    unittest.main()
