# Objetos do jogo

Distâncias em cm, velocidades em cm/s e ângulos em radianos, salvo indicação. Os corpos físicos são do Pymunk.

## `Robot` ([robot.py](robot.py))

Robô de tração diferencial.

| Membro | Descrição |
|---|---|
| `position`, `x`, `y`, `angle`, `velocity` | Estado real, lido do corpo físico |
| `id_robot` | Número no time: 0 = goleiro, 1 e 2 = atacantes |
| `role` | Papel: `goalkeeper`, `attacker1` ou `attacker2` |
| `team` | Time: `BLUE` ou `RED` |
| `target_position` | Último alvo, mostrado no debug |
| `go_to_point(alvo, target_angle, dt, allow_reverse=False)` | Calcula as rodas até o alvo e **retorna** `(v_l, v_r)` |
| `set_wheel_speeds(v_l, v_r, priority=False)` | Comanda as rodas |
| `distance_to(x, y)` | Distância até um ponto |

`go_to_point()` usa um controlador de Lyapunov e não move o robô sozinho: passe o resultado a `set_wheel_speeds()`. Com `allow_reverse=True`, o robô vai de ré quando o alvo está atrás. O parâmetro `target_angle` ainda não tem efeito.

O comando vira força em `apply_motor_forces()`, chamado uma vez por passo de física. Não escreva em `body.velocity` a cada passo: isso anula a resposta às colisões e os robôs se atravessam.

## `Ball` ([ball.py](ball.py))

Disco com velocidade limitada (`max_velocity`, 100 cm/s) e um atrito leve aplicado a cada passo.

## `Field` ([field.py](field.py))

Cria as paredes e os cantos chanfrados e define as áreas lógicas (`goal_area_ally`, `goalkeeper_area_enemy` etc.), que não colidem e têm `contains(ponto)`.

## `Team` ([team.py](team.py))

Cria os três robôs de um time e os reposiciona com `reset_positions()`.

## `Stopwatch` ([timer.py](timer.py))

Cronômetro regressivo em tempo simulado, com pausa. Só anda quando `advance(dt)` é chamado, uma vez por passo; não lê o relógio do computador.
