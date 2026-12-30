"""
classic_nodes.py

Nós da primeira versão da estratégia. Não participam das árvores atuais, mas
estão prontos para uso: não dependem do Blackboard e podem ser combinados com
os demais. A matemática está em docs/classic-strategy-math.md.
"""
import math

import numpy as np

from .blackboard import CENTER_X, X_MAX, X_MIN, Y_MAX, Y_MIN
from .bt_core import Node, Status
from foxsim.config import ATACKER1, ATACKER2, GOALKEEPER, MID_GOALAREA_A, fieldC


# =============================================================================
# CONDIÇÕES
# =============================================================================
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
# AÇÕES
# =============================================================================
def is_closest_field_robot(robot, ball, team, hysteresis=5.0):
    """
    Verifica se o robô atual é o mais próximo da bola entre os atacantes de linha (ATACKER1 e ATACKER2).
    O goleiro (GOALKEEPER) é totalmente ignorado nesta avaliação.
    """
    if getattr(robot, 'role', None) == GOALKEEPER:
        return False

    field_attackers = [
        t for t in team
        if getattr(t, 'role', None) in [ATACKER1, ATACKER2]
    ]
    
    if not field_attackers:
        return True

    my_dist = robot.distance_to(ball.x, ball.y)
    
    other_dists = [
        t.distance_to(ball.x, ball.y) 
        for t in field_attackers 
        if t.id_robot != robot.id_robot
    ]
    
    if not other_dists:
        return True
        
    return my_dist < (min(other_dists) + hysteresis)


class DefendGoalNode(Node):
    def __init__(self, goal_x=MID_GOALAREA_A[0], goal_y_center=MID_GOALAREA_A[1], goal_width=40.0):
        self.goal_x = goal_x
        self.goal_y_center = goal_y_center
        self.y_min = goal_y_center - (goal_width / 2.0)
        self.y_max = goal_y_center + (goal_width / 2.0)

    def tick(self, robot, ball, team, enemy_team, dt):
        target_y = np.clip(ball.y, self.y_min, self.y_max)
        target_pos = np.array([self.goal_x, target_y])
        target_angle = 0.0 if self.goal_x < CENTER_X else math.pi

        dist_to_target = np.linalg.norm(target_pos - robot.position)
        
        if dist_to_target > 5.0:
            v_l, v_r = robot.go_to_point(target_pos, target_angle=target_angle, dt=dt)
            robot.set_wheel_speeds(v_l, v_r)
        else:
            current_angle = robot.body.angle 
            angle_error = target_angle - current_angle
            angle_error = math.atan2(math.sin(angle_error), math.cos(angle_error))
            kp_spin = 40.0 
            spin_speed = angle_error * kp_spin
            robot.set_wheel_speeds(-spin_speed, spin_speed)
            
        return Status.RUNNING


class InterceptBallNode(Node):
    def tick(self, robot, ball, team, enemy_team, dt):
        v_l, v_r = robot.go_to_point(ball.position, target_angle=None, dt=dt)
        robot.set_wheel_speeds(v_l, v_r)
        return Status.RUNNING


class PushToGoalNode(Node):
    def __init__(self, enemy_goal_pos, aggressiveness_multiplier=1.0):
        self.enemy_goal_pos = np.array(enemy_goal_pos)
        self.agg_mult = aggressiveness_multiplier

    def tick(self, robot, ball, team, enemy_team, dt):
        vec_to_goal = self.enemy_goal_pos - ball.position
        target_angle = math.atan2(vec_to_goal[1], vec_to_goal[0])
        v_l, v_r = robot.go_to_point(ball.position, target_angle=target_angle, dt=dt)
        robot.set_wheel_speeds(v_l * self.agg_mult, v_r * self.agg_mult)
        return Status.RUNNING


def goal_escape_direction(ally_goal_x, field_center_x):
    return np.array([1.0, 0.0]) if ally_goal_x < field_center_x else np.array([-1.0, 0.0])


