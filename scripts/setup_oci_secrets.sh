#!/bin/bash
# Automated OCI Secrets Collection and GitHub Setup
# Usage: ./scripts/setup_oci_secrets.sh

set -e

REPO="boratonAJ/ActionLoop-AI-V2"

echo "🚀 OCI Secrets Setup Script"
echo "=============================="
echo ""

# Check prerequisites
echo "✓ Checking prerequisites..."
command -v oci &> /dev/null || { echo "❌ OCI CLI not installed"; exit 1; }
command -v gh &> /dev/null || { echo "❌ GitHub CLI not installed"; exit 1; }

# Step 1: OCI API Key
echo ""
echo "📝 Step 1: OCI API Key Setup"
echo "----------------------------"

if [ ! -f ~/.oci/oci_api_key.pem ]; then
  echo "Generating API key pair..."
  mkdir -p ~/.oci
  openssl genrsa -out ~/.oci/oci_api_key.pem 2048
  openssl rsa -in ~/.oci/oci_api_key.pem -pubout -out ~/.oci/oci_api_key_public.pem
  chmod 600 ~/.oci/oci_api_key.pem
  
  echo ""
  echo "⚠️  PUBLIC KEY (upload to OCI Console):"
  cat ~/.oci/oci_api_key_public.pem
  echo ""
  read -p "✓ Upload the public key to OCI Console and press Enter..."
fi

# Step 2: OCI Config
echo ""
echo "🔧 Step 2: OCI Configuration"
echo "----------------------------"

if [ ! -f ~/.oci/config ]; then
  read -p "Enter OCI User OCID: " OCI_USER_OCID
  read -p "Enter OCI Tenancy OCID: " OCI_TENANCY_OCID
  read -p "Enter API Key Fingerprint: " OCI_KEY_FINGERPRINT
  
  cat > ~/.oci/config << EOF
[DEFAULT]
user=$OCI_USER_OCID
fingerprint=$OCI_KEY_FINGERPRINT
key_file=$HOME/.oci/oci_api_key.pem
tenancy=$OCI_TENANCY_OCID
region=us-phoenix-1
EOF
  chmod 600 ~/.oci/config
  echo "✓ OCI config created"
else
  echo "✓ OCI config already exists"
fi

# Step 3: Gather credentials
echo ""
echo "📋 Step 3: Collecting OCI Information"
echo "-------------------------------------"

# Source OCI config
source <(grep -v '^#' ~/.oci/config | grep -E '^(user|tenancy|fingerprint|key_file|region)=' | sed 's/^/export OCI_/' | sed 's/=/=/g')

# Test connection
echo "Testing OCI connection..."
if ! oci iam user get --user-id $OCI_USER &> /dev/null; then
  echo "❌ Cannot connect to OCI. Check your credentials."
  exit 1
fi
echo "✓ OCI connection successful"

# Get namespace
echo "Fetching OCI namespace..."
OCI_NAMESPACE=$(oci os ns get --query 'data' --raw-output)
echo "✓ Namespace: $OCI_NAMESPACE"

# Get compartment
echo "Fetching compartment ID..."
OCI_COMPARTMENT_ID=$OCI_TENANCY
echo "✓ Compartment ID: $OCI_COMPARTMENT_ID"

# Step 4: Check/Create Network
echo ""
echo "🌐 Step 4: Checking Network Setup"
echo "--------------------------------"

# Check for existing VCN
VCN=$(oci network vcn list \
  --compartment-id $OCI_COMPARTMENT_ID \
  --display-name "actionloop-vcn" \
  --query "data[0].id" \
  --raw-output 2>/dev/null || echo "")

if [ -z "$VCN" ] || [ "$VCN" = "null" ]; then
  echo "Creating VCN..."
  VCN=$(oci network vcn create \
    --cidr-block "10.0.0.0/16" \
    --display-name "actionloop-vcn" \
    --compartment-id $OCI_COMPARTMENT_ID \
    --query "data.id" \
    --raw-output)
  echo "✓ VCN created: $VCN"
else
  echo "✓ VCN found: $VCN"
fi

# Check for existing subnet
SUBNET=$(oci network subnet list \
  --compartment-id $OCI_COMPARTMENT_ID \
  --display-name "actionloop-subnet" \
  --query "data[0].id" \
  --raw-output 2>/dev/null || echo "")

