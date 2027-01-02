# Trial: ECMWF's 46-day forecast against what the page does today, on our own valleys

**Written on 2 January 2027, 01:35 Lima, before computing anything on our valleys.** What I already knew: the weather expert's look at six airports (`tiempo.md`). On the coast it lost to the 1997 fill from April to July and won from August. Our valley temperature is estimated from those same airports, so **2026 is not a clean exam: it can discard the forecast, not approve it.** Approval waits for the runs from January 2027 on.

* **What is predicted:** average night minimum of each week, 1 to 6 weeks ahead, in the nine coastal potato valleys. Truth: our weekly estimate.
* **Runs:** every Monday from 6 April to 21 December 2026. Only the average of the 51 versions exists for past runs.
* **Forecast:** the 46-day one, plus its average error in the last four closed weeks in that valley.
* **Rivals:** (a) what the page does: the same weeks of 1997; (b) the same with 1982; (c) the usual temperature plus how far it was from usual in the last four weeks.
* **Also looked at, not a candidate to win:** the plain average of the forecast and (c).
* **Passes this stage if,** in weeks 3 to 6, it errs 10 % less than the best of the three rivals, in at least 7 of 9 valleys, and also taking April-July and August-December separately. If it only passes in one half, it can only be used in those months. If it does not pass, it is not proposed.
* **Luck:** the runs overlap, so months are redrawn whole (1,000 times).
* *Change before any score:* days are cut at 00 UTC and not at midnight in Lima, because the service only gives past runs that way. The night minimum falls around 11 UTC, so it is the same night.

## Result (2 January 2027, 01:45 Lima)

38 runs, nine valleys. Average error of the weekly night minimum, in °C:

| | 46-day forecast, corrected | Uncorrected | Same weeks of 1997 | Same weeks of 1982 | Usual + last four weeks | Average of the first and the fifth |
|---|---|---|---|---|---|---|
| Weeks 1 and 2 | **0.49** | 1.08 | 1.70 | 3.69 | 0.69 | 0.49 |
| Weeks 3 to 6 | **0.74** | 1.22 | 1.79 | 3.78 | 0.97 | 0.77 |
| – runs from April to July | 0.88 | 1.32 | 0.92 | 3.68 | 1.11 | 0.91 |
| – runs from August to December | **0.60** | 1.11 | 2.64 | 3.88 | 0.85 | 0.64 |

* **August to December: passes.** 29 % less error than the best rival (1 to 44), better in 8 of 9 valleys.
* **April to July: does not pass.** 3 % (−30 to 19), 5 of 9 valleys. By the rule, it is not proposed for those months, which are the ones when potato is planted.
* **All together:** 24 % (11 to 34), 8 of 9. Nazca is the one that loses.
* **January to March: nobody knows.** There are no past runs of those months. It is saved from today and examined with runs that did not exist when this rule was written.
* It is a discard stage: 2026 had already been looked at, at the airports that our own estimate uses.

## The exam for January to March (written 2 January 2027, 01:50 Lima, before any of these runs exists)

* **Runs:** the nine Mondays from 4 January to 1 March 2027, saved by `piloto/guarda46.py` with their 51 versions. A Monday that could not be saved is not replaced.
* **Predicted, truth, correction and weeks:** the same as above. The forecast is the average of the 51 versions.
* **Rivals:** the same three, with 1998 and 1983 in the place of 1997 and 1982.
* **Opened once, on Monday 12 April 2027,** when the sixth week of the last run has closed. Nobody scores anything before.
* **Passes if,** in weeks 3 to 6, it errs 10 % less than the best of the three, in at least 7 of 9 valleys **and** in at least 7 of 9 runs. The runs overlap, so seven of nine is not as rare by luck as it looks; that is why both are asked.
* **If it passes,** the calendar may use it for January to March of the following year, and Validation signs first. It does not reopen April to July.
* **Also reported, without deciding:** how many of the real weeks fell inside the middle 80 % of the 51 versions, after correction.
* **Open to attack by Methods and Validation until Monday 4 January, 19:17 Lima.** After that, the rule is not touched.
