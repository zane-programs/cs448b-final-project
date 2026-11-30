# 10 — Explainer angles: overnight mining results (2026-11-29)

Six parallel analyses (cycle, dishes, diet, halls_ops, ingredients, web context) ran on the frozen
snapshot `analysis/_data/dishes_2026-11-29.parquet` (226,610 rows, 2022-05-11 → 2026-12-04).
Brief: `analysis/BRIEF.md`. Every number below has a script in `analysis/<angle>/`. Numbers marked
✅ were independently re-computed by the coordinator (`analysis/_verify/`); others come from one
analysis only.

Course constraints (CS448B): ≥3 *substantially different* interactive charts + journalistic text;
no bubble charts, treemaps or word clouds; tooltips alone don't count; due **Thu 2026-12-10 8pm**;
design review is this week (week 10).

---

## 0. Recommendation (one through-line)

**"One menu, 35 days, nine halls."** Stanford dining runs a single central script that repeats every
five weeks, played the same day in (almost) every hall. Knowing that lets you predict tonight's
dinner, and it explains the experience of eating here: the rerun feeling, the predictable bad nights
for vegans, why the app's week-ahead menu is mostly the template. End with what the official
descriptions say vs. what the data shows (80% vegan claim, labels).

Three core charts (each substantially different, each more than a tooltip):
1. **Echo chart (scrubbable):** overlap of tonight's rotating dishes vs. "N days later" (1–70). The
   reader first *guesses* where the spike is, then drags a year slider and watches the spike move
   21 → 28 → 35. Data: `analysis/cycle/chart_data/echo_by_lag.csv`, `regime_timeline.csv`.
2. **Cycle calendar / dish search:** each row = one 35-day cycle (5 weeks), each cell a day. Search
   a dish (e.g. Harissa Braised Chicken) and watch it light up in the same column every cycle; a grey
   band shows the 21-day winter "bookmark". Linked: hall selector, plus Branner breaking away in 2025.
   Data: `cycle/chart_data/cycle_calendar.csv`, `dishes/chart_data/dish_search_rows.csv`.
3. **"What's left tonight?" restriction filter:** tick vegan / GF / dairy-free / nut-free / halal,
   pick hall + night. Dishes grey out, and a linked strip plot places that night among all 997
   meals. The kicker: the bad nights land on the same cycle day every 35 days.
   Data: `diet/chart_data/options_by_restriction_hall_meal.csv`, `dishes_by_service_official2026.csv`,
   `diet_desert_calendar.csv`.
Optional 4th: **"Menu time machine"** (planned vs. served): scrub 6 days ahead → day-of and watch
dishes swap. Data: `halls_ops/chart_data/planned_vs_served_*.csv`.

Alternative through-line (also strong): **"Read the label"**, a fact-check piece built on findings
B1–B5 below (claims vs. data). Fewer charts come naturally to it, so it's better as the closing
section of the recommended piece.

---

## A. The menu cycle (lead story)

A1 ✅ **Rotating dishes repeat on a fixed loop that has grown twice.** Arrillaga ran 21 days
(May 2022 → Dec 2023; overlap 0.57–0.83 at lag 21, vs. 0.05–0.12 at other lags). 28 days from late
Jan 2024: on 29 Jan 2024 it kept the fall's three weeks and added a new fourth one. All halls ran
28 days by spring 2024. Then **every hall switched to a brand-new 35-day menu in the week of
15 Sep 2025** (its days match the old loop at only 0.06). Confirmed on official-only data: the
2025-11 official scrape matches Stanfood ±35 days at 0.52 vs. 0.06 at ±28; fall 2026 official,
Arrillaga dinner 0.85 at lag 35.
- Outside confirmation: Stanford Daily 2025-10-19, chef Mychel Brewster: "all dining halls have
  shifted from a three- to five-week meal cycle to 'eliminate menu fatigue'". The data says the
  previous loop was **four** weeks for AY23-25. It was three only at Arrillaga until Jan 2024.
