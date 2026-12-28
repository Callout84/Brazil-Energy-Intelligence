"""Energy demand experiment and accounting scenario; no dispatch model.

Forecast only complete ONS daily load MWh. Fixed 90-day origin forecasts are
compared in contiguous temporal development/calibration/independent holdout
blocks. No weather features, no future observations within a block.
"""
from __future__ import annotations
import argparse, json, math
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge

ROOT = Path(__file__).resolve().parents[1]
SUBSYSTEMS=("N","NE","SE","S")
HORIZON=90
CANDIDATES=("sazonal_semanal_7d","sazonal_anual_364d","ridge_calendario")
METRICS=["subsystem_id","model","split","mae","rmse","coverage","n","selected","origin","period_start","period_end"]
BACKTEST=["date","subsystem_id","model","split","actual_mwh","forecast_mwh","lower_mwh","upper_mwh","origin"]
FORECAST=["date","subsystem_id","forecast_mwh","lower_mwh","upper_mwh","model"]

def calendar_features(dates: pd.DatetimeIndex)->np.ndarray:
    """Only deterministic calendar features known before forecast date."""
    idx=pd.DatetimeIndex(dates)
    t=np.asarray((idx-pd.Timestamp("2023-01-01")).days,dtype=float)/365.2425
    dow=np.asarray(idx.dayofweek)
    return np.column_stack([t,*[np.sin(2*np.pi*k*t) for k in (1,2,3)],
                            *[np.cos(2*np.pi*k*t) for k in (1,2,3)],
                            *[(dow==k).astype(float) for k in range(1,7)]])

def forecast_at_origin(series:pd.Series, dates:pd.DatetimeIndex, origin:pd.Timestamp,model:str)->np.ndarray:
    """Origin is last date available; never read target or later records."""
    origin=pd.Timestamp(origin); dates=pd.DatetimeIndex(dates)
    if len(dates)==0 or not (dates>origin).all(): raise ValueError("Targets must follow origin")
    hist=series.loc[:origin].dropna()
    if hist.empty: raise ValueError("Empty complete history")
    if model in CANDIDATES[:2]:
        lag=7 if model==CANDIDATES[0] else 364
        result=[]
        for date in dates:
            back=date-pd.Timedelta(days=lag)
            while back>origin:back-=pd.Timedelta(days=lag)
            # Do not fill missing history or relabel a different seasonal baseline.
            result.append(hist.get(back,np.nan))
        return np.asarray(result,dtype=float)
    if model!="ridge_calendario": raise ValueError(f"Unknown model {model}")
    if len(hist)<90: raise ValueError("Ridge requires at least 90 complete training days")
    reg=Ridge(alpha=3.0)
    reg.fit(calendar_features(hist.index), hist.to_numpy())
    return np.maximum(0.0,reg.predict(calendar_features(dates)))

def temporal_blocks(index:pd.DatetimeIndex,horizon:int=HORIZON)->dict[str,pd.DatetimeIndex]:
    """Reserve exactly three disjoint sequential blocks (90 days each).
    Each validation block is a deployment-like fixed-origin 90-day horizon.
    """
    if len(index)<364+3*horizon:raise ValueError("Need >=634 calendar days for annual baseline plus validation")
    return {"development":index[-3*horizon:-2*horizon],
            "calibration":index[-2*horizon:-horizon],
            "holdout":index[-horizon:]}

def load_complete_daily(path:Path)->pd.DataFrame:
    raw=pd.read_csv(path)
    fields={"date","subsystem_id","observed_hours","expected_hours","load_mwh"}
    if not fields.issubset(raw.columns):raise ValueError(f"Absent daily fields {fields-set(raw.columns)}")
    raw["date"]=pd.to_datetime(raw["date"],errors="raise")
    if raw.duplicated(["date","subsystem_id"]).any():raise ValueError("Duplicate date×subsystem")
    if set(raw.subsystem_id)!=set(SUBSYSTEMS):raise ValueError("Unexpected subsystem IDs")
    for col in ("load_mwh","observed_hours","expected_hours"):
        raw[col]=pd.to_numeric(raw[col],errors="raise")
    if (raw.load_mwh.dropna()<0).any():raise ValueError("Negative observed demand")
    complete=(raw.observed_hours==raw.expected_hours)&(raw.expected_hours==24)&raw.load_mwh.notna()&np.isfinite(raw.load_mwh)
    # No fill: preserve dates with incomplete records as NaN.
    vals=raw.assign(load_mwh=raw.load_mwh.where(complete)).pivot(index="date",columns="subsystem_id",values="load_mwh")
    dates=pd.date_range(raw.date.min(),raw.date.max(),freq="D")
    return vals.reindex(dates).loc[:,list(SUBSYSTEMS)]

def _point_metrics(y,p):
    err=np.asarray(y)-np.asarray(p)
    return float(np.abs(err).mean()),float(np.sqrt(np.mean(err**2)))

def _calibration_radius(errors,coverage=.90):
    """Finite-sample rank ceiling; empirical marginal band only, not guarantee."""
    e=np.sort(np.abs(np.asarray(errors,dtype=float)))
    e=e[np.isfinite(e)]
    if len(e)<20:raise ValueError("Insufficient calibration residuals")
    k=min(len(e),math.ceil((len(e)+1)*coverage))
    return float(e[k-1])

