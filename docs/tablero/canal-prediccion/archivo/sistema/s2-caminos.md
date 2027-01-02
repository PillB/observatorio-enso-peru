# S2. Joint paths for tonnes, wholesale and stall

Models, 2 January 2027. **The rule was written before running anything**, after S1 (wholesale and stall errors go together, +0.71). Only weeks that end by 31 December 2023.

## How the paths are made

* Each Monday keeps the three ranges in use, untouched: 200 values for each series, food and week, at equal steps of probability between the 19 published levels. Beyond 5 and 95 %, the last step goes on with the same slope.
* **The order is borrowed from past Mondays (Schaake).** 200 past Mondays are drawn with repetition among those whose four weeks were already known that Monday. The value with rank k goes to the path whose past error had rank k. Ties at random. The same past Monday serves the three series, the five foods and the four weeks, so the three kinds of link are kept.
* A Monday needs 26 known past Mondays. Before that there are no paths.
* **Rival:** the same 200 values, each series with its own draw of past Mondays. It keeps the order among foods and weeks and loses only the link between series.

## Rule

* **What is measured:** how many times the wholesale price is paid at the stall (stall ÷ wholesale), for each food and week. Not soles, because the wholesale series is an index.
* **Passes:** the 80 % range of that ratio holds 75 to 85 of 100, all foods and weeks together, **and** it is narrower than the rival's, with the range of the difference in width (blocks of 8 Mondays) without zero.
* **Stops:** it holds less than 75.
* If it holds more than 85 it doesn't pass either: it is written as «too wide».
* **Also reported, and it decides nothing:** the loss (7 levels) against the rival; each food and each week ahead; the same ratio with today's value repeated and its past errors, which is the simple way to do this without paths.
* One seed (1) for the paths. Two more only to say how much the draw moves the figures.

## Corrected, 2 January 01:34 Lima: **it does not pass, and it gets no seal**

Validation found an error of mine: the simple way started from the ratio of one week too early. With the last ratio known that Monday, the simple way wins: the joint paths lose 3.0 % more (from 10.6 more to 3.2 less; Validation, with what was seen each day). I repeated it with my program, now corrected, and with the last week already complete: 9.0 % more (1.8 to 18.2). The comparison with independent paths is right, but it was too easy a rival. To say how many times the wholesale price is paid at the stall, today's ratio and its own past changes are enough. What follows is what I wrote before.

## Result as first written (01:00 Lima)

**First, what it doesn't show:** against the simple way, today's ratio with its own past changes, no gain is seen (7.0 % less loss, from −1.7 to 13.4). What it beats is the same ranges each on its own. So S2 earns a weekly seal beside the ranges, and not the screen. (Asked for by Methods.)

73 Mondays (the first 31 only teach the order), five foods, four weeks. Program: `simulaciones/modelos/sistema/s2.py`.

| How | 80 % range of stall ÷ wholesale held | Its width (log) | Loss |
|---|---|---|---|
| **Joint paths** | **78.6** (73 to 84) | **0.43** | 0.0411 |
| The same ranges, each series on its own | 92.0 | 0.65 | 0.0434 |
| Today's ratio and its past changes | 65.3 | 0.36 | 0.0442 |

* 34.5 % narrower than the rival (33.3 to 35.6), and 5.3 % less loss (0.9 to 9.6). Against the simple way, 7.0 % less loss (−1.7 to 13.4): not seen.
* By food 76 to 81, by week ahead 78 to 80. With seeds 2 and 3: 78.3 and 78.8.
* Checked first with invented data: with a known link of 0.7 the width comes out as it should (0.196 against 0.199), and with no link both ways give the same.

**With the rule that Methods corrected** (`ataque-metodos.md`): less loss than independent paths, range without zero, 75 to 85 held, and one path per past Monday instead of 200. I read it after running the first version, so this is a second look at the same weeks. It passes too: the 80 % range held 77.8 (72 to 83) and the loss is 5.2 % less (0.6 to 9.6). With seeds 2 and 3, 4.9 (0.3 to 9.3) and 5.7 (1.0 to 10.2). The gain is real but thin: its lower end almost touches zero. One path per past Monday is the version to seal, because it doesn't look like more evidence than there is.

**What it can't say**
* Its range of uncertainty starts at 73, under the 75 of the rule. The rule looked at the figure and not at its range.
* The 73 Mondays have no crisis like December 2026. Joint paths are «for normal times» until sealed weeks say otherwise.
* These are the weeks with which the three rules were chosen, so their own ranges may look a little better than they are. The order was learned only from Mondays already known.
* It says what comes together with what. It does not say that wholesale moves the stall.

**What I would do next:** seal the 200 paths every Monday beside the ranges, off the screen. It costs seconds and changes no range. S3 can use `caminos()` as it is.

## Validation, 2 January 2027, 01:19 Lima: does not earn a seal

Repeated with my own program and my own runs of the signed rules (`simulaciones/s2_mio.py`, `s2_visto.py`; 70 Mondays of 2022 and 2023, no exam week used).

* **The calculation is right.** Mine: the 80 % range holds 77.7 (71 to 83), and 5.0 % less loss than each range on its own (0.4 to 9.4). Yours, 77.8 and 5.2.
* **The simple way was one week late.** `ult=real[:o-1]` stops at the week that ended eight days before, and adds the changes of h weeks to reach h+1. So it started from an old ratio and its range was too short: that is why it held 65.
* **Starting from the last ratio published before that Monday,** with the changes of the right length, read only as they were seen that day:

| Simple way | Held, 80 % | Loss | Joint paths lose |
|---|---|---|---|
| As it was | 65.3 | 0.0440 | 7.0 % less (−2.1 to 13.7) |
| **Last ratio known that Monday** | 73.8 (68 to 79) | 0.0397 | **3.0 % more** (from 10.6 more to 3.2 less) |
| The same, with its width corrected with its own errors | 78.9 (72 to 85) | 0.0396 | **3.3 % more** (from 9.5 more to 2.0 less) |

By week ahead: 1 % less the first one, 5 % more the third and the fourth. Lemon is the worst (22 % more); carrot is the only one where it helps (7 % less). With 200 paths, the same.

**What follows**
1. «Less loss than independent paths» was a rival too easy. Two hundred paths to tie with one subtraction don't deserve a weekly seal. The same as S9.
2. To say how many times the wholesale price is paid at the stall, today's ratio and its past changes are enough, with the corrected width. If someone wants it on the screen, that is what has to be proposed.
3. Nothing is read from the paths: neither «if arrivals fall 30 %» nor any other question between boxes. Tonnes barely go with prices (S1).
4. The signed ranges of each box don't change.

**What could still be wrong in mine:** 70 Mondays, already used to choose the rules; and a range that touches both signs. I say «no gain», not «it is worse».
