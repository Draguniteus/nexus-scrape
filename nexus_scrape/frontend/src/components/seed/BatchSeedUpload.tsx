import { useState, useCallback, useRef } from 'react';
import type { SeedEntity, EntityType } from '@/types/nexus';
import { useJobStore } from '@/stores/useJobStore';
import { useSettingsStore } from '@/stores/useSettingsStore';

interface QueuedSeed {
  id: string;
  type: EntityType;
  name: string;
  detail: string;
  status: 'pending' | 'processing' | 'done' | 'error';
  error?: string;
}

export function BatchSeedUpload() {
  const [queue, setQueue] = useState<QueuedSeed[]>([]);
  const [isProcessing, setIsProcessing] = useState(false);
  const fileInputRef = useRef<HTMLInputElement>(null);
  const { startJob } = useJobStore();
  const { maxDepth, maxNodes } = useSettingsStore();

  const parseCSVLine = (line: string): string[] => {
    const cells: string[] = [];
    let current = '';
    let inQuotes = false;
    for (const char of line) {
      if (char === '"') {
        inQuotes = !inQuotes;
      } else if (char === ',' && !inQuotes) {
        cells.push(current.trim());
        current = '';
      } else {
        current += char;
      }
    }
    cells.push(current.trim());
    return cells;
  };

  const handleFile = useCallback((file: File) => {
    const reader = new FileReader();
    reader.onload = (e) => {
      const text = e.target?.result as string;
      const lines = text.split('\n').filter((l) => l.trim());
      if (lines.length === 0) return;

      const header = parseCSVLine(lines[0]).map((h) => h.toLowerCase().replace(/[^a-z_]/g, ''));

      const typeIdx = header.findIndex((h) => ['type', 'entitytype', 'kind'].includes(h));
      const nameIdx = header.findIndex((h) => ['name', 'entity', 'company', 'person', 'email', 'domain', 'address'].includes(h));
      const detailIdx = header.findIndex((h) => ['detail', 'jurisdiction', 'blockchain', 'note'].includes(h));

      const seeds: QueuedSeed[] = [];
      for (let i = 1; i < lines.length; i++) {
        const cols = parseCSVLine(lines[i]);
        const rawType = (typeIdx >= 0 ? cols[typeIdx] : 'COMPANY').toUpperCase();
        const name = nameIdx >= 0 ? cols[nameIdx] : '';
        const detail = detailIdx >= 0 ? cols[detailIdx] : '';

        let type: EntityType = 'COMPANY';
        if (['COMPANY', 'PERSON', 'EMAIL', 'DOMAIN', 'CRYPTO_WALLET', 'DOCUMENT_HASH', 'IP_ADDRESS', 'PHONE_NUMBER'].includes(rawType)) {
          type = rawType as EntityType;
        }

        if (name) {
          seeds.push({
            id: `${Date.now()}-${i}`,
            type,
            name,
            detail,
            status: 'pending',
          });
        }
      }

      setQueue((prev) => [...prev, ...seeds]);
    };
    reader.readAsText(file);
  }, []);

  const handleDrop = useCallback((e: React.DragEvent) => {
    e.preventDefault();
    const file = e.dataTransfer.files[0];
    if (file && (file.name.endsWith('.csv') || file.name.endsWith('.txt'))) {
      handleFile(file);
    }
  }, [handleFile]);

  const handleFileInput = useCallback((e: React.ChangeEvent<HTMLInputElement>) => {
    const file = e.target.files?.[0];
    if (file) handleFile(file);
  }, [handleFile]);

  const processQueue = async () => {
    setIsProcessing(true);
    const pending = queue.filter((s) => s.status === 'pending');
    for (const seed of pending) {
      setQueue((prev) => prev.map((s) => s.id === seed.id ? { ...s, status: 'processing' } : s));
      try {
        let seedEntity: SeedEntity;
        switch (seed.type) {
          case 'COMPANY':
            seedEntity = { type: 'COMPANY', name: seed.name, jurisdiction: seed.detail || undefined };
            break;
          case 'PERSON':
            seedEntity = { type: 'PERSON', name: seed.name };
            break;
          case 'EMAIL':
            seedEntity = { type: 'EMAIL', email: seed.name };
            break;
          case 'DOMAIN':
            seedEntity = { type: 'DOMAIN', domain: seed.name };
            break;
          case 'CRYPTO_WALLET':
            seedEntity = { type: 'CRYPTO_WALLET', address: seed.name, blockchain: seed.detail || 'ethereum' };
            break;
          case 'DOCUMENT_HASH':
            seedEntity = { type: 'DOCUMENT_HASH', hash: seed.name };
            break;
          default:
            seedEntity = { type: seed.type as SeedEntity extends { type: infer T } ? T : never, name: seed.name } as SeedEntity;
        }
        await startJob(seedEntity, maxDepth, maxNodes);
        setQueue((prev) => prev.map((s) => s.id === seed.id ? { ...s, status: 'done' } : s));
      } catch (err) {
        setQueue((prev) => prev.map((s) => s.id === seed.id ? { ...s, status: 'error', error: err instanceof Error ? err.message : 'Unknown error' } : s));
      }
    }
    setIsProcessing(false);
  };

  const removeFromQueue = (id: string) => setQueue((prev) => prev.filter((s) => s.id !== id));
  const clearDone = () => setQueue((prev) => prev.filter((s) => s.status !== 'done'));

  const pendingCount = queue.filter((s) => s.status === 'pending').length;
  const doneCount = queue.filter((s) => s.status === 'done').length;

  return (
    <div className="flex flex-col gap-3 p-3 bg-slate-900 rounded-lg border border-slate-700">
      <div className="text-xs font-semibold text-slate-400 uppercase tracking-wider">Batch Upload</div>

      {/* Drop zone */}
      <div
        onDrop={handleDrop}
        onDragOver={(e) => e.preventDefault()}
        className="border-2 border-dashed border-slate-600 hover:border-indigo-500 rounded-lg p-4 text-center cursor-pointer transition-colors"
        onClick={() => fileInputRef.current?.click()}
      >
        <input
          ref={fileInputRef}
          type="file"
          accept=".csv,.txt"
          onChange={handleFileInput}
          className="hidden"
        />
        <p className="text-xs text-slate-400">Drop CSV file here or click to browse</p>
        <p className="text-xs text-slate-600 mt-1">Columns: type, name, jurisdiction (optional)</p>
      </div>

      {/* Queue */}
      {queue.length > 0 && (
        <div className="flex flex-col gap-1 max-h-48 overflow-y-auto">
          {queue.map((s) => (
            <div key={s.id} className="flex items-center gap-2 text-xs">
              <span className={`w-2 h-2 rounded-full flex-shrink-0 ${
                s.status === 'pending' ? 'bg-slate-500' :
                s.status === 'processing' ? 'bg-indigo-500 animate-pulse' :
                s.status === 'done' ? 'bg-green-500' : 'bg-red-500'
              }`} />
              <span className="text-slate-300 truncate flex-1" title={s.name}>{s.name}</span>
              <span className="text-slate-600 text-[10px]">{s.type}</span>
              <button
                onClick={() => removeFromQueue(s.id)}
                className="text-slate-600 hover:text-red-400 ml-1"
              >
                ×
              </button>
            </div>
          ))}
        </div>
      )}

      {queue.length > 0 && (
        <div className="flex gap-2">
          <button
            onClick={processQueue}
            disabled={isProcessing || pendingCount === 0}
            className="flex-1 px-3 py-1.5 bg-indigo-700 hover:bg-indigo-600 disabled:bg-slate-700 disabled:text-slate-500 rounded text-xs text-slate-100 transition-colors"
          >
            {isProcessing ? 'Processing…' : `Process ${pendingCount} seed${pendingCount !== 1 ? 's' : ''}`}
          </button>
          {doneCount > 0 && (
            <button
              onClick={clearDone}
              className="px-3 py-1.5 bg-slate-700 hover:bg-slate-600 rounded text-xs text-slate-300 transition-colors"
            >
              Clear done
            </button>
          )}
        </div>
      )}
    </div>
  );
}
