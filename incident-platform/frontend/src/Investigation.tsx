import { useEffect, useRef, useState } from 'react';
import { api, ApiError, type Investigation as Snapshot } from './api';
import './investigation.css';

const display = (v: string) => v.replaceAll('_', ' ');
const date = (v: string) => { const parsed = new Date(v); return Number.isNaN(parsed.valueOf()) ? v : parsed.toLocaleString(undefined, { dateStyle: 'medium', timeStyle: 'short' }); };
const score = (v: number) => Number.isFinite(v) ? v.toFixed(2) : 'Unavailable';
const message = (e: unknown) => e instanceof Error ? e.message : 'Unable to reach the backend';

function References({ title, ids }: {title: string; ids: string[]}) {
  return <div className="references"><strong>{title} <span>{ids.length}</span></strong>{ids.length ? <ul>{ids.map(id => <li key={id}><code>{id}</code></li>)}</ul> : <p>None recorded.</p>}</div>;
}
function Investigation({ incidentId, onCompleted, compact = false }: {incidentId: string; onCompleted?: () => void; compact?: boolean}) {
  const [view, setView] = useState<'assessment'|'hypotheses'|'evidence'>('assessment');
  const [latest, setLatest] = useState<Snapshot | null>(null);
  const [history, setHistory] = useState<Snapshot[]>([]);
  const [selected, setSelected] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [filter, setFilter] = useState('all');
  const [query, setQuery] = useState('');
  const [page, setPage] = useState(0);
  const [readRevision, setReadRevision] = useState(0);
  const submitting = useRef(false);
  const request = useRef<AbortController | null>(null);
  useEffect(() => {
    const controller = new AbortController();
    setLoading(true); setLatest(null); setHistory([]); setSelected(null); setError(null); setHistoryError(null); setFilter('all'); setQuery(''); setPage(0);
    Promise.allSettled([api.investigation(incidentId, controller.signal), api.history(incidentId, controller.signal)]).then(([current, previous]) => {
      if (controller.signal.aborted) return;
      if (current.status === 'fulfilled') { setLatest(current.value); setSelected(current.value.run_id); }
      else if (!(current.reason instanceof ApiError && current.reason.status === 404)) setError(message(current.reason));
      if (previous.status === 'fulfilled') setHistory(previous.value); else setHistoryError(message(previous.reason));
      setLoading(false);
    });
    return () => { controller.abort(); request.current?.abort(); request.current = null; submitting.current = false; };
  }, [incidentId, readRevision]);
  async function run(refresh: boolean) {
    if (submitting.current) return;
    submitting.current = true; setBusy(true); setError(null);
    const controller = new AbortController(); request.current = controller;
    try {
      const result = await api.investigate(incidentId, refresh, controller.signal);
      if (controller.signal.aborted) return;
      setLatest(result); setSelected(result.run_id); onCompleted?.();
      try { const items = await api.history(incidentId, controller.signal); if (!controller.signal.aborted) { setHistory(items); setHistoryError(null); } }
      catch (e) { if (!controller.signal.aborted) setHistoryError(message(e)); }
    } catch (e) { if (!controller.signal.aborted) setError(message(e)); }
    finally { if (!controller.signal.aborted) { submitting.current = false; setBusy(false); request.current = null; } }
  }
  const snapshots = latest && !history.some(item => item.run_id === latest.run_id) ? [latest, ...history] : history;
  const snapshot = selected === latest?.run_id ? latest : snapshots.find(item => item.run_id === selected) ?? null;
  const timeline = (snapshot?.timeline ?? []).filter(item => (filter === 'all' || item.type === filter) && (!query.trim() || [item.name, item.type, item.service_id ?? '', item.event_id, item.telemetry_id, item.source].some(v => v.toLowerCase().includes(query.trim().toLowerCase()))));
  const pageSize = 25;
  const currentPage = Math.min(page, Math.max(0, Math.ceil(timeline.length / pageSize) - 1));
  const visibleTimeline = timeline.slice(currentPage * pageSize, (currentPage + 1) * pageSize);
  const types = [...new Set((snapshot?.timeline ?? []).map(item => item.type))];
  return <section id="investigation-workspace" className="investigation" aria-label="Investigation workspace">
    <div className="investigation-heading"><div><span className="section-kicker">EVIDENCE &amp; DIAGNOSIS</span><h2>Investigation workspace</h2><p>Review the persisted evidence and deterministic assessment.</p></div><button className="primary-button" disabled={loading || busy || (!!error && !latest)} onClick={() => void run(!!latest)}>{busy ? 'Investigation running…' : latest ? 'Refresh investigation' : 'Start investigation'}</button></div>
    <p className="provider-disclaimer">Starting or refreshing is explicit and may use the configured LLM provider, subject to backend limits. Opening this page uses GET requests only.</p>
    {busy && <p className="investigation-loading" role="status">Investigation requested. Waiting for the backend to complete; progress is not streamed.</p>}
    {error && <p className="notice error" role="alert">Investigation unavailable: {error}</p>}
    {historyError && <p className="notice error" role="alert">History unavailable: {historyError}</p>}
    {(error || historyError) && <button className="retry-read" disabled={busy || loading} onClick={() => setReadRevision(n => n + 1)}>Retry loading investigation</button>}
    {loading ? <p className="state">Loading investigation…</p> : !snapshot ? <div className="empty-investigation"><strong>{error ? 'Investigation status is unavailable' : 'No investigation available'}</strong><p>{error ? 'The existing investigation could not be retrieved.' : 'Start an investigation to create an evidence-based snapshot. No request is run automatically.'}</p></div> : <>
      <div className="snapshot-bar"><div><span className="section-kicker">DISPLAYED SNAPSHOT</span><strong>{snapshot.run_id === latest?.run_id ? 'Latest investigation' : 'Historical investigation'}</strong><code>{snapshot.run_id}</code></div><label>Investigation history<select aria-label="Investigation history" value={selected ?? ''} onChange={e => {setSelected(e.target.value); setPage(0);}}>{snapshots.map((item, index) => <option key={item.run_id} value={item.run_id}>{item.run_id === latest?.run_id ? 'Latest' : `Snapshot ${index + 1}`} · {item.run_id.slice(0,8)}</option>)}</select></label></div>
      {compact && <nav className="subnav" aria-label="Investigation sections">{([['assessment','Assessment'],['hypotheses','Hypotheses'],['evidence','Evidence & timeline']] as const).map(([id,name]) => <button key={id} className={view===id?'selected':''} aria-pressed={view===id} onClick={()=>setView(id)}>{name}</button>)}</nav>}
      <div className="workflow" hidden={compact && view !== 'assessment'}><div><span className="section-kicker">RECORDED WORKFLOW</span><h3>Investigation stages</h3></div><div className="stages">{(snapshot.stages ?? []).map((stage, index) => <span key={stage}><b>{String(index+1).padStart(2,'0')}</b>{display(stage)}</span>)}</div><p>Stages recorded in this completed snapshot; individual durations and live progress are not available.</p></div>
      <div className="investigation-grid" hidden={compact && view !== 'assessment'}><section className="investigation-card diagnosis"><span className="section-kicker">DETERMINISTIC ASSESSMENT</span><div className="diagnosis-title"><h3>{snapshot.status === 'diagnosed' ? snapshot.root_cause || 'Diagnosis recorded' : 'Inconclusive diagnosis'}</h3><span className={`diagnosis-pill ${snapshot.status}`}>{display(snapshot.status)}</span></div><p>{snapshot.status === 'diagnosed' ? 'The selected hypothesis is an evidence-based inference, not proof of causation.' : 'No root cause was selected. Candidate hypotheses remain possibilities, not confirmed causes.'}</p><div className="score-line"><strong>{score(snapshot.confidence)}</strong><span>selected-cause confidence<br/><small>Uncalibrated heuristic, not a probability</small></span></div>{snapshot.provider_output?.diagnosis_explanation && <p className="explanation">{snapshot.provider_output.diagnosis_explanation}</p>}<References title="Supporting evidence IDs" ids={snapshot.supporting_evidence_ids ?? []}/><References title="Contradictory evidence IDs" ids={snapshot.contradictory_evidence_ids ?? []}/><p className="evidence-caveat">Evidence IDs are provided without a direct evidence-to-telemetry mapping in this API response.</p></section>
      <section className="investigation-card provider-card"><span className="section-kicker">PROVIDER TRANSPARENCY</span><h3>{snapshot.provider_status === 'validated_advisory' ? 'Validated advisory' : snapshot.provider_status === 'deterministic_fallback' ? 'Deterministic fallback' : display(snapshot.provider_status || 'Unavailable')}</h3><p>Diagnosis and confidence are controlled by deterministic evaluation. Provider advisory does not independently confirm a root cause or change scores.</p><dl><dt>Recorded status</dt><dd>{display(snapshot.provider_status || 'unavailable')}</dd><dt>Recorded reason</dt><dd>{display(snapshot.provider_reason || 'unavailable')}</dd><dt>Investigation window</dt><dd>{date(snapshot.window_start)} – {date(snapshot.window_end)}</dd></dl><h4>Missing evidence</h4>{snapshot.missing_evidence?.length ? <ul>{snapshot.missing_evidence.map((v,i) => <li key={i}>{v}</li>)}</ul> : <p>None listed.</p>}<h4>Snapshot limitations</h4><p className="historical-note">Preserved as recorded; older messages can conflict with the recorded provider status.</p><ul>{(snapshot.limitations ?? []).map((v,i) => <li key={i}>{v}</li>)}</ul></section></div>
      <section hidden={compact && view !== 'hypotheses'} className="investigation-card"><div className="card-heading"><div><span className="section-kicker">COMPETING EXPLANATIONS</span><h3>Hypothesis analysis</h3></div><span className="muted">Ranked by recorded heuristic score</span></div>{snapshot.hypotheses?.length ? snapshot.hypotheses.map((h, index) => <details className="hypothesis" key={h.id}><summary><span className="hyp-rank">{String(index+1).padStart(2,'0')}</span><span className="hyp-name"><strong>{h.title}</strong><small>{snapshot.status === 'diagnosed' && snapshot.root_cause === h.title ? 'Selected hypothesis' : 'Candidate hypothesis'}</small></span><b>{score(h.confidence)}</b></summary><div className="hyp-body"><p>{h.explanation}</p><p>Component: <code>{h.affected_component || 'Not available'}</code></p><div className="components">{Object.entries(h.confidence_components ?? {}).map(([key,value]) => <div key={key}><span>{display(key)}</span><strong>{Array.isArray(value) ? (value.length ? value.join(', ') : 'None') : String(value)}</strong></div>)}</div><div className="ref-grid"><References title="Supporting evidence IDs" ids={h.supporting_evidence_ids ?? []}/><References title="Contradictory evidence IDs" ids={h.contradictory_evidence_ids ?? []}/></div><p>Missing: {h.missing_evidence?.length ? h.missing_evidence.join(', ') : 'None listed'}</p></div></details>) : <p className="state">No hypotheses recorded.</p>}</section>
      <section hidden={compact && view !== 'evidence'} className="investigation-card"><div className="card-heading"><div><span className="section-kicker">OBSERVATIONS &amp; INFERENCE</span><h3>Causal chain</h3></div></div>{snapshot.causal_chain?.length ? snapshot.causal_chain.map((step,index) => <div className="chain-step" key={index}><span className="chain-number">{index+1}</span><div><strong>{step.condition}</strong><span className="chain-kind">{step.relationship}</span><p>{step.explanation}</p><small>Service {step.service_id} · {date(step.start)}{step.end !== step.start ? ` – ${date(step.end)}` : ''}</small><References title="Telemetry IDs" ids={step.telemetry_ids ?? []}/></div></div>) : <p className="state">No causal chain recorded for this snapshot.</p>}</section>
      <section hidden={compact && view !== 'evidence'} className="investigation-card"><div className="card-heading"><div><span className="section-kicker">PERSISTED OBSERVATIONS</span><h3>Evidence timeline</h3><p>Telemetry metadata and identifiers returned in this snapshot.</p></div><span className="muted">{timeline.length} of {(snapshot.timeline ?? []).length} events</span></div><div className="timeline-filters"><label><span className="sr-only">Filter telemetry type</span><select value={filter} onChange={e => {setFilter(e.target.value); setPage(0);}}><option value="all">All telemetry types</option>{types.map(type => <option key={type} value={type}>{display(type)}</option>)}</select></label><label className="search"><span className="sr-only">Search telemetry</span><input placeholder="Search name, source or ID" value={query} onChange={e => {setQuery(e.target.value); setPage(0);}}/></label></div><div className="timeline-list">{timeline.length ? visibleTimeline.map(item => <div className="timeline-item" key={item.telemetry_id}><div><strong>{item.name}</strong><span>{display(item.type)} · {date(item.occurred_at)}</span></div><details><summary>References</summary><p>Telemetry ID: <code>{item.telemetry_id}</code><br/>Event ID: <code>{item.event_id}</code><br/>Service ID: <code>{item.service_id || 'Not available'}</code><br/>Source: {item.source}</p></details></div>) : <p className="state">No matching telemetry observations.</p>}</div>{timeline.length > pageSize && <div className="timeline-pagination" aria-label="Telemetry pages"><span aria-live="polite">Showing {currentPage * pageSize + 1} to {Math.min((currentPage + 1) * pageSize, timeline.length)} of {timeline.length} matching events</span><div><button disabled={currentPage === 0} onClick={() => setPage(currentPage - 1)}>Previous</button><button disabled={(currentPage + 1) * pageSize >= timeline.length} onClick={() => setPage(currentPage + 1)}>Next</button></div></div>}</section>
      <div className="investigation-grid" hidden={compact && view !== 'evidence'}><section className="investigation-card"><span className="section-kicker">OBSERVED RELATIONSHIPS</span><h3>Dependencies</h3>{snapshot.dependencies?.length ? snapshot.dependencies.map((d,i) => <div className="observation" key={i}><code>{d.source_service_id}</code><span> → </span><code>{d.destination_service_id}</code><p>{date(d.observed_at)} · {d.provenance}</p><small>Observation ID: {d.observation_id || 'Not available'}</small></div>) : <p className="state">No dependency observations recorded.</p>}</section><section className="investigation-card"><span className="section-kicker">RECOVERY</span><h3>Recovery observations</h3>{snapshot.recovery_observations?.length ? snapshot.recovery_observations.map((o,i) => <div className="observation" key={i}><strong>{o.condition}</strong><p>{date(o.occurred_at)} · Service <code>{o.service_id}</code></p><small>Telemetry ID: {o.telemetry_id}</small></div>) : <p className="state">No recovery observations recorded.</p>}</section></div>
    </>}
  </section>;
}
export default Investigation;
