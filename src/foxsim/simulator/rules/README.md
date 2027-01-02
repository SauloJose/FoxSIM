# Árbitro

Árbitro automático baseado no [regulamento oficial IEEE VSSS 2023](https://lars-larc2024.ucsp.edu.pe/rules/regrasVSS23.pdf). Os números entre parênteses são as regras do documento.

| Arquivo | Conteúdo |
|---|---|
| [rules.py](rules.py) | Estados, detecção das regras, tempo e desempate |
| [placement.py](placement.py) | Posição da bola e dos robôs em cada reinício |
| [positioning.py](positioning.py) | Posicionamento autônomo: espera, limite de 8 s e colocação automática |

## O que é marcado

| Situação | Decisão |
|---|---|
| Bola passa **inteira** pela linha do gol (8.1) | Gol; saída de quem sofreu |
| Dois defensores na própria área, com a bola nela (9.3) | Pênalti |
| Dois atacantes na área adversária (9.2, 14) | Tiro de meta |
| Goleiro com a bola por 10 s, sem disputa (9.1) | Pênalti |
| Empurrar o goleiro na área dele, sem disputa de bola (14) | Tiro de meta |
| Empurrar um adversário sem a bola entre os dois (9.1) | Tiro livre; pênalti se for na própria área |
| Bola sem progresso por 10 s na área (14) | Tiro de meta |
| Bola sem progresso por 10 s fora da área (15) | Bola livre no quadrante |

Detalhes que mudam a marcação:

- Qualquer parte do robô dentro da área conta, e a área inclui o arco.
- O segundo robô só comete falta se tocar na bola ou em outro robô, e nunca se tiver sido empurrado para dentro.
- Sem disputa, o pênalti por dois defensores espera a bola sair da área. Se o ataque marcar, vale o gol.
- Goleiro é o robô há mais tempo na própria área (3.2.3), não necessariamente o de papel `GOALKEEPER`.

Em `Decisions`, `ALLY` ou `ENEMY` no nome indica o time **beneficiado**.

## Andamento da partida

Dois períodos de 5 minutos, com a primeira saída sorteada e a segunda do outro time (6 e 7). No 2º tempo os times trocam de lado: gols, áreas, posições de saída e `TeamInfo` das estratégias acompanham a troca, que vale até o fim da partida. `SWAP_SIDES_AT_HALFTIME = False` a desliga. O placar continua sendo de cada time. Com `ALLOW_DRAW = False`, o empate leva a prorrogação de 3 minutos, três pênaltis por time, cobranças alternadas até a quinta e gol de ouro (8.2).

Ao colocar um robô, o árbitro soma à posição e ao ângulo uma pequena variação sorteada com a semente da partida (`PLACEMENT_NOISE_CM` e `PLACEMENT_NOISE_DEG`), como acontece quando uma pessoa o coloca. A bola e as referências do posicionamento autônomo são exatas.

Após cada decisão o jogo fica em `STOP` por `RESTART_DELAY` segundos e recomeça sozinho. Os tempos ficam em [config.py](../../config.py) e são contados em tempo simulado, como o cronômetro.

## Posicionamento autônomo

Desligado por padrão. Com `AUTONOMOUS_POSITIONING = True`, os times que implementam `Strategy.position()` levam os próprios robôs às posições de `placement.py` (4.1):

1. O árbitro coloca a bola na marca. Os robôs ficam onde estão.
2. A cada passo, `position()` é chamado no lugar de `step()`. O cronômetro da partida fica parado, e uma pausa congela também os 8 s.
3. Um time está pronto quando todos os seus robôs em campo estão parados a até `POSITIONING_TOLERANCE` (4 cm) da referência. Com os dois prontos, o jogo recomeça.
4. Aos 8 s simulados (`POSITIONING_TIME`), o time que falta recebe um cartão amarelo e só os robôs dele são colocados.
5. A bola volta à marca se tiver sido empurrada, e isso é registrado.

Um time sem `position()`, ou sem estratégia, é colocado pelo árbitro assim que o lugar de cada robô está livre, e não recebe cartão. Se nenhum time tiver `position()`, vale a pausa de sempre. O início de cada período e a disputa de pênaltis são sempre automáticos.

Se um robô estiver sobre a marca, a bola não colide com ninguém até ele sair.

O árbitro guarda, por time e até a próxima partida: `yellow_cards`, `positioning_times` (segundos de cada marcação) e `ball_pushes`.

### Diferenças para o regulamento

| Regra | No simulador |
|---|---|
| 4.1: dá cartão a qualquer time fora de posição em 8 s | Um time sem `position()` não recebe cartão |
| 4.1: o juiz não deve punir um robô que está claramente terminando de se posicionar | O limite é rígido |
| 4.1: depois do cartão, o posicionamento é manual | O árbitro coloca os robôs |
| 4.1: a reincidência leva ao cartão vermelho | Os amarelos são só contados; não há expulsão |
| 7, 12: quem ataca escolhe posições livres | Cada robô tem uma referência fixa |
| 10: a saída falsa é punida | A bola empurrada só volta à marca |
| 13, 14: o goleiro encosta na linha do gol; um adversário toca a linha central no tiro de meta | A tolerância de 4 cm, sem exigir o ângulo, não garante esses contatos |
| 15: na bola livre, uma pessoa não pode reposicionar os robôs | O time atrasado é colocado pelo árbitro |

## Interpretações

O regulamento deixa alguns critérios ao juiz. Os valores adotados são constantes no início de `rules.py`:

- **Empurrão:** contato contínuo por 1 s, com comando contra o adversário. Se os dois se empurram, segue o jogo.
- **Impasse:** a bola não sai de um raio de 6 cm.
- **Bloqueio do goleiro:** as regras 9.1, 9.2 e 14 pedem punições diferentes. O árbitro usa tiro de meta quando há empurrão e não marca bloqueio parado.

Pausas são menores que as oficiais: sem o posicionamento autônomo, 2 s para reposicionar (até 8 s na regra) e 5 s de intervalo (8 min).

## Fora do escopo

- **Não acontecem na simulação:** tombamento e posicionamento manual.
- **Não detectada:** saída falsa.
- **Dependem de pessoas:** cartões por conduta, substituições, tempo técnico, desafios e W.O.
- **Não detectada:** bola retida por jogador de linha. Se ela ficar parada, vira impasse.

## Criando uma regra

1. Se precisar de uma decisão nova, inclua-a em `Decisions`, trate-a em `apply_decision()` e dê a ela um texto em `Interface._arbitrator_status()`.
2. Escreva um método `_check_*` que devolva `self._decide(...)` ou `None`.
3. Chame-o em `_check_rules()`; a ordem é a prioridade.
4. Cubra o caso marcado e o caso legal em `tests/test_arbitrator.py`.
