"""
bt_actions.py

Ações: nós que comandam as rodas do robô.
"""
import math

import numpy as np

from .blackboard import (
    CENTER_X, CENTER_Y, GOAL_HALF_WIDTH, HALF_LENGTH,
    clamp, clamp_to_field, point_segment_distance,
)
from .bt_core import Node, Status


class SpinClearanceNode(Node):
    """
    Gira no lugar para rebater a bola encostada. O sentido do giro é o que a
    joga na direção devolvida por `away_direction_fn`.
    """
    def __init__(self, spin_speed=80.0, away_direction_fn=None):
        self.spin_speed = abs(spin_speed)
        self.away_direction_fn = away_direction_fn

    def tick(self, robot, ball, team, enemy_team, dt):
        speed = self.spin_speed
        clockwise = False

        if self.away_direction_fn is not None:
            away_dir = np.asarray(self.away_direction_fn(robot, ball, team, enemy_team), dtype=float)
            r_vec = ball.position - robot.position

            norm_away = np.linalg.norm(away_dir)
            norm_r = np.linalg.norm(r_vec)

            if norm_away > 1e-6 and norm_r > 1e-6:
                r_hat = r_vec / norm_r
                away_hat = away_dir / norm_away

                ccw_push_dir = np.array([-r_hat[1], r_hat[0]])
                cw_push_dir = np.array([r_hat[1], -r_hat[0]])

                ccw_score = np.dot(ccw_push_dir, away_hat)
                cw_score = np.dot(cw_push_dir, away_hat)

                clockwise = cw_score > ccw_score

        if clockwise:
            robot.set_wheel_speeds(speed, -speed, priority=True)
        else:
            robot.set_wheel_speeds(-speed, speed, priority=True)

        return Status.RUNNING


# --- Distâncias de condução (cm) ---------------------------------------------
AVOID_RADIUS = 10.5      # Distância centro a centro que caracteriza bloqueio
AVOID_OFFSET = 13.0      # Afastamento lateral do ponto de desvio
BEHIND_BALL_DIST = 11.0  # Distância do ponto de preparo atrás da bola
ORBIT_RADIUS = 13.0      # Raio usado para contornar a bola


def drive(robot, x, y, dt, angle=None):
    """
    Conduz o robô ao ponto usando o sentido (frente ou ré) mais próximo.
    angle: direção em que ele deve andar ao chegar (rad), ou None.
    """
    v_l, v_r = robot.go_to_point((x, y), angle, dt, allow_reverse=True)
    robot.set_wheel_speeds(v_l, v_r)


def drive_outside_area(board, robot, x, y, dt, angle=None):
    """`drive()` para os robôs de linha: contorna a própria área em vez de entrar."""
    point = board.route_around_area(robot, x, y)
    # Pontos intermediários são só de passagem: a direção vale para o destino.
    drive(robot, *point, dt, angle if point == (x, y) else None)


def along_axis(robot, x, y, angle):
    """O sentido do eixo `angle` que exige a menor curva até (x, y)."""
    line = math.atan2(y - robot.y, x - robot.x)
    return angle if math.cos(line - angle) >= 0.0 else angle + math.pi


def avoid_robots(robot, x, y, others):
    """Desvia do primeiro robô que bloqueia o caminho reto até (x, y)."""
    rx, ry = robot.x, robot.y
    blocker, blocker_t = None, 2.0
    for other in others:
        if other is robot:
            continue
        ox, oy = other.x, other.y
        distance, t = point_segment_distance(ox, oy, rx, ry, x, y)
        # t == 0: está atrás; perto do destino: contornar não resolve.
        if (distance < AVOID_RADIUS and 0.0 < t < blocker_t
                and math.hypot(ox - x, oy - y) > AVOID_RADIUS):
            blocker, blocker_t = other, t
    if blocker is None:
        return x, y

    dx, dy = x - rx, y - ry
    length = math.hypot(dx, dy)
    nx, ny = -dy / length, dx / length
    side = 1.0 if (blocker.x - rx) * nx + (blocker.y - ry) * ny <= 0.0 else -1.0
    for candidate in (side, -side):
        wx = blocker.x + nx * candidate * AVOID_OFFSET
        wy = blocker.y + ny * candidate * AVOID_OFFSET
        if (wx, wy) == clamp_to_field(wx, wy):
            return wx, wy
    return x, y


class UpdateBlackboard(Node):
    """Primeiro nó de cada árvore: garante que o quadro reflete o ciclo atual."""
    def __init__(self, board):
        self.board = board

    def tick(self, robot, ball, team, enemy_team, dt):
        self.board.refresh(robot, ball, team, enemy_team)
        return Status.SUCCESS


