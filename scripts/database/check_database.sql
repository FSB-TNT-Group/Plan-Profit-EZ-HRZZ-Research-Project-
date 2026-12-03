SELECT 'all tables (should be 2)' AS object_name, count(*) AS rows FROM information_schema.tables WHERE table_schema = 'public' AND table_type = 'BASE TABLE'
UNION ALL SELECT 'demand_final_sibenik_2025_15min', count(*) FROM demand_final_sibenik_2025_15min
UNION ALL SELECT 'pv_ninja_sibenik_2025_15min', count(*) FROM pv_ninja_sibenik_2025_15min
ORDER BY 1;
