import React, { useMemo, useState } from 'react';
import { ArrowRight, Search } from 'lucide-react';
import {
  FINALIZED_DEPARTMENTS,
  FINALIZED_MODULES,
  ModuleInfo,
} from '../data/clinicalCatalog';

interface KnowledgeDirectoryProps {
  onAskDepartment: (promptText: string) => void;
}

function getCoverageDisplay(coverage: ModuleInfo['coverage']): { label: string; className: string } {
  switch (coverage) {
    case 'full':
      return {
        label: 'Full PDF Coverage',
        className: 'text-emerald-700 dark:text-emerald-400 font-medium',
      };
    case 'class_level':
      return {
        label: 'Class-Level Medication Reference',
        className: 'text-amber-700 dark:text-amber-400 font-medium',
      };
    case 'partial_gap':
      return {
        label: 'Partial Coverage + Safety Guardrail',
        className: 'text-amber-700 dark:text-amber-400 font-medium',
      };
  }
}

export const KnowledgeDirectory: React.FC<KnowledgeDirectoryProps> = ({ onAskDepartment }) => {
  const [viewMode, setViewMode] = useState<'departments' | 'modules'>('departments');
  const [searchQuery, setSearchQuery] = useState('');

  const filteredDepartments = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return FINALIZED_DEPARTMENTS;
    return FINALIZED_DEPARTMENTS.filter(
      (dept) =>
        dept.name.toLowerCase().includes(q) ||
        dept.doctor.toLowerCase().includes(q) ||
        dept.focus.toLowerCase().includes(q) ||
        dept.pdf.toLowerCase().includes(q)
    );
  }, [searchQuery]);

  const filteredModules = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return FINALIZED_MODULES;
    return FINALIZED_MODULES.filter(
      (mod) =>
        mod.name.toLowerCase().includes(q) ||
        mod.description.toLowerCase().includes(q) ||
        (mod.note ?? '').toLowerCase().includes(q)
    );
  }, [searchQuery]);

  return (
    <div className="max-w-6xl mx-auto space-y-6">
      <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 flex flex-col md:flex-row md:items-center justify-between gap-4">
        <div>
          <h1 className="text-lg font-semibold text-slate-900 dark:text-slate-100">
            Clinical Scope: 15 Medical Departments & 20 Healthcare Modules
          </h1>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Each department PDF is indexed independently into Pinecone with transparent boundaries where specialist verification applies.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-3">
          <div className="inline-flex items-center gap-1 p-1 bg-slate-100 dark:bg-slate-800 rounded-lg">
            <button
              type="button"
              onClick={() => setViewMode('departments')}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 ${
                viewMode === 'departments'
                  ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-slate-100 shadow-sm'
                  : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              15 Medical Departments
            </button>
            <button
              type="button"
              onClick={() => setViewMode('modules')}
              className={`px-3 py-1.5 text-xs font-medium rounded-md transition-colors whitespace-nowrap shrink-0 ${
                viewMode === 'modules'
                  ? 'bg-white dark:bg-slate-700 text-slate-900 dark:text-slate-100 shadow-sm'
                  : 'text-slate-600 dark:text-slate-300 hover:text-slate-900 dark:hover:text-white'
              }`}
            >
              20 Healthcare Modules
            </button>
          </div>

          <div className="relative">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Filter specialties or modules..."
              className="pl-9 pr-3 py-2 rounded-lg border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-xs text-slate-900 dark:text-slate-100 w-60"
            />
          </div>
        </div>
      </div>

      {viewMode === 'departments' ? (
        <div className="grid grid-cols-1 md:grid-cols-2 xl:grid-cols-3 gap-4">
          {filteredDepartments.map((dept, index) => (
            <article
              key={dept.id}
              className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-5 flex flex-col justify-between gap-4"
            >
              <div className="space-y-2">
                <div className="text-xs text-slate-500 dark:text-slate-400 tabular-nums">
                  {String(index + 1).padStart(2, '0')} · {dept.doctor} · <span className="font-mono">{dept.pdf}</span>
                </div>
                <h2 className="text-base font-semibold text-slate-900 dark:text-slate-100">
                  {dept.name}
                </h2>
                <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                  {dept.focus}
                </p>
              </div>

              <div className="pt-3 border-t border-slate-100 dark:border-slate-800 flex justify-end">
                <button
                  type="button"
                  onClick={() =>
                    onAskDepartment(
                      `What are the warning signs, typical symptoms, and recommended doctor precautions for ${dept.name}?`
                    )
                  }
                  className="inline-flex items-center gap-1.5 text-xs font-medium text-teal-700 dark:text-teal-400 hover:underline whitespace-nowrap"
                >
                  <span>Ask in Chat</span>
                  <ArrowRight className="w-3.5 h-3.5" />
                </button>
              </div>
            </article>
          ))}
        </div>
      ) : (
        <div className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left border-collapse text-sm">
              <thead>
                <tr className="border-b border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/40 text-xs font-semibold text-slate-600 dark:text-slate-300">
                  <th className="py-3 px-5 w-12">#</th>
                  <th className="py-3 px-4">Healthcare Module</th>
                  <th className="py-3 px-4">Coverage & Guardrails</th>
                  <th className="py-3 px-5">Scope & Known Boundary Notes</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {filteredModules.map((mod, idx) => {
                  const cov = getCoverageDisplay(mod.coverage);
                  return (
                    <tr key={mod.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30 align-top">
                      <td className="py-3.5 px-5 font-mono tabular-nums text-xs text-slate-500">
                        {String(idx + 1).padStart(2, '0')}
                      </td>
                      <td className="py-3.5 px-4 font-medium text-slate-900 dark:text-slate-100 whitespace-nowrap">
                        {mod.name}
                      </td>
                      <td className={`py-3.5 px-4 text-xs whitespace-nowrap ${cov.className}`}>
                        {cov.label}
                      </td>
                      <td className="py-3.5 px-5 text-xs text-slate-600 dark:text-slate-400 space-y-1">
                        <div>{mod.description}</div>
                        {mod.note && (
                          <div className="text-amber-800 dark:text-amber-300 font-medium">
                            Boundary: {mod.note}
                          </div>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
};
