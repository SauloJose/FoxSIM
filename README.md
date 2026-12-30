# ⚽ FoxSIM – Simulador de Futebol de Robôs

O **FoxSIM** é um simulador 2D de futebol de robôs (3 contra 3, inspirado na categoria **VSSS**) feito em Python. O foco é estudar **estratégia e coordenação de robôs autônomos**: a física, o árbitro e a interface já estão prontos, e você programa o comportamento do time em uma classe separada, que você entrega ao simulador.

![Tela principal do FoxSIM](docs/images/main-screen.png)

## Funcionalidades

- **Física com Pymunk:** robôs diferenciais movidos por força e torque, com colisões entre robôs, bola e paredes.
- **Estratégia externa:** cada time é comandado por uma classe sua, fora do simulador, escolhida no `main.py`.
- **Árbitro automático:** segue o regulamento IEEE VSSS 2023, com faltas, pênaltis, tiro de meta, bola livre, dois tempos e desempate.
- **Ritmo independente do FPS:** inteligência e física rodam em passos fixos.
- **Interface adaptável:** a janela se ajusta ao monitor e pode ir para tela cheia.
- **Debug visual:** alvos, orientação, velocidades e formas de colisão.

## Instalação

Funciona no **Windows** e no **Linux**, com **Python 3.11+**. Comece criando um ambiente virtual.

Windows (PowerShell):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

Linux:

```bash
python3 -m venv .venv
source .venv/bin/activate
```

No Ubuntu e no Debian, se o primeiro comando falhar, execute `sudo apt install python3-venv`. Com o ambiente ativo, os comandos seguintes são iguais nos dois sistemas.

### Só usar o simulador

Instale o pacote `foxsim` com o pip (é preciso ter o Git):

```bash
pip install git+https://github.com/SauloJose/FoxSIM.git
```

Depois, crie o seu `main.py` em qualquer pasta:

```python
from foxsim import Simulation, Strategy


class MyTeam(Strategy):
    def step(self, robots, opponents, ball, dt):
        for robot in robots:
            if robot.id_robot == 0:    # Goleiro: fica no gol, na altura da bola
                x = self.team.own_goal[0] + 6 * self.team.attack_sign
                target = (x, max(50, min(80, ball.y)))
            else:                      # Atacantes 1 e 2: vão à bola
                target = (ball.x, ball.y)
            v_l, v_r = robot.go_to_point(target, None, dt)
            robot.set_wheel_speeds(v_l, v_r)


if __name__ == "__main__":
    Simulation(blue_strategy=MyTeam, red_strategy=MyTeam).run()
```

O pacote traz só o simulador e a interface `Strategy`. Os times prontos da pasta `intelligence` ficam no repositório.

### Baixar o projeto completo

```bash
git clone https://github.com/SauloJose/FoxSIM.git
cd FoxSIM
pip install -r requirements.txt
python main.py
```

> O projeto usa `pygame-ce`. Se o `pygame` original estiver no mesmo ambiente, desinstale os dois e instale só o `pygame-ce`: eles ocupam a mesma pasta e entram em conflito.

## Controles

| Entrada | Ação |
|---|---|
| **Iniciar** / **Resetar** | Começa a partida / volta ao estado inicial |
| **F11** ou botão **Tela cheia** | Alterna a tela cheia (**Esc** também sai) |
| **P** | Pausa / continua |
| **D** | Liga o debug da estratégia |
| **Ctrl+1**, **2**, **3** | Escolhe quem aparece no debug: goleiro, atacante 1, atacante 2 |
| **Ctrl+4** | Seleciona ou limpa todos no debug |
| **C** | Mostra os objetos de colisão |

Quando o árbitro marca algo, uma faixa mostra a decisão e o motivo, e o jogo recomeça sozinho após 2 s. **Iniciar** durante a partida começa outra do zero.

### Com o jogo pausado

- **Arrastar um robô** com o botão esquerdo: reposiciona.
- **Botão direito em um robô**: gira 15°.
- **Clicar no campo**: move a bola para o ponto.

![Robô selecionado](docs/images/selected-robot.png)

## Debug visual

**Estratégia (D):** linha e alvo azuis para o Time A, vermelhos para o Time B; seta vermelha para a orientação; reta laranja para a velocidade desejada do robô e a velocidade real da bola.

![Debug da estratégia](docs/images/debug-strategy.png)

