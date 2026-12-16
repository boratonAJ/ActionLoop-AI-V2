# 📚 Documentation Index

Use the [native launcher and upgrade guide](docs/deployment/NATIVE.md) for WSL, Windows, or macOS. Use the [AWS Learner Lab guide](docs/deployment/AWS_LEARNER_LAB.md) for an existing course EC2 instance.

## 🎯 Choose Your Path

### 🏃 I Want to Get Started Quickly
→ **[Quick Start Guide](docs/guides/QUICKSTART.md)**
- Local setup in 5 minutes
- Cloud deployment options
- Demo credentials

### 🔧 I'm Setting Up Locally
→ **[Local Deployment Guide](docs/deployment/LOCAL.md)**
- Full Docker Compose setup
- Service management
- Database access
- Troubleshooting

### ☁️ I'm Deploying to Cloud

**Oracle Cloud (Recommended)**
→ **[OCI Deployment Guide](docs/deployment/OCI.md)**
- Production-ready setup
- Automatic SSL/TLS
- 15-20 minute deployment
- Free tier eligible

**Microsoft Azure (Students)**
→ **[Azure Deployment Guide](docs/deployment/AZURE.md)**
- Azure for Students setup
- Student free tier
- Full deployment guide

**AWS (Enterprise)**
→ **[AWS Deployment Guide](docs/deployment/AWS.md)**
- EC2 instance setup
- Production configuration
- Auto-scaling options

### 📖 I Want to Learn the System
→ **[Architecture Overview](docs/architecture/README.md)**
- System components
- Data flow diagrams
- Technology stack
- Scaling options

### 🔌 I'm Using the API
→ **[API Documentation](docs/api/README.md)**
- REST endpoints
- Authentication
- Code examples
- Live Swagger UI

### 🚨 Something Isn't Working
→ **[Troubleshooting Guide](docs/guides/TROUBLESHOOTING.md)**
- Common issues and solutions
- Docker problems
- Database issues
- Network troubleshooting

---

## 📁 Documentation Structure

```
docs/
├── README.md                    ← Documentation hub
│
├── deployment/                  ← Cloud & local deployment
│   ├── LOCAL.md                (Local Docker setup)
│   ├── OCI.md                  (Oracle Cloud)
│   ├── OCI-SECRETS.md          (OCI secrets setup)
│   ├── AZURE.md                (Azure)
│   └── AWS.md                  (AWS EC2)
│
├── guides/                      ← How-to guides
│   ├── QUICKSTART.md           (5-min setup)
│   └── TROUBLESHOOTING.md      (Fix issues)
│
├── api/                         ← API docs
│   └── README.md               (REST API)
│
└── architecture/                ← System design
    └── README.md               (Architecture)
```

---

## 🚀 Quick Start

```bash
# 1. Start locally (fastest way)
docker-compose up -d

# 2. Open in browser
# Web: http://localhost:8080
# API: http://localhost:8080/api/docs

# 3. Login with
# Email: analyst@actionloop.local
Use the credentials generated privately for the current installation.
```

**Next:** [Full Local Guide →](docs/deployment/LOCAL.md)

---

## ☁️ Deploy to Cloud

```bash
# OCI (Recommended - Free Tier)
bash scripts/setup_oci_secrets.sh
# Then trigger workflow in GitHub Actions

# Azure (Students)
bash deploy-azure-student.sh

# AWS (Enterprise)
# See deployment guide
```

**Next:** [Choose Your Cloud →](docs/deployment/OCI.md)

---

## 🎯 Quick Links

| Need | Go To |
|------|-------|
| **5-min setup** | [Quick Start](docs/guides/QUICKSTART.md) |
| **Full local guide** | [Local Deploy](docs/deployment/LOCAL.md) |
| **Deploy to OCI** | [OCI Guide](docs/deployment/OCI.md) |
| **Deploy to Azure** | [Azure Guide](docs/deployment/AZURE.md) |
| **API reference** | [API Docs](docs/api/README.md) |
| **System design** | [Architecture](docs/architecture/README.md) |
| **Troubleshoot** | [Help](docs/guides/TROUBLESHOOTING.md) |
| **All docs** | [Docs Hub](docs/README.md) |

---

## 📝 New Documentation Structure

**Clean, Organized Root:**
```
✅ Root directory is now clean
✅ All docs in docs/ folder
✅ Old files archived in .archive/
✅ 12+ scattered .md files organized
✅ Easy to navigate and maintain
```

**Benefits:**
- 📂 Logical folder organization
- 🔗 Clear navigation with links
- 🎯 Each guide has one purpose
- 🏗️ Room for growth
- 🧹 Professional structure

---

## 🗂️ Files Moved

**Cloud Deployments:**
- OCI_QUICK_START.md → docs/deployment/OCI-QUICKSTART.md
- OCI_SECRETS_GUIDE.md → docs/deployment/OCI-SECRETS.md
- ORACLE_CLOUD_QUICKSTART.md → docs/deployment/OCI-GUIDE.md
- AZURE_STUDENTS_DEPLOYMENT.md → docs/deployment/AZURE.md
- EC2_QUICKSTART.md → docs/deployment/AWS.md

**Guides:**
- Created: docs/guides/QUICKSTART.md
- Created: docs/guides/TROUBLESHOOTING.md

**API & Architecture:**
- Created: docs/api/README.md
- Created: docs/architecture/README.md

**Hub:**
- Created: docs/README.md
- Updated: START_HERE.md (this file)

---

## 🎓 Learning Paths

### For Beginners
1. This file (you're reading it!)
2. [Quick Start](docs/guides/QUICKSTART.md) - Run locally
3. [Local Guide](docs/deployment/LOCAL.md) - Full details
4. Try the Web UI

### For Developers
1. [Architecture](docs/architecture/README.md) - System design
2. [API Docs](docs/api/README.md) - REST endpoints
3. Source code in `apps/`

### For DevOps/Cloud
1. [OCI Guide](docs/deployment/OCI.md) - Recommended
2. [Azure Guide](docs/deployment/AZURE.md) - Alternative
3. [AWS Guide](docs/deployment/AWS.md) - Enterprise

### For Troubleshooting
1. [Troubleshooting](docs/guides/TROUBLESHOOTING.md) - Common fixes
2. Check logs: `docker-compose logs -f`
3. GitHub issues if stuck

---

## ❓ Common Questions

**Q: Where do I start?**
A: Right here! Choose your path above.

**Q: How do I run it locally?**
A: `docker-compose up -d` then visit http://localhost:8080

**Q: How do I deploy to production?**
A: Follow [OCI Guide](docs/deployment/OCI.md)

**Q: Where are all those .md files?**
A: Organized in docs/ folder. Old files in .archive/

**Q: How do I use the API?**
A: See [API Docs](docs/api/README.md) or visit http://localhost:8080/api/docs

**Q: Something's broken!**
A: Check [Troubleshooting](docs/guides/TROUBLESHOOTING.md)

---

## 🔗 Resources

- **GitHub:** https://github.com/boratonAJ/ActionLoop-AI-V2
- **Issues:** https://github.com/boratonAJ/ActionLoop-AI-V2/issues
- **Main Docs:** [docs/README.md](docs/README.md)
- **This File:** START_HERE.md

---

## 🚀 Next Steps

1. **Choose your path** from the options above
2. **Click the link** for your use case
3. **Follow the guide** step by step
4. **Get the app running!**

**Let's go!** 🎉

