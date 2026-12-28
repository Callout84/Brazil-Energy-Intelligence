"""Browser-level QA for the standalone historical Energy Control Center."""
from pathlib import Path
import csv, hashlib, io, json, os, tempfile
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parents[1]
INDEX=ROOT/"index.html"
BINARY=os.environ.get("ENERGY_CHROMIUM") or ("/tmp/chromium" if Path("/tmp/chromium").exists() else None)
CHECKS=[]
def check(name,cond,detail=None):
    CHECKS.append({"name":name,"pass":bool(cond),"detail":detail})
    print(name,bool(cond),detail,flush=True)
    if not cond:
        raise AssertionError(name)
def settled(page,view="executive"):
    page.evaluate("ENERGY_APP.whenReady()")
    page.wait_for_function("(v)=>document.documentElement.dataset.activeView===v",arg=view,timeout=60000)
def open_page(context):
    p=context.new_page()
    p.goto(INDEX.as_uri(),wait_until="load",timeout=120000)
    p.wait_for_function("window.ENERGY_APP && document.querySelector('#chart-exec-map').dataset.ready==='true' && document.documentElement.dataset.activeView==='executive'",timeout=120000)
    return p
def goto(p,view):
    p.locator("[data-view="+view+"]").click()
    settled(p,view)
def node_point(p,node="N",chart="chart-exec-map"):
    return p.evaluate("""a=>{const el=document.getElementById(a.chart), t=el.data.find(t=>t.meta?.role==='subsystem'&&t.meta.id===a.node),l=el._fullLayout,b=el.getBoundingClientRect();return [b.left+l.xaxis._offset+l.xaxis.l2p(t.x[0]),b.top+l.yaxis._offset+l.yaxis.l2p(t.y[0])]}""",{"node":node,"chart":chart})
def map_legend_count(p):
    return p.evaluate("document.getElementById('chart-exec-map').data.filter(t=>t.meta?.role==='flow').length")
def save_report():
    (ROOT/"docs/frontend_qa.json").write_text(json.dumps({"html_sha256":hashlib.sha256(INDEX.read_bytes()).hexdigest(),"n_checks":len(CHECKS),"passed":sum(x["pass"] for x in CHECKS),"failed":sum(not x["pass"] for x in CHECKS),"checks":CHECKS},ensure_ascii=False,indent=2)+"\n")