- History hook: Stanford Magazine (Jan/Feb 2000) described a five-week cycle ("students won't
  remember, or care, what they ate five weeks before"); Stanford Review 2007: five-week cycle;
  PLATES paper (2020 data): four-week. So 5 → 4 → 3 → 4 → 5 weeks over 25 years.

A2 **There is one central calendar.** Every hall pair is best aligned at 0 days offset (211/211
pairs). Halls agree on the cycle day 99.7–100% of the time. Two dates on the same cycle day share
rotating dishes at 0.52, different cycle days at 0.016. No seasonal menus: fall vs. spring on the
same cycle day scores 0.50, about the same as fall vs. fall (0.53).

A3 ✅ **Winter break is a bookmark.** The loop pauses for exactly 21 days over winter break and
resumes in January. Verified across halls: Jan 2025 best match is 49 days back (= 28 + 21), Jan 2026
is 56 days back (= 35 + 21). Thanksgiving and spring break just count through. The new academic-year
cycle starts on the Monday of move-in week (15 Sep 2025, 14/15 Sep 2026, exactly 52 weeks apart).
Caveat: Arrillaga alone peaks at 56 in Jan 2025, so present the all-hall result.
- Quotable ✅: **Harissa Braised Chicken, Arrillaga dinner:** Mon 6 Oct, Mon 10 Nov 2025 → (break) →
  Mon 5 Jan, 9 Feb, 16 Mar, 20 Apr, 25 May 2026 → new year: Mon 5 Oct, Mon 9 Nov 2026.

A4 **Guess tonight's dinner.** Official data, 20 Oct – 20 Nov 2026: the menu from one cycle ago
contains 45% of tonight's rotating dinner dishes; yesterday's menu and the same weekday last week
each contain 8%. By hall: Stern 0.81, Arrillaga 0.70, Wilbur 0.60, Branner 0.50, then Lakeside,
Ricker, Casper and FloMo 0.21–0.29 (they reuse dishes, but not on the grid). Breakfast is a 7-day
loop (last week predicts 0.93). Arrillaga dinner stays at 0.66–0.73 every year, so the longer loop
did not make it less repetitive. 34.9% of a dish's returns at the strict halls are exactly 35 days.

A5 ✅ **Weekday theme days exist at breakfast, not dinner.** Breakfast Fried Rice is on Tuesday
93–94.5% of the time (≈450–520 servings 2022–26), Chilaquiles on Monday 92.5%, Breakfast Taco Bar on
Wednesday 93.6%, Breakfast Burrito on Friday 90.6%. There's no dinner Taco Tuesday or Pizza Friday.
Because every cycle is a multiple of 7, 60% of rotating dishes always land on the same weekday.

A6 **The app's week-ahead menu is the template, edited near the day.** The share of services whose
6-day-ahead menu matches the day-of menu is 56–66% (own collector / NeilMin / matmat202). One day
ahead it is 78–90%. After removing renames and station churn, a real dish swap happens in 42% → 22%
of services (6 → 1 day ahead): breakfast 13%, lunch/dinner 53%; Ricker 69%, Arrillaga 14%. The
6-day plan resembles the menu from 35 days earlier more than the served menu does (0.56 vs. 0.48).
Late edits make halls more distinct. Examples: Lakeside's "Grilled NY Steak with Peppercorn Sauce"
listed for 6 days, then "Grilled Tri Tip" on the day (11-19); FloMo's whole Indian dinner rewritten
on the day (11-08); Ricker 11-23 lunch + dinner published, then pulled.

A7 **Staples vs. rotation.** Fall 2024 dinner: 9.9 items, 31% staple, 54% rotating, 15% one-off.
Fall 2026: 16.6 items, 50% staple. Caveat: mostly stations (Burger Bar, Soup of the Day,
Craveable Grains) now being printed every day, not more food.

## B. Claims vs. data (closing section, or its own piece)

B1 ✅ **R&DE's vegan claim changed, and the data doesn't support the new number.** The Eat Well
page said "Our menus are typically about over **50% vegan and 80% vegetarian**" in every archived
copy 2023-10 → 2026-05-20 (verified in the 2026-05-20 Wayback copy). Between 05-20 and 09-22 it
changed to "**over 80% vegan and 85% vegetarian**" (verified on the live page, 2026-11-29).
Official fall 2026 data: **48.0% vegan, 66.1% vegetarian** of 20,976 dish-servings (47.0% / 65.5%
of 1,329 unique dishes), and no hall is above 57% vegan. The old claim fits; the new one doesn't
under any counting we tried. A journalist would ask R&DE how they count before publishing this.

B2 ✅ **Diet deserts come back on schedule.** Official fall 2026 lunches and dinners (997 meals): the
median meal has exactly 1 *rotating* vegan entrée, and 17.9% have none. If a hall had zero rotating
vegan entrées one night, it had zero again 35 days later **58%** of the time, vs. 19–25% at other
lags (n = 83). Zero rotating options: GF + dairy-free 25.0%, vegan + GF 39.9%, vegan + soy-free
57.7%. Weekend brunch is worst. (Daily staples like Pasta Marinara mean only 4.1% of meals have no
vegan entrée at all. This is about choice, not hunger.)

B3 ✅ **Branner really is allergen-friendly, and it left the shared menu to become so.** 99.7% of
Branner's dishes declare none of the top-9 allergens, vs. 49–61% at other halls (by dish row). The
diet analysis reports 22–33% for entrées. Branner–Arrillaga dinner overlap ✅ was 0.84–0.86 in
H1 2025 and 0.06–0.09 from fall 2025 on (Stanfood and official agree). Exceptions found: Coconut
Rice & Peas with butter (09-17, 10-22), Lemon Herb Rice Pilaf (10-19), Lemongrass Chicken listing
tamari (soy) undeclared at Branner while other halls declare SOY.

B4 **Labels: rarely wrong, but the errors repeat with the cycle.** 31 of 10,715 vegan-tagged
servings (0.29%, 7 dishes) list a non-vegan ingredient; missing tags are ~10× more common (2.7%).
Checked by reading ingredients: Chicken Tinga Tostada tagged vegetarian (13 servings, 6 halls);
Crispy Korean-Style Tempeh tagged vegan with honey (9-23, 10-28, 12-03: the 35-day cycle again);
Creamy Tofu Tarragon (Branner) tagged vegan with chicken base; **Beef Bourguignon (Arrillaga
2026-09-27) tagged HALAL with bacon and red wine**; Cheesy Chicken Sausage Scramble tagged halal
whose ingredients say "(not halal)". Allergen codes: Cilantro Lime Salmon declares no FISH at
5 halls; Chicken Pad Thai's oyster sauce is shellfish but only as a trace warning; Shrimp Makhani
lists cashews. The Dining FAQ says "we do not cook with alcohol", but 26 dishes (102 rows) list
mirin, shaoxing, sherry or wine, 11 of them labeled halal.

B5 ✅ **The sourcing claims vanished overnight on 2022-09-14.** Within one source (entree_today,
Arrillaga): 22.8% of dish-servings carried "cage free / ABF / grass fed / humanely raised / organic
/ (halal)" before 09-14, and 0.1% after (daily share 7–35% → 0 that day). Nothing else about the
ingredient text changed (same length, same dishes). "cage free eggs, canola/olive oil blend" became
"eggs, canola/olive oil blend". The web search found no public explanation. Clues: the menu site
gained Kosher/Halal filters between 2022-06-29 and 2022-10-17, and California Prop 12 made
cage-free legally required from 2022-01-01. **This is menu text, not sourcing**, so it's a question
to put to R&DE, not a claim.

B6 **The "plant-forward drop" in AY25-26 is mostly an artifact.** On the same 908 services, official
data is 48.4% vegan and Stanfood 30.1%, because Stanfood stopped tagging new dishes (tag coverage
77% → 46% between Aug and Sep 2025). With fixed official labels the vegan share goes 57% → 51%,
not to 33%. Beef didn't rise (Stanfood 1.9% → 1.4% of rows). A small real decline in rotating
vegan entrées does exist: 1.37 per meal in Mar 2025 vs. 1.09–1.10 in Nov 2025 and fall 2026
(official scrapes, short windows). **Don't use Stanfood's tags for any diet trend.**

## C. Halls, names, and the shape of the menu

C1 ✅ **The menu got vaguer.** Template names (Soup of the Day, Composed Salad, Seasonal Vegetable
Board, Grilled Vegan/Vegetarian) went from 16–21% of lunch/dinner lines to 33% in Sep 2025 and
~40% from Feb 2026. "Craveable Grains" and "Flavor Forward Legumes" first appeared **2026-01-29**
at Arrillaga + Wilbur and reached all halls by 02-16. They are now on 82% of services. Their
"ingredients" field is a rule, not a recipe: "No Alliums … No Root vegetables/Tubers … No
Mushrooms/Fungi" (Jain-friendly; the Daily, 2026-04-06, says it started in January).

C2 **Naming research hook.** Turnwald, Boles & Crum (JAMA Intern Med 2017; run in a Stanford dining
hall in autumn 2016): indulgent vegetable names drew 25% more diners. One of that study's labels,
"Twisted Citrus Glazed Carrots", is still on menus in 2026 (61 days, 7 halls, last seen 10-20).
Menus of Change (which Stanford co-leads) warns that "vegan"/"meatless" in a name reduces appeal.
Stanford still has 24 "Vegan …", ~50 "Plant-Forward/Plant-Based …" and 5 "Meatless …" names.
Does Stanford name dishes the way its own research recommends?

C3 **Hall personalities.** Stern ≈ 3× the Mexican share of other halls (every quarter, both sources;
"Cardinal Sage / Iliana de la Vega" branding). Lakeside 1.5–2.1× Southern ("Magnolia Southern").
FloMo is the most Indian hall (12.3% vs. 4.6%, fall 2026). Arrillaga is the template hall (closest
to all others on 53% of dinners; breakfast is shared at 0.99–1.00). Wilbur has no signature dish.
75% of a night's rotating dinner dishes are served at only one hall.
- ⚠️ **Gerhard Casper**: R&DE describes it (since Aug 2026) as an "Asian vegetarian … no onions,
  garlic, root vegetables" kitchen, but its menu has the **highest** meat-named share (✅ 14.7% vs.
  7.5–12.8% elsewhere, fall 2026 official). **User: is there an unlisted station, or is the
  description just wrong?**

