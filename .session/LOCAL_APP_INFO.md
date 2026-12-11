# ActionLoop AI - Local Deployment ✅

**Started:** 2026-12-10 11:54 AM
**Status:** All services healthy and running

## 🌐 Application URLs

| Service | URL | Status |
|---------|-----|--------|
| **Web Application** | http://localhost:8080 | ✅ Running |
| **API** | http://localhost:8000 | ✅ Healthy |
| **API Docs** | http://localhost:8000/docs | ✅ Available |
| **Redis** | localhost:6379 | ✅ Running |
| **PostgreSQL** | localhost:5432 | ✅ Running |

---

## 👥 Demo Accounts

Use any of these to log in to the web application:

### Primary Workflow Accounts
```
👤 Analyst (proposes analyses):
   Email: analyst@actionloop.local
   Password: xKt2X7CCL-wdNSMk7TrXOUN9

👤 Approver (approves proposals):
   Email: approver@actionloop.local
   Password: zeoq9VC9SzcqpV9DBzSa-O34

👤 Admin (system administration):
   Email: admin@actionloop.local
   Password: ASpQXEdLtRVdzICrK-PdBOBI
```

### Additional Test Accounts
```
📋 Manager: manager@actionloop.local / p3I3fS4Qq0XJSAv48OyQIpQa
👔 Executive: executive@actionloop.local / rU3TEwb9RVBkQe0MkjRjpEP_
👨‍⚖️ Auditor: auditor@actionloop.local / noDpTM_eyBfcryD62Xuo2xgG
🏭 Factory: factory@actionloop.local / lhokzBM5ewUdztDFcWJHacWK
❤️ Care: care@actionloop.local / 2_i0ikO09NbgqslKrIB6R_Fn
👨‍💼 HR: hr@actionloop.local / D0J1Kof1CuHcti13Agm_dBL-

🔍 Reviewers (use different machines/browsers):
   Reviewer 1: reviewer1@actionloop.local / RR7xseX132SuuwBthQLDwWOr
   Reviewer 2: reviewer2@actionloop.local / EE-kHWm18VVRI5JgOaYZ4-wD
```

---

## 🐳 Docker Services

All running and healthy:

```
✅ actionloop_ai_unified-api-1          (API Server)              Port 8000
✅ actionloop_ai_unified-web-1          (Web UI)                  Port 8080
✅ actionloop_ai_unified-db-1           (PostgreSQL + pgvector)   Port 5432
✅ actionloop_ai_unified-redis-1        (Redis Cache)             Port 6379
✅ actionloop_ai_unified-worker-1       (Celery Worker)
✅ actionloop_ai_unified-scheduler-1    (Celery Beat Scheduler)
✅ actionloop_ai_unified-source-simulator-1 (Test Data)
```

---

## 🚀 Quick Start

1. **Open Web App**
   ```
   http://localhost:8080
   ```

2. **Login with Demo Account**
   - Email: `analyst@actionloop.local`
   - Password: `xKt2X7CCL-wdNSMk7TrXOUN9`

3. **Explore API**
   ```
   http://localhost:8000/docs
   ```

4. **Check Health**
   ```bash
   curl http://localhost:8000/api/health
   ```

---

## 📋 Useful Commands

```bash
# View logs
docker-compose logs -f [service-name]

# View specific service logs
docker-compose logs -f api
docker-compose logs -f web

# Check services
docker-compose ps

# Stop all services
docker-compose down

# Stop and remove data (clean slate)
docker-compose down -v

# Restart
docker-compose restart
```

---

## 🔧 Database Access

**PostgreSQL Connection:**
```bash
psql -h localhost -U actionloop -d actionloop
```

**Redis CLI:**
```bash
redis-cli
```

---

## ✨ What's Running

- **FastAPI Backend** - REST API with health checks, task management, analysis workflows
- **React Web UI** - Interactive dashboard for proposing and approving analyses
- **PostgreSQL + pgvector** - Database with vector support for embeddings
- **Redis** - Cache and message broker for async tasks
- **Celery Worker** - Background task processor
- **Celery Beat** - Scheduled task runner
- **Source Simulator** - Test data generation for demos

---

## ⚠️ Notes

- All credentials are locally generated demo accounts
- Data is stored in Docker volumes and persists across restarts
- To reset: `docker-compose down -v && docker-compose up -d`
- Synthetic data mode is enabled (no external model calls)

---

## 🛑 To Stop

```bash
docker-compose down
```

All containers will stop but data persists in volumes.