def fit_experiment(frame:pd.DataFrame,horizon:int=HORIZON):
    forecast_rows=[];metrics=[];backtest=[];selection={}
    blocks=temporal_blocks(frame.index,horizon)
    for sid in SUBSYSTEMS:
        series=frame[sid]
        validation={}
        for split,dates in blocks.items():
            origin=dates[0]-pd.Timedelta(days=1)
            y=series.reindex(dates).to_numpy(dtype=float)
            pred={m:forecast_at_origin(series,dates,origin,m) for m in CANDIDATES}
            eligible=np.isfinite(y)&np.logical_and.reduce([np.isfinite(v) for v in pred.values()])
            if int(eligible.sum())<20:raise ValueError(f"Insufficient comparable days: {sid} {split}")
            validation[split]=(dates,y,pred,eligible,origin)
        dd,yy,pp,mask,origin=validation["development"]
        scores={m:_point_metrics(yy[mask],pp[m][mask])[1] for m in CANDIDATES}
        chosen=min(CANDIDATES,key=lambda m:(scores[m],m))
        selection[sid]=chosen
        _,cy,cp,cmask,_=validation["calibration"]
        radii={m:_calibration_radius(cy[cmask]-cp[m][cmask]) for m in CANDIDATES}
        for split,(dates,y,pred,mask,origin) in validation.items():
            for model,p in pred.items():
                yp,pv=y[mask],p[mask]; ds=dates[mask]
                mae,rmse=_point_metrics(yp,pv)
                if split=="holdout":
                    lo=np.maximum(0,pv-radii[model]);hi=pv+radii[model]
                    cover=float(100*np.mean((yp>=lo)&(yp<=hi)))
                else:
                    lo=np.full(len(pv),np.nan);hi=np.full(len(pv),np.nan);cover=np.nan
                metrics.append(dict(subsystem_id=sid,model=model,split=split,mae=mae,rmse=rmse,coverage=cover,n=len(pv),selected=int(model==chosen),origin=origin.strftime("%Y-%m-%d"),period_start=ds[0].strftime("%Y-%m-%d"),period_end=ds[-1].strftime("%Y-%m-%d")))
                for date,a,f,l,u in zip(ds,yp,pv,lo,hi):
                    backtest.append(dict(date=date.strftime("%Y-%m-%d"),subsystem_id=sid,model=model,split=split,actual_mwh=a,forecast_mwh=f,lower_mwh=l,upper_mwh=u,origin=origin.strftime("%Y-%m-%d")))
        cutoff=frame.index.max()
        future=pd.date_range(cutoff+pd.Timedelta(days=1),periods=horizon,freq="D")
        future_p=forecast_at_origin(series,future,cutoff,chosen)
        if not np.isfinite(future_p).all():raise ValueError(f"Future missing baseline history for {sid}")
        lo=np.maximum(0,future_p-radii[chosen]);hi=future_p+radii[chosen]
        for ds,p,l,u in zip(future,future_p,lo,hi):
            forecast_rows.append(dict(date=ds.strftime("%Y-%m-%d"),subsystem_id=sid,forecast_mwh=p,lower_mwh=l,upper_mwh=u,model=chosen))
    manifest={"historic_start":frame.index.min().strftime("%Y-%m-%d"),"cutoff":frame.index.max().strftime("%Y-%m-%d"),"horizon_days":horizon,
              "coverage_target_pct":90,"interval_rule":"absolute-error empirical marginal calibration; no aggregate bands",
              "selection_metric":"development RMSE by subsystem", "models":selection,
              "blocks":{k:[v[0].strftime("%Y-%m-%d"),v[-1].strftime("%Y-%m-%d")] for k,v in blocks.items()},
              "complete_load_days":{sid:int(frame[sid].notna().sum()) for sid in SUBSYSTEMS},
              "method":"fixed origin per split, deploy-like 90-day prediction; historical data before origin only"}
    return (pd.DataFrame(forecast_rows,columns=FORECAST),pd.DataFrame(metrics,columns=METRICS),pd.DataFrame(backtest,columns=BACKTEST),manifest)

def simulate_energy(inputs:dict)->dict:
    """Independent arithmetic for educational hypothetical average-day energy.
    Positive balance is reported source generation minus load, NOT grid reserve,
    loss, deficit, adequacy, physical dispatch or an emissions estimate.
    """
    names=("load_mwh","hydro_mwh","thermal_mwh","wind_mwh","solar_mwh","demandChangePct","thermalReplacementPct","windSharePct")
    if any(isinstance(inputs[k],bool) or not isinstance(inputs[k],(int,float,np.number)) or not math.isfinite(float(inputs[k])) for k in names):
        raise ValueError("All inputs must be finite numbers")
    load,h,t,w,s,dc,tr,ws=[float(inputs[k]) for k in names]
    if min(load,h,t,w,s)<0:raise ValueError("Energy inputs must be nonnegative")
    if not -20<=dc<=20 or not 0<=tr<=100 or not 0<=ws<=100:raise ValueError("Scenario parameter out of range")
    def account(load,h,t,w,s):
        g=h+t+w+s
        return {"load_mwh":load,"hydro_mwh":h,"thermal_mwh":t,"wind_mwh":w,"solar_mwh":s,"generation_mwh":g,"balance_mwh":g-load,"renewable_pct":100*(h+w+s)/g if g else None}
    replaced=t*tr/100
    return {"baseline":account(load,h,t,w,s),"scenario":account(load*(1+dc/100),h,t-replaced,w+replaced*ws/100,s+replaced*(1-ws/100)),"replaced_thermal_mwh":replaced}

def run(root:Path=ROOT):
    frame=load_complete_daily(root/"data/daily.csv")
    f,m,b,manifest=fit_experiment(frame)
    for name,data in (("forecast_daily",f),("forecast_metrics",m),("forecast_backtest",b)):
        data.to_csv(root/f"data/{name}.csv",index=False,float_format="%.10f")
    (root/"data/forecast_manifest.json").write_text(json.dumps(manifest,ensure_ascii=False,indent=2)+"\n")
    return manifest

if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=ROOT)
    args=parser.parse_args()
    print(json.dumps(run(args.root),ensure_ascii=False,indent=2))
