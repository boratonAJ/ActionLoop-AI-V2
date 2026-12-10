# OCI Secrets Setup - Complete Step-by-Step Guide

## Prerequisites
- OCI Account with subscription ID: `6c2351bd-39c9-46fc-adcf-b28bbc593c9d`
- Access to OCI Console
- Local terminal with OCI CLI installed
- SSH key pair for access

---

## 1️⃣ Install OCI CLI

```bash
# macOS (using Homebrew)
brew install oci-cli

# Or using pip
pip install oci-cli

# Verify installation
oci --version
```

---

## 2️⃣ Get Your OCI Account Information

### Visit OCI Console:
1. Go to: https://www.oracle.com/cloud/sign-in/
2. Sign in with your account
3. Click your **user icon** (top-right) → **User Settings**

### From User Settings:
- Copy your **User OCID** (looks like `ocid1.user.oc1..aaaaaa...`)
- Copy your **Tenancy OCID** (from same page, under "Tenancy")

```bash
# Save these for later
export OCI_USER_OCID="ocid1.user.oc1..aaaaaa..."
export OCI_TENANCY_OCID="ocid1.tenancy.oc1..aaaaaa..."
```

---

## 3️⃣ Create OCI API Key

### Generate RSA Key Pair

```bash
# Create .oci directory
mkdir -p ~/.oci

# Generate private key (2048-bit)
openssl genrsa -out ~/.oci/oci_api_key.pem 2048

# Generate public key
openssl rsa -in ~/.oci/oci_api_key.pem -pubout -out ~/.oci/oci_api_key_public.pem

# Set correct permissions
chmod 600 ~/.oci/oci_api_key.pem
chmod 644 ~/.oci/oci_api_key_public.pem

# Display the public key (you'll need to upload this)
cat ~/.oci/oci_api_key_public.pem
```

### Upload Public Key to OCI Console

