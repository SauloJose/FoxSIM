"""
blackboard.py

Quadro tático compartilhado pelos robôs de UMA equipe.

As Behavior Trees continuam sendo uma por robô; o que elas compartilham é este
quadro, atualizado uma única vez por ciclo pelo nó `UpdateBlackboard`, na raiz
de cada árvore. É ele que permite a coordenação (quem disputa a bola, quem
cobre, onde chutar) sem que cada nó recalcule tudo por conta própria.

Coordenadas táticas
-------------------
`advance(x)` mede o avanço em direção ao gol adversário, em cm, a partir do
centro do campo: -75 é a própria linha de fundo e +75 a adversária. Com isso a
mesma lógica serve para os dois lados do campo.
"""
import math

from foxsim.config import (
    ATACKER1, ATACKER2, BALL_RADIUS_CM, GAI2v, GAI3v, ROBOT_MAX_SPEED,
    fieldC, fieldEx1, fieldEx3,
)

# Limites reais do campo (cm). A área dos gols fica fora deste retângulo.
X_MIN, X_MAX = float(fieldEx1[0]), float(fieldEx3[0])
Y_MIN, Y_MAX = float(fieldEx3[1]), float(fieldEx1[1])
CENTER_X, CENTER_Y = float(fieldC[0]), float(fieldC[1])
HALF_LENGTH = (X_MAX - X_MIN) / 2.0
GOAL_HALF_WIDTH = float(GAI2v[1] - GAI3v[1]) / 2.0

ROBOT_MARGIN = 5.5           # Distância mínima do centro do robô à parede
PREDICTION_STEP = 0.1        # Resolução da previsão de interceptação (s)
PREDICTION_HORIZON = 1.5     # Horizonte máximo da previsão (s)
TURN_TIME = 0.35             # Tempo estimado para corrigir 90 graus (s)
WRONG_SIDE_PENALTY = 0.8     # Custo de estar à frente da bola (s)
WALL_CARRY_MARGIN = 7.0       # Bola considerada colada na lateral (cm)
CORNER_MARGIN = 14.0          # Extensão do canto a partir da linha de fundo (cm)
END_LINE_MARGIN = 7.0         # Bola considerada colada na linha de fundo (cm)
# Própria área (regra 2.4): retângulo de 70 x 15 cm mais o arco à frente dele.
AREA_FRONT = -60.0            # Avanço da linha da área (cm)
AREA_HALF_HEIGHT = 35.0       # Meia altura da área (cm)
ARC_ADVANCE = -67.5           # Avanço do centro do arco (cm)
ARC_RADIUS = 12.5             # Raio do arco (cm)
AREA_MARGIN = 7.5             # Meia diagonal do robô (5,7 cm) mais a folga de frenagem
AREA_CORNER = (-46.0, 45.0)   # Ponto por onde se contorna a área: (avanço, |altura|)
AIM_SWITCH_BONUS = 4.0       # Inércia para não trocar de canto a todo tick (cm)


def clamp(value, low, high):
    return max(low, min(high, value))


def clamp_to_field(x, y, margin=ROBOT_MARGIN):
    """Mantém um alvo em uma posição que o robô consegue ocupar."""
    return (clamp(x, X_MIN + margin, X_MAX - margin),
            clamp(y, Y_MIN + margin, Y_MAX - margin))


def point_segment_distance(px, py, ax, ay, bx, by):
    """Retorna (distância ao segmento, fração 0..1 do ponto mais próximo)."""
    dx, dy = bx - ax, by - ay
    length_sq = dx * dx + dy * dy
    if length_sq < 1e-9:
        return math.hypot(px - ax, py - ay), 0.0
    t = clamp(((px - ax) * dx + (py - ay) * dy) / length_sq, 0.0, 1.0)
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy)), t


