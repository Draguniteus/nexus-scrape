import { useEffect, useState } from 'react';
import { useGraphStore } from '@/stores/useGraphStore';
import { ENTITY_COLORS } from '@/types/nexus';
import type { Entity } from '@/types/nexus';
import { getEntity } from '@/lib/api';

export function NodeDetailPanel() {
  const { selectedNodeId, graphData } = useGraphStore();
  const [entity, setEntity] = useState<Entity | null>(null);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!selectedNodeId) { setEntity(null); return; }
    setLoading(true);
    getEntity(selectedNodeId)
      .then(setEntity)
      .catch(() => setEntity(null))
      .finally(() => setLoading(false));
  }, [selectedNodeId]);

  if (!selectedNodeId) {
    return (
      <div className="flex flex-col gap-3 p-3 bg-slate-900 rounded-lg border border-slate-700 h-full">
        <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Node Detail</div>
        <p className="text-xs text-slate-500">Click a node to view details</p>
      </div>
    );
  }

  const graphNode = graphData.nodes.find((n) => n.id === selectedNodeId);

  return (
    <div className="flex flex-col gap-3 p-3 bg-slate-900 rounded-lg border border-slate-700">
      <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Node Detail</div>

      {loading && <p className="text-xs text-slate-500 animate-pulse">Loading…</p>}

      {entity && (
        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-2">
            <div
              className="w-3 h-3 rounded-full flex-shrink-0"
              style={{ backgroundColor: ENTITY_COLORS[entity.type as keyof typeof ENTITY_COLORS] ?? '#6366f1' }}
            />
            <span className="text-sm font-medium text-slate-100">{entity.name}</span>
          </div>

          <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
            <span className="text-slate-500">Type</span>
            <span className="text-slate-300">{entity.type}</span>
            <span className="text-slate-500">Source</span>
            <span className="text-slate-300">{entity.source || 'unknown'}</span>
            <span className="text-slate-500">Risk Score</span>
            <span className={entity.risk_score >= 75 ? 'text-red-400' : entity.risk_score >= 50 ? 'text-orange-400' : 'text-slate-300'}>
              {entity.risk_score.toFixed(1)}
            </span>
            <span className="text-slate-500">Confidence</span>
            <span className="text-slate-300">{(entity.confidence * 100).toFixed(0)}%</span>
            <span className="text-slate-500">Sanctions</span>
            <span className={entity.sanctions_flag ? 'text-red-400' : 'text-slate-300'}>{entity.sanctions_flag ? 'YES' : 'No'}</span>
            <span className="text-slate-500">PEP</span>
            <span className={entity.pep_flag ? 'text-yellow-400' : 'text-slate-300'}>{entity.pep_flag ? 'YES' : 'No'}</span>
          </div>

          {entity.risk_signals.length > 0 && (
            <div className="mt-1">
              <div className="text-xs text-slate-500 mb-1">Risk Signals</div>
              <div className="flex flex-wrap gap-1">
                {entity.risk_signals.map((sig) => (
                  <span key={sig} className="px-1.5 py-0.5 bg-red-900/40 border border-red-800 rounded text-xs text-red-300">
                    {sig}
                  </span>
                ))}
              </div>
            </div>
          )}

          {entity.aliases.length > 0 && (
            <div className="mt-1">
              <div className="text-xs text-slate-500 mb-1">Aliases</div>
              <div className="flex flex-wrap gap-1">
                {entity.aliases.map((a) => (
                  <span key={a} className="px-1.5 py-0.5 bg-slate-800 border border-slate-700 rounded text-xs text-slate-300">{a}</span>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {graphNode && !entity && (
        <div className="flex flex-col gap-2">
          <div className="flex items-center gap-2">
            <div
              className="w-3 h-3 rounded-full"
              style={{ backgroundColor: graphNode.color }}
            />
            <span className="text-sm font-medium text-slate-100">{graphNode.name}</span>
          </div>
          <div className="grid grid-cols-2 gap-x-4 gap-y-1 text-xs">
            <span className="text-slate-500">Type</span>
            <span className="text-slate-300">{graphNode.type}</span>
            <span className="text-slate-500">Risk Score</span>
            <span className="text-slate-300">{graphNode.risk_score.toFixed(1)}</span>
          </div>
        </div>
      )}
    </div>
  );
}
