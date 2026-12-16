#!/bin/bash
# Quick-start deployment script for ActionLoop AI on Azure for Students
# Usage: bash scripts/startup/deploy-azure-student.sh

set -e
cd "$(dirname "$0")/../.."

RED='\033[0;31m'
GREEN='\033[0;32m'
BLUE='\033[0;34m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

echo -e "${BLUE}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${BLUE}║   ActionLoop AI — Azure for Students Quick-Start Deploy   ║${NC}"
echo -e "${BLUE}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""

# Check prerequisites
echo -e "${YELLOW}[1/5] Checking prerequisites...${NC}"
commands=("az" "docker" "python3" "npm" "git")
for cmd in "${commands[@]}"; do
    if ! command -v "$cmd" &> /dev/null; then
        echo -e "${RED}✗ $cmd not found. Please install it and try again.${NC}"
        exit 1
    fi
done
echo -e "${GREEN}✓ All prerequisites installed${NC}"
echo ""

# Azure login
echo -e "${YELLOW}[2/5] Azure login...${NC}"
if ! az account show &> /dev/null; then
    echo -e "${BLUE}Opening browser for Azure sign-in...${NC}"
    az login --allow-no-subscriptions
fi
SUBSCRIPTION_ID=$(az account show --query id -o tsv)
SUBSCRIPTION_NAME=$(az account show --query name -o tsv)
echo -e "${GREEN}✓ Signed in to subscription: $SUBSCRIPTION_NAME ($SUBSCRIPTION_ID)${NC}"
echo ""

# Configuration
echo -e "${YELLOW}[3/5] Deployment configuration...${NC}"
read -p "Resource group name (default: rg-actionloop-staging): " RG_NAME
RG_NAME="${RG_NAME:-rg-actionloop-staging}"
read -p "Azure region (default: canadacentral): " REGION
REGION="${REGION:-canadacentral}"
echo -e "${GREEN}✓ Deploying to $RG_NAME in $REGION${NC}"
echo ""

# Run deployment
echo -e "${YELLOW}[4/5] Running deployment (this takes 10-15 minutes)...${NC}"
python3 scripts/deploy_azure.py deploy \
    --subscription "$SUBSCRIPTION_ID" \
    --resource-group "$RG_NAME" \
    --location "$REGION"
echo -e "${GREEN}✓ Deployment complete${NC}"
echo ""

# Show credentials
echo -e "${YELLOW}[5/5] Retrieving demo credentials...${NC}"
echo -e "${BLUE}Demo account passwords:${NC}"
python3 scripts/deploy_azure.py credentials --resource-group "$RG_NAME"
echo ""

echo -e "${GREEN}╔════════════════════════════════════════════════════════════╗${NC}"
echo -e "${GREEN}║                 Deployment Successful! 🎉                 ║${NC}"
echo -e "${GREEN}╚════════════════════════════════════════════════════════════╝${NC}"
echo ""
echo -e "Next steps:"
echo -e "1. ${BLUE}Get your app URL:${NC}"
echo -e "   python3 scripts/deploy_azure.py status --resource-group $RG_NAME"
echo -e ""
echo -e "2. ${BLUE}Open in browser${NC} and sign in with admin@actionloop.local"
echo -e ""
echo -e "3. ${BLUE}View logs:${NC}"
echo -e "   python3 scripts/deploy_azure.py logs --resource-group $RG_NAME --app actionloop-api"
echo -e ""
echo -e "4. ${BLUE}Clean up when done:${NC}"
echo -e "   az group delete --name $RG_NAME --yes"
echo ""
