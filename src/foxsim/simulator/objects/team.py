import numpy as np
from foxsim.simulator.objects.robot import Robot
from foxsim.config import *
import pygame

# Classe para encapsular as posições
class Position:
    def __init__(self, GoalKeeperPosition, FirstAtackPosition, SecondAtackPosition):
        self.GoalKeeperP = np.array(GoalKeeperPosition)
        self.Atk1P = np.array(FirstAtackPosition)
        self.Atk2P = np.array(SecondAtackPosition)

# Classe para encapsular os times como uma unidade
class Team:
    """
    Classe criada para organizar os robôs dentro de um time só.
    """
    def __init__(self, positions: Position, team_name, initial_angle=0, space=None):
        self.team_name = team_name
        self.initial_angle = initial_angle
        self.positions = positions
        self.space = space  # Armazena o espaço Pymunk para repassar aos robôs

        # Escala da imagem original
        ORIGINAL_SCALE_PX_PER_CM = 3.6
        TARGET_SCALE_PX_PER_CM = ORIGINAL_SCALE_PX_PER_CM * UI_SCALE

        # Calcula tamanho da imagem final em pixels para nova escala
        final_size_px = int(ROBOT_SIZE_CM * TARGET_SCALE_PX_PER_CM)
        scale = (final_size_px, final_size_px)

        # Imagens do time na ordem goleiro, atacante 1, atacante 2
        prefix = "A" if team_name == BLUE_TEAM else "E"
        imagesRobot = [
            pygame.transform.smoothscale(
                pygame.image.load(ASSETS_DIR / "sprites" / f"{prefix}T{role}.png").convert_alpha(), scale)
            for role in ("GK", "A1", "A2")
        ]

        # Objetos individuais dos robôs que pertencem ao time
        self.goalkeeper = Robot(
            x=positions.GoalKeeperP[0],
            y=positions.GoalKeeperP[1],
            team=self.team_name,
            role=GOALKEEPER,
            id=0,
            image=imagesRobot[0],
            initial_angle=initial_angle,
            space=self.space  # Repassa o espaço
        )

        self.atacker1 = Robot(
            x=positions.Atk1P[0],
            y=positions.Atk1P[1],
            team=self.team_name,
            role=ATACKER1,
            id=1,
            image=imagesRobot[1],
            initial_angle=initial_angle,
            space=self.space
        )

        self.atacker2 = Robot(
            x=positions.Atk2P[0],
            y=positions.Atk2P[1],
            team=self.team_name,
            role=ATACKER2,
            id=2,
            image=imagesRobot[2],
            initial_angle=initial_angle,
            space=self.space
        )

        # Lista com os robôs para situações que sejam mais fáceis
        self.robots = [self.goalkeeper, self.atacker1, self.atacker2]

    def reset_positions(self):
        """
        Método responsável por colocar novamente os robôs na posição inicial.
        """
        for robot in self.robots:
            robot.reset()

    def set_positions(self, positions: Position):
        """
        Passo um objeto de posições com as posições dos robôs do time.
        """
        self.goalkeeper.set_position(positions.GoalKeeperP[0], positions.GoalKeeperP[1])
        self.atacker1.set_position(positions.Atk1P[0], positions.Atk1P[1])
        self.atacker2.set_position(positions.Atk2P[0], positions.Atk2P[1])

# Configurações dos times
# ======== Valores padrões para as posições dos times para utilizar na classe Team
blue_team_positions = Position(
    MID_GOALAREA_A,                 # Posição do goleiro
    ATK1_POSITION_SITUATION1_ALLY,  # Posição do ATK1
    ATK2_POSITION_SITUATION2_ALLY   # Posição do ATK2
)

# Posição do time inimigo
red_team_positions = Position(
    MID_GOALAREA_E,                 # Posição do goleiro
    ATK1_POSITION_SITUATION1_ENEMY, # Posição do ATK1
    ATK2_POSITION_SITUATION2_ENEMY  # Posição do ATK2
)
