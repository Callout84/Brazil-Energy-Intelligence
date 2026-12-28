"""Rebuild validated ONS data from immutable, CC BY source snapshots.

Energy quantities are derived only from actual hourly-average power. No
resampling creates real observations. Missing fields or intervals stay absent/null.
"""
from pathlib import Path
from datetime import datetime, timezone
import argparse
import gzip
import hashlib
import json
import sqlite3
import urllib.request
import pandas as pd
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://ons-aws-prod-opendata.s3.amazonaws.com/dataset/"
YEARS = (2023, 2024, 2025)
SUBSYSTEMS = {
    "N": "Norte", "NE": "Nordeste", "SE": "Sudeste/Centro-Oeste",
    "S": "Sul", "SIN": "Sistema Interligado Nacional"
}
RAW_NAMES = {
    "N": "NORTE", "NE": "NORDESTE", "SE": "SUDESTE/CENTRO-OESTE",
    "S": "SUL", "SIN": "SISTEMA INTERLIGADO NACIONAL"
}
CORRIDORS = (("N", "NE"), ("N", "SE"), ("NE", "SE"), ("SE", "S"))
BALANCE_COLUMNS = {
    "id_subsistema": "subsystem_id", "nom_subsistema": "raw_subsystem",
    "din_instante": "timestamp", "val_carga": "load_mw",
    "val_gerhidraulica": "hydro_mw", "val_gertermica": "thermal_mw",
    "val_gereolica": "wind_mw", "val_gersolar": "solar_mw",
    "val_intercambio": "net_interchange_mw"
}
FLOW_COLUMNS = {
    "din_instante": "timestamp", "id_subsistema_origem": "origin",
    "nom_subsistema_origem": "raw_origin", "id_subsistema_destino": "destination",
    "nom_subsistema_destino": "raw_destination", "val_intercambiomwmed": "signed_flow_mw"
}
POWER = ["load_mw", "hydro_mw", "thermal_mw", "wind_mw", "solar_mw"]
FILES = {}
for year in YEARS:
    for prefix, folder, dataset in [
        ("BALANCO_ENERGIA_SUBSISTEMA", "balanco_energia_subsistema_ho", "balance"),
        ("INTERCAMBIO_NACIONAL", "intercambio_nacional_ho", "interchange"),
    ]:
        name = f"{prefix}_{year}.csv"
        FILES[name] = {"url": BASE + folder + "/" + name, "dataset": dataset}
for name, folder, dataset in [
    ("DicionarioDados_Balanco_Energia_Subsistema.json", "balanco_energia_subsistema_ho", "balance_dictionary"),
    ("DicionarioDados_Intercambio_Nacional.json", "intercambio_nacional_ho", "interchange_dictionary"),
    ("DicionarioDados_Balanco_Energia_Subsistema.pdf", "balanco_energia_subsistema_ho", "balance_dictionary"),
    ("DicionarioDados_Intercambio_Nacional.pdf", "intercambio_nacional_ho", "interchange_dictionary"),
]:
    FILES[name] = {"url": BASE + folder + "/" + name, "dataset": dataset}

def sha256(b):
    return hashlib.sha256(b).hexdigest()

def raw_snapshot(raw_dir, name, allow_download=False):
    path = raw_dir / name
    compressed = raw_dir / (name + ".gz")
    if path.exists():
        return path.read_bytes()
    if compressed.exists():
        return gzip.decompress(compressed.read_bytes())
    if not allow_download:
        raise FileNotFoundError(f"Snapshot ausente: {name}; use --download-missing somente se autorizado.")
    req = urllib.request.Request(FILES[name]["url"], headers={"User-Agent": "BrazilEnergyIntelligence/1.0"})
    with urllib.request.urlopen(req, timeout=90) as response:
        raw = response.read()
    raw_dir.mkdir(parents=True, exist_ok=True)
    compressed.write_bytes(gzip.compress(raw, compresslevel=9, mtime=0))
    return raw

