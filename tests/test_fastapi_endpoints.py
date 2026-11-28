import pytest
from httpx import AsyncClient, ASGITransport
from incident_api.api import app
from incident_api import service, models

@pytest.mark.asyncio
async def test_health():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}

@pytest.mark.asyncio
async def test_create_service_api():
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/api/v1/services", json={
            "slug": "api-svc", "display_name": "API Service", "tier": 3
        })
    assert response.status_code == 200
    assert response.json()["slug"] == "api-svc"

@pytest.mark.asyncio
async def test_create_incident_api():
    # Ensure service exists
    await service.create_service(models.ServiceCreate(slug="api-svc", display_name="API Service", tier=3))
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        response = await ac.post("/api/v1/incidents", json={
            "external_key": "API-INC-1", "service_slug": "api-svc", 
            "title": "API Error", "description": "Something went wrong"
        })
    assert response.status_code == 200
    assert response.json()["external_key"] == "API-INC-1"

@pytest.mark.asyncio
async def test_transition_api():
    await service.create_service(models.ServiceCreate(slug="trans-svc", display_name="S", tier=1))
    await service.create_incident(models.IncidentCreate(
        external_key="TRANS-1", service_slug="trans-svc", title="T", description="D"
    ))
    
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        # Valid
        resp = await ac.post("/api/v1/incidents/TRANS-1/transition", json={
            "status": "triaged", "reason": "API triage"
        })
        assert resp.status_code == 200
        
        # Invalid
        resp = await ac.post("/api/v1/incidents/TRANS-1/transition", json={
            "status": "open", "reason": "Invalid"
        })
        # open -> triaged is ok. triaged -> open is NOT in my map.
        # Wait, my map is: 'triaged': ['mitigated', 'closed']. 
        # So triaged -> open should be 400.
        assert resp.status_code == 400
