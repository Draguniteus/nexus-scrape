import type {
  Entity,
  SeedEntity,
  PivotJob,
  GraphData,
  TimelineEntry,
  RiskScore,
  RiskPath,
} from '@/types/nexus';

const BASE = '';

// ─── helpers ──────────────────────────────────────────────────────────────────

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE}${path}`, {
    headers: { 'Content-Type': 'application/json', ...init?.headers },
    ...init,
  });
  if (!res.ok) {
    const text = await res.text().catch(() => '');
    throw new Error(`${res.status} ${res.statusText} — ${text}`);
  }
  return res.json() as Promise<T>;
}

// ─── pivot ───────────────────────────────────────────────────────────────────

export async function startPivot(seed: SeedEntity, maxDepth = 3, maxNodes = 500): Promise<PivotJob> {
  return api<PivotJob>('/pivot/start', {
    method: 'POST',
    body: JSON.stringify({ seed, max_depth: maxDepth, max_nodes: maxNodes }),
  });
}

export async function getPivotStatus(jobId: string): Promise<PivotJob> {
  return api<PivotJob>(`/pivot/${jobId}/status`);
}

// ─── entity ──────────────────────────────────────────────────────────────────

export async function getEntity(entityId: string): Promise<Entity> {
  return api<Entity>(`/entity/${entityId}`);
}

export async function getEntityTimeline(entityId: string): Promise<TimelineEntry[]> {
  return api<TimelineEntry[]>(`/entity/${entityId}/timeline`);
}

export async function getEntityRisk(entityId: string): Promise<{ risk_path: RiskPath[] }> {
  return api<{ risk_path: RiskPath[] }>(`/entity/${entityId}/risk`);
}

export async function getEntityNeighbors(
  entityId: string,
  maxDepth = 1,
  minRisk = 0,
): Promise<Entity[]> {
  return api<Entity[]>(`/entity/${entityId}/neighbors?max_depth=${maxDepth}&min_risk=${minRisk}`);
}

// ─── health / metrics ─────────────────────────────────────────────────────────

export async function getHealth(): Promise<{ status: string; service: string }> {
  return api<{ status: string; service: string }>('/health');
}

export async function getMetrics(): Promise<string> {
  const res = await fetch(`${BASE}/metrics`);
  return res.text();
}

// ─── graph data (combined from REST for initial load) ─────────────────────────

export async function getGraphForJob(jobId: string): Promise<GraphData> {
  // Build graph from stored entities (in-memory → via pivot graph endpoint)
  try {
    const data = await api<{ nodes: Entity[] }>(`/pivot/${jobId}/graph`);
    const nodes = (data.nodes ?? []).map((e) => ({
      id: e.id,
      name: e.name,
      type: e.type,
      risk_score: e.risk_score,
      val: 1 + e.risk_score / 20,
      color: '#6366f1',
      source: e.source,
    }));
    return { nodes, links: [] };
  } catch {
    return { nodes: [], links: [] };
  }
}

// ─── PDF report ────────────────────────────────────────────────────────────────

export async function downloadPDFReport(entityId: string): Promise<Blob> {
  const res = await fetch(`${BASE}/report/${entityId}`);
  if (!res.ok) throw new Error('PDF generation failed');
  return res.blob();
}
