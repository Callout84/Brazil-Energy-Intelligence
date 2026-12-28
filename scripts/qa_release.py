"""Independent verification of the release HTML, using authoritative ONS SQLite views.

Run with Python 3.11+, playwright and Chromium installed. Screenshots and
structured results are written to assets/qa-* and docs/browser_qa.json.
"""
from pathlib import Path
import csv,hashlib,io,json,math,os,sqlite3,traceback,zipfile
from collections import defaultdict
from playwright.sync_api import sync_playwright,TimeoutError as PWTimeoutError

ROOT=Path(__file__).resolve().parents[1]
DB=ROOT/'data/energy.sqlite'
HTML=ROOT/'index.html'
CHROMIUM=os.environ.get('ENERGY_CHROMIUM') or ('/tmp/chromium' if Path('/tmp/chromium').exists() else None)
SUBSYSTEMS={'N','NE','SE','S'}
views=['executive','matrix','demand','territory','forecast','climate','simulator','governance']
cols=['load_mwh','generation_mwh','hydro_mwh','thermal_mwh','wind_mwh','solar_mwh']
results=[];errors=[];remote=[];console_errors=[]
conn=sqlite3.connect(DB.resolve().as_uri()+'?mode=ro',uri=True)
conn.row_factory=sqlite3.Row
def query(sql,params=()):
    return [dict(r) for r in conn.execute(sql,params)]
def scalar(sql,params=()):
    return conn.execute(sql,params).fetchone()[0]
def check(label,fun):
    try:
        detail=fun()
        if detail is False: raise AssertionError('returned False')
        results.append({'name':label,'pass':True,'detail':detail})
        print('PASS',label,detail,flush=True)
    except Exception as e:
        results.append({'name':label,'pass':False,'detail':f'{type(e).__name__}: {e}'})
        print('FAIL',label,type(e).__name__,str(e),flush=True)
def truth(cond,msg='check failed'):
    if not cond:raise AssertionError(msg)
def approx(a,b,atol=1e-6,rtol=1e-8):
    truth(math.isclose(float(a),float(b),abs_tol=atol,rel_tol=rtol),f'{a!r} != {b!r}')
def ready(p,view='executive',chart_ids=()):
    p.wait_for_function('(v)=>document.documentElement.dataset.activeView===v',arg=view,timeout=15000)
    for id in chart_ids:p.wait_for_function('(id)=>{const e=document.getElementById(id);return e&&Array.isArray(e.data)&&e.data.length>0&&e._fullLayout}',arg=id,timeout=15000)
    p.wait_for_timeout(180)
def nav(p,view,chart_ids=()):
    if p.locator('#mobile-menu').is_visible() and p.locator('#mobile-menu').get_attribute('aria-expanded')!='true':p.locator('#mobile-menu').click()
    p.locator('[data-view="'+view+'"]').click()
    ready(p,view,chart_ids)
def scope(p):
    return p.locator('#region').input_value()
def months(p):return [p.locator('#from-month').input_value(),p.locator('#to-month').input_value()]
def dbrows(p,force=None):
    start,end=months(p); selected=force or scope(p)
    sid=selected if selected in SUBSYSTEMS else 'SIN'
    return query(
       'SELECT * FROM v_daily WHERE subsystem_id=? AND substr(date,1,7) BETWEEN ? AND ? AND complete_day=1 ORDER BY date',(sid,start,end))
def aggs(rows):
    truth(bool(rows),'no complete daily rows')
    out={c:sum(r[c] for r in rows) for c in cols}
    out['peak_load_mw']=max(r['peak_load_mw'] for r in rows)
    out['renewable_pct']=100*(out['hydro_mwh']+out['wind_mwh']+out['solar_mwh'])/out['generation_mwh']
    out['days']=len(rows)
    return out
def domchart(p,id):
    return p.locator('#'+id).evaluate("""e=>({data:e.data.map(t=>({name:t.name??null,type:t.type,x:t.x,y:t.y,z:t.z,values:t.values,labels:t.labels,meta:t.meta,customdata:t.customdata,visible:t.visible,hovertemplate:t.hovertemplate,mode:t.mode,fill:t.fill,line:t.line,marker:t.marker})),layout:{xaxis:e._fullLayout.xaxis?.range,yaxis:e._fullLayout.yaxis?.range,ytitle:e._fullLayout.yaxis?.title?.text,xtitle:e._fullLayout.xaxis?.title?.text}})""")
def current_options(p,id):
    return p.locator('#'+id+' option').evaluate_all('els=>els.map(e=>({value:e.value,text:e.textContent}))')
def select_period(p,start,end,region=None):
    # Reset before moving bounds; this also exercises original period constraints.
    p.locator('#reset-filters').click();p.wait_for_timeout(150)
    p.locator('#to-month').select_option(end);p.wait_for_timeout(180)
    p.locator('#from-month').select_option(start);p.wait_for_timeout(180)
    if region is not None:p.locator('#region').select_option(region)
    p.wait_for_timeout(450)
