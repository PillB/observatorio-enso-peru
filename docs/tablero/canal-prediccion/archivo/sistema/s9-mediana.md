# S9. Does the plain median of the finished models beat the one already chosen?

Deep learning, 2 January 2027, 01:08 in Lima. **The rule below was written before running it.** Only the 104 Mondays of 2022 and 2023, the five foods, one to four weeks ahead.

## Rule

* **Members, the same eight in both questions:** one per family, all with the same inputs (set P, its own history only), so that nobody's best set is picked: the simple rule (`arima` in tonnes, `ultimo-dia` in wholesale), `lineal-P`, `var-P`,
  `arboles-P`, `red-P`, `tabpfn-P`, `toto-2-P`, `chronos-2-synth-P`. Left out: `chronos-2`, which may have seen those years.
* **How:** the median of the eight, quantile by quantile. Afterwards, the same width correction as the others (`+propio` in tonnes, `+corrige` in wholesale).
* **Rival:** the one already chosen. Tonnes, `chronos-2-synth-P`. Wholesale, `ultimo-dia`.
* **Passes:** at least 2 % less loss, and a 95 % range without zero (blocks of 8 weeks). Passing earns a seal beside, never the screen.
* **Also reported, and it decides nothing:** each horizon, the hard stretches, how often the 80 % range holds, and wholesale against `chronos-2-synth-P`.

**What had been seen before writing it:** the score of each member alone; a mean of eight models in wholesale, made by mistake by Models, with 7.3 % less than the simple rule; and the half-and-half of Chronos-2-Synth with my small network (1.0 % better in tonnes, 0.9 % worse in wholesale, neither clear).
So wholesale is likely to pass against the simple rule and it says little. **What I expect:** tonnes do not pass.

## Result (2 January, 01:05 Lima)

Less loss, in %, over 104 Mondays. Program: `simulaciones/modelos/sistema/s9.py`.

| Question | Against the one chosen | 1, 2, 3, 4 weeks | Hard stretches | 80 % range holds | Verdict |
|---|---|---|---|---|---|
| Tonnes | −0.8 [−3.7, 1.9] against `chronos-2-synth-P` | −0.7, −0.7, −0.4, −1.5 | +1.0 | 79 of 100 (the other, 79) | **Does not pass** |
| Wholesale | +5.8 [3.0, 8.3] against the last price | 5.7, 5.5, 5.3, 6.6 | +6.8 | 78 of 100 (the other, 76) | **Passes its rule: a seal beside, not the screen** |

* **Wholesale: the median does not beat Chronos-2-Synth** (−1.4 [−4.0, 1.1]). Most of its gain comes from having good members, not from joining them.
* As written above, it was likely to pass in wholesale, because every good member had been seen. Those weeks can't tell more; only new Mondays can. Nobody runs it on the 150 Mondays of the exam.
