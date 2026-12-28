import hashlib,json,re
from pathlib import Path
import pytest
ROOT=Path(__file__).resolve().parents[1]
ORIG=json.loads((ROOT/"docs/v1_checkpoint.json").read_text())["original_files"]
PROTECTED={k:v for k,v in ORIG.items() if k.startswith(("data/","sql/","src/","vendor/")) or k in ("assets/brazil_uf.geojson","assets/brazil_uf_display.geojson","frontend/simulator.js")}
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def canon(v):return hashlib.sha256(json.dumps(v,ensure_ascii=False,sort_keys=True,separators=(",",":"),allow_nan=False).encode()).hexdigest()
@pytest.mark.parametrize("path",sorted(PROTECTED))
def test_protected_checkpoint(path):assert sha(ROOT/path)==PROTECTED[path]
def test_analytical_payload_exact():
    html=(ROOT/"index.html").read_text();m=re.search(r"window\.ENERGY_DATA\s*=\s*(\{.*?\})\s*;?\s*</script>",html,re.S);assert m
    D=json.loads(m.group(1));expected=json.loads((ROOT/"docs/v1_payload_hashes.json").read_text())
    assert {k:canon(v) for k,v in D.items() if k!="meta"}=={k:v for k,v in expected.items() if k!="meta"}
    meta=D["meta"];assert meta.pop("theme")=="Electric Aurora";assert meta["version"]=="1.1";meta["version"]="1.0";assert canon(meta)==expected["meta"]
def test_build_manifest():
    m=json.loads((ROOT/"docs/v1_1_build_manifest.json").read_text());assert m["immutable_sha256"]==PROTECTED
    assert m["no_etl_or_model_fit"] and m["readonly_sqlite"] and m["html_sha256"]==sha(ROOT/"index.html")
