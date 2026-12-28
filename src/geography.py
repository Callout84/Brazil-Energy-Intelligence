"""Validate the public-domain reference boundaries using GeoPandas.
No geographical assignment of ONS subsystem totals to UFs is inferred.
"""
from pathlib import Path
import json,hashlib
import geopandas as gpd

ROOT=Path(__file__).resolve().parents[1]
def validate_geography():
    path=ROOT/"assets/brazil_uf.geojson"
    g=gpd.read_file(path)
    assert g.crs is not None and g.crs.to_epsg()==4326,g.crs
    assert len(g)==27 and g.uf.nunique()==27
    assert set(g.geometry.geom_type)<={"Polygon","MultiPolygon"}
    assert not g.geometry.is_empty.any()
    invalid=int((~g.geometry.is_valid).sum())
    if invalid:
        # Only repair a derived copy for geographic validation; never modify input.
        repaired=g.geometry.make_valid()
        assert repaired.is_valid.all()
    else:repaired=g.geometry
    display=g.copy();display.geometry=repaired
    assert display.geometry.is_valid.all()
    target=ROOT/"assets/brazil_uf_display.geojson"
    # GeoPandas GeoJSON serializer; repaired topology only, never operational data.
    target.write_text(display.to_json(drop_id=True,ensure_ascii=False),encoding="utf-8")
    outline=repaired.union_all()
    assert not outline.is_empty and outline.is_valid
    bounds=[float(x) for x in outline.bounds]
    assert -76<bounds[0]<-72 and -35<bounds[1]<-32 and -35<bounds[2]<-28 and 4<bounds[3]<7,bounds
    result={"source":"Natural Earth Admin-1 1:10m","license":"public domain","uf_count":27,"crs":"EPSG:4326","geometry_invalid_input":invalid,"outline_valid":bool(outline.is_valid),"display_sha256":hashlib.sha256(target.read_bytes()).hexdigest(),"repaired_ufs":[str(x) for x in g.loc[~g.geometry.is_valid,"uf"]],"bounds":bounds,"sha256":hashlib.sha256(path.read_bytes()).hexdigest(),"role":"Reference outline only; no energy totals assigned to states."}
    (ROOT/"data/geography_audit.json").write_text(json.dumps(result,ensure_ascii=False,indent=2)+"\n")
    return result
if __name__=="__main__":print(json.dumps(validate_geography(),ensure_ascii=False))
