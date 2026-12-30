import os
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pygame

from foxsim import Simulation, Strategy
from foxsim.config import INTERVAL_DURATION, PHYSICS_DT, RESTART_DELAY
from foxsim.simulator import simulation as simulation_module
from foxsim.simulator.objects.timer import Stopwatch
from foxsim.simulator.rules import rules
from foxsim.simulator.rules.rules import GameState


class ChaseBall(Strategy):
    def step(self, robots, opponents, ball, dt):
        for robot in robots:
            robot.set_wheel_speeds(*robot.go_to_point((ball.x, ball.y), None, dt))


def steps(seconds):
    return round(seconds / PHYSICS_DT)


class SimulatedTimeTests(unittest.TestCase):
    HALF = 20.0

    def setUp(self):
        patcher = mock.patch.object(rules, "TIMER_PARTY", self.HALF)
        patcher.start()
        self.addCleanup(patcher.stop)

    def start(self, strategy=None):
        simulation = Simulation(blue_strategy=strategy, red_strategy=strategy)
        self.addCleanup(simulation.shutdown)
        simulation.arbitrator.rng.seed(1)
        simulation.game_started = True
        simulation.arbitrator.start_match()
        return simulation

    def play(self, speed, frame, strategy):
        """Joga até o fim e devolve o número de passos e o estado final."""
        simulation = self.start(strategy)
        count = 0
        step = simulation._step

        def counted(dt):
            nonlocal count
            if simulation.game_started:
                count += 1
            step(dt)

        simulation._step = counted
        with mock.patch.object(simulation_module, "SIMULATION_SPEED", speed):
            for _ in range(100_000):
                simulation.update(frame)
                if not simulation.game_started:
                    break
        self.assertFalse(simulation.game_started, "a partida não terminou")
        return count, simulation.arbitrator.score

    def test_match_lasts_the_same_number_of_steps_at_any_speed(self):
        real_time = self.play(1.0, 1 / 60, ChaseBall)
        self.assertEqual(real_time, self.play(100 / 60, 1 / 100, ChaseBall))
        self.assertEqual(real_time, self.play(4.0, 1 / 60, ChaseBall))
        self.assertEqual(real_time, self.play(1.0, 1 / 37, ChaseBall))

    def test_clock_counts_exact_steps(self):
        # Robôs parados e sem impasse: não há gols nem outras paradas.
        with mock.patch.object(rules, "IMPASSE_TIME", 1e9):
            count, _ = self.play(4.0, 1 / 60, None)
        self.assertEqual(count, 2 * steps(self.HALF) + steps(INTERVAL_DURATION))

    def test_restart_counts_exact_steps(self):
        simulation = self.start()
        simulation.arbitrator.stop()
        left = simulation.timer.get_time_left()
        for _ in range(steps(RESTART_DELAY) - 1):
            simulation._step(PHYSICS_DT)
        self.assertEqual(simulation.arbitrator.state, GameState.STOP)
        simulation._step(PHYSICS_DT)
        self.assertEqual(simulation.arbitrator.state, GameState.GAME_ON)
        self.assertEqual(simulation.timer.get_time_left(), left)

    def test_pause_freezes_everything(self):
        for stopped in (False, True):
            with self.subTest(stopped=stopped):
                simulation = self.start(ChaseBall)
                for _ in range(30):
                    simulation.update(1 / 60)
                if stopped:
                    simulation.arbitrator.stop()

                def snapshot():
                    return (simulation.timer.get_time_left(),
                            simulation.arbitrator.restart_in,
                            [tuple(b.body.position) for b in simulation.bots],
                            tuple(simulation.ball.position))

                key = pygame.event.Event(pygame.KEYDOWN, key=pygame.K_p, mod=0)
                simulation._handle_key(key)
                before = snapshot()
                for _ in range(300):
                    simulation.update(1 / 60)
                self.assertEqual(snapshot(), before)
                simulation._handle_key(key)
                simulation.update(1 / 10)
                self.assertNotEqual(snapshot(), before)

    def test_stopwatch_ignores_the_computer_clock(self):
        timer = Stopwatch(10.0)
        timer.start()
        with mock.patch("time.time", side_effect=AssertionError("leu o relógio")):
            timer.advance(4.0)
            self.assertEqual(timer.get_time_left(), 6.0)
            timer.pause()
            timer.advance(4.0)
            self.assertEqual(timer.get_time_left(), 6.0)
            timer.resume()
            timer.advance(6.0)
            self.assertTrue(timer.is_finished())


if __name__ == "__main__":
    unittest.main()
