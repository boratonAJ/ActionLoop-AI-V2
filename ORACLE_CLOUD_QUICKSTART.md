# ⚡ Oracle Cloud Always Free - Quick Start (5 Minutes)

Deploy ActionLoop AI to Oracle Cloud's **completely free tier** in 3 simple steps.

---

## 🎯 Quick Setup (5 Minutes Total)

### **STEP 1️⃣: Prepare Oracle Cloud Instance** (~3 minutes)

**On your local machine:**

```bash
# Download setup script
curl -O https://raw.githubusercontent.com/boratonAJ/ActionLoop-AI-V2/main/scripts/setup-oracle-cloud-instance.sh

# Make it executable
chmod +x setup-oracle-cloud-instance.sh

# Transfer it to Oracle Cloud (replace YOUR_ORACLE_IP)
scp -i /path/to/oracle-key.pem setup-oracle-cloud-instance.sh ubuntu@YOUR_ORACLE_IP:~

# SSH into Oracle Cloud
ssh -i /path/to/oracle-key.pem ubuntu@YOUR_ORACLE_IP

# Run setup script
bash ~/setup-oracle-cloud-instance.sh
```

**Wait for it to complete** (you'll see "✅ Oracle Cloud Instance Setup Complete!")

---

### **STEP 2️⃣: Add GitHub Secrets** (~1 minute)

1. Open GitHub Settings:
   ```
   https://github.com/boratonAJ/ActionLoop-AI-V2/settings/secrets/actions
   ```

2. Click **"New repository secret"** (create two)

**Secret 1:**
   - **Name:** `ORACLE_CLOUD_HOST`
   - **Value:** Your Oracle Cloud IP address (e.g., `132.145.12.34`)
   - Click **"Add secret"**

**Secret 2:**
   - **Name:** `ORACLE_CLOUD_SSH_PRIVATE_KEY`
   - **Value:** Copy entire contents of your `oracle-key.pem` file:
     ```bash
     cat /path/to/oracle-key.pem
     ```
   - Paste the complete output starting with `-----BEGIN` and ending with `-----END`
   - Click **"Add secret"**

---

### **STEP 3️⃣: Deploy!** (~1 minute)

**Pick ONE deployment method:**

#### **Option A: Automatic (Push to Main)** ⭐
```bash
git add .
git commit -m "Deploy to Oracle Cloud"
git push origin main
```

#### **Option B: Manual via GitHub UI**
1. Go to: https://github.com/boratonAJ/ActionLoop-AI-V2/actions
2. Click **"Deploy ActionLoop to Oracle Cloud"**
3. Click **"Run workflow"** button
4. Watch the logs!

#### **Option C: Manual via CLI**
```bash
gh workflow run deploy-oracle-cloud.yml --ref main
```

---

## ✅ Deployment Complete!

**Check status:**
- GitHub Actions: https://github.com/boratonAJ/ActionLoop-AI-V2/actions
- Application will be live in ~5-10 minutes

**Access your app:**
- Frontend: `http://YOUR_ORACLE_IP:3000`
- Backend: `http://YOUR_ORACLE_IP:8000`
- Health: `http://YOUR_ORACLE_IP:8000/api/health`

---

## 🔍 Verify Deployment

```bash
# SSH into Oracle Cloud
ssh -i /path/to/oracle-key.pem ubuntu@YOUR_ORACLE_IP

# Check containers
cd /opt/actionloop/ActionLoop-AI-V2
docker-compose ps

# View logs
docker-compose logs --tail=20
```

---

## 🚨 Troubleshooting

**SSH not working?**
```bash
chmod 600 /path/to/oracle-key.pem
# Then verify Security List allows port 22
```

**Workflow failed?**
- Check GitHub Actions logs: https://github.com/boratonAJ/ActionLoop-AI-V2/actions
- Verify `ORACLE_CLOUD_HOST` and `ORACLE_CLOUD_SSH_PRIVATE_KEY` secrets are set
- Verify Oracle Cloud Security List allows port 22

**Application not accessible?**
```bash
# SSH into Oracle Cloud and check
ssh -i /path/to/oracle-key.pem ubuntu@YOUR_ORACLE_IP

cd /opt/actionloop/ActionLoop-AI-V2
docker-compose logs

# Verify Security List allows ports 80, 443, 8000, 3000
```

---

## 🎁 Why Oracle Cloud Always Free?

| Feature | Value |
|---------|-------|
| **Cost** | $0/month (forever!) |
| **CPU** | 2 OCPUs (Ampere ARM64) |
| **RAM** | 12 GB |
| **Storage** | 200 GB block storage |
| **Bandwidth** | 1 TB/month outbound |
| **Full-Stack** | Docker, DB, Cache, everything! |

---

**Full docs:** See [ORACLE_CLOUD_DEPLOYMENT_GUIDE.md](../docs/ORACLE_CLOUD_DEPLOYMENT_GUIDE.md)

**You're ready! 🚀**
