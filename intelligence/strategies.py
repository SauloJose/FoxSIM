"""
strategies.py

Monta as Behavior Trees de cada papel. A inteligência continua sendo uma árvore
por robô; a coordenação entre eles passa pelo Blackboard da equipe.
"""
from dataclasses import dataclass

from .blackboard import Blackboard
from .bt_actions import (
    ApproachBallNode, ClearBallNode, CoverDefenseNode, EscapeStuckNode,
    GuardGoalNode, LeaveAreaNode, SaveShotNode, ShootNode, SpinClearanceNode,
    SupportReboundNode, UpdateBlackboard,
)
from .bt_conditions import (
    IsAlignedToShoot, IsBallClearable, IsBallTrapped, IsInsideOwnArea,
    IsPrimaryAttacker, IsShotIncoming, IsStuck, IsTeamDefending,
)
from .bt_core import Selector, Sequence
from foxsim.config import (
    ATACKER1, ATACKER2, GOALKEEPER, MID_GOALAREA_A, MID_GOALAREA_E,
)

GK_GUARD_ADVANCE = -69.0     # Linha do goleiro: 6 cm à frente do gol
SPIN_SPEED = 85.0            # Velocidade das rodas nas rebatidas por giro


@dataclass(frozen=True)
class Profile:
    """
    Postura tática de um time. Os perfis mudam decisões, não a física: todos os
    robôs respeitam a mesma velocidade máxima.
    """
    support_depth: float      # Distância do apoio até a bola no ataque (cm)
    support_limit: float      # Avanço máximo do apoio (cm a partir do centro)
    cover_depth: float        # Distância da cobertura até a bola (cm)
    shot_tolerance: float     # Desalinhamento aceito para iniciar o chute (graus)


PROFILES = {
    "aggressive": Profile(20.0, 48.0, 22.0, 34.0),
    "balanced": Profile(26.0, 40.0, 26.0, 28.0),
    "defensive": Profile(38.0, 15.0, 32.0, 24.0),
}


class TeamStrategy:
    """Fábrica das árvores de uma equipe."""

    def __init__(self, enemy_goal_pos=MID_GOALAREA_E, ally_goal_x=MID_GOALAREA_A[0]):
        self.enemy_goal_pos = enemy_goal_pos
        self.ally_goal_x = ally_goal_x
        self.new_board()

    def new_board(self):
        """Cria um quadro tático novo; cada equipe deve ter o seu."""
        self.board = Blackboard(attack_sign=self.enemy_goal_pos[0] - self.ally_goal_x)
        return self.board

    def _with_board(self, behavior):
        """Atualiza o quadro antes de decidir o comportamento."""
        return Sequence([UpdateBlackboard(self.board), behavior])

    def _spin_clearance(self):
        board = self.board
        return SpinClearanceNode(
            spin_speed=SPIN_SPEED,
            away_direction_fn=lambda *_: board.clear_direction,
        )

    # --- Ramos ------------------------------------------------------------
    def _recovery_branch(self):
        return Sequence([IsStuck(), EscapeStuckNode(self.board)])

    def _trapped_ball_branch(self):
        return Sequence([IsBallTrapped(self.board), self._spin_clearance()])

    def _primary_attacker_branch(self, profile):
        return Sequence([
            IsPrimaryAttacker(self.board),
            Selector([
                self._trapped_ball_branch(),
                Sequence([
                    IsAlignedToShoot(self.board, tolerance_deg=profile.shot_tolerance),
                    ShootNode(self.board),
                ]),
                ApproachBallNode(self.board),
            ]),
        ])

    def _support_branch(self, profile):
        return Selector([
            Sequence([
                IsTeamDefending(self.board),
                CoverDefenseNode(self.board, depth=profile.cover_depth),
            ]),
            SupportReboundNode(
                self.board,
                depth=profile.support_depth,
                max_advance=profile.support_limit,
            ),
        ])

    # --- Árvores ----------------------------------------------------------
    def create_goalkeeper_tree(self):
        return self._with_board(Selector([
            self._recovery_branch(),
            self._trapped_ball_branch(),
            Sequence([
                IsShotIncoming(self.board, GK_GUARD_ADVANCE),
                SaveShotNode(self.board, GK_GUARD_ADVANCE),
            ]),
            Sequence([IsBallClearable(self.board), ClearBallNode(self.board)]),
            GuardGoalNode(self.board, GK_GUARD_ADVANCE),
        ]))

    def create_attacker_tree(self, profile=PROFILES["balanced"]):
        return self._with_board(Selector([
            Sequence([IsInsideOwnArea(self.board), LeaveAreaNode(self.board)]),
            self._recovery_branch(),
            self._primary_attacker_branch(profile),
            self._support_branch(profile),
        ]))

    def create_tree_for_robot(self, robot, profile=PROFILES["balanced"]):
        """Seleciona a árvore pelo papel do robô."""
        if robot.role == GOALKEEPER:
            return self.create_goalkeeper_tree()
        if robot.role in (ATACKER1, ATACKER2):
            return self.create_attacker_tree(profile)
        raise ValueError(f"Papel de robô não suportado: {robot.role}")


class StrategyManager:
    """Constrói uma árvore independente para cada robô de uma equipe."""

    def __init__(self, profile="balanced", factory=None):
        if profile not in PROFILES:
            raise ValueError(f"Perfil desconhecido: {profile}. Use {', '.join(PROFILES)}.")
        self.factory = factory or TeamStrategy()
        self.profile = profile

    def build_trees_for_team(self, robots):
        self.factory.new_board()
        return {
            robot.id_robot: self.factory.create_tree_for_robot(
                robot, PROFILES[self.profile])
            for robot in robots
        }
