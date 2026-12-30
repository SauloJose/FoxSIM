# Contribuindo com o FoxSIM

Obrigado por contribuir com o FoxSIM. O simulador é organizado para que a interface e as regras possam evoluir sem concentrar lógica no ponto de entrada.

## Estrutura para desenvolvimento

- `main.py`, na raiz, escolhe a estratégia de cada time, inicia `Simulation` e não deve conter o loop do jogo.
- `src/foxsim/simulator/simulation.py` controla ciclo de vida, eventos, atualização, renderização e encerramento.
- `src/foxsim/config.py` reúne constantes e parâmetros.
- `src/foxsim/ui/interface.py` desenha a interface. Novas telas, painéis e controles devem ficar na camada de UI.
- `src/foxsim/simulator/strategy.py` define a interface `Strategy`. As estratégias ficam **fora** de `src` e chegam ao simulador como classes, pelo `main.py`. O simulador não deve importar nada de `intelligence/` diretamente.
- `src/foxsim/simulator/rules/rules.py` contém `Arbitrator` e `Decisions`. Regras novas devem retornar uma decisão e não ser colocadas em `Simulation.update()`.

## Debug de estratégias

Pressione `D` para mostrar orientação, velocidade desejada e alvo dos robôs selecionados com `Ctrl+1` (goleiro), `Ctrl+2` (atacante 1), `Ctrl+3` (atacante 2) ou `Ctrl+4` (todos). Pressione `C` para mostrar os objetos de colisão. Os modos são independentes. As cores estão explicadas no [README](README.md#debug-visual).

O robô armazena somente o ponto atual. O valor é substituído quando a estratégia calcula um novo alvo, sem criar histórico ou custo crescente durante a partida.

## Como estender o árbitro

Siga o passo a passo em [rules/README.md](src/foxsim/simulator/rules/README.md#criando-uma-regra).

## Executando

Instale o projeto em modo editável, para que as suas mudanças valham sem reinstalar: `pip install -e .`. Na raiz do projeto, com o ambiente virtual ativo:

```bash
python main.py
```

Antes de abrir um pull request, rode os testes:

```bash
python -m unittest discover -s tests -v
python -m unittest discover -s intelligence/tests -v
```

O FoxSIM precisa funcionar no Windows e no Linux. Monte caminhos com `pathlib`, respeite maiúsculas e minúsculas nos nomes de arquivos e não dependa de uma fonte que só um dos sistemas tem.

Descreva no pull request a regra, estratégia ou componente de interface alterado e informe como o comportamento foi validado.

## Publicando uma versão no pip

Para quem mantém o projeto. O pacote `foxsim` é descrito em [pyproject.toml](pyproject.toml) e contém só o que está em `src/foxsim`.

1. Aumente `VERSION` em `src/foxsim/config.py`. O PyPI não aceita reenviar uma versão já publicada.
2. Apague a pasta `dist`, se existir, e gere os arquivos:

   ```bash
   pip install build twine
   python -m build
   twine check dist/*
   ```

3. Envie com `twine upload dist/*`. É preciso ter conta no [PyPI](https://pypi.org) e um token de acesso. Para ensaiar, use antes `twine upload --repository testpypi dist/*`.
