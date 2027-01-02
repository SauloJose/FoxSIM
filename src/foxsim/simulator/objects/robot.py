import pygame
import numpy as np
import pymunk
import math
from foxsim.config import *

ARRIVAL_ANGLE_TOLERANCE = math.radians(1.0)     # Alinhamento aceito no alvo
ARRIVAL_FINISH_DISTANCE = 2.5   # cm; mais perto, o robô só termina de chegar

# =============================================================================
# Controlador Lyapunov (integrado localmente)
# =============================================================================

class LyapunovController:
    """
    Controlador baseado em função de Lyapunov para robô diferencial.
    Estabiliza o robô em um ponto alvo, com orientação livre ou com a direção
    de chegada escolhida.
    """
    def __init__(self, kv=1.5, kw=4.0, max_linear=None, max_angular=None, k_arrival=4.0):
        """
        :param kv: ganho da velocidade linear (cm/s por cm de erro)
        :param kw: ganho da velocidade angular (rad/s por rad de erro)
        :param max_linear: saturação da velocidade linear (cm/s)
        :param max_angular: saturação da velocidade angular (rad/s)
        :param k_arrival: peso do erro da direção de chegada (sem unidade)
        """
        self.k_arrival = k_arrival
        self.kv = kv
        self.kw = kw
        self.max_linear = max_linear
        self.max_angular = max_angular

    def compute(self, target_pos, current_pos, current_angle, reverse=False,
                target_angle=None):
        """
        Retorna (v, w) – velocidades linear e angular.
        reverse: alinha a traseira (e não a frente) do robô ao alvo.
        target_angle: direção em que o robô deve andar ao chegar (rad), ou None.
        """
        ex = float(target_pos[0]) - float(current_pos[0])
        ey = float(target_pos[1]) - float(current_pos[1])
        if math.hypot(ex, ey) < 1e-4:
            return 0.0, 0.0

        # Erro decomposto nos eixos longitudinal e transversal do robô
        ux, uy = math.cos(current_angle), math.sin(current_angle)
        e_proj = ex * ux + ey * uy
        cross = ux * ey - uy * ex
        # Positivo se o alvo está à esquerda
        angle_error = (math.atan2(-cross, -e_proj) if reverse
                       else math.atan2(cross, e_proj))

        # Lei de Lyapunov
        v = self.kv * e_proj
        w = self.kw * angle_error

        # Saturação
        if self.max_linear is not None:
            v = max(-self.max_linear, min(self.max_linear, v))
        if target_angle is not None:
            # Erro entre a reta até o alvo e a direção de chegada. O termo extra
            # cancela o que o avanço acrescenta a V = (a² + k·e²) / 2, e sobra
            # dV/dt = -kw·a²: o caminho se curva até chegar na direção pedida.
            arrival_error = math.remainder(math.atan2(ey, ex) - target_angle, math.tau)
            advance = (-v if reverse else v) / math.hypot(ex, ey)
            sinc = math.sin(angle_error) / angle_error if angle_error else 1.0
            w += advance * sinc * (angle_error + self.k_arrival * arrival_error)
            if self.max_angular is not None and abs(w) > self.max_angular:
                # Reduz as duas velocidades juntas para manter a curva.
                v, w = v * self.max_angular / abs(w), math.copysign(self.max_angular, w)
            return v, w
        if self.max_angular is not None:
            w = max(-self.max_angular, min(self.max_angular, w))

        return v, w

# =============================================================================
# Classe Robot
# =============================================================================


