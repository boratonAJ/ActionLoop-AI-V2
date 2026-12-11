# Oracle Cloud Infrastructure (OCI) Deployment Guide

Deploy ActionLoop AI to Oracle Cloud Infrastructure with public internet access, production-ready configuration, and automatic SSL/TLS setup.

## 📋 Overview

This guide covers deploying to OCI Compute with:
- ✅ Automatic instance creation
- ✅ Docker image build and push to OCI Registry
- ✅ Automated database initialization
- ✅ SSL/TLS certificate (Let's Encrypt)
- ✅ Public URL access
- ✅ Full monitoring and logging

**Timeline:** ~15-20 minutes from start to running application

---

## 🎯 Prerequisites

### Required
- OCI account (free tier available)
- GitHub account with repository access
- Local development environment

### OCI Requirements
- Tenancy with API access enabled
- Compute instance quota (minimum 1)
- VCN and subnet (can be created automatically)
- API key pair for authentication
- SSH key pair for instance access

---

## 🔑 Step 1: Collect OCI Secrets (11 Required)

### Two Options:

**Option A: Automated Setup (Recommended)**
```bash
bash scripts/setup_oci_secrets.sh
```
Automatically collects credentials and creates GitHub secrets.

**Option B: Manual Setup**
Follow [OCI-SECRETS.md](OCI-SECRETS.md) for detailed step-by-step instructions.

### Required Secrets

| Secret | Description |
|--------|-------------|
| `OCI_CONFIG` | OCI configuration file (base64) |
| `OCI_PRIVATE_KEY` | API private key (base64) |
| `OCI_TENANCY_OCID` | Tenancy identifier |
| `OCI_COMPARTMENT_ID` | Compartment identifier |
| `OCI_NAMESPACE` | Object storage namespace |
| `OCI_SUBNET_ID` | VCN subnet identifier |
| `OCI_DOCKER_USERNAME` | Registry username |
| `OCI_DOCKER_PASSWORD` | Registry auth token |
| `OCI_DOCKER_AUTH_B64` | Base64 encoded auth (username:password) |
| `OCI_SSH_PUBLIC_KEY` | SSH public key |
| `OCI_SSH_PRIVATE_KEY` | SSH private key |

### Verify Secrets Setup
```bash
# Check GitHub secrets are created
gh secret list -R boratonAJ/ActionLoop-AI-V2 | grep OCI_

# Should show all 11 secrets
```

---

## 🚀 Step 2: Trigger Deployment Workflow

### Via GitHub CLI
```bash
gh workflow run deploy-oci-cloud.yml \
  -f environment=production \
  -f instance_shape=VM.Standard.E4.Flex \
  --ref main
```

### Via GitHub Web UI
1. Go to: https://github.com/boratonAJ/ActionLoop-AI-V2/actions
2. Click: **"Deploy to Oracle Cloud Infrastructure"**
3. Click: **"Run workflow"**
4. Configure:
   - **Environment:** production
   - **Instance Shape:** VM.Standard.E4.Flex
5. Click: **"Run workflow"**

### Monitor Deployment
```bash
# Watch workflow progress
gh run list --workflow=deploy-oci-cloud.yml -R boratonAJ/ActionLoop-AI-V2 --limit=1

# View detailed logs
gh run view <run-id> --log
```

---

## ⏱️ Deployment Timeline

| Step | Duration | Action |
|------|----------|--------|
| **1** | 2 min | Workflow initialization |
| **2** | 3 min | Build Docker images |
| **3** | 2 min | Push to OCI Registry |
| **4** | 5 min | Create OCI Compute instance |
| **5** | 2 min | Configure instance and deploy |
| **6** | 1 min | Setup SSL/TLS certificate |
| **7** | 1 min | Verify health checks |
| **Total** | **~15-20 min** | 🎉 Application Ready |

---

## 📍 Access Deployed Application

### Get Public IP
```bash
# After deployment completes:
gh run view <run-id> --log | grep "Public IP"

# Or via OCI Console:
# Compute → Instances → Look for "actionloop-instance"
```

### Application URLs
Once deployed, access via:
- **Web UI:** http://<PUBLIC_IP>:8080
- **API:** http://<PUBLIC_IP>:8000
- **API Docs:** http://<PUBLIC_IP>:8000/docs
- **Health:** http://<PUBLIC_IP>:8000/api/health

### Demo Credentials
```
Email:    analyst@actionloop.local
Password: xKt2X7CCL-wdNSMk7TrXOUN9

# Full list in deployment workflow logs
```

---

## 🔐 SSL/TLS Configuration

### Automatic (Recommended)
Workflow automatically configures Let's Encrypt SSL for free.

### Manual Custom Domain
To use your own domain:

1. **Update DNS:**
   ```
   your-domain.com A <PUBLIC_IP>
   ```

2. **Configure in deployment:**
   Add environment variable:
   ```
   DOMAIN=your-domain.com
   ```

3. **Renew certificates:**
   ```bash
   # SSH into instance
   ssh -i ~/.ssh/id_rsa ubuntu@<PUBLIC_IP>

   # Certbot renew
   sudo certbot renew --dry-run
   ```

---

## 🛠️ Managing Deployment

### SSH into Instance
```bash
ssh -i ~/.ssh/id_rsa ubuntu@<PUBLIC_IP>

# Check services
docker-compose ps

# View logs
docker-compose logs -f

# Stop application
docker-compose down

# Restart application
docker-compose up -d
```

### View Logs via GitHub
```bash
# See latest deployment logs
gh run view <run-id> --log

# Download artifact
gh run download <run-id> --name debug-logs
```

### Stop/Delete Instance

**Via GitHub CLI:**
```bash
# Trigger destroy workflow (if exists)
gh workflow run destroy-oci-cloud.yml --ref main
```

**Via OCI Console:**
1. Compute → Instances
2. Select instance → More Actions → Terminate

---

## 📊 Cost Estimation

### OCI Free Tier (12 months)
- ✅ **1 Compute instance** (VM.Standard.E2.1.Micro) - Free
- ✅ **1 Autonomous Database** - Free
- ✅ **10 GB storage** - Free
- ✅ **1 TB transfer** - Free

### Paid Tier (after free tier or larger instance)
- **VM.Standard.E4.Flex** (2 OCPU, 16 GB RAM): ~$0.10/hour
- **Storage:** ~$0.014/GB/month
- **Data transfer:** $0.01/GB (outbound)

**Estimate for small deployment:**
- With free tier: **$0/month**
- With paid tier: **~$30-50/month** (small instance)

---

## 🔄 Scaling

### Increase Instance Size
1. Stop instance: OCI Console → Terminate current
2. Redeploy with larger shape:
   ```bash
   gh workflow run deploy-oci-cloud.yml \
     -f instance_shape=VM.Standard.E4.Flex \
     --ref main
   ```

### Available Shapes
- `VM.Standard.E4.Flex` - Flexible CPU/Memory (recommended)
- `VM.Standard.E2.1.Micro` - Free tier eligible
- `VM.Standard.E2.1.Small` - 1 OCPU, 1 GB RAM
- `VM.Standard.E2.2.Large` - 2 OCPU, 16 GB RAM

---

## ⚠️ Troubleshooting

### Deployment fails
1. Check workflow logs: `gh run view <run-id> --log`
2. Verify all 11 secrets are set
3. Ensure OCI account has sufficient quota
4. Check OCI Console for resource limits

### Application won't start
1. SSH into instance
2. Check Docker: `docker-compose logs -f`
3. Verify database connectivity
4. Check API health: `curl http://localhost:8000/api/health`

### Cannot connect to public IP
1. Verify security group allows ports 80, 443, 8000, 8080
2. Check OCI Console → Security Lists
3. Ping public IP: `ping <IP>`
4. Check if instance is running

### SSL certificate issues
1. Check Let's Encrypt status: `certbot certificates`
2. Renew manually: `certbot renew --force-renewal`
3. Check logs: `/var/log/letsencrypt/letsencrypt.log`

---

## 🔐 Security Best Practices

### After Deployment
1. **Change demo passwords:**
   - SSH into instance
   - Update credentials in database
   - Restart services

2. **Configure firewall:**
   - Open only required ports (80, 443, 8000, 8080)
   - Restrict SSH to your IP

3. **Enable monitoring:**
   - OCI Console → Monitoring
   - Set up alerts for CPU, memory, disk

4. **Regular backups:**
   - Automate database backups
   - Store off-site

5. **Update certificates:**
   - Let's Encrypt renews automatically
   - Monitor renewal logs

---

## 📈 Monitoring

### Via OCI Console
```
Monitoring Dashboard:
- CPU Usage
- Memory Usage
- Network Traffic
- Disk Usage
```

### Via SSH
```bash
# System resources
top
df -h
free -h

# Docker stats
docker stats

# Service logs
docker-compose logs -f [service]
```

### Alerts
Configure in OCI Console:
- CPU > 80%
- Memory > 90%
- Disk > 85%
- Network latency

---

## 🧹 Cleanup

### Delete Everything
```bash
# Via GitHub (if destroy workflow exists)
gh workflow run destroy-oci-cloud.yml --ref main

# Or manually via OCI Console:
# 1. Terminate compute instance
# 2. Delete VCN (if created for this deployment)
# 3. Delete storage buckets
# 4. Delete container images from registry
```

### Cost Savings
- Remove unused instances
- Delete development instances after testing
- Use free tier resources when possible

---

## 🔗 Resources

- [OCI-SECRETS.md](OCI-SECRETS.md) - Detailed secrets setup
- [OCI-QUICKSTART.md](OCI-QUICKSTART.md) - Quick reference
- [.github/workflows/deploy-oci-cloud.yml](../../.github/workflows/deploy-oci-cloud.yml) - Deployment workflow
- [OCI Documentation](https://docs.oracle.com/en-us/iaas/)
- [OCI API Reference](https://docs.oracle.com/en-us/iaas/Content/API/Concepts/usingtheapi.htm)

---

## ❓ FAQ

**Q: How much does OCI cost?**
A: Free tier covers small deployments. Paid: ~$30-50/month for small instance.

**Q: Can I use the free tier?**
A: Yes! Use `VM.Standard.E2.1.Micro` shape (always free).

**Q: How do I access my instance?**
A: Use SSH with private key: `ssh -i ~/.ssh/id_rsa ubuntu@<PUBLIC_IP>`

**Q: How do I update the application?**
A: Push changes to GitHub, trigger workflow, it deploys automatically.

**Q: How do I add a custom domain?**
A: Update DNS records to point to public IP, configure in deployment.

**Q: How do I backup data?**
A: SSH into instance and backup database: `pg_dump -U actionloop actionloop > backup.sql`

---

## 🆘 Support

- **Issues:** https://github.com/boratonAJ/ActionLoop-AI-V2/issues
- **OCI Support:** Create support ticket in OCI Console
- **Documentation:** See [docs/README.md](../README.md)

