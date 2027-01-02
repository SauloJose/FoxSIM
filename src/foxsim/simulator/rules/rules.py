"""
rules.py

Árbitro automático baseado no regulamento oficial IEEE Very Small Size Soccer
(VSSS), edição 2023. Os números entre parênteses nos comentários são as regras
do documento. O README desta pasta lista o que é coberto e as interpretações.
"""
import math
import random
from enum import Enum, auto

from foxsim.simulator.rules.placement import CENTER_X, CENTER_Y, HALF_LENGTH, SetPieces
from foxsim.simulator.rules.positioning import Positioning
from foxsim.config import (
    ALLOW_DRAW, BALL_RADIUS_CM, EXTRA_TIME_DURATION, INTERVAL_DURATION,
    RESTART_DELAY, ROBOT_SIZE_CM, SHOOTOUT_KICK_DURATION, SWAP_SIDES_AT_HALFTIME, TIMER_PARTY,
)

# --- Geometria da área do gol (2.4) ---------------------------------------
AREA_DEPTH = 15.0
AREA_HALF_WIDTH = 35.0
ARC_RADIUS = 12.5            # Arco de 20 cm de corda e 5 cm de altura
ARC_CENTER_DEPTH = AREA_DEPTH + 5.0 - ARC_RADIUS
HALF_ROBOT = ROBOT_SIZE_CM / 2.0

# --- Tempos definidos pelas regras (s) --------------------------------------
IMPASSE_TIME = 10.0          # Bola livre (15) e tiro de meta por impasse (14)
GOALKEEPER_HOLD_TIME = 10.0  # Goleiro com a bola sem disputa (9.1)

# --- Critérios do juiz: o regulamento não dá números ------------------------
IMPASSE_RADIUS = 6.0         # A bola precisa sair deste raio para não ser impasse (cm)
PUSH_TIME = 1.0              # Empurrão contínuo que caracteriza falta (s)
PUSH_SPEED = 10.0            # Velocidade comandada contra o adversário (cm/s)
ENTER_SPEED = 5.0            # Comando mínimo para considerar que o robô quis entrar (cm/s)
CONTACT_GAP = 0.4            # Folga para considerar robôs encostados (cm)
BALL_CONTACT_GAP = 1.0       # Folga para considerar a bola tocada (cm)
BALL_DISPUTE_GAP = 5.0       # Bola a esta distância dos dois robôs: é disputa (cm)

SHOOTOUT_KICKS = 3           # Cobranças iniciais por time (8.2)
SHOOTOUT_MAX_KICKS = 5       # Depois disso, gol de ouro (8.2)


class Decisions(Enum):
    """Decisões do árbitro. ALLY/ENEMY indicam o time BENEFICIADO."""
    FINISH = auto()              # Fim da partida
    PERIOD_END = auto()          # Fim de um período; outro vai começar
    ALLY_GOAL = auto()
    ENEMY_GOAL = auto()
    PENALTY_ALLY = auto()
    PENALTY_ENEMY = auto()
    FREE_KICK_ALLY = auto()
    FREE_KICK_ENEMY = auto()
    GOALKICK_ALLY = auto()
    GOALKICK_ENEMY = auto()
    FREE_BALL = auto()
    SHOOTOUT_KICK = auto()       # Próxima cobrança da disputa de pênaltis


class GameState(Enum):
    """Estados de controle da partida segundo o protocolo de jogo."""
    HALT = auto()       # Tudo parado: antes do início, em pausa ou após o fim
    STOP = auto()       # Bola parada, à espera do apito
    GAME_ON = auto()    # Bola em jogo


class MatchPhase(Enum):
    """Fase da partida (6 e 8.2)."""
    NOT_STARTED = "NÃO INICIADO"
    FIRST_HALF = "1º TEMPO"
    SECOND_HALF = "2º TEMPO"
    EXTRA_TIME = "PRORROGAÇÃO"
    SHOOTOUT = "PÊNALTIS"
    GOLDEN_GOAL = "GOL DE OURO"
    FINISHED = "ENCERRADO"


