import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { api, type Health, type Incident } from './api';
import Investigation from './Investigation';
import Reports from './Reports';
import './design.css';
import './readability.css';

type Load<T> = { data: T | null; error: string | null; loading: boolean };
const initial = <T,>(): Load<T> => ({ data: null, error: null, loading: true });
const time = (value: string | null) => value ? new Date(value).toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }) : 'Not available';
const label = (value: string) => value.replaceAll('_', ' ');
const short = (value: string | null) => value ? `${value.slice(0, 8)}…` : 'Not available';
const active = (item: Incident) => item.status !== 'closed';
const failure = (e: unknown) => e instanceof Error ? e.message : 'Unable to reach the backend';

function Icon({ name, size = 20 }: { name: string; size?: number }) {
  const paths: Record<string, React.ReactNode> = {
    grid: <><rect x="3" y="3" width="7" height="7" rx="1.5"/><rect x="14" y="3" width="7" height="7" rx="1.5"/><rect x="3" y="14" width="7" height="7" rx="1.5"/><rect x="14" y="14" width="7" height="7" rx="1.5"/></>,
    pulse: <><path d="M3 12h4l3-7 4 14 3-7h4"/></>,
    arrow: <><path d="M5 12h14M14 7l5 5-5 5"/></>,
    refresh: <><path d="M20 7v5h-5M4 17v-5h5"/><path d="M5.6 9a7 7 0 0 1 11.8-2L20 12M4 12l2.6 5a7 7 0 0 0 11.8-2"/></>,
    search: <><circle cx="11" cy="11" r="7"/><path d="m16 16 4 4"/></>,
    shield: <><path d="M12 22s8-4 8-11V5l-8-3-8 3v6c0 7 8 11 8 11Z"/><path d="m9 12 2 2 4-4"/></>,
  };
  return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.6" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{paths[name]}</svg>;
}
function Badge({ value }: { value: string }) { return <span className={`badge badge-${value.toLowerCase()}`}><span className="badge-dot"/>{label(value)}</span>; }
function App() {
  const [health, setHealth] = useState<Load<Health>>(initial);
  const [incidents, setIncidents] = useState<Load<Incident[]>>(initial);
  const [detail, setDetail] = useState<Load<Incident>>(initial);
  const [detailRevision, setDetailRevision] = useState(0);
  const [route, setRoute] = useState(() => window.location.hash || '#/');
  const [search, setSearch] = useState('');
  const [investigationRevision, setInvestigationRevision] = useState(0);
  const [detailView, setDetailView] = useState<'overview'|'investigation'|'report'>('overview');
  const [severity, setSeverity] = useState('all');
  const [status, setStatus] = useState('all');
  const [sort, setSort] = useState('newest');
  const [updated, setUpdated] = useState<Date | null>(null);
  const [refreshing, setRefreshing] = useState(false);
  const controller = useRef<AbortController | null>(null);
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const detailId = route.startsWith('#/incidents/') ? route.slice('#/incidents/'.length) : null;
  const isList = route === '#/incidents';

  const refresh = useCallback(async () => {
    if (controller.current) return;
    if (timer.current) clearTimeout(timer.current);
    const current = new AbortController(); controller.current = current; setRefreshing(true);
    const [h, i] = await Promise.allSettled([api.health(current.signal), api.incidents(current.signal)]);
    if (!current.signal.aborted) {
      setHealth(h.status === 'fulfilled' ? { data: h.value, error: null, loading: false } : { data: null, error: failure(h.reason), loading: false });
      setIncidents(i.status === 'fulfilled' ? { data: i.value, error: null, loading: false } : { data: null, error: failure(i.reason), loading: false });
      setUpdated(new Date()); setRefreshing(false);
      controller.current = null;
      timer.current = setTimeout(refresh, 30000);
    }
  }, []);
  useEffect(() => { void refresh(); return () => { controller.current?.abort(); controller.current = null; if (timer.current) clearTimeout(timer.current); }; }, [refresh]);
  useEffect(() => { const changed = () => setRoute(window.location.hash || '#/'); window.addEventListener('hashchange', changed); return () => window.removeEventListener('hashchange', changed); }, []);
  useEffect(() => {
    if (!detailId) return;
    setDetailView('overview');
    const c = new AbortController(); setDetail(initial());
    api.incident(detailId, c.signal).then(data => setDetail({data, error: null, loading: false})).catch(e => { if (!c.signal.aborted) setDetail({data: null, error: failure(e), loading: false}); });
    return () => c.abort();
  }, [detailId, detailRevision]);
  const filtered = useMemo(() => (incidents.data ?? []).filter(item => {
    const q = search.trim().toLowerCase();
    return (!q || [item.title, item.id, item.category, item.target_id, item.affected_service_id ?? ''].some(v => v.toLowerCase().includes(q))) &&
      (severity === 'all' || item.severity === severity) && (status === 'all' || (status === 'active' ? active(item) : item.status === 'closed'));
  }).sort((a,b) => sort === 'oldest' ? Date.parse(a.detection_timestamp) - Date.parse(b.detection_timestamp) : Date.parse(b.detection_timestamp) - Date.parse(a.detection_timestamp)), [incidents.data, search, severity, status, sort]);
  const list = incidents.data;
  return <div className="app">
    <aside className="sidebar"><a className="brand" href="#/"><span className="brand-mark">N<span>.</span></span><span>NEXORA<small>INCIDENT INTELLIGENCE</small></span></a>
      <div className="nav-label">WORKSPACE</div><nav aria-label="Main navigation"><a className={!isList && !detailId ? 'nav active' : 'nav'} href="#/"><Icon name="grid"/> Overview</a><a className={isList || detailId ? 'nav active' : 'nav'} href="#/incidents"><Icon name="pulse"/> Incidents <span className="nav-count">{list ? list.filter(active).length : '—'}</span></a></nav>
      <div className="sidebar-bottom"><Icon name="shield"/><div><strong>Read-only by design</strong><small>Monitoring workspace</small></div></div>
    </aside>
    <div className="main"><header className="topbar"><div className="breadcrumb">WORKSPACE <span>/</span> {detailId ? 'INCIDENT DETAIL' : isList ? 'INCIDENTS' : 'OVERVIEW'}</div><div className="top-right"><span className="live"><i/> 30s AUTO REFRESH</span><span className="avatar">N</span></div></header>
      <main className="content">
        <div className="heading"><div><div className="eyebrow"><span/> INCIDENT INTELLIGENCE <b>/</b> {detailId ? 'DETAIL' : isList ? 'INCIDENTS' : 'OVERVIEW'}</div><h1>{detailId ? 'Incident overview' : isList ? 'Incident register' : 'Operations overview'}</h1><p>{detailId ? 'A closer look at the recorded incident.' : isList ? 'Review and filter incidents recorded by the platform.' : 'A clear view of the signals that need your attention.'}</p></div><button className="refresh" onClick={() => void refresh()} disabled={refreshing}><Icon name="refresh" size={16}/> {refreshing ? 'Refreshing…' : 'Refresh data'}</button></div>
        {!isList && !detailId && <><section className="overview-hero"><div><span className="hero-kicker">INTELLIGENCE FOR OPERATIONS</span><h2>Clarity when<br/><em>it matters most.</em></h2><p>Follow the signal from detection to human review. Your incident intelligence workspace, in one place.</p><a href="#/incidents">Explore incidents <Icon name="arrow" size={16}/></a></div><div className="hero-aside"><span>THE WORKFLOW</span><div><b>01</b><strong>Observe</strong><small>Monitor the signal</small></div><div><b>02</b><strong>Understand</strong><small>Investigate evidence</small></div><div><b>03</b><strong>Review</strong><small>Keep humans in control</small></div></div></section><div className="section-heading"><div><span className="section-kicker">AT A GLANCE</span><h2>Current picture</h2></div><span className="updated">{updated ? `Last checked ${time(updated.toISOString())}` : 'Waiting for first update'}</span></div>
          <div className="stats"><Stat title="Active incidents" value={list ? String(list.filter(active).length).padStart(2,'0') : '—'} note="Currently not closed" color="orange"/><Stat title="Critical incidents" value={list ? String(list.filter(i => active(i) && i.severity === 'critical').length).padStart(2,'0') : '—'} note="Active · critical severity" color="red"/><Stat title="Closed incidents" value={list ? String(list.filter(i => !active(i)).length).padStart(2,'0') : '—'} note="In recent incident records" color="green"/><Stat title="Records returned" value={list ? String(list.length).padStart(2,'0') : '—'} note="Up to 500 recent incidents" color="blue"/></div>
          {incidents.error && <div role="alert" className="notice error">Incident data unavailable: {incidents.error}</div>}
          <div className="dashboard-grid"><section className="panel activity"><div className="panel-header"><div><span className="section-kicker">INCIDENT ACTIVITY</span><h2>Recent incidents</h2><p>Latest recorded activity across your workspace</p></div><a className="text-link" href="#/incidents">View all <Icon name="arrow" size={16}/></a></div><IncidentRows items={(list ?? []).slice(0,5)} loading={incidents.loading} error={incidents.error}/></section>
          <section className="panel health"><div className="panel-header"><div><span className="section-kicker">SYSTEM STATUS</span><h2>Platform health</h2><p>Connectivity at the last check</p></div><span className="health-icon"><Icon name="pulse"/></span></div>
            {health.loading ? <p className="state">Checking platform health…</p> : health.error ? <p className="notice error" role="alert">Health unavailable: {health.error}</p> : <div className="health-rows"><div><span>Platform API</span><Badge value={health.data?.status === 'ok' ? 'operational' : 'degraded'}/></div><div><span>Internal database</span><Badge value={health.data?.database_status ?? 'unavailable'}/></div></div>}
            <div className="health-note"><Icon name="shield" size={17}/><p><strong>Monitoring stays read-only</strong><br/>Target and service health feeds are not exposed by the current API.</p></div></section></div>
          <section className="distribution"><div><span className="section-kicker">THE INCIDENT MIX</span><h2>Severity at a glance</h2><p>A breakdown of the records currently returned by the API.</p></div><div className="distribution-items">{['critical','high','medium','low'].map((level) => { const count=list?.filter(i=>i.severity===level).length; return <div key={level}><span className={`severity-swatch ${level}`}/><strong>{label(level)}</strong><b>{count ?? '?'}</b></div>; })}</div></section><div className="footnote">Showing the most recent 500 incidents returned by the API. Counts are not lifetime totals.</div></>}
        {isList && <section className="panel register"><div className="panel-header"><div><span className="section-kicker">INCIDENT REGISTER</span><h2>All incidents</h2><p>Search within the latest 500 records</p></div><span className="record-count">{list ? `${filtered.length} shown` : 'Unavailable'}</span></div><div className="filters"><label className="search"><Icon name="search" size={18}/><input aria-label="Search incidents" placeholder="Search incidents, IDs or category" value={search} onChange={e => setSearch(e.target.value)}/></label><label><span className="sr-only">Filter by severity</span><select value={severity} onChange={e => setSeverity(e.target.value)}><option value="all">All severities</option>{['critical','high','medium','low'].map(x => <option key={x} value={x}>{label(x)}</option>)}</select></label><label><span className="sr-only">Filter by status</span><select value={status} onChange={e => setStatus(e.target.value)}><option value="all">All statuses</option><option value="active">Active</option><option value="closed">Closed</option></select></label><label><span className="sr-only">Sort incidents</span><select value={sort} onChange={e => setSort(e.target.value)}><option value="newest">Newest first</option><option value="oldest">Oldest first</option></select></label><button className="clear-filters" onClick={() => { setSearch(''); setSeverity('all'); setStatus('all'); setSort('newest'); }}>Clear filters</button></div><IncidentRows items={filtered} loading={incidents.loading} error={incidents.error}/></section>}
        {detailId && <section className="panel detail"><a className="back-link" href="#/incidents">? Back to incidents</a>{detail.loading ? <p className="state">Loading incident?</p> : detail.error ? <div className="notice error" role="alert">Incident unavailable: {detail.error} <button className="retry-read" onClick={() => setDetailRevision(n => n + 1)}>Retry loading incident</button></div> : detail.data && <><div className="detail-head"><div><span className="section-kicker">INCIDENT / {short(detail.data.id)}</span><h2>{detail.data.title}</h2><p>{detail.data.reason || 'No description available.'}</p></div><div className="badges"><Badge value={detail.data.severity}/><Badge value={detail.data.status}/></div></div>
          <nav className="case-nav" aria-label="Incident workspace">{([['overview','01','Overview'],['investigation','02','Investigation'],['report','03','Report & review']] as const).map(([id,num,name]) => <button key={id} className={detailView===id?'selected':''} aria-pressed={detailView===id} onClick={()=>setDetailView(id)}><span>{num}</span>{name}</button>)}</nav>
          <div hidden={detailView!=='overview'} className="case-overview"><div className="case-intro"><div><span className="section-kicker">THE INCIDENT AT A GLANCE</span><h3>Start with the facts.</h3><p>Review when this incident was detected and where it was observed. Continue to the investigation to understand the evidence and diagnosis.</p></div><button className="primary-button" onClick={()=>setDetailView('investigation')}>Explore investigation ?</button></div><dl className="details-grid"><div><dt>Detected</dt><dd>{time(detail.data.detection_timestamp)}</dd></div><div><dt>Resolved</dt><dd>{time(detail.data.resolved_timestamp)}</dd></div><div><dt>Category</dt><dd>{label(detail.data.category)}</dd></div><div><dt>Service ID</dt><dd className="mono">{detail.data.affected_service_id || 'Not available'}</dd></div><div><dt>Target ID</dt><dd className="mono">{detail.data.target_id}</dd></div><div><dt>Incident ID</dt><dd className="mono">{detail.data.id}</dd></div></dl><div className="case-path"><div><b>01</b><strong>Understand</strong><span>Read the incident record</span></div><div><b>02</b><strong>Investigate</strong><span>Explore findings and evidence</span></div><div><b>03</b><strong>Review</strong><span>Read the report and human decision</span></div></div></div>
          <div hidden={detailView!=='investigation'}><Investigation compact key={detail.data.id} incidentId={detail.data.id} onCompleted={() => setInvestigationRevision(n => n + 1)}/></div><div hidden={detailView!=='report'}><Reports compact key={`${detail.data.id}:${investigationRevision}`} incidentId={detail.data.id} onInvestigate={()=>setDetailView('investigation')}/></div></>}</section>}
        <footer><span> NEXORA <b> / </b> INCIDENT INTELLIGENCE</span><span>READ-ONLY MONITORING</span></footer>
      </main></div></div>;
}
function Stat({title,value,note,color}:{title:string;value:string;note:string;color:string}) { return <div className="stat"><div className="stat-top"><span>{title}</span><span className={`stat-indicator ${color}`}/></div><div className="stat-value">{value}</div><div className="stat-note"><span className={`small-dot ${color}`}/>{note}</div></div>; }
function IncidentRows({items,loading,error}:{items:Incident[];loading:boolean;error:string|null}) {
  if (loading) return <p className="state">Loading incidents…</p>;
  if (error) return <p className="state">Incident data is unavailable.</p>;
  if (!items.length) return <p className="state">No incidents to show.</p>;
  return <div className="rows">{items.map(item => <a className="incident-row" key={item.id} href={`#/incidents/${item.id}`}><div className={`row-icon ${item.severity}`}><Icon name="pulse" size={18}/></div><div className="row-title"><strong>{item.title}</strong><span>{label(item.category)} <b>·</b> Service {short(item.affected_service_id)}</span></div><div className="row-meta"><Badge value={item.severity}/><Badge value={item.status}/></div><div className="row-time">{time(item.detection_timestamp)}</div><span className="row-arrow"><Icon name="arrow" size={17}/></span></a>)}</div>;
}
export default App;
