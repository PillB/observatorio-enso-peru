# Causal learning for time series, by someone who distrusts learned graphs

2 January 2027. **S** = opened and read; **Sa** = only its summary page opened; **own** = my arithmetic or judgement. Most 2026 items are preprints.

**In one line:** do not let the data draw our map. Draw it by hand from logistics, try to break it, measure effects only from dated shocks, and pass uncertainty along the chain as whole sampled paths.

1. **Can data alone give us the map?** No. A 2026 tutorial finds no general-purpose method, and most do poorly on real rivers ([S](https://arxiv.org/pdf/2610.13430)). In a 2023 survey the methods disagreed strongly; on brain data 61 to 84 % of the links they declared were false ([S](https://arxiv.org/pdf/2303.15027)).

2. **Where the true graph is known?** CausalRivers, 2025, random groups of 3 and 5 rivers (0.5 is a coin toss, 1 perfect; settings chosen afterwards, so optimistic): plain linear VAR 0.82 and 0.80; VARLiNGAM 0.79 and 0.75; PCMCI 0.65 and 0.65; DYNOTEARS 0.50 and 0.61. The rule «the small river flows into the big one» gets 0.79 and 0.75 ([S](https://arxiv.org/pdf/2503.17452)). CausalTime, 2024, half synthetic: PCMCI 0.53 to 0.70, best neural method 0.62 to 0.89 ([S](https://arxiv.org/pdf/2310.01753)).

3. **Are 360 weeks enough?** Not for 20 series. In the PCMCI+ author's simulations (20 series, autocorrelation up to 0.95) it finds 35 % of true lagged links with 200 points, about 51 % with 500 and 62 % with 1,000 ([S](https://arxiv.org/pdf/2003.03685), fig. S12, partly read off the plot): about 43 % at 360 (own), in an ideal world with no hidden cause. So «no link found» means nothing. Two unrelated series with autocorrelation 0.9 carry about 38 independent weeks (own). Trucks take a day or two, so cause and effect share a week and direction can be lost (source in 1). A separate map for El Niño is further away: that method was tested on 3,000 points or more, with regimes that return many times ([S](https://arxiv.org/pdf/2007.00267)); we have one.

4. **Do networks that learn a graph forecast better?** On traffic, yes. A 2026 audit against a good linear rival: 15 to 35 % better on traffic, about 5 % or nothing on most other sets ([S](https://arxiv.org/pdf/2608.20980)). Modelling links between series hurt on exchange rates, by about 8 % ([S](https://arxiv.org/pdf/2310.06119)).

5. **Does the learned graph mean anything?** Rarely. With a random graph instead, one model's error moved only −4.8 to +3.0 % (others −38 to +24 %), and only one model's graph resembled the true one ([S](https://arxiv.org/pdf/2109.04979), 2021).

6. **What identifies the effect of a closed road?** A dated closure not caused by prices, markets that did not use the road, and no different trend before. Roads close and reopen: usual fixed-effects regressions are then biased if effects differ, and there is an estimator for this case ([S](https://arxiv.org/pdf/2007.04267), 2026). Usual errors mislead with few events: 84 % false alarms with one treated case and 15 % with five, not 5 % ([S](https://arxiv.org/pdf/2504.19841), 2026). Ranking the event week among ordinary weeks works with one case ([S](https://arxiv.org/pdf/1712.09089v9), 2021). Yardstick: closures of the Bogotá–Villavicencio road raised wholesale prices about 0.8 % nationally and near 2 % in Bogotá ([Sa](https://www.banrep.gov.co/en/publications-research/working-papers-regional-urban-economics/impact-closures-bogota-villavicencio), 2026).

7. **Does double machine learning rescue us?** It cleans many controls; it does not create identification. With 200 points: 2 to 3 % bias, and 95 % ranges that cover 91 to 93 %, if its assumptions hold ([S](https://arxiv.org/pdf/2603.10999), 2026). Arrivals and price move each other, so for us they need an outside shock (own).

8. **What sensitivity analysis is expected?** How big must the violation be to erase the effect: measured against the worst gap before the event ([Sa](https://economics.mit.edu/research/publications/more-credible-approach-parallel-trends)), or as the strength of a hidden cause ([S](https://arxiv.org/html/2510.09064v1), 2025).

9. **Can we multiply rain → road → arrivals → wholesale → stall?** Only if links are linear, do not interact, share no hidden cause, and their strengths are unrelated across events. Published example: both average links are +0.2 and the true chained effect is *negative* ([S](https://imai.sites.fas.harvard.edu/research/files/mediationP.pdf), 2011). Over time it is a *sum* of products, one per intermediate week ([S](https://arxiv.org/pdf/2509.05284), 2026). Closed roads also move prices through fear and fuel, which the product misses (own).

10. **How do an effect and a forecast live together?** Apart. Causal forecasters win when somebody changes the action and lose a little in ordinary weeks: Zalando's sale week, error 61 against 80, 66 against 88, 64 against 63; ordinary test 2022, 60 against 55 ([S](https://arxiv.org/pdf/2312.15282), 2024). Chronos-2 with «what if» inputs: skill 67 % for values already seen, 26 % for new ones ([S](https://arxiv.org/pdf/2610.26582), 2026). Keeping only «causal» variables did not help: all variables won in 16 of 16 tasks, even in new places ([S](https://ar5iv.labs.arxiv.org/html/2402.09891), 2024).

11. **What does it cost that every box lives alone?** Giving Chronos-2 one central path of another series cut the real coverage of its 80 % range from 69-77 % to 37-46 %; giving it 100 sampled paths brought back 65-74 % ([S](https://arxiv.org/pdf/2611.39397), 2026).

12. **Do two problems together weigh more than their sum?** An interaction half the size of the main effect needs 16 times the data; one of equal size, 4 times ([S](https://statmodeling.stat.columbia.edu/2018/03/15/need16/)). With 20 weeks of A, 20 of B and 4 of both, the extra must exceed 1.7 times the usual noise of an event to be seen 8 times in 10 (own). Fix the scale first: a sum in soles is not a sum in per cent. Synergy can be shown with a wide panel: heat with drought hit US soy 3 to 4 times harder than either alone, in 389 counties over 35 years ([S](https://esd.copernicus.org/articles/12/1371/2021/esd-12-1371-2021.pdf)).

**Where sources disagree.** On synthetic data with 500 to 1,000 points, neural discovery is usually best ([S](https://arxiv.org/html/2602.07915)); on real rivers nothing shows it beats linear. I trust the rivers. «Causal variables do not help» and «causal forecasters help» answer different questions: a new place, or an action we change.

| Technique | What it needs | Do we have it | Published gain over a simple rival | How it failed | Smallest test | Verdict |
|---|---|---|---|---|---|---|
| Sampled paths along the chain | Joint draws of tonnes, wholesale, stall | Yes, from past errors | Coverage 37-46 → 65-74 % | Still under 80 % | Wholesale → stall, 5 foods, past Mondays: one central path against 200 paths; 80 % coverage and range score | **Try 1** |
| Event effect = price minus the forecast made before it | Frozen forecasts, dated events | Forecasts yes (older weeks re-run); dates to check | Valid with one case | Market saw it coming; another shock that week | Ten dated closures: rank each error among ordinary weeks; repeat with false dates | **Try 2** |
| Hand-drawn map + shuffled names ([S](https://arxiv.org/pdf/2305.09565)) or one extreme event ([S](https://arxiv.org/pdf/2607.12145)) | Map of 6 to 8 boxes, errors of each | Yes | Rejects clearly wrong maps | Passing is not proof; rows must be independent, so use errors | Our map against 1,000 shuffles, with a decoy series | **Try 3** |
| Product of links against the direct effect | Same events by both routes | Partly | A check, not a model | Few events, wide ranges | Closed road → Lima price both ways; if they differ, do not publish the product | **Try 4** |
| Panel of closures, on-and-off estimator, sensitivity | Date, road, foods, markets not using it | Prices yes; closures by route to check | Removes a known bias | Spill-over to «untouched» markets | One road, 3 foods, 25 departments; report the violation that erases the effect | **Try 5** |
| Double machine learning | Outside shock | No | See 7 | Hidden lasting causes | After Try 5 | Wait |
| Interaction «two at once» | Ten or more joint weeks | Probably not | Wide panels only | See 12 | Count joint weeks; show the smallest visible extra | Wait |
| PCMCI+ with resampling ([S](https://arxiv.org/pdf/2306.08946)) | 500+ points, few series | No | Beats plain PCMCI+, simulated | PCMCI 0.65 on rivers | Only to hunt for a missing arrow, with decoys | Wait |
| VARLiNGAM, DYNOTEARS, neural Granger, regime maps, learned-graph networks | Thousands of points or dense sensors | No | Traffic and simulations | See 2 to 5 | – | Discard |
| Chronos-2 as «what if» | Many past events like the new one | No | 67 % skill on seen values, 26 % on new | Worst where we need it | – | Discard for effects, keep for forecasts |
| Only causal variables in forecasts | – | – | None: lost 16 of 16 | See 10 | – | Discard |

**House rule I propose (own).** Three separate files: the forecast (never told the effect), the effect (measured on the errors of frozen forecasts) and the scenario (one plus the other, labelled). Score each alone.