if [ -z "$SUBNET" ] || [ "$SUBNET" = "null" ]; then
  echo "Creating subnet..."
  SUBNET=$(oci network subnet create \
    --vcn-id $VCN \
    --cidr-block "10.0.1.0/24" \
    --display-name "actionloop-subnet" \
    --compartment-id $OCI_COMPARTMENT_ID \
    --query "data.id" \
    --raw-output)
  echo "✓ Subnet created: $SUBNET"
else
  echo "✓ Subnet found: $SUBNET"
fi

# Step 5: SSH Keys
echo ""
echo "🔐 Step 5: SSH Keys"
echo "------------------"

if [ ! -f ~/.ssh/id_rsa ]; then
  echo "Generating SSH key pair..."
  ssh-keygen -t rsa -b 4096 -f ~/.ssh/id_rsa -N ""
fi
echo "✓ SSH keys ready"

OCI_SSH_PUBLIC_KEY=$(cat ~/.ssh/id_rsa.pub)
OCI_SSH_PRIVATE_KEY=$(cat ~/.ssh/id_rsa)

# Step 6: Docker Registry
echo ""
echo "🐳 Step 6: Docker Registry Credentials"
echo "-------------------------------------"

echo "⚠️  You need to generate an auth token in OCI Console:"
echo "   1. Go to OCI Console → User Settings → Auth Tokens"
echo "   2. Click 'Generate Token'"
echo "   3. Copy the token value"
echo ""
read -sp "Paste your OCI Auth Token: " OCI_DOCKER_PASSWORD
echo ""

OCI_DOCKER_USERNAME="${OCI_NAMESPACE}/$(echo $OCI_USER | cut -d'.' -f6)"
OCI_DOCKER_AUTH_B64=$(echo -n "${OCI_DOCKER_USERNAME}:${OCI_DOCKER_PASSWORD}" | base64)

echo "✓ Registry credentials ready"

# Step 7: Create GitHub Secrets
echo ""
echo "📤 Step 7: Creating GitHub Secrets"
echo "--------------------------------"

gh secret set OCI_CONFIG --body "$(cat ~/.oci/config | base64)" -R $REPO
echo "✓ OCI_CONFIG"

gh secret set OCI_PRIVATE_KEY --body "$(cat ~/.oci/oci_api_key.pem | base64)" -R $REPO
echo "✓ OCI_PRIVATE_KEY"

gh secret set OCI_TENANCY_OCID --body "$OCI_TENANCY" -R $REPO
echo "✓ OCI_TENANCY_OCID"

gh secret set OCI_COMPARTMENT_ID --body "$OCI_COMPARTMENT_ID" -R $REPO
echo "✓ OCI_COMPARTMENT_ID"

gh secret set OCI_NAMESPACE --body "$OCI_NAMESPACE" -R $REPO
echo "✓ OCI_NAMESPACE"

gh secret set OCI_SUBNET_ID --body "$SUBNET" -R $REPO
echo "✓ OCI_SUBNET_ID"

gh secret set OCI_DOCKER_USERNAME --body "$OCI_DOCKER_USERNAME" -R $REPO
echo "✓ OCI_DOCKER_USERNAME"

gh secret set OCI_DOCKER_PASSWORD --body "$OCI_DOCKER_PASSWORD" -R $REPO
echo "✓ OCI_DOCKER_PASSWORD"

gh secret set OCI_DOCKER_AUTH_B64 --body "$OCI_DOCKER_AUTH_B64" -R $REPO
echo "✓ OCI_DOCKER_AUTH_B64"

gh secret set OCI_SSH_PUBLIC_KEY --body "$OCI_SSH_PUBLIC_KEY" -R $REPO
echo "✓ OCI_SSH_PUBLIC_KEY"

gh secret set OCI_SSH_PRIVATE_KEY --body "$OCI_SSH_PRIVATE_KEY" -R $REPO
echo "✓ OCI_SSH_PRIVATE_KEY"

# Step 8: Verification
echo ""
echo "✅ All Secrets Created!"
echo "======================"
echo ""
echo "Verifying secrets..."
gh secret list -R $REPO

echo ""
echo "🚀 Ready to deploy!"
echo ""
echo "Trigger deployment:"
echo "  gh workflow run deploy-oci-cloud.yml \\"
echo "    -f environment=production \\"
echo "    -f instance_shape=VM.Standard.E4.Flex \\"
echo "    --ref main"
