"""
team.py

Times prontos para o simulador. Cada classe implementa a interface Strategy e
pode ser passada à simulação, em main.py:

    Simulation(blue_strategy=AggressiveTeam, red_strategy=DefensiveTeam)
"""
from foxsim.simulator.strategy import Strategy

from .strategies import StrategyManager, TeamStrategy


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


class AggressiveTeam(BehaviorTreeTeam):
    profile = "aggressive"


class BalancedTeam(BehaviorTreeTeam):
    profile = "balanced"


class DefensiveTeam(BehaviorTreeTeam):
    profile = "defensive"
