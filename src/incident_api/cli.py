import asyncio
import argparse
import uvicorn
import sys
from . import db, service, models
from .config import settings

async def run_init_db():
    await db.init_db()
    print("Database initialized.")

async def run_register_service(slug, name, tier):
    svc = await service.create_service(models.ServiceCreate(slug=slug, display_name=name, tier=tier))
    print(f"Registered service: {svc.display_name} ({svc.slug})")

async def run_create_incident(key, service, title, desc, severity):
    try:
        inc = await service.create_incident(models.IncidentCreate(
            external_key=key, service_slug=service, title=title, description=desc, severity=severity or "medium"
        ))
        print(f"Created incident: {inc.external_key} (Status: {inc.status})")
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)

async def run_triage(key):
    try:
        inc = await service.triage_incident_service(key)
        print(f"Triaged incident {key}: Severity={inc.severity}, Status={inc.status}")
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)

async def run_transition(key, status, reason):
    try:
        inc = await service.transition_incident(key, status, reason)
        print(f"Transitioned {key} to {status}")
    except Exception as e:
        print(f"Error: {e}", file=sys.stderr)

async def run_summary():
    summary = await service.get_summary()
    print(f"{'Service':<20} {'Total':<10} {'Open':<10}")
    print("-" * 40)
    for s in summary:
        print(f"{s.display_name:<20} {s.incident_count:<10} {s.open_incidents:<10}")

async def run_simulate():
    print("Running simulation...")
    await db.init_db()
    
    # Register services
    await run_register_service("auth-api", "Authentication API", 1)
    await run_register_service("payment-gw", "Payment Gateway", 2)
    
    # Create incidents
    await run_create_incident("INC-1", "auth-api", "Login loop", "Users cannot log in", "critical")
    await run_create_incident("INC-2", "payment-gw", "Slow responses", "Checkout is slow", "medium")
    
    # Triage
    await run_triage("INC-1")
    await run_triage("INC-2")
    
    # Transitions
    await run_transition("INC-1", "mitigated", "Deployed hotfix")
    await run_transition("INC-2", "closed", "Transient issue")
    
    # Invalid transition (closed -> triaged)
    print("Testing invalid transition (INC-2 closed -> triaged)...")
    await run_transition("INC-2", "triaged", "Should fail")
    
    print("\nFinal Summary:")
    await run_summary()

def main():
    parser = argparse.ArgumentParser(description="Incident API CLI")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("init-db")
    
    reg_parser = subparsers.add_parser("register-service")
    reg_parser.add_argument("--slug", required=True)
    reg_parser.add_argument("--name", required=True)
    reg_parser.add_argument("--tier", type=int, required=True)
    
    inc_parser = subparsers.add_parser("create-incident")
    inc_parser.add_argument("--key", required=True)
    inc_parser.add_argument("--service", required=True)
    inc_parser.add_argument("--title", required=True)
    inc_parser.add_argument("--description", required=True)
    inc_parser.add_argument("--severity")
    
    triage_parser = subparsers.add_parser("triage")
    triage_parser.add_argument("--key", required=True)
    
    trans_parser = subparsers.add_parser("transition")
    trans_parser.add_argument("--key", required=True)
    trans_parser.add_argument("--status", required=True)
    trans_parser.add_argument("--reason")
    
    subparsers.add_parser("summary")
    subparsers.add_parser("simulate")
    
    serve_parser = subparsers.add_parser("serve")
    serve_parser.add_argument("--host", default=settings.API_HOST)
    serve_parser.add_argument("--port", type=int, default=settings.API_PORT)

    args = parser.parse_args()

    if args.command == "init-db":
        asyncio.run(run_init_db())
    elif args.command == "register-service":
        asyncio.run(run_register_service(args.slug, args.name, args.tier))
    elif args.command == "create-incident":
        asyncio.run(run_create_incident(args.key, args.service, args.title, args.description, args.severity))
    elif args.command == "triage":
        asyncio.run(run_triage(args.key))
    elif args.command == "transition":
        asyncio.run(run_transition(args.key, args.status, args.reason))
    elif args.command == "summary":
        asyncio.run(run_summary())
    elif args.command == "simulate":
        asyncio.run(run_simulate())
    elif args.command == "serve":
        uvicorn.run("incident_api.api:app", host=args.host, port=args.port)
    else:
        parser.print_help()

if __name__ == "__main__":
    main()
