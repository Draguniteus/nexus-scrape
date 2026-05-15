import { useState, useEffect, useCallback } from 'react';
import { useWebSocket } from '@/hooks/useWebSocket';
import { useGraphStore } from '@/stores/useGraphStore';
import { useJobStore } from '@/stores/useJobStore';
import { GraphCanvas } from '@/components/graph/GraphCanvas';
import { GraphControls } from '@/components/graph/GraphControls';
import { NodeDetailPanel } from '@/components/graph/NodeDetailPanel';
import { SeedForm } from '@/components/seed/SeedForm';
import { BatchSeedUpload } from '@/components/seed/BatchSeedUpload';
import { RiskDashboard } from '@/components/risk/RiskDashboard';
import type { Entity } from '@/types/nexus';

type LeftTab = 'seed' | 'batch' | 'risk';

export function Investigate() {
  const { activeJobId, jobs, refreshJob } = useJobStore();
  const { graphData } = useGraphStore();
  const [leftTab, setLeftTab] = useState<LeftTab>('seed');
  const [showRiskTable, setShowRiskTable] = useState(false);
  const [dimensions, setDimensions] = useState({ width: 800, height: 600 });

  const { status: wsStatus } = useWebSocket({ jobId: activeJobId, enabled: !!activeJobId });

  // Poll job status while running
  useEffect(() => {
    if (!activeJobId) return;
    const activeJob = jobs.find((j) => j.job_id === activeJobId);
    if (activeJob?.status === 'RUNNING') {
      const interval = setInterval(() => refreshJob(activeJobId), 3000);
      return () => clearInterval(interval);
    }
  }, [activeJobId, jobs, refreshJob]);

  // Track container size
  useEffect(() => {
    const update = () => {
      const el = document.getElementById('graph-container');
      if (el) setDimensions({ width: el.clientWidth, height: el.clientHeight });
    };
    update();
    const ro = new ResizeObserver(update);
    const el = document.getElementById('graph-container');
    if (el) ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Collect entities from graphData for risk dashboard
  const entities: Entity[] = graphData.nodes.map((n) => ({
    id: n.id,
    type: n.type,
    name: n.name,
    aliases: [],
    source: n.source ?? '',
    source_id: null,
    risk_score: n.risk_score,
    confidence: 0,
    sanctions_flag: n.risk_score >= 75,
    pep_flag: false,
    risk_signals: [],
    properties: {},
    created_at: '',
    updated_at: '',
  }));

  const activeJob = jobs.find((j) => j.job_id === activeJobId);

  return (
    <div className="flex h-screen overflow-hidden bg-slate-950">
      {/* Left Sidebar */}
      <aside className="w-72 flex-shrink-0 flex flex-col gap-2 p-2 overflow-y-auto border-r border-slate-800">
        {/* Job status bar */}
        {activeJobId && (
          <div className="p-2 bg-slate-900 rounded-lg border border-slate-700 flex items-center gap-2">
            <div className={`w-2 h-2 rounded-full ${wsStatus === 'connected' ? 'bg-green-500' : wsStatus === 'connecting' ? 'bg-yellow-500 animate-pulse' : 'bg-slate-500'}`} />
            <span className="text-xs text-slate-300 font-mono">{activeJobId.slice(0, 8)}…</span>
            <span className="ml-auto text-xs text-slate-500">{activeJob?.status ?? 'unknown'}</span>
            <span className="text-xs text-indigo-400">{graphData.nodes.length} nodes</span>
          </div>
        )}

        {/* Tab switcher */}
        <div className="flex gap-1 p-1 bg-slate-900 rounded-lg border border-slate-700">
          {(['seed', 'batch', 'risk'] as LeftTab[]).map((tab) => (
            <button
              key={tab}
              onClick={() => setLeftTab(tab)}
              className={`flex-1 px-2 py-1 rounded text-xs transition-colors ${
                leftTab === tab ? 'bg-indigo-700 text-slate-100' : 'text-slate-400 hover:text-slate-200'
              }`}
            >
              {tab === 'seed' ? 'Seed' : tab === 'batch' ? 'Batch' : 'Risk'}
            </button>
          ))}
        </div>

        {/* Tab panels */}
        {leftTab === 'seed' && <SeedForm />}
        {leftTab === 'batch' && <BatchSeedUpload />}
        {leftTab === 'risk' && (
          <div className="flex flex-col gap-2">
            <RiskDashboard entities={entities} />
            <button
              onClick={() => setShowRiskTable((v) => !v)}
              className="text-xs text-indigo-400 hover:text-indigo-300"
            >
              {showRiskTable ? 'Hide table' : 'Show full table'}
            </button>
          </div>
        )}
      </aside>

      {/* Main: Graph Canvas */}
      <main className="flex-1 flex flex-col min-w-0">
        <div className="flex items-center justify-between px-4 py-2 border-b border-slate-800">
          <div className="flex items-center gap-3">
            <h1 className="text-sm font-semibold text-slate-300">Graph View</h1>
            <span className="text-xs text-slate-600">{graphData.nodes.length} nodes · {graphData.links.length} links</span>
          </div>
          <div className="flex items-center gap-2">
            {activeJob && (
              <span className={`text-xs px-2 py-0.5 rounded ${
                activeJob.status === 'RUNNING' ? 'bg-indigo-900/60 text-indigo-300 border border-indigo-800' :
                activeJob.status === 'COMPLETED' ? 'bg-green-900/60 text-green-300 border border-green-800' :
                activeJob.status === 'FAILED' ? 'bg-red-900/60 text-red-300 border border-red-800' :
                'bg-slate-800 text-slate-400 border border-slate-700'
              }`}>
                {activeJob.status}
              </span>
            )}
          </div>
        </div>
        <div id="graph-container" className="flex-1 relative">
          <GraphCanvas width={dimensions.width} height={dimensions.height} />
        </div>
      </main>

      {/* Right: Node detail + Controls */}
      <aside className="w-72 flex-shrink-0 flex flex-col gap-2 p-2 overflow-y-auto border-l border-slate-800">
        <NodeDetailPanel />
        <GraphControls />
      </aside>
    </div>
  );
}
