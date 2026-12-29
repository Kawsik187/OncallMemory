import React, { useCallback, useEffect, useState } from 'react';
import { Download, AlertTriangle, History } from 'lucide-react';
import type {
  ApprovalPackage,
  BundleSummary,
  DemoExample,
  EvidenceRecord,
  HealthStatus,
  InvestigationRecord,
  RunSummary,
  SignalInput,
  SourceMode,
  TraceEvent,
} from './types';
import {
  createInvestigation,
  fetchBundles,
  fetchDemoExamples,
  fetchEvidenceItem,
  fetchHealth,
  fetchInvestigation,
  fetchRecentRuns,
  fetchTraceEvents,
  getExportUrl,
} from './api';
import { Header } from './components/Header';
import { SignalInputPanel } from './components/SignalInputPanel';
import { CitationDrawer } from './components/CitationDrawer';
import { DependencyGraphView } from './components/DependencyGraphView';
import { ReviewPanel } from './components/ReviewPanel';
import {
  EvidenceTab,
  HypothesesTab,
  MemoryTab,
  OverviewTab,
  TimelineTab,
  TraceTab,
} from './components/InvestigationViews';

const EMPTY_SIGNAL: SignalInput = {
  alert_text: '',
  service: null,
  resource: null,
  metric: null,
  value: null,
  unit: null,
  threshold: null,
  event_time: null,
};

type ActiveTab =
  | 'overview'
  | 'timeline'
  | 'dependencies'
  | 'hypotheses'
  | 'evidence'
  | 'memory'
  | 'review'
  | 'trace';