C4 **Access shrank ~17%.** Published hall-meal-hours per week: 434 (Fall 2023) → 405 (AY24-25) →
373.5 (AY25-26) → 361 (Fall 2026); services per week 153 → 134. AY24-25: Arrillaga and Lakeside
lost continuous weekday hours, so no hall now serves 3–5pm on weekdays. AY25-26: Casper dropped
breakfast and weekends; EVGR is gone from the Fall 2026 hours page. Meanwhile the 19-meal plan went
$6,693 (2021-22) → $8,142 (2026-27), +21.6%; ≈$12.67/swipe in 2025-26 (the 627-swipe year is an
estimate).

C5 **Small universe.** 3,220 dish names across 179k servings; 29 names make up half of all servings.
"Seasonal Steamed Vegetables" is on ~90% of lunches and dinners. 676 names (21%) were served once.
Merging near-duplicate spellings changes counts by only 3–6%.

C6 **Holidays are the only thing that breaks the loop.** Thanksgiving is nearly copy-paste year to
year (down to "maple glazed yams with marshmallows"). St. Patrick's corned beef four years running.
Passover matzo ball broth at all 9 halls (Apr 2024). Diwali at FloMo (2026-11-05). Cinco de Mayo at
Stern with guest chef de la Vega (2025-05-08, matches the R&DE PDF). Seasonality is weak: pumpkin
bisque in May–June, asparagus flat all year, an "Oktoberfest" dish every 35 days into late
November.

C7 **Phantom services.** The official site shows a 13-item Casper "Breakfast" on 68 days (Sep 28 →
Dec 4, incl. weekends): 38% of Casper's published Fall 2026 services never happen. Every other hall
has ≤1.

## D. Ingredients (sidebars)
- Fall 2026: salt in 81% of dishes, garlic 64%, a seed oil 64%; butter only 10%, extra-virgin olive
  oil 0.7%. A third of dishes have a sweetener (63% of salads, via dressings).
