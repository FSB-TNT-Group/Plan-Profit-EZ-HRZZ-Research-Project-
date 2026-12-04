from pathlib import Path
import argparse
import json
import numpy as np
import pandas as pd

START = pd.Timestamp("2025-12-04", tz="UTC")
END = pd.Timestamp("2028-12-04", tz="UTC")
REFERENCE = pd.date_range("2025-01-01", "2026-01-01", inclusive="left", freq="h", tz="UTC")
PROJECT = pd.date_range(START, END, inclusive="left", freq="h")
BOUNDARIES = [START + pd.DateOffset(years=i) for i in range(4)]

LAT, LON = 43.7134, 15.909
P_STC, GAMMA = 1880.0, -0.0026
NOCT = 25 + (354/(470*0.8)-1)/GAMMA
LOSS = 0.10

def degradation(age):
    return 1.0 if age == 0 else 0.99 - 0.0035*(age-1)

def read_ninja(path):
    d = pd.read_csv(path, comment="#")
    d.index = pd.to_datetime(d.pop("time"), utc=True)
    d = d.sort_index()
    if d.index.has_duplicates or not (d.index.to_series().diff().dropna() == pd.Timedelta(hours=1)).all():
        raise ValueError("The time series must contain unique timestamps at hourly intervals.")
    cols = ["electricity", "irradiance_direct", "irradiance_diffuse", "temperature"]
    d[cols] = d[cols].apply(pd.to_numeric, errors="raise")
    if not np.isfinite(d[cols]).all().all() or (d[cols[:3]] < 0).any().any():
        raise ValueError("Invalid input values.")
    return d

def weather(index, output, weather_json=None):
    import requests
    parts = []
    for year in sorted(set(index.year)):
        cache = weather_json if weather_json is not None else output / f"open_meteo_{year}.json"
        if weather_json is not None and not cache.exists():
            raise FileNotFoundError(cache)
        if cache.exists():
            raw = json.loads(cache.read_text(encoding="utf-8"))
        else:
            params = dict(latitude=LAT, longitude=LON, start_date=f"{year}-01-01",
                          end_date=f"{year}-12-31", hourly="relative_humidity_2m,surface_pressure",
                          timezone="GMT", models="era5")
            response = requests.get("https://archive-api.open-meteo.com/v1/archive", params=params, timeout=90)
            response.raise_for_status()
            raw = response.json()
            if "hourly" not in raw:
                raise ValueError(f"Open-Meteo: {raw}")
            cache.write_text(json.dumps(raw), encoding="utf-8")
        units = raw.get("hourly_units", {})
        if units.get("surface_pressure") != "hPa" or units.get("relative_humidity_2m") != "%":
            raise ValueError("Unexpected Open-Meteo units.")
        if raw.get("utc_offset_seconds") != 0:
            raise ValueError("Open-Meteo timestamps must be in UTC.")
        w = pd.DataFrame(raw["hourly"])
        w.index = pd.to_datetime(w.pop("time"), utc=True)
        parts.append(w)
    w = pd.concat(parts).reindex(index)
    if w.isna().any().any():
        raise ValueError("Missing Open-Meteo data; check the timestamps.")
    return w

def power(g, tcell):
    # PVWatts DC equation; equivalent to pvlib.pvsystem.pvwatts_dc.
    return (P_STC * g / 1000 * (1 + GAMMA*(tcell-25))).clip(lower=0)

def project_profile(source):
    """Map by month, day and hour; February 29 is averaged from adjacent days."""
    if not source.index.equals(REFERENCE):
        raise ValueError("A complete hourly profile for 2025 in UTC is required.")
    leap = (PROJECT.month == 2) & (PROJECT.day == 29)
    keys = pd.DatetimeIndex([pd.Timestamp(year=2025, month=t.month,
                   day=28 if t.month == 2 and t.day == 29 else t.day,
                   hour=t.hour, tz="UTC") for t in PROJECT])
    result = source.loc[keys].copy()
    result.index = PROJECT
    result.loc[leap] = (source.loc[keys[leap]].to_numpy() +
                        source.loc[keys[leap]+pd.Timedelta(days=1)].to_numpy())/2
    return result