class EscapeStuckNode(Node):
    """
    Desfaz um travamento. Com a bola encostada, gira para disputá-la; sem ela,
    sai no sentido oposto ao robô ou à parede que está bloqueando.
    """
    def __init__(self, board, speed=30.0, ball_reach=8.5):
        self.board = board
        self.speed = speed
        self.spin = SpinClearanceNode(
            away_direction_fn=lambda *_: board.clear_direction)
        self.ball_reach = ball_reach

    def tick(self, robot, ball, team, enemy_team, dt):
        if robot.distance_to(ball.x, ball.y) < self.ball_reach:
            return self.spin.tick(robot, ball, team, enemy_team, dt)

        rx, ry = robot.x, robot.y
        others = [o for o in team + enemy_team if o is not robot]
        nearest = min(others, key=lambda o: o.distance_to(rx, ry), default=None)
        if nearest is not None and nearest.distance_to(rx, ry) < 12.0:
            away = (rx - nearest.x, ry - nearest.y)
        else:
            away = (CENTER_X - rx, CENTER_Y - ry)
        heading = robot.angle
        forward = away[0] * math.cos(heading) + away[1] * math.sin(heading)
        speed = math.copysign(self.speed, forward)
        # A diferença entre as rodas muda a orientação e evita repetir o choque.
        robot.set_wheel_speeds(speed, speed * 0.6)
        return Status.RUNNING


class ShootNode(Node):
    """Conduz a bola na direção de ataque, corrigindo o desvio lateral."""
    def __init__(self, board, lateral_gain=1.6, lookahead=16.0):
        self.board = board
        self.lateral_gain = lateral_gain
        self.lookahead = lookahead

    def tick(self, robot, ball, team, enemy_team, dt):
        ax, ay = self.board.attack_direction
        dx, dy = ball.x - robot.x, ball.y - robot.y
        # Desvio da bola em relação ao eixo do chute que passa pelo robô.
        # Mirar além dela recoloca o ponto de contato atrás da bola.
        lateral = -dx * ay + dy * ax
        offset = self.lateral_gain * lateral
        drive_outside_area(
            self.board, robot,
            robot.x + ax * self.lookahead - ay * offset,
            robot.y + ay * self.lookahead + ax * offset, dt)
        return Status.RUNNING


class ApproachBallNode(Node):
    """
    Posiciona o robô atrás da bola prevista, já virado para o chute. Se ele
    estiver à frente dela, contorna-a pelo lado mais livre em vez de empurrá-la contra o próprio gol.
    """
    def __init__(self, board):
        self.board = board

    def tick(self, robot, ball, team, enemy_team, dt):
        bx, by = self.board.intercepts.get(robot.id_robot, self.board.ball)
        ax, ay = self.board.attack_direction
        dx, dy = robot.x - bx, robot.y - by
        along = dx * ax + dy * ay
        lateral = -dx * ay + dy * ax

        angle = None
        behind = (bx - ax * BEHIND_BALL_DIST, by - ay * BEHIND_BALL_DIST)
        if math.dist(behind, clamp_to_field(*behind)) > 4.0:
            # Não cabe um robô atrás da bola: vai direto nela para rebater.
            x, y = bx, by
        elif along > -5.0 and math.hypot(dx, dy) < 40.0:
            side = 1.0 if lateral >= 0.0 else -1.0
            for candidate in (side, -side):
                x = bx - ay * candidate * ORBIT_RADIUS - ax * 6.0
                y = by + ax * candidate * ORBIT_RADIUS - ay * 6.0
                if (x, y) == clamp_to_field(x, y):
                    break
        else:
            x, y = behind
            angle = math.atan2(ay, ax)
        x, y = clamp_to_field(x, y)
        point = avoid_robots(robot, x, y, team + enemy_team)
        drive_outside_area(
            self.board, robot, *point, dt, angle if point == (x, y) else None)
        return Status.RUNNING


class HoldPositionNode(Node):
    """Base das ações de posicionamento: vai ao ponto e, lá, encara a bola."""
    ARRIVAL_DIST = 2.5

    def __init__(self, board):
        self.board = board

    def target(self, robot):
        raise NotImplementedError

    def tick(self, robot, ball, team, enemy_team, dt):
        x, y = self.board.outside_area(*clamp_to_field(*self.target(robot)))
        if robot.distance_to(x, y) > self.ARRIVAL_DIST:
            # Sem direção de chegada: o ponto anda com a bola, e curvar atrasaria.
            x, y = avoid_robots(robot, x, y, team + enemy_team)
            drive_outside_area(self.board, robot, x, y, dt)
        else:
            face(robot, math.atan2(ball.y - robot.y, ball.x - robot.x))
        return Status.RUNNING


