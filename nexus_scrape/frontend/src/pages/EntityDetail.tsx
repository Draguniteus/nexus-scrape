import { useEffect, useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { getEntity, getEntityTimeline, getEntityNeighbors } from '@/lib/api';
import { Timeline } from '@/components/timeline/Timeline';
import { EntityCard } from '@/components/entity/EntityCard';
import { PDFExportButton } from '@/components/report/PDFExportButton';
import type { Entity, TimelineEntry } from '@/types/nexus';
import { ENTITY_COLORS } from '@/types/nexus';

export function EntityDetail() {
  const { entityId } = useParams<{ entityId: string }>();
  const navigate = useNavigate();
  const [entity, setEntity] = useState<Entity | null>(null);
  const [timeline, setTimeline] = useState<TimelineEntry[]>([]);
  const [neighbors, setNeighbors] = useState<Entity[]>([]);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!entityId) return;
    setLoading(true);
    Promise.all([
      getEntity(entityId).catch(() => null),
      getEntityTimeline(entityId).catch(() => []),
      getEntityNeighbors(entityId, 1, 0).catch(() => []),
    ]).then(([e, tl, nb]) => {
      setEntity(e);
      setTimeline(tl);
      setNeighbors(nb);
    }).finally(() => setLoading(false));
  }, [entityId]);

  if (loading) return (
    <div className="flex items-center justify-center h-screen text-slate-500">Loading…</div>
  );

  if (!entity) return (
    <div className="flex flex-col items-center justify-center h-screen gap-4">
      <p className="text-slate-500">Entity not found</p>
      <button onClick={() => navigate(-1)} className="px-4 py-2 bg-slate-800 rounded text-sm text-slate-300 hover:bg-slate-700">Go back</button>
    </div>
  );

  const color = ENTITY_COLORS[entity.type as keyof typeof ENTITY_COLORS] ?? '#6366f1';

  const riskBand = (score: number) => {
    if (score >= 75) return { label: 'CRITICAL', cls: 'text-red-400 bg-red-900/40' };
    if (score >= 50) return { label: 'HIGH', cls: 'text-orange-400 bg-orange-900/40' };
    if (score >= 25) return { label: 'MEDIUM', cls: 'text-yellow-400 bg-yellow-900/40' };
    return { label: 'LOW', cls: 'text-green-400 bg-green-900/40' };
  };
  const band = riskBand(entity.risk_score);

  return (
    <div className="flex flex-col gap-6 p-6 max-w-5xl mx-auto">
      {/* Back */}
      <button onClick={() => navigate(-1)} className="flex items-center gap-1 text-sm text-slate-500 hover:text-slate-300 w-fit">
        ← Back
      </button>

      {/* Header */}
      <div className="flex items-start gap-4">
        <div className="w-12 h-12 rounded-full flex items-center justify-center flex-shrink-0" style={{ backgroundColor: `${color}22`, border: `2px solid ${color}` }}>
          <span className="text-lg font-bold" style={{ color }}>{entity.name[0]?.toUpperCase()}</span>
        </div>
        <div className="flex flex-col gap-1 flex-1">
          <h1 className="text-2xl font-bold text-slate-100">{entity.name}</h1>
          <div className="flex items-center gap-3 flex-wrap">
            <span className="text-sm text-slate-500">{entity.type}</span>
            <span className="text-sm text-slate-500">·</span>
            <span className="text-sm text-slate-500">Source: {entity.source || 'unknown'}</span>
            <span className={`px-2 py-0.5 rounded text-sm font-medium ${band.cls} border`}>{band.label}</span>
          </div>
        </div>
        <PDFExportButton entityId={entityId!} entityName={entity.name} />
      </div>

      {/* Risk score */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: 'Risk Score', value: entity.risk_score.toFixed(1), cls: entity.risk_score >= 75 ? 'text-red-400' : entity.risk_score >= 50 ? 'text-orange-400' : 'text-yellow-400' },
          { label: 'Confidence', value: `${(entity.confidence * 100).toFixed(0)}%`, cls: 'text-indigo-400' },
          { label: 'Sanctions', value: entity.sanctions_flag ? 'YES' : 'No', cls: entity.sanctions_flag ? 'text-red-400' : 'text-slate-400' },
          { label: 'PEP', value: entity.pep_flag ? 'YES' : 'No', cls: entity.pep_flag ? 'text-yellow-400' : 'text-slate-400' },
        ].map(({ label, value, cls }) => (
          <div key={label} className="p-4 bg-slate-900 rounded-lg border border-slate-700">
            <div className={`text-xl font-bold ${cls}`}>{value}</div>
            <div className="text-xs text-slate-500 mt-1">{label}</div>
          </div>
        ))}
      </div>

      {/* Risk signals */}
      {entity.risk_signals.length > 0 && (
        <div className="flex flex-col gap-2">
          <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider">Risk Signals</h2>
          <div className="flex flex-wrap gap-2">
            {entity.risk_signals.map((sig) => (
              <span key={sig} className="px-2 py-1 bg-red-900/30 border border-red-800 rounded text-xs text-red-300">{sig}</span>
            ))}
          </div>
        </div>
      )}

      {/* Timeline */}
      <div className="flex flex-col gap-2">
        <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider">Timeline</h2>
        <Timeline entries={timeline} height={250} />
      </div>

      {/* Neighbors */}
      {neighbors.length > 0 && (
        <div className="flex flex-col gap-2">
          <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider">Connected Entities</h2>
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {neighbors.map((neighbor) => (
              <EntityCard key={neighbor.id} entity={neighbor} onClick={(e) => navigate(`/entity/${e.id}`)} />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
