import { useEffect, useRef, useState } from 'react';
import { api, ApiError, type Report, type Recommendation } from './api';
import './reports.css';

const show = (s: string) => s.replaceAll('_', ' ');
const when = (s: string) => { const d = new Date(s); return Number.isNaN(d.valueOf()) ? s : d.toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'}); };
const errorText = (e: unknown) => e instanceof Error ? e.message : 'Unable to reach the backend';
function Refs({ title, values }: {title:string; values:string[]}) { return <details className="report-refs"><summary>{title} · {values.length}</summary>{values.length ? <ul>{values.map((v,i) => <li key={i}><code>{v}</code></li>)}</ul> : <p>None recorded.</p>}</details>; }
function Items({ title, values }: {title:string; values:string[]}) { return <div className="package-item"><strong>{title}</strong>{values.length ? <ul>{values.map((v,i) => <li key={i}>{v}</li>)}</ul> : <p>None recorded.</p>}</div>; }

function ReviewForm({incidentId, reportId, recommendation, onReload}: {incidentId:string; reportId:string; recommendation:Recommendation; onReload:(signal:AbortSignal)=>Promise<void>}) {
  const [reviewer,setReviewer] = useState(''); const [reason,setReason] = useState('');
  const [choice,setChoice] = useState<'approved'|'rejected'|null>(null);
  const [busy,setBusy] = useState(false); const [notice,setNotice] = useState<string|null>(null); const [invalid,setInvalid] = useState(false);
  const [needsReload,setNeedsReload] = useState(false);
  const locked = useRef(false); const controller = useRef<AbortController|null>(null);
  useEffect(() => () => {controller.current?.abort();}, []);
  function prepare(decision:'approved'|'rejected') {
    if (!reviewer.trim() || reviewer.trim().length > 150 || reason.trim().length > 2000) { setInvalid(true); return; }
    setInvalid(false); setNotice(null); setChoice(decision);
  }
  async function submit() {
    if (!choice || locked.current || needsReload) return;
    locked.current=true; setBusy(true); setNotice(null); const c=new AbortController(); controller.current=c;
    try {
      await api.decide(incidentId,reportId,recommendation.id,{decision:choice,reviewer:reviewer.trim(),reason:reason.trim() || null},c.signal);
      await onReload(c.signal);
      if (!c.signal.aborted) {setChoice(null); setNotice('Decision recorded. No remediation was executed.');}
    } catch(e) {
      if (!c.signal.aborted && e instanceof ApiError && e.status === 409) {
        try { await onReload(c.signal); if (!c.signal.aborted) {setChoice(null); setNotice('Another decision already exists. The current persisted report has been reloaded.');} }
        catch { if (!c.signal.aborted) {setNeedsReload(true); setNotice('A conflicting decision exists, but the current report could not be reloaded. Reload before continuing.');} }
      } else if (!c.signal.aborted) {setNeedsReload(true); setNotice(`Decision could not be confirmed: ${errorText(e)}. Reload the report before retrying.`);}
    } finally {if (!c.signal.aborted) {locked.current=false;setBusy(false);controller.current=null;}}
  }
  async function reloadDecision() {
    if (locked.current) return;
    locked.current = true; setBusy(true); const c = new AbortController(); controller.current = c;
    try { await onReload(c.signal); if (!c.signal.aborted) {setNeedsReload(false); setChoice(null); setNotice('Current report reloaded. Check its review status before continuing.');} }
    catch (e) { if (!c.signal.aborted) setNotice(`Could not reload the report: ${errorText(e)}. Try again before submitting.`); }
    finally { if (!c.signal.aborted) {locked.current = false; setBusy(false); controller.current = null;} }
  }
  const review=recommendation.review;
  return <div className="human-review"><div className="review-heading"><strong>Human review</strong><span className={`review-status ${recommendation.approval_status}`}>{show(recommendation.approval_status)}</span></div><p>Record-only decision. It does not execute remediation or grant operational authorization. Reviewer identity is self-declared and unverified.</p>
    {review ? <dl className="review-record"><dt>Reviewer</dt><dd>{review.reviewer}</dd><dt>Identity verified</dt><dd>{review.reviewer_identity_verified ? 'Yes' : 'No'}</dd><dt>Decision time</dt><dd>{when(review.decided_at)}</dd><dt>Reason</dt><dd>{review.reason || 'Not provided'}</dd></dl> : recommendation.approval_status === 'pending_review' ? <>
      <div className="review-inputs"><label>Reviewer name <input value={reviewer} maxLength={150} disabled={busy || !!choice} onChange={e=>setReviewer(e.target.value)} /></label><label>Reason <span>(optional)</span><textarea value={reason} maxLength={2000} disabled={busy || !!choice} onChange={e=>setReason(e.target.value)} /></label></div>
      {invalid && <p role="alert" className="review-error">Enter a reviewer name (up to 150 characters). The reason must be at most 2,000 characters.</p>}
      {!choice ? <div className="review-actions"><button disabled={busy || needsReload} onClick={()=>prepare('approved')}>Approve for record</button><button disabled={busy || needsReload} onClick={()=>prepare('rejected')}>Reject for record</button></div> : <div className="confirm-review" role="group" aria-label="Confirm decision"><strong>Confirm {show(choice)}?</strong><p>This decision is immutable and records {reviewer.trim()} as an unverified reviewer. No action will be executed.</p><div className="review-actions"><button disabled={busy || needsReload} onClick={()=>void submit()}>{busy?'Recording…':`Confirm ${choice === 'approved' ? 'approval' : 'rejection'}`}</button><button disabled={busy} onClick={()=>setChoice(null)}>Cancel</button></div></div>}
    </> : <p>Decision details are unavailable. Reload this report before taking action.</p>}
    {notice && <p className="review-notice" role="status">{notice}</p>}
    {needsReload && <button className="retry-read" disabled={busy} onClick={() => void reloadDecision()}>Reload review status</button>}
  </div>;
}

function Reports({incidentId, compact = false, onInvestigate}: {incidentId:string; compact?:boolean; onInvestigate?:()=>void}) {
  const [view,setView]=useState<'summary'|'recommendations'|'evidence'>('summary');
  const [reports,setReports]=useState<Report[]>([]); const [selected,setSelected]=useState('');
  const [snapshot,setSnapshot]=useState<string|null>(null); const [investigationState,setInvestigationState]=useState<'loading'|'available'|'missing'|'error'>('loading');
  const [loading,setLoading]=useState(true); const [error,setError]=useState<string|null>(null); const [busy,setBusy]=useState(false);
  const [readRevision,setReadRevision]=useState(0);
  const guard=useRef(false); const request=useRef<AbortController|null>(null);
  useEffect(()=>{ const c=new AbortController(); setLoading(true); setReports([]); setSelected(''); setError(null); setInvestigationState('loading');
    Promise.allSettled([api.reports(incidentId,c.signal),api.investigation(incidentId,c.signal)]).then(([history,inv])=>{if(c.signal.aborted)return;
      if(history.status==='fulfilled'){setReports(history.value);setSelected(history.value[0]?.id || '');}else setError(errorText(history.reason));
      if(inv.status==='fulfilled'){setSnapshot(inv.value.run_id);setInvestigationState('available');}else if(inv.reason instanceof ApiError && inv.reason.status===404){setSnapshot(null);setInvestigationState('missing');}else setInvestigationState('error'); setLoading(false);
    }); return ()=>{c.abort();request.current?.abort();}; },[incidentId,readRevision]);
  async function generate(){if(guard.current)return;guard.current=true;setBusy(true);setError(null);const c=new AbortController();request.current=c;
    try {const report=await api.generateReport(incidentId,c.signal); const history=await api.reports(incidentId,c.signal); if(!c.signal.aborted){setReports(history.some(r=>r.id===report.id)?history:[report,...history]);setSelected(report.id);}}
    catch(e){if(!c.signal.aborted)setError(e instanceof ApiError && e.status===409?'An investigation is required before report generation.':`Report generation failed: ${errorText(e)}`);}
    finally{if(!c.signal.aborted){guard.current=false;setBusy(false);request.current=null;}}
  }
  async function reload(reportId:string, signal:AbortSignal){const data=await api.report(incidentId,reportId,signal); if(!signal.aborted)setReports(current=>current.map(item=>item.id===reportId?data:item));}
  const report=reports.find(r=>r.id===selected);
  return <section className="reports" aria-label="Incident reporting"><div className="investigation-heading"><div><span className="section-kicker">REPORT &amp; HUMAN REVIEW</span><h2>Incident report</h2><p>Versioned, evidence-based summaries and recommendations.</p></div><button className="primary-button" disabled={loading||busy||investigationState!=='available'} onClick={()=>void generate()}>{busy?'Generating…':'Generate report'}</button></div>
    <p className="provider-disclaimer">Generation uses the latest persisted investigation, regardless of the snapshot selected above. It does not start an investigation. An unchanged snapshot reuses its report.</p>
    {investigationState==='missing' && <div className="report-prerequisite">An investigation is required before generating a report. <button onClick={()=>onInvestigate ? onInvestigate() : document.getElementById('investigation-workspace')?.scrollIntoView({behavior:'smooth'})}>Go to investigation</button></div>}
    {investigationState==='error' && <p className="notice error" role="alert">Investigation status could not be verified; report generation is unavailable.</p>}
    {error && <p className="notice error" role="alert">{error}</p>}
    {(error || investigationState === 'error') && <button className="retry-read" disabled={busy || loading} onClick={()=>setReadRevision(n=>n+1)}>Retry loading reports</button>}
    {loading?<p className="state">Loading reports…</p>:!report?<div className="empty-investigation"><strong>{error?'Reports unavailable':'No report available'}</strong><p>{error?'The report history could not be retrieved.':'Generate a report after an investigation is available; nothing is generated automatically.'}</p></div>:<>
      <div className="snapshot-bar"><div><span className="section-kicker">DISPLAYED REPORT</span><strong>Version {report.version}{report.id===reports[0]?.id?' · Latest report':' · Historical report'}</strong><code>{report.id}</code><code>Created {when(report.created_at)}</code></div><label>Report history<select aria-label="Report history" value={selected} onChange={e=>setSelected(e.target.value)}>{reports.map(r=><option key={r.id} value={r.id}>Version {r.version} · {when(r.created_at)}</option>)}</select></label></div>
      <p className="snapshot-association">Investigation snapshot <code>{report.investigation_snapshot_id}</code> · {investigationState==='available'?(report.investigation_snapshot_id===snapshot?'Associated with latest investigation':'Not associated with latest investigation'):'Latest investigation could not be confirmed'}</p>
      {compact && <nav className="subnav" aria-label="Report sections">{([['summary','Executive summary'],['recommendations','Recommendations & review'],['evidence','Supporting record']] as const).map(([id,name]) => <button key={id} className={view===id?'selected':''} aria-pressed={view===id} onClick={()=>setView(id)}>{name}</button>)}</nav>}
      <div className="investigation-grid" hidden={compact && view !== 'summary'}><section className="investigation-card diagnosis"><span className="section-kicker">EXECUTIVE SUMMARY</span><h3>{report.incident_title}</h3><p>{report.executive_summary}</p><div className="report-facts"><div><span>Incident status</span><strong>{show(report.incident_status)}</strong></div><div><span>Severity</span><strong>{show(report.severity)}</strong></div><div><span>Category</span><strong>{show(report.category)}</strong></div><div><span>Diagnosis</span><strong>{show(report.diagnosis_status)}</strong></div></div><h4>{report.diagnosis_status==='diagnosed'?(report.root_cause || 'Cause unavailable'):'Inconclusive · no confirmed root cause'}</h4><div className="score-line"><strong>{Number.isFinite(report.confidence)?report.confidence.toFixed(2):'Unavailable'}</strong><span>selected-cause confidence<br/><small>{report.confidence_label || 'Uncalibrated heuristic, not a probability'}</small></span></div><Refs title="Supporting evidence IDs" values={report.supporting_evidence_ids||[]}/><Refs title="Contradictory evidence IDs" values={report.contradictory_evidence_ids||[]}/></section>
      <section className="investigation-card"><span className="section-kicker">CONTEXT &amp; LIMITATIONS</span><h3>Report context</h3><p>Provider status: {show(report.provider_status || 'unknown')}. Deterministic evaluation controls diagnosis and confidence.</p><Refs title="Affected service IDs" values={report.affected_services||[]}/><Items title="Missing evidence" values={report.missing_evidence||[]}/><Items title="Investigation limitations (as recorded)" values={report.limitations||[]}/><p className="report-caveat">Historical provider limitation text may conflict with the status recorded in the snapshot. Evidence IDs are not mapped to telemetry IDs by this API.</p></section></div>
      <section hidden={compact && view !== 'summary'} className="investigation-card"><span className="section-kicker">CANDIDATE ANALYSIS</span><h3>Ranked hypotheses</h3>{report.hypotheses?.length?report.hypotheses.map((h,i)=><details className="report-detail" key={h.id}><summary>{i+1}. {h.title} · {h.confidence.toFixed(2)}{report.diagnosis_status==='diagnosed'&&report.root_cause===h.title?' · selected':''}</summary><p>{h.explanation}</p><Refs title="Supporting evidence IDs" values={h.supporting_evidence_ids||[]}/><Refs title="Contradictory evidence IDs" values={h.contradictory_evidence_ids||[]}/></details>):<p>No hypotheses recorded.</p>}</section>
      <section hidden={compact && view !== 'recommendations'} className="investigation-card"><span className="section-kicker">RECOMMEND &amp; REVIEW</span><h3>Recommendation package</h3><p>Plans are generic and require operator assessment; they are not production-ready procedures.</p>{report.recommendations?.length?report.recommendations.map(rec=><article className="recommendation" key={rec.id}><div className="recommendation-head"><div><span className="section-kicker">{show(rec.context)} · {show(rec.priority)} priority</span><h4>{rec.title}</h4></div><span className={`review-status ${rec.approval_status}`}>{show(rec.approval_status)}</span></div><p>{rec.description}</p><div className="package-grid"><div className="package-item"><strong>Rationale</strong><p>{rec.rationale}</p></div><div className="package-item"><strong>Expected benefit</strong><p>{rec.expected_benefit}</p></div><div className="package-item"><strong>Potential impact</strong><p>{rec.impact}</p></div><div className="package-item"><strong>Related hypothesis ID</strong><p><code>{rec.related_hypothesis_id || 'None selected'}</code></p></div><Items title="Risks" values={rec.risks||[]}/><Items title="Prerequisites" values={rec.prerequisites||[]}/><Items title="Validation plan · operator assessment required" values={rec.validation_plan||[]}/><Items title="Rollback plan · operator assessment required" values={rec.rollback_plan||[]}/></div><Refs title="Supporting evidence IDs" values={rec.supporting_evidence_ids||[]}/><p className="report-caveat">Human approval required: {rec.human_approval_required?'Yes':'No'} · Execution status: {show(rec.execution_status)} · Remediation executed: {report.remediation_executed?'Yes':'No'}</p><ReviewForm key={`${report.id}:${rec.id}`} incidentId={incidentId} reportId={report.id} recommendation={rec} onReload={signal=>reload(report.id,signal)}/></article>):<p>No recommendations recorded.</p>}</section>
      <section hidden={compact && view !== 'evidence'} className="investigation-card"><span className="section-kicker">SUPPORTING RECORD</span><h3>Timeline, relationships &amp; recovery</h3><details className="report-detail"><summary>Telemetry timeline · {(report.timeline||[]).length}</summary><div className="report-scroll">{(report.timeline||[]).map(t=><p key={t.telemetry_id}><strong>{t.name}</strong> · {show(t.type)} · {when(t.occurred_at)}<br/><code>{t.telemetry_id}</code> · service <code>{t.service_id||'Unavailable'}</code> · {t.source}</p>)}</div></details><details className="report-detail"><summary>Dependency observations · {(report.dependencies||[]).length}</summary>{(report.dependencies||[]).map((d,i)=><p key={i}><code>{d.source_service_id}</code> → <code>{d.destination_service_id}</code><br/>{when(d.observed_at)} · {d.provenance} · observation <code>{d.observation_id||'Unavailable'}</code></p>)}</details><details className="report-detail"><summary>Causal chain · {(report.causal_chain||[]).length}</summary>{(report.causal_chain||[]).map((s,i)=><div key={i}><p><strong>{s.condition}</strong> · {s.relationship}<br/>{s.explanation}<br/>Service <code>{s.service_id}</code> · {when(s.start)} – {when(s.end)}</p><Refs title="Telemetry IDs" values={s.telemetry_ids||[]}/></div>)}</details><details className="report-detail"><summary>Recovery observations · {(report.recovery_observations||[]).length}</summary>{(report.recovery_observations||[]).map((o,i)=><p key={i}>{o.condition} · {when(o.occurred_at)}<br/>Service <code>{o.service_id}</code> · telemetry <code>{o.telemetry_id}</code></p>)}</details></section>
    </>}
  </section>;
}
export default Reports;
