import math
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

from foxsim import Simulation, Strategy
from foxsim.config import PHYSICS_DT, POSITIONING_TIME, POSITIONING_TOLERANCE, RESTART_DELAY
from foxsim.simulator import simulation as simulation_module
from foxsim.simulator.rules.rules import Decisions, GameState


class Still(Strategy):
    """Não implementa position()."""
    def step(self, robots, opponents, ball, dt):
        for robot in robots:
            robot.set_wheel_speeds(0.0, 0.0)


class Walker(Still):
    """Vai às referências, em linha reta, e guarda o que recebeu."""
    def __init__(self, team):
        super().__init__(team)
        self.restarts = []

    def position(self, robots, opponents, ball, restart, dt):
        self.restarts.append(restart)
        for robot in robots:
            robot.set_wheel_speeds(*robot.go_to_point(
                restart.references[robot.id_robot], None, dt, allow_reverse=True))


class Lazy(Walker):
    """Implementa position(), mas não sai do lugar."""
    def position(self, robots, opponents, ball, restart, dt):
        self.restarts.append(restart)


class PositioningTestCase(unittest.TestCase):
    def create(self, blue, red, autonomous=True):
        self.simulation = Simulation(blue, red, seed=0, autonomous_positioning=autonomous,
                                     placement_noise=False)
        self.addCleanup(self.simulation.shutdown)
        self.referee = self.simulation.arbitrator
        self.ball = self.simulation.ball
        self.blue = self.simulation.blue_team.robots
        self.red = self.simulation.red_team.robots
        self.simulation.game_started = True
        self.referee.start_match()
        # Robôs espalhados, com caminhos livres até o tiro livre do Time A.
        for robot, spot in zip(self.blue, ((30, 65), (90, 65), (70, 110))):
            robot.set_position(*spot)
        for robot, spot in zip(self.red, ((150, 65), (135, 35), (135, 95))):
            robot.set_position(*spot)

    def decide(self, decision, reason="teste"):
        self.referee.reason = reason
        self.simulation.handle_arbitrator_decision(decision)

    def step(self, seconds):
        for _ in range(round(seconds / PHYSICS_DT)):
            self.simulation._step(PHYSICS_DT)

    def step_until_play(self, limit=POSITIONING_TIME + 1.0):
        """Avança até o reinício e devolve os segundos simulados."""
        for count in range(1, round(limit / PHYSICS_DT) + 1):
            self.simulation._step(PHYSICS_DT)
            if self.referee.state == GameState.GAME_ON:
                return count * PHYSICS_DT
        self.fail("O jogo não recomeçou")

    def positions(self, robots):
        return [(robot.x, robot.y) for robot in robots]

    def assert_at(self, robots, spots, tolerance=1e-6):
        for robot in robots:
            x, y, _ = spots[robot]
            self.assertLessEqual(robot.distance_to(x, y), tolerance)


class OptionTests(PositioningTestCase):
    def test_off_by_default_and_position_is_never_called(self):
        self.create(Walker, Walker, autonomous=None)
        spots = self.referee.set_pieces.free_kick(self.simulation.blue_team).spots
        self.decide(Decisions.FREE_KICK_ALLY)
        self.assertIsNone(self.referee.positioning)
        self.assert_at(self.blue + self.red, spots)
        self.assertAlmostEqual(self.step_until_play(), RESTART_DELAY, places=6)
        self.assertEqual(self.simulation.blue_strategy.restarts, [])

    def test_config_turns_it_on(self):
        with mock.patch.object(simulation_module, "AUTONOMOUS_POSITIONING", True):
            self.create(Walker, Still, autonomous=None)
        self.assertEqual(self.referee.autonomous_teams, (self.simulation.blue_team,))

    def test_without_position_in_any_team_the_pause_is_the_usual(self):
        self.create(Still, None)
        self.decide(Decisions.PENALTY_ALLY)
        self.assertIsNone(self.referee.positioning)
        self.assertAlmostEqual(self.step_until_play(), RESTART_DELAY, places=6)
        self.assertEqual(self.referee.yellow_cards, [0, 0])


