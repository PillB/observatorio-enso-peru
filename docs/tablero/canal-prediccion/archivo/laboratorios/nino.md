# El Niño and the season ahead: which models can we use today?

*2 January 2027. One specialist's reading and about 13 MB of access tests from our machine.*
**How I know:** **[D]** I opened the data, chart or listing myself. **[P]** a fetch tool read the page and answered my questions. **[S]** seen only in a search result or abstract. **[C]** my own calculation, a pilot.

## Answer

1. **Use now, no account:** the North American multi-model (NMME) from NOAA's Climate Prediction Center (CPC), and ECMWF's SEAS5 through Open-Meteo. Both give sea temperature off Peru, night temperature and rain, and both are reissued every month.
2. **They disagree about how long this event lasts.** For June 2027 the five NMME models average +2.1 °C in Niño 1+2 (from +0.7 to +3.4). In SEAS5 no run is below +3 °C.
3. **Neither has earned trust for duration yet.** In my pilot, NMME forecasts started in December did no better than "it stays as it was in November" for February and April, and only somewhat better for June. Without 1998 they have almost no skill for April.
4. No deep-learning model found here publishes an open, self-updating forecast for Niño 1+2.

## What the models say for Niño 1+2 (°C above normal, started December 2026)

| | Dec | Jan | Feb | Mar | Apr | May | Jun | Jul | Aug |
|---|---|---|---|---|---|---|---|---|---|
| NMME, mean of 5 models [D] | 5.0 | 4.0 | 3.1 | 2.6 | 2.7 | 2.7 | 2.1 | 1.3 | 0.8 |
| NMME, lowest and highest model [D] | 4.6–5.3 | 3.5–4.6 | 2.4–3.7 | 1.9–3.3 | 1.8–3.6 | 1.5–4.0 | 0.7–3.4 | 0.2–2.3 | −0.1–1.4 |
| SEAS5 by Open-Meteo, 25 sea points [C] | – | 4.9 | 4.1 | 4.1 | 5.1 | 5.8 | 4.8 | – | – |

