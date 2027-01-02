# Experimentos

Scripts que usam o simulador para gerar dados, e estudos antigos de trajetória. O simulador não importa nada daqui.

## Partidas em lote ([batch.py](batch.py))

Roda partidas completas sem janela, sem desenhar e sem limite de FPS, com o árbitro ligado:

```bash
python experiments/batch.py --a intelligence.team:AggressiveTeam --b intelligence.team:DefensiveTeam --matches 2 --seed 0 --swap-sides
```

| Opção | Significado | Padrão |
|---|---|---|
| `--a`, `--b` | Estratégia de cada time, como `pacote.modulo:Classe`, ou `none` | `AggressiveTeam`, `DefensiveTeam` |
| `--matches` | Número de partidas | 10 |
| `--seed` | Semente da primeira; as seguintes somam 1 | 0 |
| `--swap-sides` | Joga cada semente duas vezes, com A à esquerda e depois à direita. Exige número par | desligado |
| `--autonomous-positioning` | Liga o [posicionamento autônomo](../src/foxsim/simulator/rules/README.md#posicionamento-autônomo) | valor de `config.py` |
| `--output` | Arquivo CSV | `experiments/results/batch.csv` |

> **Cada semente gera uma partida diferente.** A semente sorteia a primeira saída e uma pequena variação na posição e no ângulo de cada robô que o árbitro coloca (±1 cm e ±5°). Use várias sementes para comparar estratégias. As duas partidas de uma semente com `--swap-sides` usam o mesmo sorteio, então analise-as como um par. Com `PLACEMENT_NOISE = False`, só existem quatro partidas por par de estratégias.

### Colunas

Os sufixos `_a` e `_b` indicam a **estratégia**, em qualquer lado do campo.

| Coluna | Significado |
|---|---|
| `match`, `seed`, `strategy_a`, `strategy_b` | Identificação da partida |
| `side_a` | Lado que A defende no 1º tempo: `left` (azul) ou `right` (vermelho). No 2º tempo os times trocam |
| `goals_*` | Placar |
| `fouls_*` | Faltas **cometidas**: soma das três colunas seguintes |
| `penalties_*`, `free_kicks_*`, `goal_kicks_*` | Faltas cometidas, pela cobrança que causaram |
| `impasses` | Bolas livres e tiros de meta por impasse; não são faltas |
| `possession_*` | Fração da posse, de 0 a 1 |
| `possession_steps` | Passos em que algum time tinha a posse |
| `play_steps` | Passos com a bola em jogo |
| `steps`, `simulated_s` | Passos totais, com reinícios e intervalo, e o tempo simulado equivalente |
| `wall_s` | Tempo de execução da partida, sem a criação da simulação |
| `autonomous_positioning` | 1 se algum time se posicionou sozinho |
| `yellow_cards_*` | Cartões por passar dos 8 s |
| `positioning_s_*` | Média de segundos até o time ficar pronto; conta 8 s quando passou do limite. Vazia sem posicionamento autônomo |
| `ball_pushes` | Marcações em que a bola foi empurrada e voltou à marca |

### Como a posse é medida

A cada passo com a bola em jogo:

1. Um time toca na bola quando a borda de um robô dele está a até 1 cm da borda da bola. É o critério do árbitro (`BALL_CONTACT_GAP`).
2. Se só um time toca na bola, a posse passa a ser dele.
3. Se os dois tocam, ou nenhum toca, a posse continua com quem a tinha.
4. A cada decisão do árbitro, a posse fica sem dono até o próximo toque.

`possession_a` é o número de passos com posse de A dividido por `possession_steps`. Os passos sem dono não entram na conta. A medida diz quem tocou por último, não quem controla a bola.

## Medições

Precisam de duas bibliotecas a mais: `pip install -r experiments/requirements.txt`. Os CSV e as figuras (PNG e PDF, em inglês) ficam em `experiments/results/`. A pasta é ignorada pelo git: os resultados não são publicados.

| Script | O que mede |
|---|---|
| [performance.py](performance.py) (E1) | Passos por segundo, fator de tempo real e pico de memória, em 10 processos, um de cada vez |
| [determinism.py](determinism.py) (E2) | Maior diferença da posição final entre 30 processos com a mesma semente |
| [referee.py](referee.py) (E3) | Decisões do árbitro em 3.200 situações sorteadas: metade deve ser marcada, metade é legal |

- E1 e E2 jogam uma partida completa de `AggressiveTeam` contra `DefensiveTeam`, com o árbitro ligado e a semente 0.
- **Fator de tempo real:** tempo simulado dividido pelo tempo de execução. A criação da simulação não entra na conta.
- **Memória:** pico da memória residente do processo inteiro, com o Python e as bibliotecas.
- **E2:** além da posição final, compara um SHA-256 do estado de todos os corpos em todos os passos.
- **E3:** cada regra é testada com os dois times e antes e depois da troca de lado. Os robôs são postos na situação e não andam; o resultado fica em `e3_referee.csv`.
- `e1_machine.csv` e `e2_machine.csv` registram o processador, as versões e a carga do processador antes de medir. No E1, feche os outros programas: a carga reduz o desempenho medido.
- `--autonomous-positioning` mede com o posicionamento autônomo; os arquivos ganham o sufixo `_autonomous`.
- `--plot-only` refaz as figuras a partir dos CSV.

## Estudos de trajetória

Mantidos como referência, sem testes.

| Arquivo | Conteúdo | Dependências extras |
|---|---|---|
| [astar.py](astar.py) | A* em grade, com GPU | matplotlib, cupy, numba |
| [pidTrejetory.py](pidTrejetory.py) | Busca em grade e seguimento da trajetória com PID | matplotlib |
| [trajetory.py](trajetory.py) | Trajetória por campo vetorial com repulsão | matplotlib, scipy |
| [editor.py](editor.py) | Esboço de editor de código | PyQt6, pyqode |

As dependências extras não estão em `requirements.txt`.
