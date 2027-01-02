# Weather and sub-seasonal forecasts: what Peru can use today

Written 2 January 2027, operational-forecaster viewpoint. Labels: **[read]** = opened at the source; **[tested]** = request made from this machine today; **[link only]** = seen in a search, not opened. Requests carried no name, email or project name. No account was used.

## Answer

**The gap can be filled today.** ECMWF's sub-seasonal ensemble (here "EC46") gives night minimum temperature for 46 days, 51 members, every day, with no account, through Open-Meteo. In a small pilot on 2026 it beat the 1997-98 fill on average, but **not everywhere and not always**: from April to July, on the coast, the 1997 fill was better. It must be corrected with station data before anyone sees it.

## The questions each expert asked

| Who | Question | Answer |
|---|---|---|
| Forecaster | Who gives night minimum beyond 15 days, free, today? | EC46 (46 days), GEFS (35 days), CFSv2 (about 10 months), SEAS5 (7 months). None is an AI model. |
| Forecaster | Do AI models fail in record years? | For record heat, cold and wind, yes: they under-predict records at almost all leads (below). |
| Statistician | Which past runs can we test on 2023 and 2026? | GEFS and CFSv2 both years; ECMWF 15-day both years; EC46 only from 1 April 2026. |
| Statistician | Is it better than doing nothing clever? | On average yes; at Lima and Piura no (pilot, below). |
| Farmer adviser | Does a 15 °C yes/no forecast change a decision now? | Not at the airports: on the coast every week was above 15 °C, in the highlands every week below. |
| Farmer adviser | When will coastal nights fall below 15 °C again? | Beyond 46 days. Only SEAS5 or CFSv2 reach it, and nobody has measured that here. |
| Licence lawyer | May a public project republish it? | ECMWF: CC BY 4.0, yes with credit. Open-Meteo: free service only for non-commercial use. |
| Licence lawyer | What can disappear? | Open-Meteo deletes individual members after a month. NOAA's server held only 2 days of HGEFS and 10 of AIGFS. |

## Candidates

| Model, owner | What and how far | Members | Free, licence, self-updating | Past forecasts | Verdict |
|---|---|---|---|---|---|
| **EC46**, ECMWF, via Open-Meteo | Night minimum, rain; 46 days; 36 km; daily about 20:30 UTC [read 1, tested] | 51 | Yes. Data CC BY 4.0 [read 2, 3]; service non-commercial, under 10,000 calls a day [read 4] | Ensemble **mean** of each run since 1 April 2026; members one month [tested] | **Use, corrected** |
| **GEFS v12**, NOAA | Night minimum and rain; 35 days from the 00 UTC run [tested] | 30 + control | Yes, no account (AWS) | Live 35-day runs since 23 Sept 2020. Re-runs 2000-2019, 35 days on Wednesdays, 11 members [tested] | **Use as second model and test bench** |
| **SEAS5**, ECMWF | Night minimum; 7 months; monthly | 51 | Open-Meteo as above, or an open AWS copy, Copernicus licence [read 5] | 1981-2016 re-runs and 2017 to now, so 1982-83, 1997-98, 2017, 2023 [read 5; files listed, not opened; 50-100 MB blocks] | **Adapt**, for "when will it cool" |
| **IFS ENS and AIFS ENS**, ECMWF open data | IFS: night minimum (3-hourly) and rain, 15 days. AIFS: no minimum, only 6-hourly temperature [read 6, tested] | 50 + control | Yes, CC BY 4.0 [read 6] | AWS copy: IFS since 18 Jan 2023, **including March 2023**; AIFS ENS since 2 July 2025. The March 2024 files hold 2 m temperature but no minimum field [tested] | **Keep IFS for rain; add AIFS as a second opinion** |
| **WeatherNext 2**, Google DeepMind, via Open-Meteo | Night minimum and rain; 15 days [read 7, tested] | 64 | Yes, non-commercial service. Google: own terms for the first hour, then CC BY 4.0; direct access needs a form and a Google account [read 8] | Via Open-Meteo only days. At Google since 2022, with the form | **Adapt**: second opinion, days 1-15 |
| **CFSv2**, NOAA | Night minimum; about 10 months; 4 runs a day [tested] | lagged | Yes, no account (AWS) | Since 31 Oct 2018 [tested]; 9-month re-runs 1982-2011 [read 9] | **Reserve**: old. Its raw sea is 2-3 °C too warm off Peru [read 10] |

