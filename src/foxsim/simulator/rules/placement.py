"""
placement.py

Posicionamento dos robôs e da bola em cada reinício, conforme as figuras 2 a 5
do regulamento IEEE VSSS.

As posições são dadas como (u, v), em cm a partir do centro do campo e do ponto
de vista de um time: u cresce na direção do gol adversário (-75 é a própria
linha de gol) e v é o deslocamento lateral.

Cada cobrança só calcula as posições e devolve um `Placement`; `apply()` é quem
move a bola e os robôs.
"""
import math
from dataclasses import dataclass, field

from foxsim.config import (
    PLACEMENT_NOISE_CM, PLACEMENT_NOISE_DEG, ROBOT_SIZE_CM, fieldC, fieldEx1, fieldEx3,
)

CENTER_X, CENTER_Y = float(fieldC[0]), float(fieldC[1])
HALF_LENGTH = float(fieldEx3[0] - fieldEx1[0]) / 2.0
HALF_WIDTH = float(fieldEx1[1] - fieldEx3[1]) / 2.0
HALF_ROBOT = ROBOT_SIZE_CM / 2.0

MARK_U = 37.5                  # Marcas de pênalti/tiro livre e de bola livre
MARK_V = 40.0                  # Marcas de bola livre
AREA_LINE_U = 60.0             # Linha da área do gol
KICKER_GAP = 12.0              # Distância do cobrador à bola
FREE_BALL_GAP = 20.0           # Distância dos disputantes à bola livre
GOAL_LINE_U = HALF_LENGTH - HALF_ROBOT   # Goleiro com um lado na linha do gol
MIN_ROBOT_GAP = 12.0           # Evita sobrepor robôs ao reposicionar


@dataclass
class Placement:
    """Onde ficam a bola e os robôs em um reinício."""
    ball: tuple
    # Robô -> (x, y, ângulo). Ângulo None: o robô fica onde está, parado.
    spots: dict = field(default_factory=dict)
    active: tuple = ()           # Só estes ficam em campo; vazio: não muda nada
    quadrant: int | None = None  # Bola livre: 1 a 4, anti-horário a partir de x e y altos


