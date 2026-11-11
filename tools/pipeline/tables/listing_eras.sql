-- grain: listing era (one row per row of pipeline/reference/listing_eras.csv)
-- shape: rows
-- col era annotated Era id, E0 to E3, as on services.listing_era
-- col start annotated First date of the era, YYYY-MM-DD; null for E0, which starts with the data
-- col end annotated Last date of the era, YYYY-MM-DD; null for the current era
-- col change annotated What the official menu site started listing on the era's first date
-- col date_evidence annotated Where the era's first date comes from
--
-- A starter table. The official site began listing generic station items on these dates, which
-- moves menu length and every per-menu share, so a chart over time may want to mark them.
SELECT era,
       strftime(start, '%Y-%m-%d') AS start,
       strftime("end", '%Y-%m-%d') AS "end",
       change,
       -- named apart from diet_dishes.evidence, a derived column: one name, one provenance class
       evidence AS date_evidence
FROM ref_listing_eras
ORDER BY era
