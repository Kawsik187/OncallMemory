import React, { useEffect, useRef } from 'react';
import { X, FileText } from 'lucide-react';
import type { EvidenceRecord } from '../types';

interface CitationDrawerProps {
  evidence: EvidenceRecord | null;
  loading: boolean;
  error: string | null;
  onClose: () => void;
}

export const CitationDrawer: React.FC<CitationDrawerProps> = ({
  evidence,
  loading,
  error,
  onClose,
}) => {
  const closeRef = useRef<HTMLButtonElement | null>(null);

  useEffect(() => {
    if (!evidence && !loading && !error) return;
    closeRef.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [evidence, loading, error, onClose]);

  if (!evidence && !loading && !error) return null;

  return (
    <div
      className="fixed inset-0 z-50 flex justify-end bg-black/60"
      onClick={onClose}
      role="dialog"
      aria-modal="true"
      aria-label="Evidence citation inspector"
    >
      <div
        className="flex h-full w-full max-w-xl flex-col border-l border-[rgba(237,237,237,0.12)] bg-[#141415] shadow-2xl"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="flex items-center justify-between border-b border-[rgba(237,237,237,0.08)] px-5 py-4">
          <div className="flex items-center gap-2">
            <FileText size={16} strokeWidth={1.5} className="text-[#a1a1a6]" aria-hidden="true" />
            <h2 className="text-[15px] font-semibold text-[#ededed]">
              Citation inspector
            </h2>
          </div>
          <button
            ref={closeRef}
            type="button"
            onClick={onClose}
            aria-label="Close citation drawer"
            className="rounded p-1 text-[#a1a1a6] hover:bg-[#232325] hover:text-[#ededed]"
          >
            <X size={16} strokeWidth={1.5} />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          {loading && <p className="text-[13px] text-[#a1a1a6]">Loading sanitized record...</p>}
          {error && (
            <p role="alert" className="text-[13px] text-[#e5484d]">
              {error}
            </p>
          )}
          {evidence && !loading && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-2">
                <code className="rounded bg-[#232325] px-2 py-0.5 font-mono text-[12px] text-[#ededed]">
                  {evidence.evidence_id}
                </code>
                <span className="rounded border border-[rgba(237,237,237,0.12)] bg-[#19191b] px-2 py-0.5 text-[11px] text-[#a1a1a6]">
                  {evidence.provenance}
                </span>
                <span className="rounded border border-[rgba(237,237,237,0.12)] bg-[#19191b] px-2 py-0.5 text-[11px] text-[#a1a1a6]">
                  {evidence.source_type}
                </span>
                {evidence.is_duplicate_of && (
                  <span className="rounded border border-[rgba(229,169,59,0.3)] bg-[rgba(229,169,59,0.08)] px-2 py-0.5 text-[11px] text-[#e5a93b]">
                    Duplicate of {evidence.is_duplicate_of}
                  </span>
                )}
              </div>

              <dl className="grid grid-cols-1 gap-2 rounded-md border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-3 text-[12px] sm:grid-cols-2">
                <div>
                  <dt className="text-[#a1a1a6]">Entity</dt>
                  <dd className="font-mono text-[#ededed]">{evidence.entity}</dd>
                </div>
                <div>
                  <dt className="text-[#a1a1a6]">Event time (UTC)</dt>
                  <dd className="font-mono text-[#ededed] tabular-nums">
                    {evidence.event_time ?? 'Not present'}
                  </dd>
                </div>
                <div className="sm:col-span-2">
                  <dt className="text-[#a1a1a6]">Locator &amp; range</dt>
                  <dd className="font-mono text-[#ededed] break-all">
                    {evidence.locator}#{evidence.record_range}
                  </dd>
                </div>
                {evidence.measured_value !== null && (
                  <div>
                    <dt className="text-[#a1a1a6]">Measured value</dt>
                    <dd className="font-mono text-[#ededed] tabular-nums">
                      {evidence.measured_value} {evidence.unit ?? ''}
                    </dd>
                  </div>
                )}
                <div>
                  <dt className="text-[#a1a1a6]">Content digest (SHA-256)</dt>
                  <dd className="font-mono text-[#a1a1a6] truncate" title={evidence.digest}>
                    {evidence.digest.slice(0, 24)}...
                  </dd>
                </div>
              </dl>

              <div>
                <h3 className="mb-1.5 text-[12px] font-medium text-[#a1a1a6]">
                  Sanitized excerpt
                </h3>
                <pre className="whitespace-pre-wrap break-words rounded-md border border-[rgba(237,237,237,0.12)] bg-[#0f0f10] p-3 font-mono text-[12px] text-[#ededed]">
                  {evidence.excerpt}
                </pre>
              </div>

              {Object.keys(evidence.attributes || {}).length > 0 && (
                <div>
                  <h3 className="mb-1.5 text-[12px] font-medium text-[#a1a1a6]">
                    Structured fields
                  </h3>
                  <div className="rounded-md border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-3">
                    <dl className="space-y-1.5 text-[12px]">
                      {Object.entries(evidence.attributes).map(([k, v]) => (
                        <div key={k} className="flex flex-wrap gap-x-2 border-b border-[rgba(237,237,237,0.06)] pb-1 last:border-b-0 last:pb-0">
                          <dt className="font-mono text-[#a1a1a6]">{k}:</dt>
                          <dd className="font-mono text-[#ededed] break-all">
                            {typeof v === 'string' ? v : JSON.stringify(v)}
                          </dd>
                        </div>
                      ))}
                    </dl>
                  </div>
                </div>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
