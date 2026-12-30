import os
import subprocess
import sys
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
SRC = str(Path(__file__).parents[1] / "src")
sys.path.insert(0, SRC)

from foxsim import Simulation

# Partida curta em um processo próprio; imprime o estado final com todos os dígitos.
MATCH = """
import sys
sys.path.insert(0, sys.argv[1])
from foxsim import Simulation, Strategy
from foxsim.config import PHYSICS_DT
from foxsim.simulator.rules import rules
rules.TIMER_PARTY = 25.0

class Roles(Strategy):
    def step(self, robots, opponents, ball, dt):
        for robot in robots:
            target = (ball.x, ball.y)
            if robot.id_robot == 0:
                target = (self.team.own_goal[0] + 6 * self.team.attack_sign, ball.y)
            robot.set_wheel_speeds(*robot.go_to_point(target, None, dt))

simulation = Simulation(Roles, Roles, seed=int(sys.argv[2]))
simulation.game_started = True
simulation.arbitrator.start_match()
steps = 0
while simulation.game_started:
    simulation._step(PHYSICS_DT)
    steps += 1
bodies = [simulation.ball.body] + [robot.body for robot in simulation.bots]
print("STATE", steps, simulation.arbitrator.score, [
    (*body.position, body.angle, *body.velocity, body.angular_velocity) for body in bodies])
"""


def start_match(seed, hash_seed, ui_scale):
    # Ordem de hash e janela diferentes: nenhuma das duas pode influir.
    environment = dict(os.environ, SDL_VIDEODRIVER="dummy",
                       PYTHONHASHSEED=hash_seed, FOXSIM_UI_SCALE=ui_scale)
    return subprocess.Popen(
        [sys.executable, "-c", MATCH, SRC, str(seed)], env=environment,
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)


def final_state(process):
    output, errors = process.communicate(timeout=120)
    if process.returncode:
        raise AssertionError(errors)
    return next(line for line in output.splitlines() if line.startswith("STATE"))


class ReproducibilityTests(unittest.TestCase):
    def test_same_seed_gives_same_final_state_in_separate_processes(self):
        # As sementes 0 e 1 sorteiam saídas diferentes.
        a, b, other = map(final_state, (
            start_match(0, "1", "1.0"), start_match(0, "2", "2.0"),
            start_match(1, "1", "1.0")))
        self.assertEqual(a, b)
        self.assertNotEqual(a, other)

    def test_seed_reaches_the_referee(self):
        def kickoffs(seed):
            simulation = Simulation(seed=seed)
            self.addCleanup(simulation.shutdown)
            teams = []
            for _ in range(20):
                simulation.arbitrator.start_match()
                teams.append(simulation.arbitrator.first_kickoff is simulation.blue_team)
            return teams

        self.assertEqual(kickoffs(7), kickoffs(7))
        self.assertEqual(set(kickoffs(7)), {True, False})


if __name__ == "__main__":
    unittest.main()
