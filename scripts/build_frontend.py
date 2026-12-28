"""Electric Aurora recompiles only the visual layer from the validated SQLite in read-only mode."""
from pathlib import Path
import hashlib,json,sqlite3
import pandas as pd
ROOT=Path(__file__).resolve().parents[1]
KEYS=["daily","national_daily","hourly_profile","national_hourly_profile","interchange_daily","forecast_daily","forecast_metrics","climate"]
DB=ROOT/"data/energy.sqlite"
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def canon(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
def immutable():
    original=json.loads((ROOT/"docs/v1_checkpoint.json").read_text())["original_files"]
    return {k:v for k,v in original.items() if k.startswith(("data/","sql/","src/","vendor/")) or k in ("assets/brazil_uf.geojson","assets/brazil_uf_display.geojson","frontend/simulator.js")}
def verify():
    protected=immutable()
    for rel,h in protected.items():
        assert sha(ROOT/rel)==h, "Validated input differs: "+rel
    return protected
def build():
    protected=verify()
    with sqlite3.connect(DB.resolve().as_uri()+"?mode=ro",uri=True) as conn:
        conn.execute("PRAGMA query_only=ON")
        frames={k:pd.read_sql_query(f'SELECT * FROM "analytics_{k}" ORDER BY rowid',conn) for k in KEYS}
    D={k:json.loads(frames[k].to_json(orient="records",double_precision=11)) for k in KEYS}
    D["geojson"]=json.loads((ROOT/"assets/brazil_uf_display.geojson").read_text())
    original=json.loads((ROOT/"docs/v1_payload_hashes.json").read_text())
    actual={k:canon(v) for k,v in D.items()}
    assert actual=={k:v for k,v in original.items() if k!="meta"},"Analytical payload differs from v1.0"
    meta=json.loads((ROOT/"docs/v1_meta.json").read_text())
    assert canon(meta)==original["meta"]
    D["meta"]={**meta,"version":"1.1","theme":"Electric Aurora"}
    tmpl=(ROOT/"frontend/template.html").read_text()
    for token,rel in {"__CSS__":"frontend/styles.css","__PLOTLY__":"vendor/plotly.min.js","__SIMULATOR__":"frontend/simulator.js","__APP__":"frontend/app.js"}.items():
        assert tmpl.count(token)==1,token
        tmpl=tmpl.replace(token,(ROOT/rel).read_text())
    assert tmpl.count("__DATA__")==1
    raw=json.dumps(D,ensure_ascii=False,separators=(",",":"),allow_nan=False).replace("</","<\\/")
    tmp=ROOT/"index.tmp.html";tmp.write_text(tmpl.replace("__DATA__",raw),encoding="utf-8");tmp.replace(ROOT/"index.html")
    assert verify()==protected
    result={"version":"1.1","theme":"Electric Aurora","source":"ONS historical real","cutoff":meta["cutoff"],"no_etl_or_model_fit":True,"readonly_sqlite":True,"immutable_count":len(protected),"immutable_sha256":protected,"payload_sha256":actual,"meta_v1_sha256":original["meta"],"html_sha256":sha(ROOT/"index.html"),"hashes":{**protected,"index.html":sha(ROOT/"index.html")},"publication":"not published"}
    (ROOT/"docs/v1_1_build_manifest.json").write_text(json.dumps(result,indent=2,ensure_ascii=False)+"\n")
    print("Original analytical files:",len(protected),"payload sections:",len(actual),"HTML SHA:",result["html_sha256"])
    return result
if __name__=="__main__":build()
