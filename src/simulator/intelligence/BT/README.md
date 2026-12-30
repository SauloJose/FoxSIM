# Estratégia com Behavior Trees

Cada robô tem a sua árvore, executada a cada passo da simulação. Os três robôs de um time compartilham um `Blackboard`, a leitura tática do jogo.

| Arquivo | Conteúdo |
|---|---|
| [strategies.py](strategies.py) | Monta as árvores e define os perfis. **Comece por aqui** |
| [bt_conditions.py](bt_conditions.py) | Perguntas sobre o jogo; não comandam o robô |
| [bt_actions.py](bt_actions.py) | Comportamentos que comandam as rodas |
| [blackboard.py](blackboard.py) | Papéis, fase do jogo, mira e previsão da bola |
| [bt_core.py](bt_core.py) | `Node`, `Status`, `Selector` e `Sequence` |

## Como uma árvore decide

Todo nó implementa `tick(robot, ball, team, enemy_team, dt)` e devolve `SUCCESS`, `FAILURE` ou `RUNNING`.

- **`Selector`** (prioridade): tenta os filhos em ordem e para no primeiro que não falhar.
- **`Sequence`** (se… então…): executa os filhos em ordem e para no primeiro que não tiver sucesso.

A ordem importa: um ramo que retorna `RUNNING` impede os seguintes de rodar naquele passo.

## Árvores atuais

```text
Goleiro                                Atacantes
1. Travado? -> sai do travamento       1. Travado? -> sai do travamento
2. Bola presa ao alcance? -> gira      2. É o principal?
3. Chute vindo? -> vai ao ponto           2.1 Bola presa ao alcance? -> gira
4. Bola lenta na área? -> afasta          2.2 Alinhado? -> conduz ao gol
5. Fecha o ângulo sobre a linha           2.3 Posiciona-se atrás da bola
                                       3. Time defendendo? -> cobre o gol
                                       4. Apoia para o rebote
```

A1 e A2 usam a mesma árvore. O papel de principal é dinâmico: fica com quem chega primeiro à bola.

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
| `intercepts` | Ponto de encontro previsto com a bola, por atacante |
| `advance(x)` | Avanço em cm: −75 é o próprio fundo, +75 o adversário |

Use `advance()` e `x_at()` em vez de comparar `x` diretamente: assim a mesma lógica vale para os dois lados.

## Perfis

`StrategyManager(profile=...)` aceita `aggressive`, `balanced` e `defensive`. Eles mudam decisões (distância do apoio, cobertura, tolerância do chute), não a velocidade máxima dos robôs. Os valores estão em `PROFILES`, e cada time escolhe o seu em `Simulation._create_strategies()`.

## Criando a sua estratégia

**Trocar um comportamento.** Escreva uma ação:

```python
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

**Usar no jogo.** Injete a fábrica em `Simulation._create_strategies()`:

```python
StrategyManager(
    profile="balanced",
    factory=MyStrategy(enemy_goal_pos=MID_GOALAREA_E, ally_goal_x=MID_GOALAREA_A[0]),
)
```

Dê estratégias diferentes aos dois times para compará-las. Crie uma instância de `TeamStrategy` por time, pois cada uma guarda um `Blackboard`.

`bt_actions.py` e `bt_conditions.py` ainda trazem blocos da versão anterior (`SimplePushToGoalNode`, `PotentialFieldAvoidNode`, `IsClosestToBall` e outros), fora das árvores atuais mas prontos para uso. A matemática deles está em [explain.md](explain.md).

## Cuidados

- Comande com `drive()` ou `robot.go_to_point()` + `robot.set_wheel_speeds()`; assim o alvo aparece no debug.
- Não escreva em `robot.body.velocity`: isso anula a resposta às colisões.
- Guarde estado em `self` apenas em nós usados por um único robô. O que é do time vai no `Blackboard`.
- Teste com os gols invertidos: a estratégia precisa funcionar para os dois lados.
- Dois jogadores de linha na própria área é infração.
