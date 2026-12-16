# ActionLoop AI - Documentation Hub

Welcome to the ActionLoop AI documentation. This directory contains all guides, deployment information, and API documentation.

## 📋 Quick Navigation

- [Native launcher and upgrades](deployment/NATIVE.md)
- [AWS Learner Lab](deployment/AWS_LEARNER_LAB.md)
- [Manager’s workload case](guides/WORKLOAD_CASE.md)

### 🚀 Getting Started
- **[START_HERE.md](../START_HERE.md)** - Begin here if new to the project
- **[Local Setup](#local-setup)** - Run locally with Docker Compose
- **[Deployment Guide](#deployment-guides)** - Deploy to cloud platforms

### 📚 Documentation Structure

```
docs/
├── README.md                 (this file)
├── deployment/              (deployment guides for all platforms)
│   ├── LOCAL.md
│   ├── OCI.md
│   ├── AZURE.md
│   └── AWS.md
├── guides/                  (feature guides and how-tos)
│   ├── QUICKSTART.md
│   ├── CONFIGURATION.md
│   └── TROUBLESHOOTING.md
├── api/                     (API documentation)
│   └── README.md
└── architecture/            (system design)
    └── README.md
```

---

## 🏃 Quick Start (Local)

### Prerequisites
- Docker & Docker Compose
- Git

### Start Application
```bash
# Clone repository
git clone https://github.com/boratonAJ/ActionLoop-AI-V2.git
cd ActionLoop-AI-V2

# Start services
docker-compose up -d

# Verify health
curl http://localhost:8000/api/health
```

### Access Points
| Service | URL |
|---------|-----|
| Web UI | http://localhost:8080 |
| API | http://localhost:8000 |
| API Docs | http://localhost:8080/api/docs |

### Demo Login
```
Email:    analyst@actionloop.local
Use the credentials generated privately for the current installation.
```

See [docs/deployment/LOCAL.md](deployment/LOCAL.md) for full local setup guide.

---

## ☁️ Deployment Guides

### Oracle Cloud (OCI)
**Production-ready deployment to OCI with public access**
- [OCI Deployment Guide](deployment/OCI.md)
- [Secrets Setup](deployment/OCI-SECRETS.md)
- Status: ✅ Production Ready

### Microsoft Azure (Students)
**Deploy using Azure for Students subscription**
- [Azure Deployment Guide](deployment/AZURE.md)
- Status: ✅ Available

### AWS (EC2)
**Deploy to Amazon EC2**
- [AWS EC2 Deployment Guide](deployment/AWS.md)
- Status: ✅ Available

### Comparison
| Platform | Setup Complexity | Cost | Public URL | SSL/TLS | Recommendation |
|----------|------------------|------|-----------|---------|-----------------|
| **Local** | ⭐ Easy | Free | No | No | Dev/Testing |
| **OCI** | ⭐⭐⭐ Medium | Free Tier | ✅ Yes | ✅ Yes | Production |
| **Azure** | ⭐⭐ Easy | Student Free | ✅ Yes | ✅ Yes | Learning |
| **AWS** | ⭐⭐⭐ Medium | Paid | ✅ Yes | ✅ Yes | Enterprise |

---

## 📖 Feature Guides

### Configuration
Learn how to configure the application for your environment.
- [Configuration Guide](deployment/NATIVE.md)
- Environment variables
- Database setup
- Cache configuration

### Troubleshooting
Common issues and solutions.
- [Troubleshooting Guide](guides/TROUBLESHOOTING.md)
- Container issues
- Database problems
- Network connectivity

### Advanced
- [Growth & Upgrade Guide](../.archive/GROWTH_UPGRADE_GUIDE.md)
- [Architecture Overview](architecture/README.md)

---

## 🔌 API Documentation

The ActionLoop API provides RESTful endpoints for analysis workflows.

**Live API Documentation:**
- Swagger UI: `http://localhost:8080/api/docs`
- ReDoc: `http://localhost:8000/redoc`

**Key Endpoints:**
```
POST   /api/analyses          - Create analysis proposal
GET    /api/analyses          - List analyses
GET    /api/analyses/{id}     - Get analysis details
POST   /api/analyses/{id}/approve  - Approve proposal
GET    /api/health            - Health check
```

See [docs/api/README.md](api/README.md) for full API reference.

---

## 🏗️ Architecture

### System Overview
The ActionLoop AI system consists of:

**Backend Services:**
- **API Server** (FastAPI) - REST API and task management
- **Worker** (Celery) - Background task processing
- **Scheduler** (Celery Beat) - Scheduled job execution

**Data Layer:**
- **PostgreSQL** - Primary database with pgvector
- **Redis** - Cache and message broker

**Frontend:**
- **Web UI** (React) - Interactive dashboard

**Utilities:**
- **Source Simulator** - Test data generation

See [docs/architecture/README.md](architecture/README.md) for detailed diagrams and design.

---

## 🔧 Project Structure

```
ActionLoop-AI-V2/
├── apps/                  - Application services
│   ├── api/              - FastAPI backend
│   ├── web/              - React frontend
│   ├── worker/           - Celery tasks
│   └── simulator/        - Test data generator
├── config/               - Configuration files
├── data/                 - Data volumes
├── docs/                 - Documentation (you are here)
├── infrastructure/       - Infrastructure as Code
├── scripts/              - Utility scripts
├── services/             - Orchestration files
├── .github/workflows/    - CI/CD pipelines
├── docker-compose.yml    - Local development
└── README.md             - Main project README
```

---

## 🤝 Contributing

1. Create a feature branch: `git checkout -b feature/my-feature`
2. Make changes and commit: `git commit -am 'Add feature'`
3. Push to branch: `git push origin feature/my-feature`
4. Create Pull Request

---

## ❓ Common Questions

**Q: Where do I start?**
A: See [START_HERE.md](../START_HERE.md) or [Local Setup](#quick-start-local)

**Q: How do I deploy to production?**
A: Choose your platform in [Deployment Guides](#deployment-guides)

**Q: What are the demo credentials?**
A: See [Quick Start](#quick-start-local) or [Local Setup Guide](deployment/LOCAL.md)

**Q: How do I access the API?**
A: See [API Documentation](#-api-documentation)

**Q: Something is broken - help!**
A: Check [Troubleshooting Guide](guides/TROUBLESHOOTING.md)

---

## 📞 Support

- **Issues**: https://github.com/boratonAJ/ActionLoop-AI-V2/issues
- **Discussions**: https://github.com/boratonAJ/ActionLoop-AI-V2/discussions
- **Email**: Check repository maintainers

---

## 📄 License

See LICENSE file in repository root.

---

## 🔗 Related

- **Main README**: [README.md](../README.md)
- **GitHub Repository**: https://github.com/boratonAJ/ActionLoop-AI-V2
- **Issue Tracker**: https://github.com/boratonAJ/ActionLoop-AI-V2/issues
