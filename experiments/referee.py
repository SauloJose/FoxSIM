"""
E3: confere as decisões do árbitro em situações sorteadas.

    python experiments/referee.py

Cada regra tem uma situação que deve ser marcada e uma parecida que é legal. As duas
são montadas em posições sorteadas, com cada time no papel do infrator, antes e depois
da troca de lado. Só o árbitro é avaliado: os robôs não andam durante o caso.
"""
import argparse
import math
import random

import batch  # noqa: F401 (prepara os caminhos e o modo sem janela)
import measure
from foxsim import Simulation
from foxsim.config import BALL_RADIUS_CM as R, PHYSICS_DT, ROBOT_SIZE_CM as L
from foxsim.simulator.rules.rules import Decisions, MatchPhase

D, O = "defender", "opponent"      # D defende o gol da esquerda nas coordenadas abaixo
TOUCH = L + 0.1                    # Entre os centros de dois robôs encostados
BALL_GAP = L / 2 + R + 0.3         # Do centro do robô à bola encostada na frente dele


class Case:
    """Monta a situação nas coordenadas de D e a gira 180° se D joga à direita."""

    def __init__(self, simulation, defender, opponent):
        self.referee = simulation.arbitrator
        self.ball_object = simulation.ball
        self.teams = {D: defender, O: opponent}
        self.sign = self.referee.set_pieces.sign(defender)
        for team, x in ((D, 60.0), (O, 130.0)):      # Espalhados, longe da jogada
            for index in range(3):
                self.robot(team, index, x, 20.0 + 45.0 * index)
        self.ball(85.0, 65.0)

    def field(self, x, y):
        return (x, y) if self.sign > 0 else (170.0 - x, 130.0 - y)

    def robot(self, team, index, x, y, command=0.0):
        robot = self.teams[team].robots[index]
        robot.set_position(*self.field(x, y))
        robot.angle = 0.0
        robot.target_velocity[:] = (self.sign * command, 0.0)

    def ball(self, x, y):
        self.ball_object.body.position = self.field(x, y)
        self.ball_object.body.velocity = (0.0, 0.0)

    def run(self, seconds=PHYSICS_DT):
        """Primeira decisão dentro do tempo, ou None."""
        for _ in range(math.ceil(seconds / PHYSICS_DT)):
            decision = self.referee.evaluate(PHYSICS_DT)
            if decision is not None:
                return decision
        return None


def goal(case, called, rng):
    depth = rng.uniform(0.05, 7.0) if called else -rng.uniform(0.05, 2 * R)
    case.ball(10.0 - R - depth, rng.uniform(48.0, 82.0))
    return case.run(), "GOAL", O


def two_defenders(case, called, rng):
    y = rng.uniform(40.0, 85.0)            # O goleiro, 15 cm acima, continua na área
    case.ball(20.0, y)
    case.robot(D, 0, 14.0, y + 15.0)
    case.robot(O, 1, 20.0 + BALL_GAP, y)
    first = case.run()
    # Marcada: o segundo defensor entra e disputa a bola. Legal: entra longe dela.
    gap = BALL_GAP if called else BALL_GAP + rng.uniform(2.0, 6.0)
    case.robot(D, 1, 20.0, y - gap, command=-30.0)
    return first or case.run(), "PENALTY", O


def two_attackers(case, called, rng):
    # Longe do arco. Legal: o segundo atacante toca a bola, mas fica fora da área.
    y = rng.choice((rng.uniform(38.0, 44.0), rng.uniform(86.0, 92.0)))
    inside = -rng.uniform(0.2, 5.0) if called else rng.uniform(0.05, 1.5)
    x = 25.0 + L / 2 + inside
    case.ball(x - BALL_GAP, y)
    case.robot(D, 0, 14.0, 65.0)
    case.robot(O, 0, 18.0, 65.0 + math.copysign(12.0, 65.0 - y))
    first = case.run()
    case.robot(O, 1, x, y, command=-30.0)
    return first or case.run(), "GOALKICK", D


def held_ball(case, called, rng):
    y = rng.uniform(45.0, 85.0)
    case.robot(D, 0, 14.0, y)
    case.ball(14.0 + BALL_GAP, y)
    return case.run(10.1 if called else rng.uniform(5.0, 9.9)), "PENALTY", O


