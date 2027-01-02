# S13. How long El Niño lasts, as paths

Research, 2 January 2027. The rule below was written at 00:57 in Lima, before running anything. Results go under it.

## What it is for

ENFEN gives, for each month from January to September 2027, how many chances in 100 each intensity has (Informe Técnico N.º 23, table 7). That table doesn't say which month follows which. «38 in 100 still warm in September» can be 38 paths that never cooled, or paths that cooled and warmed again. Crops and prices need whole paths: what was sown in March meets the sea of June.

**The three paths on the screen (1998, 1983 and «largo») are examples and not the range.** They have no chance attached.

## What comes out

One file, 1,000 paths by month, in °C over the usual (ICEN) and with ENFEN's intensity names. The first 200 alone also hold the percentages, because S2 works with 200.

* January to September: ENFEN's percentages.
* October to December: **not ENFEN**. Continued with how the index moved from September on in 1950-2025. Marked in its own column.
* How the months hang together: from the index of 1950-2025, what is left after discounting December (how wrong a forecast made in December would have been, and how that error lasts).

## Rule, before looking

1. **Percentages:** each intensity, each month, January to September, within 2 points of ENFEN's, with 1,000 paths and with the first 200. *It will pass by construction, because the paths are cut with those percentages: it checks the program and not the idea.* That is why there are two more.
2. **The link between months:** in each past year from 1951 to 2025, hidden from the count, a forecast is made from December. The error of «how many months from January to September were warm» (CRPS) has to be lower with linked months than with loose months, and the range of the difference, redrawing years, must not touch 0. It is also compared with «all in order» (the warmest path is the warmest every month). If that one wins, that one is used.
3. **Jumps:** at most 1 in 100 monthly changes may be larger than the largest one seen in the index since 1950.

**Stops if** 2 fails against loose months: then only ENFEN's percentages are handed over, without paths.

What it doesn't test: whether ENFEN's percentages are right. One event can't say that.

## Result, 2 January 2027, 01:12 in Lima: it passes the three, the third one barely

1. Percentages: 0.1 points off with 1,000 paths, 0.5 with the first 200.
2. Link between months: 22 % less error than loose months (16 to 28), 75 hidden years. Against «all in order» it is a tie (3 % less, from 6 less to 0.3 more), so **both sets are handed over**. Only the 17 years with a warm December: 27 % less than loose months, and 2 % more than in order (−4 to +7).
3. Jumps: 0.99 in 100. ENFEN's own table forces 0.75 whatever the paths: in June it puts 9 in 100 in cold, and a month earlier only 4 were below warm.

**Three things that one central path hides**
* ENFEN's «between July and August» is the middle: the last warm month is July or August in 28 of 100 paths, earlier in 34, later in 38.
* Warm in December: 14 in 100 (our own count, ENFEN stops in September). With a wider history, 17 to 22. Strong in December: 1 in 100.
* Other forecasters give more: two of the four models that IGP follows into spring are still warm, and so were 9 of 15 runs of the European Centre's one-year forecast for November.

Files: `interrelacion/expertos/caminos-nino/` (two sets, 1,000 numbered paths by 12 months, and how to use them). Code: `python/enso/cadenas/caminos_nino.py`, branch `claude/project-thread-q5u7fs`.
Next: a set from the European Centre's forecast of 5 January, and again with ENFEN's report of 15 January.
