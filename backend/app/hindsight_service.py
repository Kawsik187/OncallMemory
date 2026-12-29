import logging
import math
import threading
from typing import Optional, List, Tuple
from urllib.parse import quote
import httpx
from app.config import (
    ALLOW_BANK_WRITES,
    ALLOW_PROTECTED_BANK_CLEAR,
    BANK_ID,
    HINDSIGHT_API_KEY,
    HINDSIGHT_ENABLED,
    HINDSIGHT_URL,
    SUBMISSION_MODE,
)
from app.models import RecalledMemoryItem, IncidentInput
from app.relevance import rank_and_filter_memories
from app.security import safe_log_preview

logger = logging.getLogger(__name__)

_PROTECTED_BANKS = {"oncall-memory"}


def _extract_raw_score(scores: object) -> float:
    if not isinstance(scores, dict):
        return 0.0
    # Hindsight v0.10 RecallScores: 'final', 'reranker', 'semantic', 'keyword' (plus optional 'fused')
    for key in ("final", "reranker", "semantic", "keyword", "fused"):
        val = scores.get(key)
        if val is not None:
            try:
                numeric = float(val)
                if math.isfinite(numeric):
                    return max(0.0, min(1.0, numeric))
            except (TypeError, ValueError):
                continue
    return 0.0


