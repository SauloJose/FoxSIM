import math
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from foxsim.simulator.rules import rules
from foxsim.simulator.rules.rules import Decisions, GameState, MatchPhase, robots_touch
from foxsim.simulator.simulation import Simulation
from foxsim.config import (
    BALL_RADIUS_CM, PLACEMENT_NOISE_CM, PLACEMENT_NOISE_DEG, RESTART_DELAY, ROBOT_SIZE_CM,
)

DT = 0.1
TOUCHING = ROBOT_SIZE_CM + 0.1     # Entre os centros de dois robôs encostados


class ArbitratorTestCase(unittest.TestCase):
    """O Time A (azul) defende x = 10 e ataca x = 160. Centro: (85, 65)."""

    @classmethod
    def setUpClass(cls):
        cls.simulation = Simulation(placement_noise=False)

    @classmethod
    def tearDownClass(cls):
        cls.simulation.shutdown()

    def setUp(self):
        self.simulation.reset()
        self.arbitrator = self.simulation.arbitrator
        self.blue = self.simulation.blue_team.robots
        self.red = self.simulation.red_team.robots
        self.ball = self.simulation.ball
        self.arbitrator.start_match()
        # Robôs espalhados, sem contato e fora das áreas.
        for index in range(3):
            self.blue[index].set_position(60.0, 25.0 + 40.0 * index)
            self.red[index].set_position(110.0, 25.0 + 40.0 * index)
            self.blue[index].angle = self.red[index].angle = 0.0

    def command(self, robot, vx, vy=0.0):
        robot.target_velocity[:] = (vx, vy)

    def evaluate_for(self, seconds, dt=DT):
        """Avalia até a primeira decisão ou até acabar o tempo."""
        for _ in range(int(round(seconds / dt))):
            decision = self.arbitrator.evaluate(dt)
            if decision is not None:
                return decision
        return None

    def end_period(self):
        with mock.patch.object(self.arbitrator.timer, "is_finished", return_value=True):
            decision = self.arbitrator.evaluate(DT)
        if decision is not None:
            self.simulation.handle_arbitrator_decision(decision)
        return decision


class StateTests(ArbitratorTestCase):
    def test_reset_returns_to_halt(self):
        self.simulation.reset()
        self.assertEqual(self.arbitrator.state, GameState.HALT)
        self.assertEqual(self.arbitrator.phase, MatchPhase.NOT_STARTED)

    def test_play_resumes_alone_after_stop(self):
        self.arbitrator.stop()
        self.assertEqual(self.arbitrator.state, GameState.STOP)
        self.evaluate_for(RESTART_DELAY + DT)
        self.assertEqual(self.arbitrator.state, GameState.GAME_ON)

    def test_pause_during_stop_returns_to_stop(self):
        self.arbitrator.stop()
        self.arbitrator.halt()
        self.arbitrator.game_on()
        self.assertEqual(self.arbitrator.state, GameState.STOP)

    def test_can_disable_arbitration(self):
        self.simulation.reset()
        self.simulation.set_arbitrator_enabled(False)
        try:
            self.arbitrator.start_match()
            self.assertEqual(self.arbitrator.state, GameState.HALT)
            self.assertIsNone(self.arbitrator.evaluate(DT))
        finally:
            self.simulation.set_arbitrator_enabled(True)

    def test_custom_setup_is_kept_on_start(self):
        self.ball.position = (40.0, 40.0)
        self.arbitrator.start_match(reposition=False)
        self.assertEqual(tuple(self.ball.position), (40.0, 40.0))
        self.assertEqual(self.blue[1].x, 60.0)


