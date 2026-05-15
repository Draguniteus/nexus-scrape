import { useEffect, useState } from 'react';
import { getHealth, getMetrics } from '@/lib/api';
import { useJobStore } from '@/stores/useJobStore';
import { JobCard } from '@/components/jobs/JobCard';
import { EntityCard } from '@/components/entity/EntityCard';
import { useNavigate } from 'react-router-dom';

export function Dashboard() {
  const [health, setHealth] = useState<{ status: string; service: string } | null>(null);
  const [metrics, setMetrics] = useState<string>('');
  const { jobs, setActiveJob } = useJobStore();
  const navigate = useNavigate();

  useEffect(() => {
    getHealth().then(setHealth).catch(() => setHealth({ status: 'unavailable', service: 'nexus-scrape' }));
    getMetrics().then(setMetrics).catch(() => setMetrics('# metrics unavailable'));
  }, []);

  const recentJobs = jobs.slice(0, 5);
  const activeJobs = jobs.filter((j) => j.status === 'RUNNING');

  return (
    <div className="flex flex-col gap-6 p-6 max-w-7xl mx-auto">
      {/* Header */}
      <div className="flex items-center justify-between">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Nexus Scrape</h1>
          <p className="text-sm text-slate-500 mt-0.5">OSINT Intelligence Platform</p>
        </div>
        <div className="flex items-center gap-2">
          <div className={`w-2 h-2 rounded-full ${health?.status === 'ok' ? 'bg-green-500' : 'bg-red-500'}`} />
          <span className="text-xs text-slate-400">{health?.status === 'ok' ? 'Backend online' : 'Backend offline'}</span>
        </div>
      </div>

      {/* Quick stats */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-4">
        {[
          { label: 'Total Jobs', value: jobs.length, color: 'text-indigo-400' },
          { label: 'Running', value: activeJobs.length, color: 'text-orange-400' },
          { label: 'Completed', value: jobs.filter((j) => j.status === 'COMPLETED').length, color: 'text-green-400' },
          { label: 'Failed', value: jobs.filter((j) => j.status === 'FAILED').length, color: 'text-red-400' },
        ].map(({ label, value, color }) => (
          <div key={label} className="p-4 bg-slate-900 rounded-lg border border-slate-700">
            <div className={`text-2xl font-bold ${color}`}>{value}</div>
            <div className="text-xs text-slate-500 mt-1">{label}</div>
          </div>
        ))}
      </div>

      {/* Quick actions */}
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <button
          onClick={() => navigate('/investigate')}
          className="p-4 bg-indigo-950 border border-indigo-800 rounded-lg hover:border-indigo-600 transition-colors text-left"
        >
          <div className="text-sm font-medium text-indigo-300">New Investigation</div>
          <div className="text-xs text-indigo-500 mt-1">Start a pivot from a seed entity</div>
        </button>
        <button
          onClick={() => navigate('/jobs')}
          className="p-4 bg-slate-900 border border-slate-700 rounded-lg hover:border-slate-600 transition-colors text-left"
        >
          <div className="text-sm font-medium text-slate-300">View All Jobs</div>
          <div className="text-xs text-slate-500 mt-1">{jobs.length} total jobs tracked</div>
        </button>
        <button
          onClick={() => navigate('/settings')}
          className="p-4 bg-slate-900 border border-slate-700 rounded-lg hover:border-slate-600 transition-colors text-left"
        >
          <div className="text-sm font-medium text-slate-300">Settings</div>
          <div className="text-xs text-slate-500 mt-1">Configure API keys & defaults</div>
        </button>
      </div>

      {/* Recent jobs */}
      {recentJobs.length > 0 && (
        <div className="flex flex-col gap-3">
          <div className="flex items-center justify-between">
            <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider">Recent Jobs</h2>
            <button onClick={() => navigate('/jobs')} className="text-xs text-indigo-400 hover:text-indigo-300">View all</button>
          </div>
          <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
            {recentJobs.map((job) => (
              <JobCard key={job.job_id} job={job} onSelect={(j) => { setActiveJob(j.job_id); navigate('/investigate'); }} />
            ))}
          </div>
        </div>
      )}

      {/* Metrics preview */}
      {metrics && (
        <div className="p-4 bg-slate-900 rounded-lg border border-slate-700">
          <h2 className="text-xs font-semibold text-slate-400 uppercase tracking-wider mb-2">Metrics</h2>
          <pre className="text-xs text-slate-500 overflow-x-auto max-h-40 font-mono">{metrics}</pre>
        </div>
      )}
    </div>
  );
}