def wall_escape_direction(ball_pos, field_bounds, margin=20.0):
    x_min, x_max, y_min, y_max = field_bounds
    bx, by = ball_pos[0], ball_pos[1]
    push = np.array([0.0, 0.0])

    dist_left = bx - x_min
    dist_right = x_max - bx
    dist_bottom = by - y_min
    dist_top = y_max - by

    if dist_left < margin:
        push += np.array([1.0, 0.0]) * (margin - dist_left)
    if dist_right < margin:
        push += np.array([-1.0, 0.0]) * (margin - dist_right)
    if dist_bottom < margin:
        push += np.array([0.0, 1.0]) * (margin - dist_bottom)
    if dist_top < margin:
        push += np.array([0.0, -1.0]) * (margin - dist_top)

    if np.linalg.norm(push) < 1e-6:
        cx, cy = (x_min + x_max) / 2.0, (y_min + y_max) / 2.0
        push = np.array([cx - bx, cy - by])

    return push


def compute_repulsion_vector(robot_pos, robot_id, all_robots, influence_radius, min_dist_safety=3.0):
    repulsion = np.array([0.0, 0.0])
    for obs in all_robots:
        if obs.id_robot == robot_id:
            continue
        delta = robot_pos - obs.position
        dist = np.linalg.norm(delta)
        if dist < 1e-6:
            delta = np.array([1.0, 0.0])
            dist = min_dist_safety
        if dist < influence_radius:
            dist_safe = max(dist, min_dist_safety)
            magnitude = (influence_radius - dist_safe) / influence_radius
            repulsion += (delta / dist_safe) * magnitude
    return repulsion


class ReverseNode(Node):
    def __init__(self, reverse_speed=60.0):
        self.reverse_speed = reverse_speed

    def tick(self, robot, ball, team, enemy_team, dt):
        robot.set_wheel_speeds(-self.reverse_speed, -self.reverse_speed, priority=True)
        return Status.RUNNING


class PotentialFieldAvoidNode(Node):
    """
    Nó de recuperação de colisão baseado em campo potencial repulsivo.
    (Não será mais utilizado, mantido apenas para compatibilidade.)
    """
    def __init__(self, influence_radius=25.0, escape_speed=45.0, min_dist_safety=3.0):
        self.influence_radius = influence_radius
        self.escape_speed = escape_speed
        self.min_dist_safety = min_dist_safety

    def tick(self, robot, ball, team, enemy_team, dt):
        robot_pos = robot.position
        all_robots = team + enemy_team

        repulsion = compute_repulsion_vector(
            robot_pos, robot.id_robot, all_robots,
            self.influence_radius, self.min_dist_safety
        )

        norm_rep = np.linalg.norm(repulsion)

        if norm_rep < 1e-6:
            center = np.array([fieldC[0], fieldC[1]])
            escape_dir = center - robot_pos
            if np.linalg.norm(escape_dir) < 1e-6:
                escape_dir = np.array([1.0, 0.0])
            else:
                escape_dir = escape_dir / np.linalg.norm(escape_dir)
            target_pos = robot_pos + escape_dir * self.influence_radius
        else:
            escape_dir = repulsion / norm_rep
            target_pos = robot_pos + escape_dir * self.influence_radius

        v_l, v_r = robot.go_to_point(target_pos, target_angle=None, dt=dt)
        v_l = np.clip(v_l, -self.escape_speed, self.escape_speed)
        v_r = np.clip(v_r, -self.escape_speed, self.escape_speed)

        robot.set_wheel_speeds(v_l, v_r, priority=True)
        return Status.RUNNING


