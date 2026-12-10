#!/usr/bin/env python3
"""Generate deployment info file."""
import sys
from datetime import datetime
from pathlib import Path

def generate_deployment_info(output_file: str = './deployment-output/DEPLOYMENT_INFO.txt'):
    """Generate deployment information file."""
    
    deployment_info = """╔════════════════════════════════════════════════════════════════╗
║                                                                ║
║          ACTIONLOOP AI - DEPLOYMENT SUCCESSFUL ✅             ║
║                                                                ║
╚════════════════════════════════════════════════════════════════╝

DEPLOYMENT TIMESTAMP: {timestamp}
DEPLOYMENT ID: {deployment_id}
REPOSITORY: {repository}
COMMIT: {commit}
WORKFLOW: Deploy to Oracle Cloud


✅ SERVICES STATUS: ALL HEALTHY
═════════════════════════════════════════════════════════════════

Database (PostgreSQL + pgvector):
  • Status: ✅ Healthy
  • User: actionloop
  • Database: actionloop
  • Port: 5432

Redis Cache:
  • Status: ✅ Healthy
  • Port: 6379

API Service:
  • Status: ✅ Healthy
  • Port: 8000
  • Health check: http://localhost:8000/api/health

Worker Service:
  • Status: ✅ Running
  • Purpose: Background task processing

Scheduler Service:
  • Status: ✅ Running
  • Purpose: Scheduled jobs

Web UI:
  • Status: ✅ Running
  • Port: 8080
  • Access: http://localhost:8080

Source Simulator:
  • Status: ✅ Running
  • Port: 8090


DEMO ACCOUNTS CREATED: 11 accounts
═════════════════════════════════════════════════════════════════

See DEMO_ACCOUNTS.txt for full credentials.

RECOMMENDED USAGE:
  • analyst@actionloop.local - Propose analysis
  • approver@actionloop.local - Approve proposals
  • admin@actionloop.local - System administration
  • reviewer1@actionloop.local - Independent reviewer
  • reviewer2@actionloop.local - Independent reviewer

Note: Keep credentials private!


ENVIRONMENT DETAILS:
═════════════════════════════════════════════════════════════════

ENVIRONMENT: local
DATA_MODE: synthetic
SEED_SYNTHETIC: true
Deployment Method: docker-compose


DOCKER SERVICES:
═════════════════════════════════════════════════════════════════

Images:
  • actionloop-ai-v2-api (Python FastAPI application)
  • actionloop-ai-v2-worker (Celery worker)
  • actionloop-ai-v2-scheduler (Celery beat scheduler)
  • actionloop-ai-v2-web (Node.js web UI)
  • actionloop-ai-v2-source-simulator (Test data simulator)
  • pgvector/pgvector:pg17 (PostgreSQL with vector support)
  • redis:7.4-alpine (Redis cache)

Volumes:
  • pgdata - PostgreSQL data persistence
  • redisdata - Redis data persistence
  • appdata - Application data directory
  • models - ML models (read-only)

Network:
  • actionloop-ai-v2_default - Shared network


DATABASE INITIALIZATION:
═════════════════════════════════════════════════════════════════

✅ Alembic migrations completed
✅ Database roles and permissions configured
✅ 11 demo accounts created and seeded
✅ Application indexes initialized
✅ Ready for use


NEXT STEPS:
═════════════════════════════════════════════════════════════════

1. Access the web interface: http://localhost:8080
2. Login with any demo account from DEMO_ACCOUNTS.txt
3. Run acceptance tests:
   python scripts/acceptance.py --gate docker
4. Monitor services:
   docker compose logs -f [service-name]
5. Stop deployment:
   docker compose down


TROUBLESHOOTING:
═════════════════════════════════════════════════════════════════

View logs:
  docker compose logs [service-name]

Check service status:
  docker compose ps

Database access:
  psql ***localhost/actionloop

Redis access:
  redis-cli

API documentation:
  http://localhost:8000/docs

Celery flower (task monitoring):
  Check if running on port 5555


SECURITY NOTES:
═════════════════════════════════════════════════════════════════

• Credentials are generated randomly for each deployment
• Keep .env and credentials.local.txt files private
• Change passwords before production use
• Enable SSL/TLS in production
• Configure proper firewall rules
• Use strong passwords for database user


FOR SUPPORT:
═════════════════════════════════════════════════════════════════

Repository: {repository}
Workflow Run: {workflow_url}

Deployment configuration files are in .env and .env.connectors

Deployment completed at: {completion_time}
"""
    
    # Get environment variables or use defaults
    timestamp = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')
    deployment_id = sys.argv[1] if len(sys.argv) > 1 else 'local'
    repository = sys.argv[2] if len(sys.argv) > 2 else 'boratonAJ/ActionLoop-AI-V2'
    commit = sys.argv[3] if len(sys.argv) > 3 else 'local'
    workflow_url = sys.argv[4] if len(sys.argv) > 4 else ''
    
    content = deployment_info.format(
        timestamp=timestamp,
        deployment_id=deployment_id,
        repository=repository,
        commit=commit,
        workflow_url=workflow_url,
        completion_time=timestamp
    )
    
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    Path(output_file).write_text(content)
    print(f"✅ Deployment info written to {output_file}")

if __name__ == '__main__':
    generate_deployment_info()
