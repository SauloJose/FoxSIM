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
| `--output` | Arquivo CSV | `experiments/results/batch.csv` |

> **As sementes não geram amostras independentes.** O único sorteio do simulador é a primeira saída, e as estratégias da pasta `intelligence` não sorteiam nada. Para um par de estratégias, só existem quatro partidas diferentes: duas saídas × dois lados. Repetir mais sementes repete as mesmas partidas, e uma média ou um teste estatístico sobre elas não teria sentido. Para obter variação, é preciso definir uma fonte de aleatoriedade, como ruído de percepção ou nas posições iniciais.

### Colunas

Os sufixos `_a` e `_b` indicam a **estratégia**, em qualquer lado do campo.

| Coluna | Significado |
|---|---|
| `match`, `seed`, `strategy_a`, `strategy_b` | Identificação da partida |
| `side_a` | Lado que A defende: `left` (azul) ou `right` (vermelho) |
| `goals_*` | Placar |
| `fouls_*` | Faltas **cometidas**: soma das três colunas seguintes |
| `penalties_*`, `free_kicks_*`, `goal_kicks_*` | Faltas cometidas, pela cobrança que causaram |
| `impasses` | Bolas livres e tiros de meta por impasse; não são faltas |
| `possession_*` | Fração da posse, de 0 a 1 |
| `possession_steps` | Passos em que algum time tinha a posse |
| `play_steps` | Passos com a bola em jogo |
| `steps`, `simulated_s` | Passos totais, com reinícios e intervalo, e o tempo simulado equivalente |
| `wall_s` | Tempo de execução da partida, sem a criação da simulação |

### Como a posse é medida

A cada passo com a bola em jogo:

1. Um time toca na bola quando a borda de um robô dele está a até 1 cm da borda da bola. É o critério do árbitro (`BALL_CONTACT_GAP`).
2. Se só um time toca na bola, a posse passa a ser dele.
3. Se os dois tocam, ou nenhum toca, a posse continua com quem a tinha.
4. A cada decisão do árbitro, a posse fica sem dono até o próximo toque.

`possession_a` é o número de passos com posse de A dividido por `possession_steps`. Os passos sem dono não entram na conta. A medida diz quem tocou por último, não quem controla a bola.

## Estudos de trajetória

Mantidos como referência, sem testes.

| Arquivo | Conteúdo | Dependências extras |
|---|---|---|
| [astar.py](astar.py) | A* em grade, com GPU | matplotlib, cupy, numba |
| [pidTrejetory.py](pidTrejetory.py) | Busca em grade e seguimento da trajetória com PID | matplotlib |
| [trajetory.py](trajetory.py) | Trajetória por campo vetorial com repulsão | matplotlib, scipy |
| [editor.py](editor.py) | Esboço de editor de código | PyQt6, pyqode |

As dependências extras não estão em `requirements.txt`.
