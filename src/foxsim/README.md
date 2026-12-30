# FoxSIM

Simulador 2D de futebol de robôs, 3 contra 3, inspirado na categoria **IEEE Very Small Size Soccer (VSSS)**. A física, o árbitro e a interface já estão prontos: você escreve a estratégia de cada time em Python.

## Uso

Funciona no Windows e no Linux, com Python 3.11 ou mais recente. Crie um arquivo `main.py`:

```python
from foxsim import Simulation, Strategy


class MyTeam(Strategy):
    def step(self, robots, opponents, ball, dt):
        for robot in robots:
            v_l, v_r = robot.go_to_point((ball.x, ball.y), None, dt)
            robot.set_wheel_speeds(v_l, v_r)


if __name__ == "__main__":
    Simulation(blue_strategy=MyTeam, red_strategy=MyTeam).run()
```

Execute `python main.py` e clique em **Iniciar**.

- `step()` é chamado a cada passo com a bola em jogo. As posições são em centímetros.
- `self.team` traz `name`, `attack_sign`, `own_goal`, `enemy_goal` e `robots`.
- Passe a classe, sem parênteses. `None` deixa o time parado.

O pacote traz só o simulador. Times prontos, documentação completa e código-fonte estão no [repositório](https://github.com/SauloJose/FoxSIM).

> O FoxSIM usa `pygame-ce`, que entra em conflito com o `pygame` original. Prefira um ambiente virtual só para ele.
