# Plan-Profit-EZ (HRZZ research project)

Research code and database scripts for the project **Plan-Profit-EZ**, funded by the Croatian Science Foundation (HRZZ), project number **HRZZ-IP-2025-02-4220**, University of Zagreb, Faculty of Mechanical Engineering and Naval Architecture (FSB).

The project studies a smart energy system in a self-sufficient energy community. The laboratory system modelled so far: PV 1.88 kWp, battery 9.12 kWh usable, programmable DC load 2 kW, meteorological sensors.

Status: research prototype, first project year (results R3 database, R4 web application). Data are simulated or taken from public sources; they are **not** laboratory measurements yet.

## Repository structure

| Folder | Content |
|---|---|
| `app/backend/` | Flask API. `db.py` reads inputs from PostgreSQL, `simulation.py` runs the annual energy balance, `app.py` serves the API. |
| `app/frontend/` | React + Vite user interface (Croatian and English). |
| `datasets/` | Data of the 2 database tables (2025), one SQL file with INSERT statements per table, see [Data](#data). |
| `models/` | Mathematical and ML models. Empty for now; LSTM forecasting is planned for the second project year. The energy balance model used by the app is `app/backend/simulation.py`. |
| `scripts/database/` | `schema.sql` creates the 2 tables of database `plan_profit_ez` used by the web app; `check_database.sql` counts tables and rows. |
| `scripts/data_import/` | How the original source files were turned into database rows (provenance; the source files are not in this repository). |
| `results/` | Simulation results. Empty for now. |
| `docs/` | [`database.md`](docs/database.md): every table, view and the time conventions. |

## Installation

Requirements: PostgreSQL (tested with 16 and 18), Python 3.10+, Node.js 22 LTS. Commands below are for Windows PowerShell; on Linux or macOS use `python3` and `source .venv/bin/activate`.

### 1. Database

1. In pgAdmin create an empty database `plan_profit_ez` (right click Databases, Create, Database).
2. Open Query Tool on it, open `scripts/database/schema.sql`, do not select anything, press F5. Expected: no errors, last message `COMMIT`.
3. In the same way run the two data files from `datasets/`, one at a time, each with F5 once: `pv_ninja_sibenik_2025_15min.sql` and `demand_final_sibenik_2025_15min.sql`. Expected: `INSERT 0 35040` for each. A file run twice by mistake gives `INSERT 0 0`; nothing is duplicated.
4. Run `scripts/database/check_database.sql`: 2 tables, 35,040 rows each.

Without pgAdmin the same files run with psql, for example `psql -U postgres -d plan_profit_ez -f datasets/pv_ninja_sibenik_2025_15min.sql`.

### 2. Database connection (once)

```powershell
cd app\backend
copy .env.example .env
notepad .env
```

Write the password of user `postgres` after `PGPASSWORD=`. `.env` stays on your computer; it is listed in `.gitignore` and must never be committed.

### 3. Backend (terminal 1)

```powershell
cd app\backend
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe app.py
```

Next time only the last line is needed. On the first request Flask prints `Loaded from PostgreSQL: 35040 intervals` and the annual totals. API: http://127.0.0.1:5000/api/info and, for example, http://127.0.0.1:5000/api/measurements?start=2025-01-01&end=2025-01-07. If the database is not reachable the API returns 503 and Flask prints `DATABASE ERROR: ...`.

### 4. Frontend (terminal 2)

```powershell
cd app\frontend
npm install
npm run dev
```

Open http://localhost:5173. Both terminals must stay open.

The data import scripts need extra packages: `pip install -r requirements.txt` from the repository root.

## Model

PV 1.88 kWp; battery 9.12 kWh usable, initial SOC 0 %; 7.68 kW charge/discharge; round-trip efficiency 95 % (one way √0.95); one DC load 2 kW; approximate MPPT limit 1.68 kW. Auxiliary AC supply is not part of the DC balance; additional losses and degradation are not modelled.

The balance runs continuously over the whole year 2025 (SOC is not reset when a date range is selected). Direct PV consumption has priority, surplus charges the battery, deficit is covered from the battery; what remains is curtailment or unserved demand. It simulates a fixed demand profile; it is not an optimisation. The result is kept in memory until Flask restarts and is not written to the database.

Annual results: PV 2754.748919 kWh, demand 2656.879320 kWh, charge 1957.391976 kWh, discharge 1859.522377 kWh, losses 97.869599 kWh, curtailment and unserved demand 0, final SOC 0 %. The demand profile FINAL was built so that annual demand equals PV generation minus battery losses, so 100 % coverage and zero curtailment follow from the profile, not from the system.

Time base of the app is fixed CET (UTC+1, no daylight saving time), 2025-01-01 00:00 to 2025-12-31 23:45, 35,040 intervals of 15 min. Powers are interval means in kW. `soc_pct` is usable SOC at the end of the interval; `irradiance_wm2` is total irradiation converted from kWh/m² per interval to W/m².

## Data

Folder `datasets/` holds one SQL file per table (named after the table) with the complete 2025 data as INSERT statements, exported from the database on 2026-11-30 without rounding. `ts` carries its UTC offset (for example `2025-07-01 12:00:00+02`). Loading is described in [Installation](#1-database).

| File / table | Content | Source | License |
|---|---|---|---|
| `pv_ninja_sibenik_2025_15min` | PV generation 1.88 kWp, irradiation, temperature, relative humidity, 15 min (interpolated from hourly data) | [Renewables.ninja](https://www.renewables.ninja/) (MERRA-2); [Open-Meteo](https://open-meteo.com/) | CC BY-NC 4.0 (Ninja), CC BY 4.0 (Open-Meteo) |
| `demand_final_sibenik_2025_15min` | Optimised demand profile FINAL, 15 min | project team | as this repository; optimisation method not documented yet |

- Renewables.ninja: non-commercial use only (CC BY-NC 4.0). Pfenninger, S. and Staffell, I. (2016), Long-term patterns of European PV output using 30 years of validated hourly reanalysis and satellite data, Energy 114, 1251-1265.
- Open-Meteo: CC BY 4.0, "Weather data by Open-Meteo.com".
- PV point 43.7134 N, 15.909 E, tilt 38°, azimuth 179°; humidity grid point 43.761 N, 15.906 E, 22 m.

## License

No license has been chosen yet. Until a `LICENSE` file is added, the code is published for viewing only and all rights remain with the authors. Data keep the licenses of their sources (see [Data](#data)).

## Acknowledgement

This work was supported by the Croatian Science Foundation under the project number HRZZ-IP-2025-02-4220. Any opinions, findings, and conclusions or recommendations expressed in this material are those of the author(s) and do not necessarily reflect the views of the Croatian Science Foundation.
