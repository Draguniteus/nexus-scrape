import { useState } from 'react';
import { downloadPDFReport } from '@/lib/api';

interface PDFExportButtonProps {
  entityId: string;
  entityName?: string;
}

export function PDFExportButton({ entityId, entityName }: PDFExportButtonProps) {
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handleExport = async () => {
    setLoading(true);
    setError(null);
    try {
      const blob = await downloadPDFReport(entityId);
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `nexus-report-${entityName ?? entityId}.pdf`;
      document.body.appendChild(a);
      a.click();
      document.body.removeChild(a);
      URL.revokeObjectURL(url);
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Export failed');
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col gap-1">
      <button
        onClick={handleExport}
        disabled={loading}
        className="flex items-center gap-2 px-3 py-2 bg-indigo-800 hover:bg-indigo-700 disabled:bg-slate-700 disabled:text-slate-500 rounded text-xs text-slate-100 transition-colors"
      >
        <svg className="w-3.5 h-3.5" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={2}>
          <path strokeLinecap="round" strokeLinejoin="round" d="M12 16v-4m0 0H8m4 0h4m-2.519-5.636a9 9 0 01.562-5.226A9 9 0 0011.059 5.5 9 9 0 0119 14.5a9 9 0 01-5.226-1.937M12 20h.01" />
        </svg>
        {loading ? 'Generating…' : 'Export PDF'}
      </button>
      {error && (
        <span className="text-xs text-red-400">{error}</span>
      )}
    </div>
  );
}
