# Local Deployment Guide

Deploy and run ActionLoop AI locally using Docker Compose for development and testing.

## 🚀 Quick Start

### Prerequisites
```bash
# Check Docker
docker --version    # Should be 20.10+
docker compose version  # Should be 2.0+

# Or use Docker Desktop (includes both)
```

### Start Application
```bash
cd ActionLoop-AI-V2

# Start all services
docker compose --project-directory . -f deployment/compose/docker-compose.yml up -d

# Verify health
curl http://localhost:8000/api/health
```

### Stop Application
```bash
docker compose --project-directory . -f deployment/compose/docker-compose.yml down

# Stop and remove data (clean slate)
docker compose --project-directory . -f deployment/compose/docker-compose.yml down -v
```

---

## 🌐 Access Points

| Service | URL | Purpose |
|---------|-----|---------|
| **Web UI** | http://localhost:8080 | Interactive dashboard |
| **API** | http://localhost:8000 | REST API base |
| **API Docs (Swagger)** | http://localhost:8000/docs | Interactive API explorer |
| **API Docs (ReDoc)** | http://localhost:8000/redoc | Alternative API docs |
| **Health Check** | http://localhost:8000/api/health | Service status |

---

## 👥 Demo Accounts

### Primary Workflow
```
👤 Analyst (proposes analyses):
   analyst@actionloop.local / xKt2X7CCL-wdNSMk7TrXOUN9

👤 Approver (reviews and approves):
   approver@actionloop.local / zeoq9VC9SzcqpV9DBzSa-O34

👤 Admin (system administration):
   admin@actionloop.local / ASpQXEdLtRVdzICrK-PdBOBI
```

### All Available Accounts
See `credentials.local.txt` in repository root for all 11 demo accounts.

---

## 🐳 Services

### Core Services
```
✅ actionloop-api          FastAPI REST API server
✅ actionloop-web          React web UI
✅ actionloop-db           PostgreSQL + pgvector
✅ actionloop-redis        Redis cache & message broker
```

### Worker Services
```
✅ actionloop-worker       Celery worker (background tasks)
✅ actionloop-scheduler    Celery Beat (scheduled jobs)
```

### Utilities
```
✅ actionloop-source-simulator   Test data generation
✅ actionloop-initialize         Database initialization
```

---

## 📋 Docker Compose Commands

```bash
# Start all services
docker compose --project-directory . -f deployment/compose/docker-compose.yml up -d

# View real-time logs
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs -f

# View logs for specific service
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs -f api
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs -f web
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs -f db

# Check service status
docker compose --project-directory . -f deployment/compose/docker-compose.yml ps

# Restart services
docker compose --project-directory . -f deployment/compose/docker-compose.yml restart
docker compose --project-directory . -f deployment/compose/docker-compose.yml restart api  # Restart one service

# Stop all services (keep data)
docker compose --project-directory . -f deployment/compose/docker-compose.yml stop

# Stop and remove containers (keep data)
docker compose --project-directory . -f deployment/compose/docker-compose.yml down

# Stop and remove everything (delete data)
docker compose --project-directory . -f deployment/compose/docker-compose.yml down -v

# View service configuration
docker compose --project-directory . -f deployment/compose/docker-compose.yml config

# Validate docker-compose.yml
docker compose --project-directory . -f deployment/compose/docker-compose.yml config --quiet
```

---

## 🔧 Database Access

### PostgreSQL Connection
```bash
# Using psql (requires PostgreSQL client)
psql -h localhost -U actionloop -d actionloop

# From Docker container
docker compose --project-directory . -f deployment/compose/docker-compose.yml exec db psql -U actionloop -d actionloop

# Common queries
SELECT * FROM analyses;
SELECT * FROM users;
```

### Redis Connection
```bash
# Using redis-cli (requires Redis client)
redis-cli

# From Docker container
docker compose --project-directory . -f deployment/compose/docker-compose.yml exec redis redis-cli

# Common commands
PING                  # Test connection
DBSIZE               # Number of keys
FLUSHDB              # Clear database
```

---

## 🛠️ Troubleshooting

### Services won't start
```bash
# Check logs
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs

# Verify ports are available
lsof -i :8000  # Check port 8000
lsof -i :8080  # Check port 8080
lsof -i :5432  # Check port 5432
lsof -i :6379  # Check port 6379

# Kill process using port
kill -9 <PID>
```

### Database connection issues
```bash
# Restart database
docker compose --project-directory . -f deployment/compose/docker-compose.yml restart db

# Check database logs
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs db

# Reset database
docker compose --project-directory . -f deployment/compose/docker-compose.yml down -v
docker compose --project-directory . -f deployment/compose/docker-compose.yml up -d
```

### API not responding
```bash
# Check API logs
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs -f api

# Test API directly
docker compose --project-directory . -f deployment/compose/docker-compose.yml exec -T api curl http://localhost:8000/api/health

# Restart API
docker compose --project-directory . -f deployment/compose/docker-compose.yml restart api
```

### Memory issues
```bash
# Check Docker resource usage
docker stats

# Increase Docker memory limit:
# macOS: Docker Desktop → Preferences → Resources
# Windows: Docker Desktop → Settings → Resources
# Linux: Adjust Docker daemon configuration
```

---

## 📊 Data Persistence

