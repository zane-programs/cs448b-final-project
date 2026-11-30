kevintran-git/stanford_food (https://github.com/kevintran-git/stanford_food) - author Kevin Tran (commit email in public history: kinzerfest@gmail.com)
Mirrored 2026-11-01. Each file = dining_hall_simplified_menu.json at one commit (7-day forward windows, all 9 halls, Breakfast/Lunch/Dinner(+Brunch?),
per-dish ingredients, allergens, trace_allergens, dietary_info). Structure: date -> meal -> {available_everywhere, exclusive_by_hall}. NOT tidy; dedups dishes across halls.
Windows: 2025-05-06..05-12(partial), 05-07..05-13, 05-12..05-18, 05-14..05-20, 05-23..05-29. Unioned: roughly 2025-05-06 -> 2025-05-29 with gaps (05-21,22 missing).
This falls inside the 2025-01..2026-09 "gap". Only ~3 weeks. git_log.txt = commit hashes/dates.
