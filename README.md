# Plan-Profit-EZ (HRZZ research project)

Research code and database scripts for the project **Plan-Profit-EZ**, funded by the Croatian Science Foundation (HRZZ), project number **HRZZ-IP-2025-02-4220**, University of Zagreb, Faculty of Mechanical Engineering and Naval Architecture (FSB).

The project studies a smart energy system in a self-sufficient energy community. The laboratory system modelled so far: PV 1.88 kWp, battery 9.12 kWh usable, programmable DC load 2 kW, meteorological sensors.

Status: research prototype, first project year (results R3 database, R4 web application). Data are simulated or taken from public sources; they are **not** laboratory measurements yet.

## Repository structure

| Folder | Content |
|---|---|
| `RUN.bat` | Starts the application on Windows (double-click). See [Installation](#installation). |
| `app/backend/` | Flask backend. `db_setup.py` asks for the database connection and prepares the database on the first start, `db.py` reads inputs from PostgreSQL, `simulation.py` runs the annual energy balance, `app.py` serves the API and the built user interface. |
| `app/frontend/` | React + Vite user interface (Croatian and English). `dist/` is the built version served by Flask. |
| `datasets/` | Data of the 2 database tables (2025), one SQL file with INSERT statements per table, see [Data](#data). |
| `models/` | Mathematical and ML models. Empty for now; LSTM forecasting is planned for the second project year. The energy balance model used by the app is `app/backend/simulation.py`. |
| `scripts/database/` | `schema.sql` creates the 2 tables of database `plan_profit_ez` used by the web app; `check_database.sql` counts tables and rows. |
| `scripts/data_import/` | How the original source files were turned into database rows (provenance; the source files are not in this repository). |
| `results/` | Simulation results. Empty for now. |
| `docs/` | [`database.md`](docs/database.md): every table and the time conventions. |

## Installation

Windows. You need two programs, installed once:

1. **PostgreSQL** (https://www.postgresql.org/download/windows/, "Download the installer"). Keep the defaults; Stack Builder and pgAdmin are not needed. During the installation you choose a **password** for user `postgres`: remember it. Keep port **5432**.
2. **Python 3.12** (https://www.python.org/downloads/). On the first screen of the installer tick **"Add python.exe to PATH"**.

Then:

3. On GitHub click **Code**, **Download ZIP**, and unzip it (right click, Extract All).
4. In the unzipped folder double-click **`RUN.bat`**. If Windows shows "Windows protected your PC", click **More info**, **Run anyway**.
5. On the first start a black window prepares Python (about 1 minute) and asks for the database connection:

| Question | What to type |
|---|---|
| PostgreSQL server `[localhost]` | Enter |
| Port `[5432]` | Enter. Type another number only if the PostgreSQL installer offered one (for example 5433). |
| Database name `[plan_profit_ez]` | Enter: the app creates the database `plan_profit_ez` and loads the 2025 data. If you already made your own database for this app, type its **exact name**. |
| User name `[postgres]` | Enter |
| Password | the password **you chose when installing PostgreSQL** (visible while typing; Ctrl+V works) |

Values in [brackets] are the usual defaults; Enter accepts them. If the database or its tables do not exist yet, the app asks before creating them and loads `scripts/database/schema.sql` and the two files in `datasets/`. It never deletes or overwrites anything. If something is wrong (wrong password, no PostgreSQL server on that port, incomplete database) it says what and asks again. When everything works it saves the settings to `app/backend/.env` (stays on your computer, never uploaded) and opens the application in the browser at **http://127.0.0.1:5000**.

Next time: double-click `RUN.bat`; it starts without questions. To stop, close the black window. To change the database settings, delete `app/backend/.env` and start again.

### Database by hand (optional)

Instead of letting the app create it: in pgAdmin create a database, open Query Tool **on that database**, run `scripts/database/schema.sql`, then `datasets/pv_ninja_sibenik_2025_15min.sql` and `datasets/demand_final_sibenik_2025_15min.sql` (each: open file, F5; expected `INSERT 0 35040`), and check with `scripts/database/check_database.sql` (2 tables, 35,040 rows each). Then type that database name when the app asks.

### Development

Without `RUN.bat` (any OS): in `app/backend` create a virtual environment, `pip install -r requirements.txt`, run `python app.py` (same questions on the first start). API: http://127.0.0.1:5000/api/info.

The user interface source is in `app/frontend/src`. For live editing run `npm install` and `npm run dev` in `app/frontend` (Node.js 22 LTS) and open http://localhost:5173 while the backend runs. **After changing the frontend run `npm run build` and commit `app/frontend/dist`**, otherwise `RUN.bat` users get the old version.

The data import scripts in `scripts/data_import` need `pip install -r requirements.txt` from the repository root.

## Model

PV 1.88 kWp; battery 9.12 kWh usable, initial SOC 0 %; 7.68 kW charge/discharge; round-trip efficiency 95 % (one way √0.95); one DC load 2 kW; approximate MPPT limit 1.68 kW. Auxiliary AC supply is not part of the DC balance; additional losses and degradation are not modelled.

The balance runs continuously over the whole year 2025 (SOC is not reset when a date range is selected). Direct PV consumption has priority, surplus charges the battery, deficit is covered from the battery; what remains is curtailment or unserved demand. It simulates a fixed demand profile; it is not an optimisation. The result is kept in memory until Flask restarts and is not written to the database.

Annual results: PV 2754.748919 kWh, demand 2656.879320 kWh, charge 1957.391976 kWh, discharge 1859.522377 kWh, losses 97.869599 kWh, curtailment and unserved demand 0, final SOC 0 %. The demand profile FINAL was built so that annual demand equals PV generation minus battery losses, so 100 % coverage and zero curtailment follow from the profile, not from the system.

Time base of the app is fixed CET (UTC+1, no daylight saving time), 2025-01-01 00:00 to 2025-12-31 23:45, 35,040 intervals of 15 min. Powers are interval means in kW. `soc_pct` is usable SOC at the end of the interval; `irradiance_wm2` is total irradiation converted from kWh/m² per interval to W/m².

## Data

Folder `datasets/` holds one SQL file per table (named after the table) with the complete 2025 data as INSERT statements, exported from the database on 2026-11-30 without rounding. `ts` carries its UTC offset (for example `2025-07-01 12:00:00+02`). They are loaded automatically on the first start (see [Installation](#installation)) or by hand in pgAdmin.

| File / table | Content | Source | License |
|---|---|---|---|
| `pv_ninja_sibenik_2025_15min` | PV generation 1.88 kWp, irradiation, temperature, relative humidity, 15 min (interpolated from hourly data) | [Renewables.ninja](https://www.renewables.ninja/) (MERRA-2); [Open-Meteo](https://open-meteo.com/) | CC BY-NC 4.0 (Ninja), CC BY 4.0 (Open-Meteo) |
| `demand_final_sibenik_2025_15min` | Optimised demand profile FINAL, 15 min | project team | as this repository; optimisation method not documented yet |

- Renewables.ninja: non-commercial use only (CC BY-NC 4.0). Pfenninger, S. and Staffell, I. (2016), Long-term patterns of European PV output using 30 years of validated hourly reanalysis and satellite data, Energy 114, 1251-1265.
- Open-Meteo: CC BY 4.0, "Weather data by Open-Meteo.com".
- PV point 43.7134 N, 15.909 E, tilt 38°, azimuth 179°; humidity grid point 43.761 N, 15.906 E, 22 m.

## Acknowledgement

This work was supported by the Croatian Science Foundation under the project number HRZZ-IP-2025-02-4220. Any opinions, findings, and conclusions or recommendations expressed in this material are those of the author(s) and do not necessarily reflect the views of the Croatian Science Foundation.
