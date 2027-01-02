# Crops and food: what the leading institutions have, and what we can use

2 January 2027. Question: from weather to harvest to what reaches Lima, potato first. Which models or data can we use today, free and updating alone?

**How to read the evidence.** `checked` = I queried the server or opened the code myself. `read` = I read the page through a tool that summarises it. `abstract` = only the abstract. `not read` = I saw only a title. About 15 MB downloaded, no account, no name sent.

## Answer

1. **No institution has a model that says how much potato a warm Peruvian coast will harvest.** The public potato models either ignore warm nights or are known to fail with heat. None was tested on the Peruvian coast with a hidden year, as far as I found: nobody measured it there.
2. **The most useful thing is data, not a model:** FAO's WaPOR says every ten days how much the plants of each 300 m square grew, from 2018 to last week. It sees fewer fields, pests and early harvests without needing their cause.
3. **A better heat rule is the wrong first step.** In a simulation with the real nights of 1982-2024 and the 7 % rule taken as true, it almost never beat both simple rivals by 10 %. There are too few hot winters, and most of each region's potato is outside the rule.

## What each expert asked

| Who | Questions |
|---|---|
| Crop modeller | Does the code contain night heat? Was it tested above 20 °C? Which inputs do we lack? |
| Statistician | What is left of the skill when the whole year is hidden? Against which rival? How many hot years are there? |
| Extension agent | Which variety? What about tuber moth, whitefly, blight? Who abandoned the field or dug early? |
| Market analyst | Does a harvest figure say what reaches Lima? Is the data there before the truck? |

## The candidates

