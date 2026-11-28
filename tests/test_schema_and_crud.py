import pytest
from incident_api import service, models

@pytest.mark.asyncio
async def test_create_and_get_service():
    svc_data = models.ServiceCreate(slug="test-svc", display_name="Test Service", tier=1)
    svc = await service.create_service(svc_data)
    assert svc.slug == "test-svc"
    
    fetched = await service.get_service_by_slug("test-svc")
    assert fetched is not None
    assert fetched.display_name == "Test Service"

@pytest.mark.asyncio
async def test_create_incident_transactional():
    # Create service first
    await service.create_service(models.ServiceCreate(slug="svc-1", display_name="S1", tier=1))
    
    inc_data = models.IncidentCreate(
        external_key="EXT-1", service_slug="svc-1", title="T1", description="D1", severity="high"
    )
    inc = await service.create_incident(inc_data)
    assert inc.external_key == "EXT-1"
    assert inc.status == "open"
    
    # Verify event log
    detail = await service.get_incident("EXT-1")
    assert len(detail.events) == 1
    assert detail.events[0].event_type == "created"

@pytest.mark.asyncio
async def test_create_incident_invalid_service():
    inc_data = models.IncidentCreate(
        external_key="EXT-2", service_slug="non-existent", title="T2", description="D2"
    )
    with pytest.raises(service.DomainError, match="Service non-existent not found"):
        await service.create_incident(inc_data)
