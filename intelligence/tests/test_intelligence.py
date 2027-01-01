import math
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
from intelligence.team import AggressiveTeam
from foxsim.config import PHYSICS_DT, POSITIONING_TOLERANCE
from foxsim.simulator.rules.rules import Decisions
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

    def test_field_players_go_around_their_own_area(self):
        """Dois defensores na área com a bola é pênalti: só o goleiro entra."""
        for goal_x, own_x in ((160.0, 10.0), (10.0, 160.0)):
            board = TeamStrategy(
                enemy_goal_pos=(goal_x, 65.0), ally_goal_x=own_x).board
            robot = self.simulation.blue_team.robots[1]
            home = (robot.x, robot.y)
            for start, target in (
                    ((-50.0, 50.0), (-50.0, -50.0)),   # De um lado ao outro
                    ((-70.0, 50.0), (-70.0, -50.0)),   # Pela linha de fundo
                    ((0.0, 0.0), (-65.0, 0.0)),        # Alvo dentro da área
                    ((-62.0, 5.0), (0.0, 0.0))):       # Já começa dentro
                with self.subTest(own_x=own_x, start=start, target=target):
                    x, y = board.x_at(start[0]), 65.0 + start[1]
                    goal = (board.x_at(target[0]), 65.0 + target[1])
                    was_inside = board.area_distance(x, y) < 5.0
                    for _ in range(400):
                        robot.body.position = (x, y)
                        robot.x, robot.y = x, y
                        nx, ny = board.route_around_area(robot, *goal)
                        step = math.dist((x, y), (nx, ny))
                        if step < 0.01:
                            break
                        ratio = min(1.0, 1.0 / step)
                        x, y = x + (nx - x) * ratio, y + (ny - y) * ratio
                        inside = board.area_distance(x, y) < 5.0
                        self.assertFalse(inside and not was_inside)
                        was_inside = inside
                    self.assertLess(
                        math.dist((x, y), board.outside_area(*goal)), 1.5)
            robot.body.position = home
            robot.x, robot.y = home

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

    def test_position_reaches_the_references_without_touching_the_ball(self):
        simulation = Simulation(AggressiveTeam, None, seed=0, autonomous_positioning=True)
        self.addCleanup(simulation.shutdown)
        referee, robots = simulation.arbitrator, simulation.blue_team.robots
        simulation.game_started = True
        referee.start_match()
        # O cobrador sai do outro lado da bola, no caminho direto até a referência.
        for robot, spot in zip(robots, ((30, 65), (140, 65), (70, 110))):
            robot.set_position(*spot)
        referee.reason = "teste"
        simulation.handle_arbitrator_decision(Decisions.FREE_KICK_ALLY)
        spots = referee.positioning.placement.spots
        while referee.positioning is not None:
            simulation._step(PHYSICS_DT)
        for robot in robots:
            x, y, angle = spots[robot]
            self.assertLessEqual(robot.distance_to(x, y), POSITIONING_TOLERANCE)
            self.assertLess(abs(math.remainder(robot.angle - angle, math.pi)), math.radians(5))
        self.assertEqual(referee.yellow_cards, [0, 0])
        self.assertEqual(referee.ball_pushes, 0)


if __name__ == "__main__":
    unittest.main()