class GoalTests(ArbitratorTestCase):
    def test_ball_must_cross_line_completely(self):
        self.ball.position = (160.0 + BALL_RADIUS_CM - 0.1, 65.0)
        self.assertIsNone(self.arbitrator.evaluate(DT))
        self.ball.position = (160.0 + BALL_RADIUS_CM + 0.1, 65.0)
        self.assertEqual(self.arbitrator.evaluate(DT), Decisions.ALLY_GOAL)
        self.assertEqual(self.simulation.interface.score, [1, 0])

    def test_conceding_team_gets_kickoff(self):
        for ball_x, score, conceded, scored in (
                (5.0, [0, 1], self.blue, self.red), (165.0, [1, 1], self.red, self.blue)):
            self.ball.position = (ball_x, 65.0)
            self.simulation.handle_arbitrator_decision(self.arbitrator.evaluate(DT))
            self.assertEqual(self.arbitrator.score, score)
            self.assertEqual(self.arbitrator.state, GameState.STOP)
            self.assertLess(conceded[1].distance_to(85.0, 65.0), 20.0)
            for robot in scored:
                self.assertGreater(robot.distance_to(85.0, 65.0), 25.0)
            self.arbitrator.game_on()


class FoulTests(ArbitratorTestCase):
    def second_defender_enters(self, speed):
        """O segundo defensor entra na área encostado em um atacante."""
        self.ball.position = (20.0, 65.0)
        self.blue[0].set_position(14.0, 80.0)
        self.arbitrator.evaluate(DT)
        self.blue[1].set_position(20.0, 58.5)
        self.command(self.blue[1], -speed)
        self.red[1].set_position(26.5, 65.0)
        return self.arbitrator.evaluate(DT)

    def test_two_defenders_disputing_ball_is_penalty(self):
        self.assertEqual(self.second_defender_enters(30.0), Decisions.PENALTY_ENEMY)

    def test_defender_pushed_into_area_is_not_penalized(self):
        self.assertIsNone(self.second_defender_enters(-30.0))

    def leave_penalty_pending(self):
        self.ball.position = (20.0, 65.0)
        self.blue[0].set_position(14.0, 80.0)
        self.arbitrator.evaluate(DT)
        self.blue[1].set_position(20.0, 58.5)
        self.assertIsNone(self.arbitrator.evaluate(DT))

    def test_undisputed_defense_foul_waits_for_ball_to_leave(self):
        self.leave_penalty_pending()
        self.ball.position = (40.0, 65.0)
        self.assertEqual(self.arbitrator.evaluate(DT), Decisions.PENALTY_ENEMY)

    def test_goal_cancels_pending_penalty(self):
        self.leave_penalty_pending()
        self.ball.position = (5.0, 65.0)
        self.assertEqual(self.arbitrator.evaluate(DT), Decisions.ENEMY_GOAL)

    def test_two_defenders_without_ball_in_area_is_legal(self):
        self.blue[0].set_position(14.0, 65.0)
        self.blue[1].set_position(14.0, 80.0)
        self.assertIsNone(self.evaluate_for(1.0))

    def test_passive_second_defender_is_legal(self):
        self.ball.position = (20.0, 45.0)
        self.blue[0].set_position(14.0, 45.0)
        self.blue[1].set_position(14.0, 90.0)
        self.assertIsNone(self.evaluate_for(1.0))

    def test_two_attackers_in_area_is_goal_kick(self):
        self.ball.position = (150.0, 65.0)
        self.red[0].set_position(156.0, 90.0)
        self.blue[1].set_position(143.5, 65.0)
        self.arbitrator.evaluate(DT)
        self.blue[2].set_position(150.0, 71.5)
        self.assertEqual(self.arbitrator.evaluate(DT), Decisions.GOALKICK_ENEMY)

    def test_partial_overlap_counts_as_inside_area(self):
        area = self.arbitrator.areas[self.simulation.blue_team]
        self.blue[1].set_position(25.0 + ROBOT_SIZE_CM / 2 - 0.1, 90.0)
        self.assertTrue(area.contains_robot(self.blue[1]))
        self.blue[1].set_position(25.0 + ROBOT_SIZE_CM / 2 + 0.1, 90.0)
        self.assertFalse(area.contains_robot(self.blue[1]))
        # Diante do gol, o arco avança 5 cm.
        self.blue[1].set_position(30.0 + ROBOT_SIZE_CM / 2 - 0.1, 65.0)
        self.assertTrue(area.contains_robot(self.blue[1]))

    def push(self, pusher, victim, vx):
        self.command(pusher, vx)
        self.command(victim, 0.0)
        return self.evaluate_for(rules.PUSH_TIME + 2 * DT)

    def test_pushing_without_ball_is_free_kick(self):
        self.blue[1].set_position(60.0, 45.0)
        self.red[1].set_position(60.0 + TOUCHING, 45.0)
        self.assertEqual(self.push(self.blue[1], self.red[1], 30.0),
                         Decisions.FREE_KICK_ENEMY)

    def test_pushing_with_ball_between_is_legal(self):
        self.blue[1].set_position(60.0, 45.0)
        self.red[1].set_position(60.0 + TOUCHING, 45.0)
        self.ball.position = (64.0, 51.2)
        self.assertIsNone(self.push(self.blue[1], self.red[1], 30.0))

    def test_mutual_pushing_is_legal(self):
        self.blue[1].set_position(60.0, 45.0)
        self.red[1].set_position(60.0 + TOUCHING, 45.0)
        self.command(self.blue[1], 30.0)
        self.command(self.red[1], -30.0)
        self.assertIsNone(self.evaluate_for(rules.PUSH_TIME * 2))

    def test_pushing_goalkeeper_is_goal_kick(self):
        self.red[0].set_position(152.0, 90.0)
        self.blue[1].set_position(152.0 - TOUCHING, 90.0)
        self.assertEqual(self.push(self.blue[1], self.red[0], 30.0),
                         Decisions.GOALKICK_ENEMY)

    def test_defender_pushing_in_own_area_is_penalty(self):
        self.blue[1].set_position(20.0, 95.0)
        self.red[1].set_position(20.0 + TOUCHING, 95.0)
        self.assertEqual(self.push(self.blue[1], self.red[1], 30.0),
                         Decisions.PENALTY_ENEMY)


