# OCI Secrets Setup - Quick Start

## 🎯 Choose Your Path

### Option A: Automated Setup (Recommended)
```bash
bash scripts/setup_oci_secrets.sh
```
Automatically collects all secrets and creates GitHub actions secrets.

### Option B: Manual Setup
Follow the detailed guide below.

---

## 🔥 Quick Reference

| Secret | How to Get | Command |
|--------|-----------|---------|
| `OCI_CONFIG` | OCI Console → User Settings | `cat ~/.oci/config \| base64` |
| `OCI_PRIVATE_KEY` | Generate locally | `cat ~/.oci/oci_api_key.pem \| base64` |
| `OCI_TENANCY_OCID` | OCI Console → Tenancy | Copy from console |
| `OCI_COMPARTMENT_ID` | OCI Console or CLI | `oci iam compartment list` |
| `OCI_NAMESPACE` | OCI CLI | `oci os ns get` |
| `OCI_SUBNET_ID` | Create VCN/Subnet | `oci network subnet list` |
| `OCI_DOCKER_USERNAME` | Namespace + username | `$NAMESPACE/user@email` |
| `OCI_DOCKER_PASSWORD` | OCI Console → Auth Token | Generate in console |
| `OCI_DOCKER_AUTH_B64` | Encode username:password | `echo -n "user:pass" \| base64` |
| `OCI_SSH_PUBLIC_KEY` | Generate or copy | `cat ~/.ssh/id_rsa.pub` |
| `OCI_SSH_PRIVATE_KEY` | Generate or copy | `cat ~/.ssh/id_rsa` |

---

## 📋 Step-by-Step (Manual)

### 1. Setup OCI CLI
```bash
brew install oci-cli  # or: pip install oci-cli
oci --version
```

### 2. Create API Key
```bash
mkdir -p ~/.oci
openssl genrsa -out ~/.oci/oci_api_key.pem 2048
openssl rsa -in ~/.oci/oci_api_key.pem -pubout -out ~/.oci/oci_api_key_public.pem
chmod 600 ~/.oci/oci_api_key.pem
cat ~/.oci/oci_api_key_public.pem  # Copy this to OCI Console
```

### 3. Upload Public Key to OCI
1. Go to: https://www.oracle.com/cloud/sign-in/
2. Sign in
3. Click your user icon → **User Settings**
4. Click **API Keys** (left sidebar)
5. Click **Add API Key**
6. Paste the public key from above
7. Click **Add**
8. **Save the fingerprint** that appears

### 4. Create OCI Config
```bash
# Get these values from OCI Console:
export OCI_USER_OCID="ocid1.user.oc1..aaaaaa..."
export OCI_TENANCY_OCID="ocid1.tenancy.oc1..aaaaaa..."
export OCI_KEY_FINGERPRINT="ab:cd:ef:12:34:56:78:90:ab:cd:ef:12:34:56:78:90"

cat > ~/.oci/config << EOF
[DEFAULT]
user=$OCI_USER_OCID
fingerprint=$OCI_KEY_FINGERPRINT
key_file=$HOME/.oci/oci_api_key.pem
tenancy=$OCI_TENANCY_OCID
region=us-phoenix-1
EOF

chmod 600 ~/.oci/config
oci iam user get --user-id $OCI_USER_OCID  # Test connection
```

### 5. Create Network
```bash
export OCI_COMPARTMENT_ID="$OCI_TENANCY_OCID"  # or your compartment OCID

# Create VCN
VCN=$(oci network vcn create \
  --cidr-block "10.0.0.0/16" \
  --display-name "actionloop-vcn" \
  --compartment-id $OCI_COMPARTMENT_ID \
  --query "data.id" --raw-output)

# Create Subnet
SUBNET=$(oci network subnet create \
  --vcn-id $VCN \
  --cidr-block "10.0.1.0/24" \
  --display-name "actionloop-subnet" \
  --compartment-id $OCI_COMPARTMENT_ID \
  --query "data.id" --raw-output)

echo "SUBNET: $SUBNET"
```

