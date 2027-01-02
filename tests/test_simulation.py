import math
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
sys.path.insert(0, str(Path(__file__).parents[1] / "src"))

import pygame

from foxsim.simulator.simulation import Simulation
from foxsim.ui.interface import SHORTCUTS
from foxsim.config import (
    BALL_ROLLING_DECEL,
    PHYSICS_DT,
    ROBOT_MAX_SPEED,
    SIMULATION_SPEED,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
    screen_to_virtual,
    ui,
    virtual_to_screen,
)


class SimulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.simulation = Simulation()

    @classmethod
    def tearDownClass(cls):
        cls.simulation.shutdown()

    def setUp(self):
        self.simulation.reset()
        self.simulation.target_debug_ids.clear()

    def press_control(self, key):
        event = pygame.event.Event(
            pygame.KEYDOWN,
            key=key,
            mod=pygame.KMOD_CTRL,
        )
        self.simulation._handle_key(event)

    def test_go_to_point_updates_target_without_overwriting_real_velocity(self):
        robot = self.simulation.blue_team.robots[1]
        real_velocity_before = robot.velocity.copy()
        target = robot.position + [20.0, 10.0]

        robot.go_to_point(target, target_angle=None, dt=1 / 60)

        self.assertEqual(tuple(robot.target_position), tuple(target))
        self.assertEqual(tuple(robot.velocity), tuple(real_velocity_before))
        self.assertGreater((robot.desired_velocity ** 2).sum(), 0.0)

    def test_no_wheel_exceeds_the_maximum_speed(self):
        robot = self.simulation.blue_team.robots[1]
        robot.set_wheel_speeds(10.0 * ROBOT_MAX_SPEED, -10.0 * ROBOT_MAX_SPEED, priority=True)
        self.assertEqual((robot.v_l, robot.v_r), (ROBOT_MAX_SPEED, -ROBOT_MAX_SPEED))
        self.assertEqual(tuple(robot.target_velocity), (0.0, 0.0))

    def test_ball_rolls_to_a_stop_with_constant_deceleration(self):
        ball = self.simulation.ball
        ball.body.velocity = (30.0, 40.0)
        ball.apply_damping(1.0)
        self.assertAlmostEqual(ball.body.velocity.length, 50.0 - BALL_ROLLING_DECEL)
        self.assertAlmostEqual(ball.body.velocity.x / ball.body.velocity.y, 0.75)
        ball.apply_damping(10.0)
        self.assertEqual(tuple(ball.body.velocity), (0.0, 0.0))

    def arrive(self, robot, angle, allow_reverse):
        """Leva o robô, sozinho, a um ponto e devolve o erro do ângulo final."""
        target = (100.0, 100.0)
        for _ in range(360):
            robot.set_wheel_speeds(*robot.go_to_point(
                target, angle, PHYSICS_DT, allow_reverse=allow_reverse))
            robot.apply_motor_forces(PHYSICS_DT)
            self.simulation.space.step(PHYSICS_DT)
        self.assertLess(robot.distance_to(*target), 1.0)
        return abs(math.degrees(math.remainder(
            robot.angle - angle, math.pi if allow_reverse else math.tau)))

    def test_go_to_point_arrives_in_the_requested_direction(self):
        robot = self.simulation.blue_team.robots[1]
        for allow_reverse in (False, True):
            for start in (0.0, 120.0, 250.0):
                for angle in (0.0, 90.0, 180.0, -45.0):
                    with self.subTest(reverse=allow_reverse, start=start, angle=angle):
                        robot.set_position(70.0, 100.0)
                        robot.angle = math.radians(start)
                        self.assertLess(
                            self.arrive(robot, math.radians(angle), allow_reverse), 3.0)

    def test_robot_order_and_ids(self):
        self.assertEqual(
            [(robot.id_robot, robot.role) for robot in self.simulation.blue_team.robots],
            [(0, "goalkeeper"), (1, "attacker1"), (2, "attacker2")],
        )

    def test_debug_shortcuts_select_expected_robots(self):
        self.press_control(pygame.K_1)
        self.assertEqual(self.simulation.target_debug_ids, {0})

        self.press_control(pygame.K_2)
        self.assertEqual(self.simulation.target_debug_ids, {0, 1})

        self.press_control(pygame.K_3)
        self.assertEqual(self.simulation.target_debug_ids, {0, 1, 2})

    def test_ctrl_four_toggles_all_targets(self):
        self.press_control(pygame.K_4)
        self.assertEqual(self.simulation.target_debug_ids, {0, 1, 2})

        self.press_control(pygame.K_4)
        self.assertEqual(self.simulation.target_debug_ids, set())

    def test_render_keeps_expected_window_size(self):
        self.simulation.render()
        self.assertEqual(self.simulation.screen.get_size(), (WINDOW_WIDTH, WINDOW_HEIGHT))

    def test_panel_fits_window(self):
        interface = self.simulation.interface
        window = self.simulation.screen.get_rect()
        for box in (interface.start_button, interface.reset_button,
                    interface.status_box, interface.robots_box, interface.help_box,
                    interface.fullscreen_button):
            self.assertTrue(window.contains(box))

    def test_panel_text_fits_with_the_fonts_of_this_system(self):
        interface = self.simulation.interface
        title, panel = interface.fonts["Title"], interface.fonts["Panel"]
        column = ui(72) - ui(6)
        for key, description in SHORTCUTS:
            self.assertLessEqual(title.size(key)[0], column)
            self.assertLessEqual(
                ui(72) + panel.size(description)[0], interface.help_box.width)
        for button, label in ((interface.start_button, "Iniciar"),
                              (interface.reset_button, "Resetar"),
                              (interface.fullscreen_button, "Tela cheia")):
            self.assertLess(interface.fonts["Buttons"].size(label)[0], button.width)

    def press_key(self, key):
        self.simulation._handle_key(
            pygame.event.Event(pygame.KEYDOWN, key=key, mod=0))

    def test_fullscreen_toggle(self):
        # O driver sem vídeo não tem tela cheia; confere os modos solicitados.
        window = self.simulation.screen
        with mock.patch.object(self.simulation, "_recreate_display"), \
                mock.patch("pygame.display.set_mode", return_value=window) as set_mode:
            self.press_key(pygame.K_F11)
            self.assertTrue(self.simulation.fullscreen)
            self.assertTrue(set_mode.call_args.args[1] & pygame.FULLSCREEN)

            self.press_key(pygame.K_ESCAPE)
            self.assertFalse(self.simulation.fullscreen)
            self.assertEqual(len(set_mode.call_args.args), 1)

    def test_fullscreen_failure_returns_to_window(self):
        window = self.simulation.screen
        with mock.patch.object(self.simulation, "_recreate_display"), \
                mock.patch("pygame.display.set_mode",
                           side_effect=[pygame.error("sem suporte"), window]):
            self.press_key(pygame.K_F11)
        self.assertFalse(self.simulation.fullscreen)
        self.simulation.render()

    def test_screen_conversion_round_trip(self):
        point = (85.0, 65.0)
        result = screen_to_virtual(virtual_to_screen(point))
        self.assertAlmostEqual(result[0], point[0], delta=0.5)
        self.assertAlmostEqual(result[1], point[1], delta=0.5)

    def test_physics_steps_do_not_depend_on_fps(self):
        def count_steps(fps):
            self.simulation.time_accumulator = 0.0
            steps = []
            self.simulation._step = steps.append
            try:
                for _ in range(fps):
                    self.simulation.update(1 / fps)
            finally:
                del self.simulation._step
            return len(steps)

        expected = SIMULATION_SPEED / PHYSICS_DT
        for fps in (30, 60, 144):
            self.assertAlmostEqual(count_steps(fps), expected, delta=1)


if __name__ == "__main__":
    unittest.main()
