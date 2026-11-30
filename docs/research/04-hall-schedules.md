# 04 - Which dining halls served which meals when (2022 to 2026-11-10)

Written 2026-11-10. Companion file: `04-hall-schedule-proposed.csv` (72 rows, the proposed schedule). This report gives the evidence, the conflicts and what is unknown.

## 0. Answers in brief

| Question | Answer | Confidence |
|---|---|---|
| Q1 EVGR | Opened with lunch in Sept 2020. Weekdays only, never weekends. Lunch + dinner through the end of spring 2025 (last lunch 2025-06-11). From Fall 2025 **dinner only** (5-7 pm) through spring 2026; last published service dinner Wed 2026-06-10. **Absent from the Fall 2026 hours page, so closed for AY2026-27**; the Stanford Daily (2026-10-28) calls it "the closure of EVGR Dining". Exact closure date and reason are not published. It is not "missing from the data" for 2025-26: it really served dinners, but R&DE's menu site published no EVGR menus in that period, so the gap is a data gap through June 2026 and a real closure after it. | Dinner-only in AY2025-26: high. Closed in Fall 2026: high. When/why/whether converted: unknown (no evidence of conversion; the new "EVGR.n" coffee shop is planned for a different, unused room near the EVGR Pub) |
| Q2 Casper | Weekday breakfast and weekend brunch + dinner were published through the last AY2024-25 capture (2025-06-13) and the owner confirms they were served. Neither exists from AY2025-26 (published hours 2025-10-10 onward: Mon-Fri lunch + dinner only; Stanford Daily 2025-10-19). Casper was closed for summer in every year 2022-2026. Because Casper closed for summer after 2025-06-11 and the first Fall 2025 hours capture is 2025-10-10, the changeover is "the start of Fall 2025"; no earlier cutoff date exists. | Changeover at start of AY2025-26: high. Exact day: unknowable from public sources (any date from 2025-06-12 to about 2025-09-20 is equivalent for the pipeline). Summer closed: high |
| Q3 Summers | Arrillaga was **open** in summers 2022, 2023 and 2024 and **closed in summers 2025 and 2026** (2025: closed after dinner June 15; 2026: closed after dinner June 12; both reopen in the fall). Stanfood's record is right. The open set differs every summer (table in section 3). | Arrillaga 2025 and 2026 closed: high. Summer 2025 Wilbur/Florence Moore/Ricker: unknown |
| Q4 Others | Section 5. | |
| Q5 Breaks | Section 6. | |
| Q6 Late night | Arrillaga Nights: Tue-Sat 9:00 pm-2:00 am in Fall 2026. Section 7. | high for 2024-09 onward |

Biggest methodological finding: **menu cadence cannot separate real from phantom services for Casper, Branner, EVGR or summers.** The official menu site and Stanfood publish menus for closed halls, for meals that do not exist (Casper breakfast and weekends through 2026-11-08; Branner breakfast) and for dates up to three weeks before a hall reopens or after it closes (Stern 2024-08-27 onward; Wilbur and Ricker in summer 2026). Published hours are the authority. Menu cadence is used here only as a consistency check.

## 1. Sources and shorthand

"H(ts)" in the CSV and below is a Wayback capture of R&DE's hours page, `https://web.archive.org/web/<ts>/https://rde.stanford.edu/dining-hospitality/dining-locations-hours` (old path `/dining/dining-locations-hours` for 2022 captures). I read the previous pass's raw captures (read-only) and re-read the ones cited here; text extraction of the key ones was checked by hand. Captures used: 20220617150652, 20220825220324, 20220908154944, 20221005143714, 20240518165507, 20240805000809, 20240828011353, 20240912233106, 20240918220641, 20241205070215, 20250613215626, 20251010154214, 20251116021741, 20260520034429, 20260714063509, 20260804225441, 20260922031542, 20261005182829. The **live page was also fetched on 2026-11-10** (HTTP 200) and matches the 2026-10-05 capture (no EVGR; Casper lunch + dinner only).

