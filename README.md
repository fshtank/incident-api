# Incident API

Incident Triage Backend for managing technical incidents.

## Setup

1. **Install `uv`**
   Ensure you have the `uv` package manager installed.

2. **Start the Infrastructure**
   Start the database and other dependencies using Docker Compose:
   ```bash
   cd ../incident-infra
   docker compose -f incident-docker-compose.yml up -d
   ```

3. **Install Dependencies**
   ```bash
   uv sync
   ```

4. **Configure Environment**
   Configure your environment variables for PostgreSQL and your LLM provider.

5. **Initialize the Database**
   Set up the database schema:
   ```bash
   uv run incident-api init-db
   ```

## Running the Application

To start the FastAPI application, run:
```bash
uv run incident-api serve
```

Once the server is running, you can access the interactive API documentation (Swagger UI) at:
`http://localhost:8000/docs`