- Hidden animal products in plant-sounding sides: Citrus Herb Yellow Rice has chicken soup base
  (17 services, 7 halls); Hearty Minestrone has beef stock + gelatin; Braised Bok Choy has chicken
  pho broth; Creole Corn Maque Choux has bacon. (R&DE labels them non-vegetarian correctly; the
  surprise is in the name.) Reverse: "vegetarian oyster sauce" in 2 of 3 expansions has no oyster.
- Recipe drift: only 13 of 359 dishes served both in 2022-24 and in 2026 have identical
  ingredients. 6.6% of recipe IDs changed within fall 2026. Black Bean Burger was vegan in 2023
  and now lists egg + milk protein. Fall Harvest Salad's vinaigrette became a bottled Italian
  dressing with HFCS and Yellow 5/6.
- SCOOPS study (Stern): a 3-oz instead of 4-oz meat spoon cut ~18% of meat served (CI −49 to +1
  lb/day) with no satisfaction change. Chicken was 55–60% of weighed meat, matching chicken's 55%
  share of Stern's 2026 meat dishes.

## E. Data-quality notes discovered tonight (for the pipeline)
- **Stanfood EVGR dates in AY24-25 look shifted by +1 day** (official EVGR rows align at 0).
- Filtering `service_validity == 'ok'` alone drops Arrillaga lunch/dinner 2022-10 → 2023-04; use
  `ok` + `unknown_no_hours_for_period` for cycle work.
- Stanfood stopped tagging dishes first listed after Aug 2025 (0.2% coverage) and omits EGG on
  27–29% and SOY on 18% of dishes. Never use it for diet/allergen counts.
- Halal tag gone from official data since 2026-10-20; "[HALAL]" survives inside ingredients for
  32% of meat entrées.
- 7 placeholder recipe IDs ("0", "12341234", …) hold unrelated dishes.

## F. Questions for the user (ground truth)
1. Casper: is there an Asian-vegetarian station that doesn't appear on the online menu? (C3)
2. Thanksgiving week 2026: did Ricker really serve breakfast Tue–Fri, and FloMo anything? (halls_ops)
3. Does it match your experience that the week-ahead app menu is often wrong for lunch and dinner? (A6)

## G. Dead ends (don't repeat)
Multi-year trend in hall similarity (none; varies by term). End-of-quarter menu shrink (none, ±5%).
Synthetic dyes (0.27% of servings, flat). Seed oil vs. olive oil over time (flat). MSG, US Foods
brands (too sparse). "Local"/"sustainable" in ingredients (zero hits ever). Ingredient-list length
as a processing proxy (weak). Dinner theme weekdays (none). Seasonal produce (weak). Summer 2025
cycle (none detectable). Prior visual analyses of any university's menus over time: none found;
the closest is the Daily Californian's "Berkeley Dining, Decoded" (2026-04-30, one month of data).

## H. Design references (from the context analysis)
- Colin Morris, "Are Pop Lyrics Getting More Repetitive?" (The Pudding) / SongSim: a self-similarity
  matrix, so a dish × day version shows the 35-day cycle as diagonal stripes. **Best fit for A1.**
- NYT "You Draw It": guess-then-reveal, for the vegan share (B1) or "when does a dish come back?".
- The Pudding, "A History of Menus" and "5,000 Restaurant Menus"; FlowingData "A Day in the Life of
  Americans" (time scrubbing); D3 calendar heatmap; NYT dialect quiz (personalized result → "your
  dining personality").
Full source list with dates: `analysis/context/sources.csv` (49 sources).

## Where everything is
`analysis/<angle>/` holds scripts plus `out_*.txt` console logs. `chart_data/` holds chart-ready
CSVs. `analysis/_verify/` holds the coordinator's independent re-computations.
`analysis/context/` holds sources, claim checks, meal-plan prices and the Eat Well claim history.

---

## I. Follow-up (2026-11-29, morning): vegetarian trend, protein mix, hard-coded ingredients
Scripts: `analysis/followup/` (`protein.py` → `trends.py`, `protein_rotating.py`, `overlap.py`, `hardcoded.py`);
outputs in `analysis/followup/out/*.txt`, charts in `analysis/followup/chart_data/`.

