import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, describe, expect, it, vi } from 'vitest';
import Investigation from '../Investigation';
import App from '../App';

const snapshot = {incident_id:'incident-1',run_id:'snapshot-1',status:'diagnosed',root_cause:'Connection capacity pressure',confidence:.7,stages:['understand','plan','retrieve','timeline','hypothesize','evaluate','diagnose'],window_start:'2026-12-21T10:00:00Z',window_end:'2026-12-21T11:00:00Z',provider_status:'deterministic_fallback',provider_reason:'unconfigured',provider_output:null,limitations:['Historical limitation'],missing_evidence:[],supporting_evidence_ids:['evidence-1'],contradictory_evidence_ids:['evidence-2'],dependencies:[{source_service_id:'svc-a',destination_service_id:'svc-b',observed_at:'2026-12-21T10:00:00Z',provenance:'observed',observation_id:'dep-1'}],causal_chain:[{service_id:'svc-b',condition:'Pressure',start:'2026-12-21T10:00:00Z',end:'2026-12-21T10:00:00Z',relationship:'observed',explanation:'Metric observed',telemetry_ids:['telemetry-1']}],recovery_observations:[],timeline:[{telemetry_id:'telemetry-1',event_id:'event-1',service_id:'svc-b',type:'metric',name:'connections',occurred_at:'2026-12-21T10:00:00Z',source:'collector',is_simulated:true}],hypotheses:[{id:'hyp-1',title:'Connection capacity pressure',category:'capacity',confidence:.7,explanation:'Evidence supported',affected_component:'svc-b',supporting_evidence_ids:['evidence-1'],contradictory_evidence_ids:['evidence-2'],missing_evidence:[],confidence_components:{support:.35,independent_corroboration:.35}}]};
const old = {...snapshot,run_id:'snapshot-0',status:'inconclusive',root_cause:null,confidence:0,provider_status:'validated_advisory',provider_reason:'validated_advisory',causal_chain:[],hypotheses:[{...snapshot.hypotheses[0],confidence:.55}]};
afterEach(() => vi.restoreAllMocks());
describe('investigation workspace', () => {
  it('pages a large telemetry timeline and resets paging when filtered', async () => {
    const many = {...snapshot, timeline:Array.from({length:60},(_,i)=>({...snapshot.timeline[0],telemetry_id:`telemetry-${i}`,event_id:`event-${i}`,name:`metric-${i}`}))};
    vi.spyOn(globalThis,'fetch').mockImplementation(async input => Response.json(String(input).endsWith('/history') ? [many] : many));
    render(<Investigation incidentId="incident-1" compact/>);
    await screen.findByText('Latest investigation'); fireEvent.click(screen.getByRole('button',{name:'Evidence & timeline'}));
    expect(screen.getByText('Showing 1 to 25 of 60 matching events')).toBeInTheDocument();
    expect(screen.getByText('metric-0')).toBeVisible(); expect(screen.queryByText('metric-25')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button',{name:'Next'}));
    expect(screen.getByText('Showing 26 to 50 of 60 matching events')).toBeInTheDocument();
    expect(screen.getByText('metric-25')).toBeVisible();
    fireEvent.change(screen.getByLabelText('Search telemetry'),{target:{value:'metric-0'}});
    expect(screen.getByText('metric-0')).toBeVisible(); expect(screen.queryByRole('button',{name:'Previous'})).not.toBeInTheDocument();
  });
  it('retries unavailable investigation reads without triggering an investigation', async () => {
    let unavailable = true;
    const fetcher = vi.spyOn(globalThis,'fetch').mockImplementation(async input => {
      if (String(input).endsWith('/history')) return Response.json([snapshot]);
      return unavailable ? new Response(null,{status:503}) : Response.json(snapshot);
    });
    render(<Investigation incidentId="incident-1"/>);
    await screen.findByRole('alert'); expect(screen.getByRole('button',{name:'Start investigation'})).toBeDisabled();
    unavailable = false; fireEvent.click(screen.getByRole('button',{name:'Retry loading investigation'}));
    expect(await screen.findByText('Latest investigation')).toBeInTheDocument();
    expect(fetcher.mock.calls.every(call => (call[1]?.method ?? 'GET') === 'GET')).toBe(true);
  });
  it('shows hypothesis details and evidence through focused investigation sections', async () => {
    vi.spyOn(globalThis,'fetch').mockImplementation(async input => Response.json(String(input).endsWith('/history') ? [snapshot] : snapshot));
    render(<Investigation incidentId="incident-1" compact/>);
    await screen.findByText('Latest investigation');
    fireEvent.click(screen.getByRole('button',{name:'Hypotheses'}));
    expect(screen.getByText('Hypothesis analysis')).toBeVisible();
    fireEvent.click(screen.getByText('Connection capacity pressure',{selector:'.hyp-name strong'}));
    expect(screen.getByText('Evidence supported')).toBeVisible();
    fireEvent.click(screen.getByRole('button',{name:'Evidence & timeline'}));
    expect(screen.getByText('connections')).toBeVisible();
    expect(screen.getByText('Causal chain')).toBeVisible();
  });
  it('loads an existing diagnosed snapshot using GET only and supports evidence filters', async () => {
    const fetcher = vi.spyOn(globalThis,'fetch').mockImplementation(async input => Response.json(String(input).endsWith('/history') ? [snapshot,old] : snapshot));
    render(<Investigation incidentId="incident-1"/>);
    expect(screen.getByText('Loading investigation…')).toBeInTheDocument();
    expect(await screen.findByText('Connection capacity pressure',{selector:'h3'})).toBeInTheDocument();
    expect(screen.getByText('0.70',{selector:'.score-line strong'})).toBeInTheDocument();
    expect(screen.getByText('Deterministic fallback')).toBeInTheDocument();
    expect(screen.getByText('Evidence timeline')).toBeInTheDocument();
    expect(screen.getByText('connections')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Search telemetry'),{target:{value:'not found'}});
    expect(screen.getByText('No matching telemetry observations.')).toBeInTheDocument();
    expect(fetcher).toHaveBeenCalledTimes(2);
    expect(fetcher.mock.calls.every(c => (c[1]?.method ?? 'GET') === 'GET')).toBe(true);
  });
  it('selects historical inconclusive snapshots without claiming a cause', async () => {
    vi.spyOn(globalThis,'fetch').mockImplementation(async input => Response.json(String(input).endsWith('/history') ? [snapshot,old] : snapshot));
    render(<Investigation incidentId="incident-1"/>);
    await screen.findByText('Latest investigation');
    fireEvent.change(screen.getByLabelText('Investigation history'),{target:{value:'snapshot-0'}});
    expect(screen.getByText('Historical investigation')).toBeInTheDocument();
    expect(screen.getByText('Inconclusive diagnosis')).toBeInTheDocument();
    expect(screen.getByText('Validated advisory')).toBeInTheDocument();
    expect(screen.getByText('0.00')).toBeInTheDocument();
    expect(screen.getByText(/older messages can conflict/)).toBeInTheDocument();
    fireEvent.click(screen.getByText('Connection capacity pressure'));
    expect(screen.getByText('0.55')).toBeInTheDocument();
  });
  it('starts only on explicit click and blocks duplicate submissions', async () => {
    let finish!: (response: Response) => void;
    const fetcher = vi.spyOn(globalThis,'fetch').mockImplementation(async (input,init) => {
      if (init?.method === 'POST') return new Promise(resolve => {finish = resolve;});
      return String(input).endsWith('/history') ? Response.json([]) : new Response(null,{status:404});
    });
    render(<Investigation incidentId="incident-1"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Start investigation'}));
    const button = screen.getByRole('button',{name:'Investigation running…'});
    expect(button).toBeDisabled(); fireEvent.click(button);
    expect(fetcher.mock.calls.filter(c => c[1]?.method === 'POST')).toHaveLength(1);
    finish(Response.json(snapshot));
    expect(await screen.findByText('Connection capacity pressure',{selector:'h3'})).toBeInTheDocument();
  });
  it('shows request errors without fabricating a result', async () => {
    vi.spyOn(globalThis,'fetch').mockImplementation(async input => String(input).endsWith('/history') ? Response.json([]) : new Response(null,{status:503}));
    render(<Investigation incidentId="incident-1"/>);
    expect(await screen.findByRole('alert')).toHaveTextContent('HTTP 503');
    expect(screen.getByText('Investigation status is unavailable')).toBeInTheDocument();
  });
  it('requests refresh only on click and reports a rejected request while retaining the snapshot', async () => {
    const fetcher = vi.spyOn(globalThis,'fetch').mockImplementation(async (input, init) => {
      if (init?.method === 'POST') return new Response(null,{status:503});
      return Response.json(String(input).endsWith('/history') ? [snapshot] : snapshot);
    });
    render(<Investigation incidentId="incident-1"/>);
    fireEvent.click(await screen.findByRole('button',{name:'Refresh investigation'}));
    expect(await screen.findByRole('alert')).toHaveTextContent('HTTP 503');
    expect(screen.getByText('Connection capacity pressure',{selector:'h3'})).toBeInTheDocument();
    const post = fetcher.mock.calls.find(call => call[1]?.method === 'POST');
    expect(String(post?.[0])).toBe('/api/v1/incidents/incident-1/investigation?refresh=true');
  });
  it('clears register search and all filters', async () => {
    window.location.hash = '#/incidents';
    vi.spyOn(globalThis,'fetch').mockImplementation(async input => String(input).includes('/health') ? Response.json({status:'ok',database_status:'connected'}) : Response.json([]));
    render(<App/>);
    await screen.findByText('No incidents to show.');
    fireEvent.change(screen.getByLabelText('Search incidents'),{target:{value:'test'}});
    fireEvent.change(screen.getByLabelText('Filter by severity'),{target:{value:'high'}});
    fireEvent.change(screen.getByLabelText('Filter by status'),{target:{value:'closed'}});
    fireEvent.change(screen.getByLabelText('Sort incidents'),{target:{value:'oldest'}});
    fireEvent.click(screen.getByRole('button',{name:'Clear filters'}));
    await waitFor(() => expect(screen.getByLabelText('Search incidents')).toHaveValue(''));
    expect(screen.getByLabelText('Filter by severity')).toHaveValue('all');
    expect(screen.getByLabelText('Filter by status')).toHaveValue('all');
    expect(screen.getByLabelText('Sort incidents')).toHaveValue('newest');
    expect(within(screen.getByRole('main')).getByText('No incidents to show.')).toBeInTheDocument();
  });
});
