# Architecture Overview

ActionLoop AI is a distributed system designed for scalability, reliability, and maintainability.

## 🏗️ System Components

### Frontend
- **React.js** - Interactive web UI
- **TypeScript** - Type-safe frontend code
- **Responsive Design** - Works on desktop/mobile

### Backend
- **FastAPI** - High-performance REST API
- **Python 3.13** - Latest Python version
- **Async/Await** - Concurrent request handling

### Task Processing
- **Celery** - Distributed task queue
- **Celery Beat** - Job scheduling
- **Redis** - Message broker

### Data Storage
- **PostgreSQL** - Primary database
- **pgvector** - Vector embeddings
- **Redis** - Caching & sessions

### Utilities
- **Docker Compose** - Local orchestration
- **GitHub Actions** - CI/CD workflows
- **Let's Encrypt** - SSL/TLS certificates

---

## 📊 Architecture Diagram

```
┌─────────────────────────────────────────────────┐
│                   Web Browser                    │
└────────────────────┬────────────────────────────┘
                     │ HTTPS
         ┌───────────▼──────────┐
         │   React Web UI       │
         │   (Port 8080)        │
         └───────────┬──────────┘
                     │ REST API
    ┌────────────────▼─────────────────┐
    │     FastAPI Backend             │
    │     (Port 8000)                 │
    │                                 │
    │  ┌────────────────────────────┐ │
    │  │  Request Handlers          │ │
    │  │  - Analyses               │ │
    │  │  - Users                  │ │
    │  │  - Reports                │ │
    │  └───────────┬────────────────┘ │
    │              │                   │
    └──────────────┼───────────────────┘
                   │
         ┌─────────┼─────────┐
         │         │         │
    ┌────▼────┐ ┌─▼──┐ ┌───▼────┐
    │PostgreSQL│ │Redis│ │Celery  │
    │Database  │ │Cache │ │Tasks   │
    │  5432    │ │6379  │ └───┬────┘
    └──────────┘ └─────┘     │
                             │
                    ┌────────▼────────┐
                    │  Worker Pool    │
                    │  (Celery)       │
                    │                 │
                    │  ┌───────────┐  │
                    │  │ Task 1    │  │
                    │  ├───────────┤  │
                    │  │ Task 2    │  │
                    │  ├───────────┤  │
                    │  │ Scheduler │  │
                    │  └───────────┘  │
                    └─────────────────┘
```

---

## 🔄 Data Flow

### Analysis Workflow

```
1. User Proposes
   ├─ Web UI submits form
   └─ API creates analysis record

2. API Processing
   ├─ Validates input
   ├─ Stores to PostgreSQL
   └─ Enqueues background task

3. Background Processing
   ├─ Celery Worker picks up task
   ├─ Processes analysis
   ├─ Stores results
   └─ Updates status

4. User Reviews
   ├─ Web UI polls API for updates
   ├─ Displays results
   └─ User approves/rejects

5. Final Action
   └─ Archive or escalate
```

---

## 🗂️ Directory Structure

```
ActionLoop-AI-V2/
│
├── apps/                       # Application services
│   ├── api/                   # FastAPI backend
│   │   ├── main.py           # App entry point
│   │   ├── routes/           # API endpoints
│   │   ├── models/           # Data models
│   │   ├── services/         # Business logic
│   │   └── database/         # DB operations
│   │
│   ├── web/                  # React frontend
│   │   ├── src/
│   │   │   ├── components/   # React components
│   │   │   ├── pages/        # Page components
│   │   │   └── services/     # API client
│   │   └── public/
│   │
│   ├── worker/               # Celery tasks
│   │   ├── tasks/            # Task definitions
│   │   └── config.py         # Celery config
│   │
│   └── simulator/            # Test data generator
│       └── generate.py       # Data generation
│
├── config/                    # Configuration
│   ├── settings.py           # App settings
│   └── database.py           # DB config
│
├── docs/                      # Documentation
│   ├── deployment/           # Cloud deployment guides
│   ├── guides/               # How-to guides
│   ├── api/                  # API documentation
│   └── architecture/         # System design
│
├── infrastructure/           # Infrastructure as Code
│   ├── terraform/           # Terraform configs
│   └── scripts/             # Setup scripts
│
├── scripts/                  # Utility scripts
│   ├── setup_oci_secrets.sh # OCI secrets setup
│   └── ...
│
├── .github/
│   └── workflows/           # CI/CD pipelines
│       ├── deploy-oci-cloud.yml
│       ├── deploy-azure.yml
│       └── tests.yml
│
├── docker-compose.yml       # Local orchestration
├── docker-compose.prod.yml  # Production compose
└── README.md                # Main documentation
```

