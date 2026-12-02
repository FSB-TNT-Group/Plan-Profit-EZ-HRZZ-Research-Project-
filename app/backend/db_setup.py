"""Database connection and first-time database setup, done in the terminal (no pgAdmin, no manual .env).

app.py calls ensure_connection() before it starts:
- backend/.env exists and the database is complete: the app starts without questions;
- otherwise the user is asked for server, port, database name, user name and password;
  a missing database, missing tables or empty tables can be created and filled from this
  repository (scripts/database/schema.sql and datasets/*.sql), always after asking first;
  nothing is ever deleted or overwritten;
- the settings are saved to backend/.env only when everything works.

To change the settings later delete backend/.env, or run:  .\\.venv\\Scripts\\python.exe app.py --setup
"""
import os
import sys
from pathlib import Path

import psycopg
from psycopg import sql

import db

ENV_PATH = Path(__file__).resolve().parent / '.env'
REPO_ROOT = Path(__file__).resolve().parents[2]
SCHEMA_FILE = REPO_ROOT / 'scripts' / 'database' / 'schema.sql'
DATA_FILES = {t: REPO_ROOT / 'datasets' / f'{t}.sql' for t in (db.PV_TABLE, db.DEMAND_TABLE)}
EXPECTED_ROWS = 35040
DEFAULT_DB = 'plan_profit_ez'

# (variable, question, default)
FIELDS = [
    ('PGHOST', 'PostgreSQL server', 'localhost'),
    ('PGPORT', 'Port', '5432'),
    ('PGDATABASE', 'Database name', DEFAULT_DB),
    ('PGUSER', 'User name', 'postgres'),
]


def _current_settings():
    cfg = {name: os.environ.get(name, default) for name, _, default in FIELDS}
    cfg['PGPASSWORD'] = os.environ.get('PGPASSWORD', '')
    return cfg


def _describe(cfg):
    return f"user {cfg['PGUSER']}, database {cfg['PGDATABASE']}, server {cfg['PGHOST']}:{cfg['PGPORT']}"


def _connect(cfg, dbname=None, autocommit=False):
    return psycopg.connect(host=cfg['PGHOST'], port=cfg['PGPORT'], dbname=dbname or cfg['PGDATABASE'],
                           user=cfg['PGUSER'], password=cfg['PGPASSWORD'], connect_timeout=5,
                           autocommit=autocommit)


def _connection_problem(e, cfg):
    """Returns (kind, message) for a failed connection."""
    text = str(e)
    if 'password authentication failed' in text:
        pw = cfg['PGPASSWORD']
        hidden = [c for c in pw if ord(c) < 32]
        note = f"The password that arrived has {len(pw)} characters"
        if hidden:
            note += " and contains invisible control characters"
        if pw != pw.strip():
            note += " and starts or ends with a space"
        return 'auth', f"Wrong user name or password ({_describe(cfg)}).\n  {note}."
    if 'no password supplied' in text:
        return 'error', "The password is empty. Type the password you chose when installing PostgreSQL."
    if 'database' in text and 'does not exist' in text:
        return 'nodb', f"Database \"{cfg['PGDATABASE']}\" does not exist on this server."
    if 'role' in text and 'does not exist' in text:
        return 'error', f"User \"{cfg['PGUSER']}\" does not exist on this server."
    if 'Connection refused' in text or 'could not connect' in text or 'timeout' in text.lower() \
            or 'could not translate host name' in text:
        return 'error', (f"No PostgreSQL server answers at {cfg['PGHOST']}:{cfg['PGPORT']}. Check that "
                         "PostgreSQL is installed and running (Windows: services.msc, postgresql-x64-..., "
                         "Running) and the port chosen during installation.")
    return 'error', f"Cannot connect: {text.strip()}"


def inspect(cfg):
    """Returns (state, message). state: ok, nodb, empty, nodata, mismatch, error."""
    try:
        conn = _connect(cfg)
    except psycopg.OperationalError as e:
        return _connection_problem(e, cfg)
    with conn:
        found = {}
        for table in DATA_FILES:
            exists = conn.execute('SELECT to_regclass(%s) IS NOT NULL', (table,)).fetchone()[0]
            found[table] = conn.execute(f'SELECT count(*) FROM {table}').fetchone()[0] if exists else None
    name = cfg['PGDATABASE']
    if all(n == EXPECTED_ROWS for n in found.values()):
        return 'ok', None
    if all(n is None for n in found.values()):
        return 'empty', f"Database \"{name}\" exists but has no Plan-Profit-EZ tables."
    if all(n == 0 for n in found.values()):
        return 'nodata', f"Database \"{name}\" has the Plan-Profit-EZ tables, but they are empty."
    detail = ', '.join(f"{t}: {'missing' if n is None else f'{n} rows'}" for t, n in found.items())
    return 'mismatch', (f"Database \"{name}\" is incomplete ({detail}; expected {EXPECTED_ROWS} rows each). "
                        "It is not changed automatically. Use another database name, or fix it in pgAdmin.")


