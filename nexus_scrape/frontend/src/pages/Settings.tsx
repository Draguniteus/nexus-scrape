import { useSettingsStore } from '@/stores/useSettingsStore';

const PRESET_KEYS = [
  { name: 'OPENCORPORATES_API_KEY', label: 'OpenCorporates', description: 'Company lookup' },
  { name: 'EDGAR_API_KEY', label: 'SEC EDGAR', description: 'SEC filings' },
  { name: 'ETHERSCAN_API_KEY', label: 'Etherscan', description: 'Ethereum transactions' },
  { name: 'COINGECKO_API_KEY', label: 'CoinGecko', description: 'Crypto prices' },
  { name: 'VIRUSTOTAL_API_KEY', label: 'VirusTotal', description: 'Domain/URL scanning' },
  { name: 'ABUSEIPDB_API_KEY', label: 'AbuseIPDB', description: 'IP reputation' },
  { name: 'OPENSANCTIONS_API_KEY', label: 'OpenSanctions', description: 'Sanctions lists' },
  { name: 'ANTHROPIC_API_KEY', label: 'Anthropic', description: 'LLM extraction' },
  { name: 'MINIMAX_API_KEY', label: 'MiniMax', description: 'LLM extraction' },
];

export function Settings() {
  const {
    apiKeys,
    maxDepth,
    maxNodes,
    riskThreshold,
    wsReconnect,
    setApiKey,
    removeApiKey,
    setMaxDepth,
    setMaxNodes,
    setRiskThreshold,
    setWsReconnect,
  } = useSettingsStore();

  return (
    <div className="flex flex-col gap-6 p-6 max-w-3xl mx-auto">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Settings</h1>
        <p className="text-sm text-slate-500 mt-0.5">Configure API keys, defaults, and UI preferences</p>
      </div>

      {/* API Keys */}
      <div className="flex flex-col gap-3">
        <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider">API Keys</h2>
        <div className="flex flex-col gap-2">
          {PRESET_KEYS.map(({ name, label, description }) => {
            const stored = apiKeys[name];
            return (
              <div key={name} className="flex flex-col gap-1 p-3 bg-slate-900 rounded-lg border border-slate-700">
                <div className="flex items-center justify-between">
                  <div>
                    <div className="text-sm font-medium text-slate-200">{label}</div>
                    <div className="text-xs text-slate-500">{description}</div>
                  </div>
                  {stored && (
                    <div className="flex items-center gap-2">
                      <span className="text-xs text-green-400">Configured</span>
                      <span className="text-xs text-slate-600">·</span>
                      <button
                        onClick={() => removeApiKey(name)}
                        className="text-xs text-red-400 hover:text-red-300"
                      >
                        Remove
                      </button>
                    </div>
                  )}
                </div>
                <div className="flex gap-2 mt-1">
                  <input
                    type="password"
                    placeholder="Paste API key…"
                    defaultValue={stored?.key ?? ''}
                    className="flex-1 bg-slate-800 border border-slate-600 rounded px-2 py-1 text-xs text-slate-200 placeholder:text-slate-600 focus:outline-none focus:border-indigo-500"
                    onBlur={(e) => {
                      const val = e.target.value.trim();
                      if (val) setApiKey(name, val, label);
                    }}
                  />
                  <button
                    onClick={(e) => {
                      const input = e.currentTarget.parentElement?.querySelector('input') as HTMLInputElement;
                      const val = input?.value.trim();
                      if (val) setApiKey(name, val, label);
                    }}
                    className="px-3 py-1 bg-indigo-700 hover:bg-indigo-600 rounded text-xs text-slate-100"
                  >
                    Save
                  </button>
                </div>
              </div>
            );
          })}
        </div>
      </div>

      {/* Defaults */}
      <div className="flex flex-col gap-3">
        <h2 className="text-sm font-semibold text-slate-400 uppercase tracking-wider">Pivot Defaults</h2>
        <div className="grid grid-cols-2 gap-3">
          <div className="flex flex-col gap-1 p-3 bg-slate-900 rounded-lg border border-slate-700">
            <label className="text-xs text-slate-400">Max Depth</label>
            <input
              type="number"
              min={1}
              max={10}
              value={maxDepth}
              onChange={(e) => setMaxDepth(Number(e.target.value))}
              className="bg-slate-800 border border-slate-600 rounded px-2 py-1 text-sm text-slate-200 focus:outline-none focus:border-indigo-500"
            />
          </div>
          <div className="flex flex-col gap-1 p-3 bg-slate-900 rounded-lg border border-slate-700">
            <label className="text-xs text-slate-400">Max Nodes</label>
            <input
              type="number"
              min={10}
              max={10000}
              value={maxNodes}
              onChange={(e) => setMaxNodes(Number(e.target.value))}
              className="bg-slate-800 border border-slate-600 rounded px-2 py-1 text-sm text-slate-200 focus:outline-none focus:border-indigo-500"
            />
          </div>
          <div className="flex flex-col gap-1 p-3 bg-slate-900 rounded-lg border border-slate-700">
            <label className="text-xs text-slate-400">Min Risk Threshold</label>
            <input
              type="number"
              min={0}
              max={100}
              value={riskThreshold}
              onChange={(e) => setRiskThreshold(Number(e.target.value))}
              className="bg-slate-800 border border-slate-600 rounded px-2 py-1 text-sm text-slate-200 focus:outline-none focus:border-indigo-500"
            />
          </div>
          <div className="flex items-center gap-3 p-3 bg-slate-900 rounded-lg border border-slate-700">
            <input
              type="checkbox"
              id="ws-reconnect"
              checked={wsReconnect}
              onChange={(e) => setWsReconnect(e.target.checked)}
              className="accent-indigo-500"
            />
            <label htmlFor="ws-reconnect" className="text-sm text-slate-300">Auto-reconnect WebSocket</label>
          </div>
        </div>
      </div>
    </div>
  );
}
