"""Regression tests for game rules, independent of Qt and a display server."""

import random
import unittest

from tetris_engine import BOARD_HEIGHT, HEIGHT, HIDDEN_ROWS, WIDTH, SHAPES
from tetris_engine import GameEngine, GameState, Piece, LOCK_DELAY_MS, MAX_LOCK_RESETS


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

    def test_multiline_clear_has_guideline_score(self):
        for count in range(1, 5):
            with self.subTest(count=count):
                self.game.start()
                self._prepare_clear(count)
                self.game.hard_drop()
                self.assertEqual(self.game.lines, count)
                self.assertEqual(self.game.score, (0, 100, 300, 500, 800)[count])
                self.assertEqual(self.game.drain_events(), ["hard_drop", f"clear_{count}"])
                self.assertEqual(sum(cell is not None for row in self.game.board for cell in row), 4 - count)

    def test_compaction_preserves_rows_and_cells(self):
        self._prepare_clear(2)
        self.game.board[BOARD_HEIGHT - 3][0] = "Z"
        self.game.hard_drop()
        self.assertEqual(self.game.board[-1][0], "Z")
        self.assertEqual(self.game.board[-1][5], "I")
        self.assertTrue(all(cell is None for row in self.game.board[:2] for cell in row))

    def test_consecutive_tetrises_receive_b2b_and_combo_bonus(self):
        self._prepare_clear(4)
        self.game.hard_drop()
        self._prepare_clear(4)
        self.game.hard_drop()
        self.assertEqual(self.game.score, 800 + 1200 + 50)
        self.assertEqual(self.game.lines, 8)
        self.assertTrue(self.game.last_clear.back_to_back)
        self.assertEqual(self.game.last_clear.combo, 1)

    def test_drops_award_points_only_for_travelled_cells(self):
        self.assertTrue(self.game.soft_drop())
        distance = self.game.hard_drop()
        self.assertGreater(distance, 0)
        self.assertEqual(self.game.score, 1 + distance * 2)
        self.assertEqual(self.game.drain_events(), ["soft_drop", "hard_drop"])
        self.assertEqual(self.game.lines, 0)
        self.assertEqual(sum(cell is not None for row in self.game.board for cell in row), 4)

    def test_tick_waits_for_lock_delay_at_floor(self):
        self.game.active = Piece("O", 0, 3, BOARD_HEIGHT - 2)
        self.game.tick(LOCK_DELAY_MS - 1)
        self.assertTrue(all(cell is None for row in self.game.board for cell in row))
        self.game.tick(1)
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


    def test_preview_has_five_and_moves_with_bag(self):
        queue = self.game.next_queue[:]
        self.assertEqual(len(queue), 5)
        self.game.hard_drop()
        self.assertEqual(self.game.active.kind, queue[0])
        self.assertEqual(self.game.next_queue[:4], queue[1:])
        self.assertEqual(len(self.game.next_queue), 5)

    def test_hold_is_once_per_piece_and_resets_orientation_on_swap(self):
        self.game.active = Piece("T", 2, 1, 8)
        queue = self.game.next_queue[:]
        self.assertTrue(self.game.hold())
        self.assertEqual(self.game.hold_kind, "T")
        self.assertEqual(self.game.active.kind, queue[0])
        self.assertEqual(self.game.next_queue[:4], queue[1:])
        self.assertFalse(self.game.can_hold)
        snapshot = (self.game.active, self.game.next_queue[:], self.game.hold_kind)
        self.assertFalse(self.game.hold())
        self.assertEqual((self.game.active, self.game.next_queue, self.game.hold_kind), snapshot)
        self.game.hard_drop()
        self.assertTrue(self.game.can_hold)
        outgoing = self.game.active.kind
        queue = self.game.next_queue[:]
        self.assertTrue(self.game.hold())
        self.assertEqual(self.game.active, Piece("T", 0, 3, HIDDEN_ROWS - 1))
        self.assertEqual(self.game.hold_kind, outgoing)
        self.assertEqual(self.game.next_queue, queue)

    def test_hold_blocked_spawn_is_game_over(self):
        self.game.hold_kind = "I"
        self.game.board[2][3] = "J"
        self.assertTrue(self.game.hold())
        self.assertEqual(self.game.state, GameState.GAME_OVER)
        self.assertIsNone(self.game.active)
        self.assertFalse(self.game.can_hold)

    def test_hold_ignores_idle_pause_stop_and_game_over(self):
        for state in (GameState.IDLE, GameState.PAUSED, GameState.STOPPED, GameState.GAME_OVER):
            self.game.state = state
            before = (self.game.active, self.game.hold_kind, self.game.next_queue[:])
            self.assertFalse(self.game.hold())
            self.assertFalse(self.game.can_hold)
            self.assertEqual((self.game.active, self.game.hold_kind, self.game.next_queue), before)

    def test_restart_resets_hold_combo_rotation_and_events(self):
        self.game.hold()
        self.game.soft_drop()
        self.game.combo = 3
        self.game.back_to_back = True
        self.game.start()
        self.assertIsNone(self.game.hold_kind)
        self.assertTrue(self.game.can_hold)
        self.assertEqual(self.game.combo, -1)
        self.assertFalse(self.game.back_to_back)
        self.assertIsNone(self.game.last_clear)
        self.assertEqual(self.game.last_clear_text, "")
        self.assertEqual(self.game.drain_events(), [])

    def test_ghost_respects_obstacle_and_does_not_mutate(self):
        self.game.active = Piece("T", 0, 3, 4)
        self.game.board[17][4] = "I"
        before = (self.game.active, self.game.score, self.game.next_queue[:])
        ghost = self.game.ghost_cells()
        self.assertEqual(ghost, Piece("T", 0, 3, 15).cells())
        self.assertEqual((self.game.active, self.game.score, self.game.next_queue), before)
        self.game.hard_drop()
        for x, y in ghost:
            self.assertEqual(self.game.board[y][x], "T")
        self.game.stop()
        self.assertEqual(self.game.ghost_cells(), ())

    def test_gravity_is_silent_and_never_awards_drop_points(self):
        before = self.game.active.y
        self.game.tick(self.game.gravity_ms - 1)
        self.assertEqual(self.game.active.y, before)
        self.game.tick(1)
        self.assertEqual(self.game.active.y, before + 1)
        self.assertEqual(self.game.score, 0)
        self.assertEqual(self.game.drain_events(), [])

    def test_blocked_soft_drop_does_not_lock_score_or_sound(self):
        self.game.active = Piece("O", 0, 3, BOARD_HEIGHT - 2)
        for _ in range(30):
            self.assertFalse(self.game.soft_drop())
        self.assertEqual(self.game.score, 0)
        self.assertEqual(self.game.drain_events(), [])
        self.assertTrue(all(cell is None for row in self.game.board for cell in row))

    def test_failed_and_successful_inputs_reset_lock_appropriately(self):
        self.game.active = Piece("O", 0, -1, BOARD_HEIGHT - 2)
        self.game.tick(400)
        self.assertFalse(self.game.move(-1, 0))
        self.game.tick(99)
        self.assertTrue(self.game.move(1, 0))
        self.game.tick(499)
        self.assertTrue(all(cell is None for row in self.game.board for cell in row))
        self.game.tick(1)
        self.assertEqual(self.game.board[-1][1:3], ["O", "O"])

    def test_lock_reset_budget_cannot_be_extended_indefinitely(self):
        self.game.active = Piece("O", 0, 3, BOARD_HEIGHT - 2)
        for index in range(MAX_LOCK_RESETS):
            self.game.tick(499)
            self.assertTrue(self.game.move(1 if index % 2 == 0 else -1, 0))
        self.game.tick(499)
        self.assertTrue(self.game.move(-1, 0))
        self.game.tick(1)
        self.assertEqual(sum(cell is not None for row in self.game.board for cell in row), 4)

    def test_floor_kick_and_descent_cannot_bypass_exhausted_lock_budget(self):
        self.game.active = Piece("I", 0, 3, BOARD_HEIGHT - 2)
        for index in range(MAX_LOCK_RESETS):
            self.assertTrue(self.game.move(1 if index % 2 == 0 else -1, 0))
        self.game.tick(499)
        self.assertTrue(self.game.rotate())  # Floor kick raises the I.
        self.assertTrue(self.game.rotate())  # Horizontal I is now airborne.
        self.assertFalse(self.game.grounded)
        self.assertTrue(self.game.soft_drop())
        self.assertTrue(self.game.grounded)
        self.game.tick(1)
        self.assertEqual(sum(cell is not None for row in self.game.board for cell in row), 4)

    def test_rotation_also_resets_grounded_delay(self):
        self.game.active = Piece("T", 0, 3, BOARD_HEIGHT - 2)
        self.game.tick(499)
        self.assertTrue(self.game.rotate())
        self.game.tick(499)
        self.assertTrue(all(cell is None for row in self.game.board for cell in row))
        self.game.tick(1)
        self.assertEqual(sum(cell is not None for row in self.game.board for cell in row), 4)

    def test_pause_freezes_lock_and_gravity_clocks(self):
        self.game.tick(600)
        before = self.game.active
        self.game.toggle_pause()
        self.game.tick(10000)
        self.game.toggle_pause()
        self.game.tick(99)
        self.assertEqual(self.game.active, before)
        self.game.tick(1)
        self.assertEqual(self.game.active.y, before.y + 1)
        self.game.active = Piece("O", 0, 3, BOARD_HEIGHT - 2)
        self.game.tick(400)
        self.game.toggle_pause()
        self.game.tick(10000)
        self.game.toggle_pause()
        self.game.tick(99)
        self.assertTrue(all(cell is None for row in self.game.board for cell in row))
        self.game.tick(1)
        self.assertEqual(self.game.board[-1][4:6], ["O", "O"])

    def test_landing_has_full_delay_even_after_gravity_step(self):
        self.game.active = Piece("O", 0, 3, BOARD_HEIGHT - 3)
        self.game.tick(self.game.gravity_ms + 499)
        self.assertTrue(self.game.grounded)
        self.assertTrue(all(cell is None for row in self.game.board for cell in row))
        self.game.tick(1)
        self.assertEqual(self.game.board[-1][4:6], ["O", "O"])

    def _prepare_t_spin(self, lines=0, mini=False):
        self.game.board = [[None] * WIDTH for _ in range(BOARD_HEIGHT)]
        y = BOARD_HEIGHT - 3
        self.game.active = Piece("T", 3, 3, y)
        if lines >= 1:
            self.game.board[y + 1] = ["J"] * WIDTH
            for x in (3, 4, 5):
                self.game.board[y + 1][x] = None
        if lines >= 2:
            self.game.board[y] = ["J"] * WIDTH
            self.game.board[y][4] = None
        self.game.board[y][3] = "J"
        self.game.board[y + 2][3] = "J"
        self.game.board[y + 2 if mini else y][5] = "J"
        self.assertTrue(self.game.rotate())
        self.assertEqual(self.game.active, Piece("T", 0, 3, y))

    def test_full_t_spin_zero_single_double(self):
        for lines, points in ((0, 400), (1, 800), (2, 1200)):
            with self.subTest(lines=lines):
                self.game.start()
                self._prepare_t_spin(lines)
                self.assertEqual(self.game.hard_drop(), 0)
                self.assertEqual(self.game.last_clear.spin, "full")
                self.assertEqual(self.game.last_clear.lines, lines)
                self.assertEqual(self.game.score, points)
                self.assertIn("T스핀", self.game.last_clear_text)

    def test_mini_t_spin_zero_and_single(self):
        for lines, points in ((0, 100), (1, 200)):
            with self.subTest(lines=lines):
                self.game.start()
                self._prepare_t_spin(lines, mini=True)
                self.game.hard_drop()
                self.assertEqual(self.game.last_clear.spin, "mini")
                self.assertEqual(self.game.score, points)

    def test_t_shape_without_last_rotation_is_not_spin(self):
        self._prepare_t_spin(1)
        self.game._last_rotation_kick = None
        self.game.hard_drop()
        self.assertIsNone(self.game.last_clear.spin)
        self.assertEqual(self.game.score, 100)

    def test_failed_inputs_do_not_erase_successful_spin(self):
        self._prepare_t_spin(1)
        self.assertFalse(self.game.move(-1, 0))
        self.assertFalse(self.game.soft_drop())
        self.game.hard_drop()
        self.assertEqual(self.game.last_clear.spin, "full")

    def test_positive_drop_erases_rotation_marker(self):
        self.game.active = Piece("T", 3, 3, 15)
        self.assertTrue(self.game.rotate())
        self.assertIsNotNone(self.game._last_rotation_kick)
        self.assertTrue(self.game.soft_drop())
        self.assertIsNone(self.game._last_rotation_kick)

    def test_successful_horizontal_move_erases_rotation_marker(self):
        self.game.active = Piece("T", 3, 3, 15)
        self.game.rotate()
        self.assertTrue(self.game.move(1, 0))
        self.assertIsNone(self.game._last_rotation_kick)

    def test_two_corners_do_not_qualify_for_spin(self):
        self._prepare_t_spin()
        self.game.board[-1][3] = None
        self.game.board[-1][4] = "J"  # Keep the piece grounded.
        self.game.hard_drop()
        self.assertIsNone(self.game.last_clear.spin)
        self.assertEqual(self.game.score, 0)

    def test_fifth_srs_kick_promotes_mini_to_full(self):
        y = BOARD_HEIGHT - 3
        self.game.board = [[None] * WIDTH for _ in range(BOARD_HEIGHT)]
        for x, row in ((3, y), (5, y), (3, y + 2), (4, y - 2)):
            self.game.board[row][x] = "J"
        self.game.active = Piece("T", 0, 4, y - 2)
        self.assertTrue(self.game.rotate())
        self.assertEqual(self.game.active, Piece("T", 1, 3, y))
        self.assertEqual(self.game._last_rotation_kick, 4)
        self.assertEqual(self.game.hard_drop(), 0)
        self.assertEqual(self.game.last_clear.spin, "full")
        self.assertEqual(self.game.score, 400)

    def test_t_spin_triple_via_actual_srs_fifth_kick(self):
        y = BOARD_HEIGHT - 3
        self.game.board = [[None] * WIDTH for _ in range(BOARD_HEIGHT)]
        for row in range(y, BOARD_HEIGHT):
            self.game.board[row] = ["J"] * WIDTH
            self.game.board[row][4] = None
        self.game.board[y + 1][5] = None
        self.game.board[y - 2][4] = "J"
        self.game.active = Piece("T", 0, 4, y - 2)
        self.assertTrue(self.game.rotate())
        self.assertEqual(self.game.active, Piece("T", 1, 3, y))
        self.assertEqual(self.game.hard_drop(), 0)
        self.assertEqual(self.game.last_clear.spin, "full")
        self.assertEqual(self.game.last_clear.lines, 3)
        self.assertEqual(self.game.score, 1600)
        self.assertEqual(self.game.drain_events(), ["hard_drop", "clear_3"])

    def test_elapsed_steps_and_single_tick_are_equivalent(self):
        other = GameEngine(random.Random(1234))
        other.start()
        self.game.tick(16723)
        for _ in range(1045):
            other.tick(16)
        other.tick(3)
        self.assertEqual(self.game.board, other.board)
        self.assertEqual(self.game.active, other.active)
        self.assertEqual(self.game.next_queue, other.next_queue)
        self.assertEqual(self.game.score, other.score)
        self.assertEqual(self.game._lock_elapsed, other._lock_elapsed)
        self.assertEqual(self.game._gravity_elapsed, other._gravity_elapsed)

    def test_no_clear_breaks_combo_but_preserves_back_to_back(self):
        self._prepare_clear(4)
        self.game.hard_drop()
        self.game.active = Piece("O", 0, 3, BOARD_HEIGHT - 2)
        self.game.hard_drop()
        self.assertTrue(self.game.back_to_back)
        self.assertEqual(self.game.combo, -1)
        self._prepare_clear(4)
        self.game.hard_drop()
        self.assertEqual(self.game.last_clear.points, 1200)
        self.assertEqual(self.game.last_clear.combo, 0)

    def test_ordinary_clear_breaks_back_to_back(self):
        self._prepare_clear(4)
        self.game.hard_drop()
        self._prepare_clear(1)
        self.game.hard_drop()
        self.assertFalse(self.game.back_to_back)
        self.assertEqual(self.game.last_clear.points, 150)
        self._prepare_clear(4)
        self.game.hard_drop()
        self.assertFalse(self.game.last_clear.back_to_back)
        self.assertEqual(self.game.last_clear.points, 900)

    def test_t_spin_and_tetris_share_b2b_chain(self):
        self._prepare_clear(4)
        self.game.hard_drop()
        self._prepare_t_spin(1)
        self.game.hard_drop()
        self.assertEqual(self.game.last_clear.points, 1200 + 50)
        self.assertTrue(self.game.last_clear.back_to_back)

    def test_clear_uses_level_before_crossing_level_boundary(self):
        self.game.lines = 9
        self._prepare_clear(1)
        self.game.hard_drop()
        self.assertEqual((self.game.score, self.game.level), (100, 2))
        self._prepare_clear(1)
        self.game.hard_drop()
        self.assertEqual(self.game.last_clear.points, (100 + 50) * 2)

    def test_sound_events_are_consumed_once(self):
        self.game.soft_drop()
        self.assertEqual(self.game.drain_events(), ["soft_drop"])
        self.assertEqual(self.game.drain_events(), [])
        self.game.toggle_pause()
        self.game.soft_drop()
        self.game.hard_drop()
        self.assertEqual(self.game.drain_events(), [])


if __name__ == "__main__":
    unittest.main()
