import math
import numpy as np
from .bt_core import Node, Status
from .blackboard import (
    AREA_ADVANCE, CENTER_X, CENTER_Y, GOAL_HALF_WIDTH, HALF_LENGTH, X_MAX, X_MIN, Y_MAX, Y_MIN,
    clamp, clamp_to_field, point_segment_distance,
)
from ui.interface_config import fieldC, MID_GOALAREA_A, GOALKEEPER, ATACKER1, ATACKER2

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


class SpinClearanceNode(Node):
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


# =============================================================================
# NOVO NÓ SIMPLIFICADO PARA O ATACANTE PRINCIPAL (SUBSTITUI SmartPushToGoalNode)
# =============================================================================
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


# =============================================================================
# AÇÕES TÁTICAS (usam o quadro compartilhado da equipe)
# =============================================================================
AVOID_RADIUS = 10.5      # Distância centro a centro que caracteriza bloqueio
AVOID_OFFSET = 13.0      # Afastamento lateral do ponto de desvio
BEHIND_BALL_DIST = 11.0  # Distância do ponto de preparo atrás da bola
ORBIT_RADIUS = 13.0      # Raio usado para contornar a bola


def drive(robot, x, y, dt):
    """Conduz o robô ao ponto usando o sentido (frente ou ré) mais próximo."""
    v_l, v_r = robot.go_to_point((x, y), None, dt, allow_reverse=True)
    robot.set_wheel_speeds(v_l, v_r)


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
        drive(robot,
              robot.x + ax * self.lookahead - ay * offset,
              robot.y + ay * self.lookahead + ax * offset, dt)
        return Status.RUNNING


class ApproachBallNode(Node):
    """
    Posiciona o robô atrás da bola prevista. Se ele estiver à frente dela,
    contorna-a pelo lado mais livre em vez de empurrá-la contra o próprio gol.
    """
    def __init__(self, board):
        self.board = board

    def tick(self, robot, ball, team, enemy_team, dt):
        bx, by = self.board.intercepts.get(robot.id_robot, self.board.ball)
        ax, ay = self.board.attack_direction
        dx, dy = robot.x - bx, robot.y - by
        along = dx * ax + dy * ay
        lateral = -dx * ay + dy * ax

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
        if self.board.area_occupants - {robot.id_robot} and self.board.in_own_area(x, y):
            # Dois jogadores de linha na própria área é infração.
            x = self.board.x_at(AREA_ADVANCE + 6.0)
        x, y = clamp_to_field(x, y)
        x, y = avoid_robots(robot, x, y, team + enemy_team)
        drive(robot, x, y, dt)
        return Status.RUNNING


class HoldPositionNode(Node):
    """Base das ações de posicionamento: vai ao ponto e, lá, encara a bola."""
    ARRIVAL_DIST = 2.5

    def __init__(self, board):
        self.board = board

    def target(self, robot):
        raise NotImplementedError

    def tick(self, robot, ball, team, enemy_team, dt):
        x, y = clamp_to_field(*self.target(robot))
        if robot.distance_to(x, y) > self.ARRIVAL_DIST:
            x, y = avoid_robots(robot, x, y, team + enemy_team)
            drive(robot, x, y, dt)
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
    def __init__(self, board, depth=26.0, min_advance=-52.0):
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
        drive(robot, line_x, y, dt)
    else:
        face(robot, math.pi / 2.0)
