entree.today Stanford dining archive (PRESERVED COPY)
Source: https://entree.today/FoodsFinal.csv  (downloaded 2026-11-01)
Coverage: Arrillaga Family Dining Commons ONLY, 2022-05-11 to 2024-12-13 (875 days)
Shape: 160,109 rows = one ingredient per row. 1,095 unique dishes. Meals: breakfast/lunch/dinner.
Columns: Ingredient, Dish, Meal, Date, Index, Vegetarian, Vegan, Gluten-Free
Caveats (per source site): not fully accurate/comprehensive; may contain duplicate rows; NO allergen data; single hall only.
Project was sunset 2024-12-13; author unnamed (Vercel-hosted). Preserved here because source may disappear.

--- Added 2026-11-01 (deep inspection) ---
Site is a static Vercel deployment (no JS bundles, no API). Only live files: /, /hamm, /FoodsFinal.csv, /output.css, /favicon.ico, /FinalFinal50.png. ~25 guessed names (Foods.csv, hamm.csv, /api/*, /data, sitemap, robots...) all 404. FoodsFinal.csv re-downloaded: byte-identical to the copy here.
hamm_page_2026-11-01.html = snapshot of entree.today/hamm. NOT dining hall data: a hand-edited weekly schedule of student-cooked co-op dinners at Hammarskjold house (week of 6/01-6/05, apparently 2025). Not useful for the dining-hall dataset.
Author/repo: source code (with Foods.csv exports to 2023-02, scraper using Firebase Firestore collection 'FoodsActual') is public at github.com/brandonlieu2001/entree.today; commits by noah-schechter. See research/04-entree-and-people.md.

--- Added 2026-11-01 (profile by data-engineering pass; details in research/06-mirror-and-unified.md) ---
Exact coverage: 2022-05-11 .. 2024-12-13, 875 distinct dates of 948 calendar days (73 missing).
Missing ranges: 2022-06-14..06-17 (4d), 2022-11-12, 2022-12-15..2023-01-06 (23d, winter break),
  2023-02-19, 2023-06-21, 2023-12-14..2024-01-05 (23d, winter break), 2024-01-23,
  2024-08-26..09-01 (7d), 2024-09-05..09-16 (12d, pre-fall-quarter). Summers ARE covered (Arrillaga open).
Meals: 824 dates have breakfast+lunch+dinner, 49 lunch+dinner only (32 of them weekends), 2 breakfast+lunch
  (2022-06-24, 2023-12-13). 218 of 250 weekend dates still have "breakfast" (2026 R&DE has no weekend breakfast at AFDC).
Dish-level: 21,972 dish-services (date x meal x dish); ~5.8 breakfast / 9.5 lunch / 10.1 dinner dishes per meal.
"Index" = the dish's 0-based position in the R&DE menu list for that meal (stable slot order, e.g. breakfast
  1 Scrambled Eggs ... 6 Waffles). Gaps in the sequence (only 30% of meals are 0..n-1) = items the scraper
  skipped (probably those without ingredient lists). Each (date, meal, dish) has exactly one Index.
Duplicates: 3,394 exact-duplicate rows (2.12%). 340 dish-services have their whole ingredient list repeated
  2-4x (e.g. Performance Bar, Seasonal Steamed Vegetables); 749 have legit partial repeats (e.g. "salt" twice).
  Index collisions (two dishes on one Index) on 2022-11-13, 2023-11-06, 2024-11-17 = two menu versions merged
  under one date (2022-11-12 is missing, so 11-12's menu is probably filed as 11-13).
Other issues: 7 empty-ingredient rows (Chicken Keftedes); 29 dishes have inconsistent V/VG/GF flags across days;
  Vegetarian and Vegan are mutually exclusive (vegan dishes are Vegetarian=False); case-variant names
  ("Cumin Spiced Rice pilaf"); curly-quote names ('Plant Powered "Eggs"'). File order is not date-sorted.
