"""
bt_conditions.py

Condições: perguntas sobre o jogo. Devolvem um Status e não comandam o robô.
"""
import math

from .blackboard import AREA_MARGIN, CENTER_Y
from .bt_core import Node, Status


class IsPrimaryAttacker(Node):
    """SUCCESS para o atacante que chega primeiro à bola (ver Blackboard)."""
    def __init__(self, board):
        self.board = board

    def tick(self, robot, ball, team, enemy_team, dt):
        if robot.id_robot == self.board.primary_id:
            return Status.SUCCESS
        return Status.FAILURE


class IsTeamDefending(Node):
    """SUCCESS quando a bola ameaça o próprio campo."""
    def __init__(self, board):
        self.board = board

    def tick(self, robot, ball, team, enemy_team, dt):
        return Status.SUCCESS if self.board.defending else Status.FAILURE


class IsAlignedToShoot(Node):
    """
    SUCCESS quando o robô está atrás da bola e alinhado com a direção de ataque.
    A tolerância aumenta enquanto o chute está em andamento, para que o robô
    não abandone a condução por um pequeno desvio.
    """
    def __init__(self, board, tolerance_deg=28.0, keep_tolerance_deg=50.0,
                 max_distance=22.0):
        self.board = board
        self.enter_cos = math.cos(math.radians(tolerance_deg))
        self.keep_cos = math.cos(math.radians(keep_tolerance_deg))
        self.max_distance = max_distance
        self.shooting = False

    def tick(self, robot, ball, team, enemy_team, dt):
        dx, dy = ball.x - robot.x, ball.y - robot.y
        distance = math.hypot(dx, dy)
        self.shooting = distance <= self.max_distance and (
            (dx * self.board.attack_direction[0]
             + dy * self.board.attack_direction[1]) / max(distance, 1e-6)
            >= (self.keep_cos if self.shooting else self.enter_cos))
        return Status.SUCCESS if self.shooting else Status.FAILURE


class IsBallTrapped(Node):
    """
    SUCCESS quando a bola está presa em um canto ou na linha de fundo (fora do
    gol) e ao alcance do robô. Ali não há espaço para ficar atrás dela: a saída
    é girar para rebatê-la.
    """
    def __init__(self, board, reach=9.0):
        self.board = board
        self.reach = reach

    def tick(self, robot, ball, team, enemy_team, dt):
        if (self.board.ball_trapped
                and robot.distance_to(ball.x, ball.y) < self.reach):
            return Status.SUCCESS
        return Status.FAILURE


class IsStuck(Node):
    """
    SUCCESS quando as rodas recebem comando mas o robô não sai do lugar.
    Ao detectar o travamento, mantém a manobra de saída por `escape_time`.
    """
    def __init__(self, detect_time=0.7, escape_time=0.45,
                 min_command=12.0, max_speed=4.0):
        self.detect_time = detect_time
        self.escape_time = escape_time
        self.min_command = min_command
        self.max_speed = max_speed
        self.blocked_for = 0.0
        self.escape_left = 0.0

    def tick(self, robot, ball, team, enemy_team, dt):
        if self.escape_left > 0.0:
            self.escape_left -= dt
            return Status.SUCCESS
        commanded = abs(robot.v_l + robot.v_r) / 2.0
        if (commanded > self.min_command
                and robot.body.velocity.length < self.max_speed):
            self.blocked_for += dt
        else:
            self.blocked_for = 0.0
        if self.blocked_for >= self.detect_time:
            self.blocked_for = 0.0
            self.escape_left = self.escape_time
            return Status.SUCCESS
        return Status.FAILURE


class IsShotIncoming(Node):
    """SUCCESS quando a trajetória da bola cruza a linha do goleiro no gol."""
    def __init__(self, board, guard_advance, min_speed=12.0, horizon=2.5):
        self.board = board
        self.guard_advance = guard_advance
        self.min_speed = min_speed
        self.horizon = horizon

    def tick(self, robot, ball, team, enemy_team, dt):
        crossing = self.board.shot_crossing(
            self.guard_advance, self.min_speed, self.horizon)
        return Status.SUCCESS if crossing is not None else Status.FAILURE


class IsBallClearable(Node):
    """
    SUCCESS quando a bola está na área, lenta, e o goleiro está entre ela e o
    gol: a situação em que sair para afastar é seguro.
    """
    def __init__(self, board, max_advance=-54.0, half_height=33.0, max_speed=30.0):
        self.board = board
        self.max_advance = max_advance
        self.half_height = half_height
        self.max_speed = max_speed

    def tick(self, robot, ball, team, enemy_team, dt):
        ball_advance = self.board.advance(ball.x)
        if (ball_advance < self.max_advance
                and abs(ball.y - CENTER_Y) < self.half_height
                and math.hypot(*self.board.ball_velocity) < self.max_speed
                and self.board.advance(robot.x) < ball_advance - 2.0):
            return Status.SUCCESS
        return Status.FAILURE


class IsInsideOwnArea(Node):
    """SUCCESS quando um robô de linha invadiu a própria área."""
    def __init__(self, board, tolerance=2.0):
        self.board = board
        self.tolerance = tolerance

    def tick(self, robot, ball, team, enemy_team, dt):
        distance = self.board.area_distance(robot.x, robot.y)
        return (Status.SUCCESS if distance < AREA_MARGIN - self.tolerance
                else Status.FAILURE)
