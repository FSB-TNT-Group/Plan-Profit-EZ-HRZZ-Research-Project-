"""
Uvoz HEP ODS normiranih krivulja opterecenja (NKO_KSK2025.xlsx) u PostgreSQL.

Upisuje u tablicu nko_profil_2025:
  ts               pocetak 15-min intervala (timestamptz, iz Europe/Zagreb)
  kucanstvo_w      stupac H: NK0 za kucanstva - K0 pomnozen s faktorom dinamiziranja [W]
  poduzetnistvo_w  stupac F: NKO za poduzetnistvo - P0 [W]

Excel se samo cita, nista se u njemu ne mijenja.

Potrebno (jednom):  pip install openpyxl "psycopg[binary]" tzdata

Pokretanje (iz mape u kojoj su skripta i Excel):
  python uvoz_nko.py
  python uvoz_nko.py --zamijeni      (ako tablica vec ima podatke i zelis ih prepisati)
"""

import argparse
import datetime as dt
import getpass
import os
import sys
import tempfile

try:
    import openpyxl
    import psycopg
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError as e:
    sys.exit(f"Nedostaje paket ({e.name}). Pokreni:  pip install openpyxl \"psycopg[binary]\" tzdata")

MJESECI = ["siječanj", "veljača", "ožujak", "travanj", "svibanj", "lipanj",
           "srpanj", "kolovoz", "rujan", "listopad", "studeni", "prosinac"]
STUPAC_DATUM, STUPAC_VRIJEME, STUPAC_P0, STUPAC_K0_DIN = 1, 2, 5, 7   # B, C, F, H (od 0)
OCEKIVANO_REDOVA = 365 * 96
KORAK = dt.timedelta(minutes=15)


def ucitaj_excel(putanja):
    try:
        tz = ZoneInfo("Europe/Zagreb")
    except ZoneInfoNotFoundError:
        sys.exit("Nema podataka o vremenskim zonama. Pokreni:  pip install tzdata")

    wb = openpyxl.load_workbook(putanja, data_only=True, read_only=True)
    redovi, vidjeno = [], set()

    for ime in MJESECI:
        ws = wb[ime]
        for r in ws.iter_rows(min_row=3, values_only=True):
            if r[STUPAC_P0] is None:
                continue
            datum, vrijeme = r[STUPAC_DATUM], r[STUPAC_VRIJEME]
            if isinstance(vrijeme, dt.datetime):        # dio celija je spremljen kao 1900-01-01 hh:mm
                vrijeme = vrijeme.time()
            lokalno = dt.datetime.combine(datum.date(), vrijeme)

            # 26.10.: 02:00-02:45 se pojavljuje dvaput. Prvi put je ljetno (CEST), drugi put zimsko (CET).
            fold = 1 if lokalno in vidjeno else 0
            vidjeno.add(lokalno)
            ts = lokalno.replace(tzinfo=tz, fold=fold)

            k = r[STUPAC_K0_DIN]
            if k is None:
                sys.exit(f"Prazna vrijednost K0 x faktor: list {ime}, {lokalno}")
            redovi.append((ts, float(k), float(r[STUPAC_P0])))
    wb.close()
    return redovi


def provjeri(redovi):
    utc = [ts.astimezone(dt.timezone.utc) for ts, _, _ in redovi]
    if len(redovi) != OCEKIVANO_REDOVA:
        sys.exit(f"Ocekivano {OCEKIVANO_REDOVA} redova, procitano {len(redovi)}")
    if len(set(utc)) != len(utc):
        sys.exit("Duplikati vremena nakon pretvorbe u UTC")
    rupe = [(a, b) for a, b in zip(utc, utc[1:]) if b - a != KORAK]
    if rupe:
        sys.exit(f"Niz nije kontinuiran u koracima od 15 min, prvi problem: {rupe[0]}")
    k = sum(x[1] for x in redovi) * 0.25 / 1000
    p = sum(x[2] for x in redovi) * 0.25 / 1000
    print(f"Excel procitan: {len(redovi)} redova, {utc[0]} do {utc[-1]} (UTC)")
    print(f"  Kucanstvo     {k:8.2f} kWh/god")
    print(f"  Poduzetnistvo {p:8.2f} kWh/god")


def spoji(args):
    """Lozinka ide preko privremene pgpass datoteke, a ne kroz tekst veze.
    Na Windowsima libpq krivo razdvaja tekst veze kad lozinka sadrzi
    c/c/z/s/d ili neke posebne znakove ('missing "=" after ...')."""
    lozinka = getpass.getpass(f"Lozinka za korisnika {args.user}: ")
    esc = lozinka.replace("\\", "\\\\").replace(":", "\\:")
    fd, put = tempfile.mkstemp(prefix="pgpass_", suffix=".conf")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(f"*:*:*:*:{esc}\n")
        os.environ["PGPASSFILE"] = put
        return psycopg.connect(host=args.host, port=args.port, dbname=args.db, user=args.user)
    finally:
        os.environ.pop("PGPASSFILE", None)
        os.remove(put)


def upisi(redovi, args):
    with spoji(args) as conn:
        with conn.cursor() as cur:
            cur.execute("SELECT count(*) FROM nko_profil_2025")
            postojece = cur.fetchone()[0]
            if postojece and not args.zamijeni:
                sys.exit(f"Tablica vec ima {postojece} redova. Nista nije upisano. "
                         "Za prepisivanje pokreni s --zamijeni")
            if postojece:
                cur.execute("TRUNCATE nko_profil_2025")
            with cur.copy("COPY nko_profil_2025 (ts, kucanstvo_w, poduzetnistvo_w) FROM STDIN") as cp:
                for red in redovi:
                    cp.write_row(red)
            cur.execute("""SELECT count(*), min(ts), max(ts),
                                  sum(kucanstvo_w)*0.25/1000, sum(poduzetnistvo_w)*0.25/1000
                           FROM nko_profil_2025""")
            n, od, do, k, p = cur.fetchone()
        # izlaskom iz 'with' bez greske transakcija se potvrduje (commit)
    print(f"Upisano u bazu: {n} redova, {od} do {do}")
    print(f"  Kucanstvo     {k:8.2f} kWh/god")
    print(f"  Poduzetnistvo {p:8.2f} kWh/god")


def main():
    ap = argparse.ArgumentParser(description="Uvoz NKO_KSK2025.xlsx u PostgreSQL")
    ap.add_argument("--excel", default="NKO_KSK2025.xlsx")
    ap.add_argument("--host", default="localhost")
    ap.add_argument("--port", default=5432, type=int)
    ap.add_argument("--db", default="plan_profit_ez")
    ap.add_argument("--user", default="postgres")
    ap.add_argument("--zamijeni", action="store_true", help="obrisi postojece redove i upisi ponovno")
    args = ap.parse_args()

    redovi = ucitaj_excel(args.excel)
    provjeri(redovi)
    try:
        upisi(redovi, args)
    except psycopg.OperationalError as e:
        poruka = str(e)
        if "password authentication failed" in poruka:
            sys.exit("Kriva lozinka za korisnika postgres. Nista nije upisano.")
        if "Connection refused" in poruka or "could not connect" in poruka:
            sys.exit("PostgreSQL ne radi ili nije na portu 5432. Provjeri servis u services.msc.")
        sys.exit(f"Greska pri spajanju na bazu:\n{poruka}")


if __name__ == "__main__":
    main()