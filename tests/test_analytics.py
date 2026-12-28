"""Regressions from actual ONS artifacts and independent scenario arithmetic."""
import json, subprocess, math
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from src.analytics import (
    ROOT,SUBSYSTEMS,HORIZON,CANDIDATES,load_complete_daily,fit_experiment,
    forecast_at_origin,temporal_blocks,simulate_energy
)

@pytest.fixture(scope="module")
def actual():
    return load_complete_daily(ROOT/"data/daily.csv")

@pytest.fixture(scope="module")
def evidence():
    return tuple(pd.read_csv(ROOT/f"data/{x}.csv") for x in ("forecast_daily","forecast_metrics","forecast_backtest"))

def test_complete_history_dates(actual):
    assert actual.index.min()==pd.Timestamp("2023-01-01")
    assert actual.index.max()==pd.Timestamp("2025-12-31")
    assert actual.shape==(1096,4)
    assert actual.notna().all().all() and (actual>=0).all().all()

def test_blocks_temporal(actual):
    blocks=temporal_blocks(actual.index)
    assert all(len(x)==90 for x in blocks.values())
    assert blocks["development"].max()<blocks["calibration"].min()
    assert blocks["calibration"].max()<blocks["holdout"].min()

@pytest.mark.parametrize("model",CANDIDATES)
@pytest.mark.parametrize("sid",SUBSYSTEMS)
def test_fixed_origin_leakage_perturbation(actual,model,sid):
    series=actual[sid]
    block=temporal_blocks(actual.index)["holdout"]
    origin=block[0]-pd.Timedelta(days=1)
    a=forecast_at_origin(series,block,origin,model)
    altered=series.copy()
    altered.loc[block]*=10
    b=forecast_at_origin(altered,block,origin,model)
    np.testing.assert_allclose(a,b,rtol=0,atol=0)

def test_forecasts_scope_and_band(evidence):
    f,m,b=evidence
    assert len(f)==360 and len(m)==36 and len(b)==3240
    assert f.date.min()=="2026-01-01" and f.date.max()=="2026-03-31"
    assert not f.duplicated(["date","subsystem_id"]).any()
    assert (f.lower_mwh>=0).all()
    assert (f.lower_mwh<=f.forecast_mwh).all() and (f.forecast_mwh<=f.upper_mwh).all()
    assert set(f.subsystem_id)==set(SUBSYSTEMS)
    for sid,part in f.groupby("subsystem_id"):
        assert len(part)==90 and part.model.nunique()==1

def test_selected_only_development(evidence):
    f,m,_=evidence
    for sid in SUBSYSTEMS:
        d=m[(m.subsystem_id==sid)&(m.split=="development")]
        winner=d.sort_values(["rmse","model"]).iloc[0]
        assert winner.selected==1 and d.selected.sum()==1
        assert set(f[f.subsystem_id==sid].model)=={winner.model}
        assert m[(m.subsystem_id==sid)&(m.selected==1)].model.nunique()==1

def test_metric_reconcile_actual_and_origins(actual,evidence):
    _,m,b=evidence
    for _,r in m.iterrows():
        g=b[(b.subsystem_id==r.subsystem_id)&(b.model==r.model)&(b.split==r.split)]
        assert len(g)==r.n==90
        assert (g.date>g.origin).all()
        np.testing.assert_allclose(actual[r.subsystem_id].reindex(pd.to_datetime(g.date)).to_numpy(),g.actual_mwh,rtol=1e-10,atol=1e-6)
        err=g.actual_mwh-g.forecast_mwh
        assert np.isclose(np.abs(err).mean(),r.mae)
        assert np.isclose(np.sqrt(np.mean(err**2)),r.rmse)
        if r.split=="holdout":
            assert np.isclose(100*((g.actual_mwh>=g.lower_mwh)&(g.actual_mwh<=g.upper_mwh)).mean(),r.coverage)
        else:
            assert pd.isna(r.coverage) and g.lower_mwh.isna().all() and g.upper_mwh.isna().all()

def test_calibration_rank_no_holdout_leakage(evidence):
    f,m,b=evidence
    for sid in SUBSYSTEMS:
        chosen=m.query("subsystem_id==@sid and split=='development' and selected==1").iloc[0].model
        c=b.query("subsystem_id==@sid and split=='calibration' and model==@chosen")
        e=sorted(abs(c.actual_mwh-c.forecast_mwh))
        cutoff=e[math.ceil((len(e)+1)*.9)-1]
        fut=f.query("subsystem_id==@sid")
        np.testing.assert_allclose(fut.upper_mwh-fut.forecast_mwh,cutoff,rtol=1e-10,atol=1e-6)

