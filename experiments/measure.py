"""Funções comuns às medições: processos separados, CSV, máquina e figuras."""
import csv
import json
import os
import platform
import subprocess
import sys
from datetime import datetime
from importlib.metadata import version
from pathlib import Path

RESULTS = Path(__file__).resolve().parent / "results"
INK, MUTED, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, RED, ORANGE = "#257de0", "#ec4647", "#f47230"


def start_worker(script, *arguments):
    """Inicia `script --worker ...` em um processo novo de Python."""
    return subprocess.Popen(
        [sys.executable, str(script), "--worker", *map(str, arguments)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        env=dict(os.environ, PYTHONIOENCODING="utf-8"), encoding="utf-8")


def worker_result(process):
    """Espera o processo e lê o JSON da última linha que ele imprimiu."""
    output, errors = process.communicate()
    if process.returncode:
        raise RuntimeError(errors)
    return json.loads(output.splitlines()[-1])


def write_csv(path, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def read_csv(path):
    """Lê um CSV das medições, com números onde for possível."""
    def number(text):
        try:
            return float(text)
        except ValueError:
            return text
    with open(path, newline="", encoding="utf-8") as file:
        return [{key: number(value) for key, value in row.items()}
                for row in csv.DictReader(file)]


def _processor():
    if sys.platform == "win32":
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                             r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    try:
        for line in Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.partition(":")[2].strip()
    except OSError:
        pass
    return platform.processor()


def machine():
    """Máquina e versões usadas. Não inclui o nome do computador nem do usuário."""
    import psutil
    return {
        "date": datetime.now().isoformat(timespec="seconds"),
        "cpu": _processor(),
        "physical_cores": psutil.cpu_count(logical=False),
        "logical_cores": psutil.cpu_count(),
        "ram_gib": round(psutil.virtual_memory().total / 2 ** 30, 1),
        "cpu_load_before_percent": psutil.cpu_percent(interval=2.0),
        "os": platform.platform(),
        "python": platform.python_version(),
        "pymunk": version("pymunk"),
        "pygame_ce": version("pygame-ce"),
        "numpy": version("numpy"),
    }


def peak_memory_mib():
    """Maior memória residente do processo até agora."""
    if sys.platform == "win32":
        import psutil
        return psutil.Process().memory_info().peak_wset / 2 ** 20
    import resource
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return peak / 2 ** 20 if sys.platform == "darwin" else peak / 2 ** 10


def new_figure(columns, width, height, **options):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    plt.rcParams.update({
        "font.family": "sans-serif", "font.size": 9, "text.color": INK,
        "axes.labelcolor": MUTED, "axes.edgecolor": GRID, "axes.titlesize": 10,
        "axes.spines.top": False, "axes.spines.right": False, "axes.axisbelow": True,
        "xtick.color": MUTED, "ytick.color": MUTED, "pdf.fonttype": 42,
    })
    return plt.subplots(1, columns, figsize=(width, height), layout="constrained", **options)


def save_figure(figure, name):
    """PNG para conferir e PDF vetorial para o artigo."""
    RESULTS.mkdir(parents=True, exist_ok=True)
    for extension in ("png", "pdf"):
        figure.savefig(RESULTS / f"{name}.{extension}", dpi=300)
