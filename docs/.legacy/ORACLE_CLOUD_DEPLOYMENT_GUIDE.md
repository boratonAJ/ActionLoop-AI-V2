# 🚀 Oracle Cloud Always Free Deployment Guide

## Overview

This guide walks you through deploying ActionLoop AI to Oracle Cloud's **Always Free** tier using GitHub Actions. The workflow automatically deploys your application whenever you push code to the `main` branch.

**Key Benefits:**
- ✅ **$0/month** - Completely free, forever
- ✅ **12 GB RAM** - Ampere ARM64 compute
- ✅ **2 OCPUs** - ARM-based processors
- ✅ **200 GB storage** - Block storage
- ✅ **Full-stack ready** - Docker, database, cache all supported
- ✅ **Automatic deployment** - Git push → Live in minutes

**Deployment Timeline:**
- Initial setup: ~15-20 minutes (one-time)
- Automated deployment: ~5-10 minutes per push
- Application startup: ~2-3 minutes

---

## 📋 Prerequisites

✅ Oracle Cloud Account (Always Free tier)
✅ Compute instance created (`VM.Standard.A1.Flex` - Ubuntu 24.04 LTS ARM64)
✅ Instance has public IP assigned
✅ Security list allows HTTP/HTTPS/SSH inbound
✅ GitHub repository with this code
✅ SSH key pair for Oracle Cloud instance

---

## 🔧 STEP 1: Set Up Your Oracle Cloud Instance (One-Time)

### Option A: Automatic Setup (Recommended)

**On your local machine:**

```bash
# Download the setup script
curl -O https://raw.githubusercontent.com/boratonAJ/ActionLoop-AI-V2/main/scripts/setup-oracle-cloud-instance.sh

# Make it executable
chmod +x setup-oracle-cloud-instance.sh

# Transfer it to Oracle Cloud
scp -i /path/to/your/oracle-key.pem setup-oracle-cloud-instance.sh ubuntu@YOUR_ORACLE_IP:~

# SSH into Oracle Cloud
ssh -i /path/to/your/oracle-key.pem ubuntu@YOUR_ORACLE_IP

# Run the setup script
bash ~/setup-oracle-cloud-instance.sh

# Verify installation
docker --version
docker-compose --version
nginx -v
```

**What this does:**
- Updates system packages
- Installs Docker and Docker Compose (ARM64 optimized)
- Installs Nginx reverse proxy
- Installs Certbot for SSL/HTTPS
- Installs Git, Python, Node.js
- Creates `/opt/actionloop` directory
- Configures firewall (UFW)
- Sets up swap space
- Configures Docker for optimal ARM performance

### Option B: Manual Setup

If you prefer step-by-step manual installation, run each command individually (see script above for reference).

---

## 🔐 STEP 2: Set Up GitHub Secrets for Oracle Cloud Deployment

The GitHub Actions workflow needs your SSH credentials to connect to Oracle Cloud.

### A. Get Your Oracle Cloud SSH Key and IP

1. Find your SSH private key: `oracle-key.pem` (from Oracle Cloud)
2. Find your instance's public IP: Go to Oracle Cloud Console → Compute → Instances → Your Instance

### B. Add to GitHub Secrets

1. Go to: https://github.com/boratonAJ/ActionLoop-AI-V2/settings/secrets/actions

2. Click **"New repository secret"** (create two secrets)

**Secret 1 - Oracle Cloud Host:**
   - **Name:** `ORACLE_CLOUD_HOST`
   - **Value:** Your instance's public IP address (e.g., `132.145.12.34`)
   - Click **"Add secret"**

**Secret 2 - Oracle Cloud SSH Key:**
   - **Name:** `ORACLE_CLOUD_SSH_PRIVATE_KEY`
   - **Value:** Entire contents of your `oracle-key.pem` file:
     ```
     cat /path/to/oracle-key.pem
     ```
   - Paste the complete output starting with `-----BEGIN` and ending with `-----END`
   - Click **"Add secret"**

✅ Now GitHub Actions can SSH into your Oracle Cloud instance!

---

## 🌐 STEP 3: Configure Your Domain (Optional but Recommended)

For public access with HTTPS, set up a domain and SSL certificate.

### Option A: Use Your Domain (Recommended)

```bash
# SSH into Oracle Cloud instance
ssh -i /path/to/oracle-key.pem ubuntu@YOUR_ORACLE_IP

# Stop Nginx temporarily
sudo systemctl stop nginx

# Create SSL certificate with Let's Encrypt
sudo certbot certonly --standalone -d yourdomain.com -d www.yourdomain.com

# Nginx will automatically use the certificate
sudo systemctl start nginx
```

### Option B: Use Oracle Cloud IP (Simpler)

Access directly via IP: `http://YOUR_ORACLE_IP`
(HTTPS not available without domain)

---

## 🛠️ STEP 4: Configure Nginx Reverse Proxy

The setup script installs Nginx, but you need to configure it to forward requests to your Docker containers.

### Create Nginx Configuration

