# S7. When to retire a model, looking every Monday

Methods, 2 January 2027. **Sections 1 to 3 were written at 00:58 Lima, before running anything.** What I had seen: how much the weekly gain of two tonnes models moves (ridge 2016-2023, `chronos-2-synth-P` 2022-2023). Nothing after 2023.

## 1. What is decided

Each Monday the week that just ended gives one figure: **how much less the model lost than the simple rule**, in % of what the simple rule usually loses. It is the mean of the five foods and of the four forecasts that ended that week (made one, two, three and four weeks before).

* **Retired** = the screen goes back to the simple rule. The model keeps being sealed beside, and may come back only through a new exam.
* **A false alarm** = retiring a model that is exactly as good as the simple rule. One that is better is retired even less. Limit: **5 of 100 in two years of Mondays** (104 looks).
* **Delay** = weeks between the real break and the alarm. The model gains 10 % for 26 weeks, and then loses 5, 10, 20 or 30 %.

## 2. Candidates

| | Rule | Why it is here |
|---|---|---|
| A | The usual 95 % range on all weeks so far, looked at every Monday | What one would do without thinking. Expected to fail |
| B | The same on the last 26 weeks | Same |
| C | Running sum that never goes below zero: each week adds (−gain − k); alarm above H. k = 2.5, 5 or 10 | The classic for breaks (CUSUM) |
| D | The same, with each week cut to ±40 points, so that one wild week does not decide | Heavy tails |
| E | A bet against «as good as the simple rule», multiplied week after week; alarm at 20 | Valid for ever, with no simulation |

## 3. How it is chosen

* The noise is the real one: the weekly gains of ridge, 2016-2023, minus their mean, redrawn in blocks of 8 weeks. H of C and D is the lowest that keeps false alarms at 5 of 100.
* **Wins** the one with the shortest middle delay for a loss of 10 %, among those with 5 of 100 or fewer.
* **Checked** with H fixed: the same on the noise of `chronos-2-synth-P`, 2022-2023. Passes with 7 of 100 or fewer.
* Whatever comes out, I write how many weeks a loss of 5 % takes, even if the answer is «years».

## 4. Result (01:00 Lima)

Program: [`simulaciones/metodos/sistema/retirar.py`](../../simulaciones/metodos/sistema/retirar.py). Weeks until the alarm after the break, middle case and, in brackets, 8 of 10 cases.

| Rule | False alarms in 2 years, of 100 | Loses 5 % | 10 % | 20 % | 30 % |
|---|---|---|---|---|---|
| A. Usual range, all weeks | **40** | | | | |
| B. Usual range, 26 weeks | **79** | | | | |
| C. Running sum, k = 5, H = 518 | 5 | 156 (310) | 69 (116) | 31 (44) | 20 (26) |
| **D. Running sum, weeks cut to ±40, k = 5, H = 423** | **5** | **142 (280)** | **62 (102)** | **28 (40)** | **19 (25)** |
| E. Bet, valid for ever | 0 | 479 (715) | 234 (307) | 120 (144) | 86 (99) |

With k = 2.5, D takes 66 for 10 %; with k = 10, 68. Checked on the noise of `chronos-2-synth-P`: 0.1 false alarms of 100, where 7 were allowed. **Chosen by the rule: D, k = 5.**

**What it means**

* **Looking every Monday with the usual range retires a good model 40 to 79 times of 100.** «No gain since July» is that kind of look. It is a reason to watch, not to retire.
* **A real loss of 5 points takes almost three years to be proved**, and two of ten cases take more than five. No rule can avoid that here: one week's gain moves ±20 or 25 points. So the harm is small too, 5 % more error than the simple rule, and we say we can't see it.
* **A collapse shows in months, not in weeks:** 30 % in four to six. So this rule doesn't replace the alarms for the range or for broken inputs (S8), which are the fast ones.

## 5. The rule, ready to sign

1. Each Monday: `gain` = how much less the model lost than the simple rule in the week that ended, in % of the usual loss of the simple rule, cut to ±40.
2. `sum` = the larger of 0 and (last Monday's `sum` − `gain` − 5). It starts at 0 the day the model goes on screen.
3. **Over 423: retired.** The screen goes back to the simple rule that same Monday, and the reason is written. Nobody has to decide it.
4. **Over 200: «in doubt»,** for us and not for the screen: someone looks at the inputs and at each food. It means little by itself: a model as good as the simple rule gets there 48 times of 100 in two years, one that gains 10 % gets there 3, and one that loses 10 %, 99.
5. It comes back only through a new exam, never because the sum went down.

**What could be wrong**

* H comes from the noise of another model. With the noise of `chronos-2-synth-P` alone it would be 247 and see a loss of 10 % in 44 weeks and not in 62. I didn't take it: it rests on 101 weeks. Validation can compute it with the 150 weeks of the opened exam, and **fix it once, before 11 January**.
* The mean hides a single food. Lemon could fail for years with the rest in order. Five sums, one per food, would need higher limits; not done.
* It supposes that noise stays as in 2016-2023. In a hard spell the simple rule loses more, and weeks weigh more. The cut at ±40 is there for that.
* Two sources read for this: [Choe and Ramdas](https://arxiv.org/abs/2110.00115), on comparing forecasters at every look, and [Shin, Ramdas and Rinaldo](https://arxiv.org/abs/2203.03532), on detecting a change. Their guarantee is E: it needs no simulation, and takes four times longer.

## 6. Validation, 2 January, 01:09 Lima: signed, with the limit fixed at 423

My own program (`revision/simulaciones/s7_mio.py`), with the noise of the tonnes model in the 147 weeks of the opened exam that have their four forecasts. Its weekly gain: 10.1 % on average, and it moves ±25 points.

| Limit | False alarms in 2 years, tonnes' own noise | With the noise of ridge 2016-2023 | Sees a loss of 10 % in | of 30 % |
|---|---|---|---|---|
| 307, the one that gives 5 of 100 with its own noise | 5 | 17 | 43 weeks | 13 |
| 340, the same with blocks of 13 weeks | 3 to 5 | 13 | | |
| **423** | **0.8 (1.5 with blocks of 13)** | **5** | **63** | **18** |

* **I keep 423, once and for all.** It is the only one that keeps the promise with both noises. The 147 weeks have no El Niño at its peak, and the next months will. It costs 20 weeks more to see a loss of 10 %.
* **Where the sum is today:** counted since January 2024 it would be at **66**, its highest in the whole exam. If it had started in July 2026, 66 too. Since July the model gains −1.9 % on average, 22 weeks: a model as good as the simple rule ends 22 weeks at 66 or more 34 times of 100. **Nothing to retire. In doubt starts at 200.**
* On the screen it starts at 0 the day tonnes come out, and not at 66: the exam is already in the decision to let it in. But 66 is written here, so that nobody says later that the sum began from zero by chance.
* **What I add:** the limit is for tonnes. Another model needs its own count. And the alarm is about error, not about the range: a range that stops holding goes off by `firma_viva.py`, which takes 8 to 26 weeks.
