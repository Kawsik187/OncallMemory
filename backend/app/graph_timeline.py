"""Evidence-backed directed causal graph and UTC-normalized timeline builder."""
from __future__ import annotations

from collections import deque
from typing import Iterable, Optional

from app.v1_models import (
    CausalGraph,
    EvidenceRecord,
    GraphEdge,
    GraphNode,
    Signal,
    TimelineEvent,
    parse_to_utc_iso,
)


def _node_kind_from_relation(relation: str, is_source: bool) -> str:
    rel = relation.lower()
    if "dataset_feeds_job" in rel:
        return "dataset" if is_source else "job"
    if "job_produces_table" in rel:
        return "job" if is_source else "table"
    if "identity_reads" in rel:
        return "identity" if is_source else "dataset"
    if "deployment" in rel:
        return "deployment" if is_source else "service"
    if "dependency" in rel or "calls" in rel:
        return "service"
    return "unknown"


def _detect_cycle(nodes: list[GraphNode], edges: list[GraphEdge]) -> tuple[bool, list[str]]:
    adj: dict[str, list[str]] = {n.node_id: [] for n in nodes}
    for e in edges:
        adj.setdefault(e.source, []).append(e.target)

    color: dict[str, int] = {}  # 0=unvisited, 1=visiting, 2=done
    cycle_nodes: set[str] = set()
    stack: list[str] = []

    def dfs(u: str) -> None:
        color[u] = 1
        stack.append(u)
        for v in adj.get(u, []):
            state = color.get(v, 0)
            if state == 1:
                if v in stack:
                    cycle_nodes.update(stack[stack.index(v):])
                cycle_nodes.add(v)
            elif state == 0:
                dfs(v)
        stack.pop()
        color[u] = 2

    for n in nodes:
        if color.get(n.node_id, 0) == 0:
            dfs(n.node_id)

    return bool(cycle_nodes), sorted(cycle_nodes)


def build_causal_graph(
    signal: Signal,
    ledger: Iterable[EvidenceRecord],
    max_depth: int = 5,
) -> CausalGraph:
    records = list(ledger)
    nodes_map: dict[str, GraphNode] = {}
    edges: list[GraphEdge] = []
    seen_edges: set[tuple[str, str, str]] = set()

    def ensure_node(nid: str, kind: str = "unknown", status: str = "unknown", eid: Optional[str] = None) -> None:
        clean_id = (nid or "unknown").strip()
        if not clean_id:
            return
        if clean_id not in nodes_map:
            nodes_map[clean_id] = GraphNode(
                node_id=clean_id,
                label=clean_id,
                kind=kind if kind in {"dataset", "job", "table", "service", "deployment", "identity", "dependency", "metric", "alert", "unknown"} else "unknown",  # type: ignore[arg-type]
                status=status if status in {"healthy", "degraded", "failed", "exposed", "changed", "unknown"} else "unknown",  # type: ignore[arg-type]
                evidence_ids=[eid] if eid else [],
            )
        else:
            existing = nodes_map[clean_id]
            if eid and eid not in existing.evidence_ids:
                existing.evidence_ids.append(eid)
            # Promote status severity
            priority = {"failed": 5, "changed": 4, "degraded": 3, "exposed": 2, "healthy": 1, "unknown": 0}
            if priority.get(status, 0) > priority.get(existing.status, 0):
                existing.status = status  # type: ignore[assignment]
            if existing.kind == "unknown" and kind != "unknown":
                existing.kind = kind  # type: ignore[assignment]

    # Seed from lineage records
    edge_idx = 0
    for rec in records:
        attrs = rec.attributes or {}
        if rec.source_type == "lineage" and attrs.get("from") and attrs.get("to"):
            src = str(attrs["from"]).strip()
            dst = str(attrs["to"]).strip()
            rel = str(attrs.get("relation") or "depends_on")
            basis = "inferred" if str(attrs.get("ordering_basis", "observed")).lower() == "inferred" else "observed"
            ensure_node(src, kind=_node_kind_from_relation(rel, True), eid=rec.evidence_id)
            ensure_node(dst, kind=_node_kind_from_relation(rel, False), eid=rec.evidence_id)
            ek = (src, dst, rel)
            if ek not in seen_edges:
                seen_edges.add(ek)
                edge_idx += 1
                edges.append(
                    GraphEdge(
                        edge_id=f"edge-{edge_idx}",
                        source=src,
                        target=dst,
                        relation=rel,
                        ordering_basis=basis,  # type: ignore[arg-type]
                        evidence_ids=[rec.evidence_id],
                    )
                )
        elif rec.provenance == "raw" and rec.entity not in {"unknown", "log", "bundle"}:
            ex_l = rec.excerpt.lower()
            st = "unknown"
            if any(w in ex_l for w in ("error", "failed", "denied", "revoked", "breached", "timeout", "502", "503", "504", "429", "403", "oom", "exception", "drift")):
                st = "failed"
            elif any(w in ex_l for w in ("contract_change", "removed_fields", "config_change", "rollout", "changed")):
                st = "changed"
            elif any(w in ex_l for w in ("healthy", "succeeded", "recovered", "allowed")):
                st = "healthy"
            ensure_node(rec.entity, kind="service", status=st, eid=rec.evidence_id)

    # Ensure primary signal target is present
    primary_entity = signal.service or signal.resource
    if primary_entity:
        ensure_node(primary_entity, kind="service", status="degraded")

    # Bounded upstream/downstream traversal with cycle guard
    rev_adj: dict[str, list[str]] = {}
    fwd_adj: dict[str, list[str]] = {}
    for e in edges:
        rev_adj.setdefault(e.target, []).append(e.source)
        fwd_adj.setdefault(e.source, []).append(e.target)

    upstream: list[str] = []
    downstream: list[str] = []
    if primary_entity:
        seeds = [primary_entity]
        if signal.resource and signal.resource != primary_entity:
            seeds.append(signal.resource)

        # Upstream BFS
        seen_up = set(seeds)
        q: deque[tuple[str, int]] = deque((s, 0) for s in seeds)
        while q:
            cur, depth = q.popleft()
            if depth >= max_depth:
                continue
            for parent in rev_adj.get(cur, []):
                if parent not in seen_up:
                    seen_up.add(parent)
                    upstream.append(parent)
                    q.append((parent, depth + 1))

        # Downstream BFS
        seen_dn = set(seeds)
        q = deque((s, 0) for s in seeds)
        while q:
            cur, depth = q.popleft()
            if depth >= max_depth:
                continue
            for child in fwd_adj.get(cur, []):
                if child not in seen_dn:
                    seen_dn.add(child)
                    downstream.append(child)
                    if child in nodes_map and nodes_map[child].status == "unknown":
                        nodes_map[child].status = "exposed"
                    q.append((child, depth + 1))

    nodes = list(nodes_map.values())
    has_cycle, cycle_nodes = _detect_cycle(nodes, edges)
    return CausalGraph(
        nodes=nodes,
        edges=edges,
        upstream_triggers=upstream,
        downstream_exposure=downstream,
        has_cycle=has_cycle,
        cycle_nodes=cycle_nodes,
    )


