import React,{useEffect,useState,useMemo} from 'react';
import {createRoot} from 'react-dom/client';
import {ResponsiveContainer,LineChart,Line,XAxis,YAxis,CartesianGrid,Tooltip,Legend} from 'recharts';
import {translations} from './i18n';
import './style.css';
const API=import.meta.env.DEV?'http://127.0.0.1:5000/api':'/api'; // dev: Vite on 5173 calls Flask; build: served by Flask itself
const pages=['information','overview','balance','battery','sensors','future','data'];
const assets=import.meta.env.BASE_URL+'logos/';
function Flag({lang}){
 if(lang==='en')return <svg viewBox="0 0 60 30" aria-hidden="true"><rect width="60" height="30" fill="#012169"/><path d="M0 0L60 30M60 0L0 30" stroke="white" strokeWidth="6"/><path d="M0 0L30 15M60 30L30 15" stroke="#C8102E" strokeWidth="2" transform="translate(0 1.5)"/><path d="M60 0L30 15M0 30L30 15" stroke="#C8102E" strokeWidth="2" transform="translate(0 -1.5)"/><path d="M30 0V30M0 15H60" stroke="white" strokeWidth="10"/><path d="M30 0V30M0 15H60" stroke="#C8102E" strokeWidth="6"/></svg>;
 return <svg viewBox="0 0 60 30" aria-hidden="true"><path fill="#FF0000" d="M0 0H60V10H0Z"/><path fill="#fff" d="M0 10H60V20H0Z"/><path fill="#171796" d="M0 20H60V30H0Z"/><defs><clipPath id="hrShield"><path d="M23 9H37V17Q37 22 30 25Q23 22 23 17Z"/></clipPath></defs><g clipPath="url(#hrShield)"><rect x="23" y="9" width="14" height="16" fill="white"/>{Array.from({length:25},(_,i)=>(Math.floor(i/5)+i%5)%2===0&&<rect key={i} x={23+i%5*2.8} y={9+Math.floor(i/5)*3.2} width="2.8" height="3.2" fill="#e31b23"/>)}</g><path d="M23 9H37V17Q37 22 30 25Q23 22 23 17Z" stroke="#bf1724" strokeWidth=".4" fill="none"/>{['#8bc6e4','#1d4482','#8bc6e4','#1d4482','#8bc6e4'].map((c,i)=><path key={i} d={`M${22+i*3.2} 5l3.2 1v4l-3.2-.5Z`} fill={c} stroke="white" strokeWidth=".4"/>)}</svg>;
}
// Application-owned calendar: labels follow the selected app language, not the browser UI.
const dateLocale=lang=>lang==='hr'?'hr-HR':'en-GB';
const isoDate=d=>`${d.getUTCFullYear()}-${String(d.getUTCMonth()+1).padStart(2,'0')}-${String(d.getUTCDate()).padStart(2,'0')}`;
const parseDate=s=>new Date(s+'T00:00:00Z');
const shiftDate=(s,n)=>{const d=parseDate(s);d.setUTCDate(d.getUTCDate()+n);return isoDate(d)};
function CalendarField({label,value,onChange,lang,anchor,open,setOpen}){
 const root=React.useRef(null);
 const [month,setMonth]=useState(()=> (value||anchor).slice(0,7)+'-01');
 const locale=dateLocale(lang), hr=lang==='hr';
 const dateFmt=new Intl.DateTimeFormat(locale,{day:'2-digit',month:'2-digit',year:'numeric',timeZone:'UTC'});
 const monthFmt=new Intl.DateTimeFormat(locale,{month:'long',year:'numeric',timeZone:'UTC'});
 const m=parseDate(month), y=m.getUTCFullYear(), mi=m.getUTCMonth();
 const offset=(m.getUTCDay()+6)%7, count=new Date(Date.UTC(y,mi+1,0)).getUTCDate();
 const days=Array.from({length:Math.ceil((offset+count)/7)*7},(_,i)=>i-offset+1);
 const changeMonth=n=>setMonth(isoDate(new Date(Date.UTC(y,mi+n,1))));
 useEffect(()=>{if(!open)return;const outside=e=>{if(!root.current?.contains(e.target))setOpen(false)};const escape=e=>{if(e.key==='Escape')setOpen(false)};document.addEventListener('pointerdown',outside);document.addEventListener('keydown',escape);return()=>{document.removeEventListener('pointerdown',outside);document.removeEventListener('keydown',escape)}},[open,setOpen]);
 const choose=s=>{onChange(s);setOpen(false)};
 return <div className="calendar-field" ref={root}>
  <span>{label}</span>
  <button type="button" className="calendar-trigger" aria-label={label+': '+(value?dateFmt.format(parseDate(value)):(hr?'Odaberite datum':'Select date'))} aria-expanded={open} onClick={()=>{if(!open)setMonth((value||anchor).slice(0,7)+'-01');setOpen(!open)}}>
   <span>{value?dateFmt.format(parseDate(value)):(hr?'Odaberite datum':'Select date')}</span><svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.7" aria-hidden="true"><rect x="3" y="5" width="18" height="16" rx="2"/><path d="M7 3v4m10-4v4M3 10h18"/></svg>
  </button>
  {open&&<div className="calendar-popover" role="dialog" aria-label={label}>
   <div className="calendar-header"><button type="button" onClick={()=>changeMonth(-1)} aria-label={hr?'Prethodni mjesec':'Previous month'}>‹</button><strong aria-live="polite">{monthFmt.format(m)}</strong><button type="button" onClick={()=>changeMonth(1)} aria-label={hr?'Sljedeći mjesec':'Next month'}>›</button></div>
   <div className="calendar-grid">{(hr?['Po','Ut','Sr','Če','Pe','Su','Ne']:['Mo','Tu','We','Th','Fr','Sa','Su']).map(d=><span className="calendar-weekday" key={d}>{d}</span>)}{days.map((d,i)=>{if(d<1||d>count)return <span key={i}/>;const s=isoDate(new Date(Date.UTC(y,mi,d)));return <button type="button" key={i} className={'calendar-day'+(s===value?' chosen':'')} aria-label={dateFmt.format(parseDate(s))} aria-pressed={s===value} onClick={()=>choose(s)}>{d}</button>})}</div>
   <div className="calendar-actions"><button type="button" onClick={()=>choose('')}>{hr?'Izbriši':'Clear'}</button></div>
  </div>}
 </div>
}