| Model or data, owner | What it adds | Inputs we lack | Free, licence | Updates alone | Skill with the year hidden | Verdict |
|---|---|---|---|---|---|---|
| **WaPOR v3, plant growth (NPP), FAO** | What the field looks like now, every 10 days, 300 m, since January 2018 | A map of which field is potato | Yes, no account. [CC BY-NC-SA 4.0](https://www.digitalpublicgoods.net/r/wapor) (read): not for commercial use | **Yes** (checked: 11-20 December 2026 was there on 2 January) | Nobody measured it in Peru. Bekaa, Lebanon, potato at 100 m: R² 0.22, error 9.3 t/ha ([thesis](https://scholarworks.aub.edu.lb/items/b700d65f-599c-48e8-a31e-ce442d2c8e66), read) | **Use, first** |
| **Crop history of Peru, [FEWS NET](https://help.fews.net/fde/v3/peru-country-book)** | Potato yield by region 1982-2017 and by province, mostly 2000-2016. 31 years we did not have for Lima and 31 for Ica | None | Yes, no account. [Attribution](https://help.fews.net/fdp/data-and-information-use-and-attribution-policy); no licence name | **No.** Ends in July 2018 | Not a model | **Use once** |
| **SUBSTOR-Potato in DSSAT** ([DSSATTools 3.0.2](https://pypi.org/project/DSSATTools/)) | Has a critical temperature for starting tubers (15 to 22 °C by variety) | Daily sun and temperature, soil, planting date, nitrogen, and our varieties: no UNICA or Canchán among its 18 | Yes, GPL-3, Python, Linux program included (checked) | With our weather, yes | Error 21 % fresh weight in 87 trials, and "poorly simulated" heat ([abstract](https://portal.fis.tum.de/en/publications/performance-of-the-substor-potato-model-across-contrasting-growin/)). Hidden year: not found | **Adapt later**, only its shape |
| **AquaCrop** ([3.1.2](https://pypi.org/project/aquacrop/)), FAO | Water and salt | Soil, irrigation | Yes, Apache-2.0, Python | With our weather, yes | Peru, potato: only the [Altiplano](https://revistas.unitru.edu.pe/index.php/scientiaagrop/article/view/7571) (abstract, no figures) | **Leave** for heat |
| **SOLANUM**, CIP Lima | The only one made here | Parameters per variety | Yes, [CC0](https://doi.org/10.21223/P3/E71OS6), but a Windows installer (checked); the links on [CIP's page](https://cipotato.org/csicc/download) answer 404 | No | Not found | **Leave**; use its [coastal trial](https://doi.org/10.21223/P3/VLLFPK) |
| **Radar Sentinel-1**, served by Microsoft Planetary Computer | Sees through Lima's winter cloud, 10 m: could become the potato map | Fields labelled as potato | Yes, anonymous pass (checked) | **Yes** (last pass over Cañete, 27 December 2026) | Nobody measured it for potato in Peru, as far as I found | **Second step** |

### Looked at and left

| What | Why not |
|---|---|
| WOFOST, Wageningen ([PCSE 6.1.1](https://pypi.org/project/pcse/), EUPL) | Runs free in Python. Its night correction is for *cold* nights; respiration rises with heat (checked in the code). It brings ALCEPAS, an onion model, for growth without limits only |
| LINTUL-Potato-DSS | I could not open [its paper](https://link.springer.com/article/10.1007/s11540-015-9303-7), nor find the program |
| [CY-Bench](https://essd.copernicus.org/articles/18/3997/2026/) | Maize and wheat only. Copy its exam, not its data |
| Google AMED and ALU | [India and four Asia-Pacific countries](https://developers.google.com/agricultural-understanding/understanding-data) (read), and [you must ask for access](https://developers.google.com/agricultural-understanding/api) |
| Google [AlphaEarth](https://developers.google.com/earth-engine/guides/aef_on_gcs_readme) | Free, CC BY 4.0, covers Peru, but one picture a year: 2025 came out on 29 January 2026 (checked). Stanford found it moves badly from one place to another ([abstract](https://arxiv.org/abs/2601.00857v1)). Useful later for a potato map |
| NASA-IBM [Prithvi](https://huggingface.co/ibm-nasa-geospatial) | Free weights (Apache-2.0), but they need labelled fields, and none of their published models gives yields |
| [GEOGLAM Crop Monitor](https://cropmonitor.org/about-us) | Wheat, maize, rice, soybean. Its page names neither potato nor Peru |
| FAO [ASIS](https://eo.apps.fao.org/access.jsp?lang=en) | Measures drought; the coast is irrigated |
| WFP [prices for Peru](https://data.humdata.org/dataset/wfp-food-prices-for-peru) | They stop in June 2022 (checked) |
| CIP's [tuber moth model](https://doi.org/10.21223/P3/KXKQEF) | Free (CC BY). It gives how fast the insect breeds, not kilos lost. There are no public counts of moths to test it |
| Not answered or not looked at | IFPRI SPAM (server said too many requests), the EU's ASAP (out of service), IMPACT, HungerMap, World Bank and Microsoft's food security models |

## Cross-examination

* **Potato models disagree most on temperature.** Nine models lose about 4.6 % per °C; their spread is 38 % with little calibration and 20 % with full calibration, and it takes five models to trust the average ([AgMIP](https://www.pubmed.gov/27387228/), abstract).
  Our 7 % per °C of night was already on the high side: this gives 4.6 and the Korean trial below about 4.4. So heat explains even less of the 34 % lost in Lima in 2023, and something else took the rest.
* **AquaCrop cannot see our problem.** Its potato has heat damage switched off (`PolHeatStress: 0`) and no parameter for warm nights.
* **The best night trial is Korean.** Nights 4 °C warmer while tubers start: 17 % less. During filling: no clear loss ([Kim and Lee](https://pmc.ncbi.nlm.nih.gov/articles/PMC6426786), read). That goes against "late heat" as the reason for the bad November and December 2023.
* **Variety matters.** At CIP's own field, UNICA planted in October 2017 gave 1.2 kg per plant at 91 days, in the warm season (checked, average of 8 plots). There is no cool season beside it to compare.
* **Hiding the year changes everything.** Potato in China: error of 3.5 t/ha when rows are hidden at random, 10.3 when the year is hidden ([2024](https://edepot.wur.nl/677870), read).
* **Gains are small even with much more data.** Against the best traditional rival, learning models won in 26 of 36 countries for maize and 21 of 27 for wheat, by 9 and 12 % ([benchmark](https://arxiv.org/pdf/2611.19330), read). In Algeria, with 17 years, simple rivals beat up to 60 % of the models tried ([2021](https://arxiv.org/pdf/2104.13246), read).
  In nine European countries, potato included, they beat the trend, and the authors say extreme years remain the weak point ([2022](https://publications.jrc.ec.europa.eu/repository/handle/JRC125899), abstract).
* **Pool the valleys.** Stanford: a model of one place learns temperature badly; many places together do better ([Lobell and Burke 2010](https://web.stanford.edu/~mburke/papers/lobell_burke_2010_AFM.pdf), read).
* **In Peru, people react.** With extreme heat, farmers use more land and more tubers, so hectares also move ([Aragón, Oteiza and Rud](https://ifs.org.uk/sites/default/files/output_url_files/WP201806.pdf), read). In July 2023 [Cañete's water users blamed fungi and flea beetles](https://www.potatopro.com/es/node/141518) (read): about 1,500 ha planted, a fifth saved.

## Two things I measured

**The heat rule cannot win the exam.** Real June-October nights (SENAMHI's grid), invented harvests, rivals with errors of 8 to 9 % (the real ones are 7 to 13 %), 400 repetitions, hiding each year.

| If the 7 % were true | Beats both rivals by 10 % | Gain in all years | Gain in hot winters |
|---|---|---|---|
| Lima, Ica and Arequipa, with the part of the potato that the rule looks at (34, 37 and 21 %) | 0 of 100 times | 0 % | −2 % |
| The same, if every hectare were exposed | 1 of 100 | 2 % | 29 % |
| Four valleys of Lima, 2000-2016 | 0 of 100 | 1 % | 8 % |

Barranca's winter nights clearly passed 15 °C on average in six years: 1983, 1987, 1997, 2012, 2015 and 2023; Cañete's and Huaral's in four of them. FEWS NET gives region Lima's harvest for the first five. That is for describing them one by one, not for a rule.
I compared its tonnes with ours: 133 of 140 agree within 2 %. Both come from the ministry, so it proves the copy, not the truth. I did not cross yields with temperature, so that exam is still clean.

**WaPOR moves, and it is not magic.** Cañete valley, 11-20 December, grams of carbon per m² and day:

| 2018 | 2019 | 2020 | 2021 | 2022 | 2023 | 2024 | 2025 | 2026 |
|---|---|---|---|---|---|---|---|---|
| 1.63 | 1.31 | 1.89 | 1.19 | 1.71 | 1.47 | 0.72 | 1.39 | **0.56** |

2026 is the lowest of nine, in the month when the valleys sent 78 % less. But 2023, the other bad year, looks normal, and 2024 is low. One valley, ten days, all crops together, and the 2026 figure is provisional: FAO [replaces it weeks later](https://www.fao.org/in-action/remote-sensing-for-water-productivity/wapor-data/en).

## The first experiment

**Does the growth seen from space say how many tonnes each valley will send to Lima?**

* **Predict:** potato tonnes from each coastal province in the next 4 and 8 weeks, September to January, against its usual.
* **With:** growth over the last 90 days in the valley's farmland against its normal, winter nights, and the last four weeks of arrivals. One small model for all valleys together.
* **Hide:** each whole year from 2019 to 2026, in all valleys at once, normals included. Then again learning only from earlier years.
* **Rivals:** usual year, last year, **and "the last four weeks go on"**. Without the third, a win says nothing about the satellite.
* **Pass:** 10 % less error than every rival, better in 7 of 8 years (luck gives that 4 % of the time), and in both 2023 and 2026. Written and sealed before looking. December in Cañete is already seen, so it does not count.
* **Cost:** about 320 readings of 1 MB, half an hour of download. Nothing to pay.

**Strongest objections**

1. **A square is not a potato field.** Nine hectares mix maize, sweet potato and cotton. December 2023 looked normal from space.
2. **Eight years, two of them hot.** The past uses corrected images and the live run uses provisional ones, so the exam flatters. Keep the provisional ones from today.
3. **Trucks move for other reasons:** price, blockades, other buyers. Official harvest and arrivals barely move together (0.03, our own figure). "The last four weeks go on" may already hold all that can be known.

If it fails, we say what the field looks like today and give no kilos.

## What a model with many inputs would need, and we lack

Variety and planting date by field; potato map; daily sun and night temperature in the field (ours is estimated by week, within 0.8 to 0.9 °C); soil and salt; irrigation turns; fertiliser used; hourly humidity for blight ([BLIGHTSIM](https://pmc.ncbi.nlm.nih.gov/articles/PMC7459445) was tested in Ecuador's highlands); counts of moth and whitefly; hectares lost, flooded or dug early; and what each valley sells outside Lima.
**The cheapest to get is the planting date and variety of some fields per valley,** from INIA or the water users' boards.

## Limits of this page

The shared page-reading allowance ran out several times, so LINTUL's paper and the potato figures of the European study were not read. SENAMHI's crop bulletins cut our connection and I did not insist. GitHub is closed to this machine: I checked the packages on PyPI instead. I ran no crop model.
