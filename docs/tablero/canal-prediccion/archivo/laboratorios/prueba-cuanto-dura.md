# Trial: do NOAA's models (NMME) know how long the coastal warmth lasts?

**Written on 2 January 2027, 01:33 Lima, before downloading any run but December's.** *Changed before downloading:* NOAA keeps six months of each run and the February files are not there, so the starts are January and March. Crops, for Experts (S13) and the 2027 calendar.

**Already seen, so it does not count:** the December runs for February, April and June, 1992 to 2021 (`nino.md`): the same as «it stays as in November» for February and April, 13 % better for June. They are repeated here only to check the program.

* **What is predicted:** for each of the six months after the run, whether the coast is still warm (ICEN of the IGP over 0.5), and the ICEN itself.
* **Forecast:** average of the NMME models in 3–7° S, 90–82° W, in the runs of January and March, from 1991 on (NOAA CPC, redone runs). A straight line learned with the other years turns it into ICEN; the spread of its errors gives the probability.
* **Rivals, learned in the same way, with the year hidden:** (a) «it stays as it is»: the Niño 1+2 of the month before the run; (b) the usual frequency, which needs no model.
* **Also looked at, not a candidate:** both together (a) + NMME, which is what one would really use.
* **Score:** mean error of the probability (Brier) and of the whole range (CRPS), each month, averaged over months 2 to 6. Year by year, because the months of one year are one case.
* **Passes this stage if,** in both starts, its CRPS is 10 % lower than the best rival's, with all years **and** without 1997-98; and the 95 % range of the difference, redrawing years, does not touch zero with all years.
* **How much it could see** is computed first, without NMME, with invented forecasts that are 10, 20 and 30 % better than the best rival.
* **If it passes:** Experts get it as a second set of paths, beside ENFEN's. **If it does not:** the screen keeps ENFEN's percentages alone, and the models stay as opinions.
* **Limits known beforehand:** redone runs, not the ones issued at the time; few warm starts (about six); and this event is outside that record.

## Result (2 January 2027, 01:36 Lima): it does not pass, and it is worth keeping an eye on

**Before scoring:** a forecast truly 10 % better would have passed 92 to 98 times of 100, if its errors were as independent as the invented ones.

Error of the whole range (CRPS, °C of ICEN), 30 years, months 2 to 6 after the run. Lower is better:

| Runs of | NMME | «It stays as it is» | Usual | NMME against the best rival | Without 1997-98 |
|---|---|---|---|---|---|
| January, for March to July | 0.54 | 0.61 | 0.59 | 9 % better (−3 to 22) | 4 % (−6 to 16) |
| March, for May to September | 0.51 | 0.61 | 0.62 | 16 % better (−4 to 36) | 17 % (−4 to 35) |

* **January does not reach the 10 %, and both ranges touch zero.** By the rule, the screen keeps ENFEN's percentages alone.
* The probability of «still warm» (Brier) says the same: 0.18 against 0.21 in January, 0.17 against 0.22 in March.
* **Years that start warm:** in January (1992, 1995, 1998, 2003, 2016, 2019) NMME errs 0.57 and «it stays» 0.81. In March, with only three years (1998, 2016, 2017), it is the other way: 0.76 and 0.53. Too few to say anything.
* **What would tell:** the runs that were really issued since 2012, and the European ones since 1981, which need a Copernicus account. And this year's own months: the run of each month is saved.
* Program and data: `piloto/dura.py`, `piloto/nota-dura.py`, `piloto/potencia.py`, `piloto/nmme-hc.json`.