def face(robot, angle, gain=25.0, max_speed=30.0):
    """Gira parado até alinhar o eixo do robô (frente ou traseira) ao ângulo."""
    error = math.remainder(angle - robot.angle, math.pi)
    turn = clamp(error * gain, -max_speed, max_speed)
    robot.set_wheel_speeds(-turn, turn)


class CoverDefenseNode(HoldPositionNode):
    """
    Cobertura: fecha a linha entre a bola e o próprio gol, sem entrar na área
    do goleiro (o árbitro pune a invasão).
    """
    def __init__(self, board, depth=26.0, min_advance=-49.0):
        super().__init__(board)
        self.depth = depth
        self.min_advance = min_advance

    def target(self, robot):
        bx, by = self.board.ball
        ball_advance = self.board.advance(bx)
        advance = max(ball_advance - self.depth, self.min_advance)
        if ball_advance - advance < 12.0:
            # Bola junto à área: guarda o lado oposto para o rebote.
            return (self.board.x_at(self.min_advance),
                    CENTER_Y + self.board.support_side * 16.0)
        ratio = (advance + HALF_LENGTH) / max(ball_advance + HALF_LENGTH, 1e-6)
        return self.board.x_at(advance), CENTER_Y + (by - CENTER_Y) * ratio


class SupportReboundNode(HoldPositionNode):
    """
    Apoio ofensivo: acompanha o ataque por trás e pelo lado oposto da bola,
    pronto para o rebote e para a transição defensiva.
    """
    def __init__(self, board, depth=26.0, max_advance=42.0, width=20.0):
        super().__init__(board)
        self.depth = depth
        self.max_advance = max_advance
        self.width = width

    def target(self, robot):
        advance = min(self.board.advance(self.board.ball[0]) - self.depth,
                      self.max_advance)
        return (self.board.x_at(advance),
                CENTER_Y + self.board.support_side * self.width)


class SaveShotNode(Node):
    """Goleiro: corre para o ponto em que o chute cruzará a sua linha."""
    def __init__(self, board, guard_advance, min_speed=12.0, horizon=2.5):
        self.board = board
        self.guard_advance = guard_advance
        self.min_speed = min_speed
        self.horizon = horizon

    def tick(self, robot, ball, team, enemy_team, dt):
        y = self.board.shot_crossing(
            self.guard_advance, self.min_speed, self.horizon)
        if y is None:
            return Status.FAILURE
        guard_goal_line(robot, self.board.x_at(self.guard_advance), y, dt)
        return Status.RUNNING


class ClearBallNode(Node):
    """Goleiro: sai na bola e a empurra para longe, pelo lado do campo."""
    def __init__(self, board):
        self.board = board

    def tick(self, robot, ball, team, enemy_team, dt):
        dx, dy = ball.x - robot.x, ball.y - robot.y
        distance = max(math.hypot(dx, dy), 1e-6)
        drive(robot, ball.x + dx / distance * 14.0,
              ball.y + dy / distance * 14.0, dt)
        return Status.RUNNING


class GuardGoalNode(Node):
    """
    Goleiro: fecha o ângulo sobre a linha bola-gol. Fica de lado para o campo,
    de modo que subir e descer exige apenas andar para frente ou de ré.
    """
    def __init__(self, board, guard_advance):
        self.board = board
        self.guard_advance = guard_advance

    def tick(self, robot, ball, team, enemy_team, dt):
        bx, by = self.board.predict_ball(0.25)
        # Mira um ponto atrás do gol: cobre mais o canto do lado da bola.
        pivot = -HALF_LENGTH - 25.0
        ratio = ((self.guard_advance - pivot)
                 / max(self.board.advance(bx) - pivot, 1.0))
        y = CENTER_Y + (by - CENTER_Y) * min(ratio * 1.4, 1.0)
        guard_goal_line(robot, self.board.x_at(self.guard_advance), y, dt)
        return Status.RUNNING


def guard_goal_line(robot, line_x, y, dt):
    """Desloca o goleiro sobre a sua linha, limitado à boca do gol."""
    reach = GOAL_HALF_WIDTH - 3.0
    y = clamp(y, CENTER_Y - reach, CENTER_Y + reach)
    if robot.distance_to(line_x, y) > 1.5:
        drive(robot, line_x, y, dt, along_axis(robot, line_x, y, math.pi / 2.0))
    else:
        face(robot, math.pi / 2.0)


class LeaveAreaNode(Node):
    """Robô de linha: sai da própria área pelo caminho mais curto."""
    def __init__(self, board):
        self.board = board

    def tick(self, robot, ball, team, enemy_team, dt):
        drive(robot, *self.board.outside_area(robot.x, robot.y), dt)
        return Status.RUNNING