**Colisão (C):** os limites geométricos usados pelo Pymunk.

![Debug de colisão](docs/images/debug-collision.png)

## Estrutura

```text
FoxSIM/
├── main.py                    # Ponto de entrada: escolhe a estratégia de cada time
├── docs/                      # Documentação oficial (PDF) e imagens
├── intelligence/              # Estratégia dos robôs, programada fora do simulador
├── experiments/               # Partidas em lote, medições e estudos avulsos
├── pyproject.toml             # Descrição do pacote para o pip
├── src/foxsim/                # Pacote foxsim: simulador e interface
│   ├── config.py              # Constantes e parâmetros
│   ├── assets/                # Imagens do campo, dos robôs e da marca
│   ├── simulator/
│   │   ├── simulation.py      # Ciclo do jogo: eventos, passos fixos, render
│   │   ├── strategy.py        # Interface Strategy
│   │   ├── objects/           # Robô, bola, campo, time e cronômetro
│   │   └── rules/             # Árbitro e posicionamentos
│   └── ui/                    # Desenho da janela
└── tests/                     # Testes automatizados
```

## Documentação

A **[documentação oficial em PDF](docs/FoxSIM-Documentacao.pdf)** explica o projeto do início ao fim: instalação, uso, código, conexão com a estratégia e árbitro. Cada pasta também tem um README curto:

