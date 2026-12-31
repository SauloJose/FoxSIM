"""
Roda partidas em lote, sem janela, e salva um CSV com uma linha por partida.

    python experiments/batch.py --a intelligence.team:AggressiveTeam \\
        --b intelligence.team:DefensiveTeam --matches 10 --seed 0 --swap-sides

As colunas e a medida de posse estão explicadas em experiments/README.md.
"""
import argparse
import csv
import importlib
import os
import sys
import time
from pathlib import Path

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("FOXSIM_UI_SCALE", "1.0")     # Nada é desenhado
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT)]

from foxsim import Simulation, Strategy
from foxsim.config import BALL_RADIUS_CM, PHYSICS_DT
from foxsim.simulator.rules.rules import (
    BALL_CONTACT_GAP, Decisions, GameState, distance_to_robot)

FOULS = {
    Decisions.PENALTY_ALLY: "penalties", Decisions.PENALTY_ENEMY: "penalties",
    Decisions.FREE_KICK_ALLY: "free_kicks", Decisions.FREE_KICK_ENEMY: "free_kicks",
    Decisions.GOALKICK_ALLY: "goal_kicks", Decisions.GOALKICK_ENEMY: "goal_kicks",
}
COLUMNS = [
    "match", "seed", "strategy_a", "strategy_b", "side_a", "goals_a", "goals_b",
    "fouls_a", "fouls_b", "penalties_a", "penalties_b", "free_kicks_a", "free_kicks_b",
    "goal_kicks_a", "goal_kicks_b", "impasses", "possession_a", "possession_b",
    "possession_steps", "play_steps", "steps", "simulated_s", "wall_s",
    "autonomous_positioning", "yellow_cards_a", "yellow_cards_b",
    "positioning_s_a", "positioning_s_b", "ball_pushes",
]


class Match(Simulation):
    """Partida que conta passos, faltas e posse. O índice 0 é o time azul."""

    def __init__(self, blue, red, seed, autonomous_positioning=None):
        super().__init__(blue_strategy=blue, red_strategy=red, seed=seed,
                         autonomous_positioning=autonomous_positioning)
        self.steps = 0
        self.play_steps = 0
        self.fouls = {kind: [0, 0] for kind in ("penalties", "free_kicks", "goal_kicks")}
        self.impasses = 0
        self.possession = [0, 0]
        self._owner = None

    def play(self):
        """Joga do início ao fim, o mais rápido possível."""
        self.game_started = True
        self.arbitrator.start_match()
        while self.game_started:
            self._step(PHYSICS_DT)

    def _step(self, dt):
        self.steps += 1
        in_play = self.arbitrator.state == GameState.GAME_ON
        super()._step(dt)
        if in_play:
            self.play_steps += 1
            if self.arbitrator.state == GameState.GAME_ON:
                self._measure_possession()

    def _measure_possession(self):
        touching = [
            any(distance_to_robot(robot, self.ball.x, self.ball.y)
                <= BALL_RADIUS_CM + BALL_CONTACT_GAP
                for robot in team.robots if robot.active)
            for team in (self.blue_team, self.red_team)]
        if touching[0] != touching[1]:
            self._owner = 0 if touching[0] else 1
        if self._owner is not None:
            self.possession[self._owner] += 1

    def handle_arbitrator_decision(self, decision):
        if decision is not None:
            self._owner = None      # Bola parada: a posse recomeça do zero
            if self.arbitrator.reason.startswith("Impasse"):
                self.impasses += 1
            elif decision in FOULS:
                # O nome da decisão traz o time beneficiado; o infrator é o outro.
                offender = 1 if decision.name.endswith("ALLY") else 0
                self.fouls[FOULS[decision]][offender] += 1
        super().handle_arbitrator_decision(decision)


def load_strategy(name):
    """Importa "pacote.modulo:Classe"; "none" deixa o time parado."""
    if name.lower() == "none":
        return None
    module, _, attribute = name.partition(":")
    try:
        strategy = getattr(importlib.import_module(module), attribute)
    except (ImportError, AttributeError, ValueError) as error:
        raise argparse.ArgumentTypeError(f"{name!r}: {error}")
    if not (isinstance(strategy, type) and issubclass(strategy, Strategy)):
        raise argparse.ArgumentTypeError(f"{name!r} não é uma classe Strategy")
    return strategy


