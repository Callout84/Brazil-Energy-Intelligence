"""Exploratory climate comparison with local station published facts only.

Station rainfall is never treated as basin rainfall or representative weather.
"""
from pathlib import Path
import argparse,json
import pandas as pd
import numpy as np
ROOT=Path(__file__).resolve().parents[1]

def correlate(root=ROOT):
    local=pd.read_csv(root/"data/inmet_precip_2024.csv",dtype={"station_id":str})
    if len(local)!=12 or local.month.nunique()!=12 or set(local.station_id)!={"83781"} or not (local.precip_mm>=0).all():
        raise ValueError("Unexpected INMET tabulated monthly series")
    d=pd.read_csv(root/"data/daily.csv")
    d=d[(d.subsystem_id=="SE") & d.date.str.startswith("2024-")].copy()
    d["month"]=d.date.str.slice(0,7)
    # Complete dates only, no imputed observations.
    d=d[(d.observed_hours==d.expected_hours)&(d.expected_hours==24)].dropna(subset=["load_mwh","hydro_mwh"])
    energy=d.groupby("month",as_index=False).agg(avg_daily_load_mwh=("load_mwh","mean"),avg_daily_hydro_mwh=("hydro_mwh","mean"),days=("date","nunique"))
    out=local.merge(energy,on="month",how="inner",validate="one_to_one")
    expected=pd.PeriodIndex(out.month,freq="M").days_in_month
    out=out.loc[out.days.to_numpy()==expected].copy()
    if len(out)!=12: raise ValueError("Require complete 12 matched calendar months for specified comparison")
    out.insert(4,"subsystem_id","SE")
    out=out[["month","station_id","station","precip_mm","subsystem_id","avg_daily_load_mwh","avg_daily_hydro_mwh","days","source_url"]]
    corr={}
    for var in ("avg_daily_load_mwh","avg_daily_hydro_mwh"):
        corr[var]={"pearson":float(out.precip_mm.corr(out[var],method="pearson")),"spearman":float(out.precip_mm.corr(out[var],method="spearman"))}
    result={"period":"2024-01–2024-12","n_months":len(out),"station":"Mirante de Santana, São Paulo, convencional 83781","subsystem_id":"SE","unit_precipitation":"mm/month","unit_energy":"MWh/day (monthly daily mean)","correlations":corr,"limitation":"Local station versus subsystem aggregate, same month only; no hydrologic spatial linkage, seasonality and autocorrelation uncontrolled, no causal/inferential or forecast claim."}
    out.to_csv(root/"data/climate.csv",index=False,float_format="%.10f")
    (root/"data/climate_comparison.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    return result
if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--root",type=Path,default=ROOT);a=p.parse_args()
    print(json.dumps(correlate(a.root),ensure_ascii=False,indent=2))
