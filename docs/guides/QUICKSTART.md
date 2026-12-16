# Quick Start Guide

Get ActionLoop AI running in minutes.

## 🏃 Fastest Path (Local)

```bash
# 1. Clone repo
git clone https://github.com/boratonAJ/ActionLoop-AI-V2.git
cd ActionLoop-AI-V2

# 2. Start application
python scripts/deploy.py local

# 3. Wait 30 seconds for services to initialize

# 4. Open in browser
# Web: http://localhost:8080
# API: http://localhost:8000/docs
```

## 👤 Login Credentials

```
Choose a demo account and use its installation-generated password from
credentials.local.txt. Keep that file private.
```

## ✅ Verify It Works

```bash
curl http://localhost:8000/api/health
# Response: {"status":"ok",...}
```

## 🛑 Stop Application

```bash
python scripts/deploy.py local --action down
```

---

## ☁️ Deploy to Cloud

Choose your platform:

| Platform | Setup Time | Cost | Recommendation |
|----------|-----------|------|-----------------|
| **OCI** | 15 min | Free tier | 🏆 Production |
| **Azure** | 20 min | Student free | Learning |
| **AWS** | 20 min | Paid | Enterprise |

### OCI Deployment
1. Create OCI secrets: `bash scripts/setup_oci_secrets.sh`
2. Trigger workflow: GitHub Actions → Deploy to OCI
3. Wait 15-20 minutes
4. Access public IP

**[Full OCI Guide →](OCI.md)**

### Azure Deployment
1. Set Azure credentials
2. Run: `bash scripts/startup/deploy-azure-student.sh`
3. Wait 20 minutes
4. Access Azure URL

**[Full Azure Guide →](AZURE.md)**

---

## 🎯 Next Steps

- **Explore API:** http://localhost:8000/docs
- **Try Web UI:** http://localhost:8080
- **Read Docs:** [docs/README.md](../README.md)
- **Deploy:** Choose platform above

---

## ❓ Issues?

Check [Troubleshooting Guide](TROUBLESHOOTING.md)

