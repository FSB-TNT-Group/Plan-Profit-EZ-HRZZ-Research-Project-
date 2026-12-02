from pathlib import Path
from flask import Flask, jsonify, request, send_from_directory
from flask_cors import CORS
from threading import Lock
import db
from simulation import simulate, PV_KWP, CAPACITY

# Built frontend (npm run build). Served by Flask, so users need neither Node.js nor a second terminal.
DIST = Path(__file__).resolve().parent.parent / 'frontend' / 'dist'
URL = 'http://127.0.0.1:5000'

app = Flask(__name__, static_folder=None)
# CORS only for development with the Vite dev server (npm run dev on port 5173).
CORS(app, resources={r'/api/*': {'origins': ['http://localhost:5173', 'http://127.0.0.1:5173']}})

_cache = {}
_lock = Lock()


def read_measurements():
    """Reads PV, weather and demand from PostgreSQL once, runs the annual balance once,
    keeps the result in memory until Flask is restarted. Response schema is the same as v0.8."""
    with _lock:
        if 'rows' not in _cache:
            rows, totals, final_soc = simulate(db.load_inputs())
            _cache['rows'] = rows
            print('Loaded from PostgreSQL:', len(rows), 'intervals')
            for k, v in totals.items():
                print(f'  {k}: {v:.6f} kWh')
            print(f'  final SOC: {final_soc:.6f} %')
        return _cache['rows']


def _db_error(e):
    print('DATABASE ERROR:', repr(e))
    return jsonify(error='database_unavailable', detail=str(e)), 503


@app.get('/api/measurements')
def measurements():
    try:
        rows = read_measurements()
    except Exception as e:
        return _db_error(e)
    start = request.args.get('start', ''); end = request.args.get('end', '9999-12-31')
    return jsonify([r for r in rows if start <= r['timestamp'][:10] <= end])


@app.get('/api/info')
def info():
    try:
        rows = read_measurements()
    except Exception as e:
        return _db_error(e)
    return jsonify(source='postgresql', pv_table=db.PV_TABLE, demand_table=db.DEMAND_TABLE, interval_minutes=15,
                   pv_capacity_kwp=PV_KWP, battery_usable_kwh=CAPACITY,
                   first_date=rows[0]['timestamp'][:10], last_date=rows[-1]['timestamp'][:10])


@app.get('/')
@app.get('/<path:path>')
def frontend(path=''):
    if path.startswith('api/'):
        return jsonify(error='not_found'), 404
    if not (DIST / 'index.html').is_file():
        return ('Frontend build not found (app/frontend/dist). Run "npm install" and "npm run build" '
                'in app/frontend, or use "npm run dev" for development.'), 404
    if path and (DIST / path).is_file():
        return send_from_directory(DIST, path)
    return send_from_directory(DIST, 'index.html')


if __name__ == '__main__':
    import sys
    import db_setup
    db_setup.ensure_connection(force_setup='--setup' in sys.argv)
    read_measurements()
    print()
    print(f'Plan-Profit-EZ is running: {URL}  (close this window or press Ctrl+C to stop)')
    print()
    if '--open-browser' in sys.argv:
        import threading, webbrowser
        threading.Timer(1.5, webbrowser.open, [URL]).start()
    app.run(port=5000, debug=False)
