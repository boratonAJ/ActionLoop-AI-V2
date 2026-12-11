# Oracle Cloud Deployment Secrets Setup Guide

## Required GitHub Secrets for OCI Deployment

Add these secrets to your GitHub repository settings: `Settings > Secrets and variables > Actions`

### 1. OCI Configuration and Credentials

#### `OCI_CONFIG` (base64-encoded)
Your OCI config file. First, get your OCI config:
```bash
cat ~/.oci/config | base64
```
Then create the secret with the base64 output.

#### `OCI_PRIVATE_KEY` (base64-encoded)
Your OCI API private key:
```bash
cat ~/.oci/oci_api_key.pem | base64
```

### 2. OCI Account Details

#### `OCI_TENANCY_OCID`
Your tenancy OCID (found in OCI console):
```
ocid1.tenancy.oc1..aaaaaa...
```

#### `OCI_COMPARTMENT_ID`
The compartment where resources will be created:
```
ocid1.compartment.oc1..aaaaaa...
```

#### `OCI_NAMESPACE`
Your OCI namespace (usually your tenancy name):
```
mynamespace
```

#### `OCI_SUBNET_ID`
The subnet where the instance will be created:
```
ocid1.subnet.oc1.phx.aaaaaa...
```

### 3. Docker Registry Access

#### `OCI_DOCKER_USERNAME`
For OCIR authentication:
```
mynamespace/username@example.com
```

#### `OCI_DOCKER_PASSWORD`
Your OCIR authentication token or password.

#### `OCI_DOCKER_AUTH_B64` (base64-encoded)
Base64 encoded authentication for docker login:
```bash
echo -n "username:password" | base64
```

### 4. SSH Access

#### `OCI_SSH_PUBLIC_KEY`
Your public SSH key (content of ~/.ssh/id_rsa.pub):
```
ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAABAQC...
```

#### `OCI_SSH_PRIVATE_KEY`
Your private SSH key (content of ~/.ssh/id_rsa):
```
-----BEGIN OPENSSH PRIVATE KEY-----
b3BlbnNzaC1rZXktdjEAAAAABG5vbmUtbm9uZS1ub25lAAAA...
-----END OPENSSH PRIVATE KEY-----
```

### 5. SSL/TLS Certificates (Optional)

#### `OCI_SSL_CERTIFICATE` (base64-encoded)
Your SSL certificate file:
```bash
cat /path/to/cert.pem | base64
```

#### `OCI_SSL_PRIVATE_KEY` (base64-encoded)
Your SSL private key:
```bash
cat /path/to/key.pem | base64
```

### 6. Domain Configuration

#### `OCI_PROD_DOMAIN`
Your production domain:
```
app.example.com
```

#### `OCI_STAGING_DOMAIN`
Your staging domain:
```
staging-app.example.com
```

#### `OCI_PROD_SSL_CERT`
Production SSL certificate path.

#### `OCI_STAGING_SSL_CERT`
Staging SSL certificate path.

## Setup Steps

### 1. Create OCI API Key

```bash
# Generate API key
mkdir -p ~/.oci
openssl genrsa -out ~/.oci/oci_api_key.pem 2048
openssl pkcs8 -topk8 -inform PEM -in ~/.oci/oci_api_key.pem -outform PEM -nocrypt -out ~/.oci/oci_api_key_no_pass.pem

# Get public key fingerprint
openssl rsa -in ~/.oci/oci_api_key.pem -pubout | openssl rsa -pubin -outform DER | openssl dgst -sha256 -hex
```

### 2. Create OCI Config

```bash
cat > ~/.oci/config << EOF
[DEFAULT]
user=ocid1.user.oc1..aaaaaa...
fingerprint=YOUR_KEY_FINGERPRINT
key_file=/home/username/.oci/oci_api_key.pem
tenancy=ocid1.tenancy.oc1..aaaaaa...
region=us-phoenix-1
EOF

chmod 600 ~/.oci/config ~/.oci/oci_api_key.pem
```