### Volumes
Data is stored in Docker volumes:
```bash
# List volumes
docker volume ls

# Inspect volume
docker volume inspect actionloop_ai_unified_pgdata
docker volume inspect actionloop_ai_unified_redisdata
docker volume inspect actionloop_ai_unified_appdata

# Remove volumes (delete data)
docker volume rm actionloop_ai_unified_pgdata
docker volume rm actionloop_ai_unified_redisdata
docker volume rm actionloop_ai_unified_appdata
```

### Backup Data
```bash
# Backup PostgreSQL
docker compose --project-directory . -f deployment/compose/docker-compose.yml exec db pg_dump -U actionloop actionloop > backup.sql

# Restore PostgreSQL
docker compose --project-directory . -f deployment/compose/docker-compose.yml exec -T db psql -U actionloop actionloop < backup.sql
```

---

## 🔄 Development Workflow

### Code Changes

**Backend (Python/FastAPI):**
```bash
# Edit code in apps/api/
# Changes are auto-reloaded (see docker-compose.yml volumes)
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs -f api  # Watch for changes

# If not auto-reloading:
docker compose --project-directory . -f deployment/compose/docker-compose.yml restart api
```

**Frontend (React/TypeScript):**
```bash
# Edit code in apps/web/
# Changes trigger rebuild (npm run dev watches)
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs -f web  # Watch for build

# If not updating:
docker compose --project-directory . -f deployment/compose/docker-compose.yml restart web
```

**Database (Alembic migrations):**
```bash
# Create migration
docker compose --project-directory . -f deployment/compose/docker-compose.yml exec -T api alembic revision --autogenerate -m "description"

# Apply migrations
docker compose --project-directory . -f deployment/compose/docker-compose.yml exec -T api alembic upgrade head

# Check migration status
docker compose --project-directory . -f deployment/compose/docker-compose.yml exec -T api alembic current
```

### Testing

```bash
# Run tests in container
docker compose --project-directory . -f deployment/compose/docker-compose.yml exec api pytest

# Run specific test
docker compose --project-directory . -f deployment/compose/docker-compose.yml exec api pytest tests/test_health.py

# Run with coverage
docker compose --project-directory . -f deployment/compose/docker-compose.yml exec api pytest --cov

# Run frontend tests
docker compose --project-directory . -f deployment/compose/docker-compose.yml exec web npm test
```

---

## 🌍 Environment Variables

Configuration in `.env` file:

```bash
# Database
DATABASE_URL=postgresql://actionloop:actionloop@db:5432/actionloop

# Redis
REDIS_URL=redis://redis:6379/0

# API
API_HOST=0.0.0.0
API_PORT=8000
API_DEBUG=true

# Frontend
REACT_APP_API_URL=http://localhost:8000

# Data
DATA_MODE=synthetic  # synthetic, mixed, real
SEED_SYNTHETIC=true
```

Modify `.env` and restart services:
```bash
docker compose --project-directory . -f deployment/compose/docker-compose.yml restart api
docker compose --project-directory . -f deployment/compose/docker-compose.yml restart web
```

---

## 📈 Monitoring

### Real-time Metrics
```bash
# Docker resource usage
docker stats

# Service status
docker compose --project-directory . -f deployment/compose/docker-compose.yml ps

# Network traffic
docker network inspect actionloop_ai_unified_default
```

### Logs
```bash
# All services
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs

# Follow logs
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs -f

# Tail last 100 lines
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs --tail=100

# Specific time range
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs --since 10m
docker compose --project-directory . -f deployment/compose/docker-compose.yml logs --until 5m
```

---

## 🚀 Performance Tips

### Optimize Resource Usage
```bash
# Limit memory per service (in docker-compose.yml)
services:
  api:
    deploy:
      resources:
        limits:
          memory: 512M
```

### Speed Up Builds
```bash
# Use BuildKit
export DOCKER_BUILDKIT=1
docker compose --project-directory . -f deployment/compose/docker-compose.yml build
```

### Cache Optimization
```bash
# Clear Docker cache
docker system prune

# Remove unused images
docker image prune -a
```

---

## 🔐 Security Notes

For local development only:
- Credentials are hardcoded demo accounts
- No SSL/TLS (plain HTTP)
- Database exposed locally
- Not suitable for production use

For production, see deployment guides for your platform.

---

## ❓ Common Issues

| Issue | Solution |
|-------|----------|
| "Port already in use" | Kill process: `lsof -i :8000 \| grep -v COMMAND \| awk '{print $2}' \| xargs kill` |
| "Docker daemon not running" | Start Docker Desktop or Docker daemon |
| "Cannot connect to database" | Check DB logs: `docker compose --project-directory . -f deployment/compose/docker-compose.yml logs db` |
| "Frontend not updating" | Clear browser cache and restart: `docker compose --project-directory . -f deployment/compose/docker-compose.yml restart web` |
| "API returning 500 errors" | Check API logs: `docker compose --project-directory . -f deployment/compose/docker-compose.yml logs -f api` |
| "Out of disk space" | Clean up: `docker system prune -a` |

---

## 🔗 Related

- [docs/README.md](../README.md) - Documentation hub
- [docker-compose.yml](../../deployment/compose/docker-compose.yml) - Service configuration
- [.env.example](../../.env.example) - Environment template
- [credentials.local.txt](../../credentials.local.txt) - Demo accounts