**Method.** Protein is read from dish *names* using the pipeline classifier's meat/seafood lexicon
(`pipeline/diet_lexicon.csv` M_*/F_* rules), regrouped into chicken / turkey / beef / pork / lamb-other /
seafood, with plant analogues ("Chick'n", quoted "Beef", mushroom bourguignon, Impossible…) excluded first.
Names are the only field every source has. Validation: name-based meat flags agree with the
ingredient-based classifier on 97–98% of unique entrées (official 2025-26: 838/866; entree.today
2022-24: 544/556). Misses are dishes whose meat isn't named (bibimbap, Hawaiian pizza). **Source
check on identical services:** every source pair agrees within 0.01–0.04 on veg share and protein
presence (`source_overlap_checks.csv`), so Stanfood is fine for *names*. Its diet *tags* remain unusable.
Unit: lunch + dinner **entrées** (diet-analysis entrée rule). "Rotating" excludes standing entrées
(on ≥30% of that hall-meal's services in the term).

I1. **The big shift is one daily item: Grilled Chicken.** From 2025-09-20/22 (the week the 35-day
cycle started), seven halls list "Grilled Chicken" at nearly every lunch and dinner. Its twin "Grilled
Vegan Option" (later "Grilled Vegan/Vegetarian") started the same day. Before that, official
scrapes show a "Grilled Chicken Station" at only 6/171 (Mar 2025) and 5/387 (May 2025) services.
Chicken now appears at 82–84% of all-hall lunches/dinners (99–100% at Arrillaga, FloMo and Wilbur;
63% at Stern, Ricker and Branner), vs. 51–59% before. **Measurement trap:** the diet analysis's entrée
rule counts Grilled Chicken as an entrée but the vegan twin as a placeholder "staple". So the
all-entrée vegetarian share (0.73–0.75 → 0.62–0.65) overstates the change. Use rotating entrées.

I2. **Vegetarian trend (rotating entrées, name-based).**
- Arrillaga, 2022 → 2026: meat-free share 0.57–0.62 (2022-23) → **peak ~0.70 (Spring 2024 –
  Spring 2025)** → 0.56–0.66 (AY25-26) → 0.62 (Fall 2026). Meat-free entrées per meal: ~2.0–2.4 →
  2.9–3.1 (Winter/Spring 2024 peak) → 1.85–1.95 (AY25-26 on). Meat entrées per meal: 1.4–1.6 →
  ~1.0 (AY24-25) → 1.2–1.46 (AY25-26).
- All halls: 0.65–0.66 (AY24-25) → 0.60–0.62 (AY25-26 and Fall 2026). Meat-free entrées per meal
  2.2 → 1.8–2.0; meat entrées 1.14–1.20 → 1.20–1.33.
- **Official-only confirmation**: Mar 2025 0.637 / 2.14 meat-free per meal; May 2025 0.624 / 2.02;
  Nov 2025 0.596 / 1.72; Fall 2026 0.597 / 1.90. Meat stays ~1.2 per meal throughout.
- **Story:** "Peak plant" was AY23-24/AY24-25. The new 35-day menu (Sep 2025) has fewer
  rotating meat-free entrées (−15%), the same or slightly more meat, plus a daily grilled-chicken/
  grilled-vegan pair. That's real, but modest, and it is not the "vegan collapse" that Stanfood's tags suggest.
- By hall, Fall 2026 (all entrées): Stern most meat-free (0.705), Lakeside least (0.598; beef on 29%,
  pork on 35% of meals).
- Caveat: Spring 2024 (Stanfood's launch months) shows inflated menu sizes (4.5 rotating entrées
  vs. ~3.3 later); treat it as soft.

I3. **Protein mix (rotating entrées, all halls; share of lunches/dinners with ≥1 dish).**
| | Fall 2024 | Spring 2025 | Fall 2025 | Spring 2026 | Fall 2026 |
|---|---|---|---|---|---|
| chicken (rotating) | 0.57 | 0.59 | 0.55 | 0.59 | 0.59 |
| beef | 0.16 | 0.19 | 0.20 | 0.22 | 0.19 |
| pork | 0.19 | 0.19 | 0.20 | 0.21 | 0.22 |
| seafood | 0.18 | 0.10 | 0.18 | 0.16 | 0.15 |
- Beef is up modestly (≈ +25–35% vs Fall 2024), but at Arrillaga it is still below 2022-23 (0.31–0.37).
  Arrillaga beef: 0.12 in Fall 2024 → 0.31 in Spring 2026 → 0.21 in Fall 2026.
- **Salmon doubled while seafood fell.** Salmon on 3.3% → 6.8% of lunches/dinners (Fall 2024 → Fall
  2025; matches chef Brewster's quote), white fish (basa/tilapia/cod/pollock) 15% → 6%, total seafood
  19% → 15%. Branner serves no seafood (allergen-free hall).
- Turkey is rare (1–4%). Lamb is new in 2026 (1.6%).

I4. **Hard-coded ingredient fields.**
- **Fall 2026: 27% of lunch/dinner menu lines carry no actual recipe** (18,776 official lines): 11.2%
  "chef's choice …" / "Please refer to dining hall chef or manager for ingredient and allergen
  information"; 9.0% the Jain rule list (Craveable Grains, Flavor Forward Legumes); 3.7% blank; 3.3%
  generic ("(assorted) breads, cheeses, deli meats…", "seasonal vegetables"). That's ~5 such lines per meal.
- One text, 900+ servings: Soup of the Day = "chef's choice soup of the day" (897 rows, 7 halls,
  no diet label 99%). Composed Salad = "chef's choice composed salad" (994). Grilled Vegan/Vegetarian =
  "chef's choice grilled vegan OR vegetarian option" (528). It is **never tagged vegan or vegetarian**
  (only halal, then nothing after 10-20), so label-based vegan counts miss a daily vegan dish.
  Craveable Grains / Flavor Forward Legumes are always tagged GF + vegan (+ halal before 10-20) on rule text.
- **2022-24 one-word cards:** 11.5% of Arrillaga entrée cards listed a single item, vs. 1.0% in 2026.
  "chicken" alone stood for 13 different dishes (Harissa Chicken, Chicken Tikka Masala, Chicken Satay…),
  "pork" for 6, and **Pasta Bolognese's card was just "pasta"** (116 of 121 servings): no meat in the
  ingredients of a meat dish. No separate sauce item was listed those nights; the components were simply missing.
- **A pasted batch recipe:** "Spicy Gochujang Korean Chicken Wings" (FloMo dinner, listed for
  2026-12-02) has as its ingredients: "85lb chciken wings Spicy marinade: 20 tablespoons gochujang Korean
  red chili pepper paste 20 tablespoons barbecue sauce any type …" (typo as published).
- 2025 official scrapes: 10 build-your-own bars had ingredients "Not listed".
- Names vs ingredients (after fixing classifier false positives): Spaghetti and Meatballs lists no
  meatballs (5/23 rows), Clam Chowder & Bread Bowl lists only "bread bowl", Korean BBQ Chicken lists
  "Soy Sauce, Sesame Oil", and Grilled Ginger Lemongrass Chicken lists "CHICEKN".
- Explainer use: a sidebar "What the menu doesn't tell you". It pairs with the label errors (B4) and
  phantom services (C7).

I5. **Fish species: four eras** (`analysis/followup/fish.py`; species from the dish name, or from the
ingredients for generic names like "Fish & Chips"; lunch + dinner).
- **No "rock cod" anywhere** in any archive since May 2022 (names, ingredients, descriptions). "Rock fish"
  appears only as Sesame 5-Spice Herbed Rock Fish on a few days (Feb 2025 – Apr 2026). If rock cod was the
  standard white fish, that was before May 2022, which no archive covers. Ask the user when.
- **2022-23, Arrillaga:** salmon + pollock (pollock 37–42% of fish servings), then salmon only
  (Winter 2023: 100%). Fish on 10–20% of meals.
- **Basa era: 2024-04-03 → 2025-04-04.** Basa (Thai Crispy Basa Fish, Basa with Ginger Scallion Oil, Turmeric
  Lime Curry Basa) peaked at 16–19% of all-hall lunches/dinners in Aug–Sep 2024, alongside tilapia
  (2023-06 → 2025-04-09). Basa was 35–38% of fish servings in Fall 2024 / Winter 2025.
- **Cod era: from April 2025.** Basa and tilapia vanished within the same week (last basa 04-04, last tilapia
  04-09), mid-quarter, *not* at the Sep 2025 menu change. Cod (Battered Cod, Cod with Ginger Scallion Oil,
  Parmesan Crusted Cod, Crispy Cod Fish Tacos) took over the same recipes. **Basa with Ginger Scallion Oil →
  Cod with Ginger Scallion Oil.**
- **Salmon era: from Sep 2025.** Salmon on 6–8% of meals (vs 2–3% a year earlier), ~50% of fish servings.
  Fall 2026 adds Miso Black Cod (sablefish, 6 halls). Arrillaga ran a Poke Bar in Winter–Spring 2026.
- **Total fish fell:** 19–20% of all-hall lunches/dinners (2024 – Winter 2025) → 13–14% (AY25-26) → 9.6%
  (Fall 2026, official). Branner serves no fish at all in Fall 2026.
- **Checked against official scrapes, same dates:** Mar 2025 has basa + tilapia; May 2025 has neither (cod);
  Nov 2025 is salmon. Stanfood matches each one, so the switches are not source artifacts.

I6. **Plant proteins and meat replacements** (`analysis/followup/plant_protein.py`; primary category from the
dish name, lunch + dinner; 8,317 dish-servings, 315 dishes; official vs Stanfood counts on identical meals
agree almost exactly, e.g. tofu 60/61, 158/158, 24/24, 220/237).
- **Tofu dominates, but less than it did:** 59–65% of plant-protein servings (all halls, 2024 – Spring 2025)
  → 45–48% from Fall 2025. Tofu on 38–42% of lunches/dinners → 32%. 158 different tofu dishes.
- **The Sep 2025 menu diversified the plate:** jackfruit 0.4% → 8% of meals (Fall 2025, first seen
  2023-09-27); **tempeh debuted 2025-10-29** (3–4% of meals; Teriyaki Tempeh, Crispy Korean-Style
  Tempeh); "Beyond" dishes from 2025-08-16 and Impossible Burger from 2024-12-05 (3% of meals). Mushroom /
  vegetable-as-meat (Hongos al Pastor, King Oyster "Scallop", Cauliflower Steaks) doubled to 9% of the mix in
  Fall 2026. **No seitan, ever.**
- **Processed analogues held steady:** chick'n-style (Gardein per ingredients) + crumbles / "beef" + Impossible /
  Beyond together are on 17–22% of meals every term. Within that, "beef" crumbles declined (Arrillaga
  2022-23: 24–33% of the plant-protein mix → 9–10%), while chick'n stayed at ~13–17%.
- **From carbs to protein:** meat-free rotating entrées per meal fell because **pasta/pizza/mac entrées
  dropped (0.87 → 0.57–0.69 per meal)** and other veg mains dropped (0.58–0.61 → 0.43–0.51), while
  plant-protein entrées *rose* (0.65 → 0.72–0.74). Plant-protein dishes per meal: 0.65 → 0.73.
- **By hall (Fall 2026):** Casper has a plant protein at 93% of meals (black bean burger 30%, tofu 47%,
  Impossible 11%). **Branner uses Beyond (pea protein, soy-free) at 21% of meals and tofu at only 17%**,
  which fits an allergen-friendly hall avoiding soy. Lakeside leans on chick'n (18%), Stern on mushrooms (16%).
- **Arrillaga long run:** any plant protein on 44–48% of meals (2022-23) → 60–64% (2024-26).

I7. **Beef–mushroom blending in ground-beef dishes** (`analysis/followup/beef_mushroom.py`; ingredient lists
only, so coverage is Arrillaga 2022-24 plus official snapshots Mar/May/Nov 2025, Feb 2026 and Fall 2026;
"vegetable soup base (contains … mushroom …)" is stripped so it doesn't count as a blend). **Small samples:**
ground-beef dishes are rare (~44–222 servings per period, 4–17 dishes).

| period | blend | mushroom *seasoning* only | no mushroom | card unusable* | servings |
|---|---|---|---|---|---|
| 2022-23 Arrillaga | 21% | – | 10% | 68% | 222 |
| 2023-24 Arrillaga | 33% | – | 11% | 56% | 82 |
| Fall 2024 Arrillaga | 75% | – | – | 25% | 12 |
| Spring 2025 scrapes (all halls) | 54% | 44% | 2% | – | 43 |
| Nov 2025 – Feb 2026 scrapes | 75% | – | 25% | – | 8 |
| Fall 2026 (all halls) | 34% | 2% | 64% | – | 44 |
\*card unusable = beef not listed at all, or a one/two-word card ("pasta", "grass fed beef (halal)").
- **Blending predates the data.** The earliest cards (May–June 2022) already say "grass fed beef (halal) and
  mushroom blend" (Beef Bolognese Lasagna), "bolognese mushroom beef sauce (beef, mushrooms, …)" (Beef Ragu),
  "beef with mushrooms" (Beef Keftedes), and "grass fed beef (halal), mushroom, panko…" (Zesty Meatballs).
  The data can't show *when* it was introduced. Among readable cards, blends were 66–75% in 2022-24.
- **The Farm Burger is not a blend, despite its card.** 2022-24: "grass fed beef (halal)". 2025-26: "beef,
  mushroom mix (garlic powder, onion powder, mushroom seasoning, salt, pepper)". The "mushroom mix" is a
  seasoning with no mushrooms, which is why Spring 2025 shows 44% "seasoning only".
- **Why Fall 2026 looks less blended:** (1) Lakeside cooks its own "Bolognese Sauce" (beef, tomato sauce,
  onions…, no mushroom; 11 servings), while the shared-menu Pasta Bolognese keeps "beef, mushroom blend".
  (2) Spaghetti and Meatballs switched from a house "meatball mix (beef, mushroom blend, …)" (Mar–Nov 2025)
  to bought "(non-halal) meatballs (beef, pork, breadcrumbs, romano cheese…)" (Sep–Oct 2026). Blended dishes
  still served in Fall 2026: Beef Bolognese Lasagna, Chipotle Beef Picadillo ("ground beef with
  mushroom"), Pasta Bolognese, Meatloaf, Loco Moco.
- **A different extender:** Lakeside's Chili con Carne (Oct–Nov 2026) is "beef, beans, tomatoes, food starch,
  textured vegetable protein (soy flour…)", a commercial chili stretched with soy, not mushroom.
- **The 2022-24 cards hide it:** 68% of 2022-23 ground-beef servings have unusable cards. Pasta Bolognese read
  "pasta" for 116 servings; the Farm Burger read "grass fed beef (halal)". So the trend before 2025 can't be
  measured well; the dish-level examples are the reliable part.
- Context to check: Stanford co-leads Menus of Change, whose "protein flip" and the James Beard Blended
  Burger Project promote mushroom–beef blends. Not yet sourced here.

I8. **Problems for specific diners** (`analysis/followup/halal.py`, `jain.py`, `hidden.py`; official fall 2026 unless noted)

**Halal: three phases this fall** (meat entrées = chicken/beef/lamb/turkey, lunch + dinner)
| phase | meat entrées with a halal signal | lunches/dinners with **no** identifiable halal meat entrée | meals |
|---|---|---|---|
| Sep 15 – Oct 19: halal icon/tag | 85% | 6.5% | 474 |
| **Oct 20 – Nov 1: nothing** | **0%** | **100%** | 171 |
| Nov 2 – : "[Halal]" typed into the ingredient text | 64% | 19% | 254 |
- Verified on our own raw pages: since November, **no item carries the halal icon (H2.png)**. Halal survives only as
  text inside ingredients ("[Halal] chicken, …"), which the site's filters can't use. (The kosher icon K2.png
  still appears on 5 pages.) The daily Grilled Chicken went from 88% tagged to 61% with text and 39% with nothing.
- Earlier channels shifted too: 2022 "(halal)" inside Arrillaga ingredient text (85–88% of meat entrées) → removed
  2022-09-14 along with the sourcing words → official icons (Mar 2025: 77% of meat entrées tagged) → Fall 2026
  icon until 10-19 → text. The May 2025 scrape shows no halal tags at all, probably a scraper gap (it also has
  all V/VG flags false).
- Contradictions among halal-TAGGED items (13 dishes): Beef Bourguignon (bacon + red wine, Arrillaga 09-27);
  8 dishes with mirin or cooking wine (Beef Nikujaga, Teriyaki Beef, Korean-Style Galbi Short Ribs, Creamy
  Tarragon Chicken, Gochujang-Glazed Tofu…); and in one Nov 2025 official scrape (not corroborated) **Pork
  Vindaloo, Char Siu Pork and Pork Chile Verde tagged halal** at FloMo/Branner.
  (False positives removed: collard, durum, wine vinegar.)

**Jain**
- The word "Jain" appears **nowhere** in any source: not in names, labels or ingredients. Jain options exist
  only as two template lines, "Craveable Grains" and "Flavor Forward Legumes", whose ingredient field is
  the rule ("** No Alliums… ** No Root vegetables… ** No Mushrooms…"). The actual dish is never named. They're tagged GF + vegan (+halal before 10-20).
- Rollout: 2026-01-29 (Arrillaga, Wilbur) → Casper 02-02 → Lakeside, Ricker, Stern 02-03 → FloMo 02-16.
  **Never at Branner or EVGR.** Since 02-16 they're on ~96–100% of lunches/dinners at Arrillaga, FloMo, Ricker
  and Wilbur, 84–92% at Lakeside and Stern, but only **33–40% at Gerhard Casper**, the hall the user says hosts the
  main Jain station. Casper's online menu is dominated by Grilled Chicken, burgers and pasta. R&DE describes it
  as an "Asian vegetarian… no onions, garlic, root vegetables" kitchen, but that station isn't visible in the
  menu feed. **User: confirm.**
- Outside the templates, a Jain diner can verify very little: **~49% of lunch/dinner dish cards can't be checked**
  (chef's-choice placeholders, "marinara sauce", "seasoning", "stock", "seasonal vegetables" with no
  contents). Of those that can, alliums block 38% of rows, roots 17%, mushrooms 7%. The fully documented
  Jain-safe items are almost all plain starches/sides (GF penne, corn, plantains, rice, roti). The one main is
  **Grilled Tofu Patty (Casper only)**. Branner: 96% of meals have nothing verifiable. Ricker: 35%.

**Vegans / vegetarians** (see B2, B4, I4): rotating-vegan deserts recur on the 35-day cycle; weekend brunch is worst;
**Breakfast Taco Bar is tagged vegetarian on all 20 fall servings but lists "pork chorizo"**; Grilled
Vegan/Vegetarian is never tagged vegan; Crispy Korean-Style Tempeh is "vegan" with honey.

**Pork, beef, alcohol not in the name (fall 2026)**
- Pork/lard/gelatin in dishes with no pork word: 29 dishes, 277 servings. Mostly stations (Panini Station: ham;
  Omelet Station: bacon), but also **Hearty Minestrone (gelatin + beef stock)**, **Creole Corn Maque Choux (bacon)**,
  **Crispy Corn Tostada ("(non-halal) lard (in refried beans)")**, Frijoles Charros (bacon), Braised Southern Greens (ham).
- Beef stock/base in non-beef dishes: 5 dishes, 34 servings: Hearty Minestrone, **Caribbean Lamb Curry (beef
  soup base; tagged halal)**, the jambalaya, Southern Pork Stew. Relevant to Hindu students.
- Alcohol: **36 dishes, 143 servings in fall 2026** despite the FAQ's "we do not cook with alcohol". Shaoxing in
  Char Siu Pork/Tofu, mirin in Japanese Chicken Teriyaki, Agedashi Tofu, Miso Glazed Eggplant, Kabocha;
  wine in Lemon Beurre Blanc, Wild Mushroom Bourguignon; sherry in Jerk Pork Belly. Several are tagged vegan or halal.

**Kosher:** the kosher tag appears on **9 rows ever** (random sides like Roasted Carrots & Brussels Sprouts,
Honey Grilled Tofu), although R&DE brands FloMo as the Kosher Kitchen. Kosher information lives in a static PDF
(`external-datasets/rde-official-pdfs/2025-06_Kosher_Items_List.pdf`), not the menu.

**Allergies** (B3, I4): 11% of lunch/dinner lines say "Please refer to dining hall chef or manager for ingredient and
allergen information"; allergen codes miss things the same card lists (Cilantro Lime Salmon has no FISH code;
Chicken Pad Thai's oyster sauce appears only as a shared-equipment shellfish warning).

**Systemic data issues to note in the explainer's methods box:** the halal icon was removed mid-quarter; Stanfood stopped
tagging in Sep 2025; menus change near the day (A6); phantom Casper breakfasts (C7); 27% of lines have no
recipe (I4); recipe IDs reused as placeholders; typos ("CHICEKN", "chciken").

I8a. **Correction / refinement on Jain at Casper (after user's ground truth: Casper serves allium-free veg
dishes such as tandoori tofu, paneer, dal makhani for vegetarian + root-free students).**
- Casper's Indian vegetarian dishes *are* in the data, often **served at no other hall that day**: Dal Gobi,
  Sunrise Korma, Dal Makhani, Dal Palak, Matar Paneer, Chana Masala, Curried Tofu, Vegetable Tofu Curry, Potato &
  Sweet Pea Curry with Paneer. Casper-only rows jump in Jan–Mar 2026 (13), alongside the Jain template launch.
  "Tandoori Tofu" appears in no source.
- Frequency in the menu feed: an Indian-style vegetarian main is on **8.3% of Casper lunches/dinners since
  2026-01-26**. That's the highest of any hall but close to FloMo (8.0%); others are 4–7%. So the feed shows the
  station only intermittently, or names only some of its dishes.
- **The recipe cards don't say allium-free.** Every official card for these names lists alliums: Dal Makhani,
  Chana Masala, Dal Palak (garlic, ginger, onions); Matar Paneer (+ carrots); Potato & Sweet Pea Curry with Paneer
  (+ potato, a root). That includes Casper's own listings (Dal Palak and the paneer curry, 2026-10-19). Only
  Channa Dal (FloMo) and Malai Tofu Curry (2024) list no alliums. Either Casper cooks Jain versions under the
  shared standard card, or they aren't allium-free. **The data can't tell which. Either way, a Jain student
  reading the official menu would be told these dishes contain onion and garlic.**
- Stanfood vs official, on the same Casper services (Sep 15 – Nov 1, 2026): Stanfood's extra Casper rows are
  mostly breakfast items and burgers, not Indian dishes, so Stanfood isn't capturing a hidden station either.
- Revised framing: "Jain dining is real but invisible as such. It is never named, the two daily lines are rules
  rather than dishes, and the dishes made for it carry recipe cards that list onion and garlic."