class HindsightService:
    """
    Service wrapper for Hindsight Agent Memory (https://github.com/vectorize-io/hindsight).
    Interacts with the Hindsight server via standard HTTP API with connection reuse
    to ensure full async/sync safety without event loop conflicts.
    """

    def __init__(
        self,
        base_url: str = HINDSIGHT_URL,
        api_key: Optional[str] = HINDSIGHT_API_KEY,
        bank_id: str = BANK_ID,
        transport: Optional[httpx.BaseTransport] = None,
        allow_protected_clear: bool = ALLOW_PROTECTED_BANK_CLEAR,
        allow_writes: bool = ALLOW_BANK_WRITES,
        enabled: bool = HINDSIGHT_ENABLED,
    ):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.bank_id = bank_id
        self._transport = transport
        self._allow_protected_clear = allow_protected_clear
        self._allow_writes = allow_writes
        self._enabled = enabled
        self._client: Optional[httpx.Client] = None
        self._client_lock = threading.Lock()

    def _get_client(self) -> httpx.Client:
        if self._client is None or self._client.is_closed:
            with self._client_lock:
                if self._client is None or self._client.is_closed:
                    limits = httpx.Limits(max_connections=20, max_keepalive_connections=10)
                    self._client = httpx.Client(limits=limits, transport=self._transport)
        return self._client

    def close(self) -> None:
        with self._client_lock:
            if self._client is not None and not self._client.is_closed:
                self._client.close()
                self._client = None

    def _encoded_bank_id(self) -> str:
        return quote(self.bank_id, safe="")

    def _get_headers(self) -> dict:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def is_available(self) -> bool:
        """Quick check to see if Hindsight service is reachable and healthy (HTTP 2xx)."""
        client = self._get_client()
        for path in ("/health", "/v1/version"):
            try:
                resp = client.get(f"{self.base_url}{path}", headers=self._get_headers(), timeout=2.5)
                if 200 <= resp.status_code < 300:
                    return True
            except Exception:
                continue
        return False

    def clear_bank(self) -> bool:
        """
        Deletes the memory bank on Hindsight to clear all retained memories.
        Disabled in submission/read-only mode and refuses protected production bank
        'oncall-memory' unless explicitly allowed.
        """
        if SUBMISSION_MODE or not self._allow_writes:
            logger.error("Refused to clear memory bank: runtime is recall-only (writes disabled).")
            return False
        if self.bank_id in _PROTECTED_BANKS and not self._allow_protected_clear:
            logger.error(
                f"Refused to clear protected memory bank '{self.bank_id}'. "
                "Use an isolated test BANK_ID or set ALLOW_PROTECTED_BANK_CLEAR=true explicitly."
            )
            return False

        endpoint = f"{self.base_url}/v1/default/banks/{self._encoded_bank_id()}"
        try:
            resp = self._get_client().delete(endpoint, headers=self._get_headers(), timeout=10.0)
            return 200 <= resp.status_code < 300
        except Exception as e:
            logger.warning(f"Failed to delete bank '{self.bank_id}': {safe_log_preview(str(e))}")
            return False

    def recall(
        self,
        query: str,
        incident: Optional[IncidentInput] = None
    ) -> Tuple[List[RecalledMemoryItem], bool, Optional[str]]:
        """
        Recall similar past incidents for the given query from Hindsight.
        Applies service-aware relevance ranking and filtering when incident is provided.
        Returns: (memories, is_available, status_message)
        """
        endpoint = f"{self.base_url}/v1/default/banks/{self._encoded_bank_id()}/memories/recall"
        payload = {
            "query": query,
            "max_tokens": 4096,
            "budget": "mid"
        }

        try:
            logger.info(f"Calling Hindsight recall(bank_id='{self.bank_id}')")
            resp = self._get_client().post(endpoint, json=payload, headers=self._get_headers(), timeout=25.0)
            if resp.status_code >= 400:
                logger.warning(f"Hindsight recall returned HTTP {resp.status_code}: {safe_log_preview(resp.text)}")
                return [], False, f"Hindsight memory error (HTTP {resp.status_code})"

            try:
                data = resp.json()
            except ValueError:
                logger.warning("Hindsight recall returned invalid JSON payload")
                return [], False, "Hindsight memory returned an invalid response"

            if not isinstance(data, dict):
                return [], False, "Hindsight memory returned an unexpected response structure"

            raw_results = data.get("results") or []
            if not isinstance(raw_results, list):
                return [], False, "Hindsight memory returned an unexpected results format"

            memories: List[RecalledMemoryItem] = []
            for item in raw_results:
                if not isinstance(item, dict):
                    continue
                raw_text = item.get("text")
                if not isinstance(raw_text, str):
                    continue
                text = raw_text.strip()
                if not text:
                    continue
                # Filter out synthetic consolidation prompts
                if text.startswith("Extract facts from the following chunk") or text.startswith("Event Date:"):
                    continue

                raw_score = _extract_raw_score(item.get("scores"))

                memories.append(
                    RecalledMemoryItem(
                        id=item.get("id") if isinstance(item.get("id"), str) else None,
                        text=text,
                        type=item.get("type") if isinstance(item.get("type"), str) else "experience",
                        score=raw_score,
                        entities=item.get("entities") if isinstance(item.get("entities"), list) else None,
                        metadata=item.get("metadata") if isinstance(item.get("metadata"), dict) else None,
                        relevance_reason=item.get("context") if isinstance(item.get("context"), str) else None,
                    )
                )

            # If incident context is provided, apply intelligent relevance ranking and filtering
            if incident is not None:
                filtered_mems = rank_and_filter_memories(memories, incident)
                logger.info(
                    f"Hindsight recall returned {len(memories)} raw memories, filtered to {len(filtered_mems)} "
                    f"relevant memories for service '{incident.service}'"
                )
                return filtered_mems, True, None

            # Fallback when incident is not provided: prioritize structured incident memories
            incident_mems = [m for m in memories if "INCIDENT:" in m.text]
            other_mems = [m for m in memories if "INCIDENT:" not in m.text]
            combined = (incident_mems + other_mems)[:5]

            logger.info(f"Hindsight recall returned {len(combined)} memories ({len(incident_mems)} structured incidents)")
            return combined, True, None

        except httpx.TimeoutException:
            logger.warning("Hindsight recall timed out")
            return [], False, "Hindsight memory temporarily unavailable (timeout), continuing without historical context"
        except Exception as e:
            logger.warning(f"Hindsight recall failed: {safe_log_preview(str(e))}")
            return [], False, "Hindsight memory temporarily unavailable, continuing without historical context"

    def recall_for_investigator(self, query: str) -> List[dict]:
        """Recall-only adapter hook for the Level 1/2 Investigator. Never writes or creates banks."""
        if not self._enabled:
            return []
        memories, ok, _ = self.recall(query=query, incident=None)
        if not ok:
            return []
        items: List[dict] = []
        for m in memories:
            meta = m.metadata or {}
            items.append(
                {
                    "id": m.id,
                    "text": m.text,
                    "service": str(meta.get("service") or m.service or "unknown"),
                    "entity": str(meta.get("service") or m.service or "unknown"),
                    "event_time": meta.get("timestamp") or meta.get("date"),
                    "outcome": m.outcome or meta.get("outcome"),
                    "attributes": {"outcome": m.outcome or meta.get("outcome"), "source": "hindsight_recall"},
                }
            )
        return items

    def retain(self, content: str, document_id: Optional[str] = None) -> Tuple[bool, Optional[str]]:
        """
        Retain structured incident outcome in Hindsight.
        Disabled in submission/read-only mode (recall-only runtime).
        Uses OpenAPI alias 'async': False (per Hindsight v0.10.1 RetainRequest schema).
        Returns: (success, error_or_success_message)
        """
        if SUBMISSION_MODE or not self._allow_writes:
            logger.warning("Refused Hindsight retain(): runtime is recall-only (writes disabled).")
            return False, "Refused to retain: Hindsight write operations are disabled in read-only submission mode"
        # Only retain real incident summaries with root cause + fix + outcome.
        if (
            not isinstance(content, str)
            or "ROOT CAUSE:" not in content
            or ("FIX (WORKED):" not in content and "FIX (FAILED):" not in content)
        ):
            return False, "Refused to retain: memory must contain structured ROOT CAUSE and FIX (WORKED/FAILED) outcome"

        endpoint = f"{self.base_url}/v1/default/banks/{self._encoded_bank_id()}/memories"
        item_payload: dict = {"content": content}
        if document_id:
            item_payload["document_id"] = document_id

        payload = {
            "items": [item_payload],
            "async": False,
        }

        try:
            logger.info(
                f"Calling Hindsight retain(bank_id='{self.bank_id}', preview='{safe_log_preview(content, 120)}')"
            )
            resp = self._get_client().post(endpoint, json=payload, headers=self._get_headers(), timeout=25.0)
            if resp.status_code >= 400:
                logger.error(f"Hindsight retain HTTP {resp.status_code}: {safe_log_preview(resp.text)}")
                return False, f"Hindsight retain failed (HTTP {resp.status_code})"

            return True, f"Retained experience in '{self.bank_id}' successfully"

        except httpx.TimeoutException:
            logger.error("Hindsight retain timed out")
            return False, "Hindsight memory temporarily unavailable (timeout), could not retain"
        except Exception as e:
            logger.error(f"Hindsight retain failed: {safe_log_preview(str(e))}")
            return False, "Hindsight memory temporarily unavailable, could not retain"

    def reflect(self, query: str) -> Tuple[Optional[str], List[dict], bool, Optional[str]]:
        """
        Calls Hindsight's native reflect API: POST /v1/default/banks/{bank_id}/reflect
        Synthesizes bank identity, world facts, and observations/experiences to form a reflection.
        Returns: (reflection_text, based_on_memories, is_available, status_message)
        """
        endpoint = f"{self.base_url}/v1/default/banks/{self._encoded_bank_id()}/reflect"
        payload = {
            "query": query,
            "budget": "mid",
            "include": {
                "facts": {}
            }
        }

        try:
            logger.info(f"Calling Hindsight reflect(bank_id='{self.bank_id}')")
            resp = self._get_client().post(endpoint, json=payload, headers=self._get_headers(), timeout=30.0)
            if resp.status_code >= 400:
                logger.warning(f"Hindsight reflect returned HTTP {resp.status_code}: {safe_log_preview(resp.text)}")
                return None, [], False, f"Hindsight reflect error (HTTP {resp.status_code})"

            try:
                data = resp.json()
            except ValueError:
                logger.warning("Hindsight reflect returned invalid JSON payload")
                return None, [], False, "Hindsight reflect returned an invalid response"

            if not isinstance(data, dict):
                return None, [], False, "Hindsight reflect returned an unexpected response structure"

            raw_reflection_text = data.get("text")
            reflection_text = raw_reflection_text.strip() if isinstance(raw_reflection_text, str) else ""
            based_on = data.get("based_on") if isinstance(data.get("based_on"), dict) else {}
            raw_memories = based_on.get("memories") or []
            if not isinstance(raw_memories, list):
                raw_memories = []

            clean_memories = []
            for m in raw_memories:
                if not isinstance(m, dict):
                    continue
                raw_m_text = m.get("text")
                if not isinstance(raw_m_text, str):
                    continue
                m_text = raw_m_text.strip()
                if not m_text:
                    continue
                if m_text.startswith("Extract facts from") or m_text.startswith("Event Date:"):
                    continue
                clean_memories.append({
                    "id": m.get("id") if isinstance(m.get("id"), str) else None,
                    "text": m_text,
                    "type": m.get("type") if isinstance(m.get("type"), str) else "observation",
                })

            logger.info(f"Hindsight reflect returned {len(clean_memories)} based_on memories")
            return reflection_text or None, clean_memories, True, None

        except httpx.TimeoutException:
            logger.warning("Hindsight reflect timed out")
            return None, [], False, "Hindsight memory temporarily unavailable (timeout)"
        except Exception as e:
            logger.warning(f"Hindsight reflect failed: {safe_log_preview(str(e))}")
            return None, [], False, "Hindsight memory temporarily unavailable"


# Singleton service instance
hindsight_service = HindsightService()