export const App: React.FC = () => {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [backendError, setBackendError] = useState<string | null>(null);
  const [bundles, setBundles] = useState<BundleSummary[]>([]);
  const [demoExamples, setDemoExamples] = useState<DemoExample[]>([]);
  const [recentRuns, setRecentRuns] = useState<RunSummary[]>([]);

  // Starts EMPTY with no preset auto-selected
  const [level, setLevel] = useState<1 | 2>(1);
  const [sourceMode, setSourceMode] = useState<SourceMode>('replay');
  const [sourceSetId, setSourceSetId] = useState<string>('');
  const [signal, setSignal] = useState<SignalInput>(EMPTY_SIGNAL);
  const [useMemory, setUseMemory] = useState<boolean>(true);
  const [compareMemory, setCompareMemory] = useState<boolean>(false);

  const [isLoading, setIsLoading] = useState(false);
  const [requestError, setRequestError] = useState<string | null>(null);
  const [record, setRecord] = useState<InvestigationRecord | null>(null);
  const [traceEvents, setTraceEvents] = useState<TraceEvent[]>([]);
  const [activeTab, setActiveTab] = useState<ActiveTab>('overview');

  // Citation drawer state
  const [drawerEvidence, setDrawerEvidence] = useState<EvidenceRecord | null>(null);
  const [drawerLoading, setDrawerLoading] = useState(false);
  const [drawerError, setDrawerError] = useState<string | null>(null);

  useEffect(() => {
    const ctrl = new AbortController();
    let cancelled = false;

    fetchHealth(ctrl.signal)
      .then((h) => {
        if (!cancelled) {
          setHealth(h);
          setBackendError(null);
        }
      })
      .catch((err) => {
        if (!cancelled && !ctrl.signal.aborted) {
          setHealth(null);
          setBackendError(err instanceof Error ? err.message : 'Backend unavailable');
        }
      });

    Promise.all([
      fetchBundles(ctrl.signal),
      fetchDemoExamples(ctrl.signal),
      fetchRecentRuns(ctrl.signal),
    ])
      .then(([b, d, r]) => {
        if (!cancelled && !ctrl.signal.aborted) {
          setBundles(b);
          setDemoExamples(d);
          setRecentRuns(r);
        }
      })
      .catch(() => {
        // Non-fatal; surfaced via backendError if offline
      });

    return () => {
      cancelled = true;
      ctrl.abort();
    };
  }, []);

  const handleInvestigate = async () => {
    setIsLoading(true);
    setRequestError(null);
    try {
      const result = await createInvestigation({
        signal,
        level,
        source_mode: sourceMode,
        source_set_id: sourceMode === 'replay' ? sourceSetId.trim() : null,
        use_memory: useMemory,
        compare_memory: compareMemory,
      });
      setRecord(result);
      setActiveTab('overview');
      const [ev, runs] = await Promise.all([
        fetchTraceEvents(result.run_id),
        fetchRecentRuns(),
      ]);
      setTraceEvents(ev);
      setRecentRuns(runs);
    } catch (err) {
      setRequestError(err instanceof Error ? err.message : 'Investigation failed.');
    } finally {
      setIsLoading(false);
    }
  };

  const handleLoadRun = async (runId: string) => {
    setRequestError(null);
    try {
      const [rec, ev] = await Promise.all([
        fetchInvestigation(runId),
        fetchTraceEvents(runId),
      ]);
      setRecord(rec);
      setTraceEvents(ev);
      setActiveTab('overview');
    } catch (err) {
      setRequestError(err instanceof Error ? err.message : 'Failed to load run.');
    }
  };

  const handleInspectEvidence = useCallback(
    async (evidenceId: string) => {
      if (!record) return;
      setDrawerLoading(true);
      setDrawerError(null);
      setDrawerEvidence(null);
      try {
        const item = await fetchEvidenceItem(record.run_id, evidenceId);
        setDrawerEvidence(item);
      } catch (err) {
        setDrawerError(err instanceof Error ? err.message : 'Failed to load evidence record.');
      } finally {
        setDrawerLoading(false);
      }
    },
    [record]
  );

  const handlePackageUpdated = (updatedPkg: ApprovalPackage) => {
    setRecord((prev) =>
      prev
        ? {
            ...prev,
            state: updatedPkg.review.status,
            approval_package: updatedPkg,
          }
        : prev
    );
  };

  const handleSourceSetIdChange = (id: string) => {
    setSourceSetId(id);
    // Clear stale hidden advanced fields from a prior demo example when switching bundles
    setSignal((prev) => ({
      alert_text: prev.alert_text,
      service: null,
      resource: null,
      metric: null,
      value: null,
      unit: null,
      threshold: null,
      event_time: null,
    }));
  };

  const handleLoadDemoExample = (ex: DemoExample) => {
    setSourceMode(ex.source_mode);
    setSourceSetId(ex.source_set_id);
    setSignal({
      alert_text: ex.alert_text,
      service: ex.service ?? null,
      resource: ex.resource ?? null,
      metric: ex.metric ?? null,
      value: ex.value ?? null,
      unit: ex.unit ?? null,
      threshold: ex.threshold ?? null,
      event_time: null,
    });
  };

  const verdictColor =
    record?.detection?.verdict === 'INCIDENT'
      ? 'border-[rgba(229,72,77,0.4)] bg-[rgba(229,72,77,0.1)] text-[#f27478]'
      : record?.detection?.verdict === 'FALSE_ALARM'
        ? 'border-[rgba(76,195,138,0.4)] bg-[rgba(76,195,138,0.1)] text-[#4cc38a]'
        : 'border-[rgba(229,169,59,0.4)] bg-[rgba(229,169,59,0.1)] text-[#e5a93b]';

  const tabs: Array<{ id: ActiveTab; label: string; show: boolean }> = [
    { id: 'overview', label: 'Overview', show: true },
    { id: 'timeline', label: 'Timeline', show: true },
    { id: 'dependencies', label: 'Dependencies', show: true },
    { id: 'hypotheses', label: 'Hypotheses', show: true },
    { id: 'evidence', label: `Evidence (${record?.evidence_ledger.length ?? 0})`, show: true },
    { id: 'memory', label: `Memory (${record?.memory_leads.length ?? 0})`, show: true },
    { id: 'review', label: 'Review gate', show: Boolean(record?.approval_package) },
    { id: 'trace', label: `Trace (${traceEvents.length})`, show: true },
  ];

  return (
    <div className="min-h-screen bg-[#141415] text-[#ededed]">
      <Header
        health={health}
        level={level}
        onLevelChange={setLevel}
        sourceMode={sourceMode}
        onSourceModeChange={setSourceMode}
      />

      <main className="mx-auto max-w-7xl space-y-5 px-4 py-6 sm:px-6">
        {backendError && (
          <div
            role="alert"
            className="flex items-center gap-2 rounded-md border border-[rgba(229,72,77,0.35)] bg-[rgba(229,72,77,0.08)] px-4 py-2.5 text-[13px] text-[#e5484d]"
          >
            <AlertTriangle size={16} strokeWidth={1.5} aria-hidden="true" />
            Backend unreachable: {backendError}
          </div>
        )}

        <SignalInputPanel
          signal={signal}
          onSignalChange={setSignal}
          sourceMode={sourceMode}
          sourceSetId={sourceSetId}
          onSourceSetIdChange={handleSourceSetIdChange}
          useMemory={useMemory}
          onUseMemoryChange={setUseMemory}
          compareMemory={compareMemory}
          onCompareMemoryChange={setCompareMemory}
          bundles={bundles}
          demoExamples={demoExamples}
          onLoadDemoExample={handleLoadDemoExample}
          onSubmit={() => void handleInvestigate()}
          isLoading={isLoading}
          level={level}
        />

        {requestError && (
          <div
            role="alert"
            className="rounded-md border border-[rgba(229,72,77,0.35)] bg-[rgba(229,72,77,0.08)] px-4 py-3 text-[13px] text-[#e5484d]"
          >
            {requestError}
          </div>
        )}

        {isLoading && (
          <div
            role="status"
            className="rounded-md border border-[rgba(237,237,237,0.14)] bg-[#19191b] px-4 py-3 text-[13px] text-[#ededed]"
          >
            Running read-only investigation{sourceSetId ? ` on ${sourceSetId}` : ''}...
          </div>
        )}

        {record && record.detection && record.diagnosis && (
          <div className={`space-y-4 animate-fadeIn transition-opacity ${isLoading ? 'pointer-events-none opacity-40' : ''}`}>
            {/* Verdict-first summary in first viewport */}
            <section
              aria-label="Investigation verdict"
              className="rounded-lg border border-[rgba(237,237,237,0.12)] bg-[#19191b] p-5 space-y-3"
            >
              <div className="flex flex-wrap items-start justify-between gap-3">
                <div className="flex flex-wrap items-center gap-2">
                  <span className={`rounded border px-2.5 py-1 text-[12px] font-semibold ${verdictColor}`}>
                    {record.detection.verdict}
                  </span>
                  <span className="rounded border border-[rgba(237,237,237,0.12)] bg-[#232325] px-2.5 py-1 text-[12px] font-medium text-[#ededed]">
                    {record.detection.severity}
                  </span>
                  <span className="rounded border border-[rgba(237,237,237,0.08)] bg-[#141415] px-2.5 py-1 font-mono text-[12px] text-[#a1a1a6]">
                    {record.detection.domain}
                  </span>
                  {record.detection.recovered && (
                    <span className="rounded border border-[rgba(76,195,138,0.3)] bg-[rgba(76,195,138,0.08)] px-2 py-1 text-[12px] text-[#4cc38a]">
                      Recovered outage
                    </span>
                  )}
                  <span className="text-[12px] text-[#a1a1a6]">
                    State: <code className="text-[#ededed]">{record.state}</code>
                  </span>
                </div>

                <div className="flex flex-wrap items-center gap-1.5">
                  {(['json', 'md', 'html', 'zip'] as const).map((fmt) => (
                    <a
                      key={fmt}
                      href={getExportUrl(record.run_id, fmt)}
                      download
                      className="inline-flex items-center gap-1 rounded border border-[rgba(237,237,237,0.12)] bg-[#232325] px-2.5 py-1 text-[12px] text-[#ededed] hover:bg-[#2c2c30]"
                    >
                      <Download size={13} strokeWidth={1.5} aria-hidden="true" />
                      {fmt.toUpperCase()}
                    </a>
                  ))}
                </div>
              </div>

              <p className="text-[15px] font-medium text-[#ededed] leading-snug">
                {record.diagnosis.root_cause ?? record.detection.explanation}
              </p>

              <div className="flex flex-wrap gap-x-5 gap-y-1 text-[12px] text-[#a1a1a6] tabular-nums">
                <span>
                  Entity: <code className="text-[#ededed]">{record.diagnosis.where}</code>
                </span>
                <span>
                  Detection conf: <strong className="text-[#ededed]">{record.diagnosis.detection_confidence}</strong>
                </span>
                <span>
                  Cause conf: <strong className="text-[#ededed]">{record.diagnosis.cause_confidence}</strong>
                </span>
                <span>
                  Reads: <strong className="text-[#ededed]">{record.usage?.read_calls ?? 0}</strong>
                </span>
                <span>
                  Writes: <strong className="text-[#4cc38a]">{record.usage?.monitored_system_writes ?? 0}</strong>
                </span>
                <span>
                  Stop: <code className="text-[#ededed]">{record.stop_reason}</code>
                </span>
              </div>

              {record.prompt_injection_flags.length > 0 && (
                <div className="rounded border border-[rgba(229,169,59,0.35)] bg-[rgba(229,169,59,0.06)] px-3 py-2 text-[12px] text-[#e5a93b]">
                  Untrusted instruction-like text flagged and quarantined as data: {record.prompt_injection_flags.join('; ')}
                </div>
              )}

              {record.unavailable_sources.length > 0 && (
                <div className="text-[12px] text-[#e5a93b]">
                  Unavailable source(s): {record.unavailable_sources.join(', ')} (missing source never proves health)
                </div>
              )}
            </section>

            {/* Tabs */}
            <nav aria-label="Investigation views" className="flex flex-wrap gap-1 border-b border-[rgba(237,237,237,0.08)] pb-2">
              {tabs
                .filter((t) => t.show)
                .map((t) => (
                  <button
                    key={t.id}
                    type="button"
                    onClick={() => setActiveTab(t.id)}
                    aria-current={activeTab === t.id ? 'page' : undefined}
                    className={`rounded-md px-3 py-1.5 text-[13px] font-medium transition-colors ${
                      activeTab === t.id
                        ? 'bg-[#232325] text-[#ededed]'
                        : 'text-[#a1a1a6] hover:text-[#ededed]'
                    }`}
                  >
                    {t.label}
                  </button>
                ))}
            </nav>

            {activeTab === 'overview' && (
              <OverviewTab record={record} onInspectEvidence={(eid) => void handleInspectEvidence(eid)} />
            )}
            {activeTab === 'timeline' && (
              <TimelineTab record={record} onInspectEvidence={(eid) => void handleInspectEvidence(eid)} />
            )}
            {activeTab === 'dependencies' && record.dependencies && (
              <DependencyGraphView
                graph={record.dependencies}
                onInspectEvidence={(eid) => void handleInspectEvidence(eid)}
              />
            )}
            {activeTab === 'hypotheses' && (
              <HypothesesTab record={record} onInspectEvidence={(eid) => void handleInspectEvidence(eid)} />
            )}
            {activeTab === 'evidence' && (
              <EvidenceTab record={record} onInspectEvidence={(eid) => void handleInspectEvidence(eid)} />
            )}
            {activeTab === 'memory' && <MemoryTab record={record} />}
            {activeTab === 'review' && record.approval_package && (
              <ReviewPanel
                pkg={record.approval_package}
                onPackageUpdated={handlePackageUpdated}
                onInspectEvidence={(eid) => void handleInspectEvidence(eid)}
              />
            )}
            {activeTab === 'trace' && <TraceTab record={record} events={traceEvents} />}
          </div>
        )}

        {/* Persisted run history (demonstrates refresh/restart durability) */}
        {recentRuns.length > 0 && (
          <section aria-label="Recent persisted runs" className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4">
            <div className="mb-2.5 flex items-center gap-2 text-[13px] font-medium text-[#ededed]">
              <History size={15} strokeWidth={1.5} className="text-[#a1a1a6]" aria-hidden="true" />
              Persisted local runs (SQLite)
            </div>
            <div className="flex flex-wrap gap-2">
              {recentRuns.slice(0, 8).map((r) => (
                <button
                  key={r.run_id}
                  type="button"
                  onClick={() => void handleLoadRun(r.run_id)}
                  className={`rounded border px-2.5 py-1.5 text-left text-[12px] transition-colors ${
                    record?.run_id === r.run_id
                      ? 'border-[rgba(237,237,237,0.25)] bg-[#232325] text-[#ededed]'
                      : 'border-[rgba(237,237,237,0.08)] bg-[#141415] text-[#a1a1a6] hover:text-[#ededed]'
                  }`}
                >
                  <span className="font-mono text-[#ededed]">
                    {r.source_set_id ?? r.run_id.slice(0, 10)}
                  </span>{' '}
                  <span className="font-mono text-[#a1a1a6]">#{r.run_id.slice(-4)}</span>{' '}
                  · L{r.level} · {r.state}
                </button>
              ))}
            </div>
          </section>
        )}
      </main>

      <CitationDrawer
        evidence={drawerEvidence}
        loading={drawerLoading}
        error={drawerError}
        onClose={() => {
          setDrawerEvidence(null);
          setDrawerError(null);
        }}
      />
    </div>
  );
};

export default App;
