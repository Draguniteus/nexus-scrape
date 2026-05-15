import { create } from 'zustand';
import type { PivotJob, JobStatus } from '@/types/nexus';
import { startPivot as apiStartPivot, getPivotStatus } from '@/lib/api';

interface JobStore {
  jobs: PivotJob[];
  activeJobId: string | null;
  isStarting: boolean;
  error: string | null;

  startJob: (seed: import('@/types/nexus').SeedEntity, maxDepth?: number, maxNodes?: number) => Promise<string>;
  refreshJob: (jobId: string) => Promise<void>;
  setActiveJob: (id: string | null) => void;
  clearError: () => void;
}

export const useJobStore = create<JobStore>((set, get) => ({
  jobs: [],
  activeJobId: null,
  isStarting: false,
  error: null,

  startJob: async (seed, maxDepth = 3, maxNodes = 500) => {
    set({ isStarting: true, error: null });
    try {
      const job = await apiStartPivot(seed, maxDepth, maxNodes);
      set((s) => ({
        jobs: [job, ...s.jobs],
        activeJobId: job.job_id,
        isStarting: false,
      }));
      return job.job_id;
    } catch (e) {
      set({ isStarting: false, error: e instanceof Error ? e.message : 'Failed to start job' });
      throw e;
    }
  },

  refreshJob: async (jobId) => {
    try {
      const updated = await getPivotStatus(jobId);
      set((s) => ({
        jobs: s.jobs.map((j) => (j.job_id === jobId ? { ...j, ...updated } : j)),
      }));
    } catch (e) {
      console.error('[JobStore] refresh failed', e);
    }
  },

  setActiveJob: (id) => set({ activeJobId: id }),

  clearError: () => set({ error: null }),
}));
