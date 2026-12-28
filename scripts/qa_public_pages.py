"""Verify Electric Aurora public deployment without authentication or data changes."""
from pathlib import Path
import csv,hashlib,io,json,os,urllib.request,time
from PIL import Image
from playwright.sync_api import sync_playwright
ROOT=Path(__file__).resolve().parents[1]
BASE="https://callout84.github.io/Brazil-Energy-Intelligence/"
PROXY=os.environ.get("HTTPS_PROXY")
BINARY=os.environ.get("ENERGY_CHROMIUM") or ("/tmp/chromium" if Path("/tmp/chromium").exists() else None)
REPORT=[]
def digest(x):return hashlib.sha256(x).hexdigest()
def fetch(rel):
    req=urllib.request.Request(BASE+rel+"?qa="+str(int(time.time())),headers={"User-Agent":"BEI-public-validation","Cache-Control":"no-cache"})
    with urllib.request.urlopen(req,timeout=60) as r:return r.status,r.read()
def check(name,cond,detail=None):
    REPORT.append({"name":name,"pass":bool(cond),"detail":detail});print(name,bool(cond),detail,flush=True)
    if not cond:raise AssertionError(name)
status,body=fetch("")
check("Public HTTPS HTML 200 and SHA-256 identical to validated release",status==200 and digest(body)==digest((ROOT/"index.html").read_bytes()),{"bytes":len(body),"sha256":digest(body)})
for asset in ["assets/cover.png","assets/demo.gif"]:
    status,b=fetch(asset)
    with Image.open(io.BytesIO(b)) as im:
        size=im.size;frames=getattr(im,"n_frames",1);im.seek(frames-1);im.load()
    check(asset+" exact and decodable",status==200 and digest(b)==digest((ROOT/asset).read_bytes()),{"size":size,"frames":frames})
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=BINARY,args=["--no-sandbox","--disable-dev-shm-usage","--disable-gpu"],**({"proxy":{"server":PROXY}} if PROXY else {}))
    ctx=b.new_context(viewport={"width":1920,"height":1080},accept_downloads=True,ignore_https_errors=bool(PROXY))
    assert ctx.cookies()==[]
    page=ctx.new_page();errors=[];page.on("pageerror",lambda e:errors.append(str(e)))
    r=page.goto(BASE,wait_until="load",timeout=120000)
    page.wait_for_function("window.ENERGY_APP && document.querySelector('#chart-exec-map').dataset.ready==='true'",timeout=120000)
    def settled(view="executive"):
        page.evaluate("ENERGY_APP.whenReady()");page.wait_for_function("(v)=>document.documentElement.dataset.activeView===v",arg=view)
    summary=page.evaluate("ENERGY_APP.getSummary()")
    check("Unauthenticated Chromium shows verified SIN 2025 KPIs and coincident peak",r.status==200 and summary["valid"]==365 and summary["hours"]==8760 and abs(summary["peak_load_mw"]-106148.66)<.001,{"peak_mwmed":summary["peak_load_mw"],"days":summary["valid"]})
    check("Electric Aurora CSS theme and four source colors",page.evaluate("""() => {let s=getComputedStyle(document.documentElement);return ['hydro','wind','solar','thermal'].map(k=>s.getPropertyValue('--'+k).trim().toUpperCase()).join(',')==='#22D3EE,#A78BFA,#FBBF24,#FB923C'}"""))
    check("Map contains four nodes and eight observed directions",page.evaluate("document.querySelector('#chart-exec-map').data.filter(t=>t.meta?.role==='subsystem').length===4 && document.querySelector('#chart-exec-map').data.filter(t=>t.meta?.role==='flow').length===8"))
    toggle=page.locator("#map-flow-legend .map-flow-toggle").first;key=toggle.get_attribute("data-flow-toggle")
    toggle.click();settled();hidden=page.evaluate("document.querySelector('#chart-exec-map').data.filter(t=>t.meta?.role==='flow').length")
    page.locator("[data-flow-toggle='"+key+"']").click();settled();restored=page.evaluate("document.querySelector('#chart-exec-map').data.filter(t=>t.meta?.role==='flow').length")
    check("Interactive map legend hides and restores direction",hidden==7 and restored==8)
    page.locator("#from-month").select_option("2024-01");settled();page.locator("#to-month").select_option("2024-03");settled();page.locator("#region").select_option("NE");settled()
    rows=page.evaluate("ENERGY_APP.getRows()")
    with page.expect_download(timeout=30000) as event:page.locator("#download-csv").click()
    parsed=list(csv.DictReader(io.StringIO(Path(event.value.path()).read_text(encoding="utf-8-sig"))))
    check("Synchronized filters and actual CSV",len(rows)==len(parsed)==91 and all(r["subsystem_id"]=="NE" for r in parsed),{"rows":len(parsed),"columns":len(parsed[0])})
    page.locator("#quick-open").click();settled("simulator");page.locator("#sim-demand").fill("10");page.locator("#sim-thermal").fill("40");page.wait_for_timeout(250);sc=page.evaluate("ENERGY_APP.getScenario()")
    check("Interactive simulator preserves generation under substitution",sc["inputs"]["demandChangePct"]==10 and sc["inputs"]["thermalReplacementPct"]==40 and abs(sc["outputs"]["baseline"]["generation_mwh"]-sc["outputs"]["scenario"]["generation_mwh"])<.01)
    for view in ["matrix","demand","territory","forecast","climate","governance"]:
        page.locator("[data-view="+view+"]").click();settled(view)
    check("All 8 modules traversed without JavaScript errors",not errors,errors)
    ctx.close()
    mobile=b.new_context(viewport={"width":390,"height":844},has_touch=True,is_mobile=True,ignore_https_errors=bool(PROXY))
    mp=mobile.new_page();me=[];mp.on("pageerror",lambda e:me.append(str(e)));response=mp.goto(BASE,wait_until="load",timeout=120000);mp.wait_for_function("window.ENERGY_APP && document.querySelector('#chart-exec-map').dataset.ready==='true'",timeout=120000)
    check("Public mobile view without horizontal overflow",response.status==200 and mp.evaluate("document.documentElement.scrollWidth<=innerWidth") and not me,me)
    mobile.close();b.close()
(ROOT/"docs/public_pages_qa.json").write_text(json.dumps({"url":BASE,"public_session":True,"html_sha256":digest(body),"passed":sum(x["pass"] for x in REPORT),"failed":sum(not x["pass"] for x in REPORT),"checks":REPORT},ensure_ascii=False,indent=2)+"\n")