def records(download):
    path=download.path();raw=Path(path).read_text(encoding='utf-8-sig')
    try: dialect=csv.Sniffer().sniff(raw[:4096],delimiters=';,\t')
    except csv.Error:dialect=csv.excel
    return list(csv.DictReader(io.StringIO(raw),dialect=dialect)),raw
def download(p,selector,timeout=30000):
    with p.expect_download(timeout=timeout) as d:p.locator(selector).click()
    return d.value
def overflow(p):
    return p.evaluate('({scroll:document.documentElement.scrollWidth,width:innerWidth,body:document.body.scrollWidth})')
def page_setup(context):
    p=context.new_page()
    p.on('pageerror',lambda e:errors.append(str(e)))
    p.on('console',lambda m:console_errors.append(m.text) if m.type=='error' else None)
    p.on('request',lambda r:remote.append(r.url) if r.url.startswith(('http://','https://')) else None)
    p.goto(HTML.as_uri(),wait_until='load',timeout=120000)
    ready(p,'executive',['chart-exec-map','chart-exec-trend','chart-exec-mix'])
    return p
def source_integrity():
    truth(scalar('PRAGMA integrity_check')=='ok')
    truth(not query('PRAGMA foreign_key_check'))
    truth(scalar('SELECT COUNT(*) FROM fact_hourly')==131520)
    truth(scalar('SELECT COUNT(*) FROM fact_interchange_hourly')==105216)
    truth(scalar('SELECT COUNT(*) FROM v_daily WHERE complete_day=1')==5480)
    truth(scalar("SELECT COUNT(*) FROM v_daily WHERE subsystem_id='SIN'")==1096)
    truth(scalar("SELECT COUNT(*) FROM v_daily WHERE subsystem_id!='SIN'")==4384)
    peak=query("SELECT date,peak_hour,peak_load_mw FROM v_daily WHERE subsystem_id='SIN' ORDER BY peak_load_mw DESC LIMIT 1")[0]
    approx(peak['peak_load_mw'],106148.66,.01)
    truth(peak['date']=='2025-02-26' and peak['peak_hour']==14,str(peak))
    return {'source':'ONS','regional_daily':4384,'national_daily':1096,'peak':peak}
def controls(p):
    start,end=months(p);regions=current_options(p,'region')
    ms=current_options(p,'from-month')
    truth(len(ms)==36 and ms[0]['value']=='2023-01' and ms[-1]['value']=='2025-12',str(ms))
    truth(SUBSYSTEMS.issubset({x['value'] for x in regions}),str(regions))
    truth(any(x['value'] not in SUBSYSTEMS for x in regions),'no distinct SIN scope')
    return {'months':[start,end],'region_options':regions}
def labels(p):
    body=p.locator('body').inner_text().lower()
    truth('histórico' in body or 'histórica' in body)
    truth('ons' in body and 'sem atualização ao vivo' in body)
    truth('esquemát' in body or 'ilustrativa' in body)
    truth('mwmed' in body or 'mwh' in body)
    return 'real historical / no live / schematic / units'
def plot_total(trace):
    return sum(float(v) for v in trace if v is not None)
def assert_text_contains_numeric(visible,value):
    """Compare rounded display quantities in Portuguese, respecting units."""
    normalized=visible.replace('\xa0',' ').replace('−','-')
    # display formatting may be integer vs 1/2 decimals; ensure value-unit pair
    scales=[(1e6,('TWh',)),(1e3,('GWh',)),(1,('MWh','MWmed','MW','%'))]
    values=[]
    import re
    for m in re.finditer(r'([-+]?\d[\d.,]*)\s*(TWh|GWh|MWh|GWmed|MWmed|MW|%)',normalized,re.I):
        s,u=m.groups();v=float(s.replace('.','').replace(',','.'))
        mult={'twh':1e6,'gwh':1e3,'gwmed':1e3}.get(u.lower(),1)
        values.append(v*mult)
        decimals=len(s.split(',')[-1]) if ',' in s else 0
        if abs(v*mult-value)<=.5*mult*10**(-decimals)+1e-5:return
    raise AssertionError(f'No matching formatted quantity {value}; display={visible!r}; parsed={values}')
def kpi_check(p):
    a=aggs(dbrows(p));ktext=p.locator('#kpi-grid').inner_text()
    ui=p.evaluate('ENERGY_APP.getSummary()')
    for field in [*cols,'peak_load_mw','renewable_pct']:approx(ui[field],a[field],.01,1e-8)
    truth(ui['valid']==a['days'] and ui['hours']==24*a['days'])
    truth(p.locator('#kpi-grid .kpi-card').count()==4)
    # Verify exact raw attributes when present, otherwise rounded display.
    for val in [a['load_mwh'],a['generation_mwh'],a['peak_load_mw'],a['renewable_pct']]:
        assert_text_contains_numeric(ktext,val)
    trend=domchart(p,'chart-exec-trend')
    ytitle=(trend['layout']['ytitle'] or '').lower()
    scale=1000 if 'gwh' in ytitle else 1e6 if 'twh' in ytitle else 1
    # distinguish public historical load and generation traces by label.
    for field,names in [('load_mwh',['demanda','carga']),('generation_mwh',['geração','geracao'])]:
        traces=[t for t in trend['data'] if any(x in (t['name'] or '').lower() for x in names)]
        truth(len(traces)==1,str([(t['name'],t['type']) for t in trend['data']]))
        approx(plot_total(traces[0]['y'])*scale,a[field],.1,1e-7)
    return {'scope':scope(p),'months':months(p),'expected':a,'kpi':ktext}
