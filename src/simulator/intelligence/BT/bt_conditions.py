# src/intelligence/bt_conditions.py
import math

from .blackboard import (
    CENTER_X, CENTER_Y, GOAL_HALF_WIDTH, HALF_LENGTH, X_MAX, X_MIN, Y_MAX, Y_MIN,
)
from .bt_core import Node, Status
from ui.interface_config import ATACKER1, ATACKER2, GOALKEEPER

class IsBallNearWall(Node):
    def __init__(self, margin=3.5, field_bounds=None):
        """
        Verifica se a bola está dentro da margem de segurança das paredes do campo.
        field_bounds: (x_min, x_max, y_min, y_max)
        """
        self.margin = margin
        if field_bounds is None:
            field_bounds = (X_MIN, X_MAX, Y_MIN, Y_MAX)
        self.x_min, self.x_max, self.y_min, self.y_max = field_bounds

    def tick(self, robot, ball, team, enemy_team, dt):
        near_x = (ball.x <= self.x_min + self.margin) or (ball.x >= self.x_max - self.margin)
        near_y = (ball.y <= self.y_min + self.margin) or (ball.y >= self.y_max - self.margin)
        
        if near_x or near_y:
            return Status.SUCCESS
        return Status.FAILURE
    
class IsClosestToBall(Node):
    _last_primary = {}

    def __init__(self, hysteresis=5.0):
        self.hysteresis = hysteresis

    def tick(self, robot, ball, team, enemy_team, dt):
        # 1. Goleiro nunca é atacante de linha
        if getattr(robot, 'role', None) == GOALKEEPER:
            return Status.FAILURE

        # 2. Considera apenas os jogadores de linha (ATACKER1 e ATACKER2)
        field_robots = [
            r for r in team
            if getattr(r, 'role', None) in [ATACKER1, ATACKER2]
        ]

        if not field_robots:
            return Status.SUCCESS

        # 3. Distância de cada candidato até a bola
        distances = {r.id_robot: r.distance_to(ball.x, ball.y) for r in field_robots}

        # 4. Melhor candidato "puro" pela menor TUPLA (distancia, id_robot)
        # Isso garante DESEMPATE PERFEITO e impossibilita 2 atacantes ou 2 suportes
        best_candidate = min(field_robots, key=lambda r: (distances[r.id_robot], r.id_robot))
        best_id = best_candidate.id_robot

        # 5. Aplica histerese em relação a quem era o principal no tick anterior
        team_key = (getattr(team[0], 'team', None), tuple(sorted(distances.keys())))
        last_id = IsClosestToBall._last_primary.get(team_key)

        if last_id is not None and last_id in distances and last_id != best_id:
            # Só troca de principal se o novo candidato estiver
            # significativamente mais perto que o atual titular.
            if distances[best_id] + self.hysteresis >= distances[last_id]:
                primary_id = last_id
            else:
                primary_id = best_id
        else:
            primary_id = best_id

        IsClosestToBall._last_primary[team_key] = primary_id

        if robot.id_robot == primary_id:
            return Status.SUCCESS
        
        return Status.FAILURE
    
class IsBallInGKZone(Node):
    """
    Verifica se a bola está dentro de uma distância máxima segura do gol aliado.
    Isso impede que o goleiro seja "arrastado" para fora da grande área.
    """
    def __init__(self, ally_goal_x, max_dist_x=40.0):
        self.ally_goal_x = ally_goal_x
        self.max_dist_x = max_dist_x

    def tick(self, robot, ball, team, enemy_team, dt):
        # Calcula a distância no eixo X entre a bola e a linha do gol
        dist_x = abs(ball.x - self.ally_goal_x)
        
        if dist_x <= self.max_dist_x:
            return Status.SUCCESS
            
        return Status.FAILURE
    
class IsNearWall(Node):
    """
    Retorna SUCCESS se o robô estiver muito perto das bordas do campo.
    """
    def __init__(self, margin=15.0):
        self.margin = margin

    def tick(self, robot, ball, team, enemy_team, dt):
        # Verifica se o X ou Y do robô estão nas zonas de margem (bordas)
        if (robot.x < X_MIN + self.margin or robot.x > X_MAX - self.margin or
            robot.y < Y_MIN + self.margin or robot.y > Y_MAX - self.margin):
            return Status.SUCCESS
        return Status.FAILURE

class IsBallInDefenseZone(Node):
    """
    Verifica se a bola está no nosso campo de defesa a partir do centro do campo.
    """
    def __init__(self, field_center_x=CENTER_X):
        self.field_center_x = field_center_x

    def tick(self, robot, ball, team, enemy_team, dt):
        if ball.x < self.field_center_x:
            return Status.SUCCESS
        return Status.FAILURE

class IsBallWithinDistance(Node):
    """
    Verifica se a bola está a uma distância perigosa (muito próxima do robô).
    """
    def __init__(self, max_distance=35.0):
        self.max_distance = max_distance

    def tick(self, robot, ball, team, enemy_team, dt):
        dist = robot.distance_to(ball.x, ball.y)
        if dist <= self.max_distance:
            return Status.SUCCESS
        return Status.FAILURE


class IsTangledWithRobot(Node):
    """
    Retorna SUCCESS se o robô colidiu/encostou em outro robô (aliado ou inimigo).
    Porém, ignora a colisão se a bola estiver muito perto (para não fugir de divididas).
    """
    def __init__(self, min_dist=11.0, ball_ignore_dist=18.0):
        self.min_dist = min_dist
        self.ball_ignore_dist = ball_ignore_dist

    def tick(self, robot, ball, team, enemy_team, dt):
        # Se a bola estiver colada, é uma disputa de bola! Não podemos dar ré.
        if robot.distance_to(ball.x, ball.y) < self.ball_ignore_dist:
            return Status.FAILURE
            
        all_robots = team + enemy_team
        for obs in all_robots:
            # Ignora a si mesmo
            if obs.id_robot == robot.id_robot and obs.team == robot.team:
                continue
                
            # Se encostou em alguém
            if robot.distance_to(obs.x, obs.y) < self.min_dist:
                return Status.SUCCESS
                
        return Status.FAILURE


# =============================================================================
# CONDIÇÕES TÁTICAS (usam o quadro compartilhado da equipe)
# =============================================================================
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
