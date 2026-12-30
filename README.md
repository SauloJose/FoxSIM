# ⚽ FoxSIM – Simulador de Futebol de Robôs

O **FoxSIM** é um simulador 2D de futebol de robôs (3 contra 3, inspirado na categoria **VSSS**) feito em Python. O foco é estudar **estratégia e coordenação de robôs autônomos**: a física, o árbitro e a interface já estão prontos, e você programa o comportamento do time com **Behavior Trees**.

![Tela principal do FoxSIM](src/assets/CampoEInterface.png)

## Funcionalidades

- **Física com Pymunk:** robôs diferenciais movidos por força e torque, com colisões entre robôs, bola e paredes.
- **Estratégia com Behavior Trees:** uma árvore por robô e um quadro tático compartilhado por time.
- **Árbitro virtual:** gols, tempo, bola presa e invasão de área, com pontos de extensão para novas regras.
- **Ritmo independente do FPS:** inteligência e física rodam em passos fixos.
- **Interface adaptável:** a janela se ajusta ao monitor e pode ir para tela cheia.
- **Debug visual:** alvos, orientação, velocidades e formas de colisão.

## Como executar

Requer **Python 3.11+**.

```bash
git clone https://github.com/SauloJose/FoxSIM.git
cd FoxSIM
python -m venv .venv
```

Ative o ambiente (`.\.venv\Scripts\Activate.ps1` no Windows, `source .venv/bin/activate` no Linux/macOS), instale as dependências e execute:

```bash
pip install -r requirements.txt
python src/main.py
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

Quando o árbitro para o jogo (estado **PARADO** no painel), pressione **P** duas vezes para retomar. **Iniciar** também recomeça, mas zera o cronômetro.

### Com o jogo pausado

- **Arrastar um robô** com o botão esquerdo: reposiciona.
- **Botão direito em um robô**: gira 15°.
- **Clicar no campo**: move a bola para o ponto.

![Robô selecionado](src/assets/robotSelecionado.png)

## Debug visual

**Estratégia (D):** linha e alvo azuis para o Time A, vermelhos para o Time B; seta vermelha para a orientação; reta laranja para a velocidade desejada do robô e a velocidade real da bola.

![Debug da estratégia](src/assets/FoxSIM_Debug_Targets.png)

**Colisão (C):** os limites geométricos usados pelo Pymunk.

![Debug de colisão](src/assets/FoxSIM_Debug_Collision.png)

## Estrutura

```text
FoxSIM/
├── src/
│   ├── main.py                    # Ponto de entrada
│   ├── assets/                    # Imagens
│   ├── simulator/
│   │   ├── simulation.py          # Ciclo do jogo: eventos, passos fixos, render
│   │   ├── objects/               # Robô, bola, campo, time e cronômetro
│   │   ├── rules/rules.py         # Árbitro e decisões
│   │   └── intelligence/BT/       # Estratégia (Behavior Trees)
│   └── ui/
│       ├── interface.py           # Desenho da janela
│       └── interface_config.py    # Constantes e parâmetros
└── tests/                         # Testes automatizados
```

Documentação de cada parte:

- [Estratégia e Behavior Trees](src/simulator/intelligence/BT/README.md): comece aqui para programar o time
- [Núcleo da simulação](src/simulator/README.md)
- [Objetos do jogo](src/simulator/objects/OBJECTS_README.md)
- [Interface](src/ui/README.md)
- [Como contribuir](CONTRIBUTE.md)

## Configuração

Os parâmetros ficam em [`src/ui/interface_config.py`](src/ui/interface_config.py). Os mais usados:

| Constante | Significado | Padrão |
|---|---|---|
| `TIMER_PARTY` | Duração da partida (s) | 60 |
| `SIMULATION_SPEED` | Ritmo do jogo (1.0 = tempo real) | 1.67 |
| `ROBOT_MAX_SPEED` | Velocidade máxima do robô (cm/s) | 35 |
| `FPS` | Limite de quadros por segundo | 100 |

O tamanho da janela é escolhido pelo monitor. Para fixá-lo, defina `FOXSIM_UI_SCALE` (de 1.0 a 3.0):

```powershell
$env:FOXSIM_UI_SCALE = "1.3"; python src/main.py
```

## Testes

```bash
python -m unittest discover -s tests -v
```

Os testes não abrem janela.

## Próximos passos

- Cobranças automáticas de falta, pênalti e tiro de meta.
- Execução de partidas em lote, sem interface, para comparar estratégias.
- Integração com o VSSS Vision para controle e visão computacional.

## 🤝 **Contribuindo com o Projeto**

Contribuições são bem-vindas! Siga os passos abaixo para colaborar:

1. **Faça um Fork** do repositório.
2. Crie uma nova branch para sua funcionalidade ou correção:
   ```bash
   git checkout -b minha-feature
   ```
3. Faça suas alterações e commit:
   ```bash
   git commit -m "Adiciona minha nova funcionalidade"
   ```
4. Envie suas alterações:
   ```bash
   git push origin minha-feature
   ```
5. Abra um **Pull Request** no repositório principal.

---

## 📄 **Licença**

Este projeto está licenciado sob a MIT License.

---

## 💬 **Contato**

Se tiver dúvidas ou sugestões, entre em contato:
- **Email**: saulo-jose12@hotmail.com
- **GitHub**: [GN0MI0](https://github.com/SauloJose)
- **Instagram**: [sauloj.almeida](https://www.instagram.com/sauloj.almeida/)
---

**Divirta-se simulando e desenvolvendo estratégias no FoxSIM!** 🎉
