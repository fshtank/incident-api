import logging
from datetime import datetime
from typing import List, Optional
from .db import get_connection
from .models import Service, ServiceCreate, Incident, IncidentCreate, IncidentEvent, IncidentDetail, SummaryItem
from .llm import triage_incident
import json

logger = logging.getLogger(__name__)

class DomainError(Exception):
    pass

async def create_service(data: ServiceCreate) -> Service:
    async with await get_connection() as conn:
        async with conn.cursor() as cur:
            try:
                await cur.execute(
                    "INSERT INTO services (slug, display_name, tier) VALUES (%s, %s, %s) RETURNING *",
                    (data.slug, data.display_name, data.tier)
                )
                row = await cur.fetchone()
                await conn.commit()
                return Service(**row)
            except Exception as e:
                await conn.rollback()
                raise e

async def get_services() -> List[Service]:
    async with await get_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT * FROM services")
            rows = await cur.fetchall()
            return [Service(**row) for row in rows]

async def get_service_by_slug(slug: str) -> Optional[Service]:
    async with await get_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT * FROM services WHERE slug = %s", (slug,))
            row = await cur.fetchone()
            return Service(**row) if row else None

async def create_incident(data: IncidentCreate) -> Incident:
    async with await get_connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                # Find service
                await cur.execute("SELECT id FROM services WHERE slug = %s", (data.service_slug,))
                service_row = await cur.fetchone()
                if not service_row:
                    raise DomainError(f"Service {data.service_slug} not found")
                
                service_id = service_row['id']
                
                # Insert incident
                await cur.execute(
                    """INSERT INTO incidents (external_key, service_id, title, description, severity, status) 
                       VALUES (%s, %s, %s, %s, %s, 'open') RETURNING *""",
                    (data.external_key, service_id, data.title, data.description, data.severity)
                )
                incident_row = await cur.fetchone()
                incident_id = incident_row['id']
                
                # Log event
                await cur.execute(
                    "INSERT INTO incident_events (incident_id, event_type, payload) VALUES (%s, %s, %s)",
                    (incident_id, 'created', json.dumps({"external_key": data.external_key}))
                )
                
                return Incident(**incident_row)

async def get_incident(external_key: str) -> Optional[IncidentDetail]:
    async with await get_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute("SELECT * FROM incidents WHERE external_key = %s", (external_key,))
            inc_row = await cur.fetchone()
            if not inc_row:
                return None
            
            await cur.execute("SELECT * FROM incident_events WHERE incident_id = %s ORDER BY created_at DESC", (inc_row['id'],))
            event_rows = await cur.fetchall()
            
            events = [IncidentEvent(**row) for row in event_rows]
            return IncidentDetail(**inc_row, events=events)

async def transition_incident(external_key: str, new_status: str, reason: Optional[str] = None) -> Incident:
    allowed_transitions = {
        'open': ['triaged', 'mitigated', 'closed'],
        'triaged': ['mitigated', 'closed'],
        'mitigated': ['open', 'closed'],
        'closed': ['open']
    }
    
    async with await get_connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                # Read before write
                await cur.execute("SELECT * FROM incidents WHERE external_key = %s FOR UPDATE", (external_key,))
                row = await cur.fetchone()
                if not row:
                    raise DomainError(f"Incident {external_key} not found")
                
                old_status = row['status']
                if new_status not in allowed_transitions.get(old_status, []):
                    raise DomainError(f"Invalid transition from {old_status} to {new_status}")
                
                # Update status
                await cur.execute(
                    "UPDATE incidents SET status = %s, updated_at = NOW() WHERE id = %s RETURNING *",
                    (new_status, row['id'])
                )
                updated_row = await cur.fetchone()
                
                # Log event
                payload = {"from": old_status, "to": new_status}
                if reason:
                    payload["reason"] = reason
                
                await cur.execute(
                    "INSERT INTO incident_events (incident_id, event_type, payload) VALUES (%s, %s, %s)",
                    (row['id'], 'status_changed', json.dumps(payload))
                )
                
                return Incident(**updated_row)

async def triage_incident_service(external_key: str) -> Incident:
    async with await get_connection() as conn:
        async with conn.transaction():
            async with conn.cursor() as cur:
                # Get incident and service
                await cur.execute(
                    """SELECT i.*, s.display_name, s.tier 
                       FROM incidents i JOIN services s ON i.service_id = s.id 
                       WHERE i.external_key = %s FOR UPDATE""", 
                    (external_key,)
                )
                row = await cur.fetchone()
                if not row:
                    raise DomainError(f"Incident {external_key} not found")
                
                # Call LLM
                result = await triage_incident(
                    row['title'], row['description'], row['display_name'], row['tier']
                )
                
                # Update incident
                await cur.execute(
                    """UPDATE incidents SET triage_summary = %s, triage_confidence = %s, severity = %s, 
                       status = 'triaged', updated_at = NOW() WHERE id = %s RETURNING *""",
                    (result.summary, result.confidence, result.severity, row['id'])
                )
                updated_row = await cur.fetchone()
                
                # Log event
                await cur.execute(
                    "INSERT INTO incident_events (incident_id, event_type, payload) VALUES (%s, %s, %s)",
                    (row['id'], 'triaged', json.dumps({
                        "summary": result.summary, 
                        "confidence": result.confidence, 
                        "severity": result.severity
                    }))
                )
                
                return Incident(**updated_row)

async def get_summary() -> List[SummaryItem]:
    async with await get_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute(
                """SELECT s.slug as service_slug, s.display_name, 
                   COUNT(i.id) as incident_count, 
                   COUNT(i.id) FILTER (WHERE i.status = 'open') as open_incidents
                   FROM services s
                   LEFT JOIN incidents i ON s.id = i.service_id
                   GROUP BY s.slug, s.display_name
                   ORDER BY incident_count DESC"""
            )
            rows = await cur.fetchall()
            return [SummaryItem(**row) for row in rows]

async def get_incidents(status: Optional[str] = None, severity: Optional[str] = None, service_slug: Optional[str] = None) -> List[Incident]:
    async with await get_connection() as conn:
        async with conn.cursor() as cur:
            query = "SELECT i.* FROM incidents i JOIN services s ON i.service_id = s.id WHERE 1=1"
            params = []
            if status:
                query += " AND i.status = %s"
                params.append(status)
            if severity:
                query += " AND i.severity = %s"
                params.append(severity)
            if service_slug:
                query += " AND s.slug = %s"
                params.append(service_slug)
            
            await cur.execute(query, params)
            rows = await cur.fetchall()
            return [Incident(**row) for row in rows]
