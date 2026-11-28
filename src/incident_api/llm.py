import httpx
import json
import logging
from .config import settings

logger = logging.getLogger(__name__)

class TriageResult:
    def __init__(self, summary: str, confidence: float, severity: str):
        self.summary = summary
        self.confidence = confidence
        self.severity = severity

async def triage_incident(title: str, description: str, service_name: str, tier: int) -> TriageResult:
    if settings.OFFLINE_MODE:
        return _deterministic_fallback(title, description, service_name, tier)

    prompt = (
        f"Triage the following incident for service '{service_name}' (Tier {tier}).\n"
        f"Title: {title}\n"
        f"Description: {description}\n\n"
        "Return a JSON response with keys: 'summary' (brief analysis), 'confidence' (0.0-1.0), "
        "and 'severity' ('low', 'medium', 'high', 'critical')."
    )

    try:
        async with httpx.AsyncClient(timeout=settings.LLM_TIMEOUT_SECONDS) as client:
            response = await client.post(
                f"{settings.LLM_BASE_URL}/chat/completions",
                json={
                    "model": settings.LLM_MODEL,
                    "messages": [{"role": "user", "content": prompt}],
                    "response_format": {"type": "json_object"}
                }
            )
            response.raise_for_status()
            data = response.json()
            content = json.loads(data["choices"][0]["message"]["content"])
            
            return TriageResult(
                summary=content.get("summary", "No summary provided"),
                confidence=float(content.get("confidence", 0.5)),
                severity=content.get("severity", "medium")
            )
    except Exception as e:
        logger.warning(f"LLM triage failed: {e}. Using deterministic fallback.")
        return _deterministic_fallback(title, description, service_name, tier)

def _deterministic_fallback(title: str, description: str, service_name: str, tier: int) -> TriageResult:
    # Rule-based triage
    severity = "medium"
    if tier == 1:
        severity = "critical"
    elif tier == 2:
        severity = "high"
    
    if "critical" in title.lower() or "outage" in description.lower():
        severity = "critical"
    
    return TriageResult(
        summary=f"Deterministic fallback triage for {service_name}. Rule-based assignment.",
        confidence=0.5,
        severity=severity
    )