```bash
# SSH into Oracle Cloud
ssh -i /path/to/oracle-key.pem ubuntu@YOUR_ORACLE_IP

# Edit Nginx config
sudo nano /etc/nginx/sites-available/actionloop

# Add this configuration:
```

```nginx
upstream backend {
    server 127.0.0.1:8000;
}

upstream frontend {
    server 127.0.0.1:3000;
}

server {
    listen 80 default_server;
    listen [::]:80 default_server;
    server_name _;

    # Redirect HTTP to HTTPS (if using SSL)
    # return 301 https://$server_name$request_uri;

    # API endpoints
    location /api/ {
        proxy_pass http://backend/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_read_timeout 300s;
        proxy_connect_timeout 300s;
    }

    # Health check endpoint
    location /health {
        proxy_pass http://backend/health;
        proxy_set_header Host $host;
    }

    # Frontend
    location / {
        proxy_pass http://frontend/;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
    }
}
```

### Enable the Configuration

```bash
# Create symlink to enable site
sudo ln -s /etc/nginx/sites-available/actionloop /etc/nginx/sites-enabled/

# Remove default site
sudo rm /etc/nginx/sites-enabled/default

# Test configuration
sudo nginx -t

# Reload Nginx
sudo systemctl reload nginx
```

---

## 📤 STEP 5: Deploy Your Application

### Option A: Automatic Deployment (Recommended)

Every time you push to `main`, it automatically deploys:

```bash
# On your local machine
git add .
git commit -m "Deploy to Oracle Cloud"
git push origin main
```

**GitHub Actions will:**
1. ✅ Checkout your code
2. ✅ Connect to Oracle Cloud via SSH
3. ✅ Pull latest code
4. ✅ Build Docker images (ARM64 optimized)
5. ✅ Start containers
6. ✅ Run health checks
7. ✅ Report status

**Watch the deployment:**
- Go to: https://github.com/boratonAJ/ActionLoop-AI-V2/actions
- Click the latest workflow run
- Watch real-time logs

### Option B: Manual Deployment

Deploy without pushing code:

```bash
# Go to: https://github.com/boratonAJ/ActionLoop-AI-V2/actions
# Click "Deploy ActionLoop to Oracle Cloud"
# Click "Run workflow"
# Select environment: production or staging
# Click "Run workflow"
```

### Option C: SSH Direct Deployment

Deploy manually from your local machine:

```bash
ssh -i /path/to/oracle-key.pem ubuntu@YOUR_ORACLE_IP << 'EOF'
cd /opt/actionloop/ActionLoop-AI-V2
git pull origin main
docker-compose down
docker-compose build
docker-compose up -d
docker-compose ps
EOF
```

---

## 🏥 STEP 6: Monitor Your Application

### View Application Status

```bash
ssh -i /path/to/oracle-key.pem ubuntu@YOUR_ORACLE_IP << 'EOF'
cd /opt/actionloop/ActionLoop-AI-V2

# See running containers
docker-compose ps

# View logs (all services)
docker-compose logs

# View logs (specific service, last 50 lines)
docker-compose logs backend --tail=50

# Real-time logs
docker-compose logs -f

# Check resource usage (ARM optimized)
docker stats

# Check system resources
free -h
top
EOF
```

### Access Your Application

**Direct IP Access:**
```
Frontend:   http://YOUR_ORACLE_IP:3000
Backend:    http://YOUR_ORACLE_IP:8000
Health:     http://YOUR_ORACLE_IP:8000/api/health
```

**With Domain (if configured):**
```
Frontend:   https://yourdomain.com
Backend:    https://yourdomain.com/api
Health:     https://yourdomain.com/api/health
```

---

## 🔧 Troubleshooting

### Issue: SSH Connection Refused

**Solution:**
```bash
# Fix SSH key permissions
chmod 600 /path/to/oracle-key.pem

# Verify Security List allows port 22 from your IP
# Go to: Oracle Cloud Console → Networking → Virtual Cloud Networks → Security Lists
# Add inbound rule: Protocol TCP, Port 22, Source your IP

# Try SSH again
ssh -i /path/to/oracle-key.pem ubuntu@YOUR_ORACLE_IP
```

### Issue: Containers Won't Start

```bash
ssh -i /path/to/oracle-key.pem ubuntu@YOUR_ORACLE_IP << 'EOF'
cd /opt/actionloop/ActionLoop-AI-V2

# Check error logs
docker-compose logs

# Check disk space
df -h

# Check Docker daemon
sudo systemctl restart docker

# Try again
docker-compose up -d
EOF
```

### Issue: Can't Access Application

**Check Security List:**
1. Oracle Cloud Console → Networking → Virtual Cloud Networks
2. Find your VCN's Security List
3. Add inbound rules for:
   - Port 22 (SSH) - Source: Your IP
   - Port 80 (HTTP) - Source: 0.0.0.0/0
   - Port 443 (HTTPS) - Source: 0.0.0.0/0
   - Port 8000 (Backend) - Source: 0.0.0.0/0
   - Port 3000 (Frontend) - Source: 0.0.0.0/0

### Issue: Out of Memory (ARM has less RAM available)

