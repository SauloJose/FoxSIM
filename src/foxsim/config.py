# ============================================================
# FoxSIM - Arquivo de Configurações da Simulação de Futebol de Robôs
# Este arquivo centraliza constantes, parâmetros e funções auxiliares
# para configuração da simulação, como dimensões do campo, cores,
# física dos objetos, e conversões de coordenadas.
# ============================================================

# ------------------------------------------------------------
# IMPORTS
# ------------------------------------------------------------
import os
from pathlib import Path

import numpy as np
import pygame

#VERSÃO ATUAL DO CÓDIGO
VERSION = 1.6

# Pasta das imagens (independe do diretório em que o programa é executado)
ASSETS_DIR = Path(__file__).resolve().parent / "assets"

# ------------------------------------------------------------
# DIMENSÕES DE REFERÊNCIA (px)
# As coordenadas do campo foram medidas sobre a imagem field.png nesta escala.
# Tudo que vai para a tela é multiplicado por UI_SCALE.
# ------------------------------------------------------------
REFERENCE_FIELD_WIDTH_PX  = 645
REFERENCE_FIELD_HEIGHT_PX = 413
REFERENCE_SCOREBOARD_PX   = 50
REFERENCE_SIDEBAR_PX      = 200
REFERENCE_ORIGIN_PX       = np.array([67, 452])   # Origem do sistema de coordenadas

MIN_UI_SCALE = 1.0
MAX_UI_SCALE = 3.0
DESKTOP_MARGIN_PX = (20, 90)   # Espaço reservado para bordas, título e barra de tarefas


def _choose_ui_scale():
    """
    Escala da interface: a maior que cabe no monitor, ou o valor da variável de
    ambiente FOXSIM_UI_SCALE.
    """
    scale = None
    try:
        scale = float(os.environ["FOXSIM_UI_SCALE"])
    except (KeyError, ValueError):
        pass
    if scale is None:
        try:
            pygame.display.init()
            desktop_w, desktop_h = pygame.display.get_desktop_sizes()[0]
        except (pygame.error, IndexError):
            return MIN_UI_SCALE
        scale = min(
            (desktop_w - DESKTOP_MARGIN_PX[0])
            / (REFERENCE_FIELD_WIDTH_PX + REFERENCE_SIDEBAR_PX),
            (desktop_h - DESKTOP_MARGIN_PX[1])
            / (REFERENCE_FIELD_HEIGHT_PX + REFERENCE_SCOREBOARD_PX),
        )
    return max(MIN_UI_SCALE, min(MAX_UI_SCALE, scale))


UI_SCALE = _choose_ui_scale()


def ui(value):
    """Converte uma medida de referência para pixels da janela."""
    return int(round(value * UI_SCALE))


# ------------------------------------------------------------
# DIMENSÕES DA JANELA (px)
# ------------------------------------------------------------
WINDOWS_FIELD_WIDTH_PX  = ui(REFERENCE_FIELD_WIDTH_PX)
WINDOWS_FIELD_HEIGHT_PX = ui(REFERENCE_FIELD_HEIGHT_PX)
SCOREBOARD_HEIGHT_PX    = ui(REFERENCE_SCOREBOARD_PX)
SIDEBAR_WIDTH_PX        = ui(REFERENCE_SIDEBAR_PX)
WINDOW_WIDTH            = WINDOWS_FIELD_WIDTH_PX + SIDEBAR_WIDTH_PX
WINDOW_HEIGHT           = WINDOWS_FIELD_HEIGHT_PX + SCOREBOARD_HEIGHT_PX
ORIGIN_SYSTEM_PX        = REFERENCE_ORIGIN_PX * UI_SCALE

# VALOR EM PIXELS DA IMAGEM DO CAMPO
FIELD_INTERNAL_WIDTH_IN_PX = 450
FIELD_INTERNAL_HEIGHT_IN_PX = 390

#Valores do robô
ROBOT_MAX_ANGULAR_ACCEL = 60 #rad/s²
ROBOT_MAX_LINEAR_ACCEL = 600 #cm/s²
# Manobras curtas usam todo o atrito das rodas: μ·g e 3·μ·g/L, com μ = 0,8 (rSim).
ROBOT_TRACTION_LINEAR_ACCEL = 785 #cm/s²
ROBOT_TRACTION_ANGULAR_ACCEL = 314 #rad/s²

# VALOR REAL EM CENTÍMETROS DAS DIMENSÕES DO CAMPO
REAL_FIELD_INTERNAL_WIDTH_CM = int(150)
REAL_FIELD_INTERNAL_HEIGHT_CM = int(130)

