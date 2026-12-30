import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from intelligence import classic_nodes
from intelligence.classic_nodes import IsClosestToBall
from intelligence.bt_core import Status
from intelligence.strategies import StrategyManager, TeamStrategy
from foxsim.simulator.simulation import Simulation


class IntelligenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.simulation = Simulation()

    @classmethod
    def tearDownClass(cls):
        cls.simulation.shutdown()

    def test_builds_one_tree_per_robot(self):
        manager = StrategyManager(
            profile="aggressive",
            factory=TeamStrategy(
                enemy_goal_pos=(100.0, 0.0),
                ally_goal_x=20.0,
            ),
        )
        trees = manager.build_trees_for_team(self.simulation.blue_team.robots)

        self.assertEqual(set(trees), {0, 1, 2})
        self.assertIsNot(trees[0], trees[1])
        self.assertIsNot(trees[1], trees[2])

    def test_goalkeeper_is_not_attacker_candidate(self):
        goalkeeper = self.simulation.blue_team.robots[0]
        condition = IsClosestToBall()

        result = condition.tick(
            goalkeeper,
            self.simulation.ball,
            self.simulation.blue_team.robots,
            self.simulation.red_team.robots,
            1 / 60,
        )

        self.assertEqual(result, Status.FAILURE)

    def test_only_one_primary_attacker_per_team(self):
        for team, enemies, goal_x, own_x in (
                (self.simulation.blue_team, self.simulation.red_team, 160.0, 10.0),
                (self.simulation.red_team, self.simulation.blue_team, 10.0, 160.0)):
            strategy = TeamStrategy(enemy_goal_pos=(goal_x, 65.0), ally_goal_x=own_x)
            for robot in team.robots:
                strategy.board.refresh(
                    robot, self.simulation.ball, team.robots, enemies.robots)
            self.assertIn(strategy.board.primary_id, (1, 2))
            self.assertGreater(
                strategy.board.attack_direction[0] * (goal_x - own_x), 0.0)

    def test_classic_nodes_still_run(self):
        """Os nós fora das árvores atuais precisam continuar utilizáveis."""
        robot = self.simulation.blue_team.robots[1]
        goal = (160.0, 65.0)
        nodes = [
            classic_nodes.IsBallNearWall(), classic_nodes.IsClosestToBall(),
            classic_nodes.IsBallInGKZone(17.5), classic_nodes.IsNearWall(),
            classic_nodes.IsBallInDefenseZone(), classic_nodes.IsBallWithinDistance(),
            classic_nodes.IsTangledWithRobot(), classic_nodes.DefendGoalNode(),
            classic_nodes.InterceptBallNode(), classic_nodes.PushToGoalNode(goal),
            classic_nodes.ReverseNode(), classic_nodes.PotentialFieldAvoidNode(),
            classic_nodes.SupportAttackNode(17.5, goal),
            classic_nodes.SimplePushToGoalNode(goal),
        ]
        for node in nodes:
            with self.subTest(node=type(node).__name__):
                status = node.tick(
                    robot, self.simulation.ball, self.simulation.blue_team.robots,
                    self.simulation.red_team.robots, 1 / 60)
                self.assertIn(status, (Status.SUCCESS, Status.FAILURE, Status.RUNNING))

    def test_unknown_profile_is_rejected(self):
        with self.assertRaises(ValueError):
            StrategyManager(profile="inexistente")


if __name__ == "__main__":
    unittest.main()
