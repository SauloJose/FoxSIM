import os
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from foxsim.simulator.rules.rules import MatchPhase
from foxsim.simulator.simulation import Simulation
from foxsim.simulator.strategy import Strategy, create_strategy


class Recorder(Strategy):
    """Estratégia de teste: guarda o que recebeu."""
    def __init__(self, team):
        super().__init__(team)
        self.calls = []

    def step(self, robots, opponents, ball, dt):
        self.calls.append((robots, opponents, ball, dt))


class StrategyCreationTests(unittest.TestCase):
    def test_only_strategy_classes_are_accepted(self):
        info = mock.Mock()
        info.name = "BLUE"
        for invalid in (object, Recorder(info), "pacote.modulo:Time"):
            with self.subTest(invalid=invalid), self.assertRaisesRegex(TypeError, "BLUE"):
                create_strategy(invalid, info)

    def test_step_is_mandatory(self):
        class Incomplete(Strategy):
            pass

        with self.assertRaises(TypeError):
            create_strategy(Incomplete, None)

    def test_each_team_uses_its_own_class(self):
        class Other(Recorder):
            pass

        simulation = Simulation(blue_strategy=Recorder, red_strategy=Other)
        self.assertIs(type(simulation.blue_strategy), Recorder)
        self.assertIs(type(simulation.red_strategy), Other)


class StrategyContractTests(unittest.TestCase):
    def setUp(self):
        self.simulation = Simulation(blue_strategy=Recorder, red_strategy=Recorder)
        self.addCleanup(self.simulation.shutdown)

    def test_team_info(self):
        blue = self.simulation.blue_strategy.team
        red = self.simulation.red_strategy.team
        self.assertEqual((blue.name, blue.attack_sign), ("BLUE", 1))
        self.assertEqual((red.name, red.attack_sign), ("RED", -1))
        self.assertLess(blue.own_goal[0], blue.enemy_goal[0])
        self.assertEqual(blue.own_goal, red.enemy_goal)
        self.assertEqual(red.own_goal, blue.enemy_goal)
        self.assertEqual([r.id_robot for r in blue.robots], [0, 1, 2])

    def test_strategies_are_created_again_when_the_teams_change_sides(self):
        simulation = self.simulation
        first = simulation.blue_strategy
        simulation.game_started = True
        simulation.arbitrator.start_match()
        simulation._step(1 / 60)
        self.assertIs(simulation.blue_strategy, first)

        simulation.arbitrator._next_period(MatchPhase.SECOND_HALF, 300)
        simulation._step(1 / 60)
        blue, red = simulation.blue_strategy.team, simulation.red_strategy.team
        self.assertIsNot(simulation.blue_strategy, first)
        self.assertEqual((blue.name, blue.attack_sign), ("BLUE", -1))
        self.assertEqual((red.name, red.attack_sign), ("RED", 1))
        self.assertEqual(blue.own_goal, first.team.enemy_goal)
        self.assertEqual(blue.enemy_goal, first.team.own_goal)
        self.assertEqual(red.own_goal, first.team.own_goal)

        simulation.reset()
        simulation._step(1 / 60)
        self.assertEqual(simulation.blue_strategy.team.attack_sign, 1)

    def test_step_runs_only_with_ball_in_play(self):
        self.simulation._step(1 / 60)
        self.assertEqual(self.simulation.blue_strategy.calls, [])

        self.simulation.game_started = True
        self.simulation.arbitrator.start_match()
        self.simulation.blue_team.robots[2].active = False
        self.simulation._step(1 / 60)
        robots, opponents, ball, _ = self.simulation.blue_strategy.calls[0]
        self.assertEqual([r.id_robot for r in robots], [0, 1])
        self.assertEqual(opponents, self.simulation.red_team.robots)
        self.assertIs(ball, self.simulation.ball)

        self.simulation.arbitrator.stop()
        self.simulation._step(1 / 60)
        self.assertEqual(len(self.simulation.blue_strategy.calls), 1)

    def test_team_without_strategy_stays_still(self):
        simulation = Simulation(blue_strategy=None, red_strategy=None)
        simulation.game_started = True
        simulation.arbitrator.start_match()
        before = [tuple(bot.position) for bot in simulation.bots]
        for _ in range(30):
            simulation._step(1 / 60)
        self.assertEqual([tuple(bot.position) for bot in simulation.bots], before)


if __name__ == "__main__":
    unittest.main()