| Quero… | Leia |
|---|---|
| Criar e usar a minha estratégia | [Criando uma estratégia](#criando-uma-estratégia) |
| Mexer na estratégia que acompanha o projeto | [Inteligência](intelligence/README.md) |
| Entender o ciclo da simulação | [Simulador](src/foxsim/simulator/README.md) |
| Conhecer as regras aplicadas | [Árbitro](src/foxsim/simulator/rules/README.md) |
| Mexer no robô, na bola ou no campo | [Objetos](src/foxsim/simulator/objects/README.md) |
| Alterar a janela | [Interface](src/foxsim/ui/README.md) |
| Rodar partidas em lote e medições | [Experimentos](experiments/README.md) |
| Trocar imagens | [Assets](src/foxsim/assets/README.md) |
| Contribuir | [CONTRIBUTING](CONTRIBUTING.md) |

## Criando uma estratégia

Cada time é controlado por uma classe que herda de [`Strategy`](src/foxsim/simulator/strategy.py), a interface entre o simulador e o seu código.

**1. Escreva a classe.** Crie, por exemplo, `meu_time.py` na raiz do projeto e implemente `step()`, chamado a cada passo com a bola em jogo:

```python
from foxsim import Strategy


class MyTeam(Strategy):
    def step(self, robots, opponents, ball, dt):
        for robot in robots:
            if robot.id_robot == 0:    # Goleiro: fica no gol, na altura da bola
                x = self.team.own_goal[0] + 6 * self.team.attack_sign
                target = (x, max(50, min(80, ball.y)))
            else:                      # Atacantes 1 e 2: vão à bola
                target = (ball.x, ball.y)
            v_l, v_r = robot.go_to_point(target, None, dt)
            robot.set_wheel_speeds(v_l, v_r)
```

Os dados do time ficam em `self.team`: `name`, `attack_sign`, `own_goal`, `enemy_goal` e `robots`.

O exemplo dá uma ordem diferente ao goleiro usando `id_robot`. Veja mais em [Comandando cada robô](#comandando-cada-robô).

**2. Escolha a classe de cada time** em [`main.py`](main.py). Passe a classe, sem parênteses; o simulador cria o objeto:

```python
from foxsim import Simulation
from intelligence.team import DefensiveTeam
from meu_time import MyTeam

if __name__ == "__main__":
    simulation = Simulation(
        blue_strategy=MyTeam,
        red_strategy=DefensiveTeam,
    )
    simulation.run()
```

Mantenha no arquivo a linha que adiciona `src` ao `sys.path`; ela só é dispensável com o pacote instalado. Os dois times podem usar a mesma classe, e `None` deixa um time parado.

**3. Execute** `python main.py`.

A pasta [`intelligence`](intelligence/README.md) traz três times prontos: `AggressiveTeam`, `BalancedTeam` e `DefensiveTeam`.

**Código em outro projeto.** Com o pacote [instalado pelo pip](#só-usar-o-simulador), o seu script fica em qualquer pasta e só precisa de `from foxsim import Simulation, Strategy`.

O [capítulo 7 da documentação](docs/FoxSIM-Documentacao.pdf) lista tudo o que a estratégia pode ler e comandar.

### Comandando cada robô

Cada robô se identifica por dois atributos:

| Robô | `robot.id_robot` | `robot.role` |
|---|---|---|
| Goleiro | `0` | `"goalkeeper"` |
| Atacante 1 | `1` | `"attacker1"` |
| Atacante 2 | `2` | `"attacker2"` |

Os números são os mesmos nos dois times: `robots` tem os seus robôs e `opponents`, os adversários. Um robô pode sair de campo, então identifique-o por `id_robot`, e não pela posição na lista (`robots[1]` nem sempre é o atacante 1).

**A mesma velocidade para todos:** `for robot in robots: robot.set_wheel_speeds(20, 20)`.

**Uma velocidade para cada um:**

```python
class FixedSpeeds(Strategy):
    # Número do robô: (roda esquerda, roda direita), em cm/s
    SPEEDS = {0: (0, 0), 1: (20, 20), 2: (15, -15)}

    def step(self, robots, opponents, ball, dt):
        for robot in robots:
            robot.set_wheel_speeds(*self.SPEEDS[robot.id_robot])
```

**Um comportamento e uma informação para cada um.** Guarde os dados em dicionários com o `id_robot` como chave. Aqui, cada robô tem a sua função e um contador do tempo perto da bola:

```python
class RoleTeam(Strategy):
    def __init__(self, team):
        super().__init__(team)
        self.behaviors = {0: self.keep, 1: self.attack, 2: self.support}
        self.time_near_ball = {robot.id_robot: 0.0 for robot in team.robots}

    def step(self, robots, opponents, ball, dt):
        for robot in robots:
            near = robot.distance_to(ball.x, ball.y) < 12
            self.time_near_ball[robot.id_robot] += dt if near else 0.0

            target = self.behaviors[robot.id_robot](robot, ball)
            v_l, v_r = robot.go_to_point(target, None, dt, allow_reverse=True)
            robot.set_wheel_speeds(v_l, v_r)

    def keep(self, robot, ball):
        x = self.team.own_goal[0] + 6 * self.team.attack_sign
        return x, max(50, min(80, ball.y))

    def attack(self, robot, ball):
        return ball.x, ball.y

    def support(self, robot, ball):
        return max(30, min(140, ball.x - 30 * self.team.attack_sign)), 65
```

## Configuração

Os parâmetros ficam em [`src/foxsim/config.py`](src/foxsim/config.py). Os mais usados:

| Constante | Significado | Padrão |
|---|---|---|
| `TIMER_PARTY` | Duração de cada um dos dois tempos (s simulados) | 300 |
| `ALLOW_DRAW` | Aceita empate; `False` leva a prorrogação e pênaltis | `True` |
| `SIMULATION_SPEED` | Ritmo de exibição (1.0 = tempo real); não muda a duração simulada | 1.67 |
| `ROBOT_MAX_SPEED` | Velocidade máxima do robô (cm/s) | 35 |
| `FPS` | Limite de quadros por segundo | 100 |

O tamanho da janela é escolhido pelo monitor. Para fixá-lo, defina `FOXSIM_UI_SCALE` (de 1.0 a 3.0):

```powershell
# Windows (PowerShell)
$env:FOXSIM_UI_SCALE = "1.3"; python main.py
```

```bash
# Linux
FOXSIM_UI_SCALE=1.3 python main.py
```

## Testes

```bash
python -m unittest discover -s tests -v
```

Os testes não abrem janela. Os da estratégia que acompanha o projeto rodam à parte: `python -m unittest discover -s intelligence/tests`.

## Próximos passos

- Envio dos comandos aos robôs por Protobuf, usando a mesma interface `Strategy`.
- Integração com o VSSS Vision para controle e visão computacional.

## Contribuindo

Contribuições são bem-vindas. Faça um fork, crie uma branch, rode os testes e abra um pull request. O [guia de contribuição](CONTRIBUTING.md) mostra onde cada tipo de mudança deve ficar.

## Licença

Este projeto está licenciado sob a MIT License.

## Contato

Se tiver dúvidas ou sugestões, entre em contato:
- **Email**: saulo-jose12@hotmail.com
- **GitHub**: [GN0MI0](https://github.com/SauloJose)
- **Instagram**: [sauloj.almeida](https://www.instagram.com/sauloj.almeida/)
