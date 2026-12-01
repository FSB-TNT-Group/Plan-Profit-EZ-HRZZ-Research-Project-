-- =====================================================================
-- Check that database plan_profit_ez is complete (2 tables, row counts).
-- Before the data is loaded the row counts are 0.
-- How to run: pgAdmin, Query Tool open on the database to check,
-- do NOT select anything, press F5. Can be run as many times as you like.
--
-- Expected (Data Output), 3 rows:
--   all tables (should be 2)        |     2
--   demand_final_sibenik_2025_15min | 35040
--   pv_ninja_sibenik_2025_15min     | 35040
-- =====================================================================
SELECT 'all tables (should be 2)' AS object_name, count(*) AS rows FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
UNION ALL SELECT 'demand_final_sibenik_2025_15min', count(*) FROM demand_final_sibenik_2025_15min
UNION ALL SELECT 'pv_ninja_sibenik_2025_15min', count(*) FROM pv_ninja_sibenik_2025_15min
ORDER BY 1;
