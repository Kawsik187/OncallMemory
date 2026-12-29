import logging
from app.config import ALLOW_BANK_WRITES, SUBMISSION_MODE
from app.models import (
    IncidentInput,
    IncidentResolution,
    IncidentResponsePayload,
    ComparisonResponse,
    ReflectResponsePayload,
    ReflectMemoryItem
)
from app.hindsight_service import hindsight_service
from app.llm_service import llm_service

logger = logging.getLogger(__name__)


class IncidentAgent:
    """
    Oncall Incident Response Agent orchestrator.
    Core loop:
    1. New incident comes in
    2. Recall similar incidents from Hindsight
    3. Reason over recalled memories using Groq LLM (or deterministic fallback)
    4. Provide structured recommendation + historical evidence
    5. Retain incident resolution into Hindsight on closure
    6. Reflect over memories and failure trends to prevent future recurrence
    """

    def analyze(self, incident: IncidentInput) -> IncidentResponsePayload:
        query_text = incident.to_query_text()
        logger.info(f"Agent analyzing incident: '{incident.title}' on service '{incident.service}'")

        # Step 2: Recall from Hindsight with incident context
        memories, is_available, status_msg = hindsight_service.recall(query=query_text, incident=incident)

        # Step 3: Reason with Groq LLM (with truthful model/fallback reporting)
        recommendation, model_used, is_fallback, fallback_reason = llm_service.generate_recommendation_with_meta(
            incident=incident,
            memories=memories,
            include_memories=True
        )
        # Never award 'high' confidence from historical memory alone in read-only mode
        if SUBMISSION_MODE and recommendation.confidence == "high":
            recommendation = recommendation.model_copy(
                update={
                    "confidence": "medium",
                    "citing": f"{recommendation.citing} [Capped at medium: historical lead alone requires live verification.]".strip(),
                }
            )

        return IncidentResponsePayload(
            incident=incident,
            recalled_memories=memories,
            recommendation=recommendation,
            hindsight_available=is_available,
            hindsight_message=status_msg,
            model_used=model_used,
            is_fallback=is_fallback,
            fallback_reason=fallback_reason,
        )

    def compare(self, incident: IncidentInput) -> ComparisonResponse:
        """
        Runs side-by-side comparison:
        - With Hindsight Memory
        - Without Memory (cold start baseline)
        Reports honest evidence-based contrast without fabricating improvement.
        """
        query_text = incident.to_query_text()
        memories, is_available, status_msg = hindsight_service.recall(query=query_text, incident=incident)

        with_memory, model_with, fallback_with, _ = llm_service.generate_recommendation_with_meta(
            incident=incident,
            memories=memories,
            include_memories=True
        )

        without_memory, _, fallback_without, _ = llm_service.generate_recommendation_with_meta(
            incident=incident,
            memories=[],
            include_memories=False
        )

        same_service_mems = [m for m in memories if m.is_same_service]
        worked_same = [m for m in same_service_mems if m.outcome == "WORKED"]
        failed_same = [m for m in same_service_mems if m.outcome == "FAILED"]

        if not is_available:
            contrast_summary = (
                f"Hindsight memory was unavailable ({status_msg or 'offline'}). "
                f"Both runs operated without historical context at {without_memory.confidence} (baseline) "
                f"and {with_memory.confidence} (with-memory mode) confidence; no memory advantage is claimed."
            )
        elif same_service_mems:
            outcome_note = f"{len(worked_same)} worked, {len(failed_same)} failed"
            contrast_summary = (
                f"Without memory, the agent defaulted to cold-start triage ({without_memory.confidence} confidence). "
                f"With Hindsight memory, it recalled {len(same_service_mems)} precedent(s) for '{incident.service}' ({outcome_note}) "
                f"and calibrated confidence to {with_memory.confidence}."
            )
        elif memories:
            contrast_summary = (
                f"No direct historical resolution exists for '{incident.service}'. "
                f"Without memory confidence was {without_memory.confidence}; with memory, the agent reviewed "
                f"{len(memories)} cross-service analogy(ies) and calibrated confidence to {with_memory.confidence} "
                f"without claiming verified service-specific evidence."
            )
        else:
            contrast_summary = (
                f"No matching historical memories were found for '{incident.service}'. "
                f"Both baseline ({without_memory.confidence}) and memory-enabled ({with_memory.confidence}) runs "
                f"started from cold-start triage; no memory improvement is claimed yet."
            )

        return ComparisonResponse(
            incident=incident,
            with_memory=with_memory,
            without_memory=without_memory,
            recalled_memories=memories,
            hindsight_available=is_available,
            hindsight_message=status_msg,
            contrast_summary=contrast_summary,
            model_used=model_with,
            is_fallback=fallback_with or fallback_without,
        )

    def resolve(self, resolution: IncidentResolution) -> tuple[bool, str, str]:
        """
        Retains the incident resolution experience into Hindsight memory bank.
        Disabled server-side in read-only submission mode.
        Returns (success, message, retained_content).
        """
        if SUBMISSION_MODE or not ALLOW_BANK_WRITES:
            return False, "Disabled: runtime is read-only and memory writes are disabled in submission mode.", ""
        content = resolution.to_hindsight_content()
        success, msg = hindsight_service.retain(content=content)
        return success, msg or ("Retained successfully" if success else "Failed to retain"), content

    def reflect(self, incident: IncidentInput) -> ReflectResponsePayload:
        """
        Performs deep systemic reflection across Hindsight memory bank
        using Hindsight's native /reflect endpoint, and synthesizes long-term resilience strategies.
        """
        query_text = incident.to_query_text()
        logger.info(f"Agent reflecting on incident: '{incident.title}' on service '{incident.service}'")

        # Call Hindsight reflect API
        hindsight_text, clean_memories, is_available, status_msg = hindsight_service.reflect(query=query_text)

        # Generate reflection analysis with truthful fallback metadata
        reflection, model_used, is_fallback, fallback_reason = llm_service.generate_reflection_with_meta(
            incident=incident,
            memories=clean_memories,
            hindsight_text=hindsight_text
        )

        based_on_items = [
            ReflectMemoryItem(
                id=m.get("id"),
                text=m.get("text", ""),
                type=m.get("type", "observation")
            )
            for m in clean_memories
        ]

        return ReflectResponsePayload(
            incident=incident,
            hindsight_reflection_text=hindsight_text,
            based_on_memories=based_on_items,
            reflection=reflection,
            hindsight_available=is_available,
            hindsight_message=status_msg,
            model_used=model_used,
            is_fallback=is_fallback,
            fallback_reason=fallback_reason,
        )


agent = IncidentAgent()
