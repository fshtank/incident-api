import pytest
import asyncio
from incident_api.db import init_db
from incident_api.config import settings
import os

# Override database URL for tests to avoid wiping prod data
os.environ["DATABASE_URL"] = "postgresql://postgres:secret@localhost:5432/incident_ledger_test"

@pytest.fixture(scope="session", autouse=True)
async def setup_database():
    # Re-import settings to pick up the env var
    import importlib
    import incident_api.config
    importlib.reload(incident_api.config)
    
    await init_db()
    yield

@pytest.fixture(autouse=True)
async def clean_database():
    from incident_api.db import get_connection
    async with await get_connection() as conn:
        async with conn.cursor() as cur:
            await cur.execute("TRUNCATE services, incidents, incident_events CASCADE")
            await conn.commit()
    yield
