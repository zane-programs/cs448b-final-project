-- grain: month x hall x source
-- shape: rows
-- scope: every service in the unified table; the default scope (in_default_scope) is not applied
-- col month derived Calendar month, YYYY-MM
-- col hall observed Canonical hall name
-- col source derived The source these services' menus were taken from (one source per service)
-- col n_services derived Services (date x meal) of the hall in the month taken from this source
-- col n_offerings derived Dishes listed in those services
-- col n_dates derived Dates with at least one of those services
--
-- A starter table: it exists so that the delivery contract is exercised end to end, and shows
-- where the data comes from month by month. It is not a design proposal.
SELECT strftime(date, '%Y-%m') AS month,
       hall,
       source,
       count(*) AS n_services,
       sum(n_offerings) AS n_offerings,
       count(DISTINCT date) AS n_dates
FROM services
GROUP BY month, hall, source
ORDER BY month, hall_order(hall), source