#ESCALAS DE CONVERSÃO DE PX PARA CM
REFERENCE_PX_TO_CM = REAL_FIELD_INTERNAL_WIDTH_CM / FIELD_INTERNAL_WIDTH_IN_PX
SCALE_PX_TO_CM = REFERENCE_PX_TO_CM / UI_SCALE   # Na janela

# ------------------------------------------------------------
# FUNÇÕES DE CONVERSÃO DE COORDENADAS
# ------------------------------------------------------------

def virtual_to_screen(pos_cm):
    """Campo (cm) -> janela (px)."""
    return (int(pos_cm[0] / SCALE_PX_TO_CM + ORIGIN_SYSTEM_PX[0]),
            int(-pos_cm[1] / SCALE_PX_TO_CM + ORIGIN_SYSTEM_PX[1]))

def screen_to_virtual(pos_px):
    """Janela (px) -> campo (cm)."""
    return np.array([(pos_px[0] - ORIGIN_SYSTEM_PX[0]) * SCALE_PX_TO_CM,
                     -(pos_px[1] - ORIGIN_SYSTEM_PX[1]) * SCALE_PX_TO_CM])

def reference_to_virtual(pos_px):
    """Imagem de referência (px) -> campo (cm). Não depende de UI_SCALE."""
    return np.array([(pos_px[0] - REFERENCE_ORIGIN_PX[0]) * REFERENCE_PX_TO_CM,
                     -(pos_px[1] - REFERENCE_ORIGIN_PX[1]) * REFERENCE_PX_TO_CM])


# ------------------------------------------------------------
# ELEMENTOS DE INTERFACE E ESTÉTICA
# ------------------------------------------------------------

#CORES
PANEL_COLOR         = (200, 200, 200)
FIELD_COLOR         = (144, 238, 144)

# ------------------------------------------------------------
# POSIÇÃO INICIAL DA BOLA (VIRTUAL)
# ------------------------------------------------------------
XVBALL_INIT, YVBALL_INIT = reference_to_virtual([
    REFERENCE_FIELD_WIDTH_PX // 2,
    REFERENCE_SCOREBOARD_PX + REFERENCE_FIELD_HEIGHT_PX // 2,
])

# ------------------------------------------------------------
# DADOS FÍSICOS DO ROBÔ E BOLA
# ------------------------------------------------------------
#ROBÔ
ROBOT_MASS = 0.3    # kg; robô VSSS da ITAndroids (SBAI 2017, Tabela 1)
ROBOT_SIZE_CM = 7.5    # Limite do regulamento (regra 3.2.1)
ROBOT_WHEELS_RADIUS_CM = 3.0    # Mesma tabela da massa
ROBOT_DISTANCE_WHEELS_CM = 7.5
ROBOT_DISTANCE_WHEELS_TO_CENTER_CM = ROBOT_DISTANCE_WHEELS_CM / 2
ROBOT_MAX_SPEED = 90    # cm/s por roda; limite de um robô VSSS real (Rodrigues et al., 2026)

#BOLA
BALL_MASS           = 0.046  # Regra 2.5
BALL_ROLLING_DECEL  = 9.8    # cm/s²; atrito de rolamento 0,01 (rSim)
BALL_MAX_SPEED      = 250    # cm/s; acima disto a bola poderia atravessar um robô em um passo
BALL_RADIUS_CM      = 2.135
BALL_COLOR          = (255, 165, 0)


# Paredes e cantos do campo (cm)
DIM_VERTICES        = 1.5
THICKNESS           = 1


# ------------------------------------------------------------
# CONFIGURAÇÕES DE EXIBIÇÃO E TEMPO DE JOGO
# ------------------------------------------------------------
FPS = 100

# A física e a estratégia avançam sempre em passos fixos, qualquer que seja o FPS.
PHYSICS_DT = 1 / 60.0
MAX_STEPS_PER_FRAME = 5        # Evita acúmulo de atraso em máquinas lentas

# Ritmo do jogo: 1.0 é tempo real. O valor padrão mantém o ritmo original
# (um passo de física por quadro a 100 FPS). Muda só a velocidade com que a
# partida é exibida: em passos simulados, ela dura sempre o mesmo.
SIMULATION_SPEED = 100 / 60.0

# Tempo de jogo, em segundos simulados (regras 6 e 8.2 da VSSS)
TIMER_PARTY = 300              # Cada um dos 2 períodos. Reduza para testes rápidos
EXTRA_TIME_DURATION = 180      # Prorrogação e gol de ouro
SHOOTOUT_KICK_DURATION = 30    # Limite de cada cobrança na disputa de pênaltis
ALLOW_DRAW = True              # False: empate leva a prorrogação e pênaltis

# Pausas encurtadas na simulação (na regra: 8 s para posicionar e 8 min de intervalo)
RESTART_DELAY = 2.0
INTERVAL_DURATION = 5.0