class ImpasseTests(ArbitratorTestCase):
    def test_goalkeeper_holding_ball_is_penalty(self):
        self.blue[0].set_position(14.0, 65.0)
        self.ball.position = (20.3, 65.0)
        self.assertIsNone(self.evaluate_for(9.5))
        self.assertEqual(self.evaluate_for(1.0), Decisions.PENALTY_ENEMY)

    def test_disputed_ball_in_area_is_goal_kick(self):
        self.blue[0].set_position(14.0, 65.0)
        self.ball.position = (20.3, 65.0)
        self.red[1].set_position(26.6, 65.0)
        self.assertEqual(self.evaluate_for(10.5), Decisions.GOALKICK_ALLY)

    def test_stuck_ball_becomes_free_ball_after_ten_seconds(self):
        self.ball.position = (100.0, 100.0)
        self.assertIsNone(self.evaluate_for(9.5))
        self.assertEqual(self.evaluate_for(1.0), Decisions.FREE_BALL)

    def test_moving_ball_is_not_impasse(self):
        for step in range(150):
            self.ball.position = (70.0 + step * 0.2, 45.0)
            self.assertIsNone(self.arbitrator.evaluate(DT))


class PlacementTests(ArbitratorTestCase):
    def assert_legal_layout(self):
        robots = [r for r in self.blue + self.red if r.active]
        for index, robot in enumerate(robots):
            self.assertTrue(10.0 < robot.x < 160.0 and 0.0 < robot.y < 130.0)
            self.assertGreater(
                rules.distance_to_robot(robot, self.ball.x, self.ball.y), BALL_RADIUS_CM)
            for other in robots[index + 1:]:
                self.assertFalse(robots_touch(robot, other, gap=0.0))

    def test_every_restart_is_legal_and_stops_play(self):
        for decision in Decisions:
            if decision in (Decisions.FINISH, Decisions.SHOOTOUT_KICK):
                continue
            with self.subTest(decision=decision.name):
                self.arbitrator.apply_decision(decision)
                self.assert_legal_layout()
                self.assertEqual(self.arbitrator.state, GameState.STOP)

    def test_penalty_layout_is_symmetric(self):
        for decision, team, others, mark_x in (
                (Decisions.PENALTY_ALLY, self.blue, self.red, 122.5),
                (Decisions.PENALTY_ENEMY, self.red, self.blue, 47.5)):
            self.arbitrator.apply_decision(decision)
            self.assertEqual(tuple(self.ball.position), (mark_x, 65.0))
            self.assertLess(team[1].distance_to(mark_x, 65.0), 15.0)
            side = math.copysign(1.0, mark_x - 85.0)
            for robot in (team[0], team[2], others[1], others[2]):
                self.assertLess((robot.x - 85.0) * side, 0.0)

    def test_goal_kick_leaves_only_goalkeeper_in_area(self):
        self.arbitrator.apply_decision(Decisions.GOALKICK_ALLY)
        area = self.arbitrator.areas[self.simulation.blue_team]
        inside = [r for r in self.blue + self.red if area.contains_robot(r)]
        self.assertEqual(inside, [self.blue[0]])

    def test_free_ball_uses_quadrant_mark(self):
        for x, y, mark in ((20.0, 5.0, (47.5, 25.0)), (20.0, 125.0, (47.5, 105.0)),
                           (150.0, 5.0, (122.5, 25.0)), (150.0, 125.0, (122.5, 105.0))):
            with self.subTest(mark=mark):
                self.ball.position = (x, y)
                self.arbitrator.apply_decision(Decisions.FREE_BALL)
                self.assertEqual(tuple(self.ball.position), mark)
                self.assert_legal_layout()
                near = [r for r in self.blue + self.red if r.distance_to(*mark) <= 20.01]
                self.assertEqual(len(near), 2)
                self.assertNotEqual(near[0].team, near[1].team)