def mix_check(p,id='chart-exec-mix'):
    a=aggs(dbrows(p))
    pie=next(t for t in domchart(p,id)['data'] if t['type']=='pie')
    pairs=dict(zip(pie['labels'],pie['values']))
    for field,names in [('hydro_mwh',['hidr']),('thermal_mwh',['térm','term']),('wind_mwh',['eóli','eoli']),('solar_mwh',['solar'])]:
        matched=[v for k,v in pairs.items() if any(x in k.lower() for x in names)]
        truth(len(matched)==1,str(pairs))
        # Pie may show GWh directly, compare ratio which must not change.
        approx(float(matched[0])/sum(map(float,pie['values'])),a[field]/a['generation_mwh'],1e-8,1e-7)
    return {'labels':list(pairs),'sum':sum(map(float,pie['values']))}
def map_click_point(p,id,trace_i=0,point_i=0):
    # Resolve a physical position from plotted values, not synthetic JS click events.
    return p.locator('#'+id).evaluate("""(e,a)=>{let t=e.data[a[0]],x=t.x[a[1]],y=t.y[a[1]],l=e._fullLayout,b=e.getBoundingClientRect();return {x:b.left+l.xaxis._offset+l.xaxis.l2p(x),y:b.top+l.yaxis._offset+l.yaxis.l2p(y)}}""",[trace_i,point_i])
def map_zoom(p):
    a=domchart(p,'chart-exec-map')['layout']['xaxis'];p.locator('#map-zoom-in').click();p.wait_for_timeout(300)
    b=domchart(p,'chart-exec-map')['layout']['xaxis']
    truth(abs(b[1]-b[0])<abs(a[1]-a[0]),(a,b))
    p.locator('#map-zoom-out').click();p.wait_for_timeout(300);c=domchart(p,'chart-exec-map')['layout']['xaxis']
    truth(abs(c[1]-c[0])>abs(b[1]-b[0]),(b,c))
    p.locator('#map-reset').click();p.wait_for_timeout(350)
    return {'before':a,'zoom':b,'out':c}
def map_modes(p):
    for mode in ('generation','load','renewable','flow'):
        p.locator('#map-mode').select_option(mode);ready(p)
        truth(p.locator('#chart-exec-map').evaluate('e=>e.data.length>0'))
        for sid in SUBSYSTEMS:
            a=aggs(dbrows(p,force=sid));field={'generation':'generation_mwh','load':'load_mwh','renewable':'renewable_pct','flow':'generation_mwh'}[mode]
            text=p.locator('#map-node-buttons [data-subsystem='+sid+'] .node-value').inner_text()
            assert_text_contains_numeric(text,a[field])
    return 'four visible modes'
def table_flows(p):
    start,end=months(p);r=query('''SELECT origin,destination,SUM(flow_mwh) value FROM v_interchange_daily WHERE substr(date,1,7) BETWEEN ? AND ? AND complete_day=1 GROUP BY origin,destination''',(start,end))
    return {(x['origin'],x['destination']):x['value'] for x in r}
def csv_export(p):
    rows,raw=records(download(p,'#download-csv'));expected=dbrows(p)
    truth(len(rows)==len(expected),f'CSV {len(rows)} vs SQL {len(expected)}; first fields {list(rows[0]) if rows else []}')
    truth(all(r.get('date') for r in rows),'missing date')
    for a,b in zip(rows,expected):
        truth(a['date']==b['date'] and a['subsystem_id']==b['subsystem_id'])
        for field in cols+['peak_load_mw','min_load_mw','load_mean_mw','net_interchange_mwh']:approx(a[field],b[field],.001)
        for field in ['observed_hours','expected_hours','complete_day','peak_hour']:truth(int(a[field])==b[field])
    return {'filename':'CSV','rows':len(rows),'columns':list(rows[0])}
def png_export(p,chart):
    d=download(p,'[data-chart="'+chart+'"]');b=Path(d.path()).read_bytes()
    truth(b[:8]==b'\x89PNG\r\n\x1a\n')
    return {'bytes':len(b)}
def nav_modules(p):
    charts={'matrix':['chart-matrix-mix','chart-matrix-time','chart-matrix-region'],'demand':['chart-demand-time','chart-demand-heat','chart-demand-peak'],'territory':['chart-territory-map','chart-territory-flow'],'forecast':['chart-forecast-time'],'climate':['chart-climate-season'],'simulator':['chart-sim-mix'],'governance':[],'executive':['chart-exec-map','chart-exec-trend','chart-exec-mix']}
    for v in views:
        nav(p,v,charts[v]);truth(p.locator('#view-'+v).is_visible(),v)
        x=overflow(p);truth(x['scroll']<=x['width']+1,f'{v}: {x}')
        truth(sum(p.locator('#view-'+x).is_visible() for x in views)==1,v)
    nav(p,'executive',charts['executive'])
    return views
