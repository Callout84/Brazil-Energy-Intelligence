from pathlib import Path
import gzip
import hashlib
import json
import sqlite3
import numpy as np
import pandas as pd
import pytest

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"data"

@pytest.fixture(scope="module")
def db():
    with sqlite3.connect((DATA/"energy.sqlite").resolve().as_uri()+"?mode=ro",uri=True) as c:
        yield c

def test_integrity(db):
    assert db.execute("PRAGMA integrity_check").fetchone()==("ok",)
    assert db.execute("PRAGMA foreign_key_check").fetchall()==[]

def test_fact_counts_and_daily_coverage(db):
    assert db.execute("SELECT COUNT(*) FROM fact_hourly").fetchone()[0]==131520
    assert db.execute("SELECT COUNT(*) FROM fact_hourly WHERE subsystem_id<>'SIN'").fetchone()[0]==105216
    assert db.execute("SELECT COUNT(*) FROM fact_interchange_hourly").fetchone()[0]==105216
    assert db.execute("SELECT COUNT(*) FROM dim_date").fetchone()[0]==1096
    assert db.execute("SELECT COUNT(*) FROM dim_date WHERE date='2024-02-29'").fetchone()[0]==1
    assert db.execute("SELECT COUNT(*) FROM v_daily WHERE observed_hours=expected_hours AND complete_day=1").fetchone()[0]==5480
    assert db.execute("SELECT COUNT(*) FROM v_interchange_daily WHERE complete_day=1").fetchone()[0]==8768

def test_hourly_unique_and_nonnegative_values(db):
    q=db.execute("""SELECT COUNT(*) FROM fact_hourly WHERE load_mw IS NULL OR hydro_mw IS NULL OR thermal_mw IS NULL
 OR wind_mw IS NULL OR solar_mw IS NULL OR load_mw<0 OR hydro_mw<0 OR thermal_mw<0 OR wind_mw<0 OR solar_mw<0""")
    assert q.fetchone()[0]==0
    assert db.execute("SELECT COUNT(*) FROM fact_interchange_hourly WHERE signed_flow_mw IS NULL").fetchone()[0]==0
    assert not db.execute("SELECT timestamp,subsystem_id FROM fact_hourly GROUP BY timestamp,subsystem_id HAVING COUNT(*)>1").fetchall()
    assert not db.execute("SELECT date,subsystem_id FROM fact_hourly GROUP BY date,subsystem_id HAVING COUNT(*)<>24").fetchall()

def test_snapshot_hashes():
    m=json.loads((DATA/"raw/snapshot_manifest.json").read_text())
    assert len(m)==10
    for name,i in m.items():
        path=DATA/"raw"/name
        raw=path.read_bytes() if path.exists() else gzip.decompress(path.with_suffix(path.suffix+".gz").read_bytes())
        assert len(raw)==i["size_bytes"]
        assert hashlib.sha256(raw).hexdigest()==i["raw_sha256"]

@pytest.mark.parametrize(("name","query"), [
    ("daily.csv","SELECT * FROM v_daily WHERE subsystem_id<>'SIN' ORDER BY date,subsystem_id"),
    ("national_daily.csv","SELECT * FROM v_daily WHERE subsystem_id='SIN' ORDER BY date"),
    ("hourly_profile.csv","SELECT * FROM v_hourly_profile WHERE subsystem_id<>'SIN' ORDER BY month,subsystem_id,hour"),
    ("national_hourly_profile.csv","SELECT * FROM v_hourly_profile WHERE subsystem_id='SIN' ORDER BY month,hour"),
    ("interchange_daily.csv","SELECT * FROM v_interchange_daily ORDER BY date,origin,destination"),
])
def test_sql_csv_exact_with_rounding(db,name,query):
    a=pd.read_sql_query(query,db)
    b=pd.read_csv(DATA/name)
    pd.testing.assert_frame_equal(a,b,check_dtype=False,check_exact=False,rtol=1e-12,atol=1e-8)

def test_daily_derived_against_hourly_independent(db):
    hourly=pd.read_sql_query("SELECT * FROM fact_hourly",db)
    power_cols=["load","hydro","thermal","wind","solar"]
    series=[c+"_mw" for c in power_cols]
    expected=hourly.groupby(["date","subsystem_id"],sort=True)[series].sum().rename(columns={x:x+"h" for x in series})
    daily=pd.read_sql_query("SELECT * FROM v_daily",db).set_index(["date","subsystem_id"]).sort_index()
    for col in expected.columns:
        np.testing.assert_allclose(daily[col],expected[col],atol=1e-8,rtol=1e-12)
    np.testing.assert_allclose(daily.generation_mwh,daily[[p+"_mwh" for p in power_cols[1:]]].sum(axis=1),atol=1e-8)
    np.testing.assert_allclose(daily.load_mean_mw,daily.load_mwh/24,atol=1e-10)
    peak=hourly.sort_values(["load_mw","hour"],ascending=[False,True]).drop_duplicates(["date","subsystem_id"]).set_index(["date","subsystem_id"]).sort_index()
    np.testing.assert_allclose(daily.peak_load_mw,peak.load_mw,atol=1e-10)
    np.testing.assert_array_equal(daily.peak_hour,peak.hour)

