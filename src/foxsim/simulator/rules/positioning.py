"""
positioning.py

Posicionamento autônomo nas marcações (4.1): com a bola parada, cada time leva os
próprios robôs às posições de referência, que são as de placement.py.
"""
import math

from foxsim.simulator.strategy import Restart
from foxsim.config import (
    BALL_RADIUS_CM, POSITIONING_BALL_TOLERANCE, POSITIONING_STILL_SPEED,
    POSITIONING_STILL_SPIN, POSITIONING_TIME, POSITIONING_TOLERANCE, ROBOT_SIZE_CM,
)

ROBOT_REACH = ROBOT_SIZE_CM / math.sqrt(2.0)     # Do centro do robô ao canto (cm)
TIME_TOLERANCE = 1e-6                            # Erro de somar muitos passos (s)


class Positioning:
    """
    Uma espera pelo posicionamento, da marcação ao apito.

    Os robôs de um time que não se posiciona sozinho são colocados pelo árbitro
    assim que o lugar de cada um está livre, e não atrasam o jogo.
    """

    def __init__(self, set_pieces, placement, kind, beneficiary, autonomous_teams):
        """beneficiary: o time que cobra, ou None na bola livre."""
        self.set_pieces = set_pieces
        self.placement = placement
        self.kind = kind
        self.beneficiary = beneficiary
        self.autonomous_teams = autonomous_teams
        self.ball = set_pieces.ball
        self.robots = [r for r in placement.spots if r.active]
        self.elapsed = 0.0
        # Instante em que cada time ficou pronto; None enquanto não está.
        self.ready_at = {team: None for team in autonomous_teams}
        self.waiting = [r for team in (set_pieces.allies, set_pieces.enemies)
                        if team not in autonomous_teams
                        for r in self._robots_of(team)]
        self._hold_ball()
        self._place_waiting()

    def _robots_of(self, team):
        return [r for r in team.robots if r in self.robots]

    @property
    def time_left(self):
        return max(0.0, POSITIONING_TIME - self.elapsed)

    def is_ready(self, team):
        return team not in self.ready_at or self.ready_at[team] is not None

    def restart_for(self, team):
        """A marcação do ponto de vista de um time, para Strategy.position()."""
        return Restart(
            kind=self.kind,
            is_ours=team is self.beneficiary,
            quadrant=self.placement.quadrant,
            time_left=self.time_left,
            references={r.id_robot: self.placement.spots[r][:2]
                        for r in self._robots_of(team)},
            angles={r.id_robot: self.placement.spots[r][2]
                    for r in self._robots_of(team)},
        )

    # --- Bola ---------------------------------------------------------------
    def _hold_ball(self):
        """
        Um robô parado sobre a marca expulsaria a bola ao ser colocada. Enquanto
        ele não sai, a bola fica na marca sem colidir com ninguém.
        """
        self.set_pieces.place_ball(*self.placement.ball)
        self.ball_held = any(
            r.distance_to(*self.placement.ball) < ROBOT_REACH + BALL_RADIUS_CM
            for r in self.robots)
        self.ball.shape.sensor = self.ball_held

    # --- Colocação automática -------------------------------------------------
    def _place_waiting(self):
        """
        Coloca os robôs dos times não autônomos cujo lugar está livre. São todos
        movidos de uma vez, então um pode ocupar o lugar que outro está deixando.
        """
        moving = list(self.waiting)
        blocked = True
        while blocked:
            staying = [r for r in self.robots if r not in moving]
            blocked = [r for r in moving if any(
                other.distance_to(*self.placement.spots[r][:2]) < 2.0 * ROBOT_REACH
                for other in staying)]
            moving = [r for r in moving if r not in blocked]
        if moving:
            self.set_pieces.apply(self.placement, moving)
            self.waiting = [r for r in self.waiting if r not in moving]

    def _in_place(self, robot):
        x, y, _ = self.placement.spots[robot]
        return (robot.distance_to(x, y) <= POSITIONING_TOLERANCE
                and robot.body.velocity.length <= POSITIONING_STILL_SPEED
                and abs(robot.body.angular_velocity) <= POSITIONING_STILL_SPIN)

    # --- Andamento ------------------------------------------------------------
    def update(self, dt):
        """Avança um passo e diz se a espera acabou."""
        self.elapsed += dt
        if self.ball_held:
            self._hold_ball()
        self._place_waiting()
        for team in self.ready_at:
            if not all(self._in_place(r) for r in self._robots_of(team)):
                self.ready_at[team] = None
            elif self.ready_at[team] is None:
                self.ready_at[team] = self.elapsed
        return (all(at is not None for at in self.ready_at.values())
                or self.time_left <= TIME_TOLERANCE)

    def finish(self):
        """
        Coloca quem faltou e devolve a bola à marca. Devolve os times que
        estouraram o tempo e se a bola tinha sido empurrada.
        """
        late = [team for team, at in self.ready_at.items() if at is None]
        for team in (self.set_pieces.allies, self.set_pieces.enemies):
            if team in late or team not in self.ready_at:
                self.set_pieces.apply(self.placement, self._robots_of(team))
        ball_moved = (self.ball.distance_to(*self.placement.ball)
                      > POSITIONING_BALL_TOLERANCE)
        self.set_pieces.place_ball(*self.placement.ball)
        self.cancel()
        return late, bool(ball_moved)

    def times(self):
        """Segundos que cada time autônomo levou; o limite, se não ficou pronto."""
        return {team: POSITIONING_TIME if at is None else at
                for team, at in self.ready_at.items()}

    def cancel(self):
        """Devolve à bola a colisão normal."""
        self.ball.shape.sensor = False
