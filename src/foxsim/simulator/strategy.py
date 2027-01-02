"""
strategy.py

Interface entre o simulador e as estratégias, que são programadas fora dele.

Uma estratégia herda de `Strategy` e implementa `step()`. O simulador só conhece
essa interface; a classe de cada time é passada a `Simulation`, em main.py.

`position()` é opcional: só é usado com AUTONOMOUS_POSITIONING, em config.py.
"""
from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class TeamInfo:
    """O que uma estratégia sabe sobre o time que vai controlar, no lado atual."""
    name: str                # "BLUE" ou "RED"
    attack_sign: int         # +1 ataca para a direita (x crescente), -1 para a esquerda
    own_goal: tuple          # Centro da linha do próprio gol (cm)
    enemy_goal: tuple        # Centro da linha do gol adversário (cm)
    robots: tuple            # Os três robôs: goleiro, atacante 1 e atacante 2


@dataclass(frozen=True)
class Restart:
    """Uma marcação do árbitro, do ponto de vista de um time."""
    kind: str                # "KICKOFF", "PENALTY", "FREE_KICK", "GOAL_KICK" ou "FREE_BALL"
    is_ours: bool            # O time é o beneficiado; na bola livre, nenhum é
    quadrant: int | None     # Só na bola livre: 1 a 4, anti-horário a partir do alto à direita
    time_left: float         # Segundos simulados que restam para se posicionar
    references: dict         # id_robot -> (x, y) em que o robô deve parar (cm)
    # id_robot -> ângulo de referência (rad), ou None se for livre. O árbitro não o exige.
    angles: dict = field(default_factory=dict)


class Strategy(ABC):
    """
    Interface que toda estratégia implementa para controlar um time.

    Na troca de lado do 2º tempo, o simulador cria a estratégia de novo, com o
    `team` do novo lado.
    """

    def __init__(self, team):
        self.team = team

    @abstractmethod
    def step(self, robots, opponents, ball, dt):
        """
        Decide e comanda os robôs. Chamado a cada passo com a bola em jogo.

        robots, opponents: robôs em campo (podem ser menos de três)
        ball: a bola
        dt: duração do passo (s)
        """

    def position(self, robots, opponents, ball, restart, dt):
        """
        Leva os robôs às posições da marcação (opcional). Chamado a cada passo com
        a bola parada, no lugar de step(). Sem este método, o árbitro os coloca.

        restart: a marcação, com o tempo restante e a referência de cada robô
        """

    @property
    def positions_itself(self):
        """True se a classe implementa position()."""
        return type(self).position is not Strategy.position


def create_strategy(strategy_class, team):
    """
    Cria a estratégia de um time a partir da classe escolhida.
    None deixa o time parado.
    """
    if strategy_class is None:
        return None
    if not (isinstance(strategy_class, type) and issubclass(strategy_class, Strategy)):
        raise TypeError(
            f"A estratégia do time {team.name} deve ser uma classe que herda de "
            f"Strategy, sem parênteses; recebido: {strategy_class!r}")
    return strategy_class(team)
