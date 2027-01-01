import csv
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).parents[1] / "experiments"))

import batch
from foxsim.simulator.rules import rules
from foxsim.simulator.rules.rules import Decisions, GameState


class BatchTests(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch.object(rules, "TIMER_PARTY", 15.0)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_schedule_pairs_seeds_when_swapping_sides(self):
        self.assertEqual(batch.schedule(3, 5, False), [(5, False), (6, False), (7, False)])
        self.assertEqual(batch.schedule(4, 5, True),
                         [(5, False), (5, True), (6, False), (6, True)])
        for matches, swap in ((3, True), (0, False)):
            with self.assertRaises(ValueError):
                batch.schedule(matches, 0, swap)

    def test_csv_has_one_row_per_match_and_repeats(self):
        def run(path):
            with mock.patch("pygame.display.flip", side_effect=AssertionError("renderizou")), \
                    mock.patch("builtins.print"):
                batch.main(["--matches", "2", "--swap-sides", "--seed", "3",
                            "--output", str(path)])
            with open(path, encoding="utf-8") as file:
                return list(csv.DictReader(file))

        with tempfile.TemporaryDirectory() as folder:
            first, second = run(Path(folder) / "a.csv"), run(Path(folder) / "b.csv")
        self.assertEqual([row["side_a"] for row in first], ["left", "right"])
        self.assertEqual(list(first[0]), batch.COLUMNS)
        for row in first:
            self.assertGreaterEqual(int(row["steps"]), int(row["play_steps"]))
            self.assertAlmostEqual(
                float(row["possession_a"]) + float(row["possession_b"]), 1.0, places=3)
        for row in first + second:
            self.assertGreater(float(row.pop("wall_s")), 0.0)
        self.assertEqual(first, second)

    def test_autonomous_positioning_fills_cards_and_times(self):
        teams = [batch.load_strategy(f"intelligence.team:{name}Team")
                 for name in ("Balanced", "Defensive")]
        with mock.patch.object(rules, "TIMER_PARTY", 60.0):
            off = batch.run_match(*teams, seed=0)
            on = batch.run_match(*teams, seed=0, autonomous_positioning=True)
        self.assertEqual(set(on) | {"match", "strategy_a", "strategy_b"}, set(batch.COLUMNS))
        self.assertEqual((off["autonomous_positioning"], off["yellow_cards_a"],
                          off["positioning_s_a"]), (0, 0, ""))
        self.assertEqual(on["autonomous_positioning"], 1)
        for team in "ab":
            self.assertTrue(0.0 < on[f"positioning_s_{team}"] <= 8.0)

    def test_unknown_strategy_is_reported(self):
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit):
            batch.main(["--a", "intelligence.team:Nothing"])


class MeasurementTests(unittest.TestCase):
    def setUp(self):
        self.match = batch.Match(None, None, seed=0)
        self.addCleanup(self.match.shutdown)
        self.match.game_started = True
        self.match.arbitrator.start_match()
        for index in range(3):
            self.match.blue_team.robots[index].set_position(60.0, 25.0 + 40.0 * index)
            self.match.red_team.robots[index].set_position(110.0, 25.0 + 40.0 * index)

    def measure(self, x, y):
        self.match.ball.position = (x, y)
        self.match._measure_possession()
        return list(self.match.possession)

    def test_possession_stays_with_the_last_team_to_touch(self):
        self.assertEqual(self.measure(85.0, 45.0), [0, 0])     # Ninguém tocou ainda
        self.assertEqual(self.measure(66.5, 65.0), [1, 0])     # Azul toca
        self.assertEqual(self.measure(85.0, 45.0), [2, 0])     # Bola solta
        self.assertEqual(self.measure(103.5, 65.0), [2, 1])    # Vermelho toca
        self.match.blue_team.robots[1].set_position(97.0, 65.0)
        self.assertEqual(self.measure(103.5, 65.0), [2, 2])    # Disputa: não muda

    def test_fouls_belong_to_the_offender_and_exclude_impasses(self):
        referee = self.match.arbitrator
        self.match._owner = 0
        referee._decide("PENALTY", referee.allies, "Time B: empurrão na própria área")
        self.match.handle_arbitrator_decision(Decisions.PENALTY_ALLY)
        self.assertEqual(self.match.fouls["penalties"], [0, 1])
        self.assertIsNone(self.match._owner)
        self.assertEqual(referee.state, GameState.STOP)
        referee._decide("GOALKICK", referee.allies, "Impasse na área")
        self.match.handle_arbitrator_decision(Decisions.GOALKICK_ALLY)
        self.assertEqual(self.match.fouls["goal_kicks"], [0, 0])
        self.assertEqual(self.match.impasses, 1)


if __name__ == "__main__":
    unittest.main()