Observed: about +6.4 in the week of 9 December and +5.2 in the week of 23 December [D] ([CPC weekly](https://www.cpc.ncep.noaa.gov/data/indices/wksst9120.for)). The SEAS5 row matches ECMWF's own [Niño 1+2 chart](https://charts.ecmwf.int/products/seasonal_system5_nino_plumes) [D]. ECMWF's chart takes 1991–2020 as normal; I did not confirm the base period of the NMME files. For NMME I used 90–82°W, to avoid land.

## Candidates

| Model, owner | Gives | Ahead | Access and licence | Past forecasts | Skill where we need it | Verdict |
|---|---|---|---|---|---|---|
| **NMME**, NOAA CPC | Sea temperature, 2 m mean and minimum, rain | 9 months | No account [D]: [files](https://ftp.cpc.ncep.noaa.gov/NMME/realtime_anom/ENSMEAN/). Usually around the 7th. CPC [asks for credit](https://www.cpc.ncep.noaa.gov/products/NMME/about.html) [P]; I saw no licence text | [1991–2020](https://ftp.cpc.ncep.noaa.gov/International/nmme/monthly_nmme_hindcast_in_cpt_format/), and real forecasts since Aug 2011 [D] | My pilot, below | **Use**, corrected |
| **SEAS5**, ECMWF, by Open-Meteo | Same, 51 runs | 7 months | No account [D]. On the 5th. [CC BY 4.0](https://open-meteo.com/en/licence); free only for [non-commercial use](https://open-meteo.com/en/terms), under 10,000 calls a day [P] | None: dates before Sept 2025 refused [D] | Not measured for Peru's coast | **Use** as one opinion |
| **ECMWF Niño 1+2 chart** | Picture, all runs | 7 months | No account, CC BY 4.0 [D] | Opens for Feb 2017 and 2023 [D] | Four cases, below | **Use** as a check |
| **Copernicus C3S**: ECMWF, Met Office (GloSea), Météo-France, DWD, CMCC, NCEP, JMA, Canada, Australia (ACCESS-S2) | Sea temperature, minimum, rain | 6 months in the monthly set [D] | **Account needed**: error 401 without a key [D]. [CC-BY plus a second licence](https://cds.climate.copernicus.eu/datasets/seasonal-monthly-single-levels) for non-European centres. 6th and 10th [P] | 1993–2016, then real forecasts from 2017 [P]: covers all four events | Not found for Niño 1+2 | **Adapt**: the way to test SEAS5 |
| **RESM-COW**, Peru's IGP | Regional sea-air model | About 4 months | No public feed found | Sept 2022–June 2025 | Anomaly correlation 0.76–0.86, one event ([preprint](https://egusphere.copernicus.org/preprints/2026/egusphere-2026-3371/egusphere-2026-3371.pdf)) [P] | **Ask IGP** |
| **IGP-UHM AI v1.0**, IGP and Hawaii | E index (eastern Pacific) | 12 months | [Weights](https://huggingface.co/GRiveraTello/IGP-UHM-v1.0) public, no licence stated, untouched since Sept 2023 [D] | Tested 1990–2022 | 0.66 for January from May; weakest from March, about 3 months ([paper](https://www.nature.com/articles/s41598-023-45739-3.pdf)) [P] | **Adapt later** |

**Leave for now**
- **IRI Data Library:** [closing](https://iri.columbia.edu/resources/data-library/sunset) [P], and its NMME page now leads to a login [D]. I stopped there. Its [successor](https://forecast.ccsr.columbia.edu/forecasts/enso/plumes) plots Niño 3.4 only, and its terms say the data are not distributed [D].
- **GFDL SPEAR:** its last file in CPC's folder is May 2026 [D]. Its [December outlook](https://www.gfdl.noaa.gov/prediction/december-2026-el-nino-predictions/) expects rapid weakening in the central Pacific, with large spread [D].
- **NOAA SFS beta**, due to replace CFSv2: [open files](https://epic.noaa.gov/?p=37688), but forecasts stop at September 2026 [D].
- **NASA GEOS-S2S:** missing from the December sea-temperature files [D]. Its own site was not read.
- **Deep learning:** [ORCA-DL](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC12346350/) reports Niño 3, 3.4 and 4, not 1+2 [P]. [SamudrACE](https://arxiv.org/pdf/2509.12490) is a climate simulator with no forecast test [P]. ACE2-SOM is open (Apache 2.0) [D], but I found no El Niño forecast made with it. [XRO](https://pypi.org/project/XRO/) is open (CC BY 4.0) [D]; its Niño 1+2 skill was not checked. Ham et al. 2019, Geoformer, Ola, and Google and Microsoft papers: seen in searches only, not judged.

## What is known about skill

**Niño 1+2 is hardly measured.** The two standard NMME papers score only Niño 3.4 ([2017](https://link.springer.com/content/pdf/10.1007/s00382-017-3603-3.pdf), [2019](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6936341/)) [P]. The first finds forecasts crossing April to June do worse: the spring barrier. I found no published table for Niño 1+2 by start month and lead.

**Pilot [C]:** NMME mean, December starts, 30 target years (1992–2021), 3–7°S and 90–82°W, against NOAA's Niño 1+2 (ERSSTv5).

| Target | Correlation (95% range) | Without 1998 | "November persists" | Typical error: NMME / persistence / average |
|---|---|---|---|---|
| February | 0.66 (0.14–0.86) | 0.42 | 0.67 | 0.65 / 0.64 / 0.78 °C |
| April | 0.39 (−0.06–0.68) | 0.18 | 0.37 | 1.09 / 1.12 / 1.12 °C |
| June | 0.45 (0.15–0.70) | 0.39 | 0.16 | 1.16 / 1.33 / 1.24 °C |

**The four events**
- **1998:** started in December 1997, NMME gave +1.5 for April (observed +2.7) and +0.9 for June (observed +2.2). It faded the event too fast [C].
- **2015:** started in June, it gave +1.4 to +2.2 for the rest of the year; observed +1.7 to +2.5 [D].
- **2017:** the January NMME forecast never passed +0.8; observed +1.6 in March [D]. A [study](https://www.ncbi.nlm.nih.gov/pmc/articles/PMC6336809/) says models caught the rain only from 1 February [P]. SEAS5 from 1 February then kept most runs warm to August, while the sea was back to normal by July: **too long** [D].
- **2023, onset missed:** from January, NMME gave +0.2 for March (observed +1.5) [D]. **Duration caught:** from April it gave +1.4 for December (observed +1.6), and no SEAS5 run was below about +0.9 in October [D]. That same month ENFEN said "at least until winter" ([13 April 2023](https://repositorio.imarpe.gob.pe/bitstream/20.500.12958/8579/1/Comunicado_Of_ENFEN%20N%c2%b0%2005-2023.pdf)) [P].

**Temperature and rain on land**
- **Rain:** NMME more than doubles the real coastal amount. Skill is best in the south-west and not significant on the central-west coast ([Vavrus et al. 2022](https://doi.org/10.1002/joc.7586)) [S].
- **Temperature:** SEAS5 does well in the South American tropics in summer, slightly less for minimum than maximum ([Gubler 2020](https://hdl.handle.net/20.500.12542/424)) [S]. **I found nobody who measured monthly minimum temperature on Peru's coast 1 to 9 months ahead.**
- **Lima nights now:** NMME says +3.2 in January and +2.2 in April. SEAS5 says +4.3 and +4.6 [D]. Use anomalies, never raw values: SEAS5's Lima point sits at 249 m, and its Huancayo rain (about 440 mm a month in January to March) is far above what falls there.

**Surveys:** a [2023 review](https://researchportal.port.ac.uk/en/publications/enso-analysis-and-prediction-using-deep-learning-a-review/) of deep learning for El Niño reports progress and names scarce data and the spring barrier as the open problems [S]. Tang et al. 2018, on El Niño prediction in general, was not read.

## First experiment

**Question:** would corrected NMME have told us how long the warmth lasts better than what we do now?
1. Read Niño 1+2 from CPC for every start month: 1991–2020 to fit, and the real forecasts for 2015, 2017 and 2023 as the exam.
2. Correct mean and size by start month and lead, leaving out the year being tested.
3. Turn past errors into a probability, month by month, that the sea stays above ENFEN's own threshold.
4. Compare with three rivals: our 1998/1983/2015 average, fading persistence, and the ENFEN table as issued.
5. **Rule set beforehand:** publish only if it beats all three on probability score at 1 to 6 months for starts from November to April, with and without 1997–98. Otherwise show the models side by side, labelled as untested.

Then repeat with SEAS5 from C3S (needs the owner's account), and for night temperature at Peruvian stations.

## Strongest objections

1. **Too few events.** One year, 1998, carries most of the pilot's skill. Three later events cannot prove a duration forecast.
2. **This event is outside the record.** Niño 1+2 reached +5.7 °C for the month of November 2026; the 1997–98 peak was +4.5. Any correction learned from 1991–2020 is stretched beyond its data.
3. **The source is fragile.** Models come and go (SPEAR and NASA are missing), older files change format, empty months are filled with zeros, and CPC's December folder is named "dec2027ic". SEAS6 is [in preparation](https://events.ecmwf.int/event/524/contributions/6068/attachments/3709/6270/UEF2026_Stockdale.pdf), with no operational date given [P].

## Questions each viewpoint asked

- **Dynamical modeller:** Which systems run today? Do they resolve the coast? Do they drift? Are past runs from the same version? How many runs? What replaces them in 2027?
- **Statistician:** Skill at Niño 1+2, or only 3.4? Against which simple rival? How many independent events? Does it survive without 1998? Are the spreads honest? Was the test year hidden?
- **Farm adviser:** Will nights stay warm in April to July? Where on the coast? How sure? When does it change? What if it is wrong? Is the Andes different from the coast?
- **Sceptic:** Did it see 2017 and 2023 coming? Did it get the end right? Who says so, besides its authors? Can we rerun it? Does it need an account? What happens when the file disappears?

**Still open:** run counts per NMME model, NASA's and Google's own pages, and C3S documentation (refused or over the shared page limit).
