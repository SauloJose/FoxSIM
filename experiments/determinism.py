"""
E2: reprodutibilidade.

    python experiments/determinism.py

Joga a mesma partida completa, com a mesma semente, em 30 processos separados.
Compara a posição final de cada corpo e um resumo SHA-256 do estado em todos os
passos, que só coincide se as partidas forem idênticas bit a bit.
"""
import argparse
import hashlib
import json
import math
import struct
from itertools import combinations
from pathlib import Path

import measure

BODIES = ("Ball", "Left 0", "Left 1", "Left 2", "Right 0", "Right 1", "Right 2")


def worker(seed, autonomous):
    from batch import Match, load_strategy

    class Recorded(Match):
        digest = hashlib.sha256()

        def bodies(self):
            return [self.ball.body] + [robot.body for robot in self.bots]

        def _step(self, dt):
            super()._step(dt)
            for body in self.bodies():
                self.digest.update(struct.pack(
                    "<6d", *body.position, body.angle, *body.velocity, body.angular_velocity))

    match = Recorded(load_strategy("intelligence.team:AggressiveTeam"),
                     load_strategy("intelligence.team:DefensiveTeam"), seed, autonomous)
    match.play()
    result = {"seed": seed, "steps": match.steps, "goals_left": match.arbitrator.score[0],
              "goals_right": match.arbitrator.score[1], "sha256": match.digest.hexdigest()}
    for name, body in zip(BODIES, match.bodies()):
        # O JSON e o CSV guardam todos os dígitos de cada número.
        result[f"{name} x"], result[f"{name} y"] = body.position
    match.shutdown()
    return result


def differences(rows):
    """Maior distância, entre duas execuções quaisquer, da posição final de cada corpo."""
    return [{"body": name, "max_difference_cm": max(
        (math.dist((a[f"{name} x"], a[f"{name} y"]), (b[f"{name} x"], b[f"{name} y"]))
         for a, b in combinations(rows, 2)), default=0.0)} for name in BODIES]


def plot(rows, summary, suffix=""):
    figure, (field, bars) = measure.new_figure(
        2, 7.2, 3.0, gridspec_kw={"width_ratios": (1.35, 1)})
    # Campo de 150 x 130 cm; as coordenadas do simulador começam em x = 10.
    field.plot((10, 160, 160, 10, 10), (0, 0, 130, 130, 0), color=measure.MUTED, linewidth=1)
    field.plot((85, 85), (0, 130), color=measure.GRID, linewidth=1)
    for name in BODIES:
        team, _, number = name.partition(" ")
        color, marker, size = {"Ball": (measure.ORANGE, "o", 6), "Left": (measure.BLUE, "s", 11),
                               "Right": (measure.RED, "D", 10)}[team]
        for row in rows:
            field.plot(row[f"{name} x"], row[f"{name} y"], marker, color=color, markersize=size,
                       markeredgecolor="white", markeredgewidth=0.8)
        field.text(rows[0][f"{name} x"], rows[0][f"{name} y"], number, color="white",
                   fontsize=7, ha="center", va="center_baseline")
        if number in ("", "0"):
            field.plot([], [], marker, color=color, markersize=6,
                       label="Ball" if team == "Ball" else f"{team} team")
    field.legend(loc="upper center", bbox_to_anchor=(0.5, -0.2), ncols=3, fontsize=8,
                 frameon=False)
    field.set_title(f"Final positions, {len(rows)} runs overlaid", loc="left")
    field.set(xlabel="x (cm)", ylabel="y (cm)", aspect="equal", xlim=(5, 165), ylim=(-5, 135))

    values = [row["max_difference_cm"] for row in summary]
    places = range(len(values))
    bars.plot(values, places, "o", color=measure.BLUE, markersize=6, clip_on=False, zorder=3)
    for value, place in zip(values, places):
        bars.annotate(f"{value:.3g}", (value, place), (8, 0),
                      textcoords="offset points", va="center")
    bars.set_yticks(places, BODIES)
    bars.invert_yaxis()
    bars.set_xlim(0, max(values) * 1.25 or 1.0)
    bars.set_title("Largest difference between runs", loc="left")
    bars.set_xlabel("Distance (cm)")
    bars.grid(axis="x", color=measure.GRID, linewidth=0.8)
    for axis in (field, bars):
        axis.tick_params(length=0)
    measure.save_figure(figure, f"e2_determinism{suffix}")


def main():
    parser = argparse.ArgumentParser(description="E2: reprodutibilidade.")
    parser.add_argument("--runs", type=int, default=30)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--parallel", type=int, default=5, help="processos simultâneos")
    parser.add_argument("--plot-only", action="store_true",
                        help="refaz a figura a partir dos CSV, sem medir de novo")
    parser.add_argument("--autonomous-positioning", action="store_true",
                        help="liga o posicionamento autônomo; os arquivos ganham _autonomous")
    parser.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    options = parser.parse_args()
    if options.worker:
        print(json.dumps(worker(options.seed, options.autonomous_positioning)))
        return
    suffix = "_autonomous" if options.autonomous_positioning else ""
    flags = ["--autonomous-positioning"] if options.autonomous_positioning else []
    if options.plot_only:
        plot(measure.read_csv(measure.RESULTS / f"e2_final_positions{suffix}.csv"),
             measure.read_csv(measure.RESULTS / f"e2_max_difference{suffix}.csv"), suffix)
        return

    measure.RESULTS.mkdir(parents=True, exist_ok=True)
    measure.write_csv(measure.RESULTS / f"e2_machine{suffix}.csv", [measure.machine()])
    rows = []
    while len(rows) < options.runs:
        size = min(options.parallel, options.runs - len(rows))
        group = [measure.start_worker(Path(__file__), "--seed", options.seed, *flags)
                 for _ in range(size)]
        for process in group:
            rows.append({"run": len(rows) + 1, **measure.worker_result(process)})
        print(f"{len(rows)}/{options.runs}", flush=True)
    summary = differences(rows)
    measure.write_csv(measure.RESULTS / f"e2_final_positions{suffix}.csv", rows)
    measure.write_csv(measure.RESULTS / f"e2_max_difference{suffix}.csv", summary)
    plot(rows, summary, suffix)
    print(f"Maior diferença de posição final: {max(r['max_difference_cm'] for r in summary)} cm")
    print(f"Trajetórias diferentes: {len({row['sha256'] for row in rows})} (1 = todas idênticas)")


if __name__ == "__main__":
    main()