class SupportAttackNode(Node):
    """
    Fica orientado para a bola e avança lentamente na direção dela para dar apoio.
    A repulsão proativa pode ser desativada definindo avoid_weight <= 0.
    """
    def __init__(self, ally_goal_x, enemy_goal_pos=MID_GOALAREA_A, support_speed=5.0,
                 avoid_radius=20.0, avoid_weight=1.5, min_dist_safety=3.0):
        self.ally_goal_x = ally_goal_x
        self.enemy_goal_pos = np.array(enemy_goal_pos)
        self.support_speed = support_speed
        self.avoid_radius = avoid_radius
        self.avoid_weight = avoid_weight
        self.min_dist_safety = min_dist_safety

    def tick(self, robot, ball, team, enemy_team, dt):
        robot_pos = robot.position

        delta_y = ball.y - robot.y
        delta_x = ball.x - robot.x
        target_angle = math.atan2(delta_y, delta_x)

        vec_to_ball = ball.position - robot_pos
        dist_to_ball = np.linalg.norm(vec_to_ball)
        attraction_dir = vec_to_ball / dist_to_ball if dist_to_ball > 1e-6 else np.array([0.0, 0.0])

        # Repulsão só é calculada se o peso for positivo
        if self.avoid_weight > 0 and self.avoid_radius > 0:
            all_robots = team + enemy_team
            repulsion = compute_repulsion_vector(
                robot_pos, robot.id_robot, all_robots,
                self.avoid_radius, self.min_dist_safety
            )
        else:
            repulsion = np.array([0.0, 0.0])

        combined = attraction_dir + repulsion * self.avoid_weight
        norm_combined = np.linalg.norm(combined)
        norm_repulsion = np.linalg.norm(repulsion)

        if norm_combined > 1e-6:
            combined_dir = combined / norm_combined
        else:
            combined_dir = attraction_dir

        lookahead = min(dist_to_ball, 40.0) if dist_to_ball > 1e-6 else 0.0
        target_pos = robot_pos + combined_dir * lookahead

        # Se houver repulsão, não forçar ângulo para evitar travamento
        if norm_repulsion > 1e-3:
            target_angle = None

        v_l, v_r = robot.go_to_point(target_pos, target_angle=target_angle, dt=dt)
        v_l = np.clip(v_l, -self.support_speed, self.support_speed)
        v_r = np.clip(v_r, -self.support_speed, self.support_speed)

        robot.set_wheel_speeds(v_l, v_r)
        return Status.RUNNING


class SimplePushToGoalNode(Node):
    """
    Ação direta e sem planejamento para o atacante principal:
      - Se estiver perto da bola (<= push_dist), empurra em direção ao gol.
      - Senão, vai para trás da bola (approach_dist) sem forçar ângulo,
        evitando travamentos por orientação.
    """
    def __init__(self, enemy_goal_pos, push_dist=18.0, approach_dist=12.0, speed_mult=1.0):
        self.enemy_goal_pos = np.array(enemy_goal_pos)
        self.push_dist = push_dist
        self.approach_dist = approach_dist
        self.speed_mult = speed_mult

    def tick(self, robot, ball, team, enemy_team, dt):
        ball_pos = ball.position
        robot_pos = robot.position
        dist = np.linalg.norm(ball_pos - robot_pos)

        vec_goal = self.enemy_goal_pos - ball_pos
        norm = np.linalg.norm(vec_goal)
        if norm > 1e-6:
            dir_goal = vec_goal / norm
        else:
            dir_goal = np.array([1.0, 0.0])  # fallback

        if dist <= self.push_dist:
            # Empurra a bola para frente (um pouco à frente da bola)
            target = ball_pos + dir_goal * 15.0
            angle = math.atan2(dir_goal[1], dir_goal[0])
            v_l, v_r = robot.go_to_point(target, target_angle=angle, dt=dt)
        else:
            # Posiciona-se atrás da bola sem forçar ângulo (evita girar em falso)
            target = ball_pos - dir_goal * self.approach_dist
            v_l, v_r = robot.go_to_point(target, target_angle=None, dt=dt)

        robot.set_wheel_speeds(v_l * self.speed_mult, v_r * self.speed_mult)
        return Status.RUNNING
