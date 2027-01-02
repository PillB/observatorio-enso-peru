# Attack on the January to March exam of the 46-day forecast

Methods, 2 January 2027, 01:40 Lima. Only what was already open was used: the errors of April to December 2026 at eight airports (`piloto/rows.pkl`). Program: [`ataque_46_dias.py`](../simulaciones/metodos/sistema/ataque_46_dias.py).

**Verdict: the exam may run, with one more rival and with a smaller prize.**

## 1. The strongest simple rival is missing

The forecast is corrected by its error in the last four weeks. What the page does, «the same weeks of 1997», is not. Give it the same correction and it is another rival. Weeks 3 to 6, average error at the airports that have data of 1997, °C:

| | 46-day, corrected | 1997 as it was | **1997, corrected the same way** | Usual + last four weeks | Average of the 46-day and the corrected 1997 |
|---|---|---|---|---|---|
| All | 1.04 | 1.56 | **1.27** | 1.20 | **0.95** |
| April to July | 1.31 | 0.95 | 1.01 | 1.21 | **0.92** |
| August to December | **0.77** | 2.18 | 1.55 | 1.19 | 0.98 |

* **Add «1998 corrected by the last four weeks» as the fourth rival,** before Monday at 19:17.
* **Something for the page, whatever the exam says:** correcting the 1997 fill takes 29 % off its error from August to December and adds 6 % from April to July. It needs no outside forecast. It was seen in 2026, so it needs its own rule and its own exam.
* The plain average is the best over the whole year and the only one that is good in both halves. I would report it beside and **not** make it a second candidate: two candidates in nine Mondays double the luck.

## 2. Nine Mondays see little

I made up errors that resemble each other as in 2026 (between places 0.42, and 0.7 in case the nine valleys, estimated from the same airports, are more alike; between one Monday and the next 0.6). 4,000 draws:

| If in truth the forecast errs… | Passes the rule, of 100 |
|---|---|
| the same as the best rival | **9 to 12** |
| 10 % less | 25 |
| 20 % less | 45 to 52 |
| 30 % less, like August to December | 68 to 80 |

* A forecast no better than the rival passes 1 time in 10. Seven of nine valleys and seven of nine Mondays help (without them it would be 23 to 26), but the nine Mondays are **one summer**.
* **So the prize is too big.** «If it passes, the calendar may use it the next January to March» would rest on one summer with El Niño, and the next one may not have it. Write: «if it passes, it is shown beside, and it enters when a second summer says the same». And if it doesn't pass: «it can't be known with nine Mondays», not «it is no good».

## 3. Where more summers could come from

ECMWF re-runs this model for past years. They are in the [S2S archive](https://ecds.ecmwf.int/datasets/s2s-reforecasts) (the page has a login; I did not check whether the night minimum is there, or how many years). Our valley temperature goes back to 1981. **Twenty past January-to-March seasons, 1998 included if it is there, would say more than this exam.** It is worth an hour before Monday. If the files are there, the rule is the same and the unit is the year.

## 4. Small

* The truth is our own estimate, which is off by 0.9 °C in a week (Validation), and the forecast's whole error is 0.74. Say «against our estimate», never «against the valley».
* What the calendar needs is not the degree but the side of the limit. Report also in how many valley-weeks the state would change, and how many of those changes were right.
