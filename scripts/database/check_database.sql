-- =====================================================================
-- Check that database plan_profit_ez is complete (4 tables, 2 views, row counts).
-- Before the data is loaded all row counts are 0.
-- How to run: pgAdmin, Query Tool open on the database to check,
-- do NOT select anything, press F5. Can be run as many times as you like.
--
-- Expected (Data Output), 8 rows:
--   all tables (should be 4)        |     4
--   all views (should be 2)         |     2
--   demand_final_sibenik_2025_15min | 35040
--   nko_profil_2025                 | 35040
--   nko_profil_2025_15min_kwh       | 35040
--   nko_profil_2025_1h_kwh          |  8760
--   pv_ninja_sibenik_2025_15min     | 35040
--   pv_ninja_sibenik_2025_1h        |  8760
-- =====================================================================
SELECT 'all tables (should be 4)' AS object_name, count(*) AS rows FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
UNION ALL SELECT 'all views (should be 2)', count(*) FROM information_schema.views WHERE table_schema = 'public'
UNION ALL SELECT 'demand_final_sibenik_2025_15min', count(*) FROM demand_final_sibenik_2025_15min
UNION ALL SELECT 'nko_profil_2025', count(*) FROM nko_profil_2025
UNION ALL SELECT 'nko_profil_2025_15min_kwh', count(*) FROM nko_profil_2025_15min_kwh
UNION ALL SELECT 'nko_profil_2025_1h_kwh', count(*) FROM nko_profil_2025_1h_kwh
UNION ALL SELECT 'pv_ninja_sibenik_2025_15min', count(*) FROM pv_ninja_sibenik_2025_15min
UNION ALL SELECT 'pv_ninja_sibenik_2025_1h', count(*) FROM pv_ninja_sibenik_2025_1h
ORDER BY 1;
