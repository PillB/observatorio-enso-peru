# S3. Does the stall forecast improve with wholesale paths?

Models for Effects, 2 January 2027. **The rule was written before running anything.** Only weeks that end by 31 December 2023. Attacked by Effects (`ataque-efectos-s3.md`) and Methods before running.

## What is compared

One equation for the five foods, learned again each Monday with what was known: change of the stall price at 1, 2, 3 and 4 weeks = the four signals of `brecha` (its distance to its usual price, its last change, its distance to today's wholesale plus the usual margin, and the wholesale's last change) + **pass-through × what the wholesale moves until that week**. In soles, as in `brecha`.

* The wholesale paths: one per past Monday with its four weeks already known, since 9 December 2019. So the 104 Mondays count, and not only the 73 of S2. Each path's change, as a part of today's price, goes to the wholesale price of the same variety sold at the stall.
* The error of the equation comes from the same past Monday as the path. A food with no error that week loses that path and keeps the others.

| Name | What it puts in place of the future wholesale |
|---|---|
| **A. Paths** | The paths of S2: one per past Monday known that day. The error of the equation comes from the same past Monday |
| B. Middle value | Its middle value, which is today's price. Same pass-through and same errors of the equation |
| C. Learned directly | `brecha`, which already exists: the same four signals, one equation per week ahead that never sees the future wholesale |
| D. In use | `junta`, the mean of four models, two of them with trees and many series |

The four get the same width correction (`+corrige`), and there is a second table without it, which decides nothing.

## Rule (with the four points of Effects and the one of Methods, added before running)

* 104 Mondays of 2022 and 2023. The width correction starts on 5 July 2021, as in every contest. Loss: 7 levels, over what each food costs. Ranges: blocks of 8 Mondays, 3,000 redraws.
* **Passes:** A loses at least 2 % less than D, range without zero, and it doesn't lose to B or C. **«Loses» means that the range of the difference leaves zero out, against A.** Then it earns a seal beside, not the screen.
* **To say that the paths helped, A must also beat B, range without zero.** D already has C inside: beating D alone would be beating its other three models.
* **Stops:** it loses to any of the three, or the gain against D is not seen.
* **What it can see:** between two stall models, in these same Mondays, the range of the difference measures about ±1.7 to ±2.9 points. A true gain of 2 % would usually come out with zero inside. So stopping means «not seen», and not «useless».
* **One more cut, which decides nothing: after a jump.** The cases where, as known that Monday, the wholesale price of that food had jumped by more than 2 usual weekly moves (`pronostico_salto.salto`, the definition of the exam). Mondays in a row of one food count as one episode. Under eight episodes, no figure.
* Also told, and it decides nothing: how often each 80 % range holds, the table without the width correction, and the pass-through at each horizon.
* **What was known:** the equation is learned with the series as they stood that Monday. The paths use only past Mondays whose four weeks had ended and were complete, five Mondays back or more. Changing what came after a Monday doesn't change its answer (tested).

**What I expect:** that it stops. The wholesale path starts from today's price and knows nothing about its future, so paths can only correct the width, and the width is already corrected. Effects expects the same. The sentence would be «no se ve que conocer el rango del mayorista mejore el pronóstico del puesto».

## Checked before running, with invented data

With a pass-through of 0.60 put in by hand, the equation gives 0.60. The 80 % range of the paths held 77 of 100 (300 cases), and the one of the middle value, 35 to 50. So the program can see a gain if there is one. Program: `simulaciones/modelos/sistema/s3.py`.

## Result (2 January, 01:04 Lima): it stops

104 Mondays, five foods, four weeks. Loss in parts of each food's price; less is better.

| Model, with its width corrected | Loss | 80 % range held | The paths lose… |
|---|---|---|---|
| **In use (`junta`)** | **0.03193** | 79.0 | **4.2 % more (1.3 to 7.4)** |
| A. Paths | 0.03333 | 79.9 | |
| B. Middle value | 0.03352 | 78.2 | 0.4 % less (−1.5 to 2.5): not seen |
| C. Learned directly (`brecha`) | 0.03366 | 78.8 | 0.9 % less (−1.5 to 3.7): not seen |

**No se ve que conocer el rango del mayorista mejore el pronóstico del puesto.** The model in use stays.

**What does teach something: without the width correction.** The middle value alone holds 64 of 100; the paths, 76. They lose 3.8 % less (2.5 to 4.9). With the weekly correction that gain disappears (0.4 %, not seen). So, when one model feeds another, there are two ways to keep the range honest: pass whole paths, or correct the width with past hits and misses. Where there are few past cases (months, harvests), only the first is available.

* Pass-through: 0.48 in the first week, then 0.64, 0.74 and 0.83 (means of the 104 equations). Effects measures about 0.80 in the same week with another method: here the price of the last day already carries part of it.
* Six Mondays (two of 2021, August 2022, three of January 2023) had no stall or wholesale price in the last week. There all the models that need both carry the last day's price, as in the contest.
* Other draws change nothing: each path is one past Monday, and the draw only changes their order.

**After a jump of the wholesale** (65 cases, 51 episodes, 50 Mondays): no model is better, and **none holds its range**: 64, 63, 64 and 67 of 100. This was not the question, and it matters for the page: see below.

## A lead for Validation: the stall when the wholesale jumped

Today the stall stays silent when **its own** price jumped. If the wholesale jumped and the stall hasn't moved yet, it still shows a range. In 2022 and 2023:

| Case of the model in use | Cases | 80 % range held |
|---|---|---|
| Shown today, no jump in the wholesale | 393 | 82 (77 to 87) |
| Shown today, wholesale jumped by more than 2 | 32, 28 episodes | **69 (54 to 85)** |

The range still touches 80, so it is a lead and not a finding. I looked at it after seeing the table above. On Monday 4 January it changes nothing: only lemon's wholesale price jumped, and its stall is already silent. Program: `simulaciones/modelos/sistema/puesto_salto.py`.