def build_timeline(signal: Signal, ledger: Iterable[EvidenceRecord]) -> list[TimelineEvent]:
    events: list[TimelineEvent] = []
    records = [r for r in ledger if r.provenance == "raw" and not r.is_duplicate_of]

    for idx, rec in enumerate(records, 1):
        ex_l = rec.excerpt.lower()
        kind = "observation"
        if any(w in ex_l for w in ("recovered", "processing normally")):
            kind = "recovery"
        elif any(w in ex_l for w in ("contract_change", "removed_fields", "role_revoked", "config_change", "infra_rollout", "deployment", "removed null check")):
            kind = "change"
        elif any(w in ex_l for w in ("failed", "permission_denied", "403", "error", "breached", "timeout", "502", "503", "504", "429", "division by zero", "nullpointer", "oomkilled", "certificate expired", "dataqualitycheckfailed")):
            kind = "first_failure"
        elif any(w in ex_l for w in ("healthy", "succeeded", "allowed")):
            kind = "last_healthy"

        norm_ts = parse_to_utc_iso(rec.event_time) if rec.event_time else None
        events.append(
            TimelineEvent(
                event_id=f"tl-{idx}",
                event_time_utc=norm_ts,
                observed_at_utc=rec.retrieval_time,
                kind=kind,  # type: ignore[arg-type]
                entity=rec.entity,
                summary=rec.excerpt[:260],
                ordering_basis="observed" if norm_ts else "inferred",
                evidence_ids=[rec.evidence_id],
            )
        )

    # Add the triggering alert explicitly
    events.append(
        TimelineEvent(
            event_id="tl-alert",
            event_time_utc=signal.event_time_utc,
            observed_at_utc=signal.received_at_utc,
            kind="alert",
            entity=signal.service or signal.resource or "signal",
            summary=f"Alert received: {signal.title}",
            ordering_basis="observed" if signal.event_time_utc else "inferred",
            evidence_ids=[],
        )
    )

    # Sort chronologically (records without timestamps placed last)
    events.sort(key=lambda e: (e.event_time_utc is None, e.event_time_utc or "9999", e.event_id))

    # Detect tied timestamps and promote only the earliest failure to 'first_failure', subsequent failures to 'propagation'
    seen_ts: dict[str, int] = {}
    for ev in events:
        if ev.event_time_utc:
            seen_ts[ev.event_time_utc] = seen_ts.get(ev.event_time_utc, 0) + 1

    first_fail_seen = False
    for ev in events:
        if ev.event_time_utc and seen_ts.get(ev.event_time_utc, 0) > 1 and ev.ordering_basis == "observed":
            ev.ordering_basis = "tied"
        if ev.kind == "first_failure":
            if first_fail_seen:
                ev.kind = "propagation"
            else:
                first_fail_seen = True

    return events
