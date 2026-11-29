from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from typing import List, Optional
from contextlib import asynccontextmanager
from .config import settings
from .models import Service, ServiceCreate, Incident, IncidentCreate, IncidentDetail, IncidentUpdateStatus, SummaryItem
from . import service, db

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Create-if-absent on boot. Idempotent (CREATE ... IF NOT EXISTS), so safe on
    # every startup. NOTE: does NOT create the *database* itself — Postgres requires
    # the database object to already exist (createdb / CREATE DATABASE first).
    await db.init_db()
    yield

app = FastAPI(title="Incident API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/v1/health")
async def health():
    return {"status": "ok"}

@app.get("/api/v1/services", response_model=List[Service])
async def list_services():
    return await service.get_services()

@app.post("/api/v1/services", response_model=Service)
async def create_service(data: ServiceCreate):
    return await service.create_service(data)

@app.get("/api/v1/incidents", response_model=List[Incident])
async def list_incidents(
    status: Optional[str] = Query(None),
    severity: Optional[str] = Query(None),
    service_slug: Optional[str] = Query(None)
):
    return await service.get_incidents(status, severity, service_slug)

@app.post("/api/v1/incidents", response_model=Incident)
async def create_incident(data: IncidentCreate):
    try:
        return await service.create_incident(data)
    except service.DomainError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/v1/incidents/{external_key}", response_model=IncidentDetail)
async def get_incident(external_key: str):
    inc = await service.get_incident(external_key)
    if not inc:
        raise HTTPException(status_code=404, detail="Incident not found")
    return inc

@app.post("/api/v1/incidents/{external_key}/triage", response_model=Incident)
async def triage_incident(external_key: str):
    try:
        return await service.triage_incident_service(external_key)
    except service.DomainError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.post("/api/v1/incidents/{external_key}/transition", response_model=Incident)
async def transition_incident(external_key: str, data: IncidentUpdateStatus):
    try:
        return await service.transition_incident(external_key, data.status, data.reason)
    except service.DomainError as e:
        raise HTTPException(status_code=400, detail=str(e))

@app.get("/api/v1/summary", response_model=List[SummaryItem])
async def get_summary():
    return await service.get_summary()