def schedule(matches, seed, swap_sides):
    """
    Semente e lado de cada partida. Com troca de lados, cada semente é usada em
    duas partidas seguidas, com a estratégia A de um lado e depois do outro.
    """
    if matches < 1:
        raise ValueError("O número de partidas deve ser positivo.")
    if not swap_sides:
        return [(seed + index, False) for index in range(matches)]
    if matches % 2:
        raise ValueError("Com troca de lados, o número de partidas deve ser par.")
    return [(seed + index // 2, index % 2 == 1) for index in range(matches)]


def run_match(strategy_a, strategy_b, seed, swapped=False, autonomous_positioning=None):
    """Joga uma partida e devolve as medidas, por estratégia e não por cor."""
    blue, red = (strategy_b, strategy_a) if swapped else (strategy_a, strategy_b)
    match = Match(blue, red, seed, autonomous_positioning)
    try:
        start = time.perf_counter()
        match.play()
        wall = time.perf_counter() - start
    finally:
        match.shutdown()

    a, b = (1, 0) if swapped else (0, 1)
    owned = sum(match.possession)
    row = {
        "seed": seed, "side_a": "right" if swapped else "left",
        "impasses": match.impasses, "possession_steps": owned,
        "play_steps": match.play_steps, "steps": match.steps,
        "simulated_s": round(match.steps * PHYSICS_DT, 3), "wall_s": round(wall, 3),
        "autonomous_positioning": int(bool(match.arbitrator.autonomous_teams)),
        "ball_pushes": match.arbitrator.ball_pushes,
    }
    for name, index in (("a", a), ("b", b)):
        row[f"goals_{name}"] = match.arbitrator.score[index]
        row[f"fouls_{name}"] = sum(count[index] for count in match.fouls.values())
        row[f"possession_{name}"] = (
            round(match.possession[index] / owned, 4) if owned else "")
        times = match.arbitrator.positioning_times[index]
        row[f"yellow_cards_{name}"] = match.arbitrator.yellow_cards[index]
        row[f"positioning_s_{name}"] = round(sum(times) / len(times), 3) if times else ""
        for kind, count in match.fouls.items():
            row[f"{kind}_{name}"] = count[index]
    return row


def main(arguments=None):
    parser = argparse.ArgumentParser(description="Partidas do FoxSIM em lote, sem janela.")
    parser.add_argument("--a", default="intelligence.team:AggressiveTeam",
                        help="estratégia A, como pacote.modulo:Classe, ou none")
    parser.add_argument("--b", default="intelligence.team:DefensiveTeam", help="estratégia B")
    parser.add_argument("--matches", type=int, default=10, help="número de partidas")
    parser.add_argument("--seed", type=int, default=0, help="semente da primeira partida")
    parser.add_argument("--swap-sides", action="store_true",
                        help="joga cada semente duas vezes, trocando os lados")
    parser.add_argument("--autonomous-positioning", action="store_true", default=None,
                        help="os times levam os próprios robôs às posições das marcações")
    parser.add_argument("--output", type=Path, default=ROOT / "experiments" / "results" / "batch.csv")
    options = parser.parse_args(arguments)
    # Permite estratégias da pasta em que o comando é executado.
    sys.path.append(os.getcwd())
    try:
        strategy_a, strategy_b = load_strategy(options.a), load_strategy(options.b)
        matches = schedule(options.matches, options.seed, options.swap_sides)
    except (argparse.ArgumentTypeError, ValueError) as error:
        parser.error(str(error))

    options.output.parent.mkdir(parents=True, exist_ok=True)
    with open(options.output, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, COLUMNS)
        writer.writeheader()
        for number, (seed, swapped) in enumerate(matches, 1):
            row = run_match(strategy_a, strategy_b, seed, swapped,
                            options.autonomous_positioning)
            row.update(match=number, strategy_a=options.a, strategy_b=options.b)
            writer.writerow(row)
            file.flush()
            print(f"{number}/{len(matches)}  semente {seed}  A à "
                  f"{'direita' if swapped else 'esquerda'}  "
                  f"{row['goals_a']} x {row['goals_b']}  {row['wall_s']:.1f} s")
    print(f"Resultados em {options.output}")


if __name__ == "__main__":
    main()