# =============================================================================
# GEOMETRIA
# =============================================================================
def robot_corners(robot):
    """Os quatro cantos do robô, em coordenadas do campo."""
    cos, sin = math.cos(robot.angle), math.sin(robot.angle)
    x, y = robot.x, robot.y
    return [(x + HALF_ROBOT * (a * cos - b * sin), y + HALF_ROBOT * (a * sin + b * cos))
            for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def distance_to_robot(robot, x, y):
    """Distância de um ponto à borda do robô (0 se estiver dentro)."""
    cos, sin = math.cos(robot.angle), math.sin(robot.angle)
    dx, dy = x - robot.x, y - robot.y
    along, across = dx * cos + dy * sin, -dx * sin + dy * cos
    return math.hypot(max(abs(along) - HALF_ROBOT, 0.0),
                      max(abs(across) - HALF_ROBOT, 0.0))


def robots_touch(a, b, gap=CONTACT_GAP):
    if a.distance_to(b.x, b.y) > ROBOT_SIZE_CM * math.sqrt(2.0) + gap:
        return False
    return (any(distance_to_robot(b, *corner) <= gap for corner in robot_corners(a))
            or any(distance_to_robot(a, *corner) <= gap for corner in robot_corners(b)))


class GoalArea:
    """Área do gol: retângulo de 70 x 15 cm mais o arco (2.4)."""

    def __init__(self, sign):
        """sign: +1 para a área do time que ataca para a direita."""
        self.sign = sign
        self.arc_center = (self._x(ARC_CENTER_DEPTH), CENTER_Y)

    def _x(self, depth):
        return CENTER_X - self.sign * (HALF_LENGTH - depth)

    def depth(self, x):
        """Distância de x à linha do gol, positiva para dentro do campo."""
        return HALF_LENGTH + self.sign * (x - CENTER_X)

    def direction_from(self, x, y):
        """Vetor unitário que aponta de (x, y) para dentro da área."""
        reach = AREA_HALF_WIDTH - 2.0 * HALF_ROBOT
        dx = self._x(HALF_ROBOT) - x
        dy = CENTER_Y + max(-reach, min(reach, y - CENTER_Y)) - y
        length = max(math.hypot(dx, dy), 1e-6)
        return dx / length, dy / length

    def contains_ball(self, x, y):
        """Considera o centro da bola; dentro do gol também conta como área."""
        return ((self.depth(x) <= AREA_DEPTH and abs(y - CENTER_Y) <= AREA_HALF_WIDTH)
                or math.dist((x, y), self.arc_center) <= ARC_RADIUS)

    def contains_robot(self, robot):
        """Qualquer parte do robô dentro da área já conta (9.2 e 9.3)."""
        tolerance = 1e-6
        if distance_to_robot(robot, *self.arc_center) < ARC_RADIUS - tolerance:
            return True
        # Separação de eixos entre o robô e o retângulo da área.
        corners = [(self.depth(x), y - CENTER_Y) for x, y in robot_corners(robot)]
        if (min(d for d, _ in corners) >= AREA_DEPTH - tolerance
                or min(v for _, v in corners) >= AREA_HALF_WIDTH - tolerance
                or max(v for _, v in corners) <= -AREA_HALF_WIDTH + tolerance):
            return False
        area = [(self._x(d), CENTER_Y + v)
                for d in (-10.0, AREA_DEPTH) for v in (-AREA_HALF_WIDTH, AREA_HALF_WIDTH)]
        cos, sin = math.cos(robot.angle), math.sin(robot.angle)
        for axis_x, axis_y in ((cos, sin), (-sin, cos)):
            values = [(x - robot.x) * axis_x + (y - robot.y) * axis_y for x, y in area]
            if (min(values) >= HALF_ROBOT - tolerance
                    or max(values) <= -HALF_ROBOT + tolerance):
                return False
        return True


# =============================================================================
# ÁRBITRO
# =============================================================================
class Arbitrator:
    """
    Avalia as regras a cada passo da simulação, conta o tempo e reinicia o jogo sozinho.

    `evaluate(dt)` devolve uma decisão (ou None) e `apply_decision()` a executa.
    Para criar uma regra, escreva um método `_check_*` que devolva o resultado
    de `_decide(...)` ou None e inclua-o em `_check_rules()`.
    """

    def __init__(self, ball, field, ally_bots, enemy_bots, interface, timer,
                 enabled=True, rng=None):
        self.ball = ball
        self.field = field
        self.allies = ally_bots
        self.enemies = enemy_bots
        self.interface = interface
        self.timer = timer
        self.enabled = enabled
        self.rng = rng or random.Random()
        self.set_pieces = SetPieces(ball, ally_bots, enemy_bots)
        # Times que se posicionam sozinhos; vazio: o árbitro coloca todos os robôs.
        self.autonomous_teams = ()
        self.positioning = None
        self._clear_match()

    # --- Estado -----------------------------------------------------------
    @property
    def sides_swapped(self):
        """True depois que os times trocam de lado."""
        return self.set_pieces.swapped

    def _set_sides(self, swapped):
        self.set_pieces.swapped = swapped
        self.areas = {team: GoalArea(self.set_pieces.sign(team))
                      for team in (self.allies, self.enemies)}

    def _clear_match(self):
        self._set_sides(False)
        self.state = GameState.HALT
        self.phase = MatchPhase.NOT_STARTED
        self.first_kickoff = self.allies
        self.kickoff_team = self.allies
        self.last_decision = None
        self.reason = ""
        self.score = [0, 0]
        self.interface.score = [0, 0]
        self.shootout_score = [0, 0]
        self.shootout_kicks = [0, 0]
        self.restart_in = 0.0
        self._state_before_halt = None
        # Registros do posicionamento autônomo; o índice 0 é o Time A.
        self.yellow_cards = [0, 0]
        self.positioning_times = [[], []]
        self.ball_pushes = 0
        if self.positioning is not None:
            self.positioning.cancel()
            self.positioning = None
        self.set_pieces.set_active()
        self._clear_play()

    def _clear_play(self):
        """Zera as contagens que valem apenas para a jogada em andamento."""
        self.impasse_time = 0.0
        self.impasse_anchor = (self.ball.x, self.ball.y)
        self.hold_time = {self.allies: 0.0, self.enemies: 0.0}
        self.push_time = {}
        # Tempo de cada robô dentro de cada área: define goleiro e "segundo robô".
        self.area_time = {self.allies: {}, self.enemies: {}}
        self.pushed_in = {self.allies: set(), self.enemies: set()}
        self.pending_penalty = None
        self.ball_reached_area = False

    def _opponent(self, team):
        return self.set_pieces.opponent(team)

    def _index(self, team):
        return 0 if team is self.allies else 1

    def _name(self, team):
        return "Time A" if team is self.allies else "Time B"

    @staticmethod
    def _active(team):
        return [robot for robot in team.robots if robot.active]

    # --- Controle da partida ------------------------------------------------
    def set_enabled(self, enabled):
        """Liga/desliga a arbitragem para cenários de teste e debug."""
        self.enabled = enabled

    def start_match(self, reposition=True):
        """
        Sorteia a saída e inicia o 1º tempo (7). Com reposition=False mantém a
        posição atual dos robôs e da bola, para cenários montados à mão.
        """
        if not self.enabled:
            return
        ball = (self.ball.x, self.ball.y)
        self._clear_match()
        self.first_kickoff = self.rng.choice((self.allies, self.enemies))
        self.kickoff_team = self.first_kickoff
        self.phase = MatchPhase.FIRST_HALF
        if reposition:
            self.set_pieces.apply(self.set_pieces.kickoff(self.kickoff_team))
        else:
            self.set_pieces.place_ball(*ball)
        self._clear_play()
        self.timer.duration = TIMER_PARTY
        self.timer.start()
        self.state = GameState.GAME_ON

    def reset_match(self):
        """Volta ao estado anterior ao início da partida."""
        self._clear_match()
        self.timer.duration = TIMER_PARTY
        self.timer.reset()

    def halt(self):
        """Parada total (pausa). `game_on()` retoma de onde parou."""
        if self.state != GameState.HALT:
            self._state_before_halt = self.state
        self.state = GameState.HALT
        self.timer.pause()

    def stop(self, delay=RESTART_DELAY):
        """Bola parada: o jogo recomeça sozinho após `delay` segundos simulados."""
        self.state = GameState.STOP
        self.restart_in = delay
        self.timer.pause()
        for robot in self.allies.robots + self.enemies.robots:
            robot.stop()

    def game_on(self):
        """Apito do árbitro, ou retorno de uma pausa."""
        if not self.enabled or self.phase in (MatchPhase.NOT_STARTED, MatchPhase.FINISHED):
            return
        if self.state == GameState.HALT and self._state_before_halt == GameState.STOP:
            self.state = GameState.STOP
        else:
            self.state = GameState.GAME_ON
            self.timer.resume()
        self._state_before_halt = None

    def evaluate(self, dt=0.0):
        """Avalia um passo de `dt` segundos simulados e devolve a decisão tomada, ou None."""
        if not self.enabled:
            return None
        if self.is_positioning:
            self._update_positioning(dt)
            return None
        if self.state == GameState.STOP:
            self.restart_in -= dt
            if self.restart_in <= self.timer.TOLERANCE:
                self.game_on()
            return None
        if self.state != GameState.GAME_ON:
            return None
        if self.phase == MatchPhase.SHOOTOUT:
            return self._check_shootout()
        return self._check_goal() or self._check_rules(dt) or self._check_time()

    def _decide(self, kind, team=None, reason=""):
        """Registra e devolve a decisão `kind`, a favor de `team` quando houver."""
        name = kind if team is None else f"{kind}_{'ALLY' if team is self.allies else 'ENEMY'}"
        self.last_decision = Decisions[name]
        self.reason = reason
        return self.last_decision

    def apply_decision(self, decision):
        """
        Reposiciona bola e robôs e deixa o jogo parado até o apito. Com times que
        se posicionam sozinhos, só a bola é colocada e o apito espera por eles.
        """
        if decision == Decisions.FINISH:
            self.state = GameState.HALT
            self.timer.pause()
            for robot in self.allies.robots + self.enemies.robots:
                robot.stop()
            return

        team = self.allies if "ALLY" in decision.name else self.enemies
        if decision in (Decisions.ALLY_GOAL, Decisions.ENEMY_GOAL):
            # A saída é de quem sofreu o gol.
            team = self._opponent(team)
            kind, placement = "KICKOFF", self.set_pieces.kickoff(team)
        elif decision in (Decisions.PENALTY_ALLY, Decisions.PENALTY_ENEMY):
            kind, placement = "PENALTY", self.set_pieces.penalty(team)
        elif decision in (Decisions.FREE_KICK_ALLY, Decisions.FREE_KICK_ENEMY):
            kind, placement = "FREE_KICK", self.set_pieces.free_kick(team)
        elif decision in (Decisions.GOALKICK_ALLY, Decisions.GOALKICK_ENEMY):
            kind, placement = "GOAL_KICK", self.set_pieces.goal_kick(team)
        elif decision == Decisions.FREE_BALL:
            team = None
            kind, placement = "FREE_BALL", self.set_pieces.free_ball()
        elif decision == Decisions.PERIOD_END:
            # Início de período e disputa de pênaltis: sempre automáticos (None).
            kind, placement = None, self.set_pieces.kickoff(self.kickoff_team)
        else:
            kind, placement = None, self.set_pieces.shootout_kick(self.kickoff_team)

        if self.autonomous_teams and kind is not None:
            self.stop()
            self.positioning = Positioning(
                self.set_pieces, placement, kind, team, self.autonomous_teams)
            return
        self.set_pieces.apply(placement)
        self._clear_play()
        self.stop(INTERVAL_DURATION if decision == Decisions.PERIOD_END else RESTART_DELAY)

    # --- Posicionamento autônomo (4.1) --------------------------------------
    @property
    def is_positioning(self):
        """Bola parada à espera dos times; falso durante uma pausa."""
        return (self.enabled and self.state == GameState.STOP
                and self.positioning is not None)

    def _update_positioning(self, dt):
        """Espera os times que se posicionam sozinhos e reinicia o jogo."""
        positioning = self.positioning
        if not positioning.update(dt):
            return
        late, ball_moved = positioning.finish()
        for team in late:
            self.yellow_cards[self._index(team)] += 1
        for team, seconds in positioning.times().items():
            self.positioning_times[self._index(team)].append(seconds)
        self.ball_pushes += ball_moved
        self.positioning = None
        self._clear_play()
        self.game_on()

    # --- Gol (8.1) --------------------------------------------------------
    def _scoring_team(self):
        """Time que marcou: a bola precisa passar inteira pela linha do gol."""
        for team in (self.allies, self.enemies):
            if self.areas[team].depth(self.ball.x) < -BALL_RADIUS_CM:
                return self._opponent(team)
        return None

    def _check_goal(self):
        team = self._scoring_team()
        if team is None:
            return None
        self.score[self._index(team)] += 1
        self.interface.score = list(self.score)
        if self.phase == MatchPhase.GOLDEN_GOAL:
            return self._finish()
        return self._decide(
            "ALLY_GOAL" if team is self.allies else "ENEMY_GOAL",
            reason=f"{self.score[0]} x {self.score[1]}")

    # --- Faltas -----------------------------------------------------------
    def _check_rules(self, dt):
        """Ordem de prioridade das regras. Inclua aqui novas verificações."""
        self._update_areas(dt)
        return (self._check_defense_foul()
                or self._check_attack_foul()
                or self._check_pushing(dt)
                or self._check_goalkeeper_hold(dt)
                or self._check_impasse(dt))

    def _touches_ball(self, robot, gap=BALL_CONTACT_GAP):
        return distance_to_robot(robot, self.ball.x, self.ball.y) <= BALL_RADIUS_CM + gap

    def _update_areas(self, dt):
        """Conta há quanto tempo cada robô está em cada área (3.2.3)."""
        for owner, area in self.areas.items():
            times, pushed = self.area_time[owner], self.pushed_in[owner]
            for team in (self.allies, self.enemies):
                for robot in self._active(team):
                    if not area.contains_robot(robot):
                        times.pop(robot, None)
                        pushed.discard(robot)
                        continue
                    if robot not in times and self._was_pushed_in(robot, team, area):
                        pushed.add(robot)
                    times[robot] = times.get(robot, 0.0) + dt

    def _was_pushed_in(self, robot, team, area):
        """O robô entrou encostado em um adversário e sem comando para entrar."""
        dx, dy = area.direction_from(robot.x, robot.y)
        entering = robot.target_velocity[0] * dx + robot.target_velocity[1] * dy
        return entering <= ENTER_SPEED and any(
            robots_touch(robot, other) for other in self._active(self._opponent(team)))

    def _robots_in_area(self, owner, team):
        """Robôs de `team` na área de `owner`, do mais antigo ao mais recente."""
        times = self.area_time[owner]
        return sorted((r for r in self._active(team) if r in times),
                      key=lambda r: (-times[r], r.id_robot))

    def _goalkeeper(self, team):
        """Goleiro é o robô há mais tempo na própria área (3.2.3)."""
        inside = self._robots_in_area(team, team)
        return inside[0] if inside else None

    def _extra_robot_interferes(self, owner, team):
        """
        O segundo robô na área só é falta se participar da jogada e não tiver
        sido empurrado para dentro (observações de 9.2 e 9.3).
        """
        everyone = self._active(self.allies) + self._active(self.enemies)
        for robot in self._robots_in_area(owner, team)[1:]:
            if robot in self.pushed_in[owner]:
                continue
            if self._touches_ball(robot) or any(
                    robots_touch(robot, other) for other in everyone if other is not robot):
                return True
        return False

    def _check_defense_foul(self):
        """
        Mais de um defensor na própria área, com a bola nela: pênalti (9.3). Se
        não há disputa, espera a bola sair, pois o gol do ataque anula a falta.
        """
        for team, area in self.areas.items():
            attacking = self._opponent(team)
            ball_inside = area.contains_ball(self.ball.x, self.ball.y)
            if ball_inside and self._extra_robot_interferes(team, team):
                self.pending_penalty = attacking
            if self.pending_penalty is not attacking:
                continue
            disputed = any(self._touches_ball(r) for r in self._active(attacking))
            if disputed or not ball_inside:
                return self._decide("PENALTY", attacking,
                                    f"{self._name(team)}: dois defensores na área")
        return None

    def _check_attack_foul(self):
        """Mais de um atacante na área adversária: tiro de meta (9.2 e 14)."""
        for team in self.areas:
            attacking = self._opponent(team)
            if self._extra_robot_interferes(team, attacking):
                return self._decide("GOALKICK", team,
                                    f"{self._name(attacking)}: dois atacantes na área")
        return None

    def _check_pushing(self, dt):
        """
        Só se pode empurrar o adversário com a bola entre os dois (9.1). No
        goleiro, dentro da área dele, é tiro de meta (14); de um defensor na
        própria área, pênalti; nos demais casos, tiro livre.
        """
        for pusher_team in (self.allies, self.enemies):
            victim_team = self._opponent(pusher_team)
            for pusher in self._active(pusher_team):
                for victim in self._active(victim_team):
                    key = (pusher, victim)
                    if not self._is_pushing(pusher, victim):
                        self.push_time.pop(key, None)
                        continue
                    self.push_time[key] = self.push_time.get(key, 0.0) + dt
                    if self.push_time[key] < PUSH_TIME:
                        continue
                    who = self._name(pusher_team)
                    if victim is self._goalkeeper(victim_team):
                        return self._decide("GOALKICK", victim_team,
                                            f"{who}: empurrou o goleiro")
                    if pusher in self.area_time[pusher_team]:
                        return self._decide("PENALTY", victim_team,
                                            f"{who}: empurrão na própria área")
                    return self._decide("FREE_KICK", victim_team,
                                        f"{who}: empurrão sem bola")
        return None

    def _is_pushing(self, pusher, victim):
        dx, dy = victim.x - pusher.x, victim.y - pusher.y
        distance = math.hypot(dx, dy)
        if distance < 1e-6 or distance > ROBOT_SIZE_CM * 1.5:
            return False
        dx, dy = dx / distance, dy / distance
        push = pusher.target_velocity[0] * dx + pusher.target_velocity[1] * dy
        resist = -(victim.target_velocity[0] * dx + victim.target_velocity[1] * dy)
        # Quando os dois forçam um contra o outro, ninguém é o infrator.
        if push < PUSH_SPEED or resist > push * 0.5:
            return False
        if (self._touches_ball(pusher, BALL_DISPUTE_GAP)
                and self._touches_ball(victim, BALL_DISPUTE_GAP)):
            return False
        return robots_touch(pusher, victim)

    def _check_goalkeeper_hold(self, dt):
        """Goleiro com a bola, sem disputa, por 10 s: pênalti (9.1)."""
        for team, area in self.areas.items():
            goalkeeper = self._goalkeeper(team)
            holding = (goalkeeper is not None
                       and area.contains_ball(self.ball.x, self.ball.y)
                       and self._touches_ball(goalkeeper)
                       and not any(self._touches_ball(r)
                                   for r in self._active(self._opponent(team))))
            self.hold_time[team] = self.hold_time[team] + dt if holding else 0.0
            if self.hold_time[team] >= GOALKEEPER_HOLD_TIME:
                return self._decide("PENALTY", self._opponent(team),
                                    f"{self._name(team)}: goleiro reteve a bola")
        return None

    def _check_impasse(self, dt):
        """Bola sem progresso por 10 s: tiro de meta na área (14), senão bola livre (15)."""
        position = (self.ball.x, self.ball.y)
        if math.dist(position, self.impasse_anchor) > IMPASSE_RADIUS:
            self.impasse_anchor = position
            self.impasse_time = 0.0
            return None
        self.impasse_time += dt
        if self.impasse_time < IMPASSE_TIME:
            return None
        for team, area in self.areas.items():
            if area.contains_ball(*position):
                return self._decide("GOALKICK", team, "Impasse na área")
        return self._decide("FREE_BALL", reason="Impasse")

    # --- Tempo e desempate (6 e 8.2) ----------------------------------------
    def _check_time(self):
        if not self.timer.is_finished():
            return None
        if self.phase == MatchPhase.FIRST_HALF:
            return self._next_period(MatchPhase.SECOND_HALF, TIMER_PARTY)
        if self.phase == MatchPhase.GOLDEN_GOAL:
            return self._next_period(MatchPhase.GOLDEN_GOAL, EXTRA_TIME_DURATION)
        if self.score[0] != self.score[1] or ALLOW_DRAW:
            return self._finish()
        if self.phase == MatchPhase.SECOND_HALF:
            return self._next_period(MatchPhase.EXTRA_TIME, EXTRA_TIME_DURATION)
        self.phase = MatchPhase.SHOOTOUT
        self.kickoff_team = self.first_kickoff
        return self._next_shootout_kick()

    def _next_period(self, phase, duration):
        """Inicia outro período, com a saída do outro time."""
        self.reason = f"Fim: {self.phase.value}"
        self.phase = phase
        if phase == MatchPhase.SECOND_HALF and SWAP_SIDES_AT_HALFTIME:
            self._set_sides(True)
            self.reason += ", troca de lado"
        self.kickoff_team = self._opponent(self.kickoff_team)
        self.set_pieces.set_active()
        self._restart_clock(duration)
        return self._decide("PERIOD_END", reason=self.reason)

    def _restart_clock(self, duration):
        """Recarrega o cronômetro, parado até o próximo apito."""
        self.timer.duration = duration
        self.timer.start()
        self.timer.pause()

    def _finish(self):
        self.phase = MatchPhase.FINISHED
        # Os pênaltis só desempatam: o placar do jogo é preservado.
        a, b = self.score if self.score[0] != self.score[1] else self.shootout_score
        winner = "Empate" if a == b else f"Vitória do Time {'A' if a > b else 'B'}"
        return self._decide("FINISH", reason=winner)

    def _next_shootout_kick(self):
        self._restart_clock(SHOOTOUT_KICK_DURATION)
        return self._decide(
            "SHOOTOUT_KICK",
            reason=f"{self._name(self.kickoff_team)} cobra "
                   f"({self.shootout_score[0]} x {self.shootout_score[1]})")

    def _check_shootout(self):
        """A cobrança acaba com gol, bola fora da área ou 30 s."""
        kicker = self.kickoff_team
        scorer = self._scoring_team()
        if scorer is None:
            area = self.areas[self._opponent(kicker)]
            inside = area.contains_ball(self.ball.x, self.ball.y)
            left_area = self.ball_reached_area and not inside
            self.ball_reached_area = self.ball_reached_area or inside
            if not left_area and not self.timer.is_finished():
                return None

        index = self._index(kicker)
        self.shootout_kicks[index] += 1
        if scorer is kicker:
            self.shootout_score[index] += 1

        a, b = self.shootout_score
        kicks_a, kicks_b = self.shootout_kicks
        if kicks_a <= SHOOTOUT_KICKS and kicks_b <= SHOOTOUT_KICKS:
            # Cobranças iniciais: acaba antes se a diferença for irreversível.
            decided = (a > b + SHOOTOUT_KICKS - kicks_b
                       or b > a + SHOOTOUT_KICKS - kicks_a)
        else:
            decided = kicks_a == kicks_b and a != b
        if decided:
            return self._finish()
        if kicks_a == kicks_b == SHOOTOUT_MAX_KICKS:
            return self._next_period(MatchPhase.GOLDEN_GOAL, EXTRA_TIME_DURATION)
        self.kickoff_team = self._opponent(kicker)
        return self._next_shootout_kick()
