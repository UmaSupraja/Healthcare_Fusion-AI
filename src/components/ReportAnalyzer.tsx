import React, { useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  FileText,
  Info,
  Upload,
} from 'lucide-react';
import { analyzeUploadedReport } from '../services/api';
import { LabValueItem, ReportAnalysisResponse } from '../types/healthcare';

interface ReportAnalyzerProps {
  backendOnline: boolean;
  initialFile?: File | null;
  onClearInitialFile?: () => void;
}

function getStatusLabel(status: LabValueItem['status']): { text: string; className: string } {
  switch (status) {
    case 'high':
      return { text: 'Above Range (High)', className: 'text-red-700 dark:text-red-400 font-semibold' };
    case 'low':
      return { text: 'Below Range (Low)', className: 'text-amber-700 dark:text-amber-400 font-semibold' };
    case 'normal':
      return { text: 'Within Range (Normal)', className: 'text-emerald-700 dark:text-emerald-400 font-medium' };
    default:
      return { text: 'Needs Review (Uncertain)', className: 'text-slate-600 dark:text-slate-400 font-medium' };
  }
}

function renderReportBold(text: string): React.ReactNode {
  const parts = text.split(/(\*\*[^*]+\*\*)/g);
  return parts.map((part, idx) => {
    if (part.startsWith('**') && part.endsWith('**') && part.length > 4) {
      return (
        <strong key={idx} className="font-semibold text-slate-900 dark:text-slate-100">
          {part.slice(2, -2)}
        </strong>
      );
    }
    return <React.Fragment key={idx}>{part}</React.Fragment>;
  });
}

function FormattedReportExplanation({ text }: { text: string }) {
  const lines = text.split('\n');
  const blocks: React.ReactNode[] = [];
  let bullets: string[] = [];

  const flush = (key: string) => {
    if (bullets.length === 0) return;
    blocks.push(
      <ul key={key} className="list-disc pl-5 space-y-1.5 my-1.5">
        {bullets.map((b, i) => (
          <li key={i} className="leading-relaxed">
            {renderReportBold(b)}
          </li>
        ))}
      </ul>
    );
    bullets = [];
  };

  lines.forEach((raw, idx) => {
    const trimmed = raw.trim();
    if (/^[-*•]\s+/.test(trimmed)) {
      bullets.push(trimmed.replace(/^[-*•]\s+/, ''));
    } else {
      flush(`ul-${idx}`);
      if (trimmed) {
        const isEmergencyLine = /^(\*\*)?emergency warning/i.test(trimmed);
        blocks.push(
          <p
            key={`p-${idx}`}
            className={
              isEmergencyLine
                ? 'mt-2 rounded-lg bg-red-50/90 dark:bg-red-950/40 border border-red-200 dark:border-red-900 px-3 py-2 text-red-900 dark:text-red-200 leading-relaxed'
                : 'leading-relaxed'
            }
          >
            {renderReportBold(trimmed)}
          </p>
        );
      }
    }
  });
  flush('ul-end');
  return <div className="space-y-2">{blocks}</div>;
}