R&DE PDFs (all live on rde.stanford.edu; saved only to scratch):
- Summer 2024 hours: `/sites/default/files/2024-06/SDHA 2024 Summer hours.pdf`
- Spring break 2024: `/2024-03/2024_Spring_Break_Hours.pdf`
- Winter closure 2024: `/2024-12/DiningWinterClosure2024.pdf`
- Thanksgiving 2025: `/2025-11/2025_SDHA_Thanksgiving Hours_Dining.pdf`
- Winter break 2025: `/2025-11/2025 SDHA Winter Hours_Dining Halls.V2.pdf`
- Spring break 2026: `/2026-03/FINAL_2026 Spring Break Hours Dining Hall_V5 (1).pdf`
- Winter 2022: `/Dining/PDF/20221129_Winter_Hours_8.5x11.pdf`
- Summer 2023 hours (R&DE document hosted at `https://www.iadclaw.org/assets/1/6/Summer_Cafe_Retail_Hours_2023.pdf`)
- Summer 2026 PDF `/2026-06/2026 Hours of Operations_Cafes & Markets Only_Summer_V2.pdf` covers cafes only (not used for halls).

Stanford Daily: 2022-10-04 (updated-campus-dining-2022), 2023-10-05 (hot-breakfast-disappears), 2025-10-19 (casper-dining-closed-onweekends-2025), 2025-11-21 (afdc-and-lakeside-to-remain-open-during-thanksgiving-break), 2026-10-28 (gsc-coffee-shop), 2026-10-29 (ugs-evgr-n-coffee).

Menu data: `dishes.parquet`, queried read-only; source names as in the file. The earlier pass's `research/05-official-site.md` records that the official menu site's dropdown lists EVGR with no meals and Casper with breakfast daily.

Basis labels: **documented** = published schedule/announcement; **menu_cadence** = inferred from menu data (source named); **owner_report**.

