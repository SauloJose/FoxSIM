"""
placement.py

Posicionamento dos robôs e da bola em cada reinício, conforme as figuras 2 a 5
do regulamento IEEE VSSS.

As posições são dadas como (u, v), em cm a partir do centro do campo e do ponto
de vista de um time: u cresce na direção do gol adversário (-75 é a própria
linha de gol) e v é o deslocamento lateral.
"""
import math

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


class SetPieces:
    """Executa os reposicionamentos ordenados pelo árbitro."""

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

    def place(self, team, index, u, v, heading=0.0):
        """Coloca um robô; heading 0 aponta para o gol adversário."""
        robot = team.robots[index]
        self.put(robot, *self.to_field(team, u, v),
                 math.radians(heading) + (0.0 if self.sign(team) > 0 else math.pi))

    def put(self, robot, x, y, angle):
        x, y, angle = self._vary(x, y, angle)
        robot.set_position(x, y)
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
        for robot in self.allies.robots + self.enemies.robots:
            self.put(robot, *self._initial_spot(robot))
        self.place_ball(CENTER_X, CENTER_Y)
        self.place(team, 1, -KICKER_GAP, 0.0)

    def _initial_spot(self, robot):
        x, y, angle = robot.initial_x, robot.initial_y, robot.initial_theta
        if self.swapped:
            return 2.0 * CENTER_X - x, 2.0 * CENTER_Y - y, angle + math.pi
        return x, y, angle

    def free_kick(self, team):
        """Regra 12: defensores na linha da área, um em cada quadrante."""
        defending = self.opponent(team)
        self.place_ball(*self.to_field(team, MARK_U, 0.0))
        self.place(team, 0, -GOAL_LINE_U, 0.0, 90.0)
        self.place(team, 1, MARK_U - KICKER_GAP, 0.0)
        self.place(team, 2, -5.0, MARK_V)
        self.place(defending, 0, -GOAL_LINE_U, 0.0, 90.0)
        line = -(AREA_LINE_U - HALF_ROBOT)
        self.place(defending, 1, line, 22.0)
        self.place(defending, 2, line, -22.0)

    def penalty(self, team):
        """Regra 13: goleiro na linha do gol e os demais na outra metade."""
        defending = self.opponent(team)
        self.place_ball(*self.to_field(team, MARK_U, 0.0))
        self.place(team, 0, -GOAL_LINE_U, 0.0, 90.0)
        self.place(team, 1, MARK_U - KICKER_GAP, 0.0)
        self.place(team, 2, -5.0, MARK_V)
        self.place(defending, 0, -GOAL_LINE_U, 0.0, 90.0)
        # A outra metade, vista pelo time que defende, tem u positivo.
        self.place(defending, 1, 5.0, -22.0)
        self.place(defending, 2, 5.0, MARK_V)

    def shootout_kick(self, team):
        """Regra 8.2: apenas o cobrador e o goleiro adversário em campo."""
        defending = self.opponent(team)
        self.set_active(team.robots[1], defending.robots[0])
        self.place_ball(*self.to_field(team, MARK_U, 0.0))
        self.place(team, 1, MARK_U - KICKER_GAP, 0.0)
        self.place(defending, 0, -GOAL_LINE_U, 0.0, 90.0)

    def goal_kick(self, team):
        """Regra 14: só o goleiro na área; adversários junto ao meio-campo."""
        opponent = self.opponent(team)
        self.place_ball(*self.to_field(team, -AREA_LINE_U, 0.0))
        self.place(team, 0, -GOAL_LINE_U, 0.0)
        self.place(team, 1, -45.0, MARK_V)
        self.place(team, 2, -45.0, -MARK_V)
        self.place(opponent, 0, -GOAL_LINE_U, 0.0, 90.0)
        # Um único adversário no campo de ataque, encostado na linha central.
        self.place(opponent, 1, HALF_ROBOT, 30.0)
        self.place(opponent, 2, -HALF_ROBOT, -30.0)

    def free_ball(self):
        """
        Regra 15: a bola vai para a marca do quadrante em que parou, com um robô
        de cada time a 20 cm. Só se move quem está no quadrante ou perto dela.
        """
        side_u = 1.0 if self.ball.x >= CENTER_X else -1.0
        side_v = 1.0 if self.ball.y >= CENTER_Y else -1.0
        mark = (CENTER_X + side_u * MARK_U, CENTER_Y + side_v * MARK_V)
        self.place_ball(*mark)

        others = []
        for team in (self.allies, self.enemies):
            # Coordenadas da marca do ponto de vista do time.
            sign = self.sign(team)
            mark_u, mark_v = sign * side_u * MARK_U, sign * side_v * MARK_V
            line = sorted((1, 2), key=lambda i: (
                team.robots[i].distance_to(*mark), i))
            self.place(team, line[0], mark_u - FREE_BALL_GAP, mark_v)
            others.append((team, line[1], mark_v))
            goalkeeper = team.robots[0]
            own_u = sign * (goalkeeper.x - CENTER_X)
            if own_u > -AREA_LINE_U or goalkeeper.distance_to(*mark) < FREE_BALL_GAP:
                self.place(team, 0, -GOAL_LINE_U, 0.0, 90.0)

        for team, index, mark_v in others:
            robot = team.robots[index]
            in_quadrant = ((robot.x - CENTER_X) * side_u >= 0.0
                           and (robot.y - CENTER_Y) * side_v >= 0.0)
            if in_quadrant or robot.distance_to(*mark) < FREE_BALL_GAP:
                self._place_at_free_spot(team, index, -30.0, -math.copysign(35.0, mark_v))
            else:
                robot.stop()

    def _place_at_free_spot(self, team, index, u, v):
        """Coloca o robô em (u, v) ou no ponto livre mais próximo, no sentido do gol."""
        robot = team.robots[index]
        others = [r for r in self.allies.robots + self.enemies.robots if r is not robot]
        for shift_v in (0.0, 15.0, -15.0):
            for shift_u in (0.0, -15.0, 15.0):
                spot = (u + shift_u, v + shift_v)
                x, y = self.to_field(team, *spot)
                if all(other.distance_to(x, y) >= MIN_ROBOT_GAP for other in others):
                    self.place(team, index, *spot)
                    return
        self.place(team, index, u, v)
