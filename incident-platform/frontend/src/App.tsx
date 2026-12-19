import { useEffect, useState } from "react";

interface HealthResponse {
  status: string;
  platform: string;
  phase: number;
  request_id: string;
  llm_provider: string;
  database_status: string;
}

type FetchState =
  | { kind: "loading" }
  | { kind: "ready"; data: HealthResponse }
  | { kind: "error"; message: string };

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined) ?? "";

export default function App() {
  const [state, setState] = useState<FetchState>({ kind: "loading" });

  useEffect(() => {
    const controller = new AbortController();

    async function loadHealth() {
      try {
        const response = await fetch(`${API_BASE}/api/v1/health`, {
          signal: controller.signal,
        });
        if (!response.ok) {
          throw new Error(`Health endpoint returned HTTP ${response.status}`);
        }
        const data = (await response.json()) as HealthResponse;
        setState({ kind: "ready", data });
      } catch (err) {
        if (controller.signal.aborted) {
          return;
        }
        const message =
          err instanceof Error ? err.message : "Unable to reach backend API";
        setState({ kind: "error", message });
      }
    }

    loadHealth();
    return () => controller.abort();
  }, []);

  return (
    <main className="mx-auto flex min-h-screen max-w-3xl flex-col gap-8 px-6 py-16">
      <header className="space-y-2 border-b border-slate-800 pb-6">
        <p className="text-xs font-medium uppercase tracking-widest text-sky-400">
          Phase 1 · Foundation
        </p>
        <h1 className="text-3xl font-semibold tracking-tight text-white">
          the platform
        </h1>
        <p className="text-sm text-slate-400">
          Read-only, system-agnostic incident root cause analysis platform.
          No telemetry collection, detection, or diagnosis features are active
          in Phase 1.
        </p>
      </header>

      <section
        aria-label="Backend health status"
        className="rounded-lg border border-slate-800 bg-slate-900/60 p-6"
      >
        <h2 className="mb-4 text-sm font-medium uppercase tracking-wider text-slate-300">
          Live Backend Status (GET /api/v1/health)
        </h2>

        {state.kind === "loading" && (
          <p className="text-sm text-slate-400">Checking backend health…</p>
        )}

        {state.kind === "error" && (
          <div
            role="alert"
            className="rounded border border-rose-500/40 bg-rose-950/40 p-4 text-sm text-rose-200"
          >
            <p className="font-medium">Backend unavailable</p>
            <p className="mt-1 font-mono text-xs text-rose-300">
              {state.message}
            </p>
          </div>
        )}

        {state.kind === "ready" && (
          <dl className="grid grid-cols-1 gap-4 text-sm sm:grid-cols-2">
            <div>
              <dt className="text-slate-400">API status</dt>
              <dd className="mt-1 font-mono text-emerald-400">
                {state.data.status}
              </dd>
            </div>
            <div>
              <dt className="text-slate-400">Phase</dt>
              <dd className="mt-1 font-mono text-slate-100">
                {state.data.phase}
              </dd>
            </div>
            <div>
              <dt className="text-slate-400">LLM provider</dt>
              <dd className="mt-1 font-mono text-slate-100">
                {state.data.llm_provider}
              </dd>
            </div>
            <div>
              <dt className="text-slate-400">Application DB status</dt>
              <dd className="mt-1 font-mono text-amber-300">
                {state.data.database_status}
              </dd>
            </div>
            <div className="sm:col-span-2">
              <dt className="text-slate-400">Correlation ID</dt>
              <dd className="mt-1 break-all font-mono text-xs text-slate-300">
                {state.data.request_id}
              </dd>
            </div>
          </dl>
        )}
      </section>

      <footer className="text-xs text-slate-500">
        All target investigation paths remain strictly read-only by
        architecture. Database integration, telemetry adapters, simulators, and
        investigation workflows are scheduled for later phases.
      </footer>
    </main>
  );
}
