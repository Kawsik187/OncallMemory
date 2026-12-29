import React, { useState } from 'react';
import { ChevronDown, ChevronRight, Play, FlaskConical } from 'lucide-react';
import type { BundleSummary, DemoExample, SignalInput, SourceMode } from '../types';

interface SignalInputPanelProps {
  signal: SignalInput;
  onSignalChange: (sig: SignalInput) => void;
  sourceMode: SourceMode;
  sourceSetId: string;
  onSourceSetIdChange: (id: string) => void;
  useMemory: boolean;
  onUseMemoryChange: (v: boolean) => void;
  compareMemory: boolean;
  onCompareMemoryChange: (v: boolean) => void;
  bundles: BundleSummary[];
  demoExamples: DemoExample[];
  onLoadDemoExample: (ex: DemoExample) => void;
  onSubmit: () => void;
  isLoading: boolean;
  level: 1 | 2;
}

export const SignalInputPanel: React.FC<SignalInputPanelProps> = ({
  signal,
  onSignalChange,
  sourceMode,
  sourceSetId,
  onSourceSetIdChange,
  useMemory,
  onUseMemoryChange,
  compareMemory,
  onCompareMemoryChange,
  bundles,
  demoExamples,
  onLoadDemoExample,
  onSubmit,
  isLoading,
  level,
}) => {
  const [showAdvanced, setShowAdvanced] = useState(false);
  const [showDemos, setShowDemos] = useState(false);
  const [validationError, setValidationError] = useState<string | null>(null);

  const activeAdvancedSummary = [
    signal.service ? `service=${signal.service}` : null,
    signal.resource ? `resource=${signal.resource}` : null,
    signal.metric ? `metric=${signal.metric}` : null,
    signal.value !== null && signal.value !== undefined ? `value=${signal.value}` : null,
    signal.threshold !== null && signal.threshold !== undefined ? `threshold=${signal.threshold}` : null,
    signal.event_time ? `time=${signal.event_time}` : null,
  ].filter(Boolean) as string[];

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (!signal.alert_text.trim()) {
      setValidationError('Enter an alert signal before starting an investigation.');
      return;
    }
    if (sourceMode === 'replay' && !sourceSetId.trim()) {
      setValidationError('Select or enter a replay bundle ID in source settings.');
      return;
    }
    setValidationError(null);
    onSubmit();
  };

  return (
    <section
      aria-label="Signal intake"
      className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 sm:p-5"
    >
      <form onSubmit={handleSubmit} className="space-y-4">
        <div className="flex flex-col gap-1.5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <label
              htmlFor="alert-signal-input"
              className="text-[13px] font-medium text-[#ededed]"
            >
              Incoming alert signal
            </label>
            <button
              type="button"
              onClick={() => setShowDemos((v) => !v)}
              aria-expanded={showDemos}
              className="inline-flex items-center gap-1.5 text-[12px] text-[#a1a1a6] hover:text-[#ededed]"
            >
              <FlaskConical size={14} strokeWidth={1.5} aria-hidden="true" />
              Synthetic demo examples
              {showDemos ? (
                <ChevronDown size={14} strokeWidth={1.5} aria-hidden="true" />
              ) : (
                <ChevronRight size={14} strokeWidth={1.5} aria-hidden="true" />
              )}
            </button>
          </div>
          <textarea
            id="alert-signal-input"
            rows={2}
            value={signal.alert_text}
            onChange={(e) => {
              onSignalChange({ ...signal, alert_text: e.target.value });
              if (validationError) setValidationError(null);
            }}
            placeholder="Paste a single alert message or JSON signal (e.g. Regional shipment summary is late)"
            className="w-full rounded-md border border-[rgba(237,237,237,0.12)] bg-[#141415] px-3 py-2 text-[14px] text-[#ededed] placeholder-[#919197]"
          />
        </div>

        {showDemos && (
          <div className="rounded-md border border-[rgba(237,237,237,0.08)] bg-[#141415] p-3">
            <p className="mb-2 text-[12px] text-[#a1a1a6]">
              Separated synthetic inputs only (no root causes or labels included). Selecting an example fills the form without auto-running.
            </p>
            <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2 lg:grid-cols-3">
              {demoExamples.map((ex) => (
                <button
                  key={ex.id}
                  type="button"
                  onClick={() => {
                    onLoadDemoExample(ex);
                    setValidationError(null);
                    setShowDemos(false);
                  }}
                  className="rounded border border-[rgba(237,237,237,0.08)] bg-[#19191b] px-2.5 py-2 text-left text-[12px] text-[#ededed] transition-colors hover:bg-[#232325]"
                >
                  {ex.label}
                </button>
              ))}
            </div>
          </div>
        )}

        <div className="flex flex-wrap items-end gap-3">
          {sourceMode === 'replay' && (
            <div className="min-w-[220px] flex-1">
              <label
                htmlFor="bundle-select"
                className="mb-1 block text-[12px] text-[#a1a1a6]"
              >
                Replay evidence bundle
              </label>
              <select
                id="bundle-select"
                value={sourceSetId}
                onChange={(e) => {
                  onSourceSetIdChange(e.target.value);
                  if (validationError) setValidationError(null);
                }}
                className="w-full rounded-md border border-[rgba(237,237,237,0.12)] bg-[#141415] px-3 py-2 text-[13px] text-[#ededed]"
              >
                <option value="">Select a read-only bundle...</option>
                {bundles.map((b) => (
                  <option key={b.bundle_id} value={b.bundle_id}>
                    {b.bundle_id} — {b.description.slice(0, 56)}
                  </option>
                ))}
              </select>
            </div>
          )}

          {sourceMode === 'live_demo' && (
            <div className="flex-1 rounded-md border border-[rgba(229,169,59,0.28)] bg-[rgba(229,169,59,0.06)] px-3 py-2 text-[12px] text-[#e5a93b]">
              Reads synthetic loopback telemetry from <code className="text-[#ededed]">scripts/live_producer.py</code>. Replay data is never substituted.
            </div>
          )}

          {sourceMode === 'connected' && (
            <div className="flex-1 rounded-md border border-[rgba(237,237,237,0.12)] bg-[#141415] px-3 py-2 text-[12px] text-[#a1a1a6]">
              Uses authorized read-only GCP Cloud Logging (<code className="text-[#ededed]">entries.list</code>). Returns 503 if unconfigured.
            </div>
          )}

          <button
            type="button"
            onClick={() => setShowAdvanced((v) => !v)}
            aria-expanded={showAdvanced}
            className="inline-flex items-center gap-1 rounded-md border border-[rgba(237,237,237,0.12)] bg-[#232325] px-3 py-2 text-[13px] text-[#ededed] hover:bg-[#2c2c30]"
          >
            Advanced
            {showAdvanced ? (
              <ChevronDown size={15} strokeWidth={1.5} aria-hidden="true" />
            ) : (
              <ChevronRight size={15} strokeWidth={1.5} aria-hidden="true" />
            )}
          </button>

          <button
            type="submit"
            disabled={isLoading}
            className="inline-flex items-center gap-2 rounded-md bg-[#ededed] px-4 py-2 text-[13px] font-medium text-[#0f0f10] transition-colors hover:bg-white disabled:cursor-not-allowed disabled:opacity-60"
          >
            <Play size={15} strokeWidth={1.5} aria-hidden="true" />
            {isLoading ? 'Investigating...' : `Investigate (L${level})`}
          </button>
        </div>

        {showAdvanced && (
          <div className="grid grid-cols-1 gap-3 border-t border-[rgba(237,237,237,0.08)] pt-4 sm:grid-cols-2 lg:grid-cols-4">
            <div>
              <label htmlFor="sig-service" className="mb-1 block text-[12px] text-[#a1a1a6]">
                Service (optional)
              </label>
              <input
                id="sig-service"
                type="text"
                value={signal.service ?? ''}
                onChange={(e) => onSignalChange({ ...signal, service: e.target.value || null })}
                placeholder="Inferred if omitted"
                className="w-full rounded-md border border-[rgba(237,237,237,0.12)] bg-[#141415] px-2.5 py-1.5 text-[13px] text-[#ededed] placeholder-[#919197]"
              />
            </div>
            <div>
              <label htmlFor="sig-resource" className="mb-1 block text-[12px] text-[#a1a1a6]">
                Resource (optional)
              </label>
              <input
                id="sig-resource"
                type="text"
                value={signal.resource ?? ''}
                onChange={(e) => onSignalChange({ ...signal, resource: e.target.value || null })}
                placeholder="Table / job / queue"
                className="w-full rounded-md border border-[rgba(237,237,237,0.12)] bg-[#141415] px-2.5 py-1.5 text-[13px] text-[#ededed] placeholder-[#919197]"
              />
            </div>
            <div>
              <label htmlFor="sig-metric" className="mb-1 block text-[12px] text-[#a1a1a6]">
                Metric (optional)
              </label>
              <input
                id="sig-metric"
                type="text"
                value={signal.metric ?? ''}
                onChange={(e) => onSignalChange({ ...signal, metric: e.target.value || null })}
                placeholder="e.g. completion_delay_minutes"
                className="w-full rounded-md border border-[rgba(237,237,237,0.12)] bg-[#141415] px-2.5 py-1.5 text-[13px] text-[#ededed] placeholder-[#919197]"
              />
            </div>
            <div>
              <label htmlFor="sig-time" className="mb-1 block text-[12px] text-[#a1a1a6]">
                Event time ISO (optional)
              </label>
              <input
                id="sig-time"
                type="text"
                value={signal.event_time ?? ''}
                onChange={(e) => onSignalChange({ ...signal, event_time: e.target.value || null })}
                placeholder="2026-12-29T03:00:00Z"
                className="w-full rounded-md border border-[rgba(237,237,237,0.12)] bg-[#141415] px-2.5 py-1.5 font-mono text-[12px] text-[#ededed] placeholder-[#919197]"
              />
            </div>
            <div>
              <label htmlFor="sig-value" className="mb-1 block text-[12px] text-[#a1a1a6]">
                Observed value
              </label>
              <input
                id="sig-value"
                type="number"
                step="any"
                value={signal.value ?? ''}
                onChange={(e) =>
                  onSignalChange({
                    ...signal,
                    value: e.target.value === '' ? null : Number(e.target.value),
                  })
                }
                className="w-full rounded-md border border-[rgba(237,237,237,0.12)] bg-[#141415] px-2.5 py-1.5 font-mono text-[13px] text-[#ededed] tabular-nums"
              />
            </div>
            <div>
              <label htmlFor="sig-threshold" className="mb-1 block text-[12px] text-[#a1a1a6]">
                Threshold
              </label>
              <input
                id="sig-threshold"
                type="number"
                step="any"
                value={signal.threshold ?? ''}
                onChange={(e) =>
                  onSignalChange({
                    ...signal,
                    threshold: e.target.value === '' ? null : Number(e.target.value),
                  })
                }
                className="w-full rounded-md border border-[rgba(237,237,237,0.12)] bg-[#141415] px-2.5 py-1.5 font-mono text-[13px] text-[#ededed] tabular-nums"
              />
            </div>
            <label className="flex items-center gap-2 pt-5 text-[12px] text-[#ededed]">
              <input
                type="checkbox"
                checked={useMemory}
                onChange={(e) => onUseMemoryChange(e.target.checked)}
                className="h-4 w-4 rounded border-[rgba(237,237,237,0.2)] bg-[#141415]"
              />
              Recall historical leads (read-only)
            </label>
            <label className="flex items-center gap-2 pt-5 text-[12px] text-[#ededed]">
              <input
                type="checkbox"
                checked={compareMemory}
                onChange={(e) => onCompareMemoryChange(e.target.checked)}
                className="h-4 w-4 rounded border-[rgba(237,237,237,0.2)] bg-[#141415]"
              />
              Compare with/without memory
            </label>
          </div>
        )}

        {activeAdvancedSummary.length > 0 && !showAdvanced && (
          <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#a1a1a6]">
            <span>Active filters:</span>
            <code className="rounded bg-[#141415] px-1.5 py-0.5 text-[#ededed]">
              {activeAdvancedSummary.join(', ')}
            </code>
            <button
              type="button"
              onClick={() =>
                onSignalChange({
                  alert_text: signal.alert_text,
                  service: null,
                  resource: null,
                  metric: null,
                  value: null,
                  unit: null,
                  threshold: null,
                  event_time: null,
                })
              }
              className="text-[#ededed] underline hover:text-white"
            >
              Clear
            </button>
          </div>
        )}

        {validationError && (
          <p role="alert" className="text-[12px] text-[#e5484d]">
            {validationError}
          </p>
        )}
      </form>
    </section>
  );
};
