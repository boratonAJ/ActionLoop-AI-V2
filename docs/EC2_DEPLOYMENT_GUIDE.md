# 🚀 EC2 Deployment Guide for ActionLoop AI

## Overview

This guide walks you through deploying ActionLoop AI to your AWS EC2 instance using GitHub Actions. The workflow automatically deploys your application whenever you push code to the `main` branch.

**Deployment Timeline:**
- Initial EC2 setup: ~10-15 minutes (one-time)
- Automated deployment: ~5-10 minutes per push
- Application startup: ~2-3 minutes

---

## 📋 Prerequisites

✅ AWS Account with EC2 instance running (`my-ec2-instance`)
✅ Instance type: Ubuntu-based (we detected: Ubuntu)
✅ Instance address: `ec2-3-82-9-8.compute-1.amazonaws.com`
✅ SSH key: `/Users/boratonaj/Documents/GWU_Study_Course/Fall_Class_2026/NLP/NLP_AWS/Olabode_Ajayi_NLP_AWS_KEY.pem`
✅ GitHub repository: `https://github.com/boratonAJ/ActionLoop-AI-V2.git`

---

## 🔧 STEP 1: Set Up Your EC2 Instance (One-Time)

### Option A: Automatic Setup (Recommended)

**On your local machine:**

```bash
# Download the setup script
curl -O https://raw.githubusercontent.com/boratonAJ/ActionLoop-AI-V2/main/scripts/setup-ec2-instance.sh

# Make it executable
chmod +x setup-ec2-instance.sh

# Transfer it to EC2
scp -i /path/to/your/key.pem setup-ec2-instance.sh ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com:~

# SSH into EC2
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com

# Run the setup script
bash ~/setup-ec2-instance.sh

# Verify installation
docker --version
docker-compose --version
```

**What this does:**
- Updates system packages
- Installs Docker and Docker Compose
- Installs Git, Python, Node.js
- Creates `/opt/actionloop` directory
- Configures Docker to start on boot
- Sets up swap space for better performance

### Option B: Manual Setup

If you prefer to set up manually:

```bash
# SSH into EC2
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com

# Update system
sudo apt-get update && sudo apt-get upgrade -y

# Install Docker
sudo apt-get install -y docker.io docker-compose

# Add user to docker group
sudo usermod -aG docker ubuntu

# Create app directory
sudo mkdir -p /opt/actionloop
sudo chown ubuntu:ubuntu /opt/actionloop

# Start Docker
sudo systemctl start docker
sudo systemctl enable docker

# Verify
docker --version && docker-compose --version
```

---

## 🔐 STEP 2: Set Up GitHub Secrets for EC2 Deployment

The GitHub Actions workflow needs your SSH private key to connect to EC2.

### A. Get Your SSH Private Key

You already have the key at:
```
/Users/boratonaj/Documents/GWU_Study_Course/Fall_Class_2026/NLP/NLP_AWS/Olabode_Ajayi_NLP_AWS_KEY.pem
```

### B. Add to GitHub Secrets

1. Go to: https://github.com/boratonAJ/ActionLoop-AI-V2/settings/secrets/actions

2. Click **"New repository secret"**

3. Create secret:
   - **Name:** `EC2_SSH_PRIVATE_KEY`
   - **Value:** Copy and paste the entire contents of your `.pem` file
     ```
     -----BEGIN RSA PRIVATE KEY-----
     MIIEowIBAAKCAQEA...
     ...rest of key...
     -----END RSA PRIVATE KEY-----
     ```

4. Click **"Add secret"**

✅ Now GitHub Actions can SSH into your EC2 instance!

---

## 🚀 STEP 3: Configure Your Application

Before first deployment, set up your application configuration on EC2:

### SSH into EC2:
```bash
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com
```

### Clone your repository:
```bash
cd /opt/actionloop
git clone https://github.com/boratonAJ/ActionLoop-AI-V2.git
cd ActionLoop-AI-V2
```

### Create/update `.env` file for production:
```bash
# Edit environment variables
nano .env
```

**Important variables to set:**
```
# Database
DATABASE_URL=postgresql://user:password@db:5432/actionloop
REDIS_URL=redis://redis:6379/0

# API
API_HOST=0.0.0.0
API_PORT=8000
ENVIRONMENT=production

# Frontend
REACT_APP_API_URL=http://ec2-3-82-9-8.compute-1.amazonaws.com:8000

# AI/ML
AI_MODEL_PATH=/app/models
ENABLE_GPU=false

# Security
SECRET_KEY=your-secret-key-here
JWT_SECRET=your-jwt-secret-here
```

Save and exit (Ctrl+X, Y, Enter in nano)

### Verify docker-compose.yml exists:
```bash
ls -la docker-compose.yml
```

---

## 📤 STEP 4: Deploy Your Application

### Option A: Automatic Deployment (Recommended)

Every time you push to `main`, it automatically deploys:

```bash
# On your local machine
git add .
git commit -m "Deploy to EC2"
git push origin main
```

