import { useState } from 'react';
import { useGraphStore } from '@/stores/useGraphStore';
import { ENTITY_COLORS } from '@/types/nexus';
import type { EntityType } from '@/types/nexus';

export function GraphControls() {
  const { graphData, reset } = useGraphStore();
  const [filterType, setFilterType] = useState<EntityType | 'ALL'>('ALL');
  const [minRisk, setMinRisk] = useState(0);
  const [showLabels, setShowLabels] = useState(true);

  const types = Object.keys(ENTITY_COLORS) as EntityType[];

  const filteredNodes = graphData.nodes.filter((n) => {
    if (filterType !== 'ALL' && n.type !== filterType) return false;
    if (n.risk_score < minRisk) return false;
    return true;
  });

  return (
    <div className="flex flex-col gap-3 p-3 bg-slate-900 rounded-lg border border-slate-700">
      <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Graph Controls</div>

      <div className="flex flex-col gap-1">
        <label className="text-xs text-slate-400">Filter by Type</label>
        <select
          value={filterType}
          onChange={(e) => setFilterType(e.target.value as EntityType | 'ALL')}
          className="bg-slate-800 border border-slate-600 rounded px-2 py-1 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
        >
          <option value="ALL">All Types</option>
          {types.map((t) => (
            <option key={t} value={t}>{t}</option>
          ))}
        </select>
      </div>

      <div className="flex flex-col gap-1">
        <label className="text-xs text-slate-400">Min Risk Score: <span className="text-indigo-400">{minRisk}</span></label>
        <input
          type="range"
          min={0}
          max={100}
          value={minRisk}
          onChange={(e) => setMinRisk(Number(e.target.value))}
          className="w-full accent-indigo-500"
        />
      </div>

      <div className="flex items-center gap-2">
        <input
          type="checkbox"
          id="show-labels"
          checked={showLabels}
          onChange={(e) => setShowLabels(e.target.checked)}
          className="accent-indigo-500"
        />
        <label htmlFor="show-labels" className="text-xs text-slate-300">Show Labels</label>
      </div>

      <div className="grid grid-cols-2 gap-1 mt-1">
        {types.map((t) => {
          const count = graphData.nodes.filter((n) => n.type === t).length;
          return (
            <div key={t} className="flex items-center gap-1.5">
              <div className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ backgroundColor: ENTITY_COLORS[t] }} />
              <span className="text-xs text-slate-400 truncate">{t} ({count})</span>
            </div>
          );
        })}
      </div>

      <div className="text-xs text-slate-500">
        {filteredNodes.length} / {graphData.nodes.length} nodes · {graphData.links.length} links
      </div>

      <button
        onClick={reset}
        className="mt-1 px-3 py-1.5 bg-slate-700 hover:bg-slate-600 rounded text-xs text-slate-300 transition-colors"
      >
        Reset Graph
      </button>
    </div>
  );
}
