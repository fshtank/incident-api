import psycopg
from psycopg.rows import dict_row
from .config import settings
import logging

logger = logging.getLogger(__name__)

async def get_connection():
    return await psycopg.AsyncConnection.connect(
        settings.DATABASE_URL,
        row_factory=dict_row
    )

async def init_db():
    async with await get_connection() as conn:
        async with conn.cursor() as cur:
            # Services table
            await cur.execute("""
                CREATE TABLE IF NOT EXISTS services (
                    id SERIAL PRIMARY KEY,
                    slug VARCHAR(64) NOT NULL UNIQUE,
                    display_name VARCHAR(128) NOT NULL,
                    tier SMALLINT NOT NULL CHECK (tier BETWEEN 1 AND 5),
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
            """)
            
            # Incidents table
            await cur.execute("""
                CREATE TABLE IF NOT EXISTS incidents (
                    id SERIAL PRIMARY KEY,
                    external_key VARCHAR(64) NOT NULL UNIQUE,
                    service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE RESTRICT,
                    title VARCHAR(200) NOT NULL,
                    description TEXT NOT NULL,
                    severity VARCHAR(16) NOT NULL CHECK (severity IN ('low', 'medium', 'high', 'critical')),
                    status VARCHAR(16) NOT NULL CHECK (status IN ('open', 'triaged', 'mitigated', 'closed')),
                    triage_summary TEXT,
                    triage_confidence NUMERIC(4,3) CHECK (triage_confidence BETWEEN 0 AND 1),
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
                    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
            """)
            
            # Incident Events table
            await cur.execute("""
                CREATE TABLE IF NOT EXISTS incident_events (
                    id SERIAL PRIMARY KEY,
                    incident_id INTEGER NOT NULL REFERENCES incidents(id) ON DELETE CASCADE,
                    event_type VARCHAR(32) NOT NULL,
                    payload JSONB NOT NULL DEFAULT '{}'::jsonb,
                    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
                );
            """)
            
            # Indexes
            await cur.execute("CREATE INDEX IF NOT EXISTS idx_incidents_service_status ON incidents (service_id, status);")
            await cur.execute("CREATE INDEX IF NOT EXISTS idx_incident_events_incident_id ON incident_events (incident_id, created_at DESC);")
            
            await conn.commit()
            logger.info("Database schema initialized successfully.")