def test_reproducible_model(actual,evidence):
    f,m,b,manifest=fit_experiment(actual)
    for x,y in zip((f,m,b),evidence):
        pd.testing.assert_frame_equal(x,y,check_dtype=False,rtol=1e-9,atol=1e-6)
    assert manifest==json.loads((ROOT/"data/forecast_manifest.json").read_text())

def test_simulator_cross_language():
    daily=pd.read_csv(ROOT/"data/daily.csv")
    cases=[]
    for sid in SUBSYSTEMS:
        rec=daily[(daily.subsystem_id==sid)&daily.date.str.startswith("2025-")][["load_mwh","hydro_mwh","thermal_mwh","wind_mwh","solar_mwh"]].mean().to_dict()
        for dc in (-20,0,20):
            for tr in (0,37,100):
                for ws in (0,45,100):
                    cases.append(rec|{"demandChangePct":dc,"thermalReplacementPct":tr,"windSharePct":ws})
    cases.append(dict(load_mwh=0.,hydro_mwh=0.,thermal_mwh=0.,wind_mwh=0.,solar_mwh=0.,demandChangePct=0.,thermalReplacementPct=100.,windSharePct=50.))
    code="const {simulateEnergy}=require('./frontend/simulator.js');let x='';process.stdin.on('data',d=>x+=d);process.stdin.on('end',()=>console.log(JSON.stringify(JSON.parse(x).map(simulateEnergy))));"
    js=json.loads(subprocess.check_output(["node","-e",code],input=json.dumps(cases),text=True,cwd=ROOT))
    assert len(js)==109
    for inp,j in zip(cases,js):
        p=simulate_energy(inp)
        for section in ("baseline","scenario"):
            for key,val in p[section].items():
                if val is None:assert j[section][key] is None
                else:assert np.isclose(j[section][key],val,atol=1e-8,rtol=1e-10)
        assert np.isclose(p["replaced_thermal_mwh"],j["replaced_thermal_mwh"])
        assert np.isclose(p["baseline"]["generation_mwh"],p["scenario"]["generation_mwh"])
        assert all(p["scenario"][k]>=0 for k in ("load_mwh","hydro_mwh","thermal_mwh","wind_mwh","solar_mwh"))
        assert np.isclose(p["scenario"]["load_mwh"],inp["load_mwh"]*(1+inp["demandChangePct"]/100))

@pytest.mark.parametrize("field,bad",[("load_mwh",-1),("thermalReplacementPct",101),("windSharePct",-1),("demandChangePct",21),("solar_mwh",float("nan")),("hydro_mwh","10")])
def test_simulator_rejects_invalid(field,bad):
    i=dict(load_mwh=100,hydro_mwh=50,thermal_mwh=20,wind_mwh=10,solar_mwh=10,demandChangePct=0,thermalReplacementPct=20,windSharePct=50)
    i[field]=bad
    with pytest.raises(ValueError):simulate_energy(i)

def test_climate_numeric_facts_and_month_join():
    c=pd.read_csv(ROOT/"data/climate.csv")
    d=pd.read_csv(ROOT/"data/daily.csv")
    src=pd.read_csv(ROOT/"data/inmet_precip_2024.csv")
    assert len(c)==12 and c.month.nunique()==12
    assert set(c.station_id)=={83781} and set(c.subsystem_id)=={"SE"}
    assert np.isclose(c.precip_mm.sum(),1553.5)
    np.testing.assert_allclose(c.precip_mm,src.precip_mm,atol=1e-10)
    p=d[(d.subsystem_id=="SE")&d.date.str.startswith("2024-")].assign(month=lambda x:x.date.str[:7])
    g=p.groupby("month").agg(load_mwh=("load_mwh","mean"),hydro_mwh=("hydro_mwh","mean"),days=("date","size")).reset_index()
    assert c.month.tolist()==g.month.tolist()
    np.testing.assert_allclose(c.avg_daily_load_mwh,g.load_mwh)
    np.testing.assert_allclose(c.avg_daily_hydro_mwh,g.hydro_mwh)
    assert c.days.tolist()==g.days.tolist()
    j=json.loads((ROOT/"data/climate_comparison.json").read_text())
    for col in ("avg_daily_load_mwh","avg_daily_hydro_mwh"):
        for method in ("pearson","spearman"):
            assert np.isclose(c.precip_mm.corr(c[col],method=method),j["correlations"][col][method])
