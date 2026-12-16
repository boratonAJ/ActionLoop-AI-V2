#!/bin/bash

# Oracle Cloud Always Free - ActionLoop AI Setup Script
# This script prepares an Oracle Cloud Compute instance (Ubuntu 24.04 ARM64) for Docker deployment
# Run this once on your Oracle Cloud instance: bash setup-oracle-cloud-instance.sh

set -e

echo "================================================"
echo "🚀 ActionLoop AI - Oracle Cloud Setup Script"
echo "================================================"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}Step 1: Update System Packages${NC}"
sudo apt-get update
sudo apt-get upgrade -y

echo -e "${BLUE}Step 2: Install Docker (ARM64 optimized)${NC}"
sudo apt-get install -y \
    apt-transport-https \
    ca-certificates \
    curl \
    gnupg \
    lsb-release

curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /usr/share/keyrings/docker-archive-keyring.gpg

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/usr/share/keyrings/docker-archive-keyring.gpg] https://download.docker.com/linux/ubuntu \
  $(lsb_release -cs) stable" | sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

echo -e "${BLUE}Step 3: Install Docker Compose${NC}"
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

echo -e "${BLUE}Step 4: Add Ubuntu user to Docker group${NC}"
sudo usermod -aG docker ubuntu
newgrp docker << EOF
docker ps
EOF

echo -e "${BLUE}Step 5: Install Git${NC}"
sudo apt-get install -y git

echo -e "${BLUE}Step 6: Install Python and Node.js${NC}"
sudo apt-get install -y python3 python3-pip nodejs npm

echo -e "${BLUE}Step 7: Install Nginx (for HTTPS reverse proxy)${NC}"
sudo apt-get install -y nginx
sudo systemctl enable nginx
sudo systemctl start nginx

echo -e "${BLUE}Step 8: Install Certbot (Let's Encrypt SSL)${NC}"
sudo apt-get install -y certbot python3-certbot-nginx

echo -e "${BLUE}Step 9: Create Application Directory${NC}"
sudo mkdir -p /opt/actionloop
sudo chown ubuntu:ubuntu /opt/actionloop
cd /opt/actionloop

echo -e "${BLUE}Step 10: Configure Docker to start on boot${NC}"
sudo systemctl enable docker
sudo systemctl start docker

echo -e "${BLUE}Step 11: Configure Firewall${NC}"
# OCI Security List should handle this, but we'll set UFW just in case
sudo apt-get install -y ufw
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw --force enable

echo -e "${BLUE}Step 12: Set up Swap (improves performance on ARM)${NC}"
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

echo -e "${BLUE}Step 13: Configure system limits for Docker${NC}"
sudo tee -a /etc/docker/daemon.json > /dev/null <<EOF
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
EOF

sudo systemctl restart docker

echo ""
echo -e "${GREEN}================================================"
echo "✅ Oracle Cloud Instance Setup Complete!"
echo "================================================${NC}"
echo ""
echo "Next steps:"
echo "1. Clone your repository:"
echo "   git clone https://github.com/boratonAJ/ActionLoop-AI-V2.git"
echo "2. Navigate to the directory:"
echo "   cd /opt/actionloop/ActionLoop-AI-V2"
echo "3. Configure your domain (optional):"
echo "   sudo certbot certonly --standalone -d yourdomain.com"
echo "4. Update your .env file with production settings"
echo "5. Update Nginx configuration"
echo "6. Deploy using docker-compose:"
echo "   docker compose --project-directory . -f deployment/compose/docker-compose.yml up -d"
echo ""
echo "GitHub Actions will handle this automatically on future pushes! 🚀"
