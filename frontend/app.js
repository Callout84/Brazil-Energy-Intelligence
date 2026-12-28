(function () {
  "use strict";
  const D = window.ENERGY_DATA || {};
  const DAILY = Array.isArray(D.daily) ? D.daily : [];
  const NATIONAL = Array.isArray(D.national_daily) ? D.national_daily : [];
  const PROFILES = Array.isArray(D.hourly_profile) ? D.hourly_profile : [];
  const NPROFILES = Array.isArray(D.national_hourly_profile) ? D.national_hourly_profile : [];
  const FLOWS = Array.isArray(D.interchange_daily) ? D.interchange_daily : [];
  const FORECAST = Array.isArray(D.forecast_daily) ? D.forecast_daily : [];
  const METRICS = Array.isArray(D.forecast_metrics) ? D.forecast_metrics : [];
  const CLIMATE = Array.isArray(D.climate) ? D.climate : [];
  const theme=key=>getComputedStyle(document.documentElement).getPropertyValue("--"+key).trim();
  const COLORS=Object.fromEntries(["hydro","wind","solar","thermal","generation","load","renewable","forecast","muted","accent","cyan","amber","mint","text","panel","border","chart-grid","chart-axis","chart-hover","map-outline","map-fill","map-active","map-node","flow-n","flow-ne","flow-se","flow-s"].map(key=>[key,theme(key)]));
  const alpha=(hex,a)=>"rgba("+[1,3,5].map(i=>parseInt(hex.slice(i,i+2),16)).join(",")+","+a+")";
  const SRC = [
    {key:"hydro",field:"hydro_mwh",label:"Hidrelétrica",short:"Hidro",color:COLORS.hydro},
    {key:"wind",field:"wind_mwh",label:"Eólica",short:"Eólica",color:COLORS.wind},
    {key:"solar",field:"solar_mwh",label:"Solar",short:"Solar",color:COLORS.solar},
    {key:"thermal",field:"thermal_mwh",label:"Térmica",short:"Térmica",color:COLORS.thermal}
  ];
  const NODES = [
    {id:"N",name:"Norte",lon:-55.7,lat:-4.7,pos:"top center"},
    {id:"NE",name:"Nordeste",lon:-40.3,lat:-8.7,pos:"top right"},
    {id:"SE",name:"Sudeste / Centro-Oeste",lon:-48.0,lat:-18.0,pos:"bottom right"},
    {id:"S",name:"Sul",lon:-51.2,lat:-28.2,pos:"bottom center"}
  ];
  const BY_NODE=Object.fromEntries(NODES.map(n=>[n.id,n]));
  const KNOWN_FIELDS=["load_mwh","hydro_mwh","wind_mwh","solar_mwh","thermal_mwh","generation_mwh","peak_load_mw"];
  const $=(s,root=document)=>root.querySelector(s), $$=(s,root=document)=>Array.from(root.querySelectorAll(s));
  const finite=v=>v!==null&&v!==undefined&&v!==""&&Number.isFinite(Number(v));
  const num=v=>finite(v)?Number(v):0;
  const safe=v=>String(v??"").replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
  const fmt=(v,d=1)=>finite(v)?Number(v).toLocaleString("pt-BR",{minimumFractionDigits:d,maximumFractionDigits:d}):"—";
  const compactEnergy=v=>!finite(v)?["—","MWh"]:Math.abs(v)>=1e6?[fmt(v/1e6,2),"TWh"]:Math.abs(v)>=1e3?[fmt(v/1e3,1),"GWh"]:[fmt(v,1),"MWh"];
  const fullEnergy=v=>finite(v)?fmt(v,0)+" MWh":"—";
  const energyText=v=>compactEnergy(v).join(" ");
  const pct=v=>finite(v)?fmt(v,1)+"%":"—";
  const name=id=>id==="SIN"?"SIN · Brasil":(BY_NODE[id]?.name||id||"—");
  const monthKey=date=>String(date||"").slice(0,7);
  const monthLabel=m=>{const [y,mo]=String(m).split("-");return y&&mo?mo+"/"+y:m};
  const dateLabel=d=>{const [y,m,day]=String(d).split("-");return day?day+"/"+m+"/"+y:d};
  const monthList=Array.from(new Set([...NATIONAL,...DAILY].map(r=>monthKey(r.date)).filter(Boolean))).sort();
  const cutoff=[...NATIONAL,...DAILY].map(r=>r.date).filter(Boolean).sort().at(-1)||"";
  const firstDate=[...NATIONAL,...DAILY].map(r=>r.date).filter(Boolean).sort()[0]||"";
  const defaultFrom=monthList[Math.max(0,monthList.length-12)]||"";
  const defaultTo=monthList.at(-1)||"";
  const st={from:defaultFrom,to:defaultTo,region:"SIN",view:"executive",mapMode:FLOWS.length?"flow":"generation"};
  let currentRender=Promise.resolve();let renderSeq=0,toastTimer=null; let simSnapshot=null; const hiddenFlows=new Set();
  const ICONS={
    bolt:'<path d="m13 2-9 12h7l-1 8 10-13h-7l1-7z"/>',
    chevrons:'<path d="m13 6-6 6 6 6M19 6l-6 6 6 6"/>',
    grid:'<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><rect x="14" y="14" width="7" height="7" rx="1"/>',
    layers:'<path d="M12 3 3 8l9 5 9-5-9-5zM3 12l9 5 9-5M3 16l9 5 9-5"/>',
    wave:'<path d="M2 12h4l3-7 5 14 4-7h4"/>',
    network:'<circle cx="5" cy="6" r="3"/><circle cx="19" cy="6" r="3"/><circle cx="12" cy="18" r="3"/><path d="M8 6h8M7 8l4 7m6-7-4 7"/>',
    chart:'<path d="M3 20h18M5 16l5-7 4 4 6-9M17 4h3v3"/>',
    cloud:'<path d="M6 17a4 4 0 0 1-.5-8A6 6 0 0 1 17 8a4.5 4.5 0 1 1 1 9M7 20l-1 2m7-2-1 2m7-2-1 2"/>',
    sliders:'<path d="M4 6h16M4 12h16M4 18h16"/><circle cx="8" cy="6" r="2" fill="currentColor"/><circle cx="16" cy="12" r="2" fill="currentColor"/><circle cx="10" cy="18" r="2" fill="currentColor"/>',
    shield:'<path d="M12 2 4 5v6c0 6 4 9 8 11 4-2 8-5 8-11V5l-8-3zM8 12l3 3 5-6"/>',
    database:'<ellipse cx="12" cy="5" rx="8" ry="3"/><path d="M4 5v14c0 4 16 4 16 0V5M4 12c0 4 16 4 16 0"/>',
    clock:'<circle cx="12" cy="12" r="9"/><path d="M12 7v6l4 2"/>',
    download:'<path d="M12 3v12m-5-5 5 5 5-5M4 17v4h16v-4"/>',
    menu:'<path d="M4 6h16M4 12h16M4 18h16"/>',
    calendar:'<rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v5m10-5v5M3 10h18"/>',
    refresh:'<path d="M20 7v5h-5M4 17v-5h5M20 12a8 8 0 0 0-14-5M4 12a8 8 0 0 0 14 5"/>',
    focus:'<path d="M8 4H4v4m12-4h4v4m0 8v4h-4m-8 0H4v-4"/><circle cx="12" cy="12" r="3"/>',
    image:'<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8" cy="9" r="1.4"/><path d="m3 17 6-5 4 3 4-5 4 5"/>',
    arrow:'<path d="M4 12h15m-6-5 6 5-6 5"/>',
    alert:'<path d="M12 3 2 20h20L12 3zM12 8v6m0 3h.01"/>',
    check:'<path d="m4 12 5 5L20 6"/>',
    leaf:'<path d="M20 3C8 3 3 10 6 17c7 5 14-3 14-14zM3 21l12-12"/>',
    pulse:'<path d="M3 18h18M5 14l6-10 4 8 4-5"/>',
    info:'<circle cx="12" cy="12" r="9"/><path d="M12 10v7m0-10h.01"/>'
  };
  function icon(k){return '<span data-icon="'+k+'"><svg viewBox="0 0 24 24" aria-hidden="true">'+(ICONS[k]||ICONS.info)+'</svg></span>'}
  function hydrate(root=document){$$("[data-icon]",root).forEach(el=>{if(!el.firstElementChild){el.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true">'+(ICONS[el.dataset.icon]||ICONS.info)+'</svg>'}})}
  function toast(t){const el=$("#toast");el.textContent=t;el.classList.add("show");clearTimeout(toastTimer);toastTimer=setTimeout(()=>el.classList.remove("show"),3500)}
  function okRow(r){return (!Object.hasOwn(r,"complete_day")||Number(r.complete_day)===1)&&finite(r.observed_hours)&&finite(r.expected_hours)&&Number(r.observed_hours)===Number(r.expected_hours)&&KNOWN_FIELDS.every(k=>finite(r[k]))}
  const range=(r,from=st.from,to=st.to)=>monthKey(r.date??r.month)>=from&&monthKey(r.date??r.month)<=to;
  function sourceRows(region=st.region){return region==="SIN"?NATIONAL:DAILY.filter(r=>r.subsystem_id===region)}
  function rowsFor(region=st.region,from=st.from,to=st.to){return sourceRows(region).filter(r=>range(r,from,to))}
  function goodRows(rows){return rows.filter(okRow)}
  function summarize(rows){
    const eligible=goodRows(rows);const totals={rows:rows.length,valid:eligible.length,hours:rows.reduce((s,r)=>s+num(r.observed_hours),0),expected:rows.reduce((s,r)=>s+num(r.expected_hours),0),complete:eligible.length===rows.length};
    ["load_mwh","hydro_mwh","wind_mwh","solar_mwh","thermal_mwh","generation_mwh"].forEach(k=>totals[k]=eligible.length?eligible.reduce((s,r)=>s+num(r[k]),0):null);
    totals.renewable_mwh=eligible.length?totals.hydro_mwh+totals.wind_mwh+totals.solar_mwh:null;
    const identified=eligible.length?SRC.reduce((s,a)=>s+totals[a.field],0):null;
    totals.renewable_pct=identified>0?100*totals.renewable_mwh/identified:null;
    const peak=eligible.reduce((max,r)=>max===null||num(r.peak_load_mw)>num(max.peak_load_mw)?r:max,null);
    totals.peak_load_mw=peak?.peak_load_mw??null;totals.peak_date=peak?.date??null;totals.peak_hour=peak?.peak_hour??null;
    totals.mean_daily_load=eligible.length?totals.load_mwh/eligible.length:null;
    totals.mean_daily_generation=eligible.length?totals.generation_mwh/eligible.length:null;
    totals.mean_load_mw=eligible.length?totals.load_mwh/eligible.reduce((s,r)=>s+num(r.observed_hours),0):null;
    return totals
  }
  function grouped(rows,key){const g=new Map();rows.forEach(r=>{const k=key(r);if(!g.has(k))g.set(k,[]);g.get(k).push(r)});return Array.from(g.entries()).sort((a,b)=>String(a[0]).localeCompare(String(b[0])))}
  function monthly(rows){return grouped(rows,r=>monthKey(r.date)).map(([m,rs])=>({month:m,...summarize(rs)}))}
  function previous(){
    const start=monthList.indexOf(st.from),end=monthList.indexOf(st.to),length=end-start+1;
    if(start<length||length<=0)return null;
    const from=monthList[start-length],to=monthList[start-1];return {from,to,summary:summarize(rowsFor(st.region,from,to))}
  }
  function flowRows(region=st.region){return FLOWS.filter(r=>range(r)&&(!Object.hasOwn(r,"complete_day")||Number(r.complete_day)===1)&&finite(r.flow_mwh)&&(region==="SIN"||r.origin===region||r.destination===region))}
  function flowGroups(region=st.region){
    return grouped(flowRows(region),r=>r.origin+"→"+r.destination).map(([k,rs])=>({origin:rs[0].origin,destination:rs[0].destination,flow_mwh:rs.reduce((s,r)=>s+num(r.flow_mwh),0),days:rs.length})).sort((a,b)=>b.flow_mwh-a.flow_mwh)
  }
  function stateSummary(){const r=rowsFor();const s=summarize(r);return {rows:r,summary:s,monthly:monthly(r),previous:previous()}}
  function baselineInputs(){
    const s=summarize(rowsFor()),n=s.valid;
    return {load_mwh:n?s.load_mwh/n:0,hydro_mwh:n?s.hydro_mwh/n:0,thermal_mwh:n?s.thermal_mwh/n:0,wind_mwh:n?s.wind_mwh/n:0,solar_mwh:n?s.solar_mwh/n:0,demandChangePct:num($("#sim-demand").value),thermalReplacementPct:num($("#sim-thermal").value),windSharePct:num($("#sim-wind").value)}
  }
  function delta(v,prior,pp=false){
    if(!finite(v)||!finite(prior)||(!pp&&Number(prior)===0))return "Sem comparação";
    const diff=pp?Number(v)-Number(prior):(Number(v)/Number(prior)-1)*100;
    return (diff>0?"+":diff<0?"−":"")+fmt(Math.abs(diff),1)+(pp?" p.p.":"%")+" vs. período anterior"
  }
  function sparkline(vals,color){
    const items=vals.map(v=>finite(v)?Number(v):null);const fs=items.filter(v=>v!==null);
    if(fs.length<2)return '<svg class="spark" viewBox="0 0 100 39" aria-hidden="true"><path d="M3 20H97" fill="none" stroke="'+COLORS["chart-axis"]+'" stroke-dasharray="3 4"/></svg>';
    const lo=Math.min(...fs),hi=Math.max(...fs),span=hi-lo||1;
    const pts=items.map((v,i)=>v===null?null:[3+94*i/Math.max(1,items.length-1),34-(v-lo)/span*29]);
    let paths=[],buff=[];pts.forEach(p=>{if(p)buff.push(p);else if(buff.length){paths.push(buff);buff=[]}});if(buff.length)paths.push(buff);
    return '<svg class="spark" viewBox="0 0 100 39" aria-hidden="true"><path d="M3 34H97" stroke="'+COLORS["chart-axis"]+'" stroke-dasharray="2 4" opacity=".5"/>'+'<defs><linearGradient id="spark-'+color.slice(1)+'" x1="0" y1="0" x2="0" y2="1"><stop offset="0%" stop-color="'+color+'" stop-opacity=".43"/><stop offset="100%" stop-color="'+color+'" stop-opacity="0"/></linearGradient></defs>'+paths.map(path=>{const points=path.map(p=>p.map(x=>x.toFixed(2)).join(",")).join(" ");return '<polygon points="'+path[0][0]+',34 '+points+' '+path.at(-1)[0]+',34" fill="url(#spark-'+color.slice(1)+')"/><polyline points="'+points+'" fill="none" stroke="'+color+'" stroke-width="2" stroke-linejoin="round"/>'}).join("")+'</svg>'
  }
  function card(label,value,unit,detail,change,vals,col,ic){
    return '<article class="panel kpi-card" style="--kpi:'+col+'"><div class="kpi-main"><div class="kpi-label">'+icon(ic)+safe(label)+'</div><div class="kpi-value">'+safe(value)+'<span class="unit">'+safe(unit)+'</span></div><div class="kpi-detail">'+safe(detail)+'</div><div class="kpi-delta">'+safe(change)+'</div></div><div class="spark-wrap">'+sparkline(vals,col)+'<span class="spark-caption">Série histórica</span></div></article>'
  }
  function renderStatus(data){
    const s=data.summary;const rows=data.rows;const yr=monthLabel(st.from)+" a "+monthLabel(st.to);
    $("#dataset-time").textContent=firstDate&&cutoff?"Arquivo: "+dateLabel(firstDate)+" — "+dateLabel(cutoff):"Arquivo indisponível";
    $("#filter-summary").textContent=name(st.region)+" · "+yr;
    const cells=[
      ["clock","RECORTE HISTÓRICO",name(st.region)+" · "+yr,""],
      ["check","COBERTURA HORÁRIA",fmt(s.hours,0)+" / "+fmt(s.expected,0)+" h",s.hours!==s.expected?"warn":""],
      ["database","DIAS ANALISADOS",fmt(s.valid,0)+" de "+fmt(rows.length,0)+(st.region==="SIN"?" dias SIN":" dias"),s.valid!==rows.length?"warn":""],
      ["info","METODOLOGIA","Hora de referência ONS · sem telemetria",""]
    ];
    $("#operational-status").innerHTML=cells.map(c=>'<div class="status-cell '+c[3]+'"><span class="status-icon">'+icon(c[0])+'</span><div class="status-info"><small>'+safe(c[1])+'</small><strong>'+safe(c[2])+'</strong></div></div>').join("");
  }
  function renderKPIs(data){
    const s=data.summary,p=data.previous?.summary||{},months=data.monthly,series=months.length>1?months:goodRows(data.rows).map(r=>({...r,renewable_pct:(r.generation_mwh>0?100*(r.hydro_mwh+r.wind_mwh+r.solar_mwh)/(r.hydro_mwh+r.wind_mwh+r.solar_mwh+r.thermal_mwh):null)}));
    const eg=compactEnergy(s.generation_mwh),el=compactEnergy(s.load_mwh);
    const peak=s.peak_load_mw>1000?[fmt(s.peak_load_mw/1000,2),"GWmed"]:[fmt(s.peak_load_mw,0),"MWmed"];
    $("#kpi-grid").innerHTML=[
      card("Geração reportada",eg[0],eg[1],"Quatro fontes · energia acumulada",delta(s.generation_mwh,p.generation_mwh),series.map(x=>x.generation_mwh),COLORS.generation,"bolt"),
      card("Demanda acumulada",el[0],el[1],"Energia demandada no recorte",delta(s.load_mwh,p.load_mwh),series.map(x=>x.load_mwh),COLORS.load,"wave"),
      card("Hidro + eólica + solar",fmt(s.renewable_pct,1),"%","Parcela identificada nas quatro fontes",delta(s.renewable_pct,p.renewable_pct,true),series.map(x=>x.renewable_pct),COLORS.renewable,"leaf"),
      card("Pico de carga · 1h",peak[0],peak[1],s.peak_date?dateLabel(s.peak_date)+" · "+String(s.peak_hour).padStart(2,"0")+"h ONS":"Sem pico elegível",delta(s.peak_load_mw,p.peak_load_mw),series.map(x=>x.peak_load_mw),COLORS.amber||COLORS.solar,"pulse")
    ].join("");
    if(data.previous)$("#kpi-grid").setAttribute("title","Comparações com "+monthLabel(data.previous.from)+" a "+monthLabel(data.previous.to)+" (mesma quantidade de meses).");else $("#kpi-grid").removeAttribute("title");
    const total=SRC.reduce((a,x)=>a+num(s[x.field]),0);
    $("#exec-mix").innerHTML=SRC.map(x=>{const share=total>0?100*num(s[x.field])/total:0;return '<div class="mix-item" style="--source:'+x.color+'"><i class="mix-dot"></i><span class="mix-name">'+safe(x.short)+'</span><span class="mix-percent">'+(total>0?pct(share):"—")+'</span><div class="mix-bar"><span style="width:'+Math.max(0,Math.min(100,share))+'%"></span></div></div>'}).join("");
  }
  function renderInsights(data){
    const s=data.summary,p=data.previous?.summary,months=data.monthly,dominant=SRC.reduce((a,b)=>num(s[a.field])>=num(s[b.field])?a:b);
    const vals=months.filter(r=>finite(r.load_mwh));
    const mean=vals.length?vals.reduce((a,x)=>a+x.load_mwh,0)/vals.length:0;
    const cv=mean?100*Math.sqrt(vals.reduce((a,x)=>a+Math.pow(x.load_mwh-mean,2),0)/vals.length)/mean:null;
    const entries=[
      {col:COLORS.cyan,ico:"pulse",title:"Pico histórico observado",body:s.peak_date?fmt(s.peak_load_mw,0)+" MWmed em "+dateLabel(s.peak_date)+". Média horária, não limite instalado.":"Sem observação elegível."},
      {col:COLORS.renewable,ico:"leaf",title:"Composição das fontes",body:s.valid?dominant.label+" lidera as fontes reportadas; hidro + eólica + solar somam "+pct(s.renewable_pct)+".":"Sem dias completos."},
      {col:COLORS.amber,ico:"alert",title:"Variação no recorte",body:cv!==null?(months.length>1?"CV dos totais mensais de demanda: "+pct(cv)+". Não indica risco de falta.":"Apenas um mês selecionado; sem comparação sazonal."):"Acompanhe sazonalidade e cobertura."}
    ];
    $("#executive-insights").innerHTML=entries.map(e=>'<div class="attention-item" style="--attention:'+e.col+'">'+icon(e.ico)+'<div><strong>'+safe(e.title)+'</strong><p>'+safe(e.body)+'</p></div></div>').join("");
  }
  function baseLayout(extra={}){
    const narrow=window.innerWidth<=760;
    return {paper_bgcolor:"rgba(0,0,0,0)",plot_bgcolor:"rgba(0,0,0,0)",font:{family:'system-ui,"Segoe UI",sans-serif',size:narrow?10:11,color:COLORS.muted},
      margin:{l:narrow?42:52,r:12,t:8,b:48},autosize:true,showlegend:true,legend:{orientation:"h",x:0,y:1.09,font:{size:10},bgcolor:"rgba(0,0,0,0)",itemclick:"toggle",itemdoubleclick:"toggleothers"},
      hoverlabel:{bgcolor:COLORS["chart-hover"],bordercolor:COLORS.accent,font:{color:COLORS.text,size:11}},xaxis:{gridcolor:COLORS["chart-grid"],linecolor:COLORS["chart-axis"],zeroline:false,tickfont:{size:10},automargin:true},yaxis:{gridcolor:COLORS["chart-grid"],linecolor:COLORS["chart-axis"],zeroline:false,tickfont:{size:10},automargin:true},...extra}
  }
  const CONFIG={displayModeBar:false,responsive:true,scrollZoom:false,displaylogo:false,showTips:false,doubleClick:"reset",locale:"pt-BR"};
  function empty(id,msg){
    const el=typeof id==="string"?document.getElementById(id):id;
    if(el?.data)Plotly.purge(el);if(el){el.innerHTML='<div class="empty-chart">'+safe(msg)+'</div>';el.dataset.ready="false"}
    return Promise.resolve(false)
  }
  function plot(id,data,layout={}){
    const el=document.getElementById(id);if(!el)return Promise.resolve(false);
    if(!window.Plotly)return empty(el,"Plotly local não foi encontrado.");
    if(!data.length)return empty(el,"Sem dados elegíveis para este recorte.");
    el.dataset.ready="false";if(!el.data)el.innerHTML="";
    return Promise.resolve(Plotly.react(el,data,layout,CONFIG)).then(()=>{el.dataset.ready="true";return true})
  }
  function seriesTrace(x,y,label,color,opts={}){
    return {x,y,type:"scatter",mode:"lines+markers",name:label,line:{color,width:2.3},marker:{size:4,color},connectgaps:false,hovertemplate:"%{x}<br>"+safe(label)+": %{y:,.2f}<extra></extra>",...opts}
  }
  function monthTrend(id,data,short=false){
    const m=data.monthly.filter(r=>r.valid),x=m.map(r=>r.month+"-01");
    const tr=[seriesTrace(x,m.map(r=>r.generation_mwh/1000),"Geração",COLORS.generation,{hovertemplate:"%{x|%m/%Y}<br>Geração: %{y:,.2f} GWh<extra></extra>"}),seriesTrace(x,m.map(r=>r.load_mwh/1000),"Demanda",COLORS.load,{line:{color:COLORS.load,width:2,dash:"dot"},hovertemplate:"%{x|%m/%Y}<br>Demanda: %{y:,.2f} GWh<extra></extra>"})];
    return m.length?plot(id,tr,baseLayout({margin:{l:48,r:9,t:30,b:39},xaxis:{type:"date",tickformat:"%m/%y",nticks:short?5:8,gridcolor:COLORS["chart-grid"],automargin:true},yaxis:{title:{text:"GWh",font:{size:10}},gridcolor:COLORS["chart-grid"],automargin:true},hovermode:"x unified"})):empty(id,"Sem dias completos na seleção.");
  }
  function mixDonut(id,data){
    const s=data.summary;
    const vals=SRC.map(a=>num(s[a.field])/1000);
    const total=vals.reduce((a,b)=>a+b,0);
    return total>0?plot(id,[{type:"pie",labels:SRC.map(x=>x.label),values:vals,marker:{colors:SRC.map(x=>x.color),line:{color:COLORS.panel,width:2}},hole:.64,textinfo:"percent",textposition:"inside",sort:false,direction:"clockwise",hovertemplate:"%{label}<br>%{value:,.2f} GWh (%{percent})<extra></extra>",showlegend:true}],baseLayout({margin:{l:0,r:0,t:2,b:33},legend:{orientation:"h",x:.5,xanchor:"center",y:-.05,font:{size:9}},annotations:[{text:"<b>"+energyText(s.generation_mwh)+"</b><br>QUATRO FONTES",showarrow:false,font:{size:window.innerWidth<=760?13:15,color:COLORS.text},x:.5,y:.5}]})):empty(id,"Sem geração elegível.");
  }
  let geographyTraceCache=null;
  function geographyTraces(){
    if(geographyTraceCache)return geographyTraceCache;
    let g=D.geojson || D.geography || {};if(typeof g==="string"){try{g=JSON.parse(g)}catch(e){g={}}}
    const features=Array.isArray(g.features)?g.features:[];
    geographyTraceCache=features.map(f=>{
      const coords=f.geometry?.type==="MultiPolygon"?f.geometry.coordinates:[f.geometry?.coordinates||[]];
      const x=[],y=[];coords.forEach(poly=>poly.forEach(ring=>{ring.forEach(co=>{x.push(co[0]);y.push(co[1])});x.push(null);y.push(null)}));
      return {type:"scatter",mode:"lines",x,y,line:{color:COLORS["map-outline"],width:.95},fill:"toself",fillcolor:alpha(COLORS["map-fill"],.60),hoverinfo:"skip",showlegend:false,name:f.properties?.uf||"",meta:{role:"uf"}}
    }).filter(t=>t.x.length);
    return geographyTraceCache
  }
  function curve(a,b){
    const dx=b.lon-a.lon,dy=b.lat-a.lat,dist=Math.hypot(dx,dy)||1;
    const mx=(a.lon+b.lon)/2-dy/dist*1.05,my=(a.lat+b.lat)/2+dx/dist*1.05;
    // Keep visible/interactive flow lines away from schematic node marker centers.
    // The connection remains schematic and data-backed, not a physical route.
    const trim=Math.min(.33,3.5/dist),end=1-trim;
    return Array.from({length:22},(_,i)=>{const t=trim+(end-trim)*i/21,s=1-t;return [s*s*a.lon+2*s*t*mx+t*t*b.lon,s*s*a.lat+2*s*t*my+t*t*b.lat]})
  }
  function mapTraceValues(mode){
    const vals=NODES.map(n=>({n,s:summarize(rowsFor(n.id))}));
    const key=mode==="load"?"load_mwh":mode==="renewable"?"renewable_pct":"generation_mwh";
    return {vals,key,max:Math.max(0,...vals.map(x=>num(x.s[key])))}
  }
  function mapLegend(mode,flows){
    if(mode==="flow")return flows.length?"Setas: intercâmbio bruto observado em MWh, agregado por direção. Tamanho dos nós: geração histórica. Posições esquemáticas; seleção isola conexões incidentes.":"Sem intercâmbio positivo no recorte; nenhum trajeto inferido.";
    if(mode==="generation")return "Tamanho dos nós: geração reportada no período. Nós e posições esquemáticos, não instalações.";
    if(mode==="load")return "Tamanho dos nós: demanda acumulada no período. Os demais nós ficam como contexto territorial.";
    return "Tamanho dos nós: participação hidro + eólica + solar nas quatro fontes reportadas.";
  }
  function mapNodeButtons(mode){
    const {vals,key}=mapTraceValues(mode);const group=st.region==="SIN";
    const value=s=>key==="renewable_pct"?pct(s[key]):energyText(s[key]);
    $("#map-node-buttons").innerHTML='<button type="button" class="map-node-btn all-node '+(group?"active":"")+'" data-subsystem="SIN" aria-pressed="'+group+'"><span class="node-name">Todos · SIN</span><span class="node-value">Nacional</span></button>'+vals.map(({n,s})=>'<button type="button" class="map-node-btn '+(st.region===n.id?"active":"")+'" data-subsystem="'+n.id+'" aria-pressed="'+(st.region===n.id)+'"><strong class="node-code">'+n.id+'</strong><span class="node-name">'+safe(n.name)+'</span><span class="node-value">'+safe(value(s))+'</span></button>').join("");
  }
  function wireMap(el){
    if(!el.__energyMapped){
      el.__energyMapped=true;
      el.on("plotly_click",e=>{if(Date.now()<(el.__energyTouchUntil||0))return;const p=e?.points?.[0];const id=p?.data?.meta?.role==="subsystem"?p.data.meta.id:null;if(id&&BY_NODE[id]&&st.region!==id)setScope(id)});
      let start=null,lastTap=null;
      el.addEventListener("pointerdown",ev=>{if(ev.pointerType==="touch"){start={x:ev.clientX,y:ev.clientY};el.__energyTouchUntil=Date.now()+700}}, {passive:true});
      el.addEventListener("pointerup",ev=>{
        if(ev.pointerType!=="touch"||!start)return;
        if(Math.hypot(ev.clientX-start.x,ev.clientY-start.y)>12){start=null;return}start=null;
        const l=el._fullLayout,rect=el.getBoundingClientRect();if(!l?.xaxis||!l?.yaxis)return;
        const xx=l.xaxis,yy=l.yaxis;let best=null,dist=Infinity,bestNode=null,nodeDist=Infinity;
        (el.data||[]).forEach((t,curveNumber)=>{if(!["subsystem","flow"].includes(t.meta?.role)||t.visible===false||t.visible==="legendonly")return;t.x.forEach((vx,pointNumber)=>{const vy=t.y[pointNumber];if(!finite(vx)||!finite(vy))return;const px=rect.left+xx._offset+xx.l2p(vx),py=rect.top+yy._offset+yy.l2p(vy);const dd=Math.hypot(ev.clientX-px,ev.clientY-py);const candidate={curveNumber,pointNumber,id:t.meta.id,role:t.meta.role};if(t.meta.role==="subsystem"&&dd<=Number(t.marker?.size||30)/2+8&&dd<nodeDist){nodeDist=dd;bestNode=candidate}if(dd<dist){dist=dd;best=candidate}})});
        if(bestNode){best=bestNode;dist=nodeDist}
        if(best&&dist<32){
          if(best.role==="subsystem"&&lastTap?.id===best.id&&Date.now()-lastTap.time<1600){if(st.region!==best.id)setScope(best.id);lastTap=null;return}
          lastTap={id:best.id,time:Date.now()};try{Plotly.Fx.hover(el,[{curveNumber:best.curveNumber,pointNumber:best.pointNumber}]);}catch(e){/* accessible button alternative */}
        }
      },{passive:true});
    }
  }
  function flowColor(id){return COLORS["flow-"+id.toLowerCase()]}
  function renderFlowLegend(mode,flows){
    const overlay=$("#map-flow-overlay");
    overlay.hidden=mode!=="flow"||!flows.length;
    if(overlay.hidden)return;
    $("#map-flow-legend").innerHTML=flows.map(f=>{const k=f.origin+"→"+f.destination;return '<button type="button" class="map-flow-toggle" data-flow-toggle="'+k+'" aria-pressed="'+!hiddenFlows.has(k)+'" style="--flow-color:'+flowColor(f.origin)+'" title="Alternar '+safe(k)+'"><i></i><span>'+safe(f.origin+" → "+f.destination)+'</span><strong>'+safe(energyText(f.flow_mwh))+'</strong></button>'}).join("");
  }
  async function mapPlot(id,mode="flow"){
    const {vals,key,max}=mapTraceValues(mode),allFlows=mode==="flow"?flowGroups().filter(f=>f.flow_mwh>0):[];
    const flows=id==="chart-exec-map"?allFlows.filter(f=>!hiddenFlows.has(f.origin+"→"+f.destination)):allFlows;
    const maxFlow=Math.max(0,...allFlows.map(f=>f.flow_mwh));
    const data=geographyTraces().slice(),ann=[];
    // Plotly's reference projection is schematic latitude/longitude; UF geography has no measured values.
    flows.forEach(f=>{
      const a=BY_NODE[f.origin],b=BY_NODE[f.destination];if(!a||!b||a===b)return;
      const points=curve(a,b),width=1.1+4*Math.sqrt(f.flow_mwh/Math.max(1,maxFlow));
      const color=flowColor(f.origin);
      data.push({type:"scatter",mode:"lines+markers",x:points.map(p=>p[0]),y:points.map(p=>p[1]),line:{width,color,shape:"spline"},marker:{color,size:Math.max(2,width/2)},opacity:.92,showlegend:false,name:f.origin+" → "+f.destination,hovertemplate:"<b>"+safe(f.origin+" → "+f.destination)+"</b><br>Fluxo bruto: "+fmt(f.flow_mwh,0)+" MWh<br>Direção observada · recorte histórico<extra></extra>",meta:{role:"flow",origin:f.origin,destination:f.destination,flow_mwh:f.flow_mwh}});
      const p1=points[12],p0=points[9];ann.push({xref:"x",yref:"y",axref:"x",ayref:"y",x:p1[0],y:p1[1],ax:p0[0],ay:p0[1],showarrow:true,arrowhead:3,arrowsize:1.2,arrowwidth:Math.max(1,width*.62),arrowcolor:color,text:"",opacity:.95});
    });
    vals.forEach(({n,s})=>{
      const active=st.region==="SIN"||st.region===n.id,size=24+22*Math.sqrt(num(s[key])/Math.max(1,max));
      const valText=key==="renewable_pct"?pct(s[key]):energyText(s[key]);
      data.push({type:"scatter",mode:"markers+text",x:[n.lon],y:[n.lat],text:[n.id],textposition:"middle center",textfont:{color:active?COLORS.text:COLORS.text,size:12,family:"system-ui"},marker:{size:Math.max(25,size),color:active?COLORS["map-active"]:COLORS["map-node"],opacity:active?1:.7,line:{color:active?COLORS.cyan:COLORS["map-outline"],width:active?2.5:1.2}},name:n.name,showlegend:false,hovertemplate:"<b>"+safe(n.name)+" ("+n.id+")</b><br>Geração: "+fmt(s.generation_mwh,0)+" MWh<br>Demanda: "+fmt(s.load_mwh,0)+" MWh<br>Hidro + eólica + solar: "+pct(s.renewable_pct)+"<br>Posição esquemática<extra></extra>",meta:{role:"subsystem",id:n.id,generation_mwh:s.generation_mwh,load_mwh:s.load_mwh,renewable_pct:s.renewable_pct}});
      // Node value and short name are actual data labels; manual positioning is schematic.
      ann.push({x:n.lon,y:n.lat,xref:"x",yref:"y",showarrow:false,yshift:-29,xshift:n.id==="NE"?8:0,text:"<b>"+safe(valText)+"</b>",font:{color:active?COLORS.text:COLORS.muted,size:10},bgcolor:alpha(COLORS.panel,.88),borderpad:2});
    });
    const geometry=geographyTraces();
    const layout=baseLayout({showlegend:false,margin:{l:3,r:3,t:2,b:2},xaxis:{range:[-78,-30],visible:false,fixedrange:false,constrain:"domain",showgrid:false},yaxis:{range:[-36,7],visible:false,fixedrange:false,scaleanchor:"x",scaleratio:1,constrain:"domain",showgrid:false},dragmode:"pan",hovermode:"closest",hoverdistance:16,annotations:ann,uirevision:"energy-map-"+id});
    const ok=await plot(id,data,layout);if(ok){
      const el=document.getElementById(id);wireMap(el);
      el.dataset.geometryCount=String(geometry.length);el.dataset.routeCount=String(flows.length);
      el.setAttribute("aria-label","Mapa esquemático ONS com "+geometry.length+" contornos de UF e 4 subsistemas. "+mapLegend(mode,flows));
    }
    if(id==="chart-exec-map"){
      mapNodeButtons(mode);
      renderFlowLegend(mode,allFlows);
      $("#map-caption").textContent=mapLegend(mode,allFlows)+(mode==="flow"&&allFlows.length?" · "+flows.length+"/"+allFlows.length+" direções visíveis.":"")+" · Clique no nó ou botão para selecionar; no celular, toque para detalhes e toque novamente para selecionar. Contornos Natural Earth/GeoPandas, não limites elétricos.";
    }
    return ok
  }
  function zoom(id,factor){
    const el=document.getElementById(id),l=el?._fullLayout;
    if(!l?.xaxis||!l?.yaxis)return;
    const range=(arr)=>{const c=(arr[0]+arr[1])/2,h=(arr[1]-arr[0])/2*factor;return[c-h,c+h]};
    const xr=factor===0?[-78,-30]:range(l.xaxis.range),yr=factor===0?[-36,7]:range(l.yaxis.range);
    Plotly.relayout(el,{"xaxis.range":xr,"yaxis.range":yr})
  }
  function matrixPlots(data){
    const s=data.summary,m=data.monthly.filter(r=>r.valid),x=m.map(r=>r.month+"-01");
    $("#matrix-summary").textContent=name(st.region)+" · "+energyText(s.generation_mwh)+" · "+pct(s.renewable_pct)+" H/E/S";
    const sourceTraces=SRC.map(a=>({type:"bar",x,y:m.map(r=>num(r[a.field])/1000),name:a.label,marker:{color:a.color},hovertemplate:"%{x|%m/%Y}<br>"+a.label+": %{y:,.2f} GWh<extra></extra>"}));
    const regions=(st.region==="SIN"?NODES:[BY_NODE[st.region]]).filter(Boolean);
    const rs=regions.map(n=>({n,s:summarize(rowsFor(n.id))}));
    const byRegion=SRC.map(a=>({type:"bar",x:rs.map(r=>r.n.name),y:rs.map(r=>num(r.s[a.field])/1000),name:a.label,marker:{color:a.color},hovertemplate:"%{x}<br>"+a.label+": %{y:,.2f} GWh<extra></extra>"}));
    return Promise.all([mixDonut("chart-matrix-mix",data),m.length?plot("chart-matrix-time",sourceTraces,baseLayout({barmode:"stack",margin:{l:52,r:12,t:38,b:44},xaxis:{type:"date",tickformat:"%m/%y",nticks:8,automargin:true},yaxis:{title:"GWh",gridcolor:COLORS["chart-grid"]},hovermode:"x unified"})):empty("chart-matrix-time","Sem geração elegível."),rs.length?plot("chart-matrix-region",byRegion,baseLayout({barmode:"stack",margin:{l:65,r:12,t:30,b:70},yaxis:{title:"GWh",gridcolor:COLORS["chart-grid"]},xaxis:{automargin:true}})):empty("chart-matrix-region","Sem subsistema no recorte.")]);
  }
  function demandPlots(data){
    const s=data.summary,r=goodRows(data.rows),x=r.map(r=>r.date);
    $("#demand-summary").textContent=name(st.region)+" · "+energyText(s.load_mwh)+" · média diária "+energyText(s.mean_daily_load);
    const daily=[seriesTrace(x,r.map(a=>num(a.load_mwh)/1000),"Demanda diária (GWh)",COLORS.load,{mode:"lines",hovertemplate:"%{x|%d/%m/%Y}<br>Demanda: %{y:,.2f} GWh<extra></extra>"}),seriesTrace(x,r.map(a=>num(a.peak_load_mw)/1000),"Pico 1h (GWmed)",COLORS.solar,{mode:"lines",yaxis:"y2",hovertemplate:"%{x|%d/%m/%Y}<br>Pico: %{y:,.2f} GWmed<extra></extra>"})];
    const pr=(st.region==="SIN"?NPROFILES:PROFILES.filter(r=>r.subsystem_id===st.region)).filter(r=>range(r));
    const mkeys=Array.from(new Set(pr.map(r=>r.month))).sort(),hours=Array.from({length:24},(_,i)=>i);
    const pmap=new Map(pr.map(r=>[r.month+"-"+r.hour,r]));
    const z=mkeys.map(m=>hours.map(h=>finite(pmap.get(m+"-"+h)?.avg_load_mw)?Number(pmap.get(m+"-"+h).avg_load_mw):null));
    const custom=mkeys.map(m=>hours.map(h=>num(pmap.get(m+"-"+h)?.n_intervals)));
    const heat=[{type:"heatmap",x:hours.map(h=>String(h).padStart(2,"0")+"h"),y:mkeys.map(monthLabel),z,customdata:custom,colorscale:[[0,COLORS.panel],[.4,COLORS["map-active"]],[.75,COLORS.cyan],[1,COLORS.solar]],hoverongaps:false,colorbar:{title:"MWmed",thickness:10,tickfont:{size:9}},hovertemplate:"%{y} · %{x}<br>MWmed: %{z:,.0f}<br>Intervalos: %{customdata}<extra></extra>",showscale:true}];
    const top=r.slice().sort((a,b)=>num(b.peak_load_mw)-num(a.peak_load_mw)).slice(0,10).reverse();
    const peak=[{type:"bar",orientation:"h",x:top.map(a=>num(a.peak_load_mw)/1000),y:top.map(a=>dateLabel(a.date)),customdata:top.map(a=>String(a.peak_hour).padStart(2,"0")+"h"),marker:{color:COLORS.solar},hovertemplate:"%{y} · %{customdata}<br>Pico: %{x:,.2f} GWmed<extra></extra>"}];
    return Promise.all([r.length?plot("chart-demand-time",daily,baseLayout({margin:{l:54,r:59,t:35,b:43},xaxis:{type:"date",tickformat:"%m/%y",automargin:true,gridcolor:COLORS["chart-grid"]},yaxis:{title:"GWh/dia",gridcolor:COLORS["chart-grid"]},yaxis2:{title:"GWmed",overlaying:"y",side:"right",showgrid:false,automargin:true},hovermode:"x unified"})):empty("chart-demand-time","Sem dias completos."),pr.length?plot("chart-demand-heat",heat,baseLayout({showlegend:false,margin:{l:62,r:48,t:5,b:45},xaxis:{title:"Hora de referência ONS",tickmode:"array",tickvals:hours.filter(h=>h%3===0).map(h=>String(h).padStart(2,"0")+"h"),tickangle:0,automargin:true},yaxis:{autorange:"reversed",type:"category",automargin:true}})):empty("chart-demand-heat","Perfil horário indisponível."),top.length?plot("chart-demand-peak",peak,baseLayout({showlegend:false,margin:{l:91,r:19,t:8,b:42},xaxis:{title:"GWmed de carga",gridcolor:COLORS["chart-grid"]},yaxis:{automargin:true}})):empty("chart-demand-peak","Sem picos elegíveis.")]);
  }
  function territoryPlots(data){
    const flows=flowGroups().filter(f=>f.flow_mwh>0),all=flowGroups("SIN");
    $("#territory-summary").textContent=name(st.region)+" · "+fmt(flows.length,0)+" direções com valor positivo";
    const scope=st.region==="SIN"?NODES:NODES.filter(n=>n.id===st.region);
    $("#territory-table tbody").innerHTML=scope.map(n=>{
      const s=summarize(rowsFor(n.id)),inbound=all.filter(f=>f.destination===n.id).reduce((a,f)=>a+f.flow_mwh,0),outbound=all.filter(f=>f.origin===n.id).reduce((a,f)=>a+f.flow_mwh,0);
      return '<tr><td>'+safe(n.name)+'</td><td>'+fmt(s.load_mwh,0)+'</td><td>'+fmt(s.generation_mwh,0)+'</td><td>'+pct(s.renewable_pct)+'</td><td>'+fmt(s.peak_load_mw,2)+'</td><td>'+(FLOWS.length?fmt(inbound,0):"—")+'</td><td>'+(FLOWS.length?fmt(outbound,0):"—")+'</td></tr>'
    }).join("");
    const rev=flows.slice().reverse(),bar=[{type:"bar",orientation:"h",x:rev.map(f=>f.flow_mwh/1000),y:rev.map(f=>f.origin+" → "+f.destination),marker:{color:rev.map(f=>flowColor(f.origin))},hovertemplate:"%{y}<br>Intercâmbio bruto: %{x:,.2f} GWh<extra></extra>"}];
    return Promise.all([mapPlot("chart-territory-map","flow"),flows.length?plot("chart-territory-flow",bar,baseLayout({showlegend:false,margin:{l:90,r:20,t:10,b:40},xaxis:{title:"GWh brutos por direção",gridcolor:COLORS["chart-grid"]}})):empty("chart-territory-flow","Sem intercâmbio verificado no recorte.")])
  }
  function forecastPlots(data){
    const historical=goodRows(data.rows).sort((a,b)=>a.date.localeCompare(b.date));
    let fore=FORECAST.filter(r=>st.region==="SIN"||r.subsystem_id===st.region);
    const aggregate=st.region==="SIN";
    if(aggregate){
      fore=grouped(fore,r=>r.date).filter(([d,rs])=>new Set(rs.map(x=>x.subsystem_id)).size===4&&rs.every(x=>finite(x.forecast_mwh))).map(([date,rs])=>({date,forecast_mwh:rs.reduce((a,x)=>a+num(x.forecast_mwh),0)}));
    }
    fore.sort((a,b)=>a.date.localeCompare(b.date));
    const start=fore[0]?.date||"—",end=fore.at(-1)?.date||"—";
    $("#forecast-summary").textContent="Horizonte: "+dateLabel(start)+" — "+dateLabel(end)+" · "+name(st.region);
    $("#forecast-band-note").textContent=aggregate?"SIN: soma das projeções experimentais dos quatro subsistemas; sem faixa agregada. Retroprojeção fixa a partir do corte de 31/12/2025, não atualizada em tempo real.":"Faixa experimental marginal do subsistema. Retroprojeção fixa a partir do corte de 31/12/2025, não atualizada em tempo real nem garantia.";
    const traces=[];
    if(historical.length)traces.push(seriesTrace(historical.map(r=>r.date),historical.map(r=>r.load_mwh),"Histórico ONS",COLORS.hydro,{mode:"lines",hovertemplate:"%{x|%d/%m/%Y}<br>Histórico: %{y:,.0f} MWh/dia<extra></extra>"}));
    if(!aggregate&&fore.length&&fore.every(r=>finite(r.lower_mwh)&&finite(r.upper_mwh))){
      traces.push({type:"scatter",mode:"lines",x:fore.map(r=>r.date),y:fore.map(r=>r.lower_mwh),line:{width:0},hoverinfo:"skip",showlegend:false,legendgroup:"interval"});
      traces.push({type:"scatter",mode:"lines",x:fore.map(r=>r.date),y:fore.map(r=>r.upper_mwh),line:{width:0},fill:"tonexty",fillcolor:alpha(COLORS.forecast,.20),name:"Faixa experimental",legendgroup:"interval",hovertemplate:"%{x|%d/%m/%Y}<br>Limite superior: %{y:,.0f} MWh/dia<extra></extra>"});
    }
    if(fore.length)traces.push(seriesTrace(fore.map(r=>r.date),fore.map(r=>r.forecast_mwh),"Projeção experimental",COLORS.forecast,{mode:"lines",line:{color:COLORS.forecast,width:2.4,dash:"dash"},hovertemplate:"%{x|%d/%m/%Y}<br>Projeção: %{y:,.0f} MWh/dia<extra></extra>"}));
    const mm=METRICS.filter(r=>aggregate||r.subsystem_id===st.region);
    const modelName=m=>({sazonal_semanal_7d:"Sazonal semanal · 7d",sazonal_anual_364d:"Sazonal anual · 364d",ridge_calendario:"Ridge calendário"}[m]||m);
    $("#forecast-table tbody").innerHTML=mm.map(r=>'<tr><td>'+safe(r.subsystem_id)+'</td><td>'+safe(modelName(r.model))+'</td><td>'+safe(({development:"Desenvolvimento",calibration:"Calibração",holdout:"Holdout"})[r.split]||r.split)+'</td><td>'+fmt(r.mae,0)+'</td><td>'+fmt(r.rmse,0)+'</td><td>'+fmt(r.coverage,1)+'</td><td>'+fmt(r.n,0)+'</td><td class="tag-cell">'+(Number(r.selected)===1?"Sim":"—")+'</td></tr>').join("")||'<tr><td colspan="8">Sem métricas verificadas para esta seleção.</td></tr>';
    return traces.length?plot("chart-forecast-time",traces,baseLayout({margin:{l:63,r:15,t:33,b:48},xaxis:{type:"date",tickformat:"%m/%y",automargin:true},yaxis:{title:"MWh/dia",gridcolor:COLORS["chart-grid"]},hovermode:"x unified"})):empty("chart-forecast-time","Sem histórico ou projeção disponível.")
  }
  function pearson(xs,ys){const n=xs.length;if(n<3)return null;const a=xs.reduce((s,x)=>s+x,0)/n,b=ys.reduce((s,x)=>s+x,0)/n;let cov=0,vx=0,vy=0;for(let i=0;i<n;i++){cov+=(xs[i]-a)*(ys[i]-b);vx+=(xs[i]-a)**2;vy+=(ys[i]-b)**2}return vx>0&&vy>0?cov/Math.sqrt(vx*vy):null}
  function climatePlots(data){
    const monthlyMean=grouped(goodRows(data.rows),r=>Number(monthKey(r.date).slice(5,7))).map(([m,rs])=>({m,rs})).sort((a,b)=>a.m-b.m);
    const season=SRC.map(a=>seriesTrace(monthlyMean.map(r=>String(r.m).padStart(2,"0")),monthlyMean.map(r=>r.rs.reduce((s,x)=>s+num(x[a.field]),0)/Math.max(1,r.rs.length)/1000),a.label,a.color,{hovertemplate:"Mês %{x}<br>"+a.label+": %{y:,.2f} GWh/dia<extra></extra>"}));
    const cs=CLIMATE.filter(r=>range(r)&&(st.region==="SIN"||r.subsystem_id===st.region)&&["precip_mm","avg_daily_load_mwh","avg_daily_hydro_mwh"].every(k=>finite(r[k])));
    $("#climate-export").disabled=cs.length===0;
    const note=$("#climate-note");
    let scatter=[];
    if(cs.length){
      const x=cs.map(r=>num(r.precip_mm)),load=cs.map(r=>num(r.avg_daily_load_mwh)/1000),hydro=cs.map(r=>num(r.avg_daily_hydro_mwh)/1000);
      note.textContent="Mirante de Santana (São Paulo, estação 83781) × médias diárias do subsistema SE/CO no mês. n="+cs.length+" meses. Pearson descritivo: chuva × demanda "+fmt(pearson(x,load),3)+"; chuva × hidro "+fmt(pearson(x,hydro),3)+". Chuva local não representa bacias do subsistema; sazonalidade/autocorrelação não controladas. Sem conclusão causal.";
      scatter=[{type:"scatter",mode:"markers",x,y:load,text:cs.map(r=>monthLabel(r.month)),marker:{size:9,color:COLORS.load},name:"Demanda SE/CO",hovertemplate:"%{text}<br>Chuva: %{x:.1f} mm/mês<br>Demanda: %{y:.1f} GWh/dia<extra></extra>"},{type:"scatter",mode:"markers",x,y:hydro,text:cs.map(r=>monthLabel(r.month)),marker:{size:9,color:COLORS.hydro},name:"Hidro SE/CO",hovertemplate:"%{text}<br>Chuva: %{x:.1f} mm/mês<br>Hidro: %{y:.1f} GWh/dia<extra></extra>"}];
    }else note.textContent="O estudo climático verificado é restrito ao Mirante de Santana (chuva mensal Jan–Dez/2024) combinado ao subsistema SE/CO. Selecione 2024 e SE/CO ou SIN para visualizar a amostra local. Não extrapolamos para outros períodos ou territórios.";
    return Promise.all([monthlyMean.length?plot("chart-climate-season",season,baseLayout({margin:{l:60,r:12,t:35,b:45},xaxis:{title:"Mês do ano",type:"category",automargin:true},yaxis:{title:"GWh/dia",gridcolor:COLORS["chart-grid"]},hovermode:"x unified"})):empty("chart-climate-season","Sem dados elegíveis."),scatter.length?plot("chart-climate-scatter",scatter,baseLayout({margin:{l:55,r:12,t:38,b:55},xaxis:{title:"Precipitação local (mm/mês)",gridcolor:COLORS["chart-grid"],automargin:true},yaxis:{title:"GWh/dia",gridcolor:COLORS["chart-grid"],automargin:true}})):empty("chart-climate-scatter","Sem meses comparáveis neste recorte.")])
  }
  function simulatorPlot(){
    const s=summarize(rowsFor());$("#sim-base").textContent=name(st.region)+" · "+monthLabel(st.from)+" — "+monthLabel(st.to)+" · "+fmt(s.valid,0)+" dias completos";
    const inputs=baselineInputs();
    $("#sim-demand-value").textContent=(inputs.demandChangePct>0?"+":"")+fmt(inputs.demandChangePct,0)+"%";
    $("#sim-thermal-value").textContent=fmt(inputs.thermalReplacementPct,0)+"%";$("#sim-wind-value").textContent=fmt(inputs.windSharePct,0)+"%";
    if(!s.valid||typeof window.simulateEnergy!=="function"){$("#sim-results").innerHTML='<p class="empty-chart">Simulador indisponível sem recorte completo e modelo local.</p>';simSnapshot=null;$("#sim-export").disabled=true;return empty("chart-sim-mix","Sem cenário elegível.")}
    let outputs;
    try{outputs=window.simulateEnergy(inputs)}catch(e){simSnapshot=null;$("#sim-export").disabled=true;$("#sim-results").textContent="Hipótese inválida.";return empty("chart-sim-mix","Hipótese inválida.")}
    if(!outputs?.baseline||!outputs?.scenario){simSnapshot=null;$("#sim-export").disabled=true;return empty("chart-sim-mix","Saída do modelo indisponível.")}
    $("#sim-export").disabled=false;
    simSnapshot={version:"1.0",region:st.region,from:st.from,to:st.to,inputs,outputs,unit:"MWh/dia",disclaimer:"Cenário hipotético contábil; não representa previsão operacional, capacidade, custo ou garantia de confiabilidade. Diferença geração menos demanda não é déficit/sobra do sistema."}
    const b=outputs.baseline,h=outputs.scenario;
    const metric=(label,v,base,unit=" MWh/dia",d=0)=>'<div class="sim-metric"><span>'+safe(label)+'</span><strong>'+fmt(v,d)+safe(unit)+'</strong><small>Base: '+fmt(base,d)+safe(unit)+'</small></div>';
    $("#sim-results").innerHTML=metric("Demanda modelada",h.load_mwh,b.load_mwh)+metric("Geração total (quatro fontes)",h.generation_mwh,b.generation_mwh)+metric("Térmica deslocada",outputs.replaced_thermal_mwh,0)+metric("Hidro + eólica + solar",h.renewable_pct,b.renewable_pct,"%",1)+metric("Diferença geração − carga",h.balance_mwh,b.balance_mwh)+metric("Eólica + solar",num(h.wind_mwh)+num(h.solar_mwh),num(b.wind_mwh)+num(b.solar_mwh));
    const traces=SRC.map(a=>({type:"bar",x:["Base histórica","Cenário hipotético"],y:[num(b[a.field]),num(h[a.field])],name:a.label,marker:{color:a.color},hovertemplate:"%{x}<br>"+a.label+": %{y:,.0f} MWh/dia<extra></extra>"}));
    return plot("chart-sim-mix",traces,baseLayout({barmode:"stack",margin:{l:60,r:12,t:35,b:45},yaxis:{title:"MWh/dia",gridcolor:COLORS["chart-grid"]},xaxis:{automargin:true}}))
  }
  function governance(data){
    const s=data.summary,meta=D.meta||{};
    const source=$("#governance-source");
    source.innerHTML='<p><strong>ONS — Operador Nacional do Sistema Elétrico.</strong> Histórico de Balanço de Energia nos Subsistemas e Intercâmbios entre Subsistemas, agregados de intervalos horários. Licença CC BY (ONS), atribuição e transformações documentadas.</p><p><a href="https://dados.ons.org.br/dataset/balanco-energia-subsistema" target="_blank" rel="noopener noreferrer">Balanço de Energia nos Subsistemas</a> · <a href="https://dados.ons.org.br/dataset/intercambio-nacional" target="_blank" rel="noopener noreferrer">Intercâmbios entre Subsistemas</a>.</p><p>ANEEL, EPE e INMET investigados; não houve mistura de capacidade instalada, balanços de natureza distinta ou clima sem compatibilidade. A amostra climática local é separada e limitada.</p><p>Contornos de UF: Natural Earth (domínio público), tratados para exibição com GeoPandas; não são limites de subsistemas elétricos.</p><p>Período oficial: '+safe(dateLabel(firstDate))+' a '+safe(dateLabel(cutoff))+'. <a href="docs/sources.md">Fontes e licenças</a> · <a href="docs/data_dictionary.md">Dicionário de dados</a>.</p>';
    $("#governance-coverage").innerHTML='<p><strong>'+safe(name(st.region))+' · '+safe(monthLabel(st.from))+' a '+safe(monthLabel(st.to))+'</strong></p><ul><li>Observações diárias elegíveis: '+fmt(s.valid,0)+' de '+fmt(s.rows,0)+'.</li><li>Horas observadas: '+fmt(s.hours,0)+' de '+fmt(s.expected,0)+' esperadas.</li><li>Totais usam dias completos e valores válidos. Ausências não são zeros e não há imputação na interface.</li><li>Exportação CSV inclui os registros diários selecionados e flag de completude.</li><li>Sem telemetria; não informa situação atual do sistema.</li></ul><p>Versão 1.0, relatório de métodos em <a href="docs/methodology.md">metodologia</a>.</p>';
    return Promise.resolve(true)
  }
  function fillFilters(){
    $("#from-month").innerHTML=monthList.map(m=>'<option value="'+safe(m)+'">'+safe(monthLabel(m))+'</option>').join("");
    $("#to-month").innerHTML=$("#from-month").innerHTML;
    $("#region").innerHTML='<option value="SIN">SIN · Brasil (agregado ONS)</option>'+NODES.map(n=>'<option value="'+n.id+'">'+safe(n.name)+'</option>').join("");
    $("#from-month").value=st.from;$("#to-month").value=st.to;$("#region").value=st.region;$("#map-mode").value=st.mapMode;
    if(!FLOWS.length){const f=$("#map-mode option[value=flow]");if(f)f.disabled=true;}
  }
  function setScope(id){
    if(id!=="SIN"&&!BY_NODE[id])return;
    st.region=id;$("#region").value=id;render();
  }
  function setView(id){
    if(!$("#view-"+id))return;
    st.view=id;document.documentElement.dataset.activeView="loading";
    $$(".view").forEach(el=>el.hidden=el.id!=="view-"+id);
    $$("[data-view]").forEach(b=>{b.classList.toggle("active",b.dataset.view===id);if(b.dataset.view===id)b.setAttribute("aria-current","page");else b.removeAttribute("aria-current")});
    closeDrawer();window.scrollTo({top:0,behavior:"auto"});render();
  }
  function render(){
    const seq=++renderSeq,v=st.view;
    const run=async()=>{if(seq!==renderSeq)return;
      document.documentElement.dataset.activeView="loading";const data=stateSummary();renderStatus(data);
      if(v==="executive"){renderKPIs(data);renderInsights(data);await Promise.all([mapPlot("chart-exec-map",st.mapMode),monthTrend("chart-exec-trend",data,true),mixDonut("chart-exec-mix",data)])}
      else if(v==="matrix")await matrixPlots(data);
      else if(v==="demand")await demandPlots(data);
      else if(v==="territory")await territoryPlots(data);
      else if(v==="forecast")await forecastPlots(data);
      else if(v==="climate")await climatePlots(data);
      else if(v==="simulator")await simulatorPlot();
      else if(v==="governance")await governance(data);
      if(seq===renderSeq)document.documentElement.dataset.activeView=v;
    };
    currentRender=currentRender.catch(()=>{}).then(run).catch(e=>{console.error("Falha na renderização Energy:",e);toast("Não foi possível carregar uma visualização. Verifique os dados locais.");if(seq===renderSeq)document.documentElement.dataset.activeView=v});
    return currentRender
  }
  function closeDrawer(){$("#app").classList.remove("drawer-open");$("#mobile-menu").setAttribute("aria-expanded","false");$("#drawer-overlay").hidden=true}
  function openDrawer(){$("#app").classList.add("drawer-open");$("#mobile-menu").setAttribute("aria-expanded","true");$("#drawer-overlay").hidden=false}
  function download(name,txt,type){
    const url=URL.createObjectURL(new Blob([txt],{type}));const a=document.createElement("a");a.href=url;a.download=name;document.body.append(a);a.click();a.remove();setTimeout(()=>URL.revokeObjectURL(url),1000);
    toast("Arquivo exportado: "+name)
  }
  function csv(){
    const rows=rowsFor();if(!rows.length){toast("Não existem dados no recorte.");return}
    const cols=["date","subsystem_id","subsystem","observed_hours","expected_hours","complete_day","load_mwh","hydro_mwh","thermal_mwh","wind_mwh","solar_mwh","generation_mwh","peak_load_mw","min_load_mw","load_mean_mw","peak_hour","net_interchange_mwh"];
    const cell=v=>v===null||v===undefined?"":('"'+String(v).replace(/"/g,'""')+'"');
    download("energy_historico_"+st.region+"_"+st.from+"_"+st.to+".csv","\ufeff"+cols.join(",")+"\n"+rows.map(r=>cols.map(k=>cell(r[k])).join(",")).join("\n")+"\n","text/csv;charset=utf-8")
  }
  $("#from-month").addEventListener("change",e=>{st.from=e.target.value;if(st.from>st.to){st.to=st.from;$("#to-month").value=st.to}render()});
  $("#to-month").addEventListener("change",e=>{st.to=e.target.value;if(st.to<st.from){st.from=st.to;$("#from-month").value=st.from}render()});
  $("#region").addEventListener("change",e=>setScope(e.target.value));
  $("#reset-filters").addEventListener("click",()=>{hiddenFlows.clear();st.from=defaultFrom;st.to=defaultTo;st.region="SIN";st.mapMode=FLOWS.length?"flow":"generation";fillFilters();render();toast("Recorte original restaurado.")});
  $("#map-mode").addEventListener("change",e=>{st.mapMode=e.target.value;render()});
  $("#map-flow-overlay").open=window.innerWidth>1450;
  $("#map-flow-legend").addEventListener("click",e=>{const b=e.target.closest("[data-flow-toggle]");if(!b)return;const k=b.dataset.flowToggle;hiddenFlows.has(k)?hiddenFlows.delete(k):hiddenFlows.add(k);render()});
  $("#map-zoom-in").addEventListener("click",()=>zoom("chart-exec-map",.78));
  $("#map-zoom-out").addEventListener("click",()=>zoom("chart-exec-map",1.28));
  $("#map-reset").addEventListener("click",()=>zoom("chart-exec-map",0));
  $("#territory-zoom-in").addEventListener("click",()=>zoom("chart-territory-map",.78));
  $("#territory-zoom-out").addEventListener("click",()=>zoom("chart-territory-map",1.28));
  $("#map-node-buttons").addEventListener("click",e=>{const b=e.target.closest("[data-subsystem]");if(b)setScope(b.dataset.subsystem)});
  $$("[data-view]").forEach(b=>b.addEventListener("click",()=>setView(b.dataset.view)));
  $("#close-menu")?.addEventListener("click",closeDrawer);
  $("#mobile-menu").addEventListener("click",()=>$("#app").classList.contains("drawer-open")?closeDrawer():openDrawer());
  $("#drawer-overlay").addEventListener("click",closeDrawer);
  document.addEventListener("keydown",e=>{if(e.key==="Escape")closeDrawer()});
  $("#collapse-menu").addEventListener("click",()=>{const expanded=!$("#app").classList.toggle("collapsed");$("#collapse-menu").setAttribute("aria-expanded",String(expanded));setTimeout(()=>$$(".view:not([hidden]) .chart[data-ready=true]").forEach(c=>Plotly.Plots.resize(c)),220)});
  $("#download-csv").addEventListener("click",csv);
  $("#quick-open").addEventListener("click",()=>setView("simulator"));
  ["sim-demand","sim-thermal","sim-wind"].forEach(id=>$("#"+id).addEventListener("input",()=>{if(st.view==="simulator")simulatorPlot()}));
  $("#sim-reset").addEventListener("click",()=>{$("#sim-demand").value=0;$("#sim-thermal").value=0;$("#sim-wind").value=50;simulatorPlot()});
  $("#sim-export").addEventListener("click",()=>{if(simSnapshot)download("energy_cenario_"+st.region+"_"+st.from+"_"+st.to+".json",JSON.stringify(simSnapshot,null,2),"application/json")});
  $$("[data-chart]").forEach(btn=>btn.addEventListener("click",async()=>{
    const chart=document.getElementById(btn.dataset.chart);if(!chart?.data||chart.dataset.ready!=="true"){toast("Gráfico indisponível para exportação.");return}
    try{await Plotly.downloadImage(chart,{format:"png",filename:"energy_"+btn.dataset.chart+"_"+st.region,width:1200,height:750,scale:1});toast("Imagem PNG exportada.")}catch(e){toast("Não foi possível exportar a imagem.")}
  }));
  window.ENERGY_APP={
    getState:()=>({...st}),
    getRows:()=>rowsFor().map(r=>({...r})),
    getSummary:()=>({...summarize(rowsFor())}),
    getFlows:()=>flowGroups().map(r=>({...r})),getMapHiddenFlows:()=>Array.from(hiddenFlows),
    getScenario:()=>simSnapshot?JSON.parse(JSON.stringify(simSnapshot)):null,
    whenReady:()=>currentRender,
    goTo:setView,
    setScope
  };
  hydrate();fillFilters();render();
})();
