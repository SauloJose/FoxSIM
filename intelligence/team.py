"""
team.py

Times prontos para o simulador. Cada classe implementa a interface Strategy e
pode ser passada à simulação, em main.py:

    Simulation(blue_strategy=AggressiveTeam, red_strategy=DefensiveTeam)
"""
from foxsim.simulator.strategy import Strategy

from .bt_actions import along_axis, avoid_robots, drive, face
from .strategies import StrategyManager, TeamStrategy

ARRIVAL_DIST = 1.0      # Distância da referência em que o robô para (cm)


class BehaviorTreeTeam(Strategy):
    """
    Executa a árvore de cada robô do time.

    Para criar uma variação, herde e troque o perfil ou a classe das árvores.
    """
    profile = "balanced"
    tree_class = TeamStrategy

    def __init__(self, team):
        super().__init__(team)
        manager = StrategyManager(
            profile=self.profile,
            factory=self.tree_class(
                enemy_goal_pos=team.enemy_goal, ally_goal_x=team.own_goal[0]),
        )
        self.trees = manager.build_trees_for_team(team.robots)

    def step(self, robots, opponents, ball, dt):
        for robot in robots:
            self.trees[robot.id_robot].tick(robot, ball, robots, opponents, dt)

    def position(self, robots, opponents, ball, restart, dt):
        """Leva cada robô à sua referência, já no ângulo dela, contornando a bola."""
        for robot in robots:
            x, y = restart.references[robot.id_robot]
            angle = restart.angles[robot.id_robot]
            if robot.distance_to(x, y) > ARRIVAL_DIST:
                point = avoid_robots(robot, x, y, [ball])
                if angle is not None:
                    angle = along_axis(robot, x, y, angle)
                drive(robot, *point, dt, angle if point == (x, y) else None)
            elif angle is None:
                robot.set_wheel_speeds(0.0, 0.0)
            else:
                face(robot, angle)


class AggressiveTeam(BehaviorTreeTeam):
    profile = "aggressive"


class BalancedTeam(BehaviorTreeTeam):
    profile = "balanced"


class DefensiveTeam(BehaviorTreeTeam):
    profile = "defensive"