def _yes(question):
    return input(f'  {question} [Y/n]: ').strip().lower() in ('', 'y', 'yes', 'd', 'da')


def _run_file(conn, path):
    conn.execute(path.read_text(encoding='utf-8'))


def build(cfg, state):
    """Creates what is missing for state nodb / empty / nodata. Returns None or an error message."""
    name = cfg['PGDATABASE']
    try:
        if state == 'nodb':
            print(f'  Creating database "{name}"...')
            with _connect(cfg, dbname='postgres', autocommit=True) as conn:
                conn.execute(sql.SQL('CREATE DATABASE {}').format(sql.Identifier(name)))
        with _connect(cfg, autocommit=True) as conn:
            if state in ('nodb', 'empty'):
                print('  Creating tables (scripts/database/schema.sql)...')
                _run_file(conn, SCHEMA_FILE)
            for table, path in DATA_FILES.items():
                print(f'  Loading {table} (datasets/{path.name})...')
                _run_file(conn, path)
    except (psycopg.Error, OSError) as e:
        return f"Could not prepare database \"{name}\": {str(e).strip()}"
    return None


def _quote(value):
    return '"' + value.replace('\\', '\\\\').replace('"', '\\"') + '"'


def _save(cfg):
    lines = ['# Database connection for the backend. Written by app.py; stays on this computer (.gitignore).',
             '# To change it delete this file and start the app again.']
    lines += [f'{n}={_quote(cfg[n])}' for n in ('PGHOST', 'PGPORT', 'PGDATABASE', 'PGUSER', 'PGPASSWORD')]
    ENV_PATH.write_text('\n'.join(lines) + '\n', encoding='utf-8')


def _ask(cfg):
    print()
    print('Database connection settings.')
    print('IMPORTANT: Values in [brackets] are the usual defaults. Press ENTER to accept them.')
    print('If you changed any of these settings when installing PostgreSQL, type your own value instead.')
    print()
    new = {}
    for name, question, _ in FIELDS:
        answer = input(f'  {question} [{cfg[name]}]: ').strip()
        new[name] = answer or cfg[name]
    new['PGPASSWORD'] = input(
        f"  Password for user {new['PGUSER']} (the password YOU chose when installing PostgreSQL): ")
    return new


OFFER = {
    'nodb': 'Create it and load the 2025 data from this repository?',
    'empty': 'Create the tables and load the 2025 data from this repository?',
    'nodata': 'Load the 2025 data from this repository into these tables?',
}


def _settle(cfg, state, problem):
    """Tries to reach state ok with cfg, asking before any change. Returns True when ok."""
    if state == 'ok':
        return True
    print('  ' + problem)
    if state not in OFFER:
        return False
    if not _yes(OFFER[state]):
        print('  Nothing changed.')
        return False
    error = build(cfg, state)
    if error:
        print('  ' + error)
        return False
    state, problem = inspect(cfg)
    if state != 'ok':
        print('  ' + problem)
        return False
    print(f'  Done: {EXPECTED_ROWS} + {EXPECTED_ROWS} rows loaded.')
    return True


def ensure_connection(force_setup=False):
    cfg = _current_settings()
    try:
        if ENV_PATH.exists() and not force_setup:
            state, problem = inspect(cfg)
            if state == 'ok':
                print(f'Database OK: {_describe(cfg)}.')
                return
            print('The saved database settings (backend/.env) do not work:')
            if state in OFFER and sys.stdin.isatty() and _settle(cfg, state, problem):
                print(f'Database OK: {_describe(cfg)}.')
                return
            if state not in OFFER:
                print('  ' + problem)
        elif not ENV_PATH.exists():
            print('No database settings yet (first start).')

        if not sys.stdin.isatty():
            sys.exit('Start the app in a terminal window to enter the database settings.')

        for _ in range(5):
            cfg = _ask(cfg)
            state, problem = inspect(cfg)
            if _settle(cfg, state, problem):
                _save(cfg)
                os.environ.update(cfg)
                print(f'Database OK: {_describe(cfg)}. Settings saved to backend/.env.')
                print()
                return
            print('  Try again.')
        sys.exit('Database settings not saved. Start the app again when the database is ready.')
    except (KeyboardInterrupt, EOFError):
        sys.exit('\nStopped. Database settings not changed.')