### 6. Get OCI Namespace
```bash
export OCI_NAMESPACE=$(oci os ns get --query 'data' --raw-output)
echo $OCI_NAMESPACE
```

### 7. Create SSH Keys
```bash
ssh-keygen -t rsa -b 4096 -f ~/.ssh/id_rsa -N ""
cat ~/.ssh/id_rsa.pub
cat ~/.ssh/id_rsa
```

### 8. Create Auth Token
1. Go to: https://www.oracle.com/cloud/sign-in/
2. Sign in
3. Click your user icon → **User Settings**
4. Click **Auth Tokens** (left sidebar)
5. Click **Generate Token**
6. Copy the token value (you'll only see it once!)
7. Save it - this is your `OCI_DOCKER_PASSWORD`

### 9. Collect All Secrets
```bash
# 1. OCI_CONFIG (base64)
cat ~/.oci/config | base64

# 2. OCI_PRIVATE_KEY (base64)
cat ~/.oci/oci_api_key.pem | base64

# 3. OCI_TENANCY_OCID
echo $OCI_TENANCY_OCID

# 4. OCI_COMPARTMENT_ID
echo $OCI_COMPARTMENT_ID

# 5. OCI_NAMESPACE
echo $OCI_NAMESPACE

# 6. OCI_SUBNET_ID
echo $SUBNET

# 7. OCI_DOCKER_USERNAME
echo "${OCI_NAMESPACE}/$(echo $OCI_USER_OCID | cut -d'.' -f6)"

# 8. OCI_DOCKER_PASSWORD
# (From Step 8 above)

# 9. OCI_DOCKER_AUTH_B64
echo -n "username:password" | base64

# 10. OCI_SSH_PUBLIC_KEY
cat ~/.ssh/id_rsa.pub

# 11. OCI_SSH_PRIVATE_KEY
cat ~/.ssh/id_rsa
```

---

## 🔑 Add to GitHub

Using GitHub CLI:
```bash
REPO="boratonAJ/ActionLoop-AI-V2"

gh secret set OCI_CONFIG --body "..." -R $REPO
gh secret set OCI_PRIVATE_KEY --body "..." -R $REPO
gh secret set OCI_TENANCY_OCID --body "$OCI_TENANCY_OCID" -R $REPO
gh secret set OCI_COMPARTMENT_ID --body "$OCI_COMPARTMENT_ID" -R $REPO
gh secret set OCI_NAMESPACE --body "$OCI_NAMESPACE" -R $REPO
gh secret set OCI_SUBNET_ID --body "$SUBNET" -R $REPO
gh secret set OCI_DOCKER_USERNAME --body "..." -R $REPO
gh secret set OCI_DOCKER_PASSWORD --body "..." -R $REPO
gh secret set OCI_DOCKER_AUTH_B64 --body "..." -R $REPO
gh secret set OCI_SSH_PUBLIC_KEY --body "..." -R $REPO
gh secret set OCI_SSH_PRIVATE_KEY --body "..." -R $REPO

# Verify
gh secret list -R $REPO
```

Or via GitHub UI:
1. Go to: https://github.com/boratonAJ/ActionLoop-AI-V2/settings/secrets/actions
2. Click **New repository secret**
3. Add each secret

---

## ✅ Verify Setup

```bash
# Check all secrets are set
gh secret list -R boratonAJ/ActionLoop-AI-V2

# Should show 11 secrets
```

---

## 🚀 Deploy

```bash
gh workflow run deploy-oci-cloud.yml \
  -f environment=production \
  -f instance_shape=VM.Standard.E4.Flex \
  --ref main

# Watch progress
gh run list --workflow=deploy-oci-cloud.yml --limit=1
```

---

## 📚 Detailed Guide

For complete step-by-step instructions, see: [OCI_SECRETS_GUIDE.md](./OCI_SECRETS_GUIDE.md)
