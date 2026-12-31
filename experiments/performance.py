"""
E1: desempenho sem janela.

    python experiments/performance.py

Joga a mesma partida completa em 10 processos, um de cada vez, e mede passos por
segundo, fator de tempo real e memória. Feche outros programas antes de medir.
"""
import argparse
import json
import statistics
from pathlib import Path

import measure


def worker(seed, autonomous):
    from batch import load_strategy, run_match
    before = measure.peak_memory_mib()
    row = run_match(load_strategy("intelligence.team:AggressiveTeam"),
                    load_strategy("intelligence.team:DefensiveTeam"), seed,
                    autonomous_positioning=autonomous)
    return {
        "seed": seed, "steps": row["steps"], "simulated_s": row["simulated_s"],
        "wall_s": row["wall_s"], "steps_per_s": round(row["steps"] / row["wall_s"], 1),
        "real_time_factor": round(row["simulated_s"] / row["wall_s"], 3),
        "memory_before_match_mib": round(before, 1),
        "peak_memory_mib": round(measure.peak_memory_mib(), 1),
    }


def plot(rows, suffix=""):
    panels = (("steps_per_s", "Simulation steps per second", "{:,.0f}"),
              ("real_time_factor", "Real-time factor (×)", "{:.1f}"),
              ("peak_memory_mib", "Peak memory (MiB)", "{:.1f}"))
    figure, axes = measure.new_figure(3, 7.2, 2.6)
    for axis, (column, title, form) in zip(axes, panels):
        values = [row[column] for row in rows]
        median = statistics.median(values)
        axis.axhline(median, color=measure.MUTED, linewidth=1)
        axis.plot([row["run"] for row in rows], values, "o", color=measure.BLUE,
                  markersize=6, markeredgecolor="white", markeredgewidth=0.8)
        axis.text(0.02, 0.05, f"Median {form.format(median)}", transform=axis.transAxes)
        axis.set_title(title, loc="left")
        axis.set_xlabel("Run")
        axis.set_xticks(range(1, len(rows) + 1, 3))
        axis.set_ylim(0, max(values) * 1.2)
        axis.yaxis.set_major_formatter(lambda value, _: f"{value:,.0f}")
        axis.grid(axis="y", color=measure.GRID, linewidth=0.8)
        axis.tick_params(length=0)
    measure.save_figure(figure, f"e1_performance{suffix}")


def main():
    parser = argparse.ArgumentParser(description="E1: desempenho sem janela.")
    parser.add_argument("--runs", type=int, default=10)
    parser.add_argument("--seed", type=int, default=0)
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
        plot(measure.read_csv(measure.RESULTS / f"e1_performance{suffix}.csv"), suffix)
        return

    measure.RESULTS.mkdir(parents=True, exist_ok=True)
    measure.write_csv(measure.RESULTS / f"e1_machine{suffix}.csv", [measure.machine()])
    rows = []
    for run in range(1, options.runs + 1):
        # Um processo por vez: execuções simultâneas disputariam o processador.
        result = measure.worker_result(
            measure.start_worker(Path(__file__), "--seed", options.seed, *flags))
        rows.append({"run": run, **result})
        print(rows[-1], flush=True)
    measure.write_csv(measure.RESULTS / f"e1_performance{suffix}.csv", rows)
    summary = []
    for column in ("steps_per_s", "real_time_factor", "peak_memory_mib"):
        values = [row[column] for row in rows]
        summary.append({
            "metric": column, "runs": len(values), "mean": round(statistics.mean(values), 3),
            "std": round(statistics.stdev(values), 3) if len(values) > 1 else "",
            "median": round(statistics.median(values), 3),
            "min": min(values), "max": max(values)})
        print(summary[-1])
    measure.write_csv(measure.RESULTS / f"e1_summary{suffix}.csv", summary)
    plot(rows, suffix)


if __name__ == "__main__":
    main()