def snapshots(root, allow_download=False):
    """Retain and enforce the original hashes; ONS releases can be revised."""
    raw_dir = root / "data" / "raw"
    meta_path = raw_dir / "snapshot_manifest.json"
    existing = json.loads(meta_path.read_text()) if meta_path.exists() else None
    raw, meta = {}, {}
    for name, fields in FILES.items():
        value = raw_snapshot(raw_dir, name, allow_download)
        digest = sha256(value)
        if existing is not None:
            if name not in existing or digest != existing[name]["raw_sha256"]:
                raise ValueError(f"Hash divergente para {name}. Dados ONS podem ter sido revisados.")
            retrieved = existing[name]["retrieval_date"]
        else:
            retrieved = datetime.now(timezone.utc).date().isoformat()
        raw[name] = value
        meta[name] = dict(fields,raw_sha256=digest,size_bytes=len(value),
                          licence="CC BY (Creative Commons Atribuição, ONS)",
                          retrieval_date=retrieved)
    if existing is None:
        meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2) + "\n")
    return raw, meta

def read_csv(raw, colmap):
    import io
    f = pd.read_csv(io.BytesIO(raw), sep=";", encoding="utf-8", dtype=str)
    if set(f.columns) != set(colmap):
        raise ValueError(f"Schema inesperado: {sorted(f.columns)}")
    return f.rename(columns=colmap)

def validate_timestamps(f, year):
    t = pd.to_datetime(f.timestamp, format="%Y-%m-%d %H:%M:%S", errors="raise")
    if t.isna().any() or (t.dt.year != year).any() or (t.dt.minute != 0).any() or (t.dt.second != 0).any():
        raise ValueError(f"Timestamp de referência inválido em {year}")
    f["timestamp"] = t.dt.strftime("%Y-%m-%d %H:%M:%S")
    f["date"] = t.dt.strftime("%Y-%m-%d")
    f["hour"] = t.dt.hour

def numeric(f, columns, nonnegative=()):
    for c in columns:
        f[c] = pd.to_numeric(f[c], errors="raise")
        finite = f[c].dropna().to_numpy(dtype=float)
        if not np.isfinite(finite).all() or (c in nonnegative and (finite < 0).any()):
            raise ValueError(f"Valor negativo/não-finito inválido: {c}")

def validate_grid(f, year, dimensions, expected_keys):
    if f.duplicated(dimensions + ["timestamp"]).any():
        raise ValueError(f"Duplicatas de chaves em {year}; não remover arbitrariamente")
    idx = pd.date_range(f"{year}-01-01", f"{year}-12-31 23:00:00", freq="h")
    expected_hours = len(idx)
    seen = set(tuple(x) for x in f[dimensions].drop_duplicates().to_numpy())
    if not seen <= set(expected_keys):
        raise ValueError(f"Chaves fora da cobertura: {seen-set(expected_keys)}")
    return expected_hours * len(expected_keys) - len(f)

def insert_frame(conn, table, frame, columns):
    vals = frame[columns].astype(object).where(pd.notna(frame[columns]), None)
    quoted = ",".join('"' + c + '"' for c in columns)
    conn.executemany(f"INSERT INTO {table} ({quoted}) VALUES ({','.join('?' for _ in columns)})",
                     vals.itertuples(index=False, name=None))

