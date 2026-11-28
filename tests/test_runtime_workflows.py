import pytest
from incident_api import service, models
from unittest.mock import patch, AsyncMock

@pytest.mark.asyncio
async def test_status_transitions():
    # Setup
    await service.create_service(models.ServiceCreate(slug="svc-1", display_name="S1", tier=1))
    await service.create_incident(models.IncidentCreate(
        external_key="INC-1", service_slug="svc-1", title="T1", description="D1"
    ))
    
    # Valid: open -> triaged
    inc = await service.transition_incident("INC-1", "triaged", "Triaged manually")
    assert inc.status == "triaged"
    
    # Valid: triaged -> mitigated
    inc = await service.transition_incident("INC-1", "mitigated", "Fixed")
    assert inc.status == "mitigated"
    
    # Valid: mitigated -> closed
    inc = await service.transition_incident("INC-1", "closed", "Done")
    assert inc.status == "closed"
    
    # Valid: closed -> open
    inc = await service.transition_incident("INC-1", "open", "Reopened")
    assert inc.status == "open"
    
    # Invalid: open -> closed (not explicitly forbidden by my map but check if logic allows)
    # allowed_transitions = {'open': ['triaged', 'mitigated', 'closed']} -> allowed.
    # Let's test something that is definitely forbidden.
    # Closed can only go to open.
    await service.transition_incident("INC-1", "closed", "Close again")
    with pytest.raises(service.DomainError, match="Invalid transition"):
        await service.transition_incident("INC-1", "triaged", "Cannot go closed -> triaged")

@pytest.mark.asyncio
async def test_triage_workflow():
    await service.create_service(models.ServiceCreate(slug="svc-1", display_name="S1", tier=1))
    await service.create_incident(models.IncidentCreate(
        external_key="INC-T", service_slug="svc-1", title="T1", description="D1"
    ))
    
    # Mock LLM call
    with patch("incident_api.service.triage_incident", new_callable=AsyncMock) as mock_llm:
        from incident_api.llm import TriageResult
        mock_llm.return_value = TriageResult(summary="LLM Summary", confidence=0.9, severity="critical")
        
        inc = await service.triage_incident_service("INC-T")
        assert inc.status == "triaged"
        assert inc.severity == "critical"
        assert inc.triage_summary == "LLM Summary"
        
        # Verify event
        detail = await service.get_incident("INC-T")
        assert any(e.event_type == "triaged" for e in detail.events)

@pytest.mark.asyncio
async def test_triage_fallback():
    from incident_api.config import settings
    original_offline = settings.OFFLINE_MODE
    settings.OFFLINE_MODE = True
    
    try:
        await service.create_service(models.ServiceCreate(slug="svc-f", display_name="S1", tier=1))
        await service.create_incident(models.IncidentCreate(
            external_key="INC-F", service_slug="svc-f", title="T1", description="D1"
        ))
        
        inc = await service.triage_incident_service("INC-F")
        assert inc.status == "triaged"
        assert "Deterministic fallback" in inc.triage_summary
    finally:
        settings.OFFLINE_MODE = original_offline