class PlacementNoiseTests(unittest.TestCase):
    def placed(self, seed):
        """Posições sorteadas de uma cobrança e a colocação exata dela."""
        simulation = Simulation(seed=seed)
        self.addCleanup(simulation.shutdown)
        pieces = simulation.arbitrator.set_pieces
        simulation.ball.position = (100.0, 40.0)
        exact = pieces.free_kick(simulation.blue_team)
        pieces.apply(exact)
        return simulation, exact, [
            (r.x, r.y, r.angle) for r in simulation.bots]

    def test_variation_is_small_and_comes_from_the_seed(self):
        simulation, exact, first = self.placed(1)
        for robot in simulation.bots:
            x, y, angle = exact.spots[robot]
            self.assertLessEqual(abs(robot.x - x), PLACEMENT_NOISE_CM)
            self.assertLessEqual(abs(robot.y - y), PLACEMENT_NOISE_CM)
            self.assertNotEqual(robot.x, x)
            if angle is not None:
                self.assertLessEqual(
                    abs(math.degrees(robot.angle - angle)), PLACEMENT_NOISE_DEG + 1e-9)
        self.assertEqual(tuple(simulation.ball.position), tuple(exact.ball))
        self.assertEqual(self.placed(1)[2], first)
        self.assertNotEqual(self.placed(2)[2], first)

    def test_robots_never_overlap_after_a_kickoff(self):
        simulation = Simulation(seed=0)
        self.addCleanup(simulation.shutdown)
        robots = simulation.bots
        for _ in range(200):
            simulation.arbitrator.start_match()
            for index, robot in enumerate(robots):
                for other in robots[index + 1:]:
                    self.assertFalse(robots_touch(robot, other))


