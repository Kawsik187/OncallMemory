"""
Faithful in-memory mock implementation of Hindsight v0.10.1 HTTP API
used strictly for isolated local testing, E2E verification, and load testing.
Never connects to port 8888 or modifies any real 'oncall-memory' bank.
"""
import json
import re
import threading
import uuid
from typing import Any, Callable, Dict, List, Optional
import httpx


def _tokenize(text: str) -> set[str]:
    return {
        tok
        for tok in re.findall(r"[\w\u0B80-\u0BFF]+(?:[-_][\w\u0B80-\u0BFF]+)*", (text or "").lower(), re.UNICODE)
        if len(tok) >= 2 and tok not in {"the", "and", "for", "with", "from", "are", "was", "that", "this", "not", "service", "incident"}
    }


class MockHindsightStore:
    """Thread-safe disposable in-memory Hindsight store supporting multiple isolated banks."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.banks: Dict[str, List[Dict[str, Any]]] = {}
        self.request_log: List[Dict[str, Any]] = []
        self.fail_mode: Optional[Callable[[str, str], Optional[httpx.Response]]] = None

    def reset(self) -> None:
        with self._lock:
            self.banks.clear()
            self.request_log.clear()
            self.fail_mode = None

    def retain_item(self, bank_id: str, item: Dict[str, Any]) -> Dict[str, Any]:
        content = str(item.get("content", "")).strip()
        document_id = item.get("document_id")
        with self._lock:
            bank = self.banks.setdefault(bank_id, [])
            if document_id:
                for existing in bank:
                    if existing.get("document_id") == document_id:
                        existing["text"] = content
                        existing["metadata"] = item.get("metadata")
                        return existing
            record = {
                "id": f"mem-{uuid.uuid4().hex[:12]}",
                "text": content,
                "type": "experience",
                "document_id": document_id,
                "metadata": item.get("metadata") or {},
                "entities": [],
            }
            bank.append(record)
            return record

    def recall(self, bank_id: str, query: str) -> List[Dict[str, Any]]:
        q_tokens = _tokenize(query)
        with self._lock:
            records = list(self.banks.get(bank_id, []))

        scored: List[tuple[float, Dict[str, Any]]] = []
        for rec in records:
            r_tokens = _tokenize(rec["text"])
            if not q_tokens:
                overlap = 0.0
            else:
                overlap = len(q_tokens & r_tokens) / len(q_tokens)
            # Keep records with any meaningful overlap so the app's ranker is tested honestly
            if overlap > 0.05 or len(records) <= 5:
                final = round(min(1.0, overlap * 1.4), 4)
                semantic = round(min(1.0, overlap * 1.3), 4)
                keyword = round(min(1.0, overlap), 4)
                item = {
                    **rec,
                    "scores": {
                        "final": final,
                        "reranker": final,
                        "semantic": semantic,
                        "keyword": keyword,
                    },
                }
                scored.append((final, item))

        scored.sort(key=lambda pair: pair[0], reverse=True)
        return [item for _, item in scored[:15]]

    def reflect(self, bank_id: str, query: str) -> Dict[str, Any]:
        recalled = self.recall(bank_id, query)[:6]
        if not recalled:
            return {"text": "", "based_on": {"memories": [], "mental_models": [], "directives": []}}
        summary = f"Synthesized reflection across {len(recalled)} historical record(s) in bank '{bank_id}'."
        return {
            "text": summary,
            "based_on": {
                "memories": [
                    {"id": r["id"], "text": r["text"], "type": "observation"}
                    for r in recalled
                ],
                "mental_models": [],
                "directives": [],
            },
        }

    def delete_bank(self, bank_id: str) -> bool:
        with self._lock:
            return self.banks.pop(bank_id, None) is not None

    def count(self, bank_id: str) -> int:
        with self._lock:
            return len(self.banks.get(bank_id, []))

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        method = request.method.upper()
        body_data: Any = None
        if request.content:
            try:
                body_data = json.loads(request.content.decode("utf-8"))
            except Exception:
                body_data = None

        with self._lock:
            self.request_log.append({
                "method": method,
                "path": path,
                "raw_path": request.url.raw_path.decode("ascii", errors="ignore"),
                "headers": dict(request.headers),
                "json": body_data,
            })
            fail_fn = self.fail_mode

        if fail_fn is not None:
            injected = fail_fn(method, path)
            if injected is not None:
                return injected

        if method == "GET" and path == "/health":
            return httpx.Response(200, json={"status": "healthy"})

        if method == "GET" and path == "/v1/version":
            return httpx.Response(200, json={"version": "0.10.1-mock"})

        # Match /v1/default/banks/{bank_id}...
        bank_match = re.match(r"^/v1/default/banks/([^/]+)(/.*)?$", path)
        if not bank_match:
            return httpx.Response(404, json={"detail": "Not found"})

        from urllib.parse import unquote
        bank_id = unquote(bank_match.group(1))
        subpath = bank_match.group(2) or ""

        # Guard against touching real production bank even in mocks!
        if bank_id == "oncall-memory":
            return httpx.Response(403, json={"detail": "Test mock blocked access to production bank 'oncall-memory'"})

        if method == "DELETE" and subpath == "":
            existed = self.delete_bank(bank_id)
            return httpx.Response(200 if existed else 404, json={"deleted": existed, "bank_id": bank_id})

        if method == "POST" and subpath == "/memories":
            if not isinstance(body_data, dict) or not isinstance(body_data.get("items"), list):
                return httpx.Response(422, json={"detail": "items list is required"})
            stored = [self.retain_item(bank_id, item) for item in body_data["items"] if isinstance(item, dict)]
            return httpx.Response(200, json={"success": True, "count": len(stored), "items": stored})

        if method == "POST" and subpath == "/memories/recall":
            query = str((body_data or {}).get("query", ""))
            results = self.recall(bank_id, query)
            return httpx.Response(200, json={"results": results})

        if method == "POST" and subpath == "/reflect":
            query = str((body_data or {}).get("query", ""))
            return httpx.Response(200, json=self.reflect(bank_id, query))

        return httpx.Response(404, json={"detail": f"Unsupported mock route: {method} {path}"})

    def transport(self) -> httpx.MockTransport:
        return httpx.MockTransport(self.handle_request)


def create_mock_hindsight_app(store: Optional[MockHindsightStore] = None):
    """Creates a local FastAPI app wrapping MockHindsightStore for Playwright E2E and load tests."""
    from fastapi import FastAPI, Request
    from fastapi.responses import Response

    backing = store or MockHindsightStore()
    mock_app = FastAPI(title="Mock Hindsight Server (Isolated Testing)")

    @mock_app.api_route("/{full_path:path}", methods=["GET", "POST", "DELETE", "PUT"])
    async def proxy(full_path: str, request: Request):
        body = await request.body()
        req = httpx.Request(
            method=request.method,
            url=f"http://mock-hindsight/{full_path}",
            headers=dict(request.headers),
            content=body,
        )
        resp = backing.handle_request(req)
        return Response(
            content=resp.content,
            status_code=resp.status_code,
            media_type=resp.headers.get("content-type", "application/json"),
        )

    return mock_app, backing
