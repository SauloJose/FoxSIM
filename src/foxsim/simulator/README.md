# Simulador

O núcleo do FoxSIM: o mundo físico, os robôs e o árbitro. A estratégia fica fora daqui e chega como uma classe por time.

| Caminho | Responsabilidade |
|---|---|
| [simulation.py](simulation.py) | `Simulation`: cria tudo e conduz o ciclo do jogo |
| [objects/](objects/README.md) | Robô, bola, campo, time e cronômetro |
| [strategy.py](strategy.py) | Interface `Strategy` e a criação da estratégia de cada time |
| [rules/](rules/README.md) | Árbitro e posicionamento das cobranças |

[`main.py`](../../../main.py), na raiz do projeto, escolhe a classe de cada time, cria a `Simulation` e chama `run()`.

## Ciclo de um quadro

```text
run()
 ├─ handle_events()          teclado, mouse e janela
 ├─ update(dt)
 │   └─ _step(PHYSICS_DT)    repetido conforme o tempo acumulado
 │        ├─ step() da estratégia de cada time (só com a bola em jogo),
 │        │  ou position(), durante o posicionamento autônomo
 │        ├─ apply_motor_forces() em todos os robôs
 │        ├─ space.step(), limite e atrito da bola
 │        ├─ timer.advance()
 │        └─ arbitrator.evaluate() -> handle_arbitrator_decision()
 └─ render()
```

Essa ordem importa. A estratégia só define a velocidade desejada das rodas; os motores a convertem em força; o Pymunk resolve as colisões. O cronômetro anda e o árbitro avalia o resultado, também uma vez por passo.

## Tempo

O passo da estratégia, da física, do cronômetro e do árbitro é sempre `PHYSICS_DT` (1/60 s). O que varia com o FPS é quantos passos cabem em cada quadro, então a partida tem o mesmo ritmo em qualquer máquina que consiga acompanhar.

- `SIMULATION_SPEED` acelera ou desacelera o jogo. No padrão, 1,67, são 100 passos por segundo real.
- `MAX_STEPS_PER_FRAME` impede que uma máquina lenta acumule atraso.
- O cronômetro e as contagens do árbitro usam **tempo simulado**. Um período de 300 s são sempre 18.000 passos de bola em jogo. No ritmo padrão, eles passam em 3 minutos de relógio; com `SIMULATION_SPEED = 1.0`, em 5.
- Com o jogo pausado, nada avança.

## Coordenadas

Física, estratégia e árbitro usam centímetros, com origem no canto inferior esquerdo e y para cima.

| Elemento | x | y |
|---|---|---|
| Campo | 10 a 160 | 0 a 130 |
| Centro | 85 | 65 |
| Gol do Time A | 0 a 10 | 45 a 85 |
| Gol do Time B | 160 a 170 | 45 a 85 |

O Time A (azul) ataca para a direita; o Time B (vermelho), para a esquerda. Ângulos são em radianos, com 0 apontando para a direita e sentido anti-horário positivo. Pixels só existem na [interface](../ui/README.md).

## Estratégias

Toda estratégia implementa a interface `Strategy`: recebe um `TeamInfo` na criação e comanda os robôs em `step(robots, opponents, ball, dt)`. As listas trazem só os robôs em campo; use `id_robot` (0, 1 ou 2) para saber qual é cada um. `create_strategy()` confere se a classe recebida segue a interface e cria o objeto. O simulador não conhece mais nada da estratégia, então ela pode usar qualquer técnica. Na troca de lado do 2º tempo, ele cria as duas de novo, com o `TeamInfo` do novo lado. Passo a passo: [README principal](../../../README.md#criando-uma-estratégia).

`position(robots, opponents, ball, restart, dt)` é opcional e só é usado com o [posicionamento autônomo](rules/README.md#posicionamento-autônomo). `restart` é um `Restart`, com a marcação, o tempo restante e a posição e o ângulo de referência de cada robô.

## Usando a `Simulation`

A classe de cada time é passada na criação: `Simulation(blue_strategy=MyTeam, red_strategy=OtherTeam)`. Sem estratégia (`None`, o padrão), o time fica parado. `autonomous_positioning=True` ou `False` substitui `AUTONOMOUS_POSITIONING`, de `config.py`, nessa simulação.

| Método ou atributo | Uso |
|---|---|
| `run()` | Executa até a janela fechar |
| `update(dt)` | Avança o que cabe em `dt` segundos de relógio, multiplicado por `SIMULATION_SPEED` |
| `reset()` | Volta ao estado inicial sem recriar a simulação |
| `set_arbitrator_enabled(False)` | Testa situações sem as regras |
| `set_fullscreen(True)` | Entra em tela cheia |
| `handle_arbitrator_decision(d)` | Ponto de extensão para reagir ao árbitro |
| `ball`, `blue_team`, `red_team`, `arbitrator` | Estado da partida |

Para rodar sem janela, como fazem os testes, defina o driver de vídeo antes de importar:

```python
import os, sys
os.environ["SDL_VIDEODRIVER"] = "dummy"
sys.path.insert(0, "src")

from foxsim import Simulation
from intelligence.team import AggressiveTeam, DefensiveTeam

simulation = Simulation(blue_strategy=AggressiveTeam, red_strategy=DefensiveTeam)
simulation.game_started = True
simulation.arbitrator.start_match()
for _ in range(1000):
    simulation.update(0.01)
print(simulation.arbitrator.score, simulation.ball.position)
```

O cronômetro acompanha a simulação, então um laço rápido como esse também chega ao fim da partida mais cedo.

## Reprodutibilidade

`Simulation(..., seed=42)` cria o gerador de números aleatórios usado pelo árbitro. A mesma semente, com as mesmas estratégias e sem interferência do mouse ou do teclado, leva ao mesmo estado em cada passo, inclusive em processos separados.

- O árbitro sorteia o time que dá a **primeira saída** e a **variação de cada robô que ele coloca**: até ±1 cm em x e em y e até ±5° no ângulo. Assim, cada semente gera uma partida diferente. A bola fica sempre na marca exata.
- Com `Simulation(..., placement_noise=False)`, os robôs ficam nas posições exatas. Com as estratégias da pasta `intelligence`, que não sorteiam nada, restam então só duas partidas por par de estratégias e lado.
- Nada na partida depende do relógio do computador, do FPS nem do tamanho da janela.
- Se a sua estratégia usar números aleatórios, crie nela um `random.Random` com semente própria. Não use o gerador global nem o relógio.
- `reset()` não reinicia o gerador. As estratégias só são criadas de novo se os times já tiverem trocado de lado. Para repetir uma partida, crie outra `Simulation`.

## Onde mexer

| Quero… | Arquivo |
|---|---|
| Escolher a estratégia de cada time | [main.py](../../../main.py) |
| Adicionar um atalho de teclado | `Simulation._handle_key()` |
| Mudar massa, tamanho ou velocidade | [config.py](../config.py) |
| Ajustar o controle do robô | [objects/robot.py](objects/robot.py) |
| Criar uma regra | [rules/README.md](rules/README.md#criando-uma-regra) |