def pushed_goalkeeper(case, called, rng):
    x, y = rng.uniform(14.0, 18.0), rng.uniform(40.0, 90.0)
    case.robot(D, 0, x, y)
    # Legal: o mesmo contato, sem comando contra o goleiro.
    case.robot(O, 1, x + TOUCH, y, command=-rng.uniform(20.0, 90.0) if called else 0.0)
    return case.run(1.2), "GOALKICK", D


def pushed_opponent(case, called, rng):
    x, y = rng.uniform(50.0, 110.0), rng.uniform(35.0, 50.0)
    speed = rng.uniform(20.0, 90.0)
    case.robot(D, 1, x, y, command=speed)
    # Legal: os dois se empurram.
    case.robot(O, 1, x + TOUCH, y, command=0.0 if called else -speed)
    return case.run(1.2), "FREE_KICK", O


def stuck_in_area(case, called, rng):
    y = rng.uniform(45.0, 85.0)
    case.robot(D, 0, 14.0, y)
    case.ball(14.0 + BALL_GAP, y)
    case.robot(O, 1, 14.0 + 2 * BALL_GAP, y)
    return case.run(10.1 if called else rng.uniform(5.0, 9.9)), "GOALKICK", D


def stuck_outside(case, called, rng):
    x, y = rng.uniform(70.0, 120.0), rng.uniform(95.0, 120.0)
    case.ball(x, y)
    if called:
        return case.run(10.1), "FREE_BALL", None
    # Legal: a bola anda devagar, e em 12 s sai várias vezes do raio de 6 cm.
    speed = rng.uniform(1.0, 2.5)
    for step in range(round(12.0 / PHYSICS_DT)):
        case.ball(x - speed * step * PHYSICS_DT, y)
        decision = case.run()
        if decision is not None:
            return decision, "FREE_BALL", None
    return None, "FREE_BALL", None


RULES = {
    "goal": goal, "two_defenders": two_defenders, "two_attackers": two_attackers,
    "held_ball": held_ball, "pushed_goalkeeper": pushed_goalkeeper,
    "pushed_opponent": pushed_opponent, "stuck_in_area": stuck_in_area,
    "stuck_outside": stuck_outside,
}


def expected_decision(kind, team, simulation):
    """A decisão que favorece o time; a bola livre não favorece ninguém."""
    if team is None:
        return Decisions.FREE_BALL
    side = "ALLY" if team is simulation.blue_team else "ENEMY"
    return Decisions[f"{side}_GOAL" if kind == "GOAL" else f"{kind}_{side}"]


def check(simulation, scene, called, rng, blue_defends, second_half):
    simulation.reset()
    referee = simulation.arbitrator
    referee.start_match()
    if second_half:
        referee._next_period(MatchPhase.SECOND_HALF, 300)
        referee.game_on()
    teams = (simulation.blue_team, simulation.red_team)
    defender, opponent = teams if blue_defends else teams[::-1]
    decision, kind, role = scene(Case(simulation, defender, opponent), called, rng)
    if not called:
        return decision is None
    return decision == expected_decision(
        kind, {D: defender, O: opponent, None: None}[role], simulation)


def main():
    parser = argparse.ArgumentParser(description="E3: decisões do árbitro.")
    parser.add_argument("--cases", type=int, default=50,
                        help="sorteios por regra, tipo de caso, time e tempo")
    parser.add_argument("--seed", type=int, default=0)
    options = parser.parse_args()
    simulation, rng = Simulation(seed=options.seed), random.Random(options.seed)
    rows = []
    for name, scene in RULES.items():
        row = {"rule": name}
        for called in (True, False):
            results = [check(simulation, scene, called, rng, blue, second)
                       for blue in (True, False) for second in (False, True)
                       for _ in range(options.cases)]
            label = "called" if called else "legal"
            row.update({f"{label}_cases": len(results), f"{label}_correct": sum(results)})
        rows.append(row)
        print(row)
    measure.write_csv(measure.RESULTS / "e3_referee.csv", rows)
    simulation.shutdown()


if __name__ == "__main__":
    main()
