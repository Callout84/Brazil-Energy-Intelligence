"""Combine verified ONS SQLite snapshots and derived analytics into a static HTML and Excel."""
from pathlib import Path
import hashlib,json,sqlite3,argparse
import pandas as pd
from openpyxl.styles import Font,PatternFill,Alignment
from openpyxl.utils import get_column_letter
ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data";DB=DATA/"energy.sqlite"
HISTORY=["daily","national_daily","hourly_profile","national_hourly_profile","interchange_daily"]
MODEL=["forecast_daily","forecast_metrics","forecast_backtest","climate"]
UI=[*HISTORY,"forecast_daily","forecast_metrics","climate"]

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()

def read_snapshots():
    frames={}
    for k in HISTORY+MODEL:
        p=DATA/f"{k}.csv"
        if not p.exists():
            if k=="climate":
                frames[k]=pd.DataFrame(columns=["month","precipitation_mm","load_mwh_daily_mean","hydro_mwh_daily_mean"]);continue
            raise FileNotFoundError(p)
        frames[k]=pd.read_csv(p,dtype={"date":str,"month":str,"subsystem_id":str,"origin":str,"destination":str})
    if frames["daily"].empty:raise ValueError("No verified historical data")
    # Keep original hourly facts and SQL views; materialize only the derived analytical snapshots.
    with sqlite3.connect(DB) as conn:
        conn.execute("PRAGMA foreign_keys=ON")
        for key,frame in frames.items():
            t=f"analytics_{key}"
            existing=conn.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",(t,)).fetchone()
            if existing:
                prior=pd.read_sql_query(f'SELECT * FROM "{t}" ORDER BY rowid',conn)
                try:pd.testing.assert_frame_equal(frame,prior,check_dtype=False,check_exact=False,atol=1e-8,rtol=1e-10);continue
                except AssertionError:pass
            frame.to_sql(t,conn,if_exists="replace",index=False)
            keys=[x for x in ["date","month","subsystem_id","origin","destination"] if x in frame.columns]
            if keys:conn.execute(f"CREATE INDEX IF NOT EXISTS idx_{t} ON {t} ({','.join(keys)})")
        result={k:pd.read_sql_query(f'SELECT * FROM "analytics_{k}" ORDER BY rowid',conn) for k in frames}
        for k in frames:pd.testing.assert_frame_equal(frames[k],result[k],check_dtype=False,check_exact=False,atol=1e-8,rtol=1e-10)
        assert conn.execute("PRAGMA integrity_check").fetchone()[0]=="ok"
        assert not conn.execute("PRAGMA foreign_key_check").fetchall()
    return result