def scenario_check(p):
    nav(p,'simulator',['chart-sim-mix'])
    for name,v in [('sim-demand','17'),('sim-thermal','36'),('sim-wind','75')]:p.locator('#'+name).fill(v)
    p.wait_for_timeout(250)
    d=download(p,'#sim-export');out=json.loads(Path(d.path()).read_text())
    b=aggs(dbrows(p));n=b['days'];inputs=out['inputs'];results=out['outputs']
    for field in ['load_mwh','hydro_mwh','thermal_mwh','wind_mwh','solar_mwh']:approx(inputs[field],b[field]/n,.001)
    truth(inputs['demandChangePct']==17 and inputs['thermalReplacementPct']==36 and inputs['windSharePct']==75)
    h,t,w,so=[inputs[k] for k in ['hydro_mwh','thermal_mwh','wind_mwh','solar_mwh']]
    replaced=t*.36
    approx(results['replaced_thermal_mwh'],replaced,.001)
    approx(results['scenario']['load_mwh'],inputs['load_mwh']*1.17,.001)
    approx(results['scenario']['thermal_mwh'],t-replaced,.001)
    approx(results['scenario']['wind_mwh'],w+replaced*.75,.001)
    approx(results['scenario']['solar_mwh'],so+replaced*.25,.001)
    approx(results['scenario']['generation_mwh'],h+t+w+so,.001)
    approx(results['scenario']['renewable_pct'],100*(h+w+so+replaced)/(h+t+w+so),.001)
    truth('hipotético' in out['disclaimer'] and 'não' in out['disclaimer'])
    return {'selected':out['region'],'generation_conserved_mwh_daily':results['scenario']['generation_mwh'],'demand_change_pct':17,'thermal_replaced':replaced}
def viewport(p,sz,name):
    p.set_viewport_size({'width':sz[0],'height':sz[1]});p.wait_for_timeout(500)
    s=overflow(p);truth(s['scroll']<=s['width']+1,str(s))
    if sz[0]>=1100:
        clip=p.locator('.map-context').evaluate("e=>({contextBottom:e.getBoundingClientRect().bottom,lastBottom:e.querySelector('.mix-item:last-child').getBoundingClientRect().bottom,scrollHeight:e.scrollHeight,clientHeight:e.clientHeight})")
        truth(clip['lastBottom']<=clip['contextBottom']+1,f'map composition clipped: {clip}')
    p.screenshot(path=str(ROOT/'assets'/f'qa-{name}.png'),animations='disabled',full_page=False)
    return {'size':sz,'scrollWidth':s['scroll']}
def map_node_buttons(p):
    buttons=p.locator('#map-node-buttons [data-subsystem]')
    ids=buttons.evaluate_all("els=>els.map(e=>e.dataset.subsystem)")
    truth(SUBSYSTEMS.issubset(set(ids)),str(ids))
    for sid in ('N','NE','SE','S'):
        b=p.locator('#map-node-buttons [data-subsystem="'+sid+'"]')
        truth(b.count()==1)
        b.click();ready(p)
        truth(scope(p)==sid,f'node {sid} -> {scope(p)}')
    p.locator('#reset-filters').click();ready(p)
    return {'ids':ids,'selection':'all four nodes synchronized'}

def route_truth(p):
    c=domchart(p,'chart-exec-map')
    nodes=[t['meta'].get('id') for t in c['data'] if (t.get('meta') or {}).get('role')=='subsystem']
    truth(set(nodes)==SUBSYSTEMS and len(nodes)==4,str(nodes))
    ufs=[t for t in c['data'] if (t.get('meta') or {}).get('role')=='uf']
    truth(len(ufs)==27 and all(not (t.get('meta') or {}).get('value') and not t.get('customdata') for t in ufs),'UF data allocations')
    for t in c['data']:
        m=t.get('meta') or {}
        if m.get('role')=='subsystem':
            a=aggs(dbrows(p,force=m['id']))
            for k in ['load_mwh','generation_mwh','renewable_pct']:approx(m[k],a[k],.001)
    expected=table_flows(p);sid=scope(p)
    if sid in SUBSYSTEMS:expected={pair:v for pair,v in expected.items() if sid in pair}
    expected={pair:v for pair,v in expected.items() if v>0}
    actual={(t['meta']['origin'],t['meta']['destination']):t for t in c['data'] if (t.get('meta') or {}).get('role')=='flow'}
    truth(actual.keys()==expected.keys(),f'{actual.keys()} != {expected.keys()}')
    import re
    for pair,v in expected.items():
        t=actual[pair];text=t['hovertemplate']
        m=re.search(r'Fluxo bruto:\s*([\d.,]+) MWh',text)
        truth(bool(m),text)
        approx(float(m.group(1).replace('.','').replace(',','.')),v,.51,0)
        truth('histórico' in text,'historical label absent')
        approx(t['meta']['flow_mwh'],v,.001)
        expected_color={'N':'#22d3ee','NE':'#a78bfa','SE':'#fbbf24','S':'#fb923c'}[pair[0]]
        truth(t['line']['color'].lower()==expected_color, f'{pair}: color {t["line"]}')
    return {'nodes':nodes,'reference_shapes':len(ufs),'observed_directed_pairs':len(actual)}

