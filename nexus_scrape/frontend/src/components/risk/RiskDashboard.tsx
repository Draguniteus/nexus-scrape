import { useState, useMemo } from 'react';
import type { Entity, EntityType, RiskSignal } from '@/types/nexus';
import { ENTITY_COLORS } from '@/types/nexus';

interface RiskDashboardProps {
  entities: Entity[];
}

type SortKey = 'name' | 'type' | 'source' | 'risk_score';
type SortDir = 'asc' | 'desc';

const SIGNAL_LABELS: Record<RiskSignal, string> = {
  OFAC_SANCTIONS: 'OFAC Sanctions',
  EU_SANCTIONS: 'EU Sanctions',
  UN_SANCTIONS: 'UN Sanctions',
  UK_SANCTIONS: 'UK Sanctions',
  PEP: 'PEP',
  ADVERSE_MEDIA: 'Adverse Media',
  CRIMINAL: 'Criminal',
  LEGAL_DISPUTE: 'Legal Dispute',
  HIGH_RISK_INDUSTRY: 'High-Risk Industry',
  GOVT_ROLE: 'Government Role',
  CONFLICT_OF_INTEREST: 'Conflict of Interest',
  UNVERIFIABLE: 'Unverifiable',
};

export function RiskDashboard({ entities }: RiskDashboardProps) {
  const [filterType, setFilterType] = useState<EntityType | 'ALL'>('ALL');
  const [filterSource, setFilterSource] = useState<string>('ALL');
  const [filterBand, setFilterBand] = useState<string>('ALL');
  const [sortKey, setSortKey] = useState<SortKey>('risk_score');
  const [sortDir, setSortDir] = useState<SortDir>('desc');

  const sources = useMemo(() => ['ALL', ...Array.from(new Set(entities.map((e) => e.source)).add('unknown'))], [entities]);

  const riskBand = (score: number) => {
    if (score >= 75) return 'CRITICAL';
    if (score >= 50) return 'HIGH';
    if (score >= 25) return 'MEDIUM';
    return 'LOW';
  };

  const bandColor = (band: string) => {
    if (band === 'CRITICAL') return 'bg-red-900/60 text-red-300 border-red-700';
    if (band === 'HIGH') return 'bg-orange-900/60 text-orange-300 border-orange-700';
    if (band === 'MEDIUM') return 'bg-yellow-900/60 text-yellow-300 border-yellow-700';
    return 'bg-green-900/60 text-green-300 border-green-700';
  };

  const filtered = useMemo(() => {
    return entities
      .filter((e) => {
        if (filterType !== 'ALL' && e.type !== filterType) return false;
        if (filterSource !== 'ALL' && e.source !== filterSource) return false;
        if (filterBand !== 'ALL' && riskBand(e.risk_score) !== filterBand) return false;
        return true;
      })
      .sort((a, b) => {
        let cmp = 0;
        if (sortKey === 'name') cmp = a.name.localeCompare(b.name);
        else if (sortKey === 'type') cmp = a.type.localeCompare(b.type);
        else if (sortKey === 'source') cmp = (a.source || 'unknown').localeCompare(b.source || 'unknown');
        else cmp = a.risk_score - b.risk_score;
        return sortDir === 'asc' ? cmp : -cmp;
      });
  }, [entities, filterType, filterSource, filterBand, sortKey, sortDir]);

  const toggleSort = (key: SortKey) => {
    if (sortKey === key) setSortDir((d) => (d === 'asc' ? 'desc' : 'asc'));
    else { setSortKey(key); setSortDir('desc'); }
  };

  const SortIcon = ({ col }: { col: SortKey }) =>
    sortKey === col ? (
      <span className="ml-1">{sortDir === 'asc' ? '↑' : '↓'}</span>
    ) : null;

  return (
    <div className="flex flex-col gap-3">
      {/* Filters */}
      <div className="flex flex-wrap gap-2 p-3 bg-slate-900 rounded-lg border border-slate-700">
        <div className="flex flex-col gap-1">
          <label className="text-xs text-slate-500">Type</label>
          <select
            value={filterType}
            onChange={(e) => setFilterType(e.target.value as EntityType | 'ALL')}
            className="bg-slate-800 border border-slate-600 rounded px-2 py-1 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
          >
            <option value="ALL">All</option>
            {Object.keys(ENTITY_COLORS).map((t) => (
              <option key={t} value={t}>{t}</option>
            ))}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label className="text-xs text-slate-500">Source</label>
          <select
            value={filterSource}
            onChange={(e) => setFilterSource(e.target.value)}
            className="bg-slate-800 border border-slate-600 rounded px-2 py-1 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
          >
            {sources.map((s) => <option key={s} value={s}>{s}</option>)}
          </select>
        </div>
        <div className="flex flex-col gap-1">
          <label className="text-xs text-slate-500">Risk Band</label>
          <select
            value={filterBand}
            onChange={(e) => setFilterBand(e.target.value)}
            className="bg-slate-800 border border-slate-600 rounded px-2 py-1 text-xs text-slate-200 focus:outline-none focus:border-indigo-500"
          >
            {['ALL', 'CRITICAL', 'HIGH', 'MEDIUM', 'LOW'].map((b) => <option key={b} value={b}>{b}</option>)}
          </select>
        </div>
        <div className="flex items-end">
          <span className="text-xs text-slate-500">{filtered.length} entities</span>
        </div>
      </div>

      {/* Table */}
      <div className="overflow-x-auto rounded-lg border border-slate-700">
        <table className="w-full text-xs">
          <thead>
            <tr className="bg-slate-800 border-b border-slate-700">
              {[
                { key: 'name' as SortKey, label: 'Name' },
                { key: 'type' as SortKey, label: 'Type' },
                { key: 'source' as SortKey, label: 'Source' },
                { key: 'risk_score' as SortKey, label: 'Risk Score' },
              ].map(({ key, label }) => (
                <th
                  key={key}
                  onClick={() => toggleSort(key)}
                  className="px-3 py-2 text-left text-slate-400 cursor-pointer hover:text-slate-200 select-none"
                >
                  {label}<SortIcon col={key} />
                </th>
              ))}
              <th className="px-3 py-2 text-left text-slate-400">Band</th>
              <th className="px-3 py-2 text-left text-slate-400">Flags</th>
            </tr>
          </thead>
          <tbody>
            {filtered.map((e) => (
              <tr key={e.id} className="border-b border-slate-800 hover:bg-slate-800/50">
                <td className="px-3 py-2 text-slate-200 font-medium max-w-[200px] truncate" title={e.name}>{e.name}</td>
                <td className="px-3 py-2">
                  <div className="flex items-center gap-1.5">
                    <div className="w-2 h-2 rounded-full" style={{ backgroundColor: ENTITY_COLORS[e.type as keyof typeof ENTITY_COLORS] ?? '#6366f1' }} />
                    <span className="text-slate-300">{e.type}</span>
                  </div>
                </td>
                <td className="px-3 py-2 text-slate-400">{e.source || 'unknown'}</td>
                <td className="px-3 py-2">
                  <span className={e.risk_score >= 75 ? 'text-red-400' : e.risk_score >= 50 ? 'text-orange-400' : e.risk_score >= 25 ? 'text-yellow-400' : 'text-green-400'}>
                    {e.risk_score.toFixed(1)}
                  </span>
                </td>
                <td className="px-3 py-2">
                  <span className={`px-1.5 py-0.5 rounded border text-xs ${bandColor(riskBand(e.risk_score))}`}>
                    {riskBand(e.risk_score)}
                  </span>
                </td>
                <td className="px-3 py-2">
                  <div className="flex gap-1">
                    {e.sanctions_flag && <span className="px-1 py-0.5 bg-red-900/60 text-red-300 rounded text-xs">SANC</span>}
                    {e.pep_flag && <span className="px-1 py-0.5 bg-yellow-900/60 text-yellow-300 rounded text-xs">PEP</span>}
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {filtered.length === 0 && (
          <div className="p-6 text-center text-slate-500 text-sm">No entities match the current filters</div>
        )}
      </div>
    </div>
  );
}