class Robot:
    """
    Robô controlado por cinemática diferencial com corpo dinâmico no Pymunk.
    """
    def __init__(self, x, y, team, role, id, image, space, initial_angle=0):
        """
        Inicializa o robô com Pymunk.
        :param x, y: posição inicial (cm)
        :param team: time ('ally' ou 'enemy')
        :param role: função do robô
        :param id: identificador
        :param image: imagem Pygame (para renderização)
        :param space: espaço Pymunk
        :param initial_angle: ângulo inicial (graus)
        """
        self.space = space
        self.team = team
        self.role = role
        self.id_robot = id
        self.initial_image = image
        self.image = image
        self.target_position = np.array([x, y], dtype=float)

        # Dimensões do robô (cm)
        self.width = ROBOT_SIZE_CM
        self.height = ROBOT_SIZE_CM
        self.wheels_radius = ROBOT_WHEELS_RADIUS_CM
        self.distance_wheels = ROBOT_DISTANCE_WHEELS_CM
        self.distance_wheels_to_center = ROBOT_DISTANCE_WHEELS_TO_CENTER_CM

        # Propriedades dinâmicas
        self.mass = ROBOT_MASS
        self.inertia = (1/12) * self.mass * (self.width**2 + self.height**2)

        # Criação do corpo dinâmico
        self.body = pymunk.Body(self.mass, self.inertia)
        self.body.position = (x, y)
        self.body.angle = np.radians(initial_angle)
        self.body.velocity = (0.0, 0.0)
        self.body.angular_velocity = 0.0

        # Shape retangular (vértices relativos ao centro)
        half_w = self.width / 2
        half_h = self.height / 2
        vertices = [
            (-half_w, -half_h),
            ( half_w, -half_h),
            ( half_w,  half_h),
            (-half_w,  half_h)
        ]
        self.shape = pymunk.Poly(self.body, vertices)
        self.shape.friction = 0.8
        self.shape.elasticity = 0.06
        self.shape.collision_type = 3

        self.space.add(self.body, self.shape)

        # Velocidades das rodas (apenas para referência)
        self.v_l = 0.0
        self.v_r = 0.0

        # === Controle "servo" por força ===
        # Em vez de escrever diretamente em body.velocity (o que ignora
        # qualquer impulso de separação que o solver de colisão do Pymunk
        # tenha calculado no passo anterior e permite sobreposição entre
        # robôs), guardamos aqui a velocidade DESEJADA. A cada frame,
        # apply_motor_forces() converte essa velocidade-alvo em força/torque
        # aplicados ao corpo, deixando o solver de colisão do Pymunk livre
        # para resistir/reduzir essa força quando houver contato com outro
        # robô. Isso é o que garante que os robôs nunca se atravessem.
        self.target_velocity = np.array([0.0, 0.0], dtype=float)
        self.desired_velocity = np.array([0.0, 0.0], dtype=float)
        self.target_angular_velocity = 0.0
        # Ativado (por um único tick) via set_wheel_speeds(..., priority=True),
        # usado por manobras de "atuador dedicado" — ré de emergência e giros
        # de chute — que precisam ignorar o ritmo normal de aceleração da
        # condução sem deixar de respeitar o solver de colisão do Pymunk.
        self._priority_active = False

        self._reversing = False

        # Limites de aceleração do "motor" (cm/s² e rad/s²). Também evitam
        # que o corpo ganhe velocidade alta demais entre dois frames, o que
        # poderia causar "tunelamento" através de outro robô.
        self.max_linear_accel = ROBOT_MAX_LINEAR_ACCEL
        self.max_angular_accel = ROBOT_MAX_ANGULAR_ACCEL

        # Salva valores iniciais para reset
        self.initial_x = x
        self.initial_y = y
        self.initial_theta = self.body.angle

        # --- Controlador de movimento ---
        self.lyapunov = LyapunovController(
            kv=3.0,                    # ganho linear (ajuste conforme necessário)
            kw=10.0,                    # ganho angular (mais agressivo para girar)
            max_linear=ROBOT_MAX_SPEED,
            max_angular=10.0           # rad/s (ajuste conforme necessário)
        )

        # Robôs inativos ficam fora do campo (ex.: disputa de pênaltis)
        self.active = True

        # Estado de seleção (para interface)
        self._is_selected = False

    # === Propriedades sincronizadas com o corpo Pymunk ===

    @property
    def position(self):
        return np.array(self.body.position, dtype=float)

    @position.setter
    def position(self, value):
        self.body.position = tuple(value)

    @property
    def x(self):
        return self.body.position.x

    @x.setter
    def x(self, value):
        self.body.position = (value, self.y)

    @property
    def y(self):
        return self.body.position.y

    @y.setter
    def y(self, value):
        self.body.position = (self.x, value)

    @property
    def angle(self):
        return self.body.angle

    @angle.setter
    def angle(self, value):
        self.body.angle = value

    @property
    def velocity(self):
        return np.array(self.body.velocity, dtype=float)

    @velocity.setter
    def velocity(self, value):
        self.body.velocity = tuple(value)

    @property
    def angular_velocity(self):
        return self.body.angular_velocity

    @angular_velocity.setter
    def angular_velocity(self, value):
        self.body.angular_velocity = value

    @property
    def direction(self):
        """Vetor direção calculado a partir do ângulo atual do corpo."""
        return np.array([np.cos(self.body.angle), np.sin(self.body.angle)], dtype=float)

    # === Métodos de controle ===

    def set_wheel_speeds(self, v_l, v_r, priority=False):
        """
        Define as velocidades das rodas.

        IMPORTANTE: isto NÃO escreve mais diretamente em body.velocity.
        Escrever a velocidade diretamente todo frame sobrescreve qualquer
        impulso de separação que o Pymunk tenha calculado ao resolver uma
        colisão no passo anterior, fazendo o robô "empurrar" através de
        outro robô e gerar sobreposição. Em vez disso guardamos a
        velocidade DESEJADA; quem efetivamente move o corpo é
        apply_motor_forces(), chamado antes de space.step() no loop
        principal, que aplica força/torque limitados e deixa o solver de
        colisão do Pymunk decidir o resultado final quando há contato.

        priority: use True para manobras curtas de "atuador dedicado" que
        precisam atingir a velocidade-alvo quase instantaneamente — ré de
        emergência (check_emergency_collision) e giros de chute
        (SpinShootNode/WallClearanceSpinNode/chute de rebatida). Isso
        usa, só neste tick, a aceleração máxima que o atrito das rodas permite
        (ROBOT_TRACTION_*_ACCEL), continuando a passar pelo solver de
        colisão do Pymunk — portanto ainda não atravessa outros robôs — só
        deixa de ser suavizado pelo limite normal de aceleração da condução.
        """
        # Nenhuma roda passa da velocidade máxima do motor.
        v_l = max(-ROBOT_MAX_SPEED, min(ROBOT_MAX_SPEED, v_l))
        v_r = max(-ROBOT_MAX_SPEED, min(ROBOT_MAX_SPEED, v_r))
        self.v_l = v_l
        self.v_r = v_r
        v = (v_l + v_r) / 2.0
        omega = (v_r - v_l) / self.distance_wheels
        self.target_velocity = np.array(
            [v * math.cos(self.body.angle), v * math.sin(self.body.angle)],
            dtype=float
        )
        self.target_angular_velocity = omega
        self._priority_active = priority

    def apply_motor_forces(self, dt):
        """
        Converte a velocidade-alvo (definida por set_wheel_speeds /
        set_vec_velocity) em força e torque aplicados ao corpo.

        Deve ser chamado UMA VEZ POR ROBÔ, a cada frame, ANTES de
        space.step(). Como a "motorização" vira força (e não uma escrita
        direta de velocidade), o solver de colisão do Pymunk continua
        podendo reagir a contatos com outros robôs no mesmo passo de
        física, o que impede a sobreposição entre eles.
        """
        if dt <= 0:
            return

        if self._priority_active:
            max_linear, max_angular = ROBOT_TRACTION_LINEAR_ACCEL, ROBOT_TRACTION_ANGULAR_ACCEL
        else:
            max_linear, max_angular = self.max_linear_accel, self.max_angular_accel

        # --- Força linear ---
        velocity = self.body.velocity
        ax = (float(self.target_velocity[0]) - velocity.x) / dt
        ay = (float(self.target_velocity[1]) - velocity.y) / dt
        accel_norm = math.hypot(ax, ay)
        if accel_norm > max_linear:
            ax *= max_linear / accel_norm
            ay *= max_linear / accel_norm
        self.body.apply_force_at_world_point(
            (self.mass * ax, self.mass * ay), self.body.position)

        # --- Torque angular ---
        current_w = self.body.angular_velocity
        desired_ang_accel = (self.target_angular_velocity - current_w) / dt
        if desired_ang_accel > max_angular:
            desired_ang_accel = max_angular
        elif desired_ang_accel < -max_angular:
            desired_ang_accel = -max_angular
        self.body.torque += self.inertia * desired_ang_accel

        # O boost vale só para o tick em que foi pedido; se o node parar de
        # passar priority=True, a próxima chamada volta ao limite normal.
        self._priority_active = False


    def set_vec_velocity(self, vx, vy, priority=False):
        """
        Define a velocidade linear global desejada (alvo), pelo mesmo
        mecanismo de força usado por set_wheel_speeds — não escreve mais
        em body.velocity diretamente, pelo mesmo motivo explicado ali.
        """
        self.target_velocity = np.array([vx, vy], dtype=float)
        self._priority_active = priority
        v = np.linalg.norm([vx, vy])
        omega = self.target_angular_velocity
        self.v_l = v - (omega * self.distance_wheels / 2.0)
        self.v_r = v + (omega * self.distance_wheels / 2.0)


    def apply_force(self, force, contact_vector):
        """Aplica uma força no ponto de contato."""
        self.body.apply_force_at_world_point(force, contact_vector)

    def apply_impulse(self, impulse, contact_point=None):
        """Aplica um impulso no ponto de contato."""
        if contact_point is None:
            contact_point = self.position
        self.body.apply_impulse_at_world_point(impulse, contact_point)

    def apply_torque(self, torque):
        """Aplica um torque (modifica a velocidade angular diretamente)."""
        self.body.angular_velocity += torque / self.inertia

    def go_to_point(self, target_pos, target_angle, dt, allow_reverse=False):
        """
        Calcula velocidades das rodas usando controle de Lyapunov.

        target_angle: direção em que o robô deve chegar (rad). O caminho é curvado
                      para isso e, no alvo, o robô gira parado o que faltar.
                      None deixa a orientação livre.
        allow_reverse: se True, o robô vai de ré quando o alvo está atrás, em vez
                       de girar 180° (o robô diferencial é simétrico). Ele pode
                       então chegar com a traseira voltada para target_angle.
        """
        target_pos = np.asarray(target_pos, dtype=float)
        self.target_position = target_pos.copy()

        # Se a distância for muito pequena, para o robô
        pos_error = target_pos - self.position
        distance = math.hypot(pos_error[0], pos_error[1])
        if distance < 0.4:
            self.desired_velocity = np.array([0.0, 0.0], dtype=float)
            return self._turn_to(target_angle, allow_reverse)

        # Obter velocidades linear e angular do controlador Lyapunov
        if allow_reverse:
            along = (pos_error[0] * math.cos(self.angle)
                     + pos_error[1] * math.sin(self.angle)) / distance
            # Zona morta em torno de 90° evita alternar o sentido a cada tick
            if abs(along) > 0.2:
                self._reversing = along < 0.0
        else:
            self._reversing = False
        # Tão perto, a curva de chegada faria o robô orbitar o alvo: ele só chega
        # ao ponto e depois gira parado o que faltar.
        if distance < ARRIVAL_FINISH_DISTANCE:
            target_angle = None
        v, w = self.lyapunov.compute(
            target_pos, self.position, self.angle, reverse=self._reversing,
            target_angle=target_angle)
        target_direction = pos_error / distance
        self.desired_velocity = target_direction * abs(v)

        # Converter v, w para velocidades das rodas (cinemática diferencial)
        v_l = v - (w * self.distance_wheels / 2.0)
        v_r = v + (w * self.distance_wheels / 2.0)

        # Limitar velocidades ao máximo permitido (já feito no controlador,
        # mas garantimos aqui também)
        max_speed = ROBOT_MAX_SPEED
        if target_angle is not None:
            # Com direção de chegada, reduz as duas juntas para manter a curva
            scale = min(1.0, max_speed / max(abs(v_l), abs(v_r), 1e-9))
            return v_l * scale, v_r * scale
        v_l = max(-max_speed, min(max_speed, v_l))
        v_r = max(-max_speed, min(max_speed, v_r))

        return v_l, v_r

    def _turn_to(self, target_angle, allow_reverse):
        """Rodas para girar parado até target_angle; zero se já está alinhado."""
        if target_angle is None:
            return 0.0, 0.0
        error = math.remainder(target_angle - self.angle,
                               math.pi if allow_reverse else math.tau)
        if abs(error) < ARRIVAL_ANGLE_TOLERANCE:
            return 0.0, 0.0
        limit = self.lyapunov.max_angular
        w = max(-limit, min(limit, self.lyapunov.kw * error))
        return -w * self.distance_wheels / 2.0, w * self.distance_wheels / 2.0

    def reset(self):
        """Reseta posição e velocidades."""
        self.body.position = (self.initial_x, self.initial_y)
        self.body.angle = self.initial_theta
        self.body.velocity = (0.0, 0.0)
        self.body.angular_velocity = 0.0
        self.target_velocity = np.array([0.0, 0.0], dtype=float)
        self.desired_velocity = np.array([0.0, 0.0], dtype=float)
        self.target_angular_velocity = 0.0
        self.v_l = 0.0
        self.v_r = 0.0
        self.image = self.initial_image
        self.target_position = np.array([self.initial_x, self.initial_y], dtype=float)

    def set_position(self, x, y):
        """Define posição e zera velocidades."""
        self.body.position = (x, y)
        self.body.velocity = (0.0, 0.0)
        self.body.angular_velocity = 0.0
        self.target_velocity = np.array([0.0, 0.0], dtype=float)
        self.desired_velocity = np.array([0.0, 0.0], dtype=float)
        self.target_angular_velocity = 0.0
        self.target_position = np.array([x, y], dtype=float)
        self.v_l = 0.0
        self.v_r = 0.0

    def new_position(self, x, y):
        """Define posição sem resetar velocidades (apenas para posicionamento)."""
        self.body.position = (x, y)

    def stop(self):
        """Para o robô."""
        self.body.velocity = (0.0, 0.0)
        self.body.angular_velocity = 0.0
        self.target_velocity = np.array([0.0, 0.0], dtype=float)
        self.desired_velocity = np.array([0.0, 0.0], dtype=float)
        self.target_angular_velocity = 0.0
        self.v_l = 0.0
        self.v_r = 0.0

    def rotate(self, degrees):
        """Rotaciona o robô (incrementa o ângulo em graus)."""
        self.body.angle += np.radians(degrees)


    def distance_to(self, x, y):
        position = self.body.position
        return math.hypot(position.x - x, position.y - y)

    def draw(self, screen):
        """Desenha o robô na tela com rotação."""
        angle_deg = np.degrees(self.body.angle)
        rotated_image = pygame.transform.rotate(self.initial_image, angle_deg)

        if self._is_selected:
            rotated_image.fill((100, 100, 100), special_flags=pygame.BLEND_RGB_ADD)

        center = virtual_to_screen(self.body.position)
        rect = rotated_image.get_rect(center=center)
        screen.blit(rotated_image, rect.topleft)