export const ReportAnalyzer: React.FC<ReportAnalyzerProps> = ({
  backendOnline,
  initialFile,
  onClearInitialFile,
}) => {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [isAnalyzing, setIsAnalyzing] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [analysis, setAnalysis] = useState<ReportAnalysisResponse | null>(null);
  const [editableValues, setEditableValues] = useState<LabValueItem[]>([]);
  const [userConfirmedUncertain, setUserConfirmedUncertain] = useState(false);

  React.useEffect(() => {
    if (initialFile) {
      setSelectedFile(initialFile);
      handleAnalyze(initialFile);
      onClearInitialFile?.();
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [initialFile]);

  async function handleAnalyze(fileToAnalyze?: File) {
    const file = fileToAnalyze ?? selectedFile;
    if (!file) {
      return;
    }

    setError(null);
    setIsAnalyzing(true);
    setUserConfirmedUncertain(false);

    try {
      const result = await analyzeUploadedReport(file);
      setAnalysis(result);
      setEditableValues(result.extracted_values ?? []);
    } catch (err) {
      setAnalysis(null);
      setEditableValues([]);
      setError(
        err instanceof Error
          ? err.message
          : 'Could not analyze the report. Ensure the FastAPI backend is running on port 8000.'
      );
    } finally {
      setIsAnalyzing(false);
    }
  }

  function handleNumericCorrection(index: number, rawValue: string) {
    const parsed = Number(rawValue);
    if (Number.isNaN(parsed)) {
      return;
    }
    setEditableValues((prev) =>
      prev.map((item, idx) => {
        if (idx !== index) return item;
        let nextStatus: LabValueItem['status'] = item.status;
        if (item.reference_low !== null && item.reference_high !== null) {
          if (parsed < item.reference_low) nextStatus = 'low';
          else if (parsed > item.reference_high) nextStatus = 'high';
          else nextStatus = 'normal';
        }
        return {
          ...item,
          value: parsed,
          status: nextStatus,
          needs_user_confirmation: false,
        };
      })
    );
  }

  const hasUncertainItems = editableValues.some((v) => v.needs_user_confirmation || v.status === 'uncertain');

  return (
    <div className="max-w-5xl mx-auto space-y-6">
      {/* Scope & Exclusion Notice */}
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-4">
        <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
          <div>
            <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">
              Laboratory & Printed Medical Report Understanding
            </h1>
            <p className="text-sm text-slate-600 dark:text-slate-400 mt-1">
              Upload a digital PDF or clear printed lab report (PNG/JPG). Values are extracted and compared deterministically against printed or standard clinical ranges.
            </p>
          </div>
          {!backendOnline && (
            <span className="text-xs text-amber-700 dark:text-amber-300 font-medium whitespace-nowrap shrink-0">
              Requires local FastAPI server
            </span>
          )}
        </div>

        <div className="rounded-lg border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/50 px-4 py-3 text-xs text-slate-600 dark:text-slate-300 flex items-start gap-2.5">
          <Info className="w-4 h-4 text-teal-700 dark:text-teal-400 shrink-0 mt-0.5" />
          <span>
            Clinical Safety Scope: Handwritten prescriptions and raw radiology images (X-ray, MRI, CT scans) are automatically rejected. Reports (max 10 MB) are processed temporarily in memory and never stored permanently.
          </span>
        </div>

        {/* Upload Bar */}
        <div className="flex flex-col sm:flex-row items-stretch sm:items-center gap-3">
          <label className="flex-1 flex items-center gap-3 rounded-lg border border-dashed border-slate-300 dark:border-slate-700 bg-slate-50/60 dark:bg-slate-800/30 px-4 py-3 cursor-pointer hover:border-teal-600 transition-colors">
            <Upload className="w-4 h-4 text-slate-500 shrink-0" />
            <span className="text-sm text-slate-700 dark:text-slate-300 truncate">
              {selectedFile ? `${selectedFile.name} (${Math.round(selectedFile.size / 1024)} KB)` : 'Select a printed lab report (.pdf, .png, .jpg)'}
            </span>
            <input
              type="file"
              accept=".pdf,.png,.jpg,.jpeg"
              className="sr-only"
              onChange={(e) => {
                const file = e.target.files?.[0] ?? null;
                setSelectedFile(file);
                if (file) {
                  handleAnalyze(file);
                }
              }}
            />
          </label>

          <button
            type="button"
            disabled={!selectedFile || isAnalyzing}
            onClick={() => handleAnalyze()}
            className="px-5 py-3 rounded-lg bg-teal-700 hover:bg-teal-800 disabled:opacity-40 text-white text-sm font-medium transition-colors whitespace-nowrap shrink-0"
          >
            {isAnalyzing ? 'Analyzing Report...' : 'Analyze Report'}
          </button>
        </div>

        {error && (
          <div className="rounded-lg border border-red-200 dark:border-red-900 bg-red-50 dark:bg-red-950/30 px-4 py-3 text-xs text-red-800 dark:text-red-300 flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}
      </div>

      {/* Loading Skeleton */}
      {isAnalyzing && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 space-y-3 animate-pulse">
          <div className="h-5 w-48 bg-slate-200 dark:bg-slate-800 rounded" />
          <div className="h-10 w-full bg-slate-100 dark:bg-slate-800/70 rounded" />
          <div className="h-10 w-full bg-slate-100 dark:bg-slate-800/70 rounded" />
          <div className="h-10 w-full bg-slate-100 dark:bg-slate-800/70 rounded" />
        </div>
      )}

      {/* Results View */}
      {!isAnalyzing && analysis && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <div className="px-5 py-4 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3">
            <div>
              <div className="flex flex-wrap items-center gap-2">
                <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                  Extracted Laboratory Parameters
                </h2>
                {analysis.report_scope && (
                  <span className="rounded-md bg-teal-50 dark:bg-teal-950/60 border border-teal-200 dark:border-teal-800 px-2 py-0.5 text-[11px] font-semibold text-teal-800 dark:text-teal-300">
                    {analysis.report_scope === 'package' ? 'Multi-Test Health Package' : 'Single Blood Test'}
                  </span>
                )}
                {analysis.patient_name && (
                  <span className="rounded-md bg-slate-100 dark:bg-slate-800 px-2 py-0.5 text-[11px] font-medium text-slate-700 dark:text-slate-300">
                    Patient: {analysis.patient_name}
                  </span>
                )}
              </div>
              <div className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                {analysis.filename} · {analysis.report_type} · {analysis.extraction_method.toUpperCase()} extraction · <span className="tabular-nums">{editableValues.length}</span> values detected
              </div>
            </div>
            <div className="text-xs text-slate-700 dark:text-slate-300">
              <span className="text-slate-500 dark:text-slate-400">Suggested Follow-up:</span>{' '}
              <span className="font-semibold">{analysis.suggested_doctor}</span>
            </div>
          </div>

          {hasUncertainItems && (
            <div className="px-5 py-3 bg-amber-50 dark:bg-amber-950/30 border-b border-amber-200 dark:border-amber-900 flex flex-col sm:flex-row sm:items-center justify-between gap-3 text-xs text-amber-900 dark:text-amber-200">
              <span>
                One or more OCR values need verification. You can edit numbers directly in the table below before reviewing the interpretation.
              </span>
              <label className="inline-flex items-center gap-2 font-medium cursor-pointer whitespace-nowrap shrink-0">
                <input
                  type="checkbox"
                  checked={userConfirmedUncertain}
                  onChange={(e) => setUserConfirmedUncertain(e.target.checked)}
                  className="rounded border-amber-400 text-teal-700"
                />
                <span>I verified the printed values</span>
              </label>
            </div>
          )}

          {editableValues.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="w-full text-left border-collapse text-sm">
                <thead>
                  <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/40 text-xs font-semibold text-slate-600 dark:text-slate-300">
                    <th className="py-3 px-5">Parameter</th>
                    <th className="py-3 px-4 text-right">Measured Value</th>
                    <th className="py-3 px-4">Reference Range</th>
                    <th className="py-3 px-4">Source</th>
                    <th className="py-3 px-5">Clinical Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                  {editableValues.map((row, index) => {
                    const statusMeta = getStatusLabel(row.status);
                    return (
                      <tr key={`${row.test_name}-${index}`} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30">
                        <td className="py-3 px-5 font-medium text-slate-900 dark:text-slate-100">
                          {row.test_name}
                        </td>
                        <td className="py-3 px-4 text-right font-mono tabular-nums text-slate-900 dark:text-slate-100">
                          <div className="inline-flex items-center justify-end gap-1.5">
                            <input
                              type="number"
                              step="any"
                              aria-label={`Edit ${row.test_name} value`}
                              value={row.value}
                              onChange={(e) => handleNumericCorrection(index, e.target.value)}
                              className="w-24 text-right rounded border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 px-2 py-1 text-xs font-mono tabular-nums"
                            />
                            <span className="text-xs text-slate-500 dark:text-slate-400">{row.unit}</span>
                          </div>
                        </td>
                        <td className="py-3 px-4 font-mono tabular-nums text-xs text-slate-600 dark:text-slate-300">
                          {row.reference_range || 'Verify on report'}
                        </td>
                        <td className="py-3 px-4 text-xs text-slate-500 dark:text-slate-400">
                          {row.range_source}
                        </td>
                        <td className={`py-3 px-5 text-xs ${statusMeta.className}`}>
                          {statusMeta.text}
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="px-5 py-6 text-sm text-slate-600 dark:text-slate-400">
              No structured numeric laboratory rows were automatically matched. Review the plain-language explanation and raw extracted text below.
            </div>
          )}

          {/* Grounded Explanation */}
          <div className="p-5 border-t border-slate-200 dark:border-slate-800 bg-slate-50/60 dark:bg-slate-800/30 space-y-3">
            <div className="flex items-center gap-2 text-sm font-semibold text-slate-900 dark:text-slate-100">
              <CheckCircle2 className="w-4 h-4 text-teal-700 dark:text-teal-400" />
              <span>Educational Interpretation</span>
            </div>
            <div className="text-sm text-slate-700 dark:text-slate-300">
              <FormattedReportExplanation text={analysis.explanation} />
            </div>
            {analysis.citations && analysis.citations.length > 0 && (
              <div className="pt-2 text-xs text-slate-500 dark:text-slate-400 space-y-1">
                {analysis.citations.map((c, i) => (
                  <div key={`${c.source}-${i}`}>
                    {c.department} · {c.source} · {c.page_range} · {c.subsection}
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* Empty State */}
      {!isAnalyzing && !analysis && !error && (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-10 text-center space-y-2">
          <FileText className="w-8 h-8 text-slate-400 mx-auto" />
          <div className="text-sm font-medium text-slate-800 dark:text-slate-200">No medical report uploaded yet</div>
          <p className="text-xs text-slate-500 dark:text-slate-400 max-w-md mx-auto">
            Upload a blood test, lipid profile, kidney panel, HbA1c, or thyroid report to see structured low/normal/high comparisons and specialist guidance.
          </p>
        </div>
      )}
    </div>
  );
};
