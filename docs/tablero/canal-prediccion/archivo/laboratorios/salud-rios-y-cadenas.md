# Health, rivers and chains of forecasts: what Peru can use today

2 January 2027. How each claim is known: **[R]** read at the source through a page reader that returns extracts; **[T]** seen only as a title or search result; **[M]** measured today with small requests, no account; **[I]** my inference.

## Answer

Two keyless river sources work today and disagree by almost four times on the size of the 2017 Piura flood: one looks too high, the other too low (the observed peak still needs confirming). Use them for *when* and *how unusual*, never for raw m³/s. For dengue, copy the published northern Peru recipe: a plain median of simple models. No live, public, scored river or dengue forecast for Peru was found.

## Questions asked first

- **Epidemiologist:** How long after the rain does dengue rise? Do climate inputs beat last month's count? Was any Peru forecast tested in 2017 or 2023? Who publishes now? How late are the counts?
- **Hydrologist:** Do global models see short, dry coastal rivers? Is the level right, or only the ranking? Did they catch 1983, 1998 and 2017? What does Poechos dam break?
- **Statistician:** What is the naive rival? Mean or median? When do learned weights pay? Was the past forecast made with data from its own future? How many independent extremes are there?
- **Civil defence chief:** How many days of notice? How many false alarms per catch? Whose number rules? What happens just below the trigger?

## Candidates

