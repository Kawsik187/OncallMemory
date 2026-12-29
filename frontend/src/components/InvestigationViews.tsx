import React, { useState } from 'react';
import { AlertTriangle, CheckCircle2 } from 'lucide-react';
import type { InvestigationRecord, TraceEvent } from '../types';

interface ViewProps {
  record: InvestigationRecord;
  onInspectEvidence: (eid: string) => void;
}

export const OverviewTab: React.FC<ViewProps> = ({ record, onInspectEvidence }) => {
  const diag = record.diagnosis;
  if (!diag) return null;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 space-y-2.5">
          <h3 className="text-[13px] font-medium text-[#ededed]">What changed?</h3>
          {diag.what_changed.length === 0 ? (
            <p className="text-[12px] text-[#a1a1a6]">No healthy-to-failing delta captured.</p>
          ) : (
            <div className="space-y-2 text-[12px]">
              {diag.what_changed.map((w, i) => (
                <div key={i} className="rounded border border-[rgba(237,237,237,0.06)] bg-[#141415] p-2.5 space-y-1">
                  <div className="font-medium text-[#ededed]">{w.dimension}</div>
                  <div className="text-[#a1a1a6]">Last healthy: {w.last_healthy}</div>
                  <div className="text-[#ededed]">First failing: {w.first_failing}</div>
                  <div className="flex flex-wrap gap-1.5 pt-1">
                    {w.evidence_ids.map((eid) => (
                      <button
                        key={eid}
                        type="button"
                        onClick={() => onInspectEvidence(eid)}
                        className="rounded bg-[#232325] px-1.5 py-0.5 font-mono text-[11px] text-[#ededed] hover:bg-[#2c2c30]"
                      >
                        {eid}
                      </button>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 space-y-2.5">
          <h3 className="text-[13px] font-medium text-[#ededed]">What would change this conclusion?</h3>
          <ul className="list-disc space-y-1.5 pl-4 text-[12px] text-[#ededed]">
            {diag.what_would_change_conclusion.map((item, i) => (
              <li key={i}>{item}</li>
            ))}
          </ul>
          {diag.missing_evidence.length > 0 && (
            <div className="border-t border-[rgba(237,237,237,0.08)] pt-2">
              <h4 className="mb-1 text-[12px] text-[#a1a1a6]">Missing evidence / gaps</h4>
              <ul className="list-disc space-y-1 pl-4 text-[12px] text-[#e5a93b]">
                {diag.missing_evidence.map((m, i) => (
                  <li key={i}>{m}</li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </div>

      {diag.causal_chain.length > 0 && (
        <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4">
          <h3 className="mb-2 text-[13px] font-medium text-[#ededed]">Causal chain</h3>
          <ol className="space-y-1.5 text-[12px] text-[#ededed]">
            {diag.causal_chain.map((step, i) => (
              <li key={i} className="flex gap-2">
                <span className="font-mono text-[#a1a1a6] tabular-nums">{i + 1}.</span>
                <span>{step}</span>
              </li>
            ))}
          </ol>
        </div>
      )}

      <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 space-y-2">
        <h3 className="text-[13px] font-medium text-[#ededed]">
          Validated claims (select any evidence ID to inspect exact record)
        </h3>
        <div className="space-y-2">
          {diag.claims.map((c) => (
            <div key={c.claim_id} className="rounded border border-[rgba(237,237,237,0.06)] bg-[#141415] p-3 text-[12px]">
              <div className="flex flex-wrap items-center gap-2">
                <span className="rounded bg-[#232325] px-1.5 py-0.5 font-mono text-[11px] text-[#a1a1a6]">
                  {c.kind}
                </span>
                {c.validated ? (
                  <span className="inline-flex items-center gap-1 text-[#4cc38a]">
                    <CheckCircle2 size={13} strokeWidth={1.5} aria-hidden="true" />
                    Validated
                  </span>
                ) : (
                  <span className="inline-flex items-center gap-1 text-[#e5a93b]">
                    <AlertTriangle size={13} strokeWidth={1.5} aria-hidden="true" />
                    {c.validation_note || 'Unverified hypothesis'}
                  </span>
                )}
              </div>
              <p className="mt-1 text-[#ededed]">{c.text}</p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {c.support_ids.map((eid) => (
                  <button
                    key={eid}
                    type="button"
                    onClick={() => onInspectEvidence(eid)}
                    className="rounded border border-[rgba(76,195,138,0.3)] bg-[rgba(76,195,138,0.08)] px-1.5 py-0.5 font-mono text-[11px] text-[#4cc38a] hover:bg-[rgba(76,195,138,0.16)]"
                  >
                    {eid}
                  </button>
                ))}
                {c.counter_ids.map((eid) => (
                  <button
                    key={eid}
                    type="button"
                    onClick={() => onInspectEvidence(eid)}
                    className="rounded border border-[rgba(229,72,77,0.3)] bg-[rgba(229,72,77,0.08)] px-1.5 py-0.5 font-mono text-[11px] text-[#f27478] hover:bg-[rgba(229,72,77,0.16)]"
                  >
                    counter:{eid}
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
};

export const TimelineTab: React.FC<ViewProps> = ({ record, onInspectEvidence }) => (
  <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4">
    <ol className="space-y-2">
      {record.timeline.map((t) => {
        const isFirst = t.kind === 'first_failure';
        const isChange = t.kind === 'change';
        const borderClass = isFirst
          ? 'border-[rgba(229,72,77,0.4)] bg-[rgba(229,72,77,0.06)]'
          : isChange
            ? 'border-[rgba(229,169,59,0.3)] bg-[rgba(229,169,59,0.05)]'
            : 'border-[rgba(237,237,237,0.06)] bg-[#141415]';
        return (
          <li key={t.event_id} className={`rounded border p-3 text-[12px] ${borderClass}`}>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-mono text-[#ededed] tabular-nums">
                {t.event_time_utc ?? 'time unknown'}
              </span>
              <span className="rounded bg-[#232325] px-1.5 py-0.5 text-[11px] text-[#ededed]">
                {t.kind}
              </span>
              <span className="text-[11px] text-[#a1a1a6]">{t.ordering_basis}</span>
              <code className="text-[#ededed]">{t.entity}</code>
            </div>
            <p className="mt-1 text-[#a1a1a6] break-words">{t.summary}</p>
            {t.evidence_ids.length > 0 && (
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {t.evidence_ids.map((eid) => (
                  <button
                    key={eid}
                    type="button"
                    onClick={() => onInspectEvidence(eid)}
                    className="rounded bg-[#232325] px-1.5 py-0.5 font-mono text-[11px] text-[#ededed] hover:bg-[#2c2c30]"
                  >
                    {eid}
                  </button>
                ))}
              </div>
            )}
          </li>
        );
      })}
    </ol>
  </div>
);

export const HypothesesTab: React.FC<ViewProps> = ({ record, onInspectEvidence }) => {
  const alts = record.diagnosis?.alternatives ?? [];
  return (
    <div className="space-y-3">
      {alts.map((h) => (
        <div
          key={h.hypothesis_id}
          className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 text-[12px] space-y-2"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <code className="text-[#a1a1a6]">{h.hypothesis_id}</code>
              <span className="font-medium text-[#ededed]">{h.domain}</span>
              <span
                className={`rounded px-2 py-0.5 text-[11px] ${
                  h.status === 'leading'
                    ? 'bg-[rgba(76,195,138,0.12)] text-[#4cc38a]'
                    : h.status === 'disproved'
                      ? 'bg-[rgba(229,72,77,0.12)] text-[#f27478]'
                      : 'bg-[#232325] text-[#a1a1a6]'
                }`}
              >
                {h.status}
              </span>
            </div>
            <span className="font-mono text-[#a1a1a6] tabular-nums">score {h.score.toFixed(2)}</span>
          </div>
          <p className="text-[13px] text-[#ededed]">{h.statement}</p>
          <p className="text-[#a1a1a6]">{h.rationale}</p>
          <div className="flex flex-wrap gap-1.5">
            {h.support_ids.map((eid) => (
              <button
                key={eid}
                type="button"
                onClick={() => onInspectEvidence(eid)}
                className="rounded bg-[rgba(76,195,138,0.08)] px-1.5 py-0.5 font-mono text-[11px] text-[#4cc38a]"
              >
                +{eid}
              </button>
            ))}
            {h.counter_ids.map((eid) => (
              <button
                key={eid}
                type="button"
                onClick={() => onInspectEvidence(eid)}
                className="rounded bg-[rgba(229,72,77,0.08)] px-1.5 py-0.5 font-mono text-[11px] text-[#f27478]"
              >
                -{eid}
              </button>
            ))}
          </div>
        </div>
      ))}
    </div>
  );
};

export const EvidenceTab: React.FC<ViewProps> = ({ record, onInspectEvidence }) => {
  const [filter, setFilter] = useState<'all' | 'raw' | 'history' | 'derived'>('all');
  const rows = record.evidence_ledger.filter((r) => filter === 'all' || r.provenance === filter);
  return (
    <div className="space-y-3">
      <div className="flex flex-wrap gap-1.5">
        {(['all', 'raw', 'history', 'derived'] as const).map((f) => (
          <button
            key={f}
            type="button"
            onClick={() => setFilter(f)}
            className={`rounded border px-2.5 py-1 text-[12px] ${
              filter === f
                ? 'border-[rgba(237,237,237,0.2)] bg-[#232325] text-[#ededed]'
                : 'border-[rgba(237,237,237,0.08)] bg-[#19191b] text-[#a1a1a6]'
            }`}
          >
            {f}
          </button>
        ))}
      </div>
      <div className="overflow-x-auto rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b]">
        <table className="w-full min-w-[680px] text-left text-[12px]">
          <thead className="border-b border-[rgba(237,237,237,0.08)] bg-[#141415] text-[#a1a1a6]">
            <tr>
              <th className="px-3 py-2 font-medium">ID</th>
              <th className="px-3 py-2 font-medium">Provenance</th>
              <th className="px-3 py-2 font-medium">Source</th>
              <th className="px-3 py-2 font-medium">Entity</th>
              <th className="px-3 py-2 font-medium">Event time</th>
              <th className="px-3 py-2 font-medium">Excerpt</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr
                key={r.evidence_id}
                className="border-b border-[rgba(237,237,237,0.05)] hover:bg-[#232325]/60"
              >
                <td className="px-3 py-2 align-top">
                  <button
                    type="button"
                    onClick={() => onInspectEvidence(r.evidence_id)}
                    className="rounded bg-[#232325] px-1.5 py-0.5 font-mono text-[11px] text-[#ededed] hover:bg-[#2c2c30]"
                  >
                    {r.evidence_id}
                  </button>
                </td>
                <td className="px-3 py-2 align-top text-[#a1a1a6]">
                  {r.provenance}
                  {r.is_duplicate_of && (
                    <div className="text-[11px] text-[#e5a93b]">dup:{r.is_duplicate_of}</div>
                  )}
                </td>
                <td className="px-3 py-2 align-top font-mono text-[#a1a1a6]">{r.source_type}</td>
                <td className="px-3 py-2 align-top font-mono text-[#ededed]">{r.entity}</td>
                <td className="px-3 py-2 align-top font-mono text-[#a1a1a6] tabular-nums">
                  {r.event_time ?? '—'}
                </td>
                <td className="px-3 py-2 align-top text-[#a1a1a6] break-words">
                  {r.excerpt.slice(0, 180)}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
};

export const MemoryTab: React.FC<{ record: InvestigationRecord }> = ({ record }) => (
  <div className="space-y-4">
    <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 text-[12px] text-[#a1a1a6]">
      Historical memory is recall-only and strictly <strong className="text-[#ededed]">excluded from current-evidence counts</strong>. Verified current observations always take precedence on conflict.
    </div>
    {record.memory_comparison && (
      <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 text-[12px] space-y-1.5">
        <h3 className="text-[13px] font-medium text-[#ededed]">Memory comparison</h3>
        <p className="text-[#ededed]">{record.memory_comparison.delta_note}</p>
        <p className="font-mono text-[#a1a1a6] tabular-nums">
          Extra read calls: {record.memory_comparison.extra_read_calls} · Extra elapsed: {record.memory_comparison.extra_elapsed_ms} ms
        </p>
      </div>
    )}
    {record.memory_leads.length === 0 ? (
      <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 text-[13px] text-[#a1a1a6]">
        No historical memory leads retrieved for this run.
      </div>
    ) : (
      <div className="space-y-2">
        {record.memory_leads.map((m) => (
          <div
            key={m.memory_id}
            className={`rounded-lg border p-4 text-[12px] space-y-1 ${
              m.conflicts_with_current
                ? 'border-[rgba(229,169,59,0.4)] bg-[rgba(229,169,59,0.06)]'
                : 'border-[rgba(237,237,237,0.08)] bg-[#19191b]'
            }`}
          >
            <div className="flex flex-wrap items-center gap-2">
              <code className="text-[#ededed]">{m.memory_id}</code>
              <span className="text-[#a1a1a6]">{m.included ? 'Included as lead' : 'Discounted'}</span>
              {m.conflicts_with_current && (
                <span className="rounded bg-[rgba(229,169,59,0.16)] px-1.5 py-0.5 text-[11px] font-medium text-[#e5a93b]">
                  Conflict with current evidence
                </span>
              )}
            </div>
            <p className="text-[#ededed]">{m.text}</p>
            <p className="text-[#a1a1a6]">{m.decision_reason}</p>
          </div>
        ))}
      </div>
    )}
  </div>
);

export const TraceTab: React.FC<{
  record: InvestigationRecord;
  events: TraceEvent[];
}> = ({ record, events }) => (
  <div className="space-y-4">
    {record.usage && (
      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-6">
        {[
          { label: 'Iterations', value: String(record.usage.iterations) },
          { label: 'Read calls', value: String(record.usage.read_calls) },
          { label: 'Model calls', value: String(record.usage.model_calls) },
          { label: 'Tokens', value: record.usage.total_tokens === null ? 'n/a' : String(record.usage.total_tokens) },
          { label: 'Latency', value: `${record.usage.elapsed_ms} ms` },
          { label: 'System writes', value: String(record.usage.monitored_system_writes) },
        ].map((stat) => (
          <div key={stat.label} className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-3">
            <div className="text-[11px] text-[#a1a1a6]">{stat.label}</div>
            <div className="mt-0.5 font-mono text-[15px] font-semibold text-[#ededed] tabular-nums">
              {stat.value}
            </div>
          </div>
        ))}
      </div>
    )}
    <div className="space-y-2">
      {events.length === 0 ? (
        <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 text-[13px] text-[#a1a1a6]">
          No trace events recorded yet.
        </div>
      ) : (
        events.map((ev) => (
          <div key={ev.seq} className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-3 text-[12px]">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-[#a1a1a6] tabular-nums">#{ev.seq}</span>
                <span className="rounded bg-[#232325] px-1.5 py-0.5 font-mono text-[11px] text-[#ededed]">
                  {ev.stage}
                </span>
                {ev.selected_tool && (
                  <code className="text-[#4cc38a]">{ev.selected_tool}</code>
                )}
              </div>
              <span className="font-mono text-[#a1a1a6] tabular-nums">{ev.elapsed_ms} ms</span>
            </div>
            <p className="mt-1 text-[#ededed]">{ev.result_summary}</p>
            <p className="mt-0.5 text-[#a1a1a6]">{ev.rationale}</p>
          </div>
        ))
      )}
    </div>
  </div>
);
