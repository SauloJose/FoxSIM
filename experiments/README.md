# Experimentos

Estudos avulsos de planejamento de trajetória, mantidos como referência. O simulador não os importa e eles não têm testes.

| Arquivo | Conteúdo | Dependências extras |
|---|---|---|
| [astar.py](astar.py) | A* em grade, com GPU | matplotlib, cupy, numba |
| [pidTrejetory.py](pidTrejetory.py) | Busca em grade e seguimento da trajetória com PID | matplotlib |
| [trajetory.py](trajetory.py) | Trajetória por campo vetorial com repulsão | matplotlib, scipy |
| [editor.py](editor.py) | Esboço de editor de código | PyQt6, pyqode |

As dependências extras não estão em `requirements.txt`.