**Left aside, and why**
- **AIFS-SUBS** (ECMWF's AI sub-seasonal model, 101 members, live since about 2 December 2026, date from a page title): public charts and weights (CC BY 4.0 [tested]), but I found no free data feed, and the open-data folder has none [tested]. It has no night minimum and no day-night cycle, and runs cooler than the IFS in weeks 5-6 [read 11]. Its paper calls tropical temperature "notably worse" in weeks 5-6 [read 12]. **Look again in three months.**
- **AIGFS, AIGEFS, HGEFS** (NOAA, 16 days): live and free [tested]. HGEFS publishes only statistics, not members [tested]. NOAA's "18 to 24 hours more skill" is its own claim and global [read 13]. I found no score for Peru.
- **Aurora** (MIT), **FourCastNet 3** and **ACE2** (Apache 2.0) [licences tested]: weights, not a service. We would have to run them on a graphics card. NeuralGCM and Pangu: same problem; licences not checked. NOAA does run GraphCast, Pangu and FourCastNet daily to 10 days, with files back to 2020-2022 [read 14, tested], so AI can be tested on March 2023. Each GraphCast file is 9 GB.
- **SFS beta** (NOAA's successor to CFSv2): experimental, monthly data [read 15].
- **The Geophysical Institute of Peru (IGP)** has a regional ocean-atmosphere system for Peru and Ecuador, up to 7 months, tested on 34 starts from 2022 to 2025. It is a preprint, and its rain correlation is only 0.15 in the central Andes [read 10]. I found no public feed. **Worth a letter from the owner.**

## What independent evidence says

- **Records.** On record heat, cold and wind (2018 and 2020), ECMWF's physics model beat GraphCast, Pangu and FuXi at almost all leads, tropics included. The AI error grows with the size of the record, as if capped [read 16]. A later review agrees, and says the evidence on extreme rain is mixed [read 17]. **Nobody measured it for a record El Niño on the Peruvian coast.**
- **Weeks 3-4 are hard.** In ECMWF's AI Weather Quest only 7 models beat climatology at both leads in December-February 2025-26. The steadiest winners *correct* ECMWF's forecast; they do not replace it [read 18]. Scores are global; I found none for Peru.
- **Rain.** Sub-seasonal rain skill is mostly in the tropics, driven by El Niño and the Madden-Julian Oscillation, with ECMWF among the best [read 19]. That is encouraging for Piura, but not measured there. In 2015-16 the sea was at record warmth and the coast did **not** get extreme rain [read 20].
- **Central coast, 1 day ahead.** Simple station-based equations beat both the official forecast and the numerical model: error 0.74-1.76 °C against 0.88-4.21 °C, maximum and minimum together [read 21]. Local correction matters more than the brand of model.
- **India's monsoon.** AI models blended with a strong local baseline beat either alone, out to four weeks. Lesson: compare against what people already know, not a plain average [read 22].

## My pilot (first look, not proof)

Rule fixed before seeing any score. 37 Monday runs, 6 April to 21 December 2026. Airport minima from Iowa State's public archive. Target: the weekly mean night minimum. Correction: the average error of the previous 28 days. Average error in °C at the six airports with 1997 data (Lima, Pisco, Chiclayo, Piura, Arequipa, Cusco):

| Method | Weeks 1-2 | Weeks 3-6 |
|---|---|---|
| EC46 raw | 1.81 | 1.99 |
| **EC46 corrected** | **0.76** | **1.04** |
| Last 28 days' anomaly, carried forward | 0.90 | 1.20 |
| 1997 fill, raw | 1.49 | 1.56 |
| 1997 fill, shifted to recent level | 1.06 | 1.27 |

**Evidence against it:**
- **Coast, runs from April to July, weeks 3-6:** corrected EC46 1.36, 1997 fill **0.74**. Runs from August on: 0.62 against 2.62. The winner flipped.
- **Piura:** simply repeating the last 14 days won at every lead. **Lima:** a simple method matched or beat EC46 at every lead.
- **Week 6:** it beat the carried-forward anomaly in only 19 of 32 runs. Those runs overlap, so the independent cases are far fewer. One year, one event.
- **Raw Lima values are about 4 °C too low.** The 36 km cell is not the airport.
- Ensemble mean only, and days cut at 00 UTC. Probabilities and rain were not tested.

Today's raw EC46: all 51 members stay above 15 °C every sampled night to 12 February at Lima, Huaura, Cañete, Ica and Piura. Arequipa has a median of 11-13 °C, with up to 12% of members above 15 °C.

## First experiment

**Does corrected EC46, blended with the 1998 fill and the carried-forward anomaly, beat the 1998 fill for night minimum in weeks 1-6?**
1. **From today, save the 51 members every day.** They are deleted after a month.
2. Use valley stations where nights really cross 15 °C (mid-valley, Arequipa's lower valleys), not airports.
3. Fix the blend on 2026 runs to December. Score it on runs from January 2027 on, untouched.
4. Repeat with GEFS on 2015-16, 2017 and 2023, so the result does not rest on one event.
5. Publish only where it beats **both** simple methods; elsewhere keep the simple one and say so.

**Strongest objections**
1. **Skill depends on the season.** It lost to the fill on the coast in April-July, the cooling months. An average hides that.
2. **The 15 °C test can prove nothing.** At eight airports, in weeks 3-6, no weekly mean crossed the line, so "always above" or "always below" scores 100%. Score degrees, and nights above higher thresholds.
3. **We depend on one free intermediary**, with a non-commercial licence, short memory and a 36 km cell that mixes sea, desert and valley. GEFS, direct from NOAA, is the insurance.

## Not done

- The shared page-reading limit ran out once. I did not open the ECMWF notice on AIFS-SUBS data (the site refused the program), the study of AI and unseen cyclones (Sun and others, 2025, [link only](https://arxiv.org/abs/2410.14932)), or Google's list of limitations.
- ECMWF's AWS copy answered "slow down" to several requests; a later one worked. Tests need pauses or a saved copy.
- EC46 re-runs of past years should exist in the S2S database (ECMWF part CC BY 4.0, real time 48 hours late [read 23]); I did not check access.

## Sources

1 https://open-meteo.com/en/docs/seasonal-forecast-api · 2 https://sciencebusiness.net/network-updates/ecmwf-makes-its-entire-real-time-catalogue-open-all · 3 https://open-meteo.com/en/licence · 4 https://open-meteo.com/en/terms · 5 https://registry.opendata.aws/planette_c3s_seasonal_forecast_data/ · 6 https://ecmwf.int/en/forecasts/datasets/open-data · 7 https://open-meteo.com/en/docs/google-weathernext-api · 8 https://developers.google.com/weathernext/guides/faq.md and https://developers.google.com/weathernext/guides/access-forecast.md · 9 https://ncei.noaa.gov/node/789 · 10 https://egusphere.copernicus.org/preprints/2026/egusphere-2026-3371/egusphere-2026-3371.pdf · 11 https://www.ecmwf.int/en/about/media-centre/news/2026/aifs-subs-ecmwfs-first-machine-learning-model-sub-seasonal-forecasts · 12 https://arxiv.org/pdf/2607.05100 · 13 https://www.noaa.gov/node/16201 · 14 https://registry.opendata.aws/aiwp/ · 15 https://epic.noaa.gov/?p=37688 · 16 https://arxiv.org/html/2508.15724v1 · 17 https://arxiv.org/pdf/2611.23863 · 18 https://www.ecmwf.int/en/about/media-centre/science-blog/2026/ai-weather-quest-2026 · 19 https://link.springer.com/doi/10.1007/s00382-018-4457-z · 20 https://egusphere.copernicus.org/preprints/2026/egusphere-2026-1049/egusphere-2026-1049-manuscript-version3.pdf · 21 https://repositorio.igp.gob.pe/handle/20.500.12816/5452?show=full · 22 https://arxiv.org/html/2603.07893v1 · 23 https://ewds.climate.copernicus.eu/licences/s2s-licence

Pages marked [read] were opened through a reading tool that extracts answers from a stored copy, not line by line.

**Data addresses tested:** https://seasonal-api.open-meteo.com/v1/seasonal · https://ensemble-api.open-meteo.com/v1/ensemble · https://noaa-gefs-pds.s3.amazonaws.com · https://noaa-gefs-retrospective.s3.amazonaws.com · https://noaa-cfs-pds.s3.amazonaws.com · https://ecmwf-forecasts.s3.eu-central-1.amazonaws.com · https://noaa-oar-mlwp-data.s3.amazonaws.com · https://nomads.ncep.noaa.gov/pub/data/nccf/com/ · https://mesonet.agron.iastate.edu/cgi-bin/request/daily.py