def build_html(frames):
    D={k:json.loads(frames[k].to_json(orient="records",double_precision=11)) for k in UI}
    D["geojson"]=json.loads((ROOT/"assets/brazil_uf_display.geojson").read_text())
    f=frames["forecast_daily"]
    d=frames["daily"]
    meta={"version":"1.0","data_type":"real_historical","source":"ONS — Balanço de Energia nos Subsistemas e Intercâmbios Entre Subsistemas","license":"CC BY (ver docs/sources.md)","retrieved":"2026-12-28","first_date":str(d.date.min()),"cutoff":str(d.date.max()),"first_month":str(d.date.min())[:7],"last_month":str(d.date.max())[:7],"forecast_start":str(f.date.min()),"forecast_end":str(f.date.max()),"interchange_available":bool(len(frames["interchange_daily"])),"climate_available":bool(len(frames["climate"])),"units":{"energy":"MWh","power":"MWmed (média horária)"},"note":"Histórico oficial do ONS; projeções e simulador experimentais não são monitoramento ao vivo."}
    for sub in ["forecast_manifest.json","climate_manifest.json","climate_metadata.json","climate_comparison.json","data_manifest.json"]:
        p=DATA/sub
        if p.exists():meta[sub.removesuffix(".json")]=json.loads(p.read_text())
    D["meta"]=meta
    tmpl=(ROOT/"frontend/template.html").read_text()
    for token,p in {"__CSS__":"frontend/styles.css","__PLOTLY__":"vendor/plotly.min.js","__SIMULATOR__":"frontend/simulator.js","__APP__":"frontend/app.js"}.items():
        if tmpl.count(token)!=1:raise ValueError("Expected one "+token)
        tmpl=tmpl.replace(token,(ROOT/p).read_text())
    if tmpl.count("__DATA__")!=1:raise ValueError("Payload marker missing")
    raw=json.dumps(D,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("</","<\\/")
    tmp=ROOT/"index.tmp.html";tmp.write_text(tmpl.replace("__DATA__",raw),encoding="utf-8");tmp.replace(ROOT/"index.html")
    return meta

def build_excel(frames):
    info=pd.DataFrame({"item":["Dados","Histórico","Geografia","Energia","Potência","Matriz","Intercâmbio","Projeções","Clima","Power BI"],
        "descrição":["Dados reais históricos do ONS; cenários e previsões experimentais, não dados realizados.",
        f"{frames['daily'].date.min()} a {frames['daily'].date.max()}; dias com cobertura incompleta devem ser identificados.",
        "Quatro subsistemas elétricos; SIN reportado separado, não somar com os subsistemas.",
        "MWh = integração de MWmed em cada intervalo horário (1h verificada).",
        "Pico em MWmed é máximo da média horária reportada, não pico instantâneo nem MW instalados.",
        "Quatro fontes da série ONS (hidráulica, térmica, eólica, solar); participação das três fontes identificadas como renováveis, não todo consumo nacional de energia.",
        "Fluxo observado por direção; não um mapa de linhas físicas e não estimativa de perdas ou apagões.",
        "Validação temporal; bandas marginais quando justificadas; não garantias de operação.",
        "Comparação descritiva local/mensal quando disponível; não causalidade.",
        "Importe fatos separados por data e subsistema; tabelas SIN separadas. Não some médias ou percentuais."]})
    with pd.ExcelWriter(DATA/"Brazil_Energy_Intelligence.xlsx",engine="openpyxl") as writer:
        info.to_excel(writer,sheet_name="Leia-me",index=False)
        for k,f in frames.items():f.to_excel(writer,sheet_name=k[:31],index=False)
        d=frames["daily"].copy();d["month"]=d.date.str.slice(0,7)
        columns=[c for c in ["load_mwh","hydro_mwh","thermal_mwh","wind_mwh","solar_mwh","generation_mwh","observed_hours","expected_hours"] if c in d]
        monthly=d.groupby(["month","subsystem_id"],as_index=False)[columns].sum(min_count=1)
        monthly.to_excel(writer,sheet_name="monthly_regional",index=False)
        for ws in writer.book.worksheets:
            ws.freeze_panes="A2";ws.auto_filter.ref=ws.dimensions
            for cell in ws[1]:cell.font=Font(bold=True,color="FFFFFF");cell.fill=PatternFill("solid",fgColor="0D211D");cell.alignment=Alignment(vertical="center")
            for i,col in enumerate(ws.iter_cols(min_row=1,max_row=min(ws.max_row,101)),1):
                mx=max(len(str(c.value if c.value is not None else "")) for c in col)
                ws.column_dimensions[get_column_letter(i)].width=min(max(12,mx+2),95 if ws.title=="Leia-me" else 55)

def main():
    p=argparse.ArgumentParser();p.add_argument("--skip-excel",action="store_true");a=p.parse_args()
    frames=read_snapshots();meta=build_html(frames)
    if not a.skip_excel:build_excel(frames)
    paths=[DB,ROOT/"index.html",ROOT/"assets/brazil_uf_display.geojson",ROOT/"vendor/plotly.min.js",*[DATA/f"{k}.csv" for k in frames if (DATA/f"{k}.csv").exists()]]
    if (DATA/"Brazil_Energy_Intelligence.xlsx").exists():paths.append(DATA/"Brazil_Energy_Intelligence.xlsx")
    result={"version":"1.0","source":"ONS historical real","cutoff":meta["cutoff"],"rows":{k:len(v) for k,v in frames.items()},"hashes":{p.relative_to(ROOT).as_posix():sha(p) for p in paths},"publication":"not published"}
    (DATA/"build_manifest.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n");print(json.dumps(result,indent=2,ensure_ascii=False))
if __name__=="__main__":main()
