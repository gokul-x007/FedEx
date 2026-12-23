import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Reports from '../Reports';
import type { Report, Recommendation } from '../api';

const rec: Recommendation = {id:'rec-1',title:'Review connection capacity',description:'Review before action',related_hypothesis_id:'hyp-1',supporting_evidence_ids:['evidence-1'],rationale:'Evidence is compatible',priority:'medium',expected_benefit:'Reduce pressure',risks:['Potential impact'],impact:'Human assessment',prerequisites:['Review evidence'],validation_plan:['Operator validates'],rollback_plan:['Prepare rollback'],human_approval_required:true,execution_status:'not_executed',context:'retrospective',approval_status:'pending_review',review:null};
const report: Report = {id:'report-1',incident_id:'incident-1',version:1,created_at:'2026-12-22T10:00:00Z',investigation_snapshot_id:'snapshot-1',incident_status:'closed',incident_title:'Service degraded',severity:'high',category:'service_health',affected_services:['service-1'],executive_summary:'A supported candidate requires review.',diagnosis_status:'diagnosed',root_cause:'Capacity pressure',confidence:.7,confidence_label:'uncalibrated heuristic, not a statistical probability',hypotheses:[],timeline:[],dependencies:[],causal_chain:[],recovery_observations:[],supporting_evidence_ids:['evidence-1'],contradictory_evidence_ids:[],missing_evidence:[],provider_status:'deterministic_fallback',limitations:['Bounded snapshot'],recommendations:[rec],remediation_executed:false};
const reviewed = (decision:'approved'|'rejected') => ({...report,recommendations:[{...rec,approval_status:decision,review:{decision_id:'decision-1',reviewer:'Reviewer',reason:'Reviewed',decided_at:'2026-12-22T11:00:00Z',reviewer_identity_verified:false}}]});
afterEach(()=>vi.restoreAllMocks());
function setup(reports=[report], investigation=true){return vi.spyOn(globalThis,'fetch').mockImplementation(async (input,init)=>{
  const path=String(input);
  if(init?.method==='POST') return Response.json(report);
  if(path.endsWith('/investigation')) return investigation?Response.json({run_id:'snapshot-1'}):new Response(null,{status:404});
  if(path.endsWith('/reports')) return Response.json(reports);
  if(path.endsWith('/reports/report-1')) return Response.json(reports.find(r=>r.id==='report-1') || report);
  return new Response(null,{status:404});
});}
describe('incident reporting and review',()=>{
  it('recovers an unavailable report read with a GET-only retry',async()=>{
    let unavailable=true;
    const fetcher=vi.spyOn(globalThis,'fetch').mockImplementation(async input=>{
      if(String(input).endsWith('/investigation')) return Response.json({run_id:'snapshot-1'});
      return unavailable ? new Response(null,{status:503}) : Response.json([report]);
    });
    render(<Reports incidentId="incident-1"/>); await screen.findByText('Reports unavailable');
    unavailable=false; fireEvent.click(screen.getByRole('button',{name:'Retry loading reports'}));
    expect(await screen.findByText('Review connection capacity')).toBeInTheDocument();
    expect(fetcher.mock.calls.every(call=>(call[1]?.method??'GET')==='GET')).toBe(true);
  });
  it('requires a successful report reload before retrying an uncertain review',async()=>{
    let reloads=0;
    const fetcher=vi.spyOn(globalThis,'fetch').mockImplementation(async(input,init)=>{
      const path=String(input); if(init?.method==='POST')return new Response(null,{status:409});
      if(path.endsWith('/investigation'))return Response.json({run_id:'snapshot-1'});
      if(path.endsWith('/reports'))return Response.json([report]);
      reloads++; return reloads===1 ? new Response(null,{status:503}) : Response.json(reviewed('rejected'));
    });
    render(<Reports incidentId="incident-1"/>); await screen.findByText('Review connection capacity');
    fireEvent.change(screen.getByLabelText('Reviewer name'),{target:{value:'Operator'}});
    fireEvent.click(screen.getByRole('button',{name:'Approve for record'})); fireEvent.click(screen.getByRole('button',{name:'Confirm approval'}));
    expect(await screen.findByText(/conflicting decision exists, but the current report could not be reloaded/)).toBeInTheDocument();
    expect(screen.getByRole('button',{name:'Confirm approval'})).toBeDisabled();
    fireEvent.click(screen.getByRole('button',{name:'Reload review status'}));
    expect(await screen.findByText('Reviewer',{selector:'dd'})).toBeInTheDocument();
    expect(fetcher.mock.calls.filter(call=>call[1]?.method==='POST')).toHaveLength(1);
  });
  it('exposes the recommendation and review section through the compact report navigation',async()=>{
    setup([reviewed('approved')]); render(<Reports incidentId="incident-1" compact/>);
    await screen.findByText('Capacity pressure');
    fireEvent.click(screen.getByRole('button',{name:'Recommendations & review'}));
    expect(screen.getByText('Review connection capacity')).toBeVisible();
    expect(screen.getByText('Reviewer',{selector:'dd'})).toBeVisible();
    fireEvent.click(screen.getByRole('button',{name:'Supporting record'}));
    expect(screen.getByText('Timeline, relationships & recovery')).toBeVisible();
  });
  it('loads report and recommendation with GET only and labels record-only review',async()=>{
    const f=setup(); render(<Reports incidentId="incident-1"/>);
    expect(screen.getByText('Loading reports…')).toBeInTheDocument();
    expect(await screen.findByText('Review connection capacity')).toBeInTheDocument();
    expect(screen.getByText('Capacity pressure')).toBeInTheDocument();
    expect(screen.getByText('0.70')).toBeInTheDocument();
    expect(screen.getByText(/does not execute remediation or grant operational authorization/i)).toBeInTheDocument();
    expect(screen.getByText(/not production-ready procedures/i)).toBeInTheDocument();
    expect(f.mock.calls.every(c=>(c[1]?.method??'GET')==='GET')).toBe(true);
  });
  it('requires an investigation and never generates automatically',async()=>{
    const f=setup([],false); render(<Reports incidentId="incident-1"/>);
    expect(await screen.findByText(/An investigation is required before generating a report/)).toBeInTheDocument();
    expect(screen.getByRole('button',{name:'Generate report'})).toBeDisabled();
    expect(f.mock.calls.every(c=>(c[1]?.method??'GET')==='GET')).toBe(true);
  });
  it('generates only on explicit click and prevents concurrent generation',async()=>{
    let finish!:(r:Response)=>void;
    const f=vi.spyOn(globalThis,'fetch').mockImplementation(async(input,init)=>{
      if(init?.method==='POST')return new Promise(resolve=>{finish=resolve;});
      return String(input).endsWith('/investigation')?Response.json({run_id:'snapshot-1'}):Response.json([]);
    });
    render(<Reports incidentId="incident-1"/>); fireEvent.click(await screen.findByRole('button',{name:'Generate report'}));
    const button=screen.getByRole('button',{name:'Generating…'}); expect(button).toBeDisabled(); fireEvent.click(button);
    expect(f.mock.calls.filter(c=>c[1]?.method==='POST')).toHaveLength(1); finish(Response.json(report));
    expect(await screen.findByText('Review connection capacity')).toBeInTheDocument();
  });
  it('keeps decisions isolated by report version and renders an inconclusive report',async()=>{
    const later={...report,id:'report-2',version:2,investigation_snapshot_id:'snapshot-2',diagnosis_status:'inconclusive',root_cause:null,confidence:0,recommendations:[{...rec,id:'rec-2',title:'Collect evidence'}]};
    setup([later,reviewed('approved')]); render(<Reports incidentId="incident-1"/>);
    expect(await screen.findByText('Inconclusive · no confirmed root cause')).toBeInTheDocument();
    expect(screen.getByText('Not associated with latest investigation',{exact:false})).toBeInTheDocument();
    expect(screen.getByRole('button',{name:'Approve for record'})).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Report history'),{target:{value:'report-1'}});
    expect(screen.getByText('Version 1 · Historical report')).toBeInTheDocument();
    expect(screen.getByText('Reviewer',{selector:'dd'})).toBeInTheDocument();
    expect(screen.queryByRole('button',{name:'Approve for record'})).not.toBeInTheDocument();
  });
  it.each(['approved','rejected'] as const)('validates and confirms %s before recording',async decision=>{
    let finish!:(r:Response)=>void;
    const f=vi.spyOn(globalThis,'fetch').mockImplementation(async(input,init)=>{
      const path=String(input); if(init?.method==='POST')return new Promise(resolve=>{finish=resolve;});
      if(path.endsWith('/investigation'))return Response.json({run_id:'snapshot-1'});
      if(path.endsWith('/reports'))return Response.json([report]);
      return Response.json(reviewed(decision));
    });
    render(<Reports incidentId="incident-1"/>); const action=decision==='approved'?'Approve for record':'Reject for record';
    fireEvent.click(await screen.findByRole('button',{name:action})); expect(screen.getByRole('alert')).toHaveTextContent('Enter a reviewer name');
    fireEvent.change(screen.getByLabelText('Reviewer name'),{target:{value:' Reviewer '}});
    fireEvent.change(screen.getByLabelText(/Reason/),{target:{value:'Reviewed'}});
    fireEvent.click(screen.getByRole('button',{name:action}));
    expect(f.mock.calls.filter(c=>c[1]?.method==='POST')).toHaveLength(0);
    const confirm=screen.getByRole('button',{name:decision==='approved'?'Confirm approval':'Confirm rejection'});
    fireEvent.click(confirm); expect(screen.getByRole('button',{name:'Recording…'})).toBeDisabled();
    fireEvent.click(screen.getByRole('button',{name:'Recording…'})); expect(f.mock.calls.filter(c=>c[1]?.method==='POST')).toHaveLength(1);
    finish(Response.json({decision})); expect(await screen.findByText('Reviewer',{selector:'dd'})).toBeInTheDocument();
    expect(screen.getByText('Decision recorded. No remediation was executed.')).toBeInTheDocument();
    const body=JSON.parse(String(f.mock.calls.find(c=>c[1]?.method==='POST')?.[1]?.body)); expect(body).toEqual({decision,reviewer:'Reviewer',reason:'Reviewed'});
  });
  it('reloads the persisted report after a conflicting decision',async()=>{
    vi.spyOn(globalThis,'fetch').mockImplementation(async(input,init)=>{
      const path=String(input); if(init?.method==='POST')return new Response(null,{status:409});
      if(path.endsWith('/investigation'))return Response.json({run_id:'snapshot-1'});
      if(path.endsWith('/reports'))return Response.json([report]); return Response.json(reviewed('rejected'));
    });
    render(<Reports incidentId="incident-1"/>); await screen.findByText('Review connection capacity');
    fireEvent.change(screen.getByLabelText('Reviewer name'),{target:{value:'Other reviewer'}});
    fireEvent.click(screen.getByRole('button',{name:'Approve for record'})); fireEvent.click(screen.getByRole('button',{name:'Confirm approval'}));
    expect(await screen.findByText(/Another decision already exists/)).toBeInTheDocument();
    expect(screen.getByText('Reviewer',{selector:'dd'})).toBeInTheDocument();
    expect(within(screen.getByLabelText('Incident reporting')).queryByRole('button',{name:'Approve for record'})).not.toBeInTheDocument();
  });
  it('reports history errors without treating them as an empty report list',async()=>{
    vi.spyOn(globalThis,'fetch').mockImplementation(async input=>String(input).endsWith('/investigation')?Response.json({run_id:'snapshot-1'}):new Response(null,{status:503}));
    render(<Reports incidentId="incident-1"/>); await waitFor(()=>expect(screen.getByRole('alert')).toHaveTextContent('HTTP 503'));
    expect(screen.getByText('Reports unavailable')).toBeInTheDocument();
  });
});