| What, owner | Adds here | Access and licence | Updates itself | Past forecasts | Skill in Peru | Verdict |
|---|---|---|---|---|---|---|
| **GEOGLOWS river forecast** (GEOGLOWS/ECMWF) | 15 days, 51 members, every river | No key [M]; [CC BY 4.0](https://geoglows.ecmwf.int/license) [R] | Daily; 1 Jan issue present [M] | 915 daily issues since 1 Jul 2024 in a [public archive](https://geoglows-v2-forecasts.s3.us-west-2.amazonaws.com/?list-type=2&delimiter=/), about 16 MB per issue; simulated flow since 1940 [M] | Peru case study [cited without numbers](https://www.preprints.org/manuscript/202609.2578/v1) [R]; my check below | **Use**, as rank |
| **Google GRRR + Flood API** (Google) | Ten years of past daily forecasts | [Files](https://storage.googleapis.com/storage/v1/b/flood-forecasting/o?delimiter=/&prefix=hydrologic_predictions/) open [M]; live API needs [approval and a key, no charge, CC BY 4.0](https://developers.google.com/flood-forecasting.md) [R]; 403 without one [M] | Files refreshed 20 Dec, data to Oct 2026 [M] | 3,945 daily issues from 2016, 11 lead days, about 18 MB per block of 128 rivers [M] | Nobody measured it there, in what I read | **Use to test**; request the API |
| **Northern Peru dengue ensemble** (Oxford: Mills, Kraemer, Donnelly) | Tested recipe for 14 provinces of Piura, Tumbes, Lambayeque | [Paper](https://pmc.ncbi.nlm.nih.gov/articles/PMC12588092/) CC BY [R]; code licence not checked | No | Tested 2018–2021, one month ahead | Median of models 0.34, no-change 0.38 (lower is better) [R] | **Adapt** |
| **hubverse + WIS** (US and European hubs) | Forecast format, median ensemble, scoring | MIT ([hubEnsembles](https://raw.githubusercontent.com/hubverse-org/hubEnsembles/main/DESCRIPTION)) [M] | Software | – | – | **Adapt** |
| **GloFAS** (Copernicus) | Comparison voice | 401 without an account at [EWDS](https://ewds.climate.copernicus.eu/datasets/cems-glofas-forecast); [Open-Meteo](https://flood-api.open-meteo.com/v1/flood?latitude=-5.125&longitude=-80.675&daily=river_discharge) serves it keyless [M], terms not read | Daily | Reforecasts, with account | Weak, see below | **Leave** |
| **InfoDengue / Mosqlimate** (Fiocruz, FGV) | Sprint rules, correction of late counts | [InfoDengue API](https://info.dengue.mat.br/api/alertcity?geocode=3304557&disease=dengue&format=csv&ew_start=40&ew_end=42&ey_start=2026&ey_end=2026) keyless; Mosqlimate 401 [M] | Weekly | Yes | Brazil only | **Copy the rules** |

Also looked at: **NASA LHASA** landslides, whose data host did not answer from here. **Johns Hopkins** malaria warning for the Peruvian Amazon, seen only as [conference slides and abstracts](https://ui.adsabs.harvard.edu/abs/2017AGUFMNH53A0136P) [T], with no live public feed found. **Microsoft**, for which one search found no Peru product. **CDC Perú and US CDC** held a workshop on predictive dengue models on 2–3 December; [its note publishes no forecast](https://www.dge.gob.pe/portalnuevo/informacion-publica/prensa/cdc-peru-y-cdc-de-estados-unidos-fortalecen-el-uso-de-modelos-predictivos-y-alertas-tempranas-frente-al-dengue-en-el-contexto-de-el-nino/) [R]. **PAHO** has a [situation analysis dated 19 December](https://www.paho.org/en/documents/public-health-situation-analysis-nino-americas-2026-2027-updated-19-december-2026) [T].

## My check on the Piura river (one river, a few readings: a clue, not a skill score)

River points were chosen by location (GEOGLOWS 670067095, Google subhybas_6120340470) and not confirmed against a station table.

| Piura at the city, m³/s | GEOGLOWS | Google GRRR | Observed |
|---|---|---|---|
| Largest day of 2017 | 4,716 | 1,229 | about 3,470, from memory: confirm with SENAMHI |
| Largest day of 1998 | 9,319 | 2,068 | not checked |
| 29 Dec 2026, issued 22 Dec (median; middle half) | 2,447 (1,685–2,964) | no live access | [1,900 at 16:00](https://www.infobae.com/peru/2026/12/29/alerta-roja-en-piura-rio-alcanza-los-1900-ms-y-el-chira-supera-los-3000-ms-ante-riesgo-de-desbordes-e-inundaciones/) [R] |
| 31 Dec 2026, issued 26 Dec | 3,012 (2,211–4,072) | no live access | [1,880](https://piuravirtual.com/rio-piura-vuelve-a-crecer-jueves-31-diciembre-2026-tambogrande-rojo-chulucanas-aviso-senamhi-puentes/) [T] |

- **Timing was good once.** GEOGLOWS showed the 29 December rise seven days ahead, 29% too high. Two days later it was 60% too high and the reading fell below its middle half.
- **Ranking agrees.** Since 1981 both models put 1998, 1983 and 2017 on top, the same three that [Keating et al.](https://nhess.copernicus.org/articles/21/2215/2021/nhess-21-2215-2021.html) call the largest [R]. Their yearly peaks correlate at 0.88 in rank (46 years).
- **GloFAS is low.** It gave about 754 for 29 December in the nearest large-river cell [M]. An older study found it "not able to fully capture the flow regime" of the Piura ([HR Wallingford](https://eprints.hrwallingford.com/1213/1/Flood-predictions-of_GloFAS-forecasts-in-Peru.pdf)) [R].
- **Now.** The 1 January issue has its median peaking near 3,575 on 3 January. In its own history since 1981 only 1998, 1983, 2017 and 1992 went higher. It has been running high, so SENAMHI's figure rules.
- **Fault found.** The GEOGLOWS return-period service answered with error 500. Compute the ranks from its history instead.

Tumbes, Chira and Rímac also return forecasts. I compared none of them with observations. The Chira is the riskiest to use: on 29 December Poechos was releasing 2,300 m³/s [R, Infobae], and I doubt a global model knows the dam's decisions [I].

## Lessons on linking and combining

1. **Start with the plain median.** In Europe, for cases four weeks ahead, the mean scored 1.12 against the baseline (worse than naive) and the median 0.78 ([Sherratt](https://pmc.ncbi.nlm.nih.gov/articles/PMC10238088)). In northern Peru the untrained median beat the trained mix, 0.34 to 0.36. In the Iquitos and San Juan dengue challenge only the simple ensemble beat the null model on every target ([Johansson](https://pmc.ncbi.nlm.nih.gov/articles/PMC6883829/)). [R]
2. **Elaborate models often lose to naive ones.** COVID cases: 7 of 22 team models beat the baseline by state ([Lopez](https://pmc.ncbi.nlm.nih.gov/articles/PMC11098513)). Flu: 6 of 23 in 2021–22, then 12 of 18 ([FluSight](https://pmc.ncbi.nlm.nih.gov/articles/pmid/38168429)). Against that, two thirds did beat it for COVID deaths ([Cramer](https://pure.psu.edu/en/publications/evaluation-of-individual-and-ensemble-probabilistic-forecasts-of-/)). In northern Peru the climate-driven Bayesian model was the worst alone (0.52). [R]
3. **Learn weights only from a long, stable record.** They helped for US deaths and hurt for US cases and in Europe, partly because good teams stopped or changed ([Ray](https://arxiv.org/pdf/2201.12387)) [R]. One extreme El Niño is not such a record [I].
4. **Ranges fail exactly when things change.** 95% ranges held under 50% of cases in the growth phases of COVID waves (Lopez). FluSight's worst week held 29%. No model caught Brazil's record 2024 dengue season ([sprint](https://www.medrxiv.org/content/10.1101/2025.05.12.25327419.full.pdf)). Widen ranges this summer and publish how often they hold. [R]
5. **Each link loses skill, and fixing one can hurt the end.** Google's river skill (NSE) falls from 0.78 on the same day to about 0.50 at seven days; a better weather input lifts that to 0.64 ([Nearing 2026 preprint](https://egusphere.copernicus.org/preprints/2026/egusphere-2026-2283/egusphere-2026-2283.pdf)). In Peru, correcting GloFAS improved its scores but cut the reported floods it caught from 82% to 65% ([Bischiniotis, abstract](https://research.vu.nl/en/publications/evaluation-of-a-global-ensemble-flood-prediction-system-in-peru/)). [R]

**What follows for the chain [I].** Pass whole scenarios, not the middle value, to the next link. Correct the level at each link. Score every link *and* the end, each against a shortcut that skips the chain. Nobody measured a full weather-to-household chain in Peru, in what I read.

**At the far end, gains are small.** FEWS NET was right about 78% of the time against about 76% for "no change"; the source prints the latter as 0.76% ([evaluation](https://arxiv.org/html/2410.09384v1)) [R]. A WFP forecasting paper I read [shows no naive rival at all](https://arxiv.org/html/2312.00626v1) [R].

**On triggers.** The Peruvian Red Cross rule needs 75% probability of passing the 80th percentile of seasonal flow. In 2014 the flow fell 25 m³/s short and nothing was triggered (Keating) [R]. Publish the probability, not only yes or no.

**Dengue clock.** Of 57,246 cases in the 2023 cyclone districts, 38,209 were attributed to the cyclone, with the peak between 20 May and 16 June ([Yaku study](https://medrxiv.org/content/10.1101/2024.10.23.24309838v1.full-text)) [R]. Rain in late December therefore points to a watch window from about March [I].

## First experiment: does a global river model beat "no change" on the Piura?

1. Download one block (number 4843, about 18 MB) of Google's past forecasts, 2016 to October 2026. Check the river identifiers on arrival.
2. Turn model flow into SENAMHI flow by rank, learning from other years only, leaving out whole rainy seasons.
3. For 1 to 7 days ahead, forecast the flow range and the chance of passing SENAMHI's 900 and 1,300 m³/s thresholds.
4. Rivals: no change, usual flow for the week, and SENAMHI's own notice. Combination: plain median.
5. Score with the weighted interval score on logarithms, plus the Brier score for thresholds. Report 2017 and 2023 separately.
6. In parallel, seal GEOGLOWS every week from now. Decide beforehand: if the median does not beat "no change" at 3 to 7 days, it is not published.

If it passes, the next link is river to road cut.

**Strongest objections**

1. **The test flatters, and may not transfer.** The 2026 Google model may have trained on years that include 2017 and 2023, and its past forecasts are single values. The live source would be a different model, GEOGLOWS, whose archive starts in July 2024.
2. **Level correction rests on two or three floods.** The models err by large factors in opposite directions, and SENAMHI's long flow record is [available only on request](https://nhess.copernicus.org/articles/21/2215/2021/nhess-21-2215-2021.html) [R].
3. **A second number during a red alert can do harm.** SENAMHI must come first. At one or two days "no change" may do just as well.

## Gaps

- The reading quota ran out. **Not read:** the 2024 Nature paper, PAHO's report, hubverse documentation, LHASA validation, quantile averaging against linear pool, and studies of carrying uncertainty between links.
- The University of Reading repository refused programs. I tried a copy on another host, which was blocked, and stopped. The Bischiniotis figures come from the abstract on a coauthor's university page.
- The 2026 Google folder carries no licence file; the 2024 one has CC BY 4.0 [M]. Ask before republishing.
- I did not test the dengue code or whether Google's live service covers these Peruvian rivers.
- Traffic: about 16 MB of data plus one 5 MB software package. No name, email or project was sent.
