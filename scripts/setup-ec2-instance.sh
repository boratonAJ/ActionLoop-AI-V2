#!/bin/bash

# EC2 Instance Setup Script for ActionLoop AI
# This script prepares an Ubuntu EC2 instance for Docker-based deployment
# Run this once on your EC2 instance: bash setup-ec2-instance.sh

set -e  # Exit on error

echo "================================================"
echo "🚀 ActionLoop AI - EC2 Setup Script"
echo "================================================"

# Colors for output
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}Step 1: Update System Packages${NC}"
sudo apt-get update
sudo apt-get upgrade -y

echo -e "${BLUE}Step 2: Install Docker${NC}"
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

echo -e "${BLUE}Step 7: Create Application Directory${NC}"
sudo mkdir -p /opt/actionloop
sudo chown ubuntu:ubuntu /opt/actionloop
cd /opt/actionloop

echo -e "${BLUE}Step 8: Configure Docker to start on boot${NC}"
sudo systemctl enable docker
sudo systemctl start docker

echo -e "${BLUE}Step 9: Set up Swap (improves performance on smaller instances)${NC}"
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab

echo ""
echo -e "${GREEN}================================================"
echo "✅ EC2 Instance Setup Complete!"
echo "================================================${NC}"
echo ""
echo "Next steps:"
echo "1. Clone your repository:"
echo "   git clone https://github.com/boratonAJ/ActionLoop-AI-V2.git"
echo "2. Navigate to the directory:"
echo "   cd /opt/actionloop/ActionLoop-AI-V2"
echo "3. Update your .env file with production settings"
echo "4. Deploy using docker-compose:"
echo "   docker compose --project-directory . -f deployment/compose/docker-compose.yml up -d"
echo ""
echo "GitHub Actions will handle this automatically on future pushes! 🚀"
