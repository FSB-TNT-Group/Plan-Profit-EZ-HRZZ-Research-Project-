from pathlib import Path
import psycopg
from dotenv import load_dotenv

# override=True: .env wins over PG* variables already set in Windows.
load_dotenv(Path(__file__).resolve().parent / '.env', override=True)

PV_TABLE = 'pv_ninja_sibenik_2025_15min'
DEMAND_TABLE = 'demand_final_sibenik_2025_15min'

# INTERVAL '+01:00' = UTC+1. Do not use 'UTC+1': PostgreSQL reverses the sign of POSIX zone names.
QUERY = f"""
SELECT to_char(p.ts AT TIME ZONE INTERVAL '+01:00', 'YYYY-MM-DD"T"HH24:MI:SS') AS timestamp,
       p.pv_generation_kwh,
       p.irradiation_total_kwh_m2,
       p.temperature_c,
       p.relative_humidity_pct,
       d.load_kwh,
       d.load_kw
FROM {PV_TABLE} p
JOIN {DEMAND_TABLE} d ON d.ts = p.ts
ORDER BY p.ts
"""


def load_inputs():
    with psycopg.connect(connect_timeout=5) as conn, conn.cursor() as cur:
        cur.execute(QUERY)
        cols = [c.name for c in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
