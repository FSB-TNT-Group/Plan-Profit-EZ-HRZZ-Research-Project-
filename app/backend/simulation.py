"""Annual energy balance of the laboratory DC system (fixed demand profile, no reoptimisation).

Same model and arithmetic as generate_data.py in v0.8; the only change is that the inputs
come from PostgreSQL (see db.py) instead of two CSV files. All energies are interval energies
at the DC boundary. The balance runs over the whole year in one pass because the battery state
of charge carries over from one interval to the next; date filtering happens afterwards.
"""
import math
from datetime import datetime, timedelta

DT = 0.25                 # h, 15-min interval
PV_KWP = 1.88
CAPACITY = 9.12           # kWh usable
P_CH_MAX = P_DIS_MAX = 7.68
P_DC_MAX = 2.0
P_MPPT_MAX = 1.68         # approximation at 48 V, 35 A
ETA = math.sqrt(0.95)     # one-way efficiency, round trip 95 %
TOL = 1e-8
INTERVALS = 35040         # 2025, 365 days x 96
FIELDS = ['timestamp', 'pv_kw', 'load_kw', 'charge_kw', 'discharge_kw', 'soc_pct', 'unserved_kw',
          'curtailed_kw', 'temperature_c', 'irradiance_wm2', 'relative_humidity_pct']


def simulate(inputs):
    """inputs: list of dicts ordered by time, keys timestamp (ISO text, fixed UTC+1), pv_generation_kwh,
    irradiation_total_kwh_m2, temperature_c, relative_humidity_pct, load_kwh, load_kw.
    Returns (rows in the API schema, annual totals in kWh, final SOC in %)."""
    if len(inputs) != INTERVALS:
        raise ValueError(f'Expected {INTERVALS} intervals of 2025, got {len(inputs)}')
    rows = []
    b = 0.0
    totals = dict(pv=0., load=0., charge=0., discharge=0., unmet=0., curtailment=0., clipping=0., losses=0.)
    for i, r in enumerate(inputs):
        ts = datetime(2025, 1, 1) + timedelta(minutes=15 * i)
        if r['timestamp'] != ts.isoformat():
            raise ValueError(f'Timestamp mismatch at {i}: {r["timestamp"]}')
        g = r['pv_generation_kwh']
        x = r['load_kwh']
        x_kw = r['load_kw']
        temp = r['temperature_c']
        irrad = r['irradiation_total_kwh_m2'] * 1000 / DT
        humidity = r['relative_humidity_pct']
        if not math.isfinite(humidity) or not 0 <= humidity <= 100:
            raise ValueError(f'Invalid relative humidity at {ts}')
        if not all(map(math.isfinite, [g, x, x_kw, temp, irrad])) or min(g, x, x_kw, irrad) < 0 \
                or abs(x - x_kw * DT) > TOL or x_kw > P_DC_MAX + TOL:
            raise ValueError(f'Invalid input at {ts}')
        available = min(g, P_MPPT_MAX * DT)
        clip = g - available
        direct = min(available, x)
        ch = min(available - direct, P_CH_MAX * DT, max(0., CAPACITY - b) / ETA)
        dis = min(x - direct, P_DIS_MAX * DT, max(0., b) * ETA)
        new_b = b + ETA * ch - dis / ETA
        unmet = max(0., x - direct - dis)
        curt = max(0., available - direct - ch)
        losses = ch * (1 - ETA) + dis * (1 / ETA - 1)
        residual = g + b - (x - unmet + curt + clip + losses + new_b)
        if abs(residual) > TOL or not -TOL <= new_b <= CAPACITY + TOL or (ch > TOL and dis > TOL):
            raise ValueError(f'Balance or battery bounds violated at {ts}')
        b = min(CAPACITY, max(0., new_b))
        # PV column is the raw potential; curtailed includes any MPPT clipping (zero in the 2025 data).
        rows.append(dict(zip(FIELDS, [ts.isoformat(), g / DT, x / DT, ch / DT, dis / DT, b / CAPACITY * 100,
                                      0. if unmet < TOL else unmet / DT,
                                      0. if curt + clip < TOL else (curt + clip) / DT,
                                      temp, irrad, humidity])))
        for k, v in zip(totals, [g, x, ch, dis, unmet, curt, clip, losses]):
            totals[k] += v
    return rows, totals, b / CAPACITY * 100