### 3. Create GitHub Secrets

```bash
#!/bin/bash
REPO="boratonAJ/ActionLoop-AI-V2"

# OCI credentials
gh secret set OCI_CONFIG --body "$(cat ~/.oci/config | base64)" -R $REPO
gh secret set OCI_PRIVATE_KEY --body "$(cat ~/.oci/oci_api_key.pem | base64)" -R $REPO
gh secret set OCI_TENANCY_OCID --body "ocid1.tenancy.oc1..." -R $REPO
gh secret set OCI_COMPARTMENT_ID --body "ocid1.compartment.oc1..." -R $REPO
gh secret set OCI_NAMESPACE --body "mynamespace" -R $REPO
gh secret set OCI_SUBNET_ID --body "ocid1.subnet.oc1.phx..." -R $REPO

# Docker registry
gh secret set OCI_DOCKER_USERNAME --body "mynamespace/user@example.com" -R $REPO
gh secret set OCI_DOCKER_PASSWORD --body "your_ocir_password" -R $REPO
gh secret set OCI_DOCKER_AUTH_B64 --body "$(echo -n 'user:pass' | base64)" -R $REPO

# SSH keys
gh secret set OCI_SSH_PUBLIC_KEY --body "$(cat ~/.ssh/id_rsa.pub)" -R $REPO
gh secret set OCI_SSH_PRIVATE_KEY --body "$(cat ~/.ssh/id_rsa)" -R $REPO

# SSL certificates (if available)
gh secret set OCI_SSL_CERTIFICATE --body "$(cat /path/to/cert.pem | base64)" -R $REPO
gh secret set OCI_SSL_PRIVATE_KEY --body "$(cat /path/to/key.pem | base64)" -R $REPO

# Domains
gh secret set OCI_PROD_DOMAIN --body "app.example.com" -R $REPO
gh secret set OCI_STAGING_DOMAIN --body "staging-app.example.com" -R $REPO
```

## Triggering the Deployment

### Via GitHub UI
1. Go to Actions → "Deploy to Oracle Cloud Infrastructure"
2. Click "Run workflow"
3. Select environment (staging/production)
4. Select instance shape (VM.Standard.E4.Flex recommended)
5. Click "Run workflow"

### Via CLI
```bash
gh workflow run deploy-oci-cloud.yml \
  -f environment=production \
  -f instance_shape=VM.Standard.E4.Flex \
  --ref main
```

## Monitoring the Deployment

Watch the workflow progress in GitHub Actions:
```bash
gh run list --workflow=deploy-oci-cloud.yml --limit=5
```

Check logs:
```bash
gh run view <run-id> --log
```

## Post-Deployment

After deployment succeeds:

1. **Access Application**
   ```
   http://<PUBLIC_IP>:8080
   ```

2. **Configure Domain**
   - Update DNS records to point to public IP
   - Configure SSL/TLS certificates

3. **Security Configuration**
   - Update OCI security group rules
   - Restrict access to necessary ports
   - Enable SSL/TLS

4. **Monitor Costs**
   - Check OCI console for resource usage
   - Set up billing alerts

## Stopping the Instance

To avoid charges, terminate the instance when done:

```bash
oci compute instance terminate --instance-id <INSTANCE_ID>
```

Or via GitHub Actions secrets in a cleanup workflow.

## Troubleshooting

### Cannot connect to instance
- Verify SSH key is correct
- Check security group rules
- Ensure instance is in RUNNING state

### Docker registry authentication fails
- Verify OCIR credentials are correct
- Check namespace is spelled correctly

### Application not starting
- Check deployment logs in GitHub Actions
- SSH into instance and check docker compose logs
- Review environment variables are set correctly

## Cost Estimation

For VM.Standard.E4.Flex (2 OCPUs, 16 GB RAM):
- Compute: ~$0.10/hour
- Storage (100GB): ~$0.05/month
- Outbound traffic: ~$0.01/GB

**Estimated monthly cost**: ~$75-150 depending on usage

Always terminate instances when not in use!
