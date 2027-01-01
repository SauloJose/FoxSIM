# Inteligência

A estratégia dos times, feita com Behavior Trees. Fica fora do simulador, que a controla pela interface `Strategy`, implementada em [team.py](team.py). Veja o [README principal](../README.md#criando-uma-estratégia). Cada robô tem a sua árvore, executada a cada passo da simulação. Os três robôs de um time compartilham um `Blackboard`, a leitura tática do jogo.

O **[guia técnico em PDF](FoxSIM-Inteligencia.pdf)** explica cada parte com figuras e fórmulas. Este README é a referência rápida.

| Arquivo | Conteúdo |
|---|---|
| [team.py](team.py) | Times prontos: `AggressiveTeam`, `BalancedTeam` e `DefensiveTeam` |
| [strategies.py](strategies.py) | Monta as árvores e define os perfis. **Comece por aqui** |
| [bt_conditions.py](bt_conditions.py) | Perguntas sobre o jogo; não comandam o robô |
| [bt_actions.py](bt_actions.py) | Comportamentos que comandam as rodas |
| [blackboard.py](blackboard.py) | Papéis, fase do jogo, mira e previsão da bola |
| [bt_core.py](bt_core.py) | `Node`, `Status`, `Selector` e `Sequence` |
| [classic_nodes.py](classic_nodes.py) | Nós da versão anterior, fora das árvores atuais |

## Como uma árvore decide

Todo nó implementa `tick(robot, ball, team, enemy_team, dt)` e devolve `SUCCESS`, `FAILURE` ou `RUNNING`.

- **`Selector`** (prioridade): tenta os filhos em ordem e para no primeiro que não falhar.
- **`Sequence`** (se… então…): executa os filhos em ordem e para no primeiro que não tiver sucesso.

O `tick()` recebe:

| Argumento | Conteúdo |
|---|---|
| `robot` | O robô que está decidindo |
| `ball` | A bola (`x`, `y`, `body.velocity`) |
| `team`, `enemy_team` | Robôs ativos de cada lado; `team` inclui o próprio `robot` |
| `dt` | Duração do passo, 1/60 s |

A ordem importa: um ramo que retorna `RUNNING` impede os seguintes de rodar naquele passo.

## Árvores atuais

```text
Goleiro                                Atacantes
1. Travado? -> sai do travamento       1. Dentro da própria área? -> sai dela
2. Bola presa ao alcance? -> gira      2. Travado? -> sai do travamento
3. Chute vindo? -> vai ao ponto        3. É o principal?
4. Bola lenta na área? -> afasta          3.1 Bola presa ao alcance? -> gira
5. Fecha o ângulo sobre a linha           3.2 Alinhado? -> conduz ao gol
                                          3.3 Posiciona-se atrás da bola
                                       4. Time defendendo? -> cobre o gol
                                       5. Apoia para o rebote
```

A1 e A2 usam a mesma árvore. O papel de principal é dinâmico: fica com quem chega primeiro à bola.

## Posicionamento nas marcações

Com `AUTONOMOUS_POSITIONING`, `BehaviorTreeTeam.position()` leva cada robô à sua referência, contornando a bola. As árvores não rodam nesse momento. Os robôs não desviam uns dos outros: se dois se travarem, o time pode passar dos 8 s e receber um cartão. Para mudar isso, sobrescreva `position()` na sua classe.

## Nós disponíveis

**Condições** (`SUCCESS` ou `FAILURE`, sem comandar o robô):

| Nó | Pergunta |
|---|---|
| `IsPrimaryAttacker` | Sou eu quem disputa a bola? |
| `IsTeamDefending` | A bola ameaça o nosso campo? |
| `IsAlignedToShoot` | Estou atrás da bola e na direção do ataque? |
| `IsBallTrapped` | A bola está presa em um canto ou no fundo, ao meu alcance? |
| `IsStuck` | Recebo comando mas não saio do lugar? |
| `IsShotIncoming` | A bola vai cruzar a linha do goleiro na altura do gol? |
| `IsInsideOwnArea` | O robô de linha invadiu a própria área? |
| `IsBallClearable` | O goleiro pode sair para afastar a bola com segurança? |

**Ações** (comandam as rodas):

| Nó | Comportamento |
|---|---|
| `ApproachBallNode` | Vai para trás da bola, contornando-a se preciso, e chega virado para o chute |
| `ShootNode` | Conduz a bola na direção de ataque |
| `CoverDefenseNode` | Fecha a linha entre a bola e o gol, fora da área |
| `SupportReboundNode` | Acompanha o ataque pelo lado oposto ao da bola |
| `SpinClearanceNode` | Gira no lugar para rebater a bola |
| `EscapeStuckNode` | Sai de um travamento |
| `LeaveAreaNode` | Robô de linha: sai da própria área |
| `GuardGoalNode` | Goleiro: fecha o ângulo sobre a linha, de lado para o campo |
| `SaveShotNode` | Goleiro: vai ao ponto em que o chute vai cruzar |
| `ClearBallNode` | Goleiro: empurra a bola para longe |

Para posicionar um robô em um ponto, herde de `HoldPositionNode` e implemente só `target(robot)`: a base já desvia dos outros robôs e, na chegada, encara a bola. Funções prontas: `drive()`, `along_axis()`, `avoid_robots()`, `face()` e `clamp_to_field()`.

## Blackboard

O primeiro nó de cada árvore, `UpdateBlackboard`, atualiza o quadro uma vez por ciclo. Campos disponíveis:

| Campo | Significado |
|---|---|
| `primary_id` | Atacante que disputa a bola |
| `defending` | O time está defendendo? |
| `aim` | Ponto do gol com a linha de chute mais livre |
| `attack_direction` | Direção em que a bola deve ser levada |
| `clear_direction` | Direção das rebatidas por giro |
| `ball_trapped` | Bola em um canto ou na linha de fundo |
| `outside_area(x, y)` | Ponto mais próximo em que um robô de linha cabe fora da própria área |
| `route_around_area(robot, x, y)` | Próximo trecho até o ponto, contornando a própria área |
| `support_side` | Lado do apoio: +1 acima do centro, −1 abaixo |
| `intercepts` | Ponto de encontro previsto com a bola, por atacante |
| `advance(x)` | Avanço em cm: −75 é o próprio fundo, +75 o adversário |

Use `advance()` e `x_at()` em vez de comparar `x` diretamente: assim a mesma lógica vale para os dois lados.

## Perfis

`StrategyManager(profile=...)` aceita `aggressive`, `balanced` e `defensive`. Eles mudam decisões (distância do apoio, cobertura, tolerância do chute), não a velocidade máxima dos robôs. Os valores estão em `PROFILES`:

| Campo | Significado | aggressive | balanced | defensive |
|---|---|---|---|---|
| `support_depth` | Distância do apoio até a bola (cm) | 20 | 26 | 38 |
| `support_limit` | Avanço máximo do apoio (cm) | 48 | 40 | 15 |
| `cover_depth` | Distância da cobertura até a bola (cm) | 22 | 26 | 32 |
| `shot_tolerance` | Desalinhamento aceito no chute (graus) | 34 | 28 | 24 |

Cada perfil tem uma classe em [team.py](team.py): `AggressiveTeam`, `BalancedTeam` e `DefensiveTeam`. A de cada time é escolhida em [`main.py`](../main.py).

## Criando a sua estratégia

**Trocar um comportamento.** Escreva uma ação em um arquivo seu, como `my_strategy.py`, nesta pasta:

```python
from .blackboard import CENTER_Y
from .bt_actions import drive
from .bt_core import Node, Status
from .strategies import TeamStrategy


class GoToCenter(Node):
    def __init__(self, board):
        self.board = board

    def tick(self, robot, ball, team, enemy_team, dt):
        drive(robot, self.board.x_at(0.0), CENTER_Y, dt)
        return Status.RUNNING
```

**Trocar a árvore.** Herde de `TeamStrategy` e sobrescreva só o que mudar:

```python
class MyStrategy(TeamStrategy):
    def _support_branch(self, profile):
        return GoToCenter(self.board)
```

**Usar no jogo.** No fim do seu arquivo, crie a classe que o simulador vai usar:

```python
from .team import BehaviorTreeTeam


class MyTeam(BehaviorTreeTeam):
    profile = "balanced"
    tree_class = MyStrategy
```

Depois, em [`main.py`](../main.py), importe a classe e entregue-a a um dos times:

```python
from intelligence.my_strategy import MyTeam

simulation = Simulation(blue_strategy=MyTeam, red_strategy=DefensiveTeam)
```

Dê estratégias diferentes aos dois times para compará-las. `BehaviorTreeTeam` já cria uma instância por time.

## Nós clássicos

[classic_nodes.py](classic_nodes.py) guarda os nós da versão anterior (`SimplePushToGoalNode`, `PotentialFieldAvoidNode`, `IsClosestToBall` e outros). Eles seguem o mesmo contrato e podem ser usados em qualquer árvore. A matemática está em [classic-strategy-math.md](classic-strategy-math.md).

## Cuidados

- Comande com `drive()` ou `robot.go_to_point()` + `robot.set_wheel_speeds()`; assim o alvo aparece no debug.
- Passe `angle` a `drive()` quando a orientação na chegada importar, e só para o destino final: em um ponto de desvio, ou em um alvo que anda com a bola, ela faria o robô curvar à toa. Se frente e traseira servirem nos dois sentidos, use `along_axis()` para escolher a menor curva.
- Não escreva em `robot.body.velocity`: isso anula a resposta às colisões.
- Guarde estado em `self` apenas em nós usados por um único robô. O que é do time vai no `Blackboard`.
- Teste com os gols invertidos: a estratégia precisa funcionar para os dois lados.
- Um segundo defensor na própria área, com a bola nela, é pênalti; dois atacantes na área adversária é tiro de meta. Por isso os robôs de linha não entram na própria área, que fica com o goleiro: nas suas ações, use `drive_outside_area()` em vez de `drive()`. Veja as [regras](../src/foxsim/simulator/rules/README.md).

## Depurando

Com a partida aberta, pressione **D** e **Ctrl+4** para ver o alvo e a velocidade desejada de cada robô. Pause com **P**, arraste robôs e bola para montar a situação e continue. Os testes estão em [tests/test_intelligence.py](tests/test_intelligence.py): `python -m unittest discover -s intelligence/tests`.

## Usando em outro projeto

A pasta depende de `numpy` e das constantes do campo e do robô em `src/foxsim/config.py`, importadas de `foxsim.config`. Você pode movê-la para outro lugar, inteira e com o mesmo nome, desde que a pasta que a contém esteja no `sys.path` do seu script.
