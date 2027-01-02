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

`target_angle` é a direção em que o robô deve chegar, em radianos. O caminho se curva para isso e, no alvo, o robô gira parado o que faltar, até 1° de erro. Nos últimos 2,5 cm (`ARRIVAL_FINISH_DISTANCE`) a curva é desligada, para o robô não orbitar o alvo. Com `allow_reverse=True`, ele pode chegar de ré, com a traseira voltada para essa direção. Com `None`, a orientação fica livre. O peso da direção de chegada é `k_arrival`, no `LyapunovController`: valores maiores alinham mais cedo, com um caminho mais longo.

O comando vira força em `apply_motor_forces()`, chamado uma vez por passo de física. Não escreva em `body.velocity` a cada passo: isso anula a resposta às colisões e os robôs se atravessam.

## `Ball` ([ball.py](ball.py))

Disco com atrito de rolamento aplicado a cada passo. O limite de `max_velocity`, 250 cm/s, é só uma proteção numérica: acima dele, a bola poderia atravessar um robô em um passo.

## Como robô e bola perdem velocidade

O Pymunk não tem amortecimento por corpo, só o do espaço inteiro. Estas são as perdas que existem:

| Causa | Robô | Bola |
|---|---|---|
| Motores (`apply_motor_forces()`) | Levam a velocidade ao valor comandado, limitados a 600 cm/s² e 60 rad/s². Nas manobras com `priority=True`, a 785 cm/s² e 314 rad/s², o máximo que o atrito das rodas permite. Freiam também o deslize lateral | — |
| Atrito com o solo (`Ball.apply_damping()`) | — | Desaceleração constante de 9,8 cm/s² até parar: a 50 cm/s, a bola rola cerca de 1,3 m |
| `space.damping = 0.9995` | Velocidade × 0,9995 por **segundo**: desprezível | O mesmo; é a única perda do giro fora dos contatos |
| Colisões | Atrito 0,8 e elasticidade 0,06 | Atrito 0,8 e elasticidade 1 |
| Limite | 90 cm/s por roda, em qualquer comando | 250 cm/s |

Nas colisões, o Pymunk multiplica os coeficientes dos dois corpos; os das paredes são atrito 0,5 e elasticidade 0,5. A restituição da bola é então 0,5 na parede e 0,06 no robô. Quando o árbitro para o jogo, `stop()` zera a velocidade dos robôs.

### De onde vêm os valores

| Valor | Fonte |
|---|---|
| Robô: lado de 7,5 cm; bola: 46 g e 42,7 mm | Regras VSSS de 2023 |
| Velocidade das rodas: 90 cm/s | Limite usado em um robô VSSS real por [Rodrigues et al. (2026)](https://doi.org/10.3390/robotics15090171) |
| Aceleração com prioridade | μ·g e 3·μ·g/L, com atrito da roda μ = 0,8, do [rSim](https://github.com/robocin/rSim) |
| Atrito de rolamento 0,01 (9,8 cm/s²) e restituição 0,5 na parede | rSim e FIRASim |
| Aceleração normal, restituição bola–robô e os outros atritos | Ajustes do simulador |

Nenhum deles foi medido em um robô nosso.

## `Field` ([field.py](field.py))

Cria as paredes e os cantos chanfrados e define as áreas lógicas (`goal_area_ally`, `goalkeeper_area_enemy` etc.), que não colidem e têm `contains(ponto)`.

## `Team` ([team.py](team.py))

Cria os três robôs de um time e os reposiciona com `reset_positions()`.

## `Stopwatch` ([timer.py](timer.py))

Cronômetro regressivo em tempo simulado, com pausa. Só anda quando `advance(dt)` é chamado, uma vez por passo; não lê o relógio do computador.