---

## 🔗 Service Communication

### Synchronous (HTTP/REST)
```
Web UI ◄──────► FastAPI Backend
         JSON/REST
```

### Asynchronous (Message Queue)
```
FastAPI ──► Redis ──► Celery Workers
   │            │
   │            └──► PostgreSQL
   │
   └──► Redis (Cache)
```

### Database
```
API ◄─────► PostgreSQL
            (pgvector)
            
Workers ◄──► PostgreSQL
```

---

## 🔐 Security Layers

### Authentication
```
1. User Login
   └─ Email + Password
   
2. JWT Generation
   └─ Signed token (expires in 24h)

3. Protected Endpoints
   └─ Authorization header required
```

### Database
```
- Encrypted connections (SSL/TLS)
- Strong user authentication
- Role-based access control
- Parameterized queries (SQL injection prevention)
```

### API
```
- Rate limiting
- Input validation
- CORS configuration
- Secure headers
```

---

## ⚙️ Deployment Options

### Local (Development)
```
Docker Compose ─► Containers
                 (All in one machine)
```

### OCI (Production)
```
GitHub Actions ─► OCI Compute
                  OCI Registry
                  OCI Database
                  OCI Storage
```

### Azure (Learning)
```
GitHub Actions ─► Azure App Service
                  Azure Database
                  Azure Storage
```

### AWS (Enterprise)
```
GitHub Actions ─► EC2 Instances
                  RDS Database
                  ElastiCache
                  S3 Storage
```

---

## 🚀 Scalability

### Horizontal Scaling
```
Load Balancer
    │
    ├─► API Instance 1
    ├─► API Instance 2
    └─► API Instance 3
    
    └─► Shared PostgreSQL
    └─► Shared Redis
```

### Worker Scaling
```
Redis Queue
    │
    ├─► Celery Worker 1
    ├─► Celery Worker 2
    ├─► Celery Worker 3
    └─► Celery Worker N
```

### Database Scaling
```
PostgreSQL Primary
    │
    ├─► Read Replica 1
    ├─► Read Replica 2
    └─► Read Replica N
```

---

## 📈 Performance Characteristics

### API Latency
- Health check: < 10ms
- Simple query: < 50ms
- Complex query: < 500ms

### Throughput
- Requests/second: Limited by hardware
- Concurrent connections: 1000+

### Scalability
- Vertical: Up to 128 GB RAM (single machine)
- Horizontal: Unlimited (multiple instances)

---

## 🛠️ Technology Stack

| Layer | Technology | Purpose |
|-------|-----------|---------|
| **Frontend** | React.js | UI |
| **Backend** | FastAPI | REST API |
| **Task Queue** | Celery + Redis | Async tasks |
| **Database** | PostgreSQL + pgvector | Data storage |
| **Cache** | Redis | Performance |
| **Containerization** | Docker | Deployment |
| **Orchestration** | Docker Compose | Local dev |
| **CI/CD** | GitHub Actions | Automation |
| **Infrastructure** | OCI/Azure/AWS | Cloud hosting |

---

## 📊 Performance Monitoring

### Metrics to Track
- API response times
- Database query times
- Worker queue size
- Error rates
- Resource utilization

### Tools
- Docker stats: `docker stats`
- Application logs: `docker-compose logs`
- Database monitoring: PostgreSQL native
- Celery monitoring: Flower (if installed)

---

## 🔄 Deployment Pipeline

```
1. Code Push
   ├─ GitHub webhook triggers
   └─ GitHub Actions workflow starts

2. Build Phase
   ├─ Run tests
   ├─ Build Docker images
   └─ Run linters

3. Registry Phase
   ├─ Push images to registry
   └─ Tag with commit SHA

4. Deploy Phase
   ├─ Create/update infrastructure
   ├─ Pull images from registry
   ├─ Start containers
   └─ Run health checks

5. Monitoring
   ├─ Track metrics
   ├─ Alert on issues
   └─ Log all activity
```

---

## 🔗 Related

- [docs/README.md](../README.md) - Documentation hub
- [.github/workflows/](../../.github/workflows/) - CI/CD workflows
- [docker-compose.yml](../../docker-compose.yml) - Local setup
- [apps/](../../apps/) - Source code

