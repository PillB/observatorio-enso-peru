# One system out of many models: research brief (lead, 2 January 2027, 00:45 Lima)

P asked, in their words, to use Stanford-style research agents to read surveys, state-of-the-art reports and masterclasses, «systems of models» and «structural multi market modelling», and to use it in the interplay pipelines.

**Two halves already have owners; do not repeat them.** Deep learning architectures: thread «Prepare deep learning for predictions» (`profundo/`, `wiki/profundo.md`). Economics and econometrics: Macro (`macro/`, `wiki/macro.md`).
**This folder is the third part:** how to link our models into one system, and which of the methods found are worth trying.

## What we have today (facts, for the agents)

| Piece | Kind | State |
|---|---|---|
| Wholesale price in Lima, 5 foods, 1 to 4 weeks | y-hat, simple rule with corrected width | On screen. No model beat it in the exam (Chronos-2-Synth: 5.0 %, range touches 2) |
| Tonnes of 5 foods arriving in Lima, 1 to 4 weeks | y-hat, Chronos-2-Synth | Passed: 10.4 % less error (5.4 to 15.3). Since July 2026 no gain is seen |
| Stall price, 5 foods | y-hat, mean of several models | On screen. 8 % better than the simple rule in 2022-23 |
| Basic basket in 19 departments, 4 weeks | y-hat | On screen from 4 January |
| Wholesale to stall | effect (beta) | The only proven effect |
| Closed road or strike → price; fuel → freight; less arriving → price | association or arithmetic | Labelled as such |
| Night heat → potato per hectare | dose-response from studies | With 2023 hidden: right per hectare, wrong for kilos, months and worst case |
| Rain → potato sown | association | 4.4 % less with 30 % less rain. In the driest year 7 % and not 2 % |
| El Niño → GDP | not seen | Power 4 to 12 of 100 |
| El Niño length | ENFEN's official probabilities | Not ours |
| Households: 10 % dearer food, by fifth | arithmetic | Signed for documents |

Data: weekly since 2019 (prices of 60 foods, 25 departments) and since 2012 (tonnes); monthly since 1994; one coastal El Niño (2023) with weekly prices. Each Monday's forecast is sealed before the week exists.
Every box lives alone: nothing passes the uncertainty of one on to the next, and no joint path of price, tonnes and stall exists.

## What each viewpoint must leave

`<viewpoint>.md`, at most 2 pages, in plain English: the 8 to 12 questions that expert would ask; an answer to each with its source, link and year, marked **S** (opened and read) or **M** (only seen quoted); where sources disagree;
and a table «technique | what it needs | do we have it | what it gained in published tests against a simple rival | how it failed | the smallest test we could run | try, wait or discard».
