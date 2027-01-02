# S15. The stall price of every food, with one model

Models, 2 January 2027. **Written at 01:24 Lima, before any score.** Plan: `todos-los-alimentos.md`. Only Mondays up to December 2023.

## What is compared

The 25 foods with a stall price in Lima, 1 to 4 weeks ahead, 104 Mondays (3 January 2022 to 25 December 2023); ranges learn their width from 5 July 2021. Each model runs over all the foods at once; nobody chooses a model per food.

| Name | What it is |
|---|---|
| Simple rules (8) | last week, last day, recent mean, same week last year, usual for the season, smoothing, ETS, ARIMA |
| `brecha` | The stall closes each week a part of its distance to the wholesale price. One speed for all |
| `lineal`, `arboles` | Learn from all the foods together, with the stall and the wholesale price |
| `var` | Each food with its own wholesale price. (In the five foods it was all together; with 25 it would have 50 series) |
| `junta` | Mean of those four. **It is the recipe already signed for the five foods** |
| `chronos` | Chronos-2-Synth, the 25 stall prices at once: each food sees the others |
| `chronos-solo` | The same network, each food alone |
| `chronos-mayor` | The 25 stall prices at once, and beside them the wholesale prices of the 21 that have one |
| `junta+chronos` | Mean of the five: the four and `chronos` |

Bonito, jurel, pork and other fresh meat have no wholesale price: each model runs there in its version without it.

## Rule

**Rewritten at 01:45 Lima, still before any score,** with what Validation asked in `todos-los-alimentos-examen.md`, and with the two other ways of using Chronos that Deep learning proposed.

1. **List, frozen with data up to 2023:** stall price in Lima in 80 of every 100 weeks before 2022 and in 2022-2023, and two years of history. 25 enter: the five and **20 others** (oil, garlic, rice, green peas, sugar, bonito, sweet potato, pork, other fresh meat, maize, noodles, dry beans, eggs, jurel, milk, lentils, plantain, chicken, cassava, squash).
2. **The choice is made with the 20 others,** never with the five. The loss of each food is divided by what the simple rule lost in that food in 2022-2023, so they all weigh the same.
3. **The simple rule:** the best of the eight on the 20 others. To compare the eight, each food's loss is divided by what repeating the last price lost in it.
4. **The model:** the one that loses least, with `+corrige`. If `junta` is within 0.5 points of it, `junta`, because it is already in the program; if not, and two are within 0.5, the simpler.
5. **Width:** `+corrige`, `+propio` or `+salto`: the one that leaves more of the 20 with their 80 % range holding 70 to 90. If they tie, the first in that order.
6. **It is handed to Validation only if** in 2022-2023 it loses 5 % less than the simple rule over the 20, range without zero (blocks of 8 Mondays), and that range is not wider than ±5 points; and its 80 % range holds 75 to 85 over all.
7. **Also told, and it doesn't decide:** the 12 that move and the 8 that hardly change, apart; the five; how many foods gain and how many lose.

**What I expect:** `junta` or `junta+chronos` passes over the 20, with less gain than in the five. The gain will be larger in the foods that hardly change: they go up or down slowly, and repeating the last price misses that.

## Result

Pending.