def calculate(d, loss, extended=False, w=None):
    r = pd.DataFrame(index=d.index)
    # Provisional interpretation: raw direct and diffuse are POA in kW/m2.
    # Do NOT transpose again. Exact export definitions need confirmation.
    r["G_POA_Wm2"] = 1000*(d.irradiance_direct+d.irradiance_diffuse)
    r["T_ambient_C"] = d.temperature
    r["T_cell_C"] = r.T_ambient_C + (NOCT-20)/800*r.G_POA_Wm2
    r["project_year"] = np.searchsorted(pd.DatetimeIndex(BOUNDARIES[1:]).asi8, d.index.asi8, side="right") + 1
    r["D_year"] = r.project_year.map(degradation)
    r["leap_day_interpolated"] = (d.index.month == 2) & (d.index.day == 29)
    r["P_Ninja_kW"] = d.electricity
    r["P_M1_gross_kW"] = power(r.G_POA_Wm2, r.T_cell_C)/1000
    r["P_M1_comparable_kW"] = r.P_M1_gross_kW*(1-loss)
    r["P_M1_net_kW"] = r.P_M1_comparable_kW*r.D_year
    if extended:
        import pvlib
        if w is None or not w.index.equals(d.index):
            raise ValueError("Missing time-aligned meteorological data.")
        r["RH_pct"] = w.relative_humidity_2m
        r["pressure_Pa"] = w.surface_pressure*100
        if not r.RH_pct.between(0,100).all() or not (r.pressure_Pa>0).all():
            raise ValueError("Invalid relative humidity or atmospheric pressure.")
        # Midpoint of presumed hour-start timestamps. Twilight correction
        # is disabled when midpoint sun is below horizon (M=1).
        pos = pvlib.solarposition.get_solarposition(d.index+pd.Timedelta(minutes=30),
                   LAT,LON,pressure=r.pressure_Pa.to_numpy(),
                   temperature=r.T_ambient_C.to_numpy())
        zen = pos.apparent_zenith.to_numpy()
        am = pvlib.atmosphere.get_relative_airmass(zen)
        am = pvlib.atmosphere.get_absolute_airmass(am,r.pressure_Pa.to_numpy())
        pw = np.asarray(pvlib.atmosphere.gueymard94_pw(r.T_ambient_C,r.RH_pct))
        r["PW_cm"] = pw
        r["AM_absolute"] = am
        mask = (r.G_POA_Wm2.to_numpy()>0) & np.isfinite(am)
        m = np.ones(len(r))
        # Explicit model bounds; record every clipped interval.
        r["spectral_clipped"] = mask & ((pw<0.1)|(pw>8)|(am<0.58)|(am>10))
        m[mask] = pvlib.spectrum.spectral_factor_firstsolar(
            np.clip(pw[mask],0.1,8),np.clip(am[mask],0.58,10),module_type="monosi")
        if not np.isfinite(m).all():
            raise ValueError("Invalid spectral correction factor.")
        r["M_spectral"] = m
        r["G_effective_Wm2"] = r.G_POA_Wm2*m
        r["P_M2_gross_kW"] = power(r.G_effective_Wm2,r.T_cell_C)/1000
        r["P_M2_comparable_kW"] = r.P_M2_gross_kW*(1-loss)
        r["P_M2_net_kW"] = r.P_M2_comparable_kW*r.D_year
    return r

def save(r, out):
    out.mkdir(parents=True, exist_ok=True)
    r = r.copy()
    pcols = [c for c in r if c.startswith("P_") and c.endswith("_kW")]
    for c in pcols:
        r[c.replace("P_", "E_", 1).replace("_kW", "_kWh")] = r[c]
    ecols = [c for c in r if c.startswith("E_")]
    r.to_csv(out/"hourly.csv", index_label="timestamp_UTC", float_format="%.9f")
    q = r.loc[r.index.repeat(4)].copy()
    q.index = q.index + pd.to_timedelta(np.tile([0,15,30,45],len(r)),unit="min")
    q[ecols] /= 4
    assert len(q) == 105216 and q.index.is_unique
    assert np.allclose(q[ecols].sum(),r[ecols].sum())
    q.to_csv(out/"15min.csv",index_label="timestamp_UTC",float_format="%.9f")
    for name,freq in [("daily","D"),("monthly","MS")]:
        r[ecols].resample(freq).sum().to_csv(out/f"{name}.csv",index_label="timestamp_UTC",float_format="%.6f")
    annual = r.groupby("project_year")[ecols].sum()
    annual.insert(0,"hours",r.groupby("project_year").size())
    annual.insert(0,"end_exclusive_UTC",[str(x) for x in BOUNDARIES[1:]])
    annual.insert(0,"start_UTC",[str(x) for x in BOUNDARIES[:-1]])
    annual.insert(3,"degradation_factor",[degradation(i) for i in range(1,4)])
    annual.to_csv(out/"annual.csv",float_format="%.6f")
    r[ecols].sum().rename("total_kWh").to_csv(out/"total.csv",float_format="%.6f")
    stats=[]
    for year,group in list(r.groupby("project_year"))+[("total",r)]:
        for c in pcols:
            if "comparable" not in c: continue
            err=group[c]-group.P_Ninja_kW
            stats.append(dict(project_year=year,model=c,energy_kWh=group[c].sum(),
                ninja_kWh=group.P_Ninja_kW.sum(),MAE_kW=err.abs().mean(),
                RMSE_kW=np.sqrt((err**2).mean()),relative_bias_pct=100*err.sum()/group.P_Ninja_kW.sum()))
    pd.DataFrame(stats).to_csv(out/"comparison.csv",index=False,float_format="%.6f")
    if "P_M2_net_kW" in r:
        effects = r.groupby("project_year")[["E_M1_net_kWh","E_M2_net_kWh"]].sum()
        effects["M2_minus_M1_kWh"] = effects.E_M2_net_kWh-effects.E_M1_net_kWh
        effects["M2_minus_M1_pct"] = 100*effects.M2_minus_M1_kWh/effects.E_M1_net_kWh
        effects.to_csv(out/"spectral_effect.csv",float_format="%.6f")
    plots(r, annual, out)
    print(annual.to_string())
    print("Results:",out)

