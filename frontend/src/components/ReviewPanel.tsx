import React, { useState } from 'react';
import { ShieldAlert, CheckCircle2, XCircle, RotateCcw } from 'lucide-react';
import type { ApprovalPackage } from '../types';
import { createPackageRevision, submitReviewDecision } from '../api';

interface ReviewPanelProps {
  pkg: ApprovalPackage;
  onPackageUpdated: (pkg: ApprovalPackage) => void;
  onInspectEvidence: (eid: string) => void;
}

export const ReviewPanel: React.FC<ReviewPanelProps> = ({
  pkg,
  onPackageUpdated,
  onInspectEvidence,
}) => {
  const [token, setToken] = useState('');
  const [comment, setComment] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<string | null>(null);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const canDecide = pkg.review.status === 'AWAITING_HUMAN_APPROVAL';
  const canRevise = pkg.review.status === 'CHANGES_REQUESTED';

  const handleDecision = async (decision: 'APPROVE' | 'REJECT' | 'SEND_BACK') => {
    setErrorMessage(null);
    setStatusMessage(null);
    if (!token.trim()) {
      setErrorMessage('Enter a configured reviewer Bearer token to record a human decision.');
      return;
    }
    if ((decision === 'REJECT' || decision === 'SEND_BACK') && comment.trim().length < 5) {
      setErrorMessage(`A reason (at least 5 characters) is required for ${decision}.`);
      return;
    }
    setSubmitting(true);
    try {
      const res = await submitReviewDecision(
        pkg.identity.package_id,
        {
          revision: pkg.identity.revision,
          package_digest: pkg.identity.package_digest,
          decision,
          comment: comment.trim(),
        },
        token
      );
      onPackageUpdated(res.package);
      setStatusMessage(`${res.message} (external writes: ${res.external_writes})`);
      setComment('');
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Failed to record decision.');
    } finally {
      setSubmitting(false);
    }
  };

  const handleNewRevision = async () => {
    setErrorMessage(null);
    setStatusMessage(null);
    if (!token.trim()) {
      setErrorMessage('Enter a configured reviewer Bearer token to create a new revision.');
      return;
    }
    setSubmitting(true);
    try {
      const updated = await createPackageRevision(pkg.identity.package_id, comment.trim(), token);
      onPackageUpdated(updated);
      setStatusMessage(`Created revision ${updated.identity.revision} preserving prior snapshot.`);
      setComment('');
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Failed to create revision.');
    } finally {
      setSubmitting(false);
    }
  };

  const p = pkg.proposal;

  return (
    <div className="space-y-4">
      <div className="rounded-lg border border-[rgba(237,237,237,0.12)] bg-[#19191b] p-4">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h3 className="text-[15px] font-semibold text-[#ededed]">
              Approval package — human review gate
            </h3>
            <p className="font-mono text-[12px] text-[#a1a1a6] tabular-nums">
              {pkg.identity.package_id} · rev {pkg.identity.revision} · digest{' '}
              <span title={pkg.identity.package_digest}>{pkg.identity.package_digest.slice(0, 16)}...</span>
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-2 text-[12px]">
            <span className="rounded border border-[rgba(237,237,237,0.12)] bg-[#232325] px-2.5 py-1 text-[#ededed]">
              {pkg.review.status}
            </span>
            <span className="rounded border border-[rgba(76,195,138,0.28)] bg-[rgba(76,195,138,0.08)] px-2.5 py-1 text-[#4cc38a]">
              advisory_only: true
            </span>
            <span className="rounded border border-[rgba(237,237,237,0.12)] bg-[#141415] px-2.5 py-1 text-[#a1a1a6]">
              execution_enabled: false
            </span>
          </div>
        </div>
      </div>

      {p.proposal_kind === 'no_action' && (
        <div className="rounded-lg border border-[rgba(76,195,138,0.28)] bg-[rgba(76,195,138,0.06)] p-4 text-[13px] text-[#ededed]">
          Verified false alarm — no-action advisory report exported. Approval controls are disabled.
        </div>
      )}

      {p.proposal_kind === 'needs_evidence' && (
        <div className="rounded-lg border border-[rgba(229,169,59,0.35)] bg-[rgba(229,169,59,0.06)] p-4">
          <div className="flex items-center gap-2 text-[13px] font-medium text-[#e5a93b]">
            <ShieldAlert size={16} strokeWidth={1.5} aria-hidden="true" />
            Needs evidence — approval disabled
          </div>
          <p className="mt-1 text-[13px] text-[#a1a1a6]">
            {p.why_addresses_mechanism}
          </p>
          {p.unresolved_questions.length > 0 && (
            <ul className="mt-2 list-disc space-y-1 pl-5 text-[12px] text-[#ededed]">
              {p.unresolved_questions.map((req, i) => (
                <li key={i}>{req}</li>
              ))}
            </ul>
          )}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-2">
        <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 space-y-3">
          <h4 className="text-[13px] font-medium text-[#ededed]">Advisory proposal (plain language)</h4>
          <p className="text-[13px] text-[#ededed]">
            {p.recommended_intervention ?? 'No intervention proposed.'}
          </p>
          <p className="text-[12px] text-[#a1a1a6]">{p.why_addresses_mechanism}</p>
          <dl className="grid grid-cols-2 gap-2 border-t border-[rgba(237,237,237,0.08)] pt-3 text-[12px]">
            <div>
              <dt className="text-[#a1a1a6]">Reviewer role</dt>
              <dd className="text-[#ededed]">{p.reviewer_role}</dd>
            </div>
            <div>
              <dt className="text-[#a1a1a6]">Reversibility</dt>
              <dd className="text-[#ededed]">{p.reversibility}</dd>
            </div>
            <div className="col-span-2">
              <dt className="text-[#a1a1a6]">Anticipated downtime</dt>
              <dd className="text-[#ededed]">{p.anticipated_downtime}</dd>
            </div>
          </dl>
          {p.factual_premise_ids.length > 0 && (
            <div className="flex flex-wrap gap-1.5">
              {p.factual_premise_ids.map((eid) => (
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
        </div>

        <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 space-y-3">
          <h4 className="text-[13px] font-medium text-[#ededed]">Risks and mitigations</h4>
          {p.risks.length === 0 ? (
            <p className="text-[12px] text-[#a1a1a6]">No intervention risks apply.</p>
          ) : (
            <ul className="space-y-2 text-[12px]">
              {p.risks.map((r, i) => (
                <li key={i} className="rounded border border-[rgba(237,237,237,0.06)] bg-[#141415] p-2.5">
                  <div className="font-medium text-[#ededed]">{r.risk}</div>
                  <div className="mt-0.5 text-[#a1a1a6]">
                    Likelihood: {r.likelihood} · Consequence: {r.consequence} — {r.mitigation}
                  </div>
                </li>
              ))}
            </ul>
          )}
          {p.alternatives.length > 0 && (
            <div className="border-t border-[rgba(237,237,237,0.08)] pt-2">
              <h5 className="mb-1 text-[12px] text-[#a1a1a6]">Alternatives (including deferral)</h5>
              <ul className="list-disc space-y-1 pl-4 text-[12px] text-[#ededed]">
                {p.alternatives.map((a, i) => (
                  <li key={i}>{a}</li>
                ))}
              </ul>
            </div>
          )}
        </div>

        <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 space-y-2">
          <h4 className="text-[13px] font-medium text-[#ededed]">
            Validation plan (proposed thresholds — not yet executed)
          </h4>
          {p.validation_plan.length === 0 ? (
            <p className="text-[12px] text-[#a1a1a6]">No validation checks required.</p>
          ) : (
            <div className="space-y-2 text-[12px]">
              {p.validation_plan.map((v, i) => (
                <div key={i} className="rounded border border-[rgba(237,237,237,0.06)] bg-[#141415] p-2.5">
                  <div className="font-medium text-[#ededed]">{v.metric_or_check}</div>
                  <div className="text-[#a1a1a6]">
                    Baseline: {v.baseline} → Target: {v.target} ({v.observation_window}) · Fail if {v.failure_threshold}
                  </div>
                  <div className="text-[#a1a1a6]">Owner: {v.owner}</div>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4 space-y-2">
          <h4 className="text-[13px] font-medium text-[#ededed]">
            Rollback plan (not yet executed)
          </h4>
          <p className="text-[12px] text-[#a1a1a6]">
            Reversible: <strong className="text-[#ededed]">{p.rollback_plan.reversible}</strong> ·
            Prior known-good: <code className="text-[#ededed]">{p.rollback_plan.previous_known_good_reference ?? 'unknown'}</code>
          </p>
          <ol className="list-decimal space-y-1 pl-4 text-[12px] text-[#ededed]">
            {p.rollback_plan.restoration_sequence.map((s, i) => (
              <li key={i}>{s}</li>
            ))}
          </ol>
          <p className="text-[12px] text-[#a1a1a6]">
            Reconciliation: {p.rollback_plan.data_reconciliation}
          </p>
        </div>
      </div>

      <div className="rounded-lg border border-[rgba(237,237,237,0.12)] bg-[#19191b] p-4 space-y-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <h4 className="text-[13px] font-medium text-[#ededed]">
            Authenticated human reviewer decision
          </h4>
          <span className="text-[12px] text-[#a1a1a6]">
            Records local audit event only — zero external writes
          </span>
        </div>

        {(canDecide || canRevise) && (
          <div className="space-y-3">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label htmlFor="reviewer-token" className="mb-1 block text-[12px] text-[#a1a1a6]">
                  Reviewer Bearer token
                </label>
                <input
                  id="reviewer-token"
                  type="password"
                  autoComplete="off"
                  value={token}
                  onChange={(e) => setToken(e.target.value)}
                  placeholder="Configured DEMO_REVIEWER_TOKEN"
                  className="w-full rounded-md border border-[rgba(237,237,237,0.12)] bg-[#141415] px-3 py-1.5 text-[13px] text-[#ededed] placeholder-[#919197]"
                />
              </div>
              <div>
                <label htmlFor="reviewer-comment" className="mb-1 block text-[12px] text-[#a1a1a6]">
                  Decision comment (required for Reject / Send Back)
                </label>
                <input
                  id="reviewer-comment"
                  type="text"
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  placeholder="Optional for approve, required for reject or send back"
                  className="w-full rounded-md border border-[rgba(237,237,237,0.12)] bg-[#141415] px-3 py-1.5 text-[13px] text-[#ededed] placeholder-[#919197]"
                />
              </div>
            </div>

            {canDecide && (
              <div className="flex flex-wrap gap-2">
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => handleDecision('APPROVE')}
                  className="inline-flex items-center gap-1.5 rounded-md border border-[rgba(76,195,138,0.4)] bg-[rgba(76,195,138,0.12)] px-3 py-1.5 text-[13px] font-medium text-[#4cc38a] hover:bg-[rgba(76,195,138,0.2)] disabled:opacity-50"
                >
                  <CheckCircle2 size={15} strokeWidth={1.5} aria-hidden="true" />
                  Approve (advisory only)
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => handleDecision('SEND_BACK')}
                  className="inline-flex items-center gap-1.5 rounded-md border border-[rgba(229,169,59,0.4)] bg-[rgba(229,169,59,0.12)] px-3 py-1.5 text-[13px] font-medium text-[#e5a93b] hover:bg-[rgba(229,169,59,0.2)] disabled:opacity-50"
                >
                  <RotateCcw size={15} strokeWidth={1.5} aria-hidden="true" />
                  Send Back
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => handleDecision('REJECT')}
                  className="inline-flex items-center gap-1.5 rounded-md border border-[rgba(229,72,77,0.4)] bg-[rgba(229,72,77,0.12)] px-3 py-1.5 text-[13px] font-medium text-[#f27478] hover:bg-[rgba(229,72,77,0.2)] disabled:opacity-50"
                >
                  <XCircle size={15} strokeWidth={1.5} aria-hidden="true" />
                  Reject
                </button>
              </div>
            )}

            {canRevise && (
              <button
                type="button"
                disabled={submitting}
                onClick={handleNewRevision}
                className="inline-flex items-center gap-1.5 rounded-md bg-[#ededed] px-3 py-1.5 text-[13px] font-medium text-[#0f0f10] hover:bg-white disabled:opacity-50"
              >
                <RotateCcw size={15} strokeWidth={1.5} aria-hidden="true" />
                Create new revision (human-initiated)
              </button>
            )}
          </div>
        )}

        {statusMessage && (
          <p role="status" className="text-[13px] text-[#4cc38a]">
            {statusMessage}
          </p>
        )}
        {errorMessage && (
          <p role="alert" className="text-[13px] text-[#f27478]">
            {errorMessage}
          </p>
        )}

        {pkg.review.decision_history.length > 0 && (
          <div className="border-t border-[rgba(237,237,237,0.08)] pt-3">
            <h5 className="mb-2 text-[12px] text-[#a1a1a6]">Immutable decision history</h5>
            <ul className="space-y-1.5 text-[12px]">
              {pkg.review.decision_history.map((d) => (
                <li
                  key={d.decision_id}
                  className="rounded border border-[rgba(237,237,237,0.06)] bg-[#141415] px-3 py-2 text-[#ededed]"
                >
                  <span className="font-mono text-[#a1a1a6] tabular-nums">{d.decided_at_utc}</span>{' '}
                  <strong>{d.decision}</strong> by <code>{d.reviewer_id}</code> ({d.reviewer_role}) rev {d.revision}
                  {d.comment ? ` — ${d.comment}` : ''} · <span className="text-[#4cc38a]">{d.message}</span>
                </li>
              ))}
            </ul>
          </div>
        )}
      </div>
    </div>
  );
};
