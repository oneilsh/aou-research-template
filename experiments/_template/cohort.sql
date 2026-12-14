-- Stub cohort query: replace with your own. Runs on both DuckDB (local Eunomia)
-- and BigQuery (AoU CDR) via pick_connection(). Keep the output aggregate where
-- you can; if you must return per-person rows, never print them.
SELECT COUNT(*) AS n_persons
FROM person
