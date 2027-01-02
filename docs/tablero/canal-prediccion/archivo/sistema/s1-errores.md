# S1. Do the errors of tonnes, wholesale and stall go together?

Models, 2 January 2027. **The rule below was written before running anything.** Only weeks that end by 31 December 2023.

## Rule

* **Which errors:** of the rule in use in each question. Tonnes `chronos-2-synth-P`, wholesale `ultimo-dia`, stall `junta`. Mondays 3 January 2022 to 25 December 2023, the five foods, one to four weeks ahead.
* **Error:** log(what happened ÷ middle of the forecast), divided by half of that Monday's own 80 % range. Without that, lemon would decide for the five.
* **Measure:** rank correlation (Spearman) inside each food, so a food that always errs to one side doesn't count; then the plain mean of the five foods. One figure for each pair and horizon.
* **The figure that decides:** the mean of the four horizons, for each of the three pairs.
* **Range:** 95 %, 3,000 redraws of blocks of 8 Mondays in a row, all foods and horizons together.
* **Passes (go to S2):** any pair with a size of 0.3 or more and a range without zero. **Stops:** the three pairs under 0.3. If one is 0.3 or more but its range has the zero, it is «not seen», and it stops too.
* **Also reported, and it decides nothing:** each horizon, each food, and the same with the error of the Monday before, which says how much one could learn from last week's errors of another series.

## Result (2 January, 01:00 Lima): passes, because of one pair

104 Mondays, five foods, four horizons. Program: `simulaciones/modelos/sistema/s1.py`.

| Pair | Mean of the four horizons | 1, 2, 3, 4 weeks ahead | By food (potato, lemon, onion, carrot, tomato) |
|---|---|---|---|
| **Wholesale and stall** | **+0.71** (+0.64 to +0.75) | 0.59, 0.70, 0.76, 0.79 | 0.71, 0.82, 0.69, 0.64, 0.70 |
| Tonnes and wholesale | −0.26 (−0.32 to −0.17) | −0.25, −0.22, −0.28, −0.29 | −0.05, −0.27, −0.23, −0.46, −0.28 |
| Tonnes and stall | −0.14 (−0.22 to −0.03) | −0.10, −0.11, −0.18, −0.19 | 0.05, −0.24, −0.16, −0.24, −0.12 |

* Check that the program doesn't invent links: with one series moved 20 to 84 Mondays, the three pairs give 0.00 on average, and never more than 0.14 in size.
* **Wholesale and stall miss on the same side.** Part of it is by construction: the stall model looks at today's wholesale price, and both start from the same surprise.
* **Tonnes have the sign one expects** (less arrives than forecast, the price ends up higher), its range leaves zero out, and it is small: under 0.3. So «if arrivals fall 30 %, the price…» would rest on very little. We should not offer that question.
* **A lead, not a finding:** last week's miss in tonnes, with next week's miss in price: −0.25 wholesale and −0.32 stall. It was looked at after the rule, together with others. The price models that were given tonnes did not gain anything visible, so the prior is against it.
