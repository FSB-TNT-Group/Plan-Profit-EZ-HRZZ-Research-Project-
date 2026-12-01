-- =====================================================================
-- Plan-Profit-EZ database (PostgreSQL), schema only: the 2 tables used by the web app
-- Same definitions as in database plan_profit_ez on 2026-11-30.
--
-- Creates empty tables. Data: datasets/*.sql (see README.md, Installation).
-- Tested on PostgreSQL 16 and 18.
--
-- How to run (pgAdmin): create an empty database plan_profit_ez,
-- open Query Tool on it, open this file, do NOT select anything, press F5 once.
-- Or from a terminal:  psql -U postgres -d plan_profit_ez -f schema.sql
-- Expected: the last message is COMMENT, no errors.
-- Check afterwards with check_database.sql (row counts are 0 until data is loaded).
--
-- Time convention: ts is timestamptz, start of the interval.
-- Tables are documented in docs/database.md.
-- =====================================================================

SET client_encoding = 'UTF8';   -- file is UTF-8; needed for psql on Windows

BEGIN;

-- ---------------------------------------------------------------------
-- PV generation and weather, Sibenik 2025 (Renewables.ninja + Open-Meteo)
-- ---------------------------------------------------------------------
CREATE TABLE pv_ninja_sibenik_2025_15min (
    ts                         timestamptz      PRIMARY KEY,
    pv_generation_kwh          double precision NOT NULL,
    irradiation_direct_kwh_m2  double precision NOT NULL,
    irradiation_diffuse_kwh_m2 double precision NOT NULL,
    irradiation_total_kwh_m2   double precision GENERATED ALWAYS AS
        (round((irradiation_direct_kwh_m2 + irradiation_diffuse_kwh_m2)::numeric, 6)::double precision) STORED,
    temperature_c              double precision NOT NULL,
    relative_humidity_pct      double precision NOT NULL
);

COMMENT ON TABLE pv_ninja_sibenik_2025_15min IS 'Sibenik. Renewables.ninja PV 2025, 15 min, interpolated from pv_ninja_sibenik_2025_1h (linear between hour centres, quarters scaled so 4 x 15 min = 1 h value; temperature: mean of 4 x 15 min = 1 h value; humidity: linear between full hours). 43.7134 N, 15.909 E, 1.88 kW, tilt 38, azimuth 179, system loss 0.1. License CC BY-NC 4.0 (Ninja), CC BY 4.0 (Open-Meteo).';
COMMENT ON COLUMN pv_ninja_sibenik_2025_15min.ts IS 'Start of the 15-min interval (Europe/Zagreb, includes DST change)';
COMMENT ON COLUMN pv_ninja_sibenik_2025_15min.pv_generation_kwh IS 'Generation of the 1.88 kW PV system in the 15 min, kWh (interpolated)';
COMMENT ON COLUMN pv_ninja_sibenik_2025_15min.irradiation_direct_kwh_m2 IS 'Direct irradiation on the panel plane in the 15 min, kWh/m² (interpolated)';
COMMENT ON COLUMN pv_ninja_sibenik_2025_15min.irradiation_diffuse_kwh_m2 IS 'Diffuse irradiation on the panel plane in the 15 min, kWh/m² (interpolated)';
COMMENT ON COLUMN pv_ninja_sibenik_2025_15min.irradiation_total_kwh_m2 IS 'Direct + diffuse, kWh/m²; computed by the database, not inserted';
COMMENT ON COLUMN pv_ninja_sibenik_2025_15min.temperature_c IS 'Air temperature, °C (interpolated)';
COMMENT ON COLUMN pv_ninja_sibenik_2025_15min.relative_humidity_pct IS 'Relative humidity at 2 m at ts, %. Linear interpolation between full hours of pv_ninja_sibenik_2025_1h. Open-Meteo, CC BY 4.0.';

-- ---------------------------------------------------------------------
-- Demand profile FINAL, Sibenik 2025, 15 min (project assistant)
-- ---------------------------------------------------------------------
CREATE TABLE demand_final_sibenik_2025_15min (
    ts       timestamptz      PRIMARY KEY,
    load_kwh double precision NOT NULL CHECK (load_kwh >= 0),
    load_kw  double precision GENERATED ALWAYS AS (load_kwh * 4) STORED
);

COMMENT ON TABLE demand_final_sibenik_2025_15min IS 'Sibenik. Optimised demand profile 2025, 15 min (file FINAL.csv from the project assistant, delivered with web app Plan-Profit-EZ v0.8). Optimised version of the earlier 2025 15-min demand profile; the optimisation method is not documented here. Built for the laboratory system: PV 1.88 kWp (pv_ninja_sibenik_2025_15min), battery 9.12 kWh usable, DC load 2 kW. Annual sum 2656.879320 kWh = PV generation 2754.748919 kWh minus battery losses 97.869599 kWh, so the profile uses all PV energy by construction. Valid only together with pv_ninja_sibenik_2025_15min.';
COMMENT ON COLUMN demand_final_sibenik_2025_15min.ts IS 'Start of the 15-min interval. Source times are fixed UTC+1 (CET, no DST); stored as timestamptz, same instants as pv_ninja_sibenik_2025_15min.ts';
COMMENT ON COLUMN demand_final_sibenik_2025_15min.load_kwh IS 'Demand in the 15 min, kWh (FINAL.csv load_kwh, no rounding)';
COMMENT ON COLUMN demand_final_sibenik_2025_15min.load_kw IS 'Mean power in the 15 min, kW = load_kwh * 4; computed by the database, not inserted (equals FINAL.csv load_kw exactly)';

COMMIT;