def map_flow_legend(p):
    overlay=p.locator('#map-flow-overlay')
    truth(overlay.is_visible())
    if overlay.get_attribute('open') is None:overlay.locator('summary').click()
    item=overlay.locator('[data-flow-toggle]').first
    key=item.get_attribute('data-flow-toggle');o,d=key.split('→')
    def count():
        return sum(1 for t in domchart(p,'chart-exec-map')['data'] if (t.get('meta') or {}).get('role')=='flow')
    before=count();truth(before>0)
    item.click();ready(p)
    truth(count()==before-1)
    truth(overlay.locator(f'[data-flow-toggle="{key}"]').get_attribute('aria-pressed')=='false')
    truth(not any((t.get('meta') or {}).get('origin')==o and (t.get('meta') or {}).get('destination')==d for t in domchart(p,'chart-exec-map')['data']))
    overlay.locator(f'[data-flow-toggle="{key}"]').click();ready(p)
    truth(count()==before)
    if overlay.get_attribute('open') is not None:overlay.locator('summary').click()
    return {'direction':key,'before':before,'hidden':before-1,'restored':before}

def physical_mouse_node(p,id='N'):
    p.locator('#chart-exec-map').scroll_into_view_if_needed()
    c=domchart(p,'chart-exec-map');i=next(i for i,t in enumerate(c['data']) if (t.get('meta') or {}).get('role')=='subsystem' and t['meta'].get('id')==id)
    pt=map_click_point(p,'chart-exec-map',i)
    p.mouse.move(pt['x'],pt['y']);p.wait_for_timeout(300)
    h=p.locator('#chart-exec-map .hoverlayer').text_content() or ''
    truth('Geração:' in h and 'Demanda:' in h and 'esquemática' in h,h)
    p.mouse.click(pt['x'],pt['y']);ready(p,'executive')
    truth(scope(p)==id,'physical click did not synchronize')
    p.locator('#reset-filters').click();ready(p)
    return {'tooltip':h,'selection':id}

