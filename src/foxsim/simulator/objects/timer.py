class Stopwatch:
    """
    Cronômetro regressivo em tempo simulado.

    Não lê o relógio do computador: só anda quando `advance()` é chamado, uma vez
    por passo fixo da simulação.
    """
    # Folga para o erro de somar muitos passos: sem ela, sobraria um passo.
    TOLERANCE = 1e-6

    def __init__(self, duration):
        """duration: duração em segundos simulados."""
        self.duration = duration
        self.elapsed = 0.0
        self.running = False
        self.paused = False

    def start(self):
        """Inicia do zero."""
        self.reset()
        self.running = True

    def reset(self):
        """Volta ao estado inicial, parado."""
        self.elapsed = 0.0
        self.running = False
        self.paused = False

    def pause(self):
        if self.running:
            self.paused = True

    def resume(self):
        self.paused = False

    def advance(self, dt):
        """Avança `dt` segundos simulados, se estiver correndo."""
        if self.running and not self.paused:
            self.elapsed += dt

    def get_time_left(self):
        """Tempo restante, em segundos simulados."""
        return max(0.0, self.duration - self.elapsed)

    def is_finished(self):
        return self.get_time_left() <= self.TOLERANCE