class ReadyTests(PositioningTestCase):
    def test_team_walks_to_the_references_and_play_resumes(self):
        self.create(Walker, Walker)
        before = self.positions(self.blue + self.red)
        clock = self.simulation.timer.elapsed
        self.decide(Decisions.FREE_KICK_ALLY)
        spots = self.referee.positioning.placement.spots
        self.assertEqual(self.positions(self.blue + self.red), before)    # Sem teleporte
        self.assertEqual((self.ball.x, self.ball.y), (122.5, 65.0))
        played = self.simulation.frame_count
        seconds = self.step_until_play()
        self.assertLess(seconds, POSITIONING_TIME)
        self.assertGreater(seconds, 0.5)
        self.assert_at(self.blue + self.red, spots, POSITIONING_TOLERANCE)
        self.assertEqual(self.referee.yellow_cards, [0, 0])
        self.assertEqual(self.simulation.frame_count, played)              # step() não roda
        self.assertEqual(self.simulation.timer.elapsed, clock)
        for times in self.referee.positioning_times:
            self.assertEqual(len(times), 1)
            self.assertLessEqual(times[0], seconds + 1e-6)

    def test_restart_describes_the_call_for_each_team(self):
        self.create(Walker, Walker)
        self.decide(Decisions.PENALTY_ENEMY)
        self.step(0.5)
        ours, theirs = (s.restarts[-1] for s in (
            self.simulation.blue_strategy, self.simulation.red_strategy))
        self.assertEqual((ours.kind, ours.is_ours, theirs.is_ours), ("PENALTY", False, True))
        self.assertIsNone(ours.quadrant)
        self.assertEqual(set(ours.references), {0, 1, 2})
        self.assertAlmostEqual(ours.time_left, POSITIONING_TIME - 0.5 + PHYSICS_DT, places=6)

    def test_free_ball_reports_the_quadrant(self):
        for ball, quadrant in (((130, 100), 1), ((40, 100), 2), ((40, 30), 3), ((130, 30), 4)):
            self.create(Walker, Walker)
            self.ball.position = ball
            self.decide(Decisions.FREE_BALL)
            restart = self.referee.positioning.restart_for(self.simulation.blue_team)
            self.assertEqual((restart.kind, restart.is_ours, restart.quadrant),
                             ("FREE_BALL", False, quadrant))

    def test_goal_restart_belongs_to_who_conceded(self):
        self.create(Walker, Walker)
        blue, red = self.simulation.blue_team, self.simulation.red_team
        for goal, conceded, scored in ((Decisions.ALLY_GOAL, red, blue),
                                       (Decisions.ENEMY_GOAL, blue, red)):
            self.decide(goal)
            positioning = self.referee.positioning
            self.assertEqual(positioning.kind, "KICKOFF")
            self.assertTrue(positioning.restart_for(conceded).is_ours)
            self.assertFalse(positioning.restart_for(scored).is_ours)

    def test_periods_and_shootout_are_placed_by_the_referee(self):
        for decision in (Decisions.PERIOD_END, Decisions.SHOOTOUT_KICK):
            self.create(Walker, Walker)
            self.decide(decision)
            self.assertIsNone(self.referee.positioning)


class LateTests(PositioningTestCase):
    def test_late_team_gets_a_card_and_only_it_is_placed(self):
        self.create(Walker, Lazy)
        self.decide(Decisions.FREE_KICK_ALLY)
        spots = self.referee.positioning.placement.spots
        self.step(POSITIONING_TIME - 0.1)
        self.assertEqual(self.referee.state, GameState.STOP)
        walked = self.positions(self.blue)
        self.assertAlmostEqual(self.step_until_play(), 0.1, delta=PHYSICS_DT)
        self.assertEqual(self.referee.yellow_cards, [0, 1])
        self.assert_at(self.red, spots)
        for (x, y), robot in zip(walked, self.blue):
            self.assertLess(robot.distance_to(x, y), 0.5)
        self.assertLess(self.referee.positioning_times[0][0], POSITIONING_TIME)
        self.assertEqual(self.referee.positioning_times[1], [POSITIONING_TIME])

    def test_robot_in_place_but_moving_is_not_ready(self):
        self.create(Lazy, Lazy)
        self.decide(Decisions.FREE_KICK_ALLY)
        positioning = self.referee.positioning
        for robot, (x, y, _) in positioning.placement.spots.items():
            robot.set_position(x, y)
        self.blue[0].body.angular_velocity = 3.0
        self.assertFalse(positioning.update(0.0))
        self.blue[0].body.angular_velocity = 0.0
        self.assertTrue(positioning.update(0.0))

    def test_new_match_clears_the_records(self):
        self.create(Lazy, Lazy)
        self.decide(Decisions.FREE_KICK_ALLY)
        self.step_until_play()
        self.decide(Decisions.FREE_KICK_ALLY)
        self.simulation.reset()
        self.assertEqual(self.referee.yellow_cards, [0, 0])
        self.assertEqual(self.referee.positioning_times, [[], []])
        self.assertIsNone(self.referee.positioning)
        self.assertFalse(self.ball.shape.sensor)


