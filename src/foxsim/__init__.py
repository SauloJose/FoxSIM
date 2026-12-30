"""
FoxSIM: simulador 2D de futebol de robôs (VSSS).

    from foxsim import Simulation, Strategy

Crie uma classe Strategy e passe-a a Simulation, uma para cada time.
"""
from .config import VERSION
from .simulator.simulation import Simulation
from .simulator.strategy import Strategy, TeamInfo

__version__ = str(VERSION)
__all__ = ["Simulation", "Strategy", "TeamInfo"]
