import { useJobStore } from '@/stores/useJobStore';
import { JobCard } from '@/components/jobs/JobCard';
import { useNavigate } from 'react-router-dom';

export function Jobs() {
  const { jobs, setActiveJob } = useJobStore();
  const navigate = useNavigate();

  return (
    <div className="flex flex-col gap-6 p-6 max-w-4xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Investigation Jobs</h1>
        <p className="text-sm text-slate-500 mt-0.5">{jobs.length} jobs total</p>
      </div>

      {jobs.length === 0 ? (
        <div className="flex flex-col items-center justify-center p-12 rounded-lg border border-slate-800 bg-slate-900">
          <p className="text-slate-500">No jobs yet. Start an investigation from the Dashboard.</p>
          <button
            onClick={() => navigate('/investigate')}
            className="mt-4 px-4 py-2 bg-indigo-700 hover:bg-indigo-600 rounded text-sm text-slate-100"
          >
            Go to Investigate
          </button>
        </div>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
          {jobs.map((job) => (
            <JobCard
              key={job.job_id}
              job={job}
              isActive={false}
              onSelect={(j) => { setActiveJob(j.job_id); navigate('/investigate'); }}
            />
          ))}
        </div>
      )}
    </div>
  );
}