class AutomaticTeamTests(PositioningTestCase):
    def test_team_without_position_is_placed_without_a_card(self):
        for red in (Still, None):
            self.create(Walker, red)
            self.decide(Decisions.FREE_KICK_ALLY)
            positioning = self.referee.positioning
            self.assert_at(self.red, positioning.placement.spots)
            self.assertTrue(positioning.is_ready(self.simulation.red_team))
            self.step_until_play()
            self.assertEqual(self.referee.yellow_cards, [0, 0])
            self.assertEqual(self.referee.positioning_times[1], [])

    def test_automatic_robots_can_swap_places(self):
        self.create(Walker, Still)
        spots = self.referee.set_pieces.free_kick(self.simulation.blue_team).spots
        for robot, other in ((self.red[1], self.red[2]), (self.red[2], self.red[1])):
            robot.set_position(*spots[other][:2])
        self.decide(Decisions.FREE_KICK_ALLY)
        self.assertEqual(self.referee.positioning.waiting, [])
        self.assert_at(self.red, spots)

    def test_automatic_robot_waits_for_a_free_spot(self):
        self.create(Walker, Still)
        x, y, _ = self.referee.set_pieces.free_kick(
            self.simulation.blue_team).spots[self.red[1]]
        self.blue[1].set_position(x, y)
        self.decide(Decisions.FREE_KICK_ALLY)
        self.assertIn(self.red[1], self.referee.positioning.waiting)
        self.assertLess(self.step_until_play(), POSITIONING_TIME)
        self.assertLess(self.red[1].distance_to(x, y), 1.0)


class BallTests(PositioningTestCase):
    def test_pushed_ball_returns_to_the_mark_and_is_recorded(self):
        self.create(Walker, Walker)
        self.decide(Decisions.FREE_KICK_ALLY)
        # Do outro lado da bola: Walker anda em linha reta e passa por cima dela.
        self.blue[1].set_position(138.0, 65.0)
        moved = 0.0
        while self.referee.state == GameState.STOP:
            self.simulation._step(PHYSICS_DT)
            if self.referee.state == GameState.STOP:
                moved = max(moved, math.dist(self.ball.position, (122.5, 65.0)))
        self.assertGreater(moved, 1.0)
        self.assertEqual((self.ball.x, self.ball.y), (122.5, 65.0))
        self.assertEqual(self.ball.speed, 0.0)
        self.assertEqual(self.referee.ball_pushes, 1)

    def test_robot_on_the_mark_does_not_expel_the_ball(self):
        self.create(Walker, Walker)
        self.blue[1].set_position(122.5, 65.0)
        self.decide(Decisions.FREE_KICK_ALLY)
        self.assertTrue(self.referee.positioning.ball_held)
        self.step(0.2)
        self.assertEqual((self.ball.x, self.ball.y), (122.5, 65.0))
        self.step_until_play()
        self.assertFalse(self.ball.shape.sensor)
        self.assertEqual(self.referee.ball_pushes, 0)


class PauseTests(PositioningTestCase):
    def test_pause_freezes_the_eight_seconds(self):
        self.create(Lazy, Lazy)
        self.decide(Decisions.FREE_KICK_ALLY)
        self.step(3.0)
        left = self.referee.positioning.time_left
        calls = len(self.simulation.blue_strategy.restarts)
        self.referee.halt()
        self.step(20.0)
        self.assertEqual(self.referee.positioning.time_left, left)
        self.assertEqual(len(self.simulation.blue_strategy.restarts), calls)
        self.referee.game_on()
        self.assertEqual(self.referee.state, GameState.STOP)
        self.assertAlmostEqual(self.step_until_play(), POSITIONING_TIME - 3.0,
                               delta=2 * PHYSICS_DT)
        self.assertEqual(self.referee.yellow_cards, [1, 1])


class InterfaceTests(PositioningTestCase):
    def test_banner_shows_time_and_who_is_ready(self):
        self.create(Lazy, Still)
        self.decide(Decisions.FREE_KICK_ALLY)
        self.step(1.5)
        text = self.simulation.interface._positioning_status(self.referee)
        self.assertEqual(text, "7 s  |  Time A: a caminho  |  Time B: automático")
        self.simulation.render()


if __name__ == "__main__":
    unittest.main()