**GitHub Actions will:**
1. ✅ Checkout your code
2. ✅ Connect to EC2 via SSH
3. ✅ Pull latest code
4. ✅ Build Docker images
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
# Click "Deploy ActionLoop to EC2"
# Click "Run workflow"
# Select environment: production or staging
# Click "Run workflow"
```

### Option C: SSH Direct Deployment

Deploy manually from your local machine:

```bash
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com << 'EOF'
cd /opt/actionloop/ActionLoop-AI-V2
git pull origin main
docker-compose down
docker-compose build
docker-compose up -d
docker-compose ps
EOF
```

---

## 🏥 STEP 5: Monitor Your Application

### View Application Status:

```bash
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com << 'EOF'
cd /opt/actionloop/ActionLoop-AI-V2

# See running containers
docker-compose ps

# View logs (all services)
docker-compose logs

# View logs (specific service, last 50 lines)
docker-compose logs backend --tail=50

# Real-time logs
docker-compose logs -f

# Check resource usage
docker stats
EOF
```

### Access Your Application:

**Frontend:** http://ec2-3-82-9-8.compute-1.amazonaws.com:3000

**Backend API:** http://ec2-3-82-9-8.compute-1.amazonaws.com:8000

**Health Check:** http://ec2-3-82-9-8.compute-1.amazonaws.com:8000/health

---

## 🔧 Troubleshooting

### Issue: "Permission denied" when SSH'ing

**Solution:**
```bash
# Fix SSH key permissions
chmod 600 /path/to/your/key.pem

# Try SSH again
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com
```

### Issue: Containers not starting

```bash
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com << 'EOF'
cd /opt/actionloop/ActionLoop-AI-V2

# Check error logs
docker-compose logs

# Stop all containers
docker-compose down

# Check disk space
df -h

# Check Docker daemon
sudo systemctl restart docker

# Try again
docker-compose up -d
EOF
```

### Issue: Port conflicts (port already in use)

```bash
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com << 'EOF'
# Find process using port
sudo lsof -i :8000
sudo lsof -i :3000

# Kill the process (replace PID with actual number)
sudo kill -9 PID

# Or change ports in docker-compose.yml
nano docker-compose.yml
EOF
```

### Issue: GitHub Actions deployment failed

1. Go to: https://github.com/boratonAJ/ActionLoop-AI-V2/actions
2. Click on the failed workflow
3. Scroll down to see detailed error logs
4. Common issues:
   - SSH key not set in GitHub secrets
   - EC2 instance not running
   - Application directory doesn't exist
   - Docker command failed

---

## 📊 Performance Tuning

For better performance on EC2:

### Increase Docker resources:
```bash
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com << 'EOF'
# Edit docker-compose.yml
nano docker-compose.yml

# Add resource limits to services:
# services:
#   backend:
#     deploy:
#       resources:
#         limits:
#           cpus: '2'
#           memory: 2G
#         reservations:
#           cpus: '1'
#           memory: 1G
EOF
```

### Monitor resource usage:
```bash
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com << 'EOF'
# Real-time stats
docker stats

# Check system memory/CPU
top
free -h
EOF
```

---

## 📝 Logs and Debugging

### View detailed deployment logs:

```bash
# GitHub Actions logs
# Go to: https://github.com/boratonAJ/ActionLoop-AI-V2/actions
# Click workflow run to see real-time logs

# EC2 application logs
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com << 'EOF'
cd /opt/actionloop/ActionLoop-AI-V2

# All logs
docker-compose logs

# Specific service with timestamps
docker-compose logs --timestamps backend

# Follow logs (Ctrl+C to exit)
docker-compose logs -f
EOF
```

---

## 🔄 Rollback to Previous Version

If deployment fails and you need to rollback:

```bash
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com << 'EOF'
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
ssh -i /path/to/your/key.pem ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com << 'EOF'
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

## 📚 Additional Resources

- [Docker Documentation](https://docs.docker.com/)
- [Docker Compose Documentation](https://docs.docker.com/compose/)
- [AWS EC2 Documentation](https://docs.aws.amazon.com/ec2/)
- [GitHub Actions Documentation](https://docs.github.com/en/actions)

---

## ✅ Deployment Checklist

Before your first deployment:

- [ ] EC2 instance is running
- [ ] SSH key is working (`ssh -i key.pem ubuntu@ec2-host` succeeds)
- [ ] Docker and Docker Compose are installed on EC2
- [ ] `EC2_SSH_PRIVATE_KEY` secret is added to GitHub
- [ ] `.env` file is configured for production
- [ ] `docker-compose.yml` exists in repository
- [ ] Repository is pushed to `main` branch

After first deployment:

- [ ] Check GitHub Actions workflow succeeded (green checkmark)
- [ ] SSH into EC2 and verify containers are running (`docker-compose ps`)
- [ ] Test application endpoints (frontend, backend, health check)
- [ ] Check logs for errors (`docker-compose logs`)
- [ ] Save EC2 endpoint URL for future reference

---

**You're all set! 🚀 Your application is now deployment-ready on EC2!**
