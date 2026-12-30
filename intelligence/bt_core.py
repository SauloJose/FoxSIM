"""
bt_core.py

Primitivas das Behavior Trees: Status, Node, Selector e Sequence.
"""


class Status:
    """Resultado de um tick de nó da árvore."""
    SUCCESS = "SUCCESS"
    FAILURE = "FAILURE"
    RUNNING = "RUNNING"


class Node:
    """
    Nó base. Qualquer subclasse deve implementar tick().

    Estado guardado em `self` (contadores, temporizadores) vale para um único
    robô, porque cada robô tem a sua árvore. Se a mesma instância atender mais
    de um robô, guarde o estado em um dicionário indexado por `robot.id_robot`.
    """
    def tick(self, robot, ball, team, enemy_team, dt):
        raise NotImplementedError


class Selector(Node):
    """
    Tenta cada filho em ordem até um retornar algo diferente de FAILURE.
    Representa uma escolha por prioridade ("tente A, senão B, senão C...").
    """
    def __init__(self, children):
        self.children = children

    def tick(self, robot, ball, team, enemy_team, dt):
        for child in self.children:
            status = child.tick(robot, ball, team, enemy_team, dt)
            if status != Status.FAILURE:
                return status
        return Status.FAILURE


class Sequence(Node):
    """
    Executa cada filho em ordem enquanto todos retornarem SUCCESS.
    Representa uma cadeia de pré-condição + ação ("se A, então faça B").
    """
    def __init__(self, children):
        self.children = children

    def tick(self, robot, ball, team, enemy_team, dt):
        for child in self.children:
            status = child.tick(robot, ball, team, enemy_team, dt)
            if status != Status.SUCCESS:
                return status
        return Status.SUCCESS