1. Go to OCI Console → User Settings
2. Click **API Keys** (left sidebar)
3. Click **Add API Key**
4. Select **Paste Public Key**
5. Paste content from `~/.oci/oci_api_key_public.pem`
6. Click **Add**
7. **Copy the fingerprint** that appears (you'll need it)

```bash
# Save fingerprint
export OCI_KEY_FINGERPRINT="ab:cd:ef:12:34:56:78:90:ab:cd:ef:12:34:56:78:90"
```

---

## 4️⃣ Create OCI Config File

```bash
cat > ~/.oci/config << EOF
[DEFAULT]
user=$OCI_USER_OCID
fingerprint=$OCI_KEY_FINGERPRINT
key_file=$HOME/.oci/oci_api_key.pem
tenancy=$OCI_TENANCY_OCID
region=us-phoenix-1
EOF

chmod 600 ~/.oci/config

# Test the connection
oci iam user get --user-id $OCI_USER_OCID
```

If successful, you'll see your user details printed.

---

## 5️⃣ Get OCI_CONFIG Secret (Base64-Encoded)

```bash
# Display config (verify it looks correct first)
cat ~/.oci/config

# Encode to base64
OCI_CONFIG_B64=$(cat ~/.oci/config | base64)
echo "$OCI_CONFIG_B64"
```

**Save output** - this is your `OCI_CONFIG` secret value.

---

## 6️⃣ Get OCI_PRIVATE_KEY Secret (Base64-Encoded)

```bash
# Display private key
cat ~/.oci/oci_api_key.pem

# Encode to base64
OCI_PRIVATE_KEY_B64=$(cat ~/.oci/oci_api_key.pem | base64)
echo "$OCI_PRIVATE_KEY_B64"
```

**Save output** - this is your `OCI_PRIVATE_KEY` secret value.

---

## 7️⃣ Get OCI_TENANCY_OCID & OCI_NAMESPACE

### OCI_TENANCY_OCID
Already obtained in Step 2. It looks like:
```
ocid1.tenancy.oc1..aaaaaa...
```

### OCI_NAMESPACE

```bash
# Method 1: Using OCI CLI
oci os ns get

# Output example:
# {
#   "data": "mynamespace"
# }
```

**Save the namespace value** - this is your `OCI_NAMESPACE` secret.

---

## 8️⃣ Get OCI_COMPARTMENT_ID

```bash
# List all compartments in your tenancy
oci iam compartment list --all --query "data[].id" --output table

# Or get the root compartment
oci iam compartment get --compartment-id $OCI_TENANCY_OCID --query "data.id" --raw-output
```

You'll see output like:
```
ocid1.compartment.oc1..aaaaaa...
```

**Save this** - this is your `OCI_COMPARTMENT_ID` secret.

---

## 9️⃣ Get OCI_SUBNET_ID

### Create a VCN (Virtual Cloud Network) first

```bash
# Create VCN
VCN=$(oci network vcn create \
  --cidr-block "10.0.0.0/16" \
  --display-name "actionloop-vcn" \
  --compartment-id $OCI_COMPARTMENT_ID \
  --query "data.id" \
  --raw-output)

echo "VCN ID: $VCN"

# Create subnet
SUBNET=$(oci network subnet create \
  --vcn-id $VCN \
  --cidr-block "10.0.1.0/24" \
  --display-name "actionloop-subnet" \
  --compartment-id $OCI_COMPARTMENT_ID \
  --query "data.id" \
  --raw-output)

echo "SUBNET ID: $SUBNET"
```

**Save the SUBNET ID** - this is your `OCI_SUBNET_ID` secret.

### Or get existing subnet:

```bash
# List existing subnets
oci network subnet list \
  --compartment-id $OCI_COMPARTMENT_ID \
  --query "data[].id" \
  --output table
```

---

## 🔟 Get OCI_SSH_PUBLIC_KEY & OCI_SSH_PRIVATE_KEY

### Generate SSH Key Pair (if you don't have one)

```bash
# Generate SSH key (press Enter when prompted for passphrase)
ssh-keygen -t rsa -b 4096 -f ~/.ssh/id_rsa

# Display public key
cat ~/.ssh/id_rsa.pub

# Display private key
cat ~/.ssh/id_rsa
```

### Or use existing keys:

```bash
# Display public key
cat ~/.ssh/id_rsa.pub

# Display private key
cat ~/.ssh/id_rsa
```

**Save both outputs** for GitHub secrets.

---

## 1️⃣1️⃣ Setup OCI Container Registry Credentials

### Enable OCI Container Registry

1. Go to OCI Console → Developer Services → Container Registry
2. Select region: **us-phoenix-1**
3. Create a repository or note existing one

### Generate OCI Registry Auth Token

```bash
# Generate auth token
oci iam auth-token create \
  --user-id $OCI_USER_OCID \
  --description "GitHub Actions" \
  --query "data.token" \
  --raw-output
```

**Save this token** - this is your `OCI_DOCKER_PASSWORD`.

### Get OCI_DOCKER_USERNAME

```bash
# Format: namespace/username@email
OCI_DOCKER_USERNAME="${OCI_NAMESPACE}/$(echo $OCI_USER_OCID | cut -d'.' -f6)"

# Or use email format:
# OCI_DOCKER_USERNAME="${OCI_NAMESPACE}/your_email@example.com"

echo "$OCI_DOCKER_USERNAME"
```

**Save this** - this is your `OCI_DOCKER_USERNAME` secret.

---

## 1️⃣2️⃣ Create OCI_DOCKER_AUTH_B64

```bash
# Create base64 encoded auth
# Format: username:password

OCI_DOCKER_AUTH_B64=$(echo -n "${OCI_DOCKER_USERNAME}:${OCI_DOCKER_PASSWORD}" | base64)

echo "$OCI_DOCKER_AUTH_B64"
```

**Save output** - this is your `OCI_DOCKER_AUTH_B64` secret.

---

## 🔧 Create GitHub Secrets

### Using GitHub CLI

```bash
# Set repository
REPO="boratonAJ/ActionLoop-AI-V2"

# OCI Config & Keys
gh secret set OCI_CONFIG --body "$(cat ~/.oci/config | base64)" -R $REPO
gh secret set OCI_PRIVATE_KEY --body "$(cat ~/.oci/oci_api_key.pem | base64)" -R $REPO

# OCI Account Details
gh secret set OCI_TENANCY_OCID --body "$OCI_TENANCY_OCID" -R $REPO
gh secret set OCI_COMPARTMENT_ID --body "$OCI_COMPARTMENT_ID" -R $REPO
gh secret set OCI_NAMESPACE --body "$OCI_NAMESPACE" -R $REPO
gh secret set OCI_SUBNET_ID --body "$SUBNET" -R $REPO

# Docker Registry
gh secret set OCI_DOCKER_USERNAME --body "$OCI_DOCKER_USERNAME" -R $REPO
gh secret set OCI_DOCKER_PASSWORD --body "$OCI_DOCKER_PASSWORD" -R $REPO
gh secret set OCI_DOCKER_AUTH_B64 --body "$OCI_DOCKER_AUTH_B64" -R $REPO

# SSH Keys
gh secret set OCI_SSH_PUBLIC_KEY --body "$(cat ~/.ssh/id_rsa.pub)" -R $REPO
gh secret set OCI_SSH_PRIVATE_KEY --body "$(cat ~/.ssh/id_rsa)" -R $REPO

echo "✅ All secrets created!"
```

### Or use GitHub UI

1. Go to: https://github.com/boratonAJ/ActionLoop-AI-V2/settings/secrets/actions
2. Click **New repository secret**
3. Add each secret one by one:

| Secret | Value |
|--------|-------|
| `OCI_CONFIG` | (base64 from Step 5) |
| `OCI_PRIVATE_KEY` | (base64 from Step 6) |
| `OCI_TENANCY_OCID` | (from Step 2) |
| `OCI_COMPARTMENT_ID` | (from Step 8) |
| `OCI_NAMESPACE` | (from Step 7) |
| `OCI_SUBNET_ID` | (from Step 9) |
| `OCI_DOCKER_USERNAME` | (from Step 11) |
| `OCI_DOCKER_PASSWORD` | (auth token from Step 11) |
| `OCI_DOCKER_AUTH_B64` | (base64 from Step 12) |
| `OCI_SSH_PUBLIC_KEY` | (from ~/.ssh/id_rsa.pub) |
| `OCI_SSH_PRIVATE_KEY` | (from ~/.ssh/id_rsa) |

---

## ✅ Verify All Secrets Are Set

```bash
# List all secrets
gh secret list -R boratonAJ/ActionLoop-AI-V2

# Should show all 11 secrets
```

---

## 🚀 Ready to Deploy!

Once all secrets are set, you can trigger the deployment:

```bash
# Via CLI
gh workflow run deploy-oci-cloud.yml \
  -f environment=production \
  -f instance_shape=VM.Standard.E4.Flex \
  --ref main

# Check status
gh run list --workflow=deploy-oci-cloud.yml --limit=1
```

---

## 📋 Summary Checklist

- [ ] OCI CLI installed
- [ ] API key created and uploaded
- [ ] OCI config file created (~/.oci/config)
- [ ] `OCI_CONFIG` secret set
- [ ] `OCI_PRIVATE_KEY` secret set
- [ ] `OCI_TENANCY_OCID` secret set
- [ ] `OCI_COMPARTMENT_ID` secret set
- [ ] `OCI_NAMESPACE` secret set
- [ ] VCN and Subnet created
- [ ] `OCI_SUBNET_ID` secret set
- [ ] Auth token generated
- [ ] `OCI_DOCKER_USERNAME` secret set
- [ ] `OCI_DOCKER_PASSWORD` secret set
- [ ] `OCI_DOCKER_AUTH_B64` secret set
- [ ] SSH keys generated
- [ ] `OCI_SSH_PUBLIC_KEY` secret set
- [ ] `OCI_SSH_PRIVATE_KEY` secret set
- [ ] All 11 secrets verified in GitHub

✅ Ready to deploy!