def test_national_coincedence_and_source_rollup(db):
    a=pd.read_sql_query("SELECT timestamp,subsystem_id,load_mw,hydro_mw,thermal_mw,wind_mw,solar_mw FROM fact_hourly",db)
    cols=["load_mw","hydro_mw","thermal_mw","wind_mw","solar_mw"]
    regional=a[a.subsystem_id!="SIN"].groupby("timestamp")[cols].sum()
    national=a[a.subsystem_id=="SIN"].set_index("timestamp")[cols].sort_index()
    np.testing.assert_allclose(regional,national,atol=.006,rtol=0)
    # Peaks happen at different times; the published national peak is concurrent.
    pk=db.execute("SELECT date,peak_load_mw,peak_hour FROM v_daily WHERE subsystem_id='SIN' ORDER BY peak_load_mw DESC LIMIT 1").fetchone()
    assert pk==("2025-02-26",106148.66,14)

def test_interchange_direction_and_sum(db):
    f=pd.read_sql_query("SELECT date,origin,destination,signed_flow_mw FROM fact_interchange_hourly",db)
    positive=f.assign(flow_mwh=f.signed_flow_mw.clip(lower=0))
    reverse=pd.DataFrame({"date":f.date,"origin":f.destination,"destination":f.origin,"flow_mwh":(-f.signed_flow_mw).clip(lower=0)})
    expected=pd.concat([positive[["date","origin","destination","flow_mwh"]],reverse]).groupby(["date","origin","destination"]).flow_mwh.sum().sort_index()
    actual=pd.read_sql_query("SELECT * FROM v_interchange_daily",db).set_index(["date","origin","destination"]).sort_index().flow_mwh
    np.testing.assert_allclose(actual,expected,atol=1e-8,rtol=1e-12)
    assert np.all(actual>=0)
    assert np.isclose(actual.sum(),np.abs(f.signed_flow_mw).sum(),rtol=1e-12)

def test_verified_sign_and_south_residual(db):
    # Independent SQL, compare signed domestic exports vs source net exchange.
    rows=db.execute("""
        WITH signed AS (
          SELECT timestamp,origin AS subsystem_id,signed_flow_mw AS mw FROM fact_interchange_hourly
          UNION ALL SELECT timestamp,destination,-signed_flow_mw FROM fact_interchange_hourly
        ), net AS (SELECT timestamp,subsystem_id,SUM(mw) AS domestic FROM signed GROUP BY timestamp,subsystem_id)
        SELECT n.subsystem_id,COUNT(*),MAX(ABS(n.domestic-f.net_interchange_mw))
        FROM net n JOIN fact_hourly f USING (timestamp,subsystem_id) GROUP BY 1""").fetchall()
    assert {r[0] for r in rows}=={"N","NE","SE","S"}
    for sid,count,error in rows:
        assert count==26304
        if sid=="S": assert error>1000  # International exchanges not in domestic file; never force reconcile.
        else: assert error<1e-6

def test_missing_day_has_no_invented_energy():
    # In-memory fixture: one actual hour, remaining 23 absent. This is a unit test, not a real observation.
    with sqlite3.connect(":memory:") as c:
        c.executescript((ROOT/"sql"/"schema.sql").read_text())
        c.execute("INSERT INTO dim_subsystem VALUES ('N','Norte',0)")
        c.execute("INSERT INTO dim_date VALUES ('2025-01-01','2025-01',2025,2,24)")
        c.execute("INSERT INTO fact_hourly VALUES ('2025-01-01 00:00:00','2025-01-01',0,'N',1,2,3,4,5,6,'fixture')")
        c.executescript((ROOT/"sql"/"views.sql").read_text())
        row=c.execute("SELECT observed_hours,load_mwh,hydro_mwh,generation_mwh,peak_load_mw,complete_day FROM v_daily").fetchone()
        assert row==(1,None,None,None,None,0)

def test_manifest_exports_integrity():
    m=json.loads((DATA/"data_manifest.json").read_text())
    for name,x in m["exports"].items():
        b=(DATA/name).read_bytes()
        assert len(b)==x["bytes"]
        assert hashlib.sha256(b).hexdigest()==x["sha256"]