def plots(r, annual, out):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import locale
    locale.setlocale(locale.LC_TIME, "C")
    cols = [c for c in ["E_Ninja_kWh","E_M1_comparable_kWh","E_M1_net_kWh","E_M2_comparable_kWh","E_M2_net_kWh"] if c in r]
    labels = {"E_Ninja_kWh":"Renewables Ninja (reference)","E_M1_comparable_kWh":"M1, without degradation","E_M1_net_kWh":"M1, with degradation","E_M2_comparable_kWh":"M2, without degradation","E_M2_net_kWh":"M2, with degradation"}
    folder = out/"figures"; folder.mkdir(exist_ok=True)
    def finish(ax,name,ylabel):
        ax.set_ylabel(ylabel); ax.grid(axis="y",alpha=.25); ax.legend(fontsize=8)
        ax.figure.tight_layout(); ax.figure.savefig(folder/(name+".png"),dpi=220); plt.close(ax.figure)
    ax=annual[cols].rename(columns=labels).plot.bar(figsize=(10,5),rot=0)
    ax.set_xlabel("Project year"); finish(ax,"annual","Energy [kWh]")
    ax=r[cols].resample("MS").sum().rename(columns=labels).plot(figsize=(12,5))
    ax.set_xlabel("Month (UTC; first and last months are partial)"); finish(ax,"monthly","Energy [kWh]")
    for name,begin in [("winter","2026-01-13"),("summer","2026-07-14")]:
        begin=pd.Timestamp(begin,tz="UTC"); subset=r.loc[(r.index>=begin)&(r.index<begin+pd.Timedelta(days=7))]
        powercols=[c.replace("E_","P_",1).replace("_kWh","_kW") for c in cols if "net" not in c]
        ax=subset[powercols].rename(columns={p:labels[e] for p,e in zip(powercols,[c for c in cols if "net" not in c])}).plot(figsize=(12,4))
        ax.set_xlabel("Time (UTC)"); finish(ax,name,"Power [kW]")
    if "M_spectral" in r:
        ax=r.loc[r.G_POA_Wm2>0,"M_spectral"].plot.hist(bins=45,figsize=(8,4),label="M2")
        ax.set_xlabel("Spectral correction factor [-]"); finish(ax,"spectral_factor","Number of intervals")

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv",type=Path,nargs="?",default=Path(__file__).with_name("ninja_pv_43.7134_15.9090_corrected.csv"))
    parser.add_argument("--out",type=Path,default=Path("results"))
    parser.add_argument("--basic-only",action="store_true")
    parser.add_argument("--weather-json",type=Path,help="Local raw Open-Meteo JSON file for 2025 (UTC)")
    parser.add_argument("--loss",type=float,default=LOSS)
    args=parser.parse_args()
    if not 0<=args.loss<1: parser.error("Invalid system losses: expected a value in [0, 1).")
    source=read_ninja(args.csv)
    d=project_profile(source)
    assert len(d)==26304
    args.out.mkdir(parents=True,exist_ok=True)
    m1=calculate(d,args.loss)
    assert list(m1.groupby("project_year").size())==[8760,8760,8784]
    assert np.allclose(m1.groupby("project_year").D_year.first(),[.99,.9865,.983])
    assert (m1.loc[m1.G_POA_Wm2==0,"P_M1_net_kW"]==0).all()
    save(m1,args.out/"M1")
    if not args.basic_only:
        try:
            import pvlib
            w=project_profile(weather(REFERENCE,args.out,args.weather_json))
            both=calculate(d,args.loss,True,w)
            assert np.allclose(both.P_M1_net_kW,m1.P_M1_net_kW)
            save(both,args.out/"M1_M2")
        except Exception as exc:
            print(f"M1 results saved; M2 could not be completed: {exc}")
            raise SystemExit(1) from exc

if __name__=="__main__":
    main()