def physical_route_tooltip(p,touch=False):
    p.locator('#chart-exec-map').scroll_into_view_if_needed()
    c=domchart(p,'chart-exec-map')
    i=next(i for i,t in enumerate(c['data']) if (t.get('meta') or {}).get('role')=='flow' and t['meta']['origin']=='NE' and t['meta']['destination']=='SE')
    pt=map_click_point(p,'chart-exec-map',i,len(c['data'][i]['x'])//2)
    if touch:p.touchscreen.tap(pt['x'],pt['y'])
    else:p.mouse.move(pt['x'],pt['y'])
    p.wait_for_timeout(400)
    h=p.locator('#chart-exec-map .hoverlayer').text_content() or ''
    import re
    match=re.search(r'(N|NE|SE|S)\s*→\s*(N|NE|SE|S).*?Fluxo bruto:\s*([\d.,]+) MWh',h)
    truth(bool(match),f'physical route tooltip absent {h!r}')
    o,d,v=match.groups();expected=table_flows(p)
    approx(float(v.replace('.','').replace(',','.')),expected[(o,d)],.51,0)
    return {'input':'touch' if touch else 'mouse','tooltip':h}

def physical_touch_node(p,id='N'):
    p.locator('#chart-exec-map').scroll_into_view_if_needed()
    c=domchart(p,'chart-exec-map');i=next(i for i,t in enumerate(c['data']) if (t.get('meta') or {}).get('role')=='subsystem' and t['meta'].get('id')==id)
    pt=map_click_point(p,'chart-exec-map',i)
    p.touchscreen.tap(pt['x'],pt['y']);p.wait_for_timeout(500)
    h=p.locator('#chart-exec-map .hoverlayer').text_content() or ''
    truth('Geração:' in h and 'Demanda:' in h and 'esquemática' in h,f'physical touch tooltip absent: {h!r}, scope {scope(p)}')
    if scope(p)!=id:
        pt=map_click_point(p,'chart-exec-map',i);p.touchscreen.tap(pt['x'],pt['y']);ready(p)
    truth(scope(p)==id,'physical double tap did not synchronize')
    return {'tooltip':h,'selected':scope(p)}

def legend_check(p,id):
    e=p.locator('#'+id);item=e.locator('.legendtoggle').first
    truth(item.is_visible(),'legend toggle absent')
    old=e.evaluate('e=>e.data.map(t=>t.visible??true)')
    item.click();p.wait_for_timeout(750)
    new=e.evaluate('e=>e.data.map(t=>t.visible??true)')
    truth(old!=new and 'legendonly' in new,(old,new))
    item.click();p.wait_for_timeout(750)
    end=e.evaluate('e=>e.data.map(t=>t.visible??true)')
    truth(end==old,(old,end))
    return 'actual Plotly legend disables and restores series'

def heatmap_check(p):
    nav(p,'demand',['chart-demand-heat'])
    start,end=months(p);sid=scope(p) if scope(p) in SUBSYSTEMS else 'SIN'
    rows=query("SELECT month,hour,avg_load_mw FROM v_hourly_profile WHERE subsystem_id=? AND month BETWEEN ? AND ? ORDER BY month,hour",(sid,start,end))
    chart=domchart(p,'chart-demand-heat')
    heat=next(t for t in chart['data'] if t['type']=='heatmap')
    z=heat['z'];truth(sum(len(x) for x in z)==len(rows))
    true={(r['month'],r['hour']):r['avg_load_mw'] for r in rows}
    for i,y in enumerate(heat['y']):
        month,year=y.split('/');month=f'{year}-{month}'
        for j,x in enumerate(heat['x']):approx(z[i][j],true[month,int(x.removesuffix('h'))],.02,1e-6)
    return {'scope':sid,'cells':len(rows),'months':[start,end]}

def projection_check(p,sid):
    select_period(p,'2025-01','2025-12',sid)
    nav(p,'forecast',['chart-forecast-time'])
    q=p.locator('#forecast-band-note').inner_text()
    chart=domchart(p,'chart-forecast-time');summary=p.locator('#forecast-summary').inner_text()
    if sid in SUBSYSTEMS:
        expected=query('SELECT * FROM analytics_forecast_daily WHERE subsystem_id=? ORDER BY date',(sid,))
    else:
        expected=query("SELECT date,SUM(forecast_mwh) forecast_mwh FROM analytics_forecast_daily GROUP BY date ORDER BY date")
    matches=[]
    for t in chart['data']:
        if t['x'] and t['y'] and len(t['x'])==90 and all(str(d).startswith('2026-') for d in t['x']):
            matches.append(t)
    candidates=[t for t in matches if all(math.isclose(float(x),r['forecast_mwh'],abs_tol=.01,rel_tol=1e-8) for x,r in zip(t['y'],expected))]
    truth(len(candidates)==1,f'forecast names={[(t.get("name"),len(t["x"]) if t.get("x") else 0) for t in chart["data"]]}')
    truth(list(candidates[0]['x'])==[r['date'] for r in expected],'forecast dates differ')
    truth(candidates[0]['line']['color'].lower()=='#c4b5fd','forecast palette differs')
    if sid in SUBSYSTEMS:
        for col in ('lower_mwh','upper_mwh'):
            truth(any(all(math.isclose(float(x),r[col],abs_tol=.01,rel_tol=1e-8) for x,r in zip(t['y'],expected)) for t in matches),f'missing {col}')
        truth('marginal' in q.lower() or 'faixa' in q.lower(),q)
    else:
        truth(len(matches)==1,'marginal bands must not be added for SIN')
        truth('sem faixa agregada' in q.lower(),q)
    return {'scope':sid,'points':90,'forecast_trace':candidates[0]['name'],'band_note':q,'summary':summary}

def climate_check(p):
    select_period(p,'2024-01','2024-12','SE')
    nav(p,'climate',['chart-climate-scatter','chart-climate-season'])
    expected=query('SELECT * FROM analytics_climate ORDER BY month')
    chart=domchart(p,'chart-climate-scatter');note=p.locator('#view-climate').inner_text().lower()
    truth(len(expected)==12)
    truth('mirante' in note and 'caus' in note and ('local' in note or 'estação' in note),note)
    for col,name in [('avg_daily_load_mwh','demanda'),('avg_daily_hydro_mwh','hidro')]:
        t=next(t for t in chart['data'] if name in (t.get('name') or '').lower())
        truth(len(t['x'])==12)
        for x,y,r in zip(t['x'],t['y'],expected):
            approx(x,r['precip_mm'],1e-6);approx(y*1000,r[col],.01)
    return {'points_per_trace':12,'station':expected[0]['station']}

def source_governance(p):
    nav(p,'governance')
    s=p.locator('#view-governance').inner_text().lower()
    for word in ['ons','cc by','2025','mwmed','mwh','inmet','aneel','epe','hewerson']:
        truth(word in s,f'missing governance label {word}')
    return 'source, licenses, identity, scope and units'

def immutable_checkpoint():
    manifest=json.loads((ROOT/'docs/v1_checkpoint.json').read_text())
    original=manifest['original_files']
    untouched=[k for k in original if k.startswith(('data/','sql/','src/','vendor/')) or k in ('assets/brazil_uf.geojson','assets/brazil_uf_display.geojson','frontend/simulator.js')]
    for name in untouched:
        truth(hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==original[name],f'changed {name}')
    # Read original package only when present (the v1.1 distribution is self-contained).
    previous=ROOT.parent/'BEI_entregas_v1'/'Brazil_Energy_Intelligence_v1.0_Completo.zip'
    original_verified=False
    if previous.exists():
        truth(hashlib.sha256(previous.read_bytes()).hexdigest()==manifest['original_package_sha256'],'v1 package hash differs')
        with zipfile.ZipFile(previous) as z:
            files={n.split('/',1)[1]:n for n in z.namelist() if not n.endswith('/')}
            for name,digest in original.items():
                truth(name in files and hashlib.sha256(z.read(files[name])).hexdigest()==digest,'original differs '+name)
        original_verified=True
    return {'immutable_files':len(untouched),'v1_package_verified':original_verified,'original_files':len(original)}

def payload_checkpoint(p):
    checkpoint=json.loads((ROOT/'docs/v1_payload_hashes.json').read_text())
    previous=ROOT.parent/'BEI_entregas_v1'/'Brazil_Energy_Intelligence_v1.0_Completo.zip'
    # Compare canonical data values against the immutable release directly.
    import re
    current=json.loads(re.search(r'window\.ENERGY_DATA=(.*?);</script>',HTML.read_text(),re.S).group(1))
    canonical=lambda obj:hashlib.sha256(json.dumps(obj,ensure_ascii=False,separators=(',',':'),sort_keys=True).encode()).hexdigest()
    if previous.exists():
        with zipfile.ZipFile(previous) as z:
            n=next(n for n in z.namelist() if n.endswith('/index.html'))
            original=json.loads(re.search(r'window\.ENERGY_DATA=(.*?);</script>',z.read(n).decode(),re.S).group(1))
        keys=[k for k in checkpoint if k!='meta']
        truth(len(keys)==9,keys)
        for k in keys:truth(canonical(current[k])==canonical(original[k]),f'payload {k} differs')
        return {'sections':keys,'all_values_equal':True,'verified_against':'v1 archive'}
    keys=[k for k in checkpoint if k!='meta']
    for k in keys:truth(canonical(current[k])==checkpoint[k],f'payload {k} differs')
    return {'sections':keys,'all_values_equal':True,'verified_against':'checkpoint'}

def visual_tokens(p):
    expected={'bg':'#070b19','panel':'#111a31','border':'#2c3f64','hydro':'#22d3ee','wind':'#a78bfa','solar':'#fbbf24','thermal':'#fb923c','mint':'#34d399','text':'#eaf2ff','generation':'#22d3ee','load':'#a78bfa','renewable':'#34d399','forecast':'#c4b5fd'}
    actual=p.evaluate("(keys)=>Object.fromEntries(keys.map(k=>[k,getComputedStyle(document.documentElement).getPropertyValue('--'+k).trim().toLowerCase()]))",list(expected))
    truth(expected==actual,actual)
    sparks=p.locator('#kpi-grid .kpi-card').evaluate_all("""cards=>cards.map(c=>({kpi:c.style.getPropertyValue('--kpi').toLowerCase(),gradient:c.querySelector('linearGradient')?.id,fill:c.querySelector('polygon')?.getAttribute('fill'),stroke:c.querySelector('polyline')?.getAttribute('stroke')?.toLowerCase(),stops:[...c.querySelectorAll('linearGradient stop')].map(n=>({color:n.getAttribute('stop-color').toLowerCase(),opacity:n.getAttribute('stop-opacity')}))}))""")
    truth(len(sparks)==4,sparks)
    truth([s['kpi'] for s in sparks]==['#22d3ee','#a78bfa','#34d399','#fbbf24'],sparks)
    for s in sparks:
        truth(s['gradient'] and s['fill']=='url(#'+s['gradient']+')',s)
        truth(s['stroke']==s['kpi'] and len(s['stops'])==2 and all(x['color']==s['kpi'] for x in s['stops']),s)
        truth(float(s['stops'][0]['opacity'])>float(s['stops'][1]['opacity']),s)
    return {'tokens':actual,'gradient_sparklines':len(sparks)}

def source_palette(p):
    expected={'Hidrelétrica':'#22d3ee','Eólica':'#a78bfa','Solar':'#fbbf24','Térmica':'#fb923c'}
    def pie(id):
        colors=p.locator('#'+id).evaluate('e=>Object.fromEntries(e.data[0].labels.map((n,i)=>[n,e.data[0].marker.colors[i].toLowerCase()]))')
        truth(colors==expected,f'{id}: {colors}')
    def bars(id):
        colors=p.locator('#'+id).evaluate('e=>Object.fromEntries(e.data.map(t=>[t.name,t.marker.color.toLowerCase()]))')
        truth(colors==expected,f'{id}: {colors}')
    pie('chart-exec-mix')
    trend=domchart(p,'chart-exec-trend')['data']
    truth({t['name']:t['line']['color'].lower() for t in trend}=={'Geração':'#22d3ee','Demanda':'#a78bfa'},trend)
    nav(p,'matrix',['chart-matrix-mix','chart-matrix-time','chart-matrix-region'])
    pie('chart-matrix-mix')
    bars('chart-matrix-time');bars('chart-matrix-region')
    legend_check(p,'chart-matrix-time')
    nav(p,'simulator',['chart-sim-mix']);bars('chart-sim-mix')
    nav(p,'executive',['chart-exec-map','chart-exec-trend','chart-exec-mix'])
    return {'colors':expected,'chart_count':5,'legend':'hide/restore actual stack series'}

def main():
    truth(HTML.exists(),'root build not available')
    check('immutable analytical files and original package bytes',immutable_checkpoint)
    check('authoritative SQLite and correct national hourly peak',source_integrity)
    with sync_playwright() as pw:
        browser=pw.chromium.launch(executable_path=CHROMIUM,args=['--no-sandbox','--disable-dev-shm-usage'])
        c=browser.new_context(viewport={'width':1920,'height':1080},offline=True,accept_downloads=True,device_scale_factor=1)
        p=page_setup(c)
        check('nine embedded analytical and geometry sections unchanged',lambda:payload_checkpoint(p))
        check('36 historical months and distinct subsystem options',lambda:controls(p))
        check('explicit historical, schematic and no live labels',lambda:labels(p))
        check('default national KPI and historical trend reconciled to SQL',lambda:kpi_check(p))
        check('default source mix shares reconciled to SQL',lambda:mix_check(p))
        check('computed Electric Aurora tokens and four gradient sparklines',lambda:visual_tokens(p))
        check('source semantic palette across executive, matrix and simulator',lambda:source_palette(p))
        check('desktop 1920×1080 no horizontal overflow',lambda:viewport(p,(1920,1080),'desktop'))
        check('map zoom in/out/reset actual axis ranges',lambda:map_zoom(p))
        check('all four map layers redraw',lambda:map_modes(p))
        check('schematic four nodes and real directed ONS flows, no UF allocation',lambda:route_truth(p))
        check('actual map legend toggles directed corridor and restores',lambda:map_flow_legend(p))
        check('physical mouse route tooltip actual SQL volume',lambda:physical_route_tooltip(p))
        check('physical mouse tooltip and click selection',lambda:physical_mouse_node(p))
        check('node buttons select all four subsystems',lambda:map_node_buttons(p))
        check('actual Plotly legend toggles and restores',lambda:legend_check(p,'chart-exec-trend'))
        select_period(p,'2024-01','2024-03','NE');ready(p,'executive')
        check('filtered regional KPI and trend reconciled to SQLite',lambda:kpi_check(p))
        check('filtered generation mix shares reconciled to SQLite',lambda:mix_check(p))
        check('actual CSV download for selected date/region',lambda:csv_export(p))
        check('filtered actual ONS directional corridors',lambda:route_truth(p))
        check('actual map PNG export',lambda:png_export(p,'chart-exec-map'))
        check('filtered 3-month demand heatmap exact observed MWmed',lambda:heatmap_check(p))
        check('all eight modules and chart render/navigation',lambda:nav_modules(p))
        check('scenario adjustments and actual exported JSON',lambda:scenario_check(p))
        check('single subsystem retrospective forecast and marginal interval',lambda:projection_check(p,'NE'))
        check('aggregate forecast without adding marginal uncertainty',lambda:projection_check(p,'SIN'))
        check('local INMET climate scatter and non-causal limitation',lambda:climate_check(p))
        check('governance historical source and student identity',lambda:source_governance(p))
        nav(p,'executive',['chart-exec-map','chart-exec-trend','chart-exec-mix'])
        p.locator('#reset-filters').click();ready(p,'executive')
        check('desktop 1280×720 no horizontal overflow',lambda:viewport(p,(1280,720),'desktop-1280'))
        check('desktop 1280 all eight modules without overflow',lambda:nav_modules(p))
        check('tablet 768×1024 no horizontal overflow',lambda:viewport(p,(768,1024),'tablet'))
        check('tablet all eight modules without overflow',lambda:nav_modules(p))
        c.close()
        mobile=browser.new_context(viewport={'width':390,'height':844},is_mobile=True,has_touch=True,offline=True,device_scale_factor=1)
        m=page_setup(mobile)
        check('mobile 390×844 no horizontal overflow',lambda:viewport(m,(390,844),'mobile'))
        check('physical mobile route tooltip actual SQL volume',lambda:physical_route_tooltip(m,True))
        check('physical mobile touchscreen node tooltip and synchronized selection',lambda:physical_touch_node(m))
        check('mobile all eight modules without overflow or drawer issue',lambda:nav_modules(m))
        mobile.close();browser.close()
    check('zero remote requests during offline browser verification',lambda: truth(not remote,str(remote)))
    check('zero JavaScript page errors',lambda: truth(not errors,str(errors)))
    check('zero console errors',lambda: truth(not console_errors,str(console_errors)))
    report={'entry':'index.html','html_sha256':hashlib.sha256(HTML.read_bytes()).hexdigest(),'passed':sum(x['pass'] for x in results),'failed':sum(not x['pass'] for x in results),'checks':results,'javascript_errors':errors,'console_errors':console_errors,'remote_requests_attempted':remote}
    (ROOT/'docs/browser_qa.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n')
    print('SUMMARY',report['passed'],report['failed'],flush=True)
    if report['failed']:raise SystemExit(1)
if __name__=='__main__':main()
