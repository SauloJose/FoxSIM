# Interface

Feita com `pygame-ce`:

- [interface.py](interface.py): a classe `Interface`, que desenha placar, campo e painel lateral.
- [config.py](../config.py): dimensões, conversões de coordenadas e parâmetros do jogo.

## Escala

As posições do campo foram medidas sobre `field.png` em uma escala de referência (645 × 413 px). Tudo que vai para a tela é multiplicado por `UI_SCALE`, escolhida ao iniciar para caber no monitor ou definida pela variável de ambiente `FOXSIM_UI_SCALE`.

| Função | Conversão |
|---|---|
| `ui(valor)` | medida de referência → pixels da janela |
| `virtual_to_screen(p)` | campo (cm) → janela (px) |
| `screen_to_virtual(p)` | janela (px) → campo (cm) |
| `reference_to_virtual(p)` | imagem de referência (px) → campo (cm) |

Use `ui()` em qualquer tamanho novo; um valor fixo em pixels fica errado em outros monitores. Física e estratégia trabalham só em centímetros e não dependem da escala.

O campo vai de x = 10 a 160 cm e de y = 0 a 130 cm, com origem no canto inferior esquerdo. Os gols ocupam x de 0 a 10 e de 160 a 170, com y entre 45 e 85.

## Tela cheia

`Simulation.set_fullscreen()` usa `FULLSCREEN | SCALED`: o pygame amplia a imagem sem distorcer e converte a posição do mouse.

## Desempenho

- O que não muda (campo, molduras, botões, rótulos) é desenhado uma vez em `_render_background()`.
- Textos passam por `_text()`, que guarda a superfície renderizada. Não crie fontes dentro de `draw()`.
- As fontes são procuradas na ordem de `TEXT_FONTS` e `CLOCK_FONTS`, que têm opções para Windows e Linux.

## Adicionando uma linha ao painel

Inclua o item em `rows`, em `_draw_status()`, e aumente o número de linhas de `status_box` em `_create_layout()`. O teste `test_panel_fits_window` avisa se o painel deixar de caber.
