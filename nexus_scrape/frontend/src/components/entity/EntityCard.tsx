import type { Entity } from '@/types/nexus';
import { ENTITY_COLORS } from '@/types/nexus';

interface EntityCardProps {
  entity: Entity;
  onClick?: (entity: Entity) => void;
  compact?: boolean;
}

export function EntityCard({ entity, onClick, compact = false }: EntityCardProps) {
  const color = ENTITY_COLORS[entity.type as keyof typeof ENTITY_COLORS] ?? '#6366f1';

  const riskLabel = (score: number) => {
    if (score >= 75) return { text: 'CRITICAL', cls: 'text-red-400' };
    if (score >= 50) return { text: 'HIGH', cls: 'text-orange-400' };
    if (score >= 25) return { text: 'MEDIUM', cls: 'text-yellow-400' };
    return { text: 'LOW', cls: 'text-green-400' };
  };
  const rl = riskLabel(entity.risk_score);

  if (compact) {
    return (
      <div
        onClick={() => onClick?.(entity)}
        className="flex items-center gap-2 px-2 py-1.5 bg-slate-800 hover:bg-slate-700 rounded cursor-pointer border border-slate-700 transition-colors"
      >
        <div className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ backgroundColor: color }} />
        <span className="text-xs text-slate-200 truncate flex-1">{entity.name}</span>
        <span className={`text-xs font-medium ${rl.cls}`}>{entity.risk_score.toFixed(0)}</span>
      </div>
    );
  }

  return (
    <div
      onClick={() => onClick?.(entity)}
      className="flex flex-col gap-2 p-3 bg-slate-800 hover:bg-slate-750 rounded-lg border border-slate-700 hover:border-indigo-600 cursor-pointer transition-all"
    >
      <div className="flex items-start gap-2">
        <div className="w-3 h-3 rounded-full flex-shrink-0 mt-0.5" style={{ backgroundColor: color }} />
        <div className="flex flex-col gap-0.5 flex-1 min-w-0">
          <span className="text-sm font-medium text-slate-100 truncate">{entity.name}</span>
          <span className="text-xs text-slate-500">{entity.type} · {entity.source || 'unknown'}</span>
        </div>
        <div className="flex flex-col items-end gap-0.5">
          <span className={`text-sm font-bold ${rl.cls}`}>{entity.risk_score.toFixed(0)}</span>
          <span className={`text-xs ${rl.cls}`}>{rl.text}</span>
        </div>
      </div>

      <div className="flex flex-wrap gap-1">
        {entity.sanctions_flag && (
          <span className="px-1.5 py-0.5 bg-red-900/60 text-red-300 rounded text-xs border border-red-800">Sanctions</span>
        )}
        {entity.pep_flag && (
          <span className="px-1.5 py-0.5 bg-yellow-900/60 text-yellow-300 rounded text-xs border border-yellow-800">PEP</span>
        )}
        {entity.risk_signals.slice(0, 3).map((sig) => (
          <span key={sig} className="px-1.5 py-0.5 bg-slate-700 text-slate-400 rounded text-xs">{sig}</span>
        ))}
        {entity.risk_signals.length > 3 && (
          <span className="px-1.5 py-0.5 bg-slate-700 text-slate-500 rounded text-xs">+{entity.risk_signals.length - 3}</span>
        )}
      </div>
    </div>
  );
}
