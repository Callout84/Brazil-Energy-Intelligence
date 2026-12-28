"""Release integrity: exact SQLite snapshots, embedded JSON, Excel and real geography."""
import json,re,sqlite3,hashlib
from pathlib import Path
import pandas as pd
import numpy as np
import pytest
from openpyxl import load_workbook
ROOT=Path(__file__).resolve().parents[1];DATA=ROOT/"data"
UI=["daily","national_daily","hourly_profile","national_hourly_profile","interchange_daily","forecast_daily","forecast_metrics","climate"]
@pytest.fixture(scope="module")
def connection():
    with sqlite3.connect((DATA/"energy.sqlite").resolve().as_uri()+"?mode=ro",uri=True) as c:yield c
@pytest.fixture(scope="module")
def payload():
    s=(ROOT/"index.html").read_text()
    m=re.search(r"window\.ENERGY_DATA\s*=\s*(\{.*?\})\s*;?\s*</script>",s,re.S)
    assert m,"Embedded payload not found"
    return json.loads(m.group(1))
@pytest.mark.parametrize("k",UI)
def test_payload_matches_sqlite(connection,payload,k):
    expected=pd.read_sql_query(f"SELECT * FROM analytics_{k} ORDER BY rowid",connection)
    actual=pd.DataFrame(payload[k])
    pd.testing.assert_frame_equal(expected,actual,check_dtype=False,check_exact=False,atol=1e-6,rtol=1e-9)
@pytest.mark.parametrize("k",UI+["forecast_backtest"])
def test_csv_matches_sqlite(connection,k):
    expected=pd.read_sql_query(f"SELECT * FROM analytics_{k} ORDER BY rowid",connection)
    data=pd.read_csv(DATA/f"{k}.csv",dtype={"date":str,"month":str,"subsystem_id":str,"origin":str,"destination":str})
    pd.testing.assert_frame_equal(expected,data,check_dtype=False,check_exact=False,atol=1e-6,rtol=1e-9)
def test_no_double_count(payload):
    r=pd.DataFrame(payload["daily"]);n=pd.DataFrame(payload["national_daily"])
    assert set(r.subsystem_id)=={"N","NE","SE","S"} and set(n.subsystem_id)=={"SIN"}
    assert len(r)==4384 and len(n)==1096
    assert r.complete_day.eq(1).all() and n.complete_day.eq(1).all()
    # National reported coincident peak is not the sum of individual peaks.
    national=n[n.date.str.startswith("2025")]
    assert np.isclose(national.peak_load_mw.max(),106148.66,atol=.01)
    assert np.isclose(national.load_mwh.sum(),697374027.37,atol=1)
def test_geography(payload):
    g=json.loads((ROOT/"assets/brazil_uf_display.geojson").read_text())
    assert payload["geojson"]==g and len(g["features"])==27
    a=json.loads((DATA/"geography_audit.json").read_text())
    assert a["outline_valid"] and a["repaired_ufs"]==["GO"]
    assert hashlib.sha256((ROOT/"assets/brazil_uf_display.geojson").read_bytes()).hexdigest()==a["display_sha256"]
def test_no_external_scripts():
    s=(ROOT/"index.html").read_text()
    assert not re.search(r'<script[^>]+src\s*=\s*["\']https?://',s,re.I)
    for marker in ["__CSS__","__PLOTLY__","__DATA__","__SIMULATOR__","__APP__"]:assert marker not in s
def test_excel(connection):
    w=load_workbook(DATA/"Brazil_Energy_Intelligence.xlsx",read_only=True,data_only=True)
    for k in UI+["forecast_backtest"]:
        n=connection.execute(f"SELECT COUNT(*) FROM analytics_{k}").fetchone()[0]
        cols=[r[1] for r in connection.execute(f"PRAGMA table_info(analytics_{k})")]
        assert w[k].max_row==n+1 and list(next(w[k].values))==cols
    w.close()
def test_hash_manifest():
    m=json.loads((ROOT/"docs/v1_1_build_manifest.json").read_text())
    for path,value in m["hashes"].items():assert hashlib.sha256((ROOT/path).read_bytes()).hexdigest()==value,path
    assert m["source"]=="ONS historical real" and m["cutoff"]=="2025-12-31"
