import numpy as np
import pygame
import pymunk

from foxsim.simulator.objects.ball import Ball
from foxsim.simulator.objects.field import Field
from foxsim.config import *

TEXT_COLOR = (0, 0, 0)
OK_COLOR = (0, 130, 0)
NO_COLOR = (200, 0, 0)
BLUE = (0, 0, 255)
RED = (255, 0, 0)

# Fontes em ordem de preferência: as primeiras vêm com o Windows; as outras são
# as equivalentes comuns no Linux. Sem nenhuma, o pygame usa a fonte dele.
TEXT_FONTS = "verdana,dejavusans,notosans,liberationsans,freesans"
CLOCK_FONTS = "ocraextended,dejavusansmono,notosansmono,liberationmono,freemono"

SHORTCUTS = (
    ("F11 / Esc", "tela cheia / sair"),
    ("P", "pausar / continuar"),
    ("D", "debug da estratégia"),
    ("C", "objetos de colisão"),
    ("Ctrl+1/2/3", "alvo G / A1 / A2"),
    ("Ctrl+4", "todos os alvos"),
)

MATCH_STATES = {
    "HALT": ("AGUARDANDO", NO_COLOR),
    "STOP": ("PARADO", NO_COLOR),
    "GAME_ON": ("BOLA EM JOGO", OK_COLOR),
}