function App(){
 const [lang,L]=useState(()=>{try{return localStorage.getItem('plan-profit-language')==='en'?'en':'hr'}catch{return 'hr'}});
 const t=translations[lang];
 const fmt=(n,d=2)=>Number(n).toLocaleString(lang==='hr'?'hr-HR':'en-GB',{maximumFractionDigits:d,minimumFractionDigits:d});
 const [openCalendar,setOpenCalendar]=useState(null);
 const [info,setInfo]=useState(null),[rows,setRows]=useState([]),[start,S]=useState('2025-01-01'),[end,E]=useState('2025-01-01'),[page,P]=useState('overview'),[error,Err]=useState(''),[busy,B]=useState(true);
 useEffect(()=>{document.documentElement.lang=lang;try{localStorage.setItem('plan-profit-language',lang)}catch{}},[lang]);
 useEffect(()=>{fetch(API+'/info').then(r=>{if(!r.ok)throw Error();return r.json()}).then(x=>{setInfo(x);if(x.first_date){const first=x.first_date.slice(0,4)+'-01-01';S(first);E(first)}}).catch(()=>Err('infoError'));},[]);
 useEffect(()=>{let active=true; B(true);Err('');fetch(`${API}/measurements?start=${start}&end=${end||'9999-12-31'}`).then(r=>{if(!r.ok)throw Error();return r.json()}).then(x=>{if(active)setRows(x)}).catch(()=>{if(active){Err('dataError');setRows([])}}).finally(()=>{if(active)B(false)});return()=>{active=false}},[start,end]);
 const totals=useMemo(()=>Object.fromEntries(['pv_kw','load_kw','unserved_kw','curtailed_kw','charge_kw','discharge_kw'].map(k=>[k,rows.reduce((s,r)=>s+r[k]*.25,0)])),[rows]);
 const last=rows.at(-1), coverage=totals.load_kw?100*(1-totals.unserved_kw/totals.load_kw):0;
 const graph=(title,series,unit,domain,note)=> <section className="panel"><h3>{title}</h3>{note&&<p className="info-source">{note}</p>}<ResponsiveContainer width="100%" height={280}><LineChart data={rows}><CartesianGrid stroke="#e7edf3" strokeDasharray="3 3"/><XAxis dataKey="timestamp" tickFormatter={v=>v.slice(5,16).replace('T',' ')} minTickGap={48} tick={{fontSize:11}}/><YAxis unit={' '+unit} domain={domain} tick={{fontSize:11}}/><Tooltip formatter={(v,n)=>[fmt(v)+' '+unit,n]} labelFormatter={v=>v.replace('T',' ')}/><Legend/>{series.map(([k,n,c])=><Line key={k} type="linear" dataKey={k} name={n} stroke={c} dot={false} strokeWidth={2} isAnimationActive={false}/>)}</LineChart></ResponsiveContainer></section>;
 const card=(label,value,foot)=><section className="panel metric"><small>{label}</small><strong>{value}</strong><span>{foot}</span></section>;
 const isInfo=page==='information', isFuture=page==='future';
 const anchor=(info?.first_date||'2025-01-01').slice(0,4)+'-01-01';
 const setStart=s=>{S(s);if(s&&end&&s>end)E(s)};
 const setEnd=s=>{E(s);if(s&&start&&s<start)S(s)};
 const selectPage=n=>{setOpenCalendar(null);P(n);document.querySelector('main')?.scrollTo(0,0)};
 return <div className="layout">
  <aside><div className="fsb-logo"><img src={assets+'fsb.png'} alt={t.fsbAlt}/></div><div className="brand brand-spacer" aria-hidden="true">⚡ PLAN<span>PROFIT</span><small>ENERGY LAB</small></div><nav>{pages.map(n=><button key={n} className={n===page?'active':''} aria-current={n===page?'page':undefined} onClick={()=>selectPage(n)}>{t[n]}</button>)}</nav>
   <footer className="funding-footer"><div className="funding-content"><img src={assets+(lang==='hr'?'hrzz-hr.jpg':'hrzz-en.jpg')} alt={t.hrzzAlt}/><div><p><span className="funding-statement">{t.funding.split(' [')[0]} </span><span className="funding-project-id">{'['+t.funding.split(' [')[1]}</span></p><p>{t.disclaimer}</p></div></div></footer>
  </aside>
  <div className="workspace">
   <main>
    <header><h1>{t[page]}</h1><div className="language-switch" aria-label={lang==='hr'?'Jezik':'Language'}><span className="project-logo-placeholder"><img src={assets+'plan-profit-ez.png'} alt="Plan-Profit-EZ" /></span>{['hr','en'].map(l=><button key={l} className={lang===l?'selected':''} title={l==='hr'?'Hrvatski':'English'} aria-label={l==='hr'?'Hrvatski':'English'} aria-pressed={lang===l} onClick={()=>L(l)}><Flag lang={l}/></button>)}</div></header>
    {isInfo?<><section className="panel info-panel"><h3>{t.infoTitle}</h3><p>{t.infoIntro}</p><h3>{t.systemTitle}</h3><p>{t.systemText}</p></section><section className="panel info-panel"><h3>{t.howTitle}</h3><dl>{t.howSteps.map(([name,desc])=><React.Fragment key={name}><dt>{name}</dt><dd>{desc}{name===t.data&&<div className="data-sources"><strong>{t.sourcesTitle}</strong><p>{t.pvSource} <a href="https://www.renewables.ninja/" target="_blank" rel="noopener noreferrer">Renewables.ninja</a>.</p><p>{t.meteoSource} <a href="https://open-meteo.com/en/docs" target="_blank" rel="noopener noreferrer">Open-Meteo</a>.</p><p className="info-source">{t.meteoNote}</p></div>}</dd></React.Fragment>)}</dl><p>{t.dateHelp}</p></section><section className="panel info-panel"><h3>{t.githubTitle}</h3><p><a href="https://github.com/FSB-TNT-Group/Plan-Profit-EZ-HRZZ-Research-Project-" target="_blank" rel="noopener noreferrer">{t.githubLink}</a></p></section></>:isFuture?<section className="panel info-panel"><h3>{t.futureTitle}</h3><p>{t.futureText}</p></section>:<>
    <div className="filters"><CalendarField label={t.from} value={start} onChange={setStart} lang={lang} anchor={anchor} open={openCalendar==='start'} setOpen={v=>setOpenCalendar(v?'start':null)}/><CalendarField label={t.to} value={end} onChange={setEnd} lang={lang} anchor={anchor} open={openCalendar==='end'} setOpen={v=>setOpenCalendar(v?'end':null)}/>{[1,7,30].map(n=><button key={n} onClick={()=>{const first=start||anchor;S(first);E(shiftDate(first,n-1));setOpenCalendar(null)}}>{n} {t.days}</button>)}</div>
    {error?<p role="alert">{t[error]}</p>:busy?<p>{t.loading}</p>:!rows.length?<p>{t.noData}</p>:<>
     {(page==='overview'||page==='balance')&&<><div className="metrics">{card(t.pv,fmt(totals.pv_kw)+' kWh',fmt(1.88)+' kWp')}{card(t.load,fmt(totals.load_kw)+' kWh',t.dc)}{card(t.endSoc,fmt(last.soc_pct,1)+' %',t.capacity)}{card(t.coverage,fmt(coverage,1)+' %',t.servedShare)}</div>{graph(t.energyProfile,[['pv_kw',t.pv,'#12a98a'],['load_kw',t.load,'#477ce0'],['unserved_kw',t.unserved,'#dc7552']],'kW')}<div className="metrics">{card(t.charge,fmt(totals.charge_kw)+' kWh',t.dcSide)}{card(t.discharge,fmt(totals.discharge_kw)+' kWh',t.dcSide)}{card(t.unserved,fmt(totals.unserved_kw)+' kWh',t.deficit)}{card(t.curtailed,fmt(totals.curtailed_kw)+' kWh',t.unused)}</div></>}
     {(page==='overview'||page==='battery')&&<>{graph(t.socChart,[['soc_pct','SOC','#12a98a']],'%')}{graph(t.batteryPower,[['charge_kw',t.charge,'#12a98a'],['discharge_kw',t.discharge,'#8764d5']],'kW')}</>}
     {page==='sensors'&&<>{graph(t.radiation,[['irradiance_wm2',t.irradiance,'#e5a33b']],'W/m²')}{graph(t.airTemp,[['temperature_c',t.temperature,'#d87655']],'°C')}{graph(t.humidity,[['relative_humidity_pct',t.humidity,'#477ce0']],'%', [0,100],t.humidityNote)}</>}
     {page==='data'&&<section className="panel"><h3>{t.records(rows.length)}</h3><button onClick={()=>{const keys=Object.keys(rows[0]);const b=new Blob([keys.join(',')+'\n'+rows.map(r=>keys.map(k=>r[k]).join(',')).join('\n')],{type:'text/csv'});const u=URL.createObjectURL(b);const a=document.createElement('a');a.href=u;a.download='measurements.csv';a.click();URL.revokeObjectURL(u)}}>{t.export}</button><div className="table"><table><thead><tr>{Object.keys(rows[0]).map(k=><th key={k}>{t.columns[k]||k}</th>)}</tr></thead><tbody>{rows.slice(0,200).map(r=><tr key={r.timestamp}>{Object.values(r).map((v,i)=><td key={i}>{typeof v==='number'?fmt(v,3):v}</td>)}</tr>)}</tbody></table></div></section>}
    </>}</>}
   </main>
  </div>
 </div>
}
createRoot(document.getElementById('root')).render(<App/>);
