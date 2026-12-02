"""Reads the simulation inputs from the PostgreSQL database plan_profit_ez.

Connection settings come from backend/.env, which app.py writes after asking in the terminal
(see db_setup.py): PGHOST, PGPORT, PGDATABASE, PGUSER, PGPASSWORD. psycopg reads these PG* variables itself.
"""
from pathlib import Path
import psycopg
from dotenv import load_dotenv

# override=True: values in .env win over PG* variables that may already be set in Windows.
load_dotenv(Path(__file__).resolve().parent / '.env', override=True)

PV_TABLE = 'pv_ninja_sibenik_2025_15min'
DEMAND_TABLE = 'demand_final_sibenik_2025_15min'

# ts is converted explicitly to fixed UTC+1 (CET, no DST), the time base of FINAL.csv and of the web app.
# INTERVAL '+01:00' means UTC+1. Do not write 'UTC+1' here: PostgreSQL reads POSIX zone names with the
# sign reversed. Without the conversion the session time zone (Europe/Zagreb) would shift summer by 1 h.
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
    """One query, whole year 2025, 35040 rows ordered by time."""
    with psycopg.connect(connect_timeout=5) as conn, conn.cursor() as cur:
        cur.execute(QUERY)
        cols = [c.name for c in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]
