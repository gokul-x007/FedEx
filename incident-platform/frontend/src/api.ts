export interface Health { status: string; database_status: string; platform: string }
export interface Incident { id: string; target_id: string; category: string; severity: string; status: string; title: string; reason: string | null; detection_timestamp: string; resolved_timestamp: string | null; affected_service_id: string | null }
export interface Telemetry { telemetry_id: string; event_id: string; service_id: string | null; type: string; name: string; occurred_at: string; source: string; is_simulated: boolean }
export interface Hypothesis { id: string; title: string; category: string; confidence: number; explanation: string; affected_component: string | null; supporting_evidence_ids: string[]; contradictory_evidence_ids: string[]; missing_evidence: string[]; confidence_components: Record<string, unknown> }
export interface Investigation { incident_id: string; run_id: string; status: string; root_cause: string | null; confidence: number; hypotheses: Hypothesis[]; timeline: Telemetry[]; stages: string[]; window_start: string; window_end: string; provider_status: string; provider_reason: string; provider_output: { diagnosis_explanation?: string } | null; limitations: string[]; missing_evidence: string[]; supporting_evidence_ids: string[]; contradictory_evidence_ids: string[]; dependencies: { source_service_id: string; destination_service_id: string; observed_at: string; provenance: string; observation_id: string | null }[]; causal_chain: { service_id: string; condition: string; start: string; end: string; relationship: string; explanation: string; telemetry_ids: string[] }[]; recovery_observations: { service_id: string; condition: string; occurred_at: string; telemetry_id: string }[] }
export interface Review { decision_id: string; reviewer: string; reason: string | null; decided_at: string; reviewer_identity_verified: boolean }
export interface Recommendation { id: string; title: string; description: string; related_hypothesis_id: string | null; supporting_evidence_ids: string[]; rationale: string; priority: string; expected_benefit: string; risks: string[]; impact: string; prerequisites: string[]; validation_plan: string[]; rollback_plan: string[]; human_approval_required: boolean; execution_status: string; context: string; approval_status: string; review: Review | null }
export interface Report { id: string; incident_id: string; version: number; created_at: string; investigation_snapshot_id: string; incident_status: string; incident_title: string; severity: string; category: string; affected_services: string[]; executive_summary: string; diagnosis_status: string; root_cause: string | null; confidence: number; confidence_label: string; hypotheses: Hypothesis[]; timeline: Telemetry[]; dependencies: Investigation['dependencies']; causal_chain: Investigation['causal_chain']; recovery_observations: Investigation['recovery_observations']; supporting_evidence_ids: string[]; contradictory_evidence_ids: string[]; missing_evidence: string[]; provider_status: string; limitations: string[]; recommendations: Recommendation[]; remediation_executed: boolean }

export class ApiError extends Error { constructor(public status: number) { super(`Request failed (HTTP ${status})`); } }

const base = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? '';
const READ_TIMEOUT_MS = 12000;
async function get<T>(path: string, signal: AbortSignal): Promise<T> {
  const controller = new AbortController();
  let timedOut = false;
  const cancel = () => controller.abort();
  signal.addEventListener('abort', cancel, { once: true });
  if (signal.aborted) cancel();
  const timer = setTimeout(() => { timedOut = true; controller.abort(); }, READ_TIMEOUT_MS);
  try {
    const response = await fetch(`${base}${path}`, { signal: controller.signal, headers: { Accept: 'application/json' } });
    if (!response.ok) throw new ApiError(response.status);
    return await response.json() as T;
  } catch (error) {
    if (timedOut && !signal.aborted) throw new Error('Request timed out.');
    throw error;
  } finally {
    clearTimeout(timer);
    signal.removeEventListener('abort', cancel);
  }
}
export const api = {
  health: (signal: AbortSignal) => get<Health>('/api/v1/health', signal),
  incidents: (signal: AbortSignal) => get<Incident[]>('/api/v1/incidents?limit=500', signal),
  incident: (id: string, signal: AbortSignal) => get<Incident>(`/api/v1/incidents/${encodeURIComponent(id)}`, signal),
  investigation: (id: string, signal: AbortSignal) => get<Investigation>(`/api/v1/incidents/${encodeURIComponent(id)}/investigation`, signal),
  history: (id: string, signal: AbortSignal) => get<Investigation[]>(`/api/v1/incidents/${encodeURIComponent(id)}/investigation/history`, signal),
  reports: (id: string, signal: AbortSignal) => get<Report[]>(`/api/v1/incidents/${encodeURIComponent(id)}/reports`, signal),
  report: (id: string, reportId: string, signal: AbortSignal) => get<Report>(`/api/v1/incidents/${encodeURIComponent(id)}/reports/${encodeURIComponent(reportId)}`, signal),
  generateReport: async (id: string, signal: AbortSignal): Promise<Report> => {
    const response = await fetch(`${base}/api/v1/incidents/${encodeURIComponent(id)}/reports`, { method: 'POST', signal, headers: { Accept: 'application/json' } });
    if (!response.ok) throw new ApiError(response.status);
    return response.json() as Promise<Report>;
  },
  decide: async (id: string, reportId: string, recommendationId: string, body: { decision: 'approved' | 'rejected'; reviewer: string; reason: string | null }, signal: AbortSignal): Promise<void> => {
    const response = await fetch(`${base}/api/v1/incidents/${encodeURIComponent(id)}/reports/${encodeURIComponent(reportId)}/recommendations/${encodeURIComponent(recommendationId)}/decisions`, { method: 'POST', signal, headers: { Accept: 'application/json', 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    if (!response.ok) throw new ApiError(response.status);
  },
  investigate: async (id: string, refresh: boolean, signal: AbortSignal): Promise<Investigation> => {
    const response = await fetch(`${base}/api/v1/incidents/${encodeURIComponent(id)}/investigation${refresh ? '?refresh=true' : ''}`, { method: 'POST', signal, headers: { Accept: 'application/json' } });
    if (!response.ok) throw new ApiError(response.status);
    return response.json() as Promise<Investigation>;
  },
};
