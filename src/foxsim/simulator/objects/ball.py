import pygame
import numpy as np
import pymunk
from foxsim.config import *

class Ball:
    def __init__(self, x, y, field, space, radius=BALL_RADIUS_CM, color=BALL_COLOR, max_velocity=BALL_MAX_SPEED):
        """
        Inicializa a bola com Pymunk.
        :param x, y: posição inicial (cm)
        :param field: referência ao campo (para áreas de gol)
        :param space: espaço Pymunk compartilhado
        :param radius: raio da bola (cm)
        :param color: cor (não usado na física, apenas para referência)
        :param max_velocity: velocidade máxima (cm/s)
        """
        self.space = space
        self.field = field
        self.radius = radius
        self.mass = BALL_MASS
        self.color = color
        self.max_velocity = max_velocity

        # Momento de inércia para disco sólido
        moment = pymunk.moment_for_circle(self.mass, 0, self.radius)
        self.body = pymunk.Body(self.mass, moment)
        self.body.position = (x, y)
        self.body.velocity = (0.0, 0.0)
        self.body.angular_velocity = 0.0

        # Shape circular
        self.shape = pymunk.Circle(self.body, self.radius)
        self.shape.friction = 0.8       # atrito com superfícies
        # O Pymunk multiplica os coeficientes dos dois corpos. Com 1 aqui, a
        # restituição de cada choque é a da parede (0,5) ou a do robô (0,06).
        self.shape.elasticity = 1.0
        self.shape.collision_type = 1   # opcional, para handlers específicos

        self.space.add(self.body, self.shape)

        # Imagem (mantida para renderização)
        scale = (2 * BALL_RADIUS_CM / SCALE_PX_TO_CM, 2 * BALL_RADIUS_CM / SCALE_PX_TO_CM)
        self.image = pygame.transform.smoothscale(
            pygame.image.load(ASSETS_DIR / "sprites" / "ball.png").convert_alpha(),
            scale
        )

        # Atributos auxiliares (para compatibilidade)
        self.impulse = None
        self.force = np.zeros(2, dtype=float)
        self.torque = 0.0
        self.previous_pos = np.array([0.0, 0.0])

        # Direção (será atualizada a partir da velocidade)
        self.direction = np.array([1.0, 0.0], dtype=float)

    # Propriedades de posição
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
    def velocity(self):
        return np.array(self.body.velocity, dtype=float)

    @velocity.setter
    def velocity(self, value):
        self.body.velocity = tuple(value)

    @property
    def speed(self):
        return np.linalg.norm(self.body.velocity)


    def apply_force(self, force: np.ndarray, point: np.ndarray = None):
        """Aplica uma força no ponto especificado (coordenadas globais)."""
        if point is None:
            point = self.position
        # Pymunk aplica força no centro de massa se point = position
        self.body.apply_force_at_world_point(force, point)

    def apply_impulse(self, impulse: np.ndarray, contact_point: np.ndarray = None):
        """Aplica um impulso no ponto de contato (coordenadas globais)."""
        if contact_point is None:
            contact_point = self.position
        self.body.apply_impulse_at_world_point(impulse, contact_point)

    def apply_torque(self, torque, dt):
        """Aplica um torque (não usado em Pymunk, pois torque é aplicado via forças ou diretamente em angular_velocity)."""
        # Em Pymunk, podemos simplesmente adicionar à velocidade angular
        self.body.angular_velocity += (torque / self.body.moment) * dt


    def clamp_velocity(self):
        """Limita a velocidade linear ao máximo permitido."""
        velocity = self.body.velocity
        speed = velocity.length
        if speed > self.max_velocity:
            self.body.velocity = velocity * (self.max_velocity / speed)

    def apply_damping(self, dt):
        """
        Atrito de rolamento: desaceleração constante até a bola parar.
        Deve ser chamado uma vez após cada passo de física.
        """
        velocity = self.body.velocity
        speed = velocity.length
        loss = BALL_ROLLING_DECEL * dt
        self.body.velocity = velocity * (1.0 - loss / speed) if speed > loss else (0.0, 0.0)

    def reset_position(self):
        """Reseta a posição para o centro do campo e zera velocidades."""
        self.body.position = (XVBALL_INIT, YVBALL_INIT)
        self.body.velocity = (0.0, 0.0)
        self.body.angular_velocity = 0.0
        self.direction = np.array([1.0, 0.0], dtype=float)


    def distance_to(self, x, y):
        """Distância até um ponto (cm)."""
        return np.linalg.norm(self.position - np.array([x, y]))

    def draw(self, screen):
        """Desenha a bola na tela."""
        pos_img = virtual_to_screen(self.body.position)
        ball_rect = self.image.get_rect(center=(pos_img[0], pos_img[1]))
        screen.blit(self.image, ball_rect)
