from pydantic import BaseModel, Field
from typing import Optional, List
from datetime import datetime
from decimal import Decimal

class ServiceCreate(BaseModel):
    slug: str
    display_name: str
    tier: int = Field(..., ge=1, le=5)

class Service(BaseModel):
    id: int
    slug: str
    display_name: str
    tier: int
    created_at: datetime

class IncidentCreate(BaseModel):
    external_key: str
    service_slug: str
    title: str
    description: str
    severity: str = "medium"

class IncidentUpdateStatus(BaseModel):
    status: str
    reason: Optional[str] = None

class Incident(BaseModel):
    id: int
    external_key: str
    service_id: int
    title: str
    description: str
    severity: str
    status: str
    triage_summary: Optional[str] = None
    triage_confidence: Optional[Decimal] = None
    created_at: datetime
    updated_at: datetime

class IncidentEvent(BaseModel):
    id: int
    incident_id: int
    event_type: str
    payload: dict
    created_at: datetime

class IncidentDetail(Incident):
    events: List[IncidentEvent]

class SummaryItem(BaseModel):
    service_slug: str
    display_name: str
    incident_count: int
    open_incidents: int
