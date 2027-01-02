# S14. Does it help to forecast tonnes and wholesale price at once?

Deep learning, 2 January 2027, 01:12 in Lima. Asked by Direction. **The rule was written before running it.** Only the 104 Mondays of 2022 and 2023.

* **What runs:** Chronos-2-Synth gets ten series as things to forecast, the price and the tonnes of the five foods, and gives both at once. Nothing else changes against the model alone: history, holidays (only when tonnes carry the score), ranges corrected the same way.
* **Rival:** the same model with its own history only (`chronos-2-synth-P`). Beside it, the same model with the other half given as something already known (`chronos-2-synth-PI`).
* **Passes, for each question:** 2 % less loss than `chronos-2-synth-P` and a 95 % range without zero.
* **Also reported, and it decides nothing:** how often the 80 % range holds before any correction, which is what the November preprint measured.
* **Already seen:** `PI` against `P`, which showed no clear gain in either question; and S1, where the errors of tonnes and price are linked by −0.26. **What I expect:** it does not pass.

## Result (2 January, 01:12 Lima): it does not pass

| Question | Both at once, against the model alone | 80 % range holds | The other half as something known |
|---|---|---|---|
| Wholesale | 1.5 % less loss [−1.0, 4.4] | 78 of 100 (alone, 78) | the same figures |
| Tonnes | **1.8 % more loss** [0.3 to 3.7 more] | 78 or 79 of 100 (alone, 79) | the same figures |

* **The two ways are the same thing in this model.** Chronos-2 reads a series "already known only in the past" exactly as one more series to forecast, so its answer for the five foods does not change. Models had already run this trial without knowing it, as `PI`.
* So for tonnes the price adds noise. For wholesale, tonnes add nothing that can be seen.
* The gain in the November preprint was against giving the *forecast* of the helper as if it were a fact. We don't do that.
* These ranges were corrected. The uncorrected ones, promised above, were not taken out.
* Program: `simulaciones/modelos/sistema/s14.py`.
