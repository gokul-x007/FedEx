import { fireEvent, render, screen, waitFor, within } from '@testing-library/react';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';
import App from '../App';

const incident = {id:'11111111-1111-1111-1111-111111111111',target_id:'22222222-2222-2222-2222-222222222222',category:'service_health',severity:'high',status:'open',title:'API degraded',reason:'Observed degraded health',detection_timestamp:'2026-12-20T12:00:00Z',resolved_timestamp:null,affected_service_id:'33333333-3333-3333-3333-333333333333'};
const health = {status:'ok',database_status:'connected',platform:'the platform'};
function mockApi(items = [incident]) {
  return vi.spyOn(globalThis,'fetch').mockImplementation(async input => {
    const path = String(input);
    if (path === '/api/v1/health') return Response.json(health);
    if (path === '/api/v1/incidents?limit=500') return Response.json(items);
    if (path === `/api/v1/incidents/${incident.id}`) return Response.json(incident);
    return new Response(null,{status:404});
  });
}
beforeEach(() => { window.location.hash = '#/'; });
afterEach(() => { vi.restoreAllMocks(); });
describe('monitoring workspace', () => {
  it('loads real API data and makes only read-only monitoring requests', async () => {
    const fetcher = mockApi(); render(<App/>);
    expect(screen.getByText('Loading incidents…')).toBeInTheDocument();
    expect(await screen.findByText('API degraded')).toBeInTheDocument();
    expect(screen.getByText('operational')).toBeInTheDocument();
    expect(fetcher.mock.calls.map(c => String(c[0])).sort()).toEqual(['/api/v1/health','/api/v1/incidents?limit=500'].sort());
    for (const call of fetcher.mock.calls) expect(call[1]?.method ?? 'GET').toBe('GET');
  });
  it('filters incidents and opens the detail route', async () => {
    mockApi([incident,{...incident,id:'44444444-4444-4444-4444-444444444444',title:'Database pressure',severity:'critical',status:'closed'}]);
    window.location.hash = '#/incidents'; render(<App/>);
    expect(await screen.findByText('Database pressure')).toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Filter by severity'),{target:{value:'high'}});
    expect(screen.queryByText('Database pressure')).not.toBeInTheDocument();
    fireEvent.change(screen.getByLabelText('Search incidents'),{target:{value:'API'}});
    const link = screen.getByRole('link',{name:/API degraded/i});
    expect(link).toHaveAttribute('href',`#/incidents/${incident.id}`);
    window.location.hash = `#/incidents/${incident.id}`; fireEvent(window,new HashChangeEvent('hashchange'));
    expect(await screen.findByText('Observed degraded health')).toBeInTheDocument();
    expect(screen.getByText(incident.target_id)).toBeInTheDocument();
  });
  it('distinguishes an empty list from an unavailable backend', async () => {
    mockApi([]); const view = render(<App/>);
    expect(await screen.findByText('No incidents to show.')).toBeInTheDocument();
    view.unmount(); vi.restoreAllMocks(); vi.spyOn(globalThis,'fetch').mockRejectedValue(new Error('offline'));
    render(<App/>);
    await waitFor(() => expect(screen.getAllByRole('alert').length).toBeGreaterThan(0));
    expect(screen.getByText(/Incident data unavailable: offline/)).toBeInTheDocument();
    expect(within(screen.getByText('Active incidents').closest('.stat') as HTMLElement).getByText('—')).toBeInTheDocument();
  });
  it('handles non-success responses and prevents overlapping refreshes', async () => {
    const pending: ((r: Response) => void)[] = [];
    const fetcher = vi.spyOn(globalThis,'fetch').mockImplementation(() => new Promise(r => {pending.push(r);}));
    render(<App/>); fireEvent.click(screen.getByRole('button',{name:/refreshing/i}));
    expect(fetcher).toHaveBeenCalledTimes(2);
    pending.forEach(resolve => resolve(new Response(null,{status:503})));
    expect(await screen.findByText(/Incident data unavailable: Request failed \(HTTP 503\)/)).toBeInTheDocument();
  });
});
