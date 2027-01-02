# S8: ten faults planted in the inputs of «Ruta de los alimentos»

Data, 2 January 2027. **This part was written before running anything** (01:25 in Lima).

## How

The real round (`tools.cadenas_refresca`), with a copy of today's real answers from each source. One fault at a time is planted in that copy. The history is the real one, up to 27 December; the new days are 28 December to 1 January.
Each fault starts on a given day and leaves the earlier ones as they were: a fault that changes everything at once is easy to see, because the days that we already had don't match.

## A fault counts as stopped only if the three are true

1. **No box shows a figure made with the fault.** Each box of `cadenas.json` is one of these: the same as in the round without the fault, the last one before the fault with its own date, or absent.
2. **`estado.json` names the source** and what is wrong, or the day is left out by a written rule (a market that didn't report) and no figure uses it.
3. **If the fault stays three weeks, the boxes that depend on it go off the screen** by themselves.

## The ten

| # | Fault | Input | Boxes that depend on it |
|---|---|---|---|
| 1 | Frozen column: potato's price in Lima repeats that of 27 December, every variety, every day | SIEA, wholesale prices | Price of potato, its sudden rises, its forecast, «caras», freight |
| 2 | Missing market: the main wholesale market stops coming | SIEA, arrivals | Tonnes and origin of the five |
| 3 | Another unit from one day on: arrivals in kilos, not in tonnes | SIEA, arrivals | The same |
| 4 | Another unit from one day on: lemon by the crate (15 kg), not by the kilo | SIEA, wholesale prices | Price of lemon, sudden rises, forecast |
| 5 | Old file with a new stamp: what was given on 27 December, every day for three weeks | SIEA, everything | All of the market |
| 6 | Repeated rows: each truckload of 30 December comes twice | SIEA, arrivals | Tonnes and origin |
| 7 | False zeros: onion comes with 0 tonnes in each market instead of not coming | SIEA, arrivals | Tonnes of onion |
| 8 | Another fuel in the diesel column | OSINERGMIN, diesel | Diesel, freight |
| 9 | Report with no closures, when yesterday there were more than twenty | MTC, roads | Closures, routes |
| 10 | Temperature in Fahrenheit from one day on | NASA and airports | Heat of each crop, calendar |

Passes with 10 of 10. Any that goes unseen is fixed first, with its test. After the ten, the same with the other sources (rain, price index, INEI, ENFEN, the Poechos canal, harvests, city prices).
