"""
Ponto de entrada do FoxSIM: python main.py

Escolha aqui a classe de estratégia de cada time. Ela pode vir de qualquer
módulo, desde que herde de foxsim.Strategy.
"""
import sys
from pathlib import Path

# O pacote foxsim fica em src. Com ele instalado pelo pip, esta linha é dispensável.
sys.path.insert(0, str(Path(__file__).resolve().parent / "src"))

from foxsim import Simulation
from intelligence.team import AggressiveTeam, DefensiveTeam


if __name__ == "__main__":
    simulation = Simulation(
        blue_strategy=AggressiveTeam,    # Time A: ataca para a direita no 1º tempo
        red_strategy=DefensiveTeam,      # Time B: ataca para a esquerda no 1º tempo
        autonomous_positioning=True,
    )
    simulation.run()