class MatchFlowTests(ArbitratorTestCase):
    def test_two_halves_then_draw(self):
        first = self.arbitrator.kickoff_team
        self.assertEqual(self.end_period(), Decisions.PERIOD_END)
        self.assertEqual(self.arbitrator.phase, MatchPhase.SECOND_HALF)
        self.assertIsNot(self.arbitrator.kickoff_team, first)
        self.evaluate_for(rules.INTERVAL_DURATION + DT)
        self.assertEqual(self.end_period(), Decisions.FINISH)
        self.assertEqual(self.arbitrator.reason, "Empate")

    def test_teams_change_sides_at_halftime(self):
        self.arbitrator.start_match()
        self.assertFalse(self.arbitrator.sides_swapped)
        before = {r: (r.x, r.y, r.angle) for r in self.blue + self.red}
        self.end_period()
        self.assertTrue(self.arbitrator.sides_swapped)
        self.assertIn("troca de lado", self.arbitrator.reason)
        # Cada robô ocupa o lugar oposto ao seu, girado de 180° no centro (85, 65).
        for robot in (self.blue[0], self.red[0]):
            x, y, angle = before[robot]
            self.assertAlmostEqual(robot.x, 170.0 - x)
            self.assertAlmostEqual(robot.y, 130.0 - y)
            self.assertAlmostEqual(math.cos(robot.angle - angle), -1.0)
        self.evaluate_for(rules.INTERVAL_DURATION + DT)
        # A bola no gol da direita agora é gol do Time B.
        self.ball.position = (165.0, 65.0)
        self.assertEqual(self.arbitrator.evaluate(DT), Decisions.ENEMY_GOAL)
        self.assertEqual(self.arbitrator.score, [0, 1])
        self.simulation.reset()
        self.assertFalse(self.arbitrator.sides_swapped)

    @mock.patch.object(rules, "SWAP_SIDES_AT_HALFTIME", False)
    def test_side_change_can_be_turned_off(self):
        self.end_period()
        self.assertEqual(self.arbitrator.phase, MatchPhase.SECOND_HALF)
        self.assertFalse(self.arbitrator.sides_swapped)

    def go_to_shootout(self):
        for phase in (MatchPhase.SECOND_HALF, MatchPhase.EXTRA_TIME, MatchPhase.SHOOTOUT):
            self.end_period()
            self.assertEqual(self.arbitrator.phase, phase)
            self.evaluate_for(rules.INTERVAL_DURATION + DT)

    def kick(self, scored):
        """Resolve a cobrança atual e devolve a decisão seguinte."""
        if not scored:
            decision = self.end_period()
        else:
            attack = self.arbitrator.set_pieces.sign(self.arbitrator.kickoff_team)
            self.ball.position = (85.0 + 80.0 * attack, 65.0)
            decision = self.arbitrator.evaluate(DT)
            self.simulation.handle_arbitrator_decision(decision)
        self.evaluate_for(rules.INTERVAL_DURATION + DT)
        return decision

    @mock.patch.object(rules, "ALLOW_DRAW", False)
    def test_shootout_decides_draw(self):
        self.go_to_shootout()
        active = [r for r in self.blue + self.red if r.active]
        self.assertEqual(len(active), 2)
        for _ in range(3):
            self.assertEqual(self.kick(True), Decisions.SHOOTOUT_KICK)
            decision = self.kick(False)
            if decision == Decisions.FINISH:
                break
        self.assertEqual(decision, Decisions.FINISH)
        self.assertEqual(self.arbitrator.score, [0, 0])
        self.assertIn("Vitória", self.arbitrator.reason)

    @mock.patch.object(rules, "ALLOW_DRAW", False)
    def test_golden_goal_after_five_tied_kicks(self):
        self.go_to_shootout()
        for _ in range(9):
            self.assertEqual(self.kick(False), Decisions.SHOOTOUT_KICK)
        self.assertEqual(self.kick(False), Decisions.PERIOD_END)
        self.assertEqual(self.arbitrator.phase, MatchPhase.GOLDEN_GOAL)
        self.assertTrue(all(r.active for r in self.blue + self.red))
        self.ball.position = (165.0, 65.0)
        self.assertEqual(self.arbitrator.evaluate(DT), Decisions.FINISH)

    def test_new_match_clears_score(self):
        self.ball.position = (165.0, 65.0)
        self.arbitrator.evaluate(DT)
        self.arbitrator.start_match()
        self.assertEqual(self.simulation.interface.score, [0, 0])


if __name__ == "__main__":
    unittest.main()
