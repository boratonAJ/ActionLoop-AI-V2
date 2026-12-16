#!/bin/bash

# Upgrade Docker to latest version on Oracle Cloud instance
# Run this on your existing Oracle Cloud instance to upgrade Docker Compose

set -e

echo "================================================"
echo "🔄 Upgrading Docker on Oracle Cloud"
echo "================================================"

GREEN='\033[0;32m'
BLUE='\033[0;34m'
NC='\033[0m'

echo -e "${BLUE}Step 1: Check current Docker version${NC}"
docker --version
docker-compose --version

echo -e "${BLUE}Step 2: Add Docker repository (if not already added)${NC}"
sudo apt-get update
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

echo -e "${BLUE}Step 3: Update package list${NC}"
sudo apt-get update

echo -e "${BLUE}Step 4: Upgrade Docker${NC}"
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin

echo -e "${BLUE}Step 5: Upgrade Docker Compose (standalone)${NC}"
sudo curl -L "https://github.com/docker/compose/releases/latest/download/docker-compose-$(uname -s)-$(uname -m)" -o /usr/local/bin/docker-compose
sudo chmod +x /usr/local/bin/docker-compose

echo -e "${BLUE}Step 6: Restart Docker${NC}"
sudo systemctl restart docker

echo -e "${BLUE}Step 7: Verify new versions${NC}"
docker --version
docker-compose --version

echo ""
echo -e "${GREEN}================================================"
echo "✅ Docker upgrade complete!"
echo "================================================${NC}"
echo ""
echo "You can now deploy with:"
echo "cd /opt/actionloop/ActionLoop-AI-V2"
echo "docker compose --project-directory . -f deployment/compose/docker-compose.yml up -d"
