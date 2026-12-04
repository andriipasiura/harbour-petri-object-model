# Імітаційна модель гавані на основі Петрі-об'єктної моделі

Курсова робота з дисципліни «Моделювання систем» (КПІ, ІП-32, Пасюра А. Ю.), варіант A23: розвантаження кораблів у гавані з двома якірними стоянками та двома кранами.

## Запуск

```bash
pip install numpy scipy matplotlib
mkdir results
python verify.py               # верифікація моделі
python protocol.py             # протокол подій
python experiments.py warmup   # перехідний період
python experiments.py runs     # кількість прогонів
python experiments.py estimate # оцінки за базових умов
python experiments.py factor   # вплив інтенсивності надходження
```

Результати й графіки зберігаються в папку `results/`.