# Variação do árbitro ao colocar cada robô, sorteada com a semente da partida: até
# este valor em x, em y e no ângulo. Torna diferentes as partidas de cada semente.
PLACEMENT_NOISE = True
PLACEMENT_NOISE_CM = 1.0
PLACEMENT_NOISE_DEG = 5.0

# Os times trocam de lado depois do intervalo, como nas regras de 2023
SWAP_SIDES_AT_HALFTIME = True

# Posicionamento autônomo (regra 4.1). False: o árbitro coloca os robôs no lugar.
# True: nas marcações, cada time leva os seus com Strategy.position().
AUTONOMOUS_POSITIONING = False
POSITIONING_TIME = 8.0            # Limite para se posicionar (s simulados)
POSITIONING_TOLERANCE = 4.0       # Distância aceita até a referência (cm)
POSITIONING_STILL_SPEED = 1.0     # Abaixo disto o robô está parado (cm/s)
POSITIONING_STILL_SPIN = 0.2      # O mesmo para o giro (rad/s)
POSITIONING_BALL_TOLERANCE = 0.5  # Acima disto a bola foi empurrada (cm)


# ------------------------------------------------------------
# COORDENADAS VIRTUAIS DOS PONTOS DE REFERÊNCIA
# ------------------------------------------------------------
# Pivots virtuais
PA1v   =   reference_to_virtual(np.array([210,137]))
PA2v   =   reference_to_virtual(np.array([210,257]))
PA3v   =   reference_to_virtual(np.array([210,377]))
PE1v   =   reference_to_virtual(np.array([435,137]))
PE2v   =   reference_to_virtual(np.array([435,257]))
PE3v   =   reference_to_virtual(np.array([435,377]))

# Área goleiro aliado virtual
GA1v   =   reference_to_virtual(np.array([97,152]))
GA2v   =   reference_to_virtual(np.array([142,152]))
GA3v   =   reference_to_virtual(np.array([142,362]))
GA4v   =   reference_to_virtual(np.array([97,362]))

# Área interna do goleiro aliado virtual
GAI1v  =   reference_to_virtual(np.array([67,197]))
GAI2v  =   reference_to_virtual(np.array([97,197]))
GAI3v  =   reference_to_virtual(np.array([97,317]))
GAI4v  =   reference_to_virtual(np.array([67,317]))

# Área goleiro inimigo virtual
GE1v   =   reference_to_virtual(np.array([502,152]))
GE2v   =   reference_to_virtual(np.array([547,152]))
GE3v   =   reference_to_virtual(np.array([547,362]))
GE4v   =   reference_to_virtual(np.array([502,362]))

# Área interna do goleiro inimigo virtual
GEI1v  =   reference_to_virtual(np.array([547,197]))
GEI2v  =   reference_to_virtual(np.array([577,197]))
GEI3v  =   reference_to_virtual(np.array([577,317]))
GEI4v  =   reference_to_virtual(np.array([547,317]))

# Meios dos lados virtuais
fieldP12v  =   reference_to_virtual(np.array([322,62]))
fieldP34v  =   reference_to_virtual(np.array([322,452]))

#Extremos do Campo maior
fieldEx1= reference_to_virtual(np.array([97,62]))
fieldEx2= reference_to_virtual(np.array([547,62]))
fieldEx3= reference_to_virtual(np.array([547,452]))
fieldEx4= reference_to_virtual(np.array([97,452]))

#Centro do campo
fieldC = reference_to_virtual(np.array([322, 257]))

# Quinas do campo
Q1A1v = reference_to_virtual(np.array([97,62+21]))
Q1A2v = reference_to_virtual(np.array([97+21,62]))

Q2A1v = reference_to_virtual(np.array([547-21,62]))
Q2A2v = reference_to_virtual(np.array([547,62+21]))

Q3A1v = reference_to_virtual(np.array([547,452-21]))
Q3A2v = reference_to_virtual(np.array([547-21,452]))

Q4A1v = reference_to_virtual(np.array([97+21,452]))
Q4A2v = reference_to_virtual(np.array([97,452-21]))

# Posições dos jogadores para tomar como base
MID_GOALAREA_A = reference_to_virtual(np.array([119.5,257.0]))
ATK1_POSITION_SITUATION1_ALLY = PA1v
ATK2_POSITION_SITUATION2_ALLY = PA3v

MID_GOALAREA_E = reference_to_virtual(np.array([524.5,257.0]))
ATK1_POSITION_SITUATION1_ENEMY = PE1v
ATK2_POSITION_SITUATION2_ENEMY = PE3v


# ROLES DOS JOGADORES
GOALKEEPER = "goalkeeper"
ATACKER1 = "attacker1"
ATACKER2 = "attacker2"

#Cor dos times
BLUE_TEAM = "BLUE"
RED_TEAM = "RED"