class Blackboard:
    """Leitura tática do jogo do ponto de vista de uma equipe."""

    def __init__(self, attack_sign, role_hysteresis=0.35):
        self.sign = 1.0 if attack_sign >= 0 else -1.0
        self.role_hysteresis = role_hysteresis
        self.own_goal = (CENTER_X - self.sign * HALF_LENGTH, CENTER_Y)
        self.reset()

    def reset(self):
        self._seen = set()
        self.primary_id = None
        self.defending = False
        self.support_side = 1.0
        self.ball = (CENTER_X, CENTER_Y)
        self.ball_velocity = (0.0, 0.0)
        self.aim = (self.x_at(HALF_LENGTH + 4.0), CENTER_Y)
        self.intercepts = {}
        self.ball_trapped = False
        self.attack_direction = (self.sign, 0.0)
        self.clear_direction = (self.sign, 0.0)

    # --- Conversões -------------------------------------------------------
    def advance(self, x):
        return self.sign * (x - CENTER_X)

    def x_at(self, advance):
        return CENTER_X + self.sign * advance

    def predict_ball(self, t):
        """Posição da bola após t segundos (as paredes quase não a rebatem)."""
        margin = BALL_RADIUS_CM + 1.0
        return (clamp(self.ball[0] + self.ball_velocity[0] * t,
                      X_MIN + margin, X_MAX - margin),
                clamp(self.ball[1] + self.ball_velocity[1] * t,
                      Y_MIN + margin, Y_MAX - margin))

    # --- Própria área -----------------------------------------------------
    def area_distance(self, x, y):
        """Distância de um ponto à própria área, com o arco (0 se estiver dentro)."""
        advance, height = self.advance(x), abs(y - CENTER_Y)
        rectangle = math.hypot(max(advance - AREA_FRONT, 0.0),
                               max(height - AREA_HALF_HEIGHT, 0.0))
        arc = math.hypot(advance - ARC_ADVANCE, height) - ARC_RADIUS
        return max(min(rectangle, arc), 0.0)

    def outside_area(self, x, y):
        """
        Ponto mais próximo em que um robô de linha cabe sem invadir a área: dois
        defensores nela, com a bola, é pênalti (9.3), e o goleiro já está lá.
        """
        if self.area_distance(x, y) >= AREA_MARGIN:
            return x, y
        height = y - CENTER_Y
        front = max(AREA_FRONT + AREA_MARGIN, ARC_ADVANCE + math.sqrt(
            max((ARC_RADIUS + AREA_MARGIN) ** 2 - height ** 2, 0.0)))
        side = AREA_HALF_HEIGHT + AREA_MARGIN
        if front - self.advance(x) <= side - abs(height):
            return self.x_at(front), y
        return x, CENTER_Y + math.copysign(side, height)

    def route_around_area(self, robot, x, y):
        """Destino do próximo trecho até (x, y), sem cruzar a própria área."""
        start = (robot.x, robot.y)
        exit_point = self.outside_area(*start)
        if math.dist(start, exit_point) > 1.0:
            return exit_point
        x, y = self.outside_area(x, y)
        if self._path_is_clear(start, (x, y)):
            return x, y
        corners = [(self.x_at(AREA_CORNER[0]), CENTER_Y + side * AREA_CORNER[1])
                   for side in (1.0, -1.0)]

        def length(corner):
            if self._path_is_clear(corner, (x, y)):
                return math.dist(start, corner) + math.dist(corner, (x, y))
            other = corners[1 - corners.index(corner)]
            return (math.dist(start, corner) + math.dist(corner, other)
                    + math.dist(other, (x, y)))

        # Um canto já alcançado sai da escolha; senão, o robô pararia nele.
        ahead = [c for c in corners if math.dist(start, c) > 3.0]
        return min([c for c in ahead if self._path_is_clear(start, c)] or ahead,
                   key=length)

    def _path_is_clear(self, start, end):
        steps = int(math.dist(start, end) / 3.0) + 1
        return all(self.area_distance(
            start[0] + (end[0] - start[0]) * i / steps,
            start[1] + (end[1] - start[1]) * i / steps) > AREA_MARGIN - 1.5
            for i in range(1, steps + 1))

    def shot_crossing(self, guard_advance, min_speed, horizon):
        """Altura em que a bola cruza a linha do goleiro, ou None se não ameaça."""
        closing_speed = -self.sign * self.ball_velocity[0]
        gap = self.advance(self.ball[0]) - guard_advance
        if closing_speed < min_speed or gap <= 0.0 or gap > closing_speed * horizon:
            return None
        y = self.ball[1] + self.ball_velocity[1] * gap / closing_speed
        if abs(y - CENTER_Y) > GOAL_HALF_WIDTH + 6.0:
            return None
        return y

    # --- Atualização ------------------------------------------------------
    def refresh(self, robot, ball, team, enemy_team):
        """Atualiza o quadro quando um robô já visto inicia um novo ciclo."""
        if self._seen and robot.id_robot not in self._seen:
            self._seen.add(robot.id_robot)
            return
        self._seen = {robot.id_robot}

        self.ball = (ball.x, ball.y)
        velocity = ball.body.velocity
        self.ball_velocity = (velocity[0], velocity[1])
        self._assign_primary(team)
        self._read_phase(team, enemy_team)
        self._choose_aim(enemy_team)
        self._choose_directions()

    def _intercept(self, robot):
        """Primeiro instante em que o robô alcança a bola: (tempo, ponto)."""
        rx, ry = robot.x, robot.y
        steps = int(PREDICTION_HORIZON / PREDICTION_STEP)
        for step in range(steps + 1):
            t = step * PREDICTION_STEP
            bx, by = self.predict_ball(t)
            travel = math.hypot(bx - rx, by - ry) / ROBOT_MAX_SPEED
            if travel <= t:
                break
        return max(t, travel), (bx, by)

    def _assign_primary(self, team):
        """Escolhe quem disputa a bola pelo tempo de chegada, com histerese."""
        costs = {}
        self.intercepts = {}
        for robot in team:
            if robot.role not in (ATACKER1, ATACKER2):
                continue
            time_to_ball, point = self._intercept(robot)
            self.intercepts[robot.id_robot] = point
            heading = math.atan2(point[1] - robot.y, point[0] - robot.x)
            # O robô anda nos dois sentidos: o pior caso é estar de lado.
            turn = abs(math.sin(heading - robot.angle)) * TURN_TIME
            cost = time_to_ball + turn
            if self.advance(robot.x) > self.advance(point[0]):
                cost += WRONG_SIDE_PENALTY
            costs[robot.id_robot] = cost

        if not costs:
            self.primary_id = None
            return
        best = min(costs, key=lambda robot_id: (costs[robot_id], robot_id))
        current = costs.get(self.primary_id)
        if current is None or costs[best] + self.role_hysteresis < current:
            self.primary_id = best

    def _read_phase(self, team, enemy_team):
        """Define se o time defende ou ataca, com zona morta no meio-campo."""
        bx, by = self.ball
        ours = min((r.distance_to(bx, by) for r in team), default=1e9)
        theirs = min((r.distance_to(bx, by) for r in enemy_team), default=1e9)
        enemy_control = theirs < 12.0 and theirs + 3.0 < ours

        ball_advance = self.advance(bx)
        if ball_advance < -10.0 or (enemy_control and ball_advance < 25.0):
            self.defending = True
        elif ball_advance > 5.0 and not enemy_control:
            self.defending = False

        # Lado em que o apoio espera o rebote: oposto ao da bola.
        if by - CENTER_Y > 8.0:
            self.support_side = -1.0
        elif by - CENTER_Y < -8.0:
            self.support_side = 1.0

    def _choose_aim(self, enemy_team):
        """Escolhe o ponto do gol com a linha de chute mais livre."""
        bx, by = self.ball
        goal_x = self.x_at(HALF_LENGTH + 4.0)
        reach = GOAL_HALF_WIDTH - BALL_RADIUS_CM - 3.0
        best_score, best_y = -1e9, CENTER_Y
        for fraction in (-1.0, -0.5, 0.0, 0.5, 1.0):
            y = CENTER_Y + fraction * reach
            clearance = 20.0
            for enemy in enemy_team:
                distance, t = point_segment_distance(
                    enemy.x, enemy.y, bx, by, goal_x, y)
                if t > 0.0:
                    clearance = min(clearance, distance)
            # Entre linhas equivalentes, prefere a que exige menos ângulo.
            score = clearance - 0.08 * abs(y - by)
            if abs(y - self.aim[1]) < 1e-6:
                score += AIM_SWITCH_BONUS
            if score > best_score:
                best_score, best_y = score, y
        self.aim = (goal_x, best_y)

    def _choose_directions(self):
        """Direção em que a bola deve ser levada e para onde afastá-la."""
        bx, by = self.ball
        dx, dy = self.aim[0] - bx, self.aim[1] - by
        length = max(math.hypot(dx, dy), 1e-6)
        self.attack_direction = (dx / length, dy / length)

        inward = 1.0 if by < CENTER_Y else -1.0
        advance = self.advance(bx)
        near_side_wall = min(by - Y_MIN, Y_MAX - by) < WALL_CARRY_MARGIN
        if near_side_wall:
            # Junto à lateral não cabe um robô atrás da linha de chute:
            # conduz a bola pela parede.
            self.attack_direction = (self.sign, 0.0)

        end_gap = HALF_LENGTH - abs(advance)
        self.ball_trapped = (
            (near_side_wall and end_gap < CORNER_MARGIN)
            or (end_gap < END_LINE_MARGIN
                and abs(by - CENTER_Y) > GOAL_HALF_WIDTH - 2.0))

        # Rebatida por giro: no ataque joga para a frente do gol; na defesa,
        # para longe dele.
        if advance > HALF_LENGTH - 15.0:
            self.clear_direction = (0.0, inward)
        elif advance < -(HALF_LENGTH - 15.0):
            self.clear_direction = (self.sign, -0.8 * inward)
        else:
            self.clear_direction = (self.sign, 0.3 * inward)