CSV conventions: `hall` may hold several halls separated by `|` (expand to one row each); `*` means all halls; `day_type` and `meal` may be `any` (all weekday and weekend days / all meals) for summer and break rows. Weekend Brunch is filed as `Lunch` (matches the draft's convention). When rows overlap, the narrower window wins and `not_served`/`unknown` beat an open-ended `served` row; summer and break rows override academic-year rows. Dates are inclusive. An empty `valid_to` means "still in force".

## 2. Q1 EVGR Dining

Timeline and evidence:
- **Opening:** first hours-page capture with EVGR Dining is 2020-09-09 (weekday Lunch 11:00-1:00); Dinner 5:30-8:00 added by 2021-01-29. EVGR residents first moved in Sept 2020 (Stanford News 2020-09-03). Documented, high.
- **2021-22 through spring 2025:** Mon-Fri Lunch + Dinner, closed weekends in every capture. Lunch to 1:30 from spring 2022; dinner 5:00-8:00 from fall 2022, **5:00-7:00 from fall 2023** (H 2023-10-14). Documented, high. Closed for summer every year (2022: after June 8; 2024: after June 12; 2025: after June 11). Winter 2022 PDF: closes Dec 16, reopens "January 9, 2023 for Lunch".
- **AY2024-25:** the Fall 2024 captures (2024-09-12, 09-24) list Dinner only (pre-opening) while Stanfood has weekday lunches from 2024-09-19; lunch is in H from 2024-12-05. Believed Stanfood (lunch served). Stanfood also shows EVGR weekend lunches/dinners in 2025; no published schedule ever had weekend service, so those are phantom.
- **AY2025-26: dinner only.** H(2025-10-10) through H(2026-05-20): "Mon-Fri Dinner 5:00-7:00". The EVGR page capture 20251109002332 shows "Fall Quarter Hours / Mon-Fri / Dinner" only (the 20250618141418 capture still showed Lunch 11-1:30 + Dinner under Spring). The Thanksgiving 2025, winter-break 2025 and spring-break 2026 PDFs all list EVGR reopening with "Dinner" (Dec 1, Jan 5, Mar 30). Menu cadence agrees: Stanfood's only post-June-2025 EVGR services are five weekday Dinners 2025-09-22..26 (the first week of Fall 2025) with no lunches. So lunch ended with spring 2025 (last lunch 2025-06-11, then summer closure), not 2025-09-14: for the pipeline the difference is nil, but the lunch rule should end 2025-06-11.
- **Why the menu data stops (June 2025):** the official menu site lists EVGR but publishes no meals for it (earlier pass, `05-official-site.md`; EDA P8). Stanfood has only the five September dinners and a few one-item rows. This is "missing from the data" for Fall 2025 through Spring 2026 (hall demonstrably served dinners), not closure.
- **Summer 2026 and after:** H(2026-07-14, 2026-08-04): "EVGR Dining will close for the Summer after dinner on Wednesday, June 10th and will reopen in the Fall." H(2026-09-22), H(2026-10-05) and the live page (2026-11-10): **EVGR Dining is not listed at all**, although every other hall is. `rde.stanford.edu/dining-hospitality/evgr-dining` now returns a 301 redirect to the hours page (it was live through at least the 2025-11-09 capture). Stanford Daily 2026-10-28 (GSC coffee-shop story) says "the closure of EVGR Dining and the EVGR Pub's limited hours underscore the need for" a student-run cafe; the 2026-10-29 follow-up says the proposed space "currently sits unused", an "auxiliary room near the EVGR Pub". Conclusion: closed for AY2026-27; **converted: no evidence either way** (the coffee shop is a separate proposal, 8 am-noon Mon-Fri, hoped for winter quarter 2027). I did not find an R&DE announcement of the closure, its date or its reason. Rated high that no EVGR dining-hall service exists in Fall 2026, low on anything beyond that.
- The EVGR Pub (Thu-Sat evenings) and EVGR Marketplace are separate venues and excluded.

Draft §4.4 said "EVGR lunch until 2025-09-14, dinner always". Correct to: lunch until 2025-06-11, dinner until 2026-06-10, nothing from Fall 2026.

## 3. Q3 Summers 2022-2026 (done before Q2 because it determines the Casper question)

Seasons by which halls were open (published, with menu check):

| Summer | Open | Closed | Evidence | Confidence |
|---|---|---|---|---|
| 2022 | Arrillaga from Sat 06-18 dinner (interim hours 06-09..06-13, closed 06-14..06-17), Mon-Sun B 7-9:30, L 11-2, D 5-8; Lakeside 06-18 to after dinner 08-15 | all others (closed after dinner 06-08); fall opening Fri 09-23 (EVGR Mon 09-26) | H(20220617150652, 20220825220324, 20220908154944, 20221005143714); entree.today Arrillaga gap exactly 06-14..17 | high |
| 2023 | Arrillaga; Lakeside from dinner 06-24 (inferred) | all others closed 06-14 | Summer 2023 hours PDF. The PDF header "Lakeside Dining and Arrillaga Family Dining Commons ... Reopening at Dinner on June 24th" is ambiguous; AFDC menus exist on 06-22 and 06-23 (only 06-21 is missing), so I read the reopening as Lakeside's. Lakeside end date not published; no 2023 menu data for Lakeside. Fall-2023 reopening date not found | AFDC open: medium-high; Lakeside: low |
| 2024 | Arrillaga all summer (B 7:30-10, L 11-3, D 5-8:30; weekend Brunch 10:30-1:30 + D); Lakeside 06-22 to about 09-04 (closed 06-13..06-21) | Wilbur, Stern, Branner, Casper, Florence Moore, Ricker, EVGR (closed after dinner 06-12; fall opening 09-20) | Summer 2024 PDF; H(20240805000809, 20240828011353); entree.today + Stanfood continuous | high |
| 2025 | Lakeside 06-21 to 08-17 ("Open June 21st to Aug. 17th"); Stern from 06-16 ("remains open for the summer", Stanfood to 09-04) | **Arrillaga closed after dinner 06-15**; Casper, Branner, EVGR closed 06-11 | H(20250613215626) (last capture before 10-10); Stanfood Lakeside 06-27..08-17, Stern 06-27..09-04, no Arrillaga/Casper/Branner/EVGR after 06-22 | published plan: high; **Wilbur, Florence Moore, Ricker: unknown** |
| 2026 | Stern all summer; Florence Moore to after dinner 09-01; Ricker to after dinner 08-16 | **Arrillaga closed after dinner Fri 06-12**; Lakeside, Wilbur, Casper, Branner, EVGR closed after dinner Wed 06-10 (all "reopen in the Fall") | H(20260714063509, 20260804225441), two in-season captures. Fall hours begin Fri 09-18 (H 20260922031542) | high |

**Arrillaga in summers 2025 and 2026:** closed, with published notices in both years. This matches Stanfood, which has no Arrillaga menus from 2025-06-23 to 09-19. The 7 and 13 Arrillaga dates the EDA counts in the Summer 2025/2026 terms (pipeline summer = Jun 16-Sep 14) are the first days after closure (2025-06-16..22) and pre-opening days (2026-09-07..14); in 2026 they also include 06-13..21 menus (lunch/dinner only, no breakfast) after the 06-12 closure. Treat all of these as phantom/stale. The owner's belief is right.

**Conflicts:**
1. Summer 2026: Stanfood has Wilbur menus on every day (92 of 92 summer days), Ricker to 09-30 and Casper/Lakeside/Arrillaga to 06-21. R&DE says Wilbur closed 06-10 and Ricker after 08-16, in captures taken in July and August. I believe R&DE: the captures were taken mid-summer, and Stanfood's 2026 summer menus are mostly the generic station items (jaccard 0.6-0.96 between halls), so they look like a rolling template published for all halls.
2. Summer 2025: the only published schedule (06-13) closes Wilbur, Florence Moore and Ricker from 06-11, but Stanfood has Wilbur B/L/D daily 06-27..08-17 (52 days, incl. 16 weekend days, hall-specific dishes, jaccard 0.06-0.15 against Lakeside/Stern), Florence Moore 16 weekdays 06-30..07-18 and Ricker 5 dates. Unlike 2026 these look hall-specific, but R&DE revised its summer plans in other years after mid-June (2024's May plan had Stern and Casper reopening in June; the August captures dropped that). With no capture 06-14..10-09 I cannot settle it: rows marked `unknown`, low.
3. Stern 2024: Stanfood has full B/L/D menus 08-27..09-15 though the 08-28 capture lists Stern closed. Taken as pre-opening/phantom (low-medium).
4. Summer 2024 weekend "Breakfast 7:00-9:30" (Arrillaga/Lakeside/Stern in the May 2024 capture) was superseded: the 2024-06 PDF and the August captures publish weekend "Brunch/Lunch 10:30-1:30". The draft's `weekend_breakfast` allowance for summer 2024 rests on the superseded plan; Arrillaga's weekend "Breakfast" in summer 2024 averages 2.5 dishes (fragments), which supports "brunch filed under Breakfast".

## 4. Q2 Gerhard Casper

| Period | Weekday | Weekend | Evidence |
|---|---|---|---|
| AY2021-22 to AY2022-23 | Breakfast 7:30-9, Lunch 11-1:30, Dinner 5-7 (5-8 from fall 2022) | Brunch 10:30-1:30 + Dinner | H captures; documented, high |
| Oct 2023 on | Breakfast is "enhanced continental" (Ricker, Casper, Florence Moore lost hot breakfast) | unchanged | Daily 2023-10-05 + H; still labelled Breakfast, so still a real service |
| AY2024-25 | Breakfast ("Opens for Continental Breakfast on 09/20"), Lunch, Dinner | Brunch/Lunch 10:30-1:30 + Dinner 5-8 | H 2024-09-12..2025-06-13; owner confirms breakfast and weekend service this year |
| Summers 2022-2026 | closed every summer (see section 3) | closed | H captures; documented, high |
| AY2025-26 and Fall 2026 | **Lunch 11-1:30 + Dinner 5-8 only** | **closed** | H 2025-10-10 through the live page 2026-11-10; Daily 2025-10-19: "R&DE opted to close Casper Dining on weekends for the 2025-26 school year" (to expand Branner); owner report |

The Daily article says nothing about breakfast; the breakfast change is evidenced by the hours pages and the owner. Changeover date: Casper closed for summer after dinner 2025-06-11; the last capture with breakfast/weekend is 2025-06-13 (it still showed the Spring block), and the first without is 2025-10-10, with no capture of any Casper or hours page in between (checked: the Wayback CDX for the hours page lists only 06-04, 06-13, 10-10, 10-15 for this window). So the best-supported statement is "breakfast and weekend service last existed on 2025-06-11 (last pre-summer day) and did not return when halls reopened in Fall 2025". Casper was **not open in summer** in any year, so the owner's uncertainty about summer is resolved: closed (2025: after 06-11; 2026: after 06-10).

Menu cadence check (does not discriminate): Stanfood weekday Casper breakfasts exist on 15 of the first 15 weekdays of Fall 2025 and then intermittently through 2026 (Fall 2026: 17 of 18 weekdays in Sept and 22 of 22 in Oct), and weekend Casper breakfast/lunch rows continue to 2026-11-08, even though no such service is published. What does change: the regular weekend Lunch+Dinner rows with 10+ dishes, present on every weekend in AY2024-25, stop after 2025-06-22 and are replaced by sparse single-meal weekend rows. So menu cadence supports the Fall 2025 changeover for weekends, but is silent on breakfast because the site keeps publishing it. Official-site breakfasts at Casper are phantom from Fall 2025 and so are the five-day-a-week Casper breakfasts in the Fall 2026 NeilMin/own-collector data.

Draft §4.4's Casper rows are directionally right; make the end dates 2025-06-11 (before the summer closure) and add summer closure.

## 5. Q4 Other halls, weekly pattern by academic year

Standard six (Arrillaga, Lakeside, Wilbur, Stern, Florence Moore, Ricker): weekdays Breakfast, Lunch, Dinner; weekends Brunch + Dinner, all documented in every capture 2021-2026. Details that changed (from hours.csv and captures):
- **Arrillaga and Lakeside** "continuous dining": B 7:30-10:30, L 11-4:30, D 5-9 through spring 2024. From Aug 2024: B 7:30-10, L 11-3 (Lakeside 11-2), D 5-8:30. Weekend Brunch 9:30 (to Spring 2024), 9:00 (AY2024-25), 9:30 (Fall 2025 on), Dinner 5-8. Fall 2026 unchanged (H 20261005182829).
- **Wilbur, Stern, Florence Moore, Ricker:** B 7:30-9, L 11-1:30, D 5-8 (5-7 until fall 2022); weekend Brunch 10:30-1:30, Dinner 5-8. Florence Moore kosher kitchen serves lunch and dinner seven days at Hillel when the hall is closed (documented 2022 and in the 2024-26 break PDFs).
- Weekend morning meal is Brunch ("Brunch/Lunch" label since mid-2024). The menu site's Brunch slot is empty everywhere, so weekend brunch appears under Breakfast or Lunch; do not expect a weekend Breakfast.
- **Branner:** Mon-Fri Lunch 11-1:30 + Dinner 5-7 in every capture 2021-2026. Never breakfast, never weekends. Daily 2025-10-19 says Branner "expanded" meals and hours and went fully allergen-free; the published times did not change. Conflict, unresolved: either the expansion is menu-side or the hours page was not updated. Believed the hours page (it is current in 2026-11), but low-medium.
- **EVGR, Casper:** sections 2 and 4.
- **Closures or renovations for a term:** none found for any hall in 2022-2026. Largest within-term gaps in the menu data are break gaps. The apparent EVGR gap Sept 2025 to Feb 2026 is missing data, not closure.

## 6. Q5 Breaks and special periods

Pattern (documented in R&DE closure PDFs; the CSV lists the windows for AY2024-25 winter and AY2025-26 breaks):
- **Arrillaga and Lakeside consolidate service:** both stay open through Thanksgiving week and spring break (modified, often longer, hours: spring break 2026 weekdays B 7:30-10:30, L 11-3 or 2:30, D 5-8:30; Thanksgiving 2025 weekdays B 7:30-10, L 11-2, D 5-8, weekend Brunch 9:30-1:30 + D, Thanksgiving dinner Nov 27 5-8). Florence Moore's kosher kitchen keeps preparing meals, served at Hillel (and a Kosher Station at Arrillaga). Florence Moore itself is closed.
- **Everyone else closes** after dinner on the Friday before Thanksgiving week (2025: Nov 21) and spring break (2026: Mar 20; 2024: Mar 22), and **reopens at different meals**: Wilbur, Stern, Florence Moore, Ricker with Brunch on the Saturday (2025: Nov 29; 2026 spring: Mar 28); Casper and Branner with Lunch on the Monday (Dec 1; Mar 30); EVGR with Dinner on the Monday.
- **Winter break:** staggered. 2025-26: Arrillaga closes after lunch Dec 10 (reopens Brunch Jan 3); Casper after dinner Dec 10 (Lunch Jan 5); Florence Moore, Stern, Ricker, Branner, EVGR after dinner Dec 12; Lakeside and Wilbur after brunch Dec 13 (Brunch Jan 3; Branner Lunch Jan 5, EVGR Dinner Jan 5). 2024-25: Branner after dinner Dec 10 (Lunch Jan 6); Arrillaga after 1:30 pm Dec 11 (Brunch Jan 4); Stern, Casper, Ricker, EVGR after dinner Dec 13; Lakeside, Wilbur, Florence Moore after brunch Dec 14 (Brunch Jan 4, EVGR Lunch Jan 6). 2022-23: Arrillaga after 2 pm Dec 14; Branner Dec 13; the rest Dec 16 after dinner; reopen Brunch Jan 7, Branner and EVGR Lunch Jan 9. So all halls including Arrillaga close for roughly three weeks around the new year; do not assume Arrillaga stays open.
- **Finals, move-in, NSO:** no change in published hours found for finals. Fall opening is staggered and announced late: 2022 Fri Sept 23 (Branner lunch; EVGR Mon Sept 26); 2024 Fri Sept 20 ("Opens for Breakfast on 09/20"; Stanfood menus for Branner, Casper, EVGR and others start 09-19); 2025 not documented (menus start Sat Sept 20; hours capture gap); 2026 "Fall Hours Begin Friday, September 18th" (H 20260922031542). The official site and Stanfood publish menus for 2026-09-14..17 (and Stern from 09-07) before that date, so those are `unknown`. The pipeline's fixed Sept 15 term boundary falls 3 days before Fall 2026 hours begin; this explains the "five 2026-09-15 breakfasts" flagged in §4.4.
- Pipeline impact: menu-data gaps of 8-10 days at Thanksgiving and spring break and 21-24 days at winter break are real closures at the closing halls; they should not be filled.
- Not found: Thanksgiving 2024 and 2023, spring break 2025, winter 2023-24 PDFs. Thanksgiving 2026 and winter 2026 are not yet posted.

## 7. Q6 Late-night dining

All from H captures unless noted.

| Venue | Hours by period |
|---|---|
| Arrillaga Nights / Late Night @ Arrillaga | Not listed on the hours page from at least 2022-04 through 2024-08 (the Daily reported late-night kitchens shuttered after the pandemic; only Lakeside's was listed in 2022-24). First listed 2024-09-12: opens 2024-09-26, **Thu-Sun 9:30 pm-2:00 am**. By 2024-12-05: **Tue-Sat 9:00 pm-2:00 am** (opens winter quarter Jan 7). Fall 2025: Tue-Sat 9:30 pm-2:30 am (10-10 capture), 9:00 pm-2:00 am from 2025-11-16. Winter/Spring 2026: Tue-Sat 9:00 pm-2:00 am. **Fall 2026 (capture 2026-09-22/10-05 and the live page 2026-11-10): Tuesday-Saturday 9:00 pm-2:00 am**. Location 489 Arguello Mall. |
| Late Night at Lakeside | Sun-Thu 9:30 pm-2:30 am in 2022-04 and 2023-10 to 2024-05; Sun-Thu 9:30 pm-2:00 am from 2024-09; 9:00 pm-2:00 am in Jan 2026 and again Fall 2026 (Late Night at Lakeside begins Sept 21; 9:30 in Feb-Spring 2026). |
| Closures | Closes for the summer early: Arrillaga Nights after service 2025-06-07 and 2026-06-06; Lakeside after 2025-06-09 and 2026-06-04. Winter break: Arrillaga Nights after service Dec 7 2024 (reopens Jan 7) and Dec 6 2025 (Jan 6); Lakeside Dec 5 2024 (Jan 6) and Dec 4 2025 (Jan 5). Thanksgiving 2025: Arrillaga Nights closed after service Nov 20, reopened Dec 2; Lakeside reopened Nov 30. Spring break 2026: Arrillaga Nights closed after service Mar 19, reopened Mar 31. |

Practical note for the planned Arrillaga late-night visit: today is Tue 2026-11-10, so Arrillaga Nights is operating. Thanksgiving 2026 and winter 2026 dates are not yet posted; 2025's pattern suggests a close after service the Thursday before Thanksgiving and around the first Saturday of December. Confidence in the weekly hours: high (current page); in the closure dates for 2026: low (extrapolated).

Not covered by the CSV: late-night rows do not fit the `weekday|weekend` schema.

## 8. Per-hall timeline (condensed)

- **Arrillaga:** continuous B/L/D weekdays, weekend Brunch + D, every academic-year period 2022-2026; open summers 2022, 2023, 2024; closed summers 2025, 2026; closes for winter break; open during Thanksgiving and spring break.
- **Lakeside:** same pattern as Arrillaga in the academic year; summer 2022 06-18..08-15; 2023 from 06-24; 2024 06-22..09-04; 2025 06-21..08-17; closed summer 2026; open Thanksgiving and spring break.
- **Wilbur:** B/L/D + weekend Brunch/D; closed summers (2025 uncertain); closed Thanksgiving and spring break.
- **Stern:** same; open summers 2025 (from 06-16) and 2026; closed summers 2022-2024 (2024 pre-opening menus 08-27 on).
- **Florence Moore:** same; open summer 2026 (to 09-01); 2025 uncertain; kosher service at Hillel/AFDC when closed.
- **Ricker:** same; open summer 2026 to 08-16; 2025 uncertain.
- **Casper:** see section 4. **Branner:** weekday L/D only always; summer closed every year. **EVGR:** section 2.

## 9. Corrections to the draft schedule in `data-pipeline.md` §4.4

1. **EVGR lunch** should end 2025-06-11, not 2025-09-14 (the September 2025 services were dinner only). **EVGR dinner** should end 2026-06-10 and the hall is closed from Fall 2026; "dinner always" is wrong for the last 5 months of data. EVGR menu data stops in June 2025 because the menu site stopped publishing, not because the hall closed.
2. **Casper** breakfast and weekend rows: end 2025-06-11, not 2025-08-31 (equivalent in effect but the summer closure makes 06-11 the actual last day). Add Casper's summer closure.
3. **Add summer rows**: the draft's weekly pattern says every hall serves "always". It does not know that only a subset served each summer and that Arrillaga was closed in summers 2025 and 2026. Of the 8-hall list, 2026 summer served only Stern (all summer), Florence Moore (to 09-01) and Ricker (to 08-16); Stanfood's Wilbur summer 2026 is phantom.
4. **Summer 2024 weekend breakfast** (`weekend_breakfast` exemption): superseded plan; the published summer 2024 weekend meal is Brunch. Weekend Breakfast should be `unscheduled` throughout (with brunch under Lunch).
5. **Term boundary**: Fall hours begin Sept 18 in 2026 (Sept 20 in 2024, Sept 23 in 2022), not Sept 15; services in the days between are `unknown`.
6. The weekday Breakfast row for Florence Moore, Ricker and Casper is "continental" since Oct 2023; keep it, but those breakfasts have far fewer dishes (the EDA's fragment rule will catch some).
7. **Break closures**: the pipeline says the schedule does not know breaks. The CSV adds the documented windows for AY2024-26 so that Thanksgiving, winter and spring-break phantom services can be flagged.

## 10. What I could not determine

- The exact day Casper's breakfast and weekend service ended, and whether Casper opened its Fall 2025 term on the same day as other halls.
- Why and exactly when EVGR Dining closed; whether it will reopen; whether its space was converted.
- Summer 2025 for Wilbur, Florence Moore, Ricker (conflict between the 06-13 plan and Stanfood).
- Summer 2023 Lakeside window and Summer 2023/2025 fall-opening dates; Thanksgiving 2024, spring break 2025 and winter 2023-24 dates; Thanksgiving/winter 2026 dates (not yet published).
- Whether any hall served finals-week or move-in services outside published hours.
- Branner's "expanded hours" (Daily) versus unchanged published hours.
- Arrillaga Nights before 2024-09 (not on the pages I could see; may have operated unlisted).
- Whether services published in the hours table were actually served on a given day (the table says what is scheduled, not that food was served).

Reddit r/stanford was searched with no thread found; no social media or newsletters were reachable. The repos with hours files (NeilMin, matmat202, eiiot) were already folded into the earlier pass and were not re-read, apart from the menu data derived from them.
