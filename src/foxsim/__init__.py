"""
FoxSIM: simulador 2D de futebol de robôs (VSSS).

    from foxsim import Simulation, Strategy

Crie uma classe Strategy e passe-a a Simulation, uma para cada time.
"""
from .config import VERSION
from .simulator.simulation import Simulation
from .simulator.strategy import Restart, Strategy, TeamInfo

__version__ = str(VERSION)
__all__ = ["Restart", "Simulation", "Strategy", "TeamInfo"]
