# From many models to one system: what we try, who, and the rule written first

Lead, 2 January 2027, 01:00 Lima. From four research agents (`cadena.md`, `causal.md`, `conjunto.md`, `operacion.md`) and the 23 families in `wiki/profundo-familias.md`. Macro's part is added when it ends.
Everything is chosen with weeks up to December 2023. Nothing opens 2024-2026 again without Validation.

## The shape

1. **Each model stays alone and is sealed each Monday,** as today. No model is corrected to fit another.
2. **One layer on top reads only the sealed ranges** and joins them into 200 paths: tonnes, wholesale and stall, week by week. It changes no range. It only says what comes together with what.
3. **Questions that cross boxes are read from the paths:** «in paths where arrivals fall 30 %, the stall price is…». That is a forecast. It is never told as an effect.
4. **Effects live in a map drawn by hand,** each arrow with its evidence. A chain of arrows is multiplied only if it gives the same as the direct effect measured on the same events.
5. **If an input is late or broken, every box that depends on it goes silent,** with its reason.

Four sources say why: with the central value of another series passed on, an 80 % range held 37 to 46 of 100; with 100 paths, 65 to 74; forecasting both at once, 69 to 77 (one preprint, November 2026; energy and shops, not food). On a real river network whose links are known, several programs that learn the map of causes score 0.50 to 0.65 (0.50 is a coin toss), a plain linear model 0.82 and a common-sense rule 0.79.

## Trials

*Limits changed by Methods at 01:00 Lima, before S2 or later ran: [`ataque-metodos.md`](ataque-metodos.md) says why.*

| # | Trial | Owner | Attacks it | Passes if (written before looking) | Stops if |
|---|---|---|---|---|---|
| S1 | Are last years' errors of tonnes, wholesale and stall related, same Monday and same food? | Models | Methods | Any of the three pairs at 0.3 or more, with its range | All under 0.3. Between 0.2 and 0.3 with a range without 0, S2 goes on for the margin only. The order between weeks of one food is needed in any case |
| S2 | Joint paths ordered like past weeks (Schaake), 5 foods, 4 weeks | Models | Validation | Less loss on the stall-wholesale margin than with independent paths, range without 0, and its 80 % range holds 75 to 85. One path per past Monday known that day, not 200 | It holds less than 75 |
| S3 | Stall from wholesale **paths**, against wholesale's central value, against today's stall forecast, and against the stall with today's wholesale and the same pass-through | Effects with Models | Methods | 2 % less loss than today's stall, range without 0 | It loses to any of the three |
| S4 | Price minus the forecast made before the event, at each dated closure, ranked among ordinary weeks and repeated with false dates | Effects | Methods | The true dates beat 95 of 100 sets of false dates. Before looking, the smallest rise it can see is written (with 10 closures, about 8 %) | Fewer than 10 separate closures; one strike is one |
| S5 | Closed road to price, by the direct way and as a product of links | Effects | Validation | The difference between both ways, same events redrawn together, has 0 inside and is narrower than half the direct effect to each side | Otherwise: «cannot tell», and the product is never published |
| S6 | One table for every box: error against its simple rule, and how often its range holds when calm, rising and falling, **as known that Monday** (last four weeks), never by what came later | Validation | Methods | Done = every box on screen is in it | — |
| S7 | A written rule to retire a model that stays valid if it is looked at every Monday | Methods | Validation | 5 false alarms in 100 or fewer, and weeks needed to see a real loss of 5 points | — |
| S8 | Ten faults planted in the inputs (frozen column, missing market, wrong unit, old file) | Data | Testers | 10 of 10 stop the boxes that depend on them, and none stops with the last 20 good days. Someone else picks the faults | Any passes unseen: it is fixed first |
| S9 | Plain median of the finished models, tonnes and wholesale | Deep learning | Models | 2 % less loss, range without 0, than the one already chosen (`chronos-2-synth-P` in tonnes, the simple rule in wholesale). Members written before. Passing earns a seal beside | — |
| S10 | Early signal (rain, sea) to the price six months later, against the seasonal rule | Macro | Crops | 5 % less error in 3 of 5 foods, with one signal named before | Less than 10 years of monthly prices from the same survey |
| S11 | Carry one scenario from night heat to what a family pays, and say which link adds most width | Crops with Households | Validation | Done = a table of widths, taking out each link and leaving only it. It is a diagnosis and never goes on screen | — |
| S12 | «Act when the chance passes cost ÷ loss», with invented buyers | Testers | Design | Readers choose better than with the range alone, for cost ÷ loss from 0.1 to 0.9, against «always» and «never» | — |
| S13 | Ranges of outside forecasters of El Niño's length, as paths and not as one central path | Research | Methods | Besides ENFEN's percentages: how one month is tied to the next comes from past events, and the length is shown with the weakest and the strongest tie | A use changes between the two: no number |

**Waiting:** double machine learning, learned weights, conditional tilting (needs S2), a small multi-market model for scenarios only (its supply response would be borrowed: seven years are seven harvests).
**Discarded, with the reason in each file:** maps of causes learned by the data, networks that learn a graph, one network for the whole system, linked emulators, decision-focused training.

Order: S1, S6 and S8 first. S2, S3 and S9 wait for S1. Results by Wednesday 6 January at midday in Lima, to enter Thursday's report.

## Results so far (Saturday 2 January, 01:05 Lima)

| Trial | What came out | What we do |
|---|---|---|
| S1 | Wholesale and stall miss on the same side (+0.71). Tonnes barely go with either (−0.26 and −0.14) | Passes, because of one pair |
| S2 | No gain seen against today's stall ÷ wholesale ratio with its past changes (7.0 %, from −1.7 to 13.4) | A seal beside it every Monday; not on the screen. We don't offer «if arrivals fall 30 %, the price…» |
| S3 | Rule written, not run. Waiting for attacks until 01:50 | – |
| S4 | 17 closures by protest, 2019–2023: price 2.6 % further from the others (−1.1 to 6.7); beats 91.5 of 100 false dates, 95 were asked | Does not pass. A rise under 5 % would not be seen |
| S5 | By the links 3.0 %; the difference with the direct way goes from −3.7 to 4.0 | Can't be known. The product of links is not published |
| S6 | Definition being written | – |
| S7 | The usual weekly look retires a good model 40 to 79 times in 100 over two years; a running sum, 5. It sees a 30 % loss in 19 weeks, 10 % in 62, 5 % in 142 | Rule ready; Validation attacks it. «No gain since July» is a reason to watch the tonnes, not to retire them |
| S8 | Running | – |
| S10 | Ten years of prices exist on the farm side (2001–2015 and 2017–2025), not in the wholesale market | Runs with farm prices |
| S11 | The widest link is from the harvest to what the valleys send (fixing it narrows the range 32 %). The chain does not explain the potato's price: in late 2022, 2 % less arrived and it cost 89 % more | No figure in soles leaves the chain |
| S12 | Giving the probability, 12 of 12 simulated buyers chose right, lopsided ranges included; with the range alone, 8 of 12. The cost ÷ loss rule adds nothing and is misread | Probability only where its exam passed: stall, one week ahead |
| S13 | Rule written; first result at 02:00 | – |
