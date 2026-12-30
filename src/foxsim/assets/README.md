# Assets

Imagens carregadas pelo simulador. O caminho da pasta é `ASSETS_DIR`, em [config.py](../config.py), e não depende do diretório em que o programa é executado.

| Pasta | Conteúdo | Usado por |
|---|---|---|
| [sprites/](sprites) | Robôs e bola | `Team` e `Ball` |
| [field/](field) | Imagem do campo | `Interface` |
| [branding/](branding) | Logotipo e ícone da janela | `Interface` |
| [archive/](archive) | Imagens da interface antiga; **nenhum código as usa** | – |

As capturas de tela da documentação ficam em [docs/images](../../../docs/images).

## Robôs

O nome do arquivo junta o time e o papel. `Team` monta esse nome, portanto ele não pode mudar.

| | Goleiro | Atacante 1 | Atacante 2 |
|---|---|---|---|
| **Time A** (azul) | `ATGK.png` | `ATA1.png` | `ATA2.png` |
| **Time B** (vermelho) | `ETGK.png` | `ETA1.png` | `ETA2.png` |

A cor grande identifica o time e as duas menores, o robô, como nas etiquetas da VSSS.

## Trocando uma imagem

**Robô ou bola.** Substitua o PNG mantendo o nome. Use imagem quadrada com fundo transparente e a **frente do robô voltada para a direita**, que é o ângulo 0. O tamanho em pixels é livre, pois a imagem é redimensionada. O tamanho físico vem de `ROBOT_SIZE_CM` e `BALL_RADIUS_CM`.

**Campo.** `field/field.png` é esticado para a proporção de 645 × 413. As linhas precisam ficar nas mesmas posições: as paredes e as áreas são definidas por coordenadas em `config.py`, não lidas da imagem. Se mudar o desenho, ligue o modo de colisão (tecla **C**) e confira se as paredes coincidem com as linhas.

**Imagem nova.** Coloque-a na pasta do seu tipo e carregue-a uma única vez, na criação do objeto:

```python
image = pygame.image.load(ASSETS_DIR / "sprites" / "nova.png").convert_alpha()
```

Carregar ou redimensionar imagens dentro de `draw()` repete o trabalho a cada quadro.