class Interface:
    """
    Desenha a partida: placar no topo, campo à esquerda e painel à direita.

    O que não muda entre quadros (campo, molduras, botões e rótulos) é desenhado
    uma única vez em `self.background`; textos variáveis passam por um cache.
    """
    MAX_CACHED_TEXTS = 512

    def __init__(self, screen):
        self.set_window_identity()
        self.screen = screen
        self.fonts = {
            "Timer": self._font(CLOCK_FONTS, 36),
            "Timer_small": self._font(CLOCK_FONTS, 18),
            "Buttons": self._font(TEXT_FONTS, 14),
            "Title": self._font(TEXT_FONTS, 9, bold=True),
            "Panel": self._font(TEXT_FONTS, 8),
        }
        self._text_cache = {}

        self.draw_collision_objects = None
        self.target_debug = False
        self.running = None
        self.is_game_paused = None
        self.target_debug_ids = set()
        self.fps = 0.0
        self.arbitrator_decision = None
        self.score = [0, 0]

        self._create_layout()
        self.background = self._render_background()

    @staticmethod
    def set_window_identity():
        """Título e ícone; precisam ser refeitos quando a janela é recriada."""
        pygame.display.set_caption(f"FoxSIM v{VERSION} - Simulador de futebol de robôs - por: Saulo José")
        pygame.display.set_icon(pygame.image.load(ASSETS_DIR / "branding" / "logo_minus.png"))

    @staticmethod
    def _font(names, size, bold=False):
        return pygame.font.SysFont(names, ui(size), bold=bold)

    def _create_layout(self):
        """Distribui os blocos do painel lateral de cima para baixo."""
        margin = ui(10)
        left = WINDOWS_FIELD_WIDTH_PX + margin
        width = SIDEBAR_WIDTH_PX - 2 * margin
        half = (width - margin) // 2
        self.row_height = ui(14)

        self.start_button = pygame.Rect(left, margin, half, ui(34))
        self.reset_button = pygame.Rect(left + half + margin, margin, half, ui(34))
        self.status_box = pygame.Rect(
            left, self.start_button.bottom + margin, width, ui(24) + 7 * self.row_height)
        self.robots_box = pygame.Rect(
            left, self.status_box.bottom + margin, width, ui(24) + 3 * ui(32))
        self.help_box = pygame.Rect(
            left, self.robots_box.bottom + margin, width,
            ui(24) + len(SHORTCUTS) * self.row_height)
        self.fullscreen_button = pygame.Rect(
            left, self.help_box.bottom + ui(8), width, ui(22))

    def _render_background(self):
        """Pré-desenha tudo que é estático na janela."""
        background = pygame.Surface(self.screen.get_size()).convert()
        background.fill(PANEL_COLOR)
        field_image = pygame.image.load(ASSETS_DIR / "field" / "field.png").convert()
        background.blit(
            pygame.transform.smoothscale(
                field_image, (WINDOWS_FIELD_WIDTH_PX, WINDOWS_FIELD_HEIGHT_PX)),
            (0, SCOREBOARD_HEIGHT_PX))

        for button, color, label in ((self.start_button, (0, 220, 0), "Iniciar"),
                                     (self.reset_button, (235, 40, 40), "Resetar"),
                                     (self.fullscreen_button, (150, 180, 230), "Tela cheia")):
            pygame.draw.rect(background, color, button, border_radius=ui(4))
            text = self.fonts["Buttons"].render(label, True, TEXT_COLOR)
            background.blit(text, text.get_rect(center=button.center))

        for box, title in ((self.status_box, "PARTIDA"),
                           (self.robots_box, "ROBÔS (posição em cm, ângulo)"),
                           (self.help_box, "ATALHOS")):
            pygame.draw.rect(background, (225, 225, 225), box, border_radius=ui(4))
            pygame.draw.rect(background, (90, 90, 90), box, width=1, border_radius=ui(4))
            background.blit(self.fonts["Title"].render(title, True, TEXT_COLOR),
                            (box.left + ui(6), box.top + ui(4)))

        for row, (key, description) in enumerate(SHORTCUTS):
            y = self._row_y(self.help_box, row)
            background.blit(self.fonts["Title"].render(key, True, TEXT_COLOR),
                            (self.help_box.left + ui(6), y))
            background.blit(self.fonts["Panel"].render(description, True, TEXT_COLOR),
                            (self.help_box.left + ui(72), y))

        center_offset = ui(60)
        for label, color, x in (("Time A", BLUE, center_offset),
                                ("Time B", RED, WINDOWS_FIELD_WIDTH_PX - center_offset)):
            text = self.fonts["Timer_small"].render(label, True, color)
            background.blit(text, text.get_rect(midtop=(x, 0)))
        return background

    def _row_y(self, box, row):
        return box.top + ui(20) + row * self.row_height

    def _text(self, screen, font, text, color, **anchor):
        """Desenha um texto reaproveitando a superfície já renderizada."""
        key = (font, text, color)
        surface = self._text_cache.get(key)
        if surface is None:
            if len(self._text_cache) >= self.MAX_CACHED_TEXTS:
                self._text_cache.clear()
            surface = self.fonts[font].render(text, True, color)
            self._text_cache[key] = surface
        rect = surface.get_rect(**anchor)
        screen.blit(surface, rect)
        return rect


    def get_states(self, draw_collision_objects, target_debug, running,
                   is_game_paused, target_debug_ids=None, fps=0.0,
                   arbitrator_decision=None):
        self.draw_collision_objects = draw_collision_objects
        self.target_debug = target_debug
        self.running = running
        self.is_game_paused = is_game_paused
        self.target_debug_ids = target_debug_ids or set()
        self.fps = fps
        self.arbitrator_decision = arbitrator_decision

    def _arbitrator_status(self):
        """Mensagem curta e cor da última decisão. A letra é o time beneficiado."""
        messages = {
            "ALLY_GOAL": "GOL A",
            "ENEMY_GOAL": "GOL B",
            "PENALTY_ALLY": "PÊNALTI A",
            "PENALTY_ENEMY": "PÊNALTI B",
            "FREE_KICK_ALLY": "TIRO LIVRE A",
            "FREE_KICK_ENEMY": "TIRO LIVRE B",
            "GOALKICK_ALLY": "TIRO DE META A",
            "GOALKICK_ENEMY": "TIRO DE META B",
            "FREE_BALL": "BOLA LIVRE",
            "SHOOTOUT_KICK": "PÊNALTIS",
            "PERIOD_END": "FIM DO PERÍODO",
            "FINISH": "FIM DE JOGO",
        }
        name = getattr(self.arbitrator_decision, "name", None)
        message = messages.get(name, "JOGO NORMAL")
        is_foul = name is not None and name.startswith(("PENALTY", "FREE_KICK", "GOALKICK"))
        return message, NO_COLOR if is_foul else OK_COLOR

    def _draw_announcement(self, screen, arbitrator):
        """Faixa sobre o campo com a decisão, enquanto a bola está parada."""
        stopped = arbitrator.state.name == "STOP" or self.arbitrator_decision is not None \
            and self.arbitrator_decision.name == "FINISH"
        if not stopped or self.arbitrator_decision is None:
            return
        message, _ = self._arbitrator_status()
        text = f"{message} - {arbitrator.reason}" if arbitrator.reason else message
        center = (WINDOWS_FIELD_WIDTH_PX // 2, SCOREBOARD_HEIGHT_PX + ui(35))
        lines = [text]
        if arbitrator.positioning is not None:
            lines.append(self._positioning_status(arbitrator))
        sizes = [self.fonts["Buttons"].size(line) for line in lines]
        height = sizes[0][1]
        box = pygame.Rect(0, 0, max(width for width, _ in sizes) + ui(20),
                          height * len(lines) + ui(8))
        box.midtop = (center[0], center[1] - (height + ui(8)) // 2)
        pygame.draw.rect(screen, (255, 235, 150), box, border_radius=ui(4))
        for row, line in enumerate(lines):
            self._text(screen, "Buttons", line, TEXT_COLOR,
                       center=(center[0], center[1] + row * height))

    @staticmethod
    def _positioning_status(arbitrator):
        """Tempo restante do posicionamento e a situação de cada time."""
        positioning = arbitrator.positioning

        def status(team):
            if team not in positioning.autonomous_teams:
                return "automático"
            return "pronto" if positioning.is_ready(team) else "a caminho"
        return (f"{int(np.ceil(positioning.time_left))} s  |  "
                f"Time A: {status(arbitrator.allies)}  |  "
                f"Time B: {status(arbitrator.enemies)}")

    def _draw_target_debug(self, screen, robots, target_debug_ids):
        """Desenha target, velocidades e curva desejada dos robôs selecionados."""
        for robot in robots:
            if robot.id_robot not in (target_debug_ids or set()):
                continue

            robot_screen = virtual_to_screen(robot.position)
            target_screen = virtual_to_screen(robot.target_position)
            color = (0, 120, 255) if robot.team == BLUE_TEAM else (255, 80, 80)
            pygame.draw.line(screen, color, robot_screen, target_screen, ui(2))
            pygame.draw.circle(screen, color, target_screen, ui(7), 2)
            pygame.draw.line(screen, color,
                             (target_screen[0] - ui(5), target_screen[1]),
                             (target_screen[0] + ui(5), target_screen[1]), 2)
            pygame.draw.line(screen, color,
                             (target_screen[0], target_screen[1] - ui(5)),
                             (target_screen[0], target_screen[1] + ui(5)), 2)

            # Orientação atual do robô.
            self._draw_arrow(screen, (255, 0, 0), robot_screen,
                             (robot.direction[0], -robot.direction[1]), ui(25))

            # A velocidade desejada é uma linha simples, sem ponta de seta.
            self._draw_velocity_line(screen, (255, 165, 0), robot_screen,
                                      robot.desired_velocity)

    def _draw_ball_velocity(self, screen, ball):
        """Desenha a velocidade real da bola como uma reta laranja."""
        ball_screen = virtual_to_screen(ball.position)
        velocity = np.asarray(ball.velocity, dtype=float)
        speed = np.linalg.norm(velocity)
        if speed == 0:
            return
        self._draw_velocity_line(screen, (255, 165, 0), ball_screen, velocity)


    @staticmethod
    def _draw_arrow(screen, color, origin, direction, length):
        direction = np.asarray(direction, dtype=float)
        norm = np.linalg.norm(direction)
        if norm == 0:
            return
        direction = direction / norm
        end = np.asarray(origin, dtype=float) + direction * length
        perpendicular = np.array([-direction[1], direction[0]])
        pygame.draw.line(screen, color, origin, end, 2)
        pygame.draw.polygon(screen, color, [
            end,
            end - direction * ui(7) + perpendicular * ui(4),
            end - direction * ui(7) - perpendicular * ui(4),
        ])

    def _draw_velocity_line(self, screen, color, origin, vector):
        vector = np.asarray(vector, dtype=float)
        speed = np.linalg.norm(vector)
        if speed == 0:
            return
        screen_vector = np.array([vector[0], -vector[1]])
        direction = screen_vector / speed
        length = ui(min(50.0, speed))
        end = np.asarray(origin, dtype=float) + direction * length
        pygame.draw.line(screen, color, origin, end, 3)

    def _draw_collision_shapes(self, screen, ball, robots, field):
        """Desenha os limites geométricos usados pelo Pymunk."""
        green, cyan = (0, 255, 0), (0, 255, 255)
        pygame.draw.circle(screen, green, virtual_to_screen(ball.body.position),
                           int(ball.shape.radius / SCALE_PX_TO_CM), 2)
        for robot in robots:
            vertices = [virtual_to_screen(robot.body.local_to_world(v))
                        for v in robot.shape.get_vertices()]
            pygame.draw.polygon(screen, green, vertices, 2)

        for shape in field.space.shapes:
            if shape.body.body_type != pymunk.Body.STATIC:
                continue
            if isinstance(shape, pymunk.Segment):
                pygame.draw.line(screen, cyan, virtual_to_screen(shape.a),
                                 virtual_to_screen(shape.b), 2)
            elif isinstance(shape, pymunk.Circle):
                pygame.draw.circle(
                    screen, cyan, virtual_to_screen(shape.body.position + shape.offset),
                    int(shape.radius / SCALE_PX_TO_CM), 2)

        for area in (field.goal_area_ally, field.goal_area_enemy):
            left, top = virtual_to_screen(
                (area.x - area.width / 2, area.y + area.height / 2))
            pygame.draw.rect(screen, green, (
                left, top, int(area.width / SCALE_PX_TO_CM),
                int(area.height / SCALE_PX_TO_CM)), 2)

    def _draw_scoreboard(self, screen, time_left):
        self._text(screen, "Timer", str(self.score[0]), BLUE, midtop=(ui(60), ui(15)))
        self._text(screen, "Timer", str(self.score[1]), RED,
                   midtop=(WINDOWS_FIELD_WIDTH_PX - ui(60), ui(15)))

        clock_rect = pygame.Rect(0, 0, ui(150), ui(42))
        clock_rect.center = (WINDOWS_FIELD_WIDTH_PX // 2, SCOREBOARD_HEIGHT_PX // 2)
        pygame.draw.rect(screen, (0, 0, 0), clock_rect)
        minutes, seconds = divmod(int(time_left), 60)
        self._text(screen, "Timer", f"{minutes:02}:{seconds:02}", (255, 255, 255),
                   center=clock_rect.center)

    def _draw_status(self, screen, arbitrator):
        def yes_no(value):
            return ("SIM", OK_COLOR) if value else ("NÃO", NO_COLOR)

        rows = (
            ("FPS", (str(int(round(self.fps))), TEXT_COLOR)),
            ("Período", (arbitrator.phase.value, TEXT_COLOR)),
            ("Estado", MATCH_STATES[arbitrator.state.name] if arbitrator.enabled
             else ("SEM ÁRBITRO", TEXT_COLOR)),
            ("Árbitro", self._arbitrator_status()),
            ("Pausado", yes_no(self.is_game_paused)),
            ("Colisão", yes_no(self.draw_collision_objects)),
        )
        label_x = self.status_box.left + ui(6)
        value_x = self.status_box.left + ui(62)
        for row, (label, (value, color)) in enumerate(rows):
            y = self._row_y(self.status_box, row)
            self._text(screen, "Panel", label, TEXT_COLOR, topleft=(label_x, y))
            self._text(screen, "Title", value, color, topleft=(value_x, y))

        y = self._row_y(self.status_box, len(rows))
        self._text(screen, "Panel", "Debug", TEXT_COLOR, topleft=(label_x, y))
        for robot_id, label in enumerate(("G", "A1", "A2")):
            active = self.target_debug and robot_id in self.target_debug_ids
            self._text(screen, "Title", label, OK_COLOR if active else NO_COLOR,
                       topleft=(value_x + robot_id * ui(24), y))

    def _draw_robot_logs(self, screen, robots):
        """Lista posição e ângulo de cada robô, uma coluna por time."""
        column_width = self.robots_box.width // 2
        for robot in robots:
            is_blue = robot.team == BLUE_TEAM
            x = self.robots_box.left + ui(4) + (0 if is_blue else column_width)
            y = self.robots_box.top + ui(22) + robot.id_robot * ui(32)
            color = BLUE if is_blue else RED
            screen.blit(robot.initial_image, (x, y))
            text_x = x + robot.initial_image.get_width() + ui(4)
            angle = int(round(np.degrees(robot.angle))) % 360
            self._text(screen, "Panel", f"{robot.x:.0f}, {robot.y:.0f}", color,
                       topleft=(text_x, y + ui(2)))
            self._text(screen, "Panel", f"{angle}°", color,
                       topleft=(text_x, y + ui(14)))

    def draw(self, time_left, screen, ball: Ball, robots: list, field: Field,
             arbitrator, target_debug_ids=None):
        screen.blit(self.background, (0, 0))
        robots = [robot for robot in robots if robot.active]

        for robot in robots:
            robot.draw(screen)
        ball.draw(screen)

        if self.target_debug:
            self._draw_target_debug(screen, robots, target_debug_ids)
        if self.target_debug or self.draw_collision_objects:
            self._draw_ball_velocity(screen, ball)
        if self.draw_collision_objects:
            self._draw_collision_shapes(screen, ball, robots, field)

        self._draw_scoreboard(screen, time_left)
        self._draw_status(screen, arbitrator)
        self._draw_announcement(screen, arbitrator)
        self._draw_robot_logs(screen, robots)
