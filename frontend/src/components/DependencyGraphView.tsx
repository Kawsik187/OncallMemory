import React from 'react';
import { AlertTriangle } from 'lucide-react';
import type { CausalGraph, GraphNode } from '../types';

interface DependencyGraphViewProps {
  graph: CausalGraph;
  onInspectEvidence: (evidenceId: string) => void;
}

const STATUS_STROKE: Record<GraphNode['status'], string> = {
  failed: '#e5484d',
  changed: '#e5a93b',
  degraded: '#e5a93b',
  exposed: '#a1a1a6',
  healthy: '#4cc38a',
  unknown: 'rgba(237,237,237,0.2)',
};

export const DependencyGraphView: React.FC<DependencyGraphViewProps> = ({
  graph,
  onInspectEvidence,
}) => {
  const nodes = graph.nodes;
  if (nodes.length === 0) {
    return (
      <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-5 text-[13px] text-[#a1a1a6]">
        No dependency or lineage records retrieved for this run.
      </div>
    );
  }

  // Deterministic clean grid layout (zero random jitter, responsive SVG viewBox)
  const cols = Math.min(4, Math.max(1, nodes.length));
  const cellW = 210;
  const cellH = 100;
  const padX = 24;
  const padY = 28;
  const positions = new Map<string, { x: number; y: number }>();
  nodes.forEach((n, idx) => {
    const col = idx % cols;
    const row = Math.floor(idx / cols);
    positions.set(n.node_id, {
      x: padX + col * cellW,
      y: padY + row * cellH,
    });
  });
  const rows = Math.ceil(nodes.length / cols);
  const svgW = padX * 2 + cols * cellW - 24;
  const svgH = padY * 2 + rows * cellH + (graph.has_cycle ? 26 : -28);

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center gap-3 text-[12px]">
        <span className="rounded border border-[rgba(237,237,237,0.08)] bg-[#19191b] px-2.5 py-1 text-[#a1a1a6]">
          Upstream triggers:{' '}
          <strong className="text-[#ededed]">
            {graph.upstream_triggers.join(', ') || 'None'}
          </strong>
        </span>
        <span className="rounded border border-[rgba(237,237,237,0.08)] bg-[#19191b] px-2.5 py-1 text-[#a1a1a6]">
          Predicted downstream exposure:{' '}
          <strong className="text-[#ededed]">
            {graph.downstream_exposure.join(', ') || 'None'}
          </strong>
        </span>
        {graph.has_cycle && (
          <span className="inline-flex items-center gap-1.5 rounded border border-[rgba(229,169,59,0.35)] bg-[rgba(229,169,59,0.08)] px-2.5 py-1 font-medium text-[#e5a93b]">
            <AlertTriangle size={14} strokeWidth={1.5} aria-hidden="true" />
            Cycle detected ({graph.cycle_nodes.join(', ')})
          </span>
        )}
      </div>

      <div className="overflow-x-auto rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#0f0f10] p-3">
        <svg
          viewBox={`0 0 ${svgW} ${svgH}`}
          style={{ maxWidth: `${svgW}px` }}
          className="mx-auto block h-auto w-full min-w-[420px]"
          role="img"
          aria-label="Causal dependency graph"
        >
          <defs>
            <marker
              id="arrow-obs"
              viewBox="0 0 10 10"
              refX="9"
              refY="5"
              markerWidth="6"
              markerHeight="6"
              orient="auto-start-reverse"
            >
              <path d="M 0 1 L 10 5 L 0 9 z" fill="#a1a1a6" />
            </marker>
          </defs>

          {graph.edges.map((edge) => {
            const a = positions.get(edge.source);
            const b = positions.get(edge.target);
            if (!a || !b) return null;
            const dashed = edge.ordering_basis === 'inferred' ? '4 4' : undefined;
            // Draw back-edges (cycles on same row) along a curved arc underneath nodes so they never hide behind cards
            if (Math.abs(a.y - b.y) < 10 && a.x >= b.x) {
              const sx = a.x + 86;
              const sy = a.y + 52;
              const ex = b.x + 86;
              const ey = b.y + 52;
              const arcY = sy + 40;
              return (
                <path
                  key={edge.edge_id}
                  d={`M ${sx} ${sy} C ${sx} ${arcY}, ${ex} ${arcY}, ${ex} ${ey}`}
                  fill="none"
                  stroke="#e5a93b"
                  strokeWidth={1.35}
                  strokeDasharray={dashed}
                  markerEnd="url(#arrow-obs)"
                />
              );
            }
            const x1 = a.x + 172;
            const y1 = a.y + 26;
            const x2 = b.x;
            const y2 = b.y + 26;
            return (
              <line
                key={edge.edge_id}
                x1={x1}
                y1={y1}
                x2={x2}
                y2={y2}
                stroke="#a1a1a6"
                strokeWidth={1.25}
                strokeDasharray={dashed}
                markerEnd="url(#arrow-obs)"
              />
            );
          })}

          {nodes.map((node) => {
            const pos = positions.get(node.node_id)!;
            const stroke = STATUS_STROKE[node.status] || STATUS_STROKE.unknown;
            const firstEv = node.evidence_ids[0];
            return (
              <g
                key={node.node_id}
                transform={`translate(${pos.x}, ${pos.y})`}
                className={firstEv ? 'cursor-pointer' : ''}
                onClick={() => firstEv && onInspectEvidence(firstEv)}
              >
                <rect
                  width={172}
                  height={52}
                  rx={6}
                  fill="#19191b"
                  stroke={stroke}
                  strokeWidth={1.25}
                />
                <text
                  x={10}
                  y={22}
                  fill="#ededed"
                  fontSize="11.5"
                  fontFamily="JetBrains Mono, monospace"
                >
                  {node.label.length > 21 ? `${node.label.slice(0, 20)}...` : node.label}
                </text>
                <text x={10} y={40} fill="#a1a1a6" fontSize="10.5">
                  {node.kind} · {node.status}
                </text>
              </g>
            );
          })}
        </svg>
      </div>

      {graph.edges.length > 0 && (
        <div className="rounded-lg border border-[rgba(237,237,237,0.08)] bg-[#19191b] p-4">
          <h3 className="mb-2 text-[13px] font-medium text-[#ededed]">
            Observed and inferred edges
          </h3>
          <ul className="space-y-1.5 text-[12px]">
            {graph.edges.map((e) => (
              <li key={e.edge_id} className="flex flex-wrap items-center gap-2 text-[#a1a1a6]">
                <code className="text-[#ededed]">{e.source}</code>
                <span>→</span>
                <code className="text-[#ededed]">{e.target}</code>
                <span>({e.relation}, {e.ordering_basis})</span>
                {e.evidence_ids.map((eid) => (
                  <button
                    key={eid}
                    type="button"
                    onClick={() => onInspectEvidence(eid)}
                    className="rounded bg-[#232325] px-1.5 py-0.5 font-mono text-[11px] text-[#ededed] hover:bg-[#2c2c30]"
                  >
                    {eid}
                  </button>
                ))}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
};
