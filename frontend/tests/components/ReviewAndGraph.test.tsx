import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { describe, expect, it, vi } from 'vitest';
import { DependencyGraphView } from '../../src/components/DependencyGraphView';
import { ReviewPanel } from '../../src/components/ReviewPanel';
import { CitationDrawer } from '../../src/components/CitationDrawer';
import type { ApprovalPackage, EvidenceRecord } from '../../src/types';

const samplePkg: ApprovalPackage = {
  identity: {
    schema_version: '1.0.0',
    package_id: 'pkg-1',
    revision: 1,
    run_id: 'run-1',
    generated_at_utc: '2026-12-29T03:00:00Z',
    input_digest: 'a'.repeat(64),
    evidence_snapshot_digest: 'b'.repeat(64),
    package_digest: 'c'.repeat(64),
  },
  proposal: {
    proposal_kind: 'intervention',
    recommended_intervention: 'Coordinate with upstream team to restore missing column.',
    why_addresses_mechanism: 'Fixes contract mismatch.',
    affected_resources: ['hub_manifest_v2'],
    prerequisites: ['Peer review'],
    reviewer_role: 'oncall_lead',
    alternatives: ['Defer'],
    expected_impact: 'Restores SLA',
    risks: [{ risk: 'Rerun load', likelihood: 'low', consequence: 'low', mitigation: 'Batch window' }],
    mitigations: ['Monitor lag'],
    remaining_uncertainty: [],
    dependencies: [],
    reversibility: 'yes',
    anticipated_downtime: 'None',
    factual_premise_ids: ['ev-015'],
    validation_plan: [{ baseline: '52m', metric_or_check: 'delay', target: '<15m', observation_window: '30m', expected_result: 'Healthy', failure_threshold: '>15m', owner: 'oncall', is_proposed_threshold: true }],
    rollback_plan: { reversible: 'yes', triggers: ['Regress'], previous_known_good_reference: 'v2.3', restoration_sequence: ['Restore v2.3'], data_reconciliation: 'None', post_rollback_checks: ['Check row count'] },
    assumptions: [],
    unresolved_questions: [],
    human_steps_plain_language: [],
    advisory_only: true,
    execution_enabled: false,
  },
  review: {
    status: 'AWAITING_HUMAN_APPROVAL',
    reviewer_role: 'oncall_lead',
    allowed_decisions: ['APPROVE', 'REJECT', 'SEND_BACK'],
    advisory_only: true,
    execution_enabled: false,
    decision_history: [],
  },
};

describe('DependencyGraphView, CitationDrawer, and ReviewPanel', () => {
  it('shows cycle badge and triggers evidence inspection on edge click', async () => {
    const user = userEvent.setup();
    const onInspect = vi.fn();
    render(
      <DependencyGraphView
        graph={{
          nodes: [
            { node_id: 'svc-a', label: 'svc-a', kind: 'service', status: 'failed', evidence_ids: ['ev-001'] },
            { node_id: 'svc-b', label: 'svc-b', kind: 'service', status: 'exposed', evidence_ids: ['ev-002'] },
          ],
          edges: [{ edge_id: 'e1', source: 'svc-a', target: 'svc-b', relation: 'calls', ordering_basis: 'observed', evidence_ids: ['ev-001'] }],
          upstream_triggers: [],
          downstream_exposure: ['svc-b'],
          has_cycle: true,
          cycle_nodes: ['svc-a', 'svc-b'],
        }}
        onInspectEvidence={onInspect}
      />
    );
    expect(screen.getByText(/Cycle detected/i)).toBeInTheDocument();
    await user.click(screen.getByRole('button', { name: 'ev-001' }));
    expect(onInspect).toHaveBeenCalledWith('ev-001');
  });

  it('closes CitationDrawer on Escape and displays exact fields', async () => {
    const user = userEvent.setup();
    const onClose = vi.fn();
    const ev: EvidenceRecord = {
      evidence_id: 'ev-015',
      run_id: 'run-1',
      source_type: 'schema_contracts',
      locator: 'bundle:b-01f4/schema_contracts.json',
      record_range: 'record:1',
      entity: 'hub_manifest_v2',
      event_time: '2026-12-29T02:38:00+00:00',
      retrieval_time: '2026-12-29T03:00:00+00:00',
      tool_call_id: 'tc-04',
      excerpt: 'Removed required field hub_region_code',
      measured_value: null,
      unit: null,
      window: null,
      digest: 'd'.repeat(64),
      provenance: 'raw',
      derived_from: [],
      computation: null,
      is_duplicate_of: null,
      attributes: { action: 'contract_change' },
    };
    render(<CitationDrawer evidence={ev} loading={false} error={null} onClose={onClose} />);
    expect(screen.getByText('Removed required field hub_region_code')).toBeInTheDocument();
    await user.keyboard('{Escape}');
    expect(onClose).toHaveBeenCalledTimes(1);
  });

  it('renders advisory-only ReviewPanel without Apply/Execute/Deploy buttons', async () => {
    const user = userEvent.setup();
    render(<ReviewPanel pkg={samplePkg} onPackageUpdated={vi.fn()} onInspectEvidence={vi.fn()} />);
    expect(screen.getByText(/advisory_only: true/i)).toBeInTheDocument();
    expect(screen.getByText(/execution_enabled: false/i)).toBeInTheDocument();
    expect(screen.queryByRole('button', { name: /apply|execute|auto-fix|deploy|resolve/i })).toBeNull();
    // Clicking Approve without token shows validation error
    await user.click(screen.getByRole('button', { name: /Approve \(advisory only\)/i }));
    expect(screen.getByRole('alert')).toHaveTextContent('Bearer token');
  });
});
