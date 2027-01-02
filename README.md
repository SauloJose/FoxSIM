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

Requer **Python 3.11+**. Use um ambiente virtual: `python -m venv .venv` e depois `.\.venv\Scripts\Activate.ps1` no Windows ou `source .venv/bin/activate` no Linux/macOS.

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
            v_l, v_r = robot.go_to_point((ball.x, ball.y), None, dt)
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
├── experiments/               # Estudos avulsos, fora do simulador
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
            v_l, v_r = robot.go_to_point((ball.x, ball.y), None, dt)
            robot.set_wheel_speeds(v_l, v_r)
```

Os dados do time ficam em `self.team`: `name`, `attack_sign`, `own_goal`, `enemy_goal` e `robots`. No 2º tempo os times trocam de lado: o simulador cria a sua classe de novo, com o `self.team` do novo lado. O que você guardou no objeto durante o 1º tempo se perde.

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

## Configuração

Os parâmetros ficam em [`src/foxsim/config.py`](src/foxsim/config.py). Os mais usados:

| Constante | Significado | Padrão |
|---|---|---|
| `TIMER_PARTY` | Duração de cada um dos dois tempos (s) | 300 |
| `ALLOW_DRAW` | Aceita empate; `False` leva a prorrogação e pênaltis | `True` |
| `SIMULATION_SPEED` | Ritmo do jogo (1.0 = tempo real) | 1.67 |
| `ROBOT_MAX_SPEED` | Velocidade máxima de cada roda (cm/s) | 90 |
| `SWAP_SIDES_AT_HALFTIME` | Os times trocam de lado no 2º tempo | `True` |
| `PLACEMENT_NOISE` | Pequena variação sorteada ao colocar os robôs | `True` |
| `PLACEMENT_NOISE_CM`, `PLACEMENT_NOISE_DEG` | Limite da variação em x e y (cm) e no ângulo (graus) | 1 e 5 |
| `FPS` | Limite de quadros por segundo | 100 |

O tamanho da janela é escolhido pelo monitor. Para fixá-lo, defina `FOXSIM_UI_SCALE` (de 1.0 a 3.0):

```powershell
$env:FOXSIM_UI_SCALE = "1.3"; python main.py
```

## Testes

```bash
python -m unittest discover -s tests -v
```

Os testes não abrem janela. Os da estratégia que acompanha o projeto rodam à parte: `python -m unittest discover -s intelligence/tests`.

## Próximos passos

- Execução de partidas em lote, sem interface, para comparar estratégias.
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
