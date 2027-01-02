# Times prontos

Três times que acompanham o simulador, para servir de adversário ou testar a instalação: `AggressiveTeam`, `BalancedTeam` e `DefensiveTeam`, em [team.py](team.py).

```python
from foxsim import Simulation
from intelligence.team import AggressiveTeam, DefensiveTeam

Simulation(blue_strategy=AggressiveTeam, red_strategy=DefensiveTeam).run()
```

Para criar o seu próprio time, veja [Criando uma estratégia](../README.md#criando-uma-estratégia).

Testes: `python -m unittest discover -s intelligence/tests`
