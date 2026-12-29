import type {
  ApprovalPackage,
  BundleSummary,
  DemoExample,
  EvidenceRecord,
  HealthStatus,
  InvestigationRecord,
  InvestigationRequestPayload,
  RunSummary,
  TraceEvent,
} from './types';

const API_BASE = '/api';

async function parseErrorMessage(res: Response, fallback: string): Promise<string> {
  try {
    const text = await res.text();
    if (!text) return fallback;
    try {
      const parsed = JSON.parse(text) as { detail?: unknown; message?: unknown };
      if (typeof parsed.detail === 'string') return parsed.detail;
      if (Array.isArray(parsed.detail)) {
        const msgs = parsed.detail
          .map((e) => (typeof e === 'object' && e !== null && 'msg' in e ? String((e as { msg: unknown }).msg) : ''))
          .filter(Boolean);
        if (msgs.length > 0) return msgs.join('; ');
      }
      if (typeof parsed.message === 'string') return parsed.message;
    } catch {
      return text.slice(0, 240);
    }
  } catch {
    return fallback;
  }
  return fallback;
}

export async function fetchHealth(signal?: AbortSignal): Promise<HealthStatus> {
  const res = await fetch(`${API_BASE}/health`, { signal });
  if (!res.ok) throw new Error(await parseErrorMessage(res, `Health check failed (${res.status})`));
  return res.json() as Promise<HealthStatus>;
}

export async function fetchBundles(signal?: AbortSignal): Promise<BundleSummary[]> {
  const res = await fetch(`${API_BASE}/v1/bundles`, { signal });
  if (!res.ok) throw new Error(await parseErrorMessage(res, 'Failed to load bundles'));
  const data = (await res.json()) as { bundles?: BundleSummary[] };
  return Array.isArray(data.bundles) ? data.bundles : [];
}

export async function fetchDemoExamples(signal?: AbortSignal): Promise<DemoExample[]> {
  const res = await fetch(`${API_BASE}/v1/demo-examples`, { signal });
  if (!res.ok) throw new Error(await parseErrorMessage(res, 'Failed to load demo examples'));
  const data = (await res.json()) as { examples?: DemoExample[] };
  return Array.isArray(data.examples) ? data.examples : [];
}

export async function fetchRecentRuns(signal?: AbortSignal): Promise<RunSummary[]> {
  const res = await fetch(`${API_BASE}/v1/investigations?limit=20`, { signal });
  if (!res.ok) throw new Error(await parseErrorMessage(res, 'Failed to load runs'));
  const data = (await res.json()) as { runs?: RunSummary[] };
  return Array.isArray(data.runs) ? data.runs : [];
}

export async function createInvestigation(
  payload: InvestigationRequestPayload,
  signal?: AbortSignal
): Promise<InvestigationRecord> {
  const res = await fetch(`${API_BASE}/v1/investigations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
    signal,
  });
  if (!res.ok) throw new Error(await parseErrorMessage(res, `Investigation failed (${res.status})`));
  return res.json() as Promise<InvestigationRecord>;
}

export async function fetchInvestigation(runId: string, signal?: AbortSignal): Promise<InvestigationRecord> {
  const res = await fetch(`${API_BASE}/v1/investigations/${encodeURIComponent(runId)}`, { signal });
  if (!res.ok) throw new Error(await parseErrorMessage(res, 'Failed to load investigation'));
  return res.json() as Promise<InvestigationRecord>;
}

export async function fetchTraceEvents(runId: string, afterSeq = 0, signal?: AbortSignal): Promise<TraceEvent[]> {
  const res = await fetch(
    `${API_BASE}/v1/investigations/${encodeURIComponent(runId)}/events?after_seq=${afterSeq}`,
    { signal }
  );
  if (!res.ok) throw new Error(await parseErrorMessage(res, 'Failed to load trace events'));
  const data = (await res.json()) as { events?: TraceEvent[] };
  return Array.isArray(data.events) ? data.events : [];
}

export async function fetchEvidenceItem(
  runId: string,
  evidenceId: string,
  signal?: AbortSignal
): Promise<EvidenceRecord> {
  const res = await fetch(
    `${API_BASE}/v1/investigations/${encodeURIComponent(runId)}/evidence/${encodeURIComponent(evidenceId)}`,
    { signal }
  );
  if (!res.ok) throw new Error(await parseErrorMessage(res, 'Failed to load evidence record'));
  return res.json() as Promise<EvidenceRecord>;
}

export function getExportUrl(runId: string, format: 'json' | 'md' | 'html' | 'zip'): string {
  return `${API_BASE}/v1/investigations/${encodeURIComponent(runId)}/export?format=${format}`;
}

export async function submitReviewDecision(
  packageId: string,
  payload: { revision: number; package_digest: string; decision: 'APPROVE' | 'REJECT' | 'SEND_BACK'; comment: string },
  reviewerToken: string
): Promise<{ message: string; package: ApprovalPackage; external_writes: number }> {
  const res = await fetch(`${API_BASE}/v1/packages/${encodeURIComponent(packageId)}/decisions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${reviewerToken.trim()}`,
    },
    body: JSON.stringify(payload),
  });
  if (!res.ok) throw new Error(await parseErrorMessage(res, `Decision failed (${res.status})`));
  return res.json() as Promise<{ message: string; package: ApprovalPackage; external_writes: number }>;
}

export async function createPackageRevision(
  packageId: string,
  note: string,
  reviewerToken: string
): Promise<ApprovalPackage> {
  const res = await fetch(`${API_BASE}/v1/packages/${encodeURIComponent(packageId)}/revisions`, {
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      Authorization: `Bearer ${reviewerToken.trim()}`,
    },
    body: JSON.stringify({ note }),
  });
  if (!res.ok) throw new Error(await parseErrorMessage(res, `Revision failed (${res.status})`));
  return res.json() as Promise<ApprovalPackage>;
}