**Solution:**
```bash
# Adjust Docker memory limits in docker-compose.yml
# Add to services that need limits:
services:
  api:
    deploy:
      resources:
        limits:
          memory: 2G
        reservations:
          memory: 1G
```

### Issue: Slow Build Times (ARM architecture)

**Solution:**
- First build takes longer on ARM
- Use `--no-cache` only when necessary
- Consider building on powerful machine and pushing images
- Check storage: `df -h`

---

## 📊 Performance Tuning for ARM64

Oracle's Always Free tier uses ARM64 Ampere processors. Here are optimizations:

### Docker Configuration
```bash
# Already done in setup script, but verify in /etc/docker/daemon.json
{
  "storage-driver": "overlay2",
  "log-driver": "json-file",
  "log-opts": {
    "max-size": "10m",
    "max-file": "3"
  },
  "metrics-addr": "127.0.0.1:9323",
  "experimental": false,
  "features": {
    "buildkit": true
  }
}
```

### Monitor Resource Usage
```bash
# Real-time stats
docker stats --no-stream

# Check memory
free -h

# Check CPU
top -b -n 1 | head -20
```

---

## 🔄 Rollback to Previous Version

If deployment fails:

```bash
ssh -i /path/to/oracle-key.pem ubuntu@YOUR_ORACLE_IP << 'EOF'
cd /opt/actionloop/ActionLoop-AI-V2

# Stop current deployment
docker-compose down

# Go back to previous commit
git reset --hard HEAD~1

# Redeploy
docker-compose build
docker-compose up -d
EOF
```

---

## 🛑 Stopping the Application

```bash
ssh -i /path/to/oracle-key.pem ubuntu@YOUR_ORACLE_IP << 'EOF'
cd /opt/actionloop/ActionLoop-AI-V2

# Stop all containers (keep data)
docker-compose stop

# Remove containers
docker-compose down

# Remove containers and volumes (WARNING: loses data!)
docker-compose down -v
EOF
```

---

## 📚 Useful Commands

```bash
# SSH into Oracle Cloud
ssh -i /path/to/oracle-key.pem ubuntu@YOUR_ORACLE_IP

# Navigate to app
cd /opt/actionloop/ActionLoop-AI-V2

# Common commands
docker-compose up -d          # Start
docker-compose down           # Stop
docker-compose logs -f        # Watch logs
docker-compose restart        # Restart
docker-compose ps             # Status
docker system prune           # Clean up
docker image ls               # List images
docker volume ls              # List volumes

# Check Oracle Cloud limits
df -h                         # Disk usage
free -h                       # Memory usage
top                           # Process monitor
```

---

## 🔒 Security Best Practices

1. **Keep SSH key safe** - Don't commit to GitHub
2. **Use Security Lists** - Only allow necessary ports
3. **Keep Docker updated** - `docker-compose up` regularly
4. **Monitor logs** - Check for suspicious activity
5. **Use HTTPS** - Set up Let's Encrypt certificate
6. **Strong passwords** - Use for database and admin access
7. **Regular backups** - Backup PostgreSQL data

---

## 📈 Scaling Within Free Tier

Always Free tier limits:
- Max 2 compute instances
- Max 200 GB block storage
- Max 1 TB data transfer/month

**If you hit limits:**
- Optimize Docker images (use `.dockerignore`)
- Clean up old logs
- Archive old data
- Upgrade to paid tier (seamless migration)

---

## 📚 Additional Resources

- [Oracle Cloud Documentation](https://docs.oracle.com/en-us/iaas/Content/home.htm)
- [Docker Documentation](https://docs.docker.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [GitHub Actions Documentation](https://docs.github.com/en/actions)
- [Let's Encrypt Documentation](https://letsencrypt.org/docs/)

---

## ✅ Deployment Checklist

Before your first deployment:

- [ ] Oracle Cloud account created (Always Free)
- [ ] Compute instance created (VM.Standard.A1.Flex, Ubuntu 24.04)
- [ ] Instance has public IP assigned
- [ ] Security List allows ports 22, 80, 443 inbound
- [ ] SSH key downloaded and saved securely
- [ ] Setup script run successfully on instance
- [ ] `ORACLE_CLOUD_HOST` secret added to GitHub
- [ ] `ORACLE_CLOUD_SSH_PRIVATE_KEY` secret added to GitHub
- [ ] `.env` file configured for production
- [ ] `docker-compose.yml` updated for Oracle Cloud (if needed)
- [ ] Nginx configured (if using domain)
- [ ] Repository pushed to `main` branch

After first deployment:

- [ ] Check GitHub Actions workflow succeeded (green checkmark)
- [ ] SSH into Oracle Cloud and verify containers running
- [ ] Test application endpoints (frontend, backend, health check)
- [ ] Check logs for errors
- [ ] Monitor resource usage

---

**🎉 You're all set! Your ActionLoop AI is running on Oracle Cloud Always Free!** 🚀

**Access your application:**
- IP: `http://YOUR_ORACLE_IP`
- Domain: `https://yourdomain.com` (if configured)

---