def build(root=ROOT, allow_download=False):
    root = Path(root)
    raw, meta = snapshots(root, allow_download)
    db = root / "data" / "energy.sqlite"
    temp = db.with_suffix(".sqlite.tmp")
    temp.unlink(missing_ok=True)
    audits = []
    balances = []
    flows = []
    with sqlite3.connect(temp) as c:
        c.executescript((root / "sql" / "schema.sql").read_text())
        c.executemany("INSERT INTO dim_subsystem VALUES (?,?,?)",
                      [(k, v, int(k=="SIN")) for k,v in SUBSYSTEMS.items()])
        days = pd.date_range(f"{YEARS[0]}-01-01",f"{YEARS[-1]}-12-31",freq="D")
        c.executemany("INSERT INTO dim_date VALUES (?,?,?,?,?)",
           [(d.strftime("%Y-%m-%d"),d.strftime("%Y-%m"),d.year,d.weekday(),24) for d in days])
        c.executemany("INSERT INTO dim_corridor VALUES (?,?)", CORRIDORS)
        c.executemany("INSERT INTO source_provenance VALUES (?,?,?,?,?,?,?)",
            [(n,i["url"],i["retrieval_date"],i["raw_sha256"],i["size_bytes"],i["licence"],i["dataset"])
             for n,i in meta.items()])
        for y in YEARS:
            n=f"BALANCO_ENERGIA_SUBSISTEMA_{y}.csv"
            b=read_csv(raw[n],BALANCE_COLUMNS)
            validate_timestamps(b,y)
            for r in b[["subsystem_id","raw_subsystem"]].drop_duplicates().itertuples(index=False):
                if RAW_NAMES.get(r.subsystem_id)!=r.raw_subsystem:
                    raise ValueError(f"Nome ONS incompatível: {r}")
            numeric(b,POWER+["net_interchange_mw"],POWER)
            missing=validate_grid(b,y,["subsystem_id"],[(k,) for k in SUBSYSTEMS])
            b["source_file"]=n
            insert_frame(c,"fact_hourly",b,["timestamp","date","hour","subsystem_id",*POWER,"net_interchange_mw","source_file"])
            balances.append(b)
            metrics={"rows":len(b),"missing_intervals":missing,"duplicate_keys":0,
                     "regional_rows":int((b.subsystem_id!="SIN").sum()),"sin_rows":int((b.subsystem_id=="SIN").sum())}
            metrics.update({f"null_{col}":int(b[col].isna().sum()) for col in POWER+["net_interchange_mw"]})
            audits.extend(("balance",y,k,v) for k,v in metrics.items())

            n=f"INTERCAMBIO_NACIONAL_{y}.csv"
            f=read_csv(raw[n],FLOW_COLUMNS)
            validate_timestamps(f,y)
            for r in f[["origin","raw_origin","destination","raw_destination"]].drop_duplicates().itertuples(index=False):
                if r.raw_origin not in {RAW_NAMES.get(r.origin), "SUDESTE" if r.origin=="SE" else RAW_NAMES.get(r.origin)} or r.raw_destination not in {RAW_NAMES.get(r.destination), "SUDESTE" if r.destination=="SE" else RAW_NAMES.get(r.destination)}:
                    raise ValueError(f"Nome/corredor ONS incompatível: {r}")
            numeric(f,["signed_flow_mw"])
            missing=validate_grid(f,y,["origin","destination"],CORRIDORS)
            f["source_file"]=n
            insert_frame(c,"fact_interchange_hourly",f,
                ["timestamp","date","origin","destination","signed_flow_mw","source_file"])
            flows.append(f)
            metrics={"rows":len(f),"missing_intervals":missing,"duplicate_keys":0,
                "null_flow_mw":int(f.signed_flow_mw.isna().sum()),
                "negative_direction_rows":int((f.signed_flow_mw<0).sum())}
            audits.extend(("interchange",y,k,v) for k,v in metrics.items())

            # Check national rollup versus regions with direct ONS hourly values.
            regional=b[b.subsystem_id!="SIN"].groupby("timestamp")[POWER].sum(min_count=4)
            national=b[b.subsystem_id=="SIN"].set_index("timestamp")[POWER]
            discrepancy=(regional-national).abs()
            for col,val in discrepancy.max().items():
                if pd.notna(val):audits.append(("national_reconciliation",y,f"{col}_max_abs_mw",float(val)))
            # Verify sign convention by export-positive net domestic flows.
            exports=f[["timestamp","origin","signed_flow_mw"]].rename(columns={"origin":"subsystem_id"})
            imports=f[["timestamp","destination","signed_flow_mw"]].rename(columns={"destination":"subsystem_id"})
            imports=imports.assign(signed_flow_mw=lambda x:-x.signed_flow_mw)
            net=pd.concat([exports,imports]).groupby(["timestamp","subsystem_id"],as_index=False).signed_flow_mw.sum()
            matched=b.merge(net,on=["timestamp","subsystem_id"],how="inner")
            matched["residual"]=matched.net_interchange_mw-matched.signed_flow_mw
            for k,g in matched.groupby("subsystem_id"):
                audits.append(("flow_reconciliation",y,k+"_paired_rows",len(g)))
                audits.append(("flow_reconciliation",y,k+"_max_abs_difference_mw",float(g.residual.abs().max())))
                audits.append(("flow_reconciliation",y,k+"_mean_signed_difference_mw",float(g.residual.mean())))
            sign_evidence=matched[matched.subsystem_id.isin(["N","NE","SE"])].residual.abs().max()
            if pd.notna(sign_evidence) and sign_evidence>0.05:
                raise ValueError("Convenção de sinais: reconciliação interna excede 0,05 MWmed")
        c.executemany("INSERT INTO etl_quality VALUES (?,?,?,?)",audits)
        c.executescript((root/"sql"/"views.sql").read_text())
        exports = {
            "daily.csv": "SELECT * FROM v_daily WHERE subsystem_id <> 'SIN' ORDER BY date,subsystem_id",
            "national_daily.csv":"SELECT * FROM v_daily WHERE subsystem_id='SIN' ORDER BY date",
            "hourly_profile.csv":"SELECT * FROM v_hourly_profile WHERE subsystem_id<>'SIN' ORDER BY month,subsystem_id,hour",
            "national_hourly_profile.csv":"SELECT * FROM v_hourly_profile WHERE subsystem_id='SIN' ORDER BY month,hour",
            "interchange_daily.csv":"SELECT * FROM v_interchange_daily ORDER BY date,origin,destination",
            "data_quality.csv":"SELECT * FROM etl_quality ORDER BY dataset,year,item",
        }
        for name,query in exports.items():
            pd.read_sql_query(query,c).to_csv(root/"data"/name,index=False,float_format="%.8f")
        count={}
        for table in ["dim_date","dim_subsystem","fact_hourly","fact_interchange_hourly","v_daily","v_hourly_profile","v_interchange_daily"]:
            count[table]=c.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        complete=c.execute("SELECT COUNT(*) FROM v_daily WHERE complete_day=1").fetchone()[0]
        integrity=c.execute("PRAGMA integrity_check").fetchone()[0]
        foreign_keys=c.execute("PRAGMA foreign_key_check").fetchall()
        if integrity!="ok" or foreign_keys:raise ValueError("DB integrity failure")
    temp.replace(db)
    summary = dict(period_start=f"{YEARS[0]}-01-01",period_end=f"{YEARS[-1]}-12-31",
      timezone="Data/hora de referência ONS; nenhum fuso explícito no dicionário. Não convertida.",
      source_licence="CC BY (ONS, atribuição e alterações documentadas)",
      count=count,complete_days_including_sin=complete,db_integrity=integrity,foreign_key_violations=len(foreign_keys),
      source_manifest="data/raw/snapshot_manifest.json",
      sqlite_stage_sha256=sha256(db.read_bytes()),
      sqlite_stage_note="Hash da base elétrica antes da inclusão de tabelas analíticas derivadas em etapas posteriores.",
      exports={n:{"sha256":sha256((root/"data"/n).read_bytes()),"bytes":(root/"data"/n).stat().st_size} for n in exports},
      note="SIN é o agregado da fonte, arquivo separado; não somar com os quatro subsistemas. Sem dados de monitoramento ao vivo.")
    (root/"data"/"data_manifest.json").write_text(json.dumps(summary,ensure_ascii=False,indent=2)+"\n")
    return summary

if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("--download-missing",action="store_true",help="Solicita arquivos oficiais faltantes; hashes existentes são mantidos.")
    args=p.parse_args()
    print(json.dumps(build(allow_download=args.download_missing),ensure_ascii=False,indent=2))