try:
 with sync_playwright() as pw:
    b=pw.chromium.launch(executable_path=BINARY,args=["--no-sandbox","--disable-dev-shm-usage"])
    ctx=b.new_context(viewport={"width":1920,"height":1080},offline=True,accept_downloads=True,device_scale_factor=1)
    p=ctx.new_page();errors=[];requests=[]
    p.on("pageerror",lambda e:errors.append(str(e)))
    p.on("console",lambda m:errors.append(m.text) if m.type=="error" else None)
    p.on("request",lambda r:requests.append(r.url) if r.url.startswith(("http:","https:")) else None)
    p.goto(INDEX.as_uri(),wait_until="load",timeout=120000)
    p.wait_for_function("window.ENERGY_APP && document.querySelector('#chart-exec-map').dataset.ready==='true' && document.documentElement.dataset.activeView==='executive'",timeout=120000)
    summary=p.evaluate("ENERGY_APP.getSummary()")
    check("Executive national direct series and 365 complete days",p.evaluate("ENERGY_APP.getState().region==='SIN'") and summary["valid"]==365 and summary["hours"]==8760,summary["valid"])
    check("National coincident hourly-average peak",abs(summary["peak_load_mw"]-106148.66)<0.001 and summary["peak_date"]=="2025-02-26",summary["peak_load_mw"])
    check("Four vertical KPI sparks and three executive charts",p.locator("#kpi-grid .kpi-card .spark").count()==4 and p.locator("#view-executive .chart[data-ready=true]").count()==3)
    check("Executive Full HD panels fit first viewport",p.locator(".executive-lower").bounding_box()["y"]+p.locator(".executive-lower").bounding_box()["height"]<=1080 and p.evaluate("document.documentElement.scrollWidth<=innerWidth"))
    check("Reference 27 UFs, 4 schematic nodes, 8 observed directions",p.evaluate("document.querySelector('#chart-exec-map').dataset.geometryCount==='27' && document.querySelector('#chart-exec-map').data.filter(t=>t.meta?.role==='subsystem').length===4") and map_legend_count(p)==8)
    p.screenshot(path=str(ROOT/"assets/qa-frontend-desktop.png"))
    # Physical mouse and click on node center.
    xy=node_point(p);p.mouse.move(*xy);p.wait_for_timeout(350)
    hover=" ".join(p.locator("#chart-exec-map .hoverlayer .hovertext").all_text_contents())
    check("Physical mouse node tooltip in flow layer","Norte" in hover and "Geração" in hover,hover)
    p.mouse.click(*xy);settled(p)
    check("Physical map mouse selection synchronizes global filter",p.locator("#region").input_value()=="N" and all(r["subsystem_id"]=="N" for r in p.evaluate("ENERGY_APP.getRows()")))
    p.locator("#reset-filters").click();settled(p)
    # Map legend toggles route and arrow annotations.
    before=map_legend_count(p)
    anns=p.evaluate("document.getElementById('chart-exec-map').layout.annotations.length")
    legend=p.locator("#map-flow-legend .map-flow-toggle").first
    key=legend.get_attribute("data-flow-toggle")
    legend.click();settled(p)
    check("Interactive directional legend hides actual trace and arrow",map_legend_count(p)==before-1 and p.evaluate("document.getElementById('chart-exec-map').layout.annotations.length")==anns-1 and p.locator("[data-flow-toggle='"+key+"']").get_attribute("aria-pressed")=="false")
    p.locator("[data-flow-toggle='"+key+"']").click();settled(p)
    check("Directional legend restores trace and arrow",map_legend_count(p)==before and p.evaluate("document.getElementById('chart-exec-map').layout.annotations.length")==anns)
    orig=p.evaluate("document.getElementById('chart-exec-map')._fullLayout.xaxis.range.slice()")
    p.locator("#map-zoom-in").click();p.wait_for_timeout(250)
    zoom=p.evaluate("document.getElementById('chart-exec-map')._fullLayout.xaxis.range.slice()")
    check("Map zoom narrows axis range",zoom[1]-zoom[0]<orig[1]-orig[0])
    p.locator("#map-reset").click();p.wait_for_timeout(300)
    for mode in ["load","generation","renewable"]:
      p.locator("#map-mode").select_option(mode);settled(p)
      check("Map layer "+mode,map_legend_count(p)==0 and p.evaluate("document.getElementById('chart-exec-map').data.filter(t=>t.meta?.role==='subsystem').length===4"))
    p.locator("#map-mode").select_option("flow");settled(p)
    # Date + scope filters.
    p.locator("#from-month").select_option("2024-01");settled(p)
    p.locator("#to-month").select_option("2024-03");settled(p)
    p.locator("#region").select_option("NE");settled(p)
    rs=p.evaluate("ENERGY_APP.getRows()")
    check("Synchronized 2024 Q1 and NE filters",len(rs)==91 and all("2024-01-01"<=r["date"]<="2024-03-31" and r["subsystem_id"]=="NE" for r in rs),len(rs))
    with p.expect_download(timeout=30000) as d:p.locator("#download-csv").click()
    raw=Path(d.value.path()).read_text(encoding="utf-8-sig")
    parsed=list(csv.DictReader(io.StringIO(raw)))
    check("Real CSV export exact scope",len(parsed)==len(rs) and parsed[0]["subsystem_id"]=="NE" and parsed[-1]["date"]=="2024-03-31",len(parsed))
    with p.expect_download(timeout=30000) as d:p.locator("[data-chart=chart-exec-map]").click()
    check("Real map PNG download",Path(d.value.path()).read_bytes()[:8]==b"\x89PNG\r\n\x1a\n")
    goto(p,"matrix")
    check("Matrix module renders three charts",p.locator("#view-matrix .chart[data-ready=true]").count()==3)
    tr=p.locator("#chart-matrix-time .legendtoggle").first;tr.click();p.wait_for_timeout(650)
    check("Plotly source legend hides series",p.evaluate("document.getElementById('chart-matrix-time').data.filter(t=>t.visible==='legendonly').length===1"))
    tr.click();p.wait_for_timeout(650)
    check("Plotly source legend restores series",p.evaluate("document.getElementById('chart-matrix-time').data.filter(t=>t.visible==='legendonly').length===0"))
    goto(p,"demand")
    check("Demand module has time, heatmap and peak charts",p.locator("#view-demand .chart[data-ready=true]").count()==3 and p.evaluate("document.getElementById('chart-demand-heat').data[0].z.length===3"))
    with p.expect_download(timeout=30000) as d:p.locator("[data-chart=chart-demand-heat]").click()
    check("Heatmap PNG export",Path(d.value.path()).read_bytes()[:8]==b"\x89PNG\r\n\x1a\n")
    goto(p,"territory")
    check("Territory module map + flow chart and one scoped row",p.locator("#view-territory .chart[data-ready=true]").count()==2 and p.locator("#territory-table tbody tr").count()==1)
    goto(p,"forecast")
    check("Individual experimental marginal band",p.evaluate("document.getElementById('chart-forecast-time').data.some(t=>t.name==='Faixa experimental')") and "31/12/2025" in p.locator("#forecast-band-note").inner_text())
    p.locator("#region").select_option("SIN");settled(p,"forecast")
    check("National forecast sum has no invalid aggregated band",p.evaluate("!document.getElementById('chart-forecast-time').data.some(t=>t.name==='Faixa experimental')"))
    goto(p,"climate");check("Climate limited to matched local sample and three filtered months",p.locator("#chart-climate-scatter").get_attribute("data-ready")=="true" and "n=3 meses" in p.locator("#climate-note").inner_text())
    p.locator("#region").select_option("N");settled(p,"climate")
    check("Unavailable climate scope explicit, no fabricated chart",p.locator("#chart-climate-scatter").get_attribute("data-ready")=="false" and "Sem meses comparáveis" in p.locator("#chart-climate-scatter").inner_text())
    goto(p,"simulator")
    p.locator("#sim-demand").fill("10");p.locator("#sim-thermal").fill("40");p.locator("#sim-wind").fill("25");p.wait_for_timeout(450)
    scen=p.evaluate("ENERGY_APP.getScenario()")
    check("Simulator slider response and energy preservation",scen["inputs"]["demandChangePct"]==10 and scen["inputs"]["thermalReplacementPct"]==40 and scen["inputs"]["windSharePct"]==25 and abs(scen["outputs"]["scenario"]["generation_mwh"]-scen["outputs"]["baseline"]["generation_mwh"])<.01)
    with p.expect_download(timeout=30000) as d:p.locator("#sim-export").click()
    check("Scenario JSON export exact",json.loads(Path(d.value.path()).read_text())==scen)
    p.screenshot(path=str(ROOT/"assets/qa-frontend-simulator.png"))
    goto(p,"governance")
    check("Governance states origin, coverage, author and no telemetry","ONS" in p.locator("#governance-source").inner_text() and "Horas observadas" in p.locator("#governance-coverage").inner_text() and "Hewerson Francelino" in p.locator("#view-governance").inner_text())
    goto(p,"executive")
    p.locator("#reset-filters").click();settled(p)
    p.locator("#collapse-menu").click();p.wait_for_timeout(350)
    check("Expandable compact sidebar",not p.locator("#app").evaluate("e=>e.classList.contains('collapsed')"))
    p.locator("#collapse-menu").click();p.wait_for_timeout(350)
    check("Sidebar compact restore",p.locator("#app").evaluate("e=>e.classList.contains('collapsed')"))
    check("No external network requests in offline desktop",len(requests)==0,requests)
    check("No JS/browser console errors",len(errors)==0,errors)
    ctx.close()
    for w,h in [(1280,720),(768,1024)]:
      c=b.new_context(viewport={"width":w,"height":h},offline=True);q=open_page(c)
      check(f"{w}×{h} no horizontal overflow",q.evaluate("document.documentElement.scrollWidth<=innerWidth"))
      if w==1280:
        mix_visibility=q.evaluate("""()=>{const box=document.querySelector('.map-context'),r=box.getBoundingClientRect(),rows=[...document.querySelectorAll('#exec-mix .mix-item')]; return {allVisible:rows.length===4&&rows.every(e=>e.getBoundingClientRect().bottom<=r.bottom+1),count:rows.length,clientHeight:box.clientHeight,scrollHeight:box.scrollHeight}}""")
        check("Compact desktop map composition shows all four source rows",mix_visibility["allVisible"],mix_visibility)
        q.screenshot(path=str(ROOT/"assets/qa-frontend-1280.png"))
      goto(q,"matrix")
      check(f"{w}×{h} module no overflow",q.evaluate("document.documentElement.scrollWidth<=innerWidth"))
      c.close()
    mobile=b.new_context(viewport={"width":390,"height":844},offline=True,is_mobile=True,has_touch=True,device_scale_factor=1)
    q=open_page(mobile);me=[];q.on("pageerror",lambda e:me.append(str(e)))
    check("Mobile no horizontal overflow",q.evaluate("document.documentElement.scrollWidth<=innerWidth"))
    q.screenshot(path=str(ROOT/"assets/qa-frontend-mobile.png"))
    # Scroll to ensure physical node coordinates fall into the viewport.
    q.locator("#chart-exec-map").scroll_into_view_if_needed();q.wait_for_timeout(350)
    xy=node_point(q);q.touchscreen.tap(*xy);q.wait_for_timeout(350)
    hv=" ".join(q.locator("#chart-exec-map .hoverlayer .hovertext").all_text_contents())
    check("Physical touchscreen node detail", "Norte" in hv and "Geração" in hv,hv)
    # Tap again: selection through map, with accessible node buttons as fallback.
    q.touchscreen.tap(*xy);settled(q)
    check("Physical second touch selects node",q.locator("#region").input_value()=="N")
    q.locator("#mobile-menu").click();check("Mobile drawer opens",q.locator("#app").evaluate("e=>e.classList.contains('drawer-open')"))
    goto(q,"simulator")
    check("Mobile simulator no overflow",q.evaluate("document.documentElement.scrollWidth<=innerWidth"))
    q.locator("#sim-demand").fill("20");q.wait_for_timeout(300)
    check("Mobile simulator slider and no JS errors",q.evaluate("ENERGY_APP.getScenario().inputs.demandChangePct===20") and not me,me)
    q.screenshot(path=str(ROOT/"assets/qa-frontend-mobile-simulator.png"))
    mobile.close();b.close()
finally:
 save_report()
