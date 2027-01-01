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

`go_to_point()` usa um controlador de Lyapunov e não move o robô sozinho: passe o resultado a `set_wheel_speeds()`. Com `allow_reverse=True`, o robô vai de ré quando o alvo está atrás. 

`target_angle` é a direção em que o robô deve chegar, em radianos. O caminho se curva para isso e, no alvo, o robô gira parado o que faltar, até 1° de erro. Com `allow_reverse=True`, ele pode chegar de ré, com a traseira voltada para essa direção. Com `None`, a orientação fica livre. O peso da direção de chegada é `k_arrival`, no `LyapunovController`: valores maiores alinham mais cedo, com um caminho mais longo.

O comando vira força em `apply_motor_forces()`, chamado uma vez por passo de física. Não escreva em `body.velocity` a cada passo: isso anula a resposta às colisões e os robôs se atravessam.

## `Ball` ([ball.py](ball.py))

Disco com velocidade limitada (`max_velocity`, 100 cm/s) e um atrito leve aplicado a cada passo.

## Como robô e bola perdem velocidade

O Pymunk não tem amortecimento por corpo, só o do espaço inteiro. Estas são as perdas que existem:

| Causa | Robô | Bola |
|---|---|---|
| Motores (`apply_motor_forces()`) | Levam a velocidade ao valor comandado, limitados a 600 cm/s² e 60 rad/s² (6 vezes isso nas manobras com `priority=True`). Freiam também o deslize lateral | — |
| Atrito com o solo (`Ball.apply_damping()`) | — | Velocidade × 0,9995 por passo: perde cerca de 3% por segundo. Abaixo de 0,001 cm/s, para |
| `space.damping = 0.9995` | Velocidade × 0,9995 por **segundo**: desprezível | O mesmo; é a única perda do giro fora dos contatos |
| Colisões | Atrito 0,8 e restituição 0,2 | Atrito 0,8 e restituição 0,3 |
| Limite | Comando de `go_to_point()` até 35 cm/s por roda | 100 cm/s |

Nas colisões, o Pymunk multiplica os coeficientes dos dois corpos; os das paredes são atrito 0,5 e restituição 0,1. Quando o árbitro para o jogo, `stop()` zera a velocidade dos robôs. Esses valores são ajustes do simulador, não medidas.

## `Field` ([field.py](field.py))

Cria as paredes e os cantos chanfrados e define as áreas lógicas (`goal_area_ally`, `goalkeeper_area_enemy` etc.), que não colidem e têm `contains(ponto)`.

## `Team` ([team.py](team.py))

Cria os três robôs de um time e os reposiciona com `reset_positions()`.

## `Stopwatch` ([timer.py](timer.py))

Cronômetro regressivo em tempo simulado, com pausa. Só anda quando `advance(dt)` é chamado, uma vez por passo; não lê o relógio do computador.