class SetPieces:
    """Calcula e executa os reposicionamentos ordenados pelo árbitro."""

    def __init__(self, ball, allies, enemies):
        self.ball = ball
        self.allies = allies
        self.enemies = enemies
        self.swapped = False     # True: os times já trocaram de lado
        self.noise_rng = None    # Gerador da variação de cada colocação; None: exata

    # --- Auxiliares -------------------------------------------------------
    def sign(self, team):
        """+1 para o time que ataca para a direita, -1 para o outro."""
        return 1.0 if (team is self.allies) != self.swapped else -1.0

    def opponent(self, team):
        return self.enemies if team is self.allies else self.allies

    def to_field(self, team, u, v):
        # Rotação de 180 graus: o posicionamento é o mesmo para os dois times.
        sign = self.sign(team)
        return CENTER_X + sign * u, CENTER_Y + sign * v

    def spot(self, team, u, v, heading=0.0):
        """Posição e ângulo no campo; heading 0 aponta para o gol adversário."""
        return (*self.to_field(team, u, v),
                math.radians(heading) + (0.0 if self.sign(team) > 0 else math.pi))

    def apply(self, placement, robots=None):
        """Coloca a bola e os robôs. Com `robots`, move só esses robôs."""
        if robots is None:
            if placement.active:
                self.set_active(*placement.active)
            self.place_ball(*placement.ball)
            robots = placement.spots
        for robot in robots:
            x, y, angle = placement.spots[robot]
            if angle is None and (robot.x, robot.y) == (x, y):
                robot.stop()
                continue
            if angle is not None:
                x, y, angle = self._vary(x, y, angle)
            robot.set_position(x, y)
            if angle is not None:
                robot.angle = angle

    def _vary(self, x, y, angle):
        """Pequena variação sorteada, como a de quem põe o robô no campo."""
        if self.noise_rng is None:
            return x, y, angle
        shift = self.noise_rng.uniform
        limit = math.radians(PLACEMENT_NOISE_DEG)
        return (x + shift(-PLACEMENT_NOISE_CM, PLACEMENT_NOISE_CM),
                y + shift(-PLACEMENT_NOISE_CM, PLACEMENT_NOISE_CM),
                angle + shift(-limit, limit))

    def place_ball(self, x, y):
        self.ball.position = (x, y)
        self.ball.body.velocity = (0.0, 0.0)
        self.ball.body.angular_velocity = 0.0

    def set_active(self, *active):
        """Mantém em campo só os robôs indicados; sem argumentos, todos."""
        for team in (self.allies, self.enemies):
            for robot in team.robots:
                robot.active = not active or robot in active
                if not robot.active:
                    robot.set_position(*self.to_field(
                        team, -HALF_LENGTH - 60.0 - 15.0 * robot.id_robot, 0.0))

    # --- Cobranças --------------------------------------------------------
    def kickoff(self, team):
        """Regra 7: só quem tem a posse pode ficar no círculo central."""
        spots = {robot: self._initial_spot(robot)
                 for robot in self.allies.robots + self.enemies.robots}
        spots[team.robots[1]] = self.spot(team, -KICKER_GAP, 0.0)
        return Placement((CENTER_X, CENTER_Y), spots)

    def _initial_spot(self, robot):
        x, y, angle = robot.initial_x, robot.initial_y, robot.initial_theta
        if self.swapped:
            return 2.0 * CENTER_X - x, 2.0 * CENTER_Y - y, angle + math.pi
        return x, y, angle

    def free_kick(self, team):
        """Regra 12: defensores na linha da área, um em cada quadrante."""
        opponent = self.opponent(team)
        kicking, defending = team.robots, opponent.robots
        line = -(AREA_LINE_U - HALF_ROBOT)
        return Placement(self.to_field(team, MARK_U, 0.0), {
            kicking[0]: self.spot(team, -GOAL_LINE_U, 0.0, 90.0),
            kicking[1]: self.spot(team, MARK_U - KICKER_GAP, 0.0),
            kicking[2]: self.spot(team, -5.0, MARK_V),
            defending[0]: self.spot(opponent, -GOAL_LINE_U, 0.0, 90.0),
            defending[1]: self.spot(opponent, line, 22.0),
            defending[2]: self.spot(opponent, line, -22.0),
        })

    def penalty(self, team):
        """Regra 13: goleiro na linha do gol e os demais na outra metade."""
        opponent = self.opponent(team)
        kicking, defending = team.robots, opponent.robots
        return Placement(self.to_field(team, MARK_U, 0.0), {
            kicking[0]: self.spot(team, -GOAL_LINE_U, 0.0, 90.0),
            kicking[1]: self.spot(team, MARK_U - KICKER_GAP, 0.0),
            kicking[2]: self.spot(team, -5.0, MARK_V),
            defending[0]: self.spot(opponent, -GOAL_LINE_U, 0.0, 90.0),
            # A outra metade, vista pelo time que defende, tem u positivo.
            defending[1]: self.spot(opponent, 5.0, -22.0),
            defending[2]: self.spot(opponent, 5.0, MARK_V),
        })

    def shootout_kick(self, team):
        """Regra 8.2: apenas o cobrador e o goleiro adversário em campo."""
        opponent = self.opponent(team)
        kicker, goalkeeper = team.robots[1], opponent.robots[0]
        return Placement(self.to_field(team, MARK_U, 0.0), {
            kicker: self.spot(team, MARK_U - KICKER_GAP, 0.0),
            goalkeeper: self.spot(opponent, -GOAL_LINE_U, 0.0, 90.0),
        }, active=(kicker, goalkeeper))

    def goal_kick(self, team):
        """Regra 14: só o goleiro na área; adversários junto ao meio-campo."""
        opponent = self.opponent(team)
        kicking, waiting = team.robots, opponent.robots
        return Placement(self.to_field(team, -AREA_LINE_U, 0.0), {
            kicking[0]: self.spot(team, -GOAL_LINE_U, 0.0),
            kicking[1]: self.spot(team, -45.0, MARK_V),
            kicking[2]: self.spot(team, -45.0, -MARK_V),
            waiting[0]: self.spot(opponent, -GOAL_LINE_U, 0.0, 90.0),
            # Um único adversário no campo de ataque, encostado na linha central.
            waiting[1]: self.spot(opponent, HALF_ROBOT, 30.0),
            waiting[2]: self.spot(opponent, -HALF_ROBOT, -30.0),
        })

    def free_ball(self):
        """
        Regra 15: a bola vai para a marca do quadrante em que parou, com um robô
        de cada time a 20 cm. Só se move quem está no quadrante ou perto dela.
        """
        side_u = 1.0 if self.ball.x >= CENTER_X else -1.0
        side_v = 1.0 if self.ball.y >= CENTER_Y else -1.0
        mark = (CENTER_X + side_u * MARK_U, CENTER_Y + side_v * MARK_V)
        # Quem não for movido abaixo fica onde está.
        spots = {robot: (robot.x, robot.y, None)
                 for robot in self.allies.robots + self.enemies.robots}

        others = []
        for team in (self.allies, self.enemies):
            # Coordenadas da marca do ponto de vista do time.
            sign = self.sign(team)
            mark_u, mark_v = sign * side_u * MARK_U, sign * side_v * MARK_V
            line = sorted((1, 2), key=lambda i: (
                team.robots[i].distance_to(*mark), i))
            spots[team.robots[line[0]]] = self.spot(team, mark_u - FREE_BALL_GAP, mark_v)
            others.append((team, team.robots[line[1]], mark_v))
            goalkeeper = team.robots[0]
            own_u = sign * (goalkeeper.x - CENTER_X)
            if own_u > -AREA_LINE_U or goalkeeper.distance_to(*mark) < FREE_BALL_GAP:
                spots[goalkeeper] = self.spot(team, -GOAL_LINE_U, 0.0, 90.0)

        for team, robot, mark_v in others:
            in_quadrant = ((robot.x - CENTER_X) * side_u >= 0.0
                           and (robot.y - CENTER_Y) * side_v >= 0.0)
            if in_quadrant or robot.distance_to(*mark) < FREE_BALL_GAP:
                spots[robot] = self._free_spot(
                    team, robot, spots, -30.0, -math.copysign(35.0, mark_v))
        quadrant = {(1.0, 1.0): 1, (-1.0, 1.0): 2, (-1.0, -1.0): 3, (1.0, -1.0): 4}
        return Placement(mark, spots, quadrant=quadrant[side_u, side_v])

    def _free_spot(self, team, robot, spots, u, v):
        """(u, v) ou o ponto livre mais próximo, considerando os lugares já definidos."""
        others = [spot for other, spot in spots.items() if other is not robot]
        for shift_v in (0.0, 15.0, -15.0):
            for shift_u in (0.0, -15.0, 15.0):
                spot = self.spot(team, u + shift_u, v + shift_v)
                if all(math.hypot(x - spot[0], y - spot[1]) >= MIN_ROBOT_GAP
                       for x, y, _ in others):
                    return spot
        return self.spot(team, u, v)
