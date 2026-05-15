import type { PivotJob } from '@/types/nexus';

interface JobCardProps {
  job: PivotJob;
  isActive?: boolean;
  onSelect?: (job: PivotJob) => void;
}

export function JobCard({ job, isActive = false, onSelect }: JobCardProps) {
  const statusColor = {
    PENDING: 'bg-slate-600',
    RUNNING: 'bg-indigo-600 animate-pulse',
    COMPLETED: 'bg-green-700',
    FAILED: 'bg-red-700',
    CANCELLED: 'bg-slate-700',
  }[job.status] ?? 'bg-slate-600';

  const formattedDate = (iso?: string) => {
    if (!iso) return '—';
    try { return new Date(iso).toLocaleString(); } catch { return iso; }
  };

  return (
    <div
      onClick={() => onSelect?.(job)}
      className={`flex flex-col gap-2 p-3 rounded-lg border transition-colors cursor-pointer ${
        isActive ? 'bg-indigo-950 border-indigo-700' : 'bg-slate-900 border-slate-700 hover:border-slate-600'
      }`}
    >
      <div className="flex items-center justify-between">
        <div className="flex items-center gap-2">
          <div className={`w-2 h-2 rounded-full ${statusColor}`} />
          <span className="text-xs font-mono text-slate-300">{job.job_id.slice(0, 8)}…</span>
        </div>
        <span className={`text-xs px-1.5 py-0.5 rounded border ${
          job.status === 'COMPLETED' ? 'bg-green-900/60 text-green-300 border-green-800' :
          job.status === 'RUNNING' ? 'bg-indigo-900/60 text-indigo-300 border-indigo-800' :
          job.status === 'FAILED' ? 'bg-red-900/60 text-red-300 border-red-800' :
          'bg-slate-800 text-slate-400 border-slate-700'
        }`}>
          {job.status}
        </span>
      </div>

      {job.status === 'RUNNING' && (
        <div className="flex gap-4 text-xs text-slate-400">
          <span>Nodes: <span className="text-indigo-400">{job.nodes_discovered ?? 0}</span></span>
          <span>Rels: <span className="text-indigo-400">{job.relationships_discovered ?? 0}</span></span>
        </div>
      )}

      {job.status === 'COMPLETED' && (
        <div className="flex gap-4 text-xs text-slate-400">
          <span>Nodes: <span className="text-green-400">{job.nodes_discovered ?? 0}</span></span>
          <span>Rels: <span className="text-green-400">{job.relationships_discovered ?? 0}</span></span>
        </div>
      )}

      {job.errors && job.errors.length > 0 && (
        <div className="flex flex-col gap-0.5">
          {job.errors.slice(0, 2).map((err, i) => (
            <span key={i} className="text-xs text-red-400 truncate">{err}</span>
          ))}
          {job.errors.length > 2 && (
            <span className="text-xs text-slate-600">+{job.errors.length - 2} more errors</span>
          )}
        </div>
      )}

      <div className="flex justify-between text-[10px] text-slate-600">
        <span>Created: {formattedDate(job.created_at)}</span>
        {job.completed_at && <span>Done: {formattedDate(job.completed_at)}</span>}
      </div>
    </div>
  );
}
