# Every food with enough data, and the models that fell short

Models with Deep learning, 2 January 2027. P asked for two things on 2 January: not to give up on the models that can improve, and to predict every food and the canasta básica. **Nothing below has been scored yet.**

## How many can be covered

| Where | With a price or tonnes | Can be forecast | Hardly change | Can't, and why | Owner |
|---|---|---|---|---|---|
| Wholesale price, Lima | 99 foods | 73 | 15 | 11: fewer than 90 of each 100 weeks | Deep learning |
| Tonnes, Lima | 116 foods | 77 | 14 | 25: the same | Deep learning |
| Stall, Lima | 25 foods | **16** | 9: oil, rice, sugar, pork, other fresh meat, noodles, dry beans, milk, plantain | 0 | Models |
| Stall, the other 28 cities | 690 pairs of food and city | **179**, in 16 cities | 31 | 301 with few weeks, 141 whose price is copied from one week to the next, 38 with no price this December | Models |
| **Canasta básica, as a whole** | 25 departments | **19, already signed** (18 departments and Callao) | | 6: see below | Models |

*Corrected at 01:22 Lima: my first count (22 of 28 in Lima, 228 pairs) mixed wholesale and stall prices, which share a file.*

**When a food and city can be forecast:** a price in at least 80 of each 100 weeks of mid 2019 to 2021, 2022-2023 and 2024-November 2026; in 2 of the last 4 weeks of December; equal to the week before in less than half of the weeks; and it moves 1.5 % or more in four weeks (median).
**Those that hardly change also get their line:** «cuesta casi lo mismo», with the simple rule and its narrow range. They are the calm half of the basket.

**Cities with nothing to forecast today:** Amazonas, Áncash, Apurímac (two cities), Ayacucho, Cusco, one city of Cajamarca, Juliaca, Piura and Tumbes have too few weeks with a stall price. Piura is close to the line, and its wholesale price does reach it. Puno and San Martín stopped publishing in November and would come back with their data.

## Order of work (Models)

1. **Stall, Lima, all foods.** One model for all of them, chosen with the 104 Mondays of 2022 and 2023.
2. **Stall, the 16 other cities,** with the same model. It learns from all of them together.
3. **Canasta básica: one figure for the country,** from the departments that can speak, weighted by people, saying how many are in it. And a test: is the sum of foods better than today's direct model?
4. **Stall, when it has been rising for four weeks:** a wider range (S6: it held 71 of 100). Chosen up to December 2023.

## How it is proven without using spent weeks

* **The five foods have no second try in 2024-2026.** Only Mondays sealed from now on.
* **The other foods:** one model for all, chosen with 2022-2023 and written here with its code version. Validation opens 2024 to 2026 **once**, for the foods that are not the five.
* **What counts as passing:** 5 % less loss than the best simple rule over all of them together, range without zero in blocks of 8 Mondays, and the 80 % range holding 75 to 85. Then food by food: it is shown if its own range holds 70 to 90. A food where the model doesn't win goes with the simple rule.
* **Not fully independent:** those foods move partly with the five, and the basket, which is made of them, was already examined in those weeks. Validation decides if that is enough, or if only sealed weeks count.

## The models that fell short

| What fell short | What is tried next | Fresh test |
|---|---|---|
| Wholesale, five foods: 4.98 % and 5 were asked | The same model, unchanged, on another survey of the same market (EMMSA, July 2012 to 2018), in changes and not in levels. Then tuned with all the foods, and not with five | EMMSA if nobody opened it (Validation says); sealed weeks |
| Tonnes: 10.4 % on the whole, 0.5 % since July | Tuning with the 91 foods; number of days seen; holidays | Foods that are not the five; sealed weeks. The alarm of S7 watches it |
| Stall when rising | Range that looks at the rise | Sealed beside from 11 January |
| S3, paths of the wholesale | Stays closed: the model in use is better by 4.2 % | |
