# Núcleo da simulação

A classe `Simulation` ([simulation.py](simulation.py)) reúne janela, física, times, estratégia e árbitro. `src/main.py` só a instancia e chama `run()`.

## Ciclo de um quadro

```text
run()
 ├─ handle_events()          teclado, mouse e janela
 ├─ update(dt)
 │   ├─ _step(PHYSICS_DT)    repetido conforme o tempo acumulado
 │   │    ├─ tick() da Behavior Tree de cada robô (só com a bola em jogo)
 │   │    ├─ apply_motor_forces()
 │   │    └─ space.step(), limite e atrito da bola
 │   └─ arbitrator.evaluate(dt) -> handle_arbitrator_decision()
 └─ render()
```

O passo é sempre `PHYSICS_DT` (1/60 s). O que varia com o FPS é quantos passos cabem em cada quadro, então a partida tem o mesmo ritmo em qualquer máquina que consiga acompanhar. `MAX_STEPS_PER_FRAME` impede que uma máquina lenta acumule atraso, e `SIMULATION_SPEED` acelera ou desacelera o jogo. O cronômetro usa tempo real.

## Métodos úteis

| Método | Uso |
|---|---|
| `reset()` | Volta ao estado inicial sem recriar a simulação |
| `set_arbitrator_enabled(False)` | Testa situações sem intervenção das regras |
| `set_fullscreen(True)` | Entra em tela cheia |
| `handle_arbitrator_decision(d)` | Ponto de extensão para reagir ao árbitro |

## Árbitro

[rules/rules.py](rules/rules.py) contém `Arbitrator`, os estados `HALT`, `STOP` e `GAME_ON` e o enum `Decisions`. Estão ativos: gol, fim de tempo, bola presa por 5 s e dois jogadores de linha na própria área. Laterais, escanteios, empurrões e robôs travados têm decisão ou método reservado, mas ainda não são detectados.

## Código legado

`collision/`, `game_logic.py` e `simUtils.py` pertencem ao motor de física anterior ao Pymunk e não são usados por `Simulation`. Em `intelligence/`, o mesmo vale para `basicControl.py`, `errt.py`, `core/` e `logic/`.
