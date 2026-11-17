# AWS private demo deployment

This deployment runs the existing Docker Compose application on one Amazon Linux 2023 EC2 instance in **us-east-1**, deployed manually from GitHub Actions. It is a **private, synthetic development demo**, not production or public HTTPS staging.

## Architecture and costs

- One `t3.medium` instance (4 GiB RAM), initially a sizing recommendation, not a measured capacity guarantee.
- One encrypted 40-GiB gp3 root disk holding PostgreSQL, Redis, reports, and generated credentials.
- A dedicated VPC and subnet, with a public IPv4 address for outbound downloads and Systems Manager connectivity. **The security group has no inbound rules**, including no SSH or public web access. There is no NAT Gateway or load balancer.
- A private, encrypted S3 bucket for release bundles, expiring after 14 days.
- GitHub OIDC credentials scoped to this repository's `main` branch, one stack, one bucket prefix, and Run Command on one instance.
- No OpenAI key or external connector credentials; live AI and semantic-model downloads are disabled.

EC2, EBS, public IPv4, S3, transfers, and private-repository GitHub Actions usage can incur charges. Check your account's actual credits, expiration, regional eligibility, and current pricing before creating the stack. This is not permanently free. Budget alerts are notifications, not a spending cap. Burstable CPU credits use Standard mode to avoid Unlimited surplus-credit charges; sustained CPU usage can instead throttle.

The application uses its existing **local-mode configuration**, HTTP-only localhost origin, and local cookie settings. The browser connects to localhost through an encrypted SSM tunnel. Staging/production HTTPS validation is unchanged. Do not open the security group, change the Compose bind address, enable real data, or advertise this as an internet-facing deployment. A public deployment requires a separately reviewed hostname, TLS configuration, secure cookies, and hosted application settings.

## 1. Review and provision the infrastructure

Use your own authorized AWS Console session. No AWS credentials belong in chat, Git, workflow files, or repository secrets.

1. Select the intended AWS account and **US East (N. Virginia)** (`us-east-1`). Record its 12-digit account ID.
2. In **IAM > Identity providers**, check whether `token.actions.githubusercontent.com` is already registered. If so, copy its ARN into the template's `ExistingGitHubOidcProviderArn` parameter. Do not create a duplicate or change the existing provider.
3. In **CloudFormation > Create stack > With new resources (standard)**, upload [`infrastructure/aws/main.yaml`](../infrastructure/aws/main.yaml).
4. Use stack name **`actionloop-demo`** and review the instance and disk parameters. Set `GitHubOidcSubjectPrefix` to the **exact `sub_claim_prefix`** returned for your intended repository. With an authenticated GitHub CLI session:

   ```sh
   gh api repos/boratonAJ/ActionLoop-AI-V2/actions/oidc/customization/sub
   ```

   For immutable subjects, the prefix looks like `repo:OWNER@OWNER_ID/REPOSITORY@REPOSITORY_ID`; retain both IDs. Legacy prefixes look like `repo:OWNER/REPOSITORY`. Do not guess the format or remove IDs. This template supports the default branch-based subject: if `use_default` is false, custom claim keys are configured, or the prefix is missing, review the actual subject before proceeding. No OIDC token or secret needs to be displayed.

   Set `AvailabilityZone` to an available zone that offers your selected instance type; do not rely on an automatically selected subnet zone. With an authorized AWS CLI session, list candidate zones:

   ```sh
   aws ec2 describe-instance-type-offerings --region us-east-1 \
     --location-type availability-zone \
     --filters Name=instance-type,Values=t3.medium \
     --query 'InstanceTypeOfferings[].Location' --output text
   ```

   Cross-check availability with `describe-availability-zones`. Offerings confirm instance-type support, not current spare capacity. Availability-zone names can map differently between accounts.
5. Review the IAM resources before approving creation: the instance role permits SSM management and reading this release bucket; the GitHub role can upload releases and execute **root-level application deployment commands on this instance**. This is powerful access even though it cannot provision arbitrary infrastructure.
6. Approve billable resources and IAM creation only after that review. Wait for `CREATE_COMPLETE`; bootstrap uses the standard AL2023 AMI's preinstalled AWS CLI v2 and sends a success signal only after Docker, Compose, and the SSM agent are enabled. Initial creation failures automatically remove the new VM and root disk.
7. Retain the stack's **Outputs**: `InstanceId`, `ReleaseBucketName`, `GitHubDeployRoleArn`, `AccountId`, and `Region`.

The stack doesn't create IAM users, access keys, SSH keys, or an operator login. Your operator identity separately needs permission to inspect the stack and use SSM sessions on this instance. Never grant the GitHub role a broad administrator policy to work around an error.

## 2. Configure protected GitHub deployment

In the confirmed repository, open **Settings > Secrets and variables > Actions > Variables**:

- Add repository variables (not passwords):
  - `AWS_ACCOUNT_ID`: the approved 12-digit account ID.
  - `AWS_DEPLOY_ROLE_ARN`: the stack's `GitHubDeployRoleArn`.
- Restrict repository write access, protect `main` where your plan supports it, and review workflow/deployment-script changes: trusted deployment code can run as root on the demo host.

The OIDC trust checks the exact repository subject prefix and `refs/heads/main` branch, with audience `sts.amazonaws.com`. The workflow also rejects non-main dispatches. No paid GitHub environment-protection feature is required. Do not add a job environment without updating and reviewing the OIDC subject, because environment-based subjects use a different format.

If authentication fails with `Not authorized to perform sts:AssumeRoleWithWebIdentity`, compare the role's exact subject against the repository's OIDC settings. An immutable subject does not match the legacy name-only format. Update the stack's `GitHubOidcSubjectPrefix` rather than using a wildcard or disabling immutable identities. For stacks created with the older `GitHubRepository` parameter, replace that parameter with the verified prefix. Keep existing infrastructure parameter values and review a change set: a trust-only correction must modify only `GitHubDeployRole`, with no host replacement.

Commit/push the AWS deployment files to `main` only after local checks pass. No automatic push deployment is configured. Open **Actions > Deploy AWS private demo > Run workflow**, selecting **main**.

The workflow builds Linux/AMD64 images, archives only the four explicitly listed deployment-source paths, uploads the bundle, and invokes SSM. It never uploads your workstation's `.env`, `.local`, account passwords, or AWS credentials. Both account and stack-region checks must pass before uploading.

On the VM, a checksum is checked before extracting the bundle. Deployment runs under a lock, generates fresh demo secrets only on the VM using the existing setup script, retains them across releases, stops writers before migrations, reruns initialization, and waits for container and localhost HTTP health. A failure is surfaced with its SSM command ID; application logs are not copied into GitHub logs.

## 3. Connect privately

Install the AWS CLI and [Session Manager plugin](https://docs.aws.amazon.com/systems-manager/latest/userguide/session-manager-working-with-install-plugin.html) locally. Authenticate your approved operator identity using your organization's supported AWS CLI login/SSO method. Console login alone does not establish a CLI session.

```sh
aws sts get-caller-identity
python3 scripts/deploy_aws.py status --account-id YOUR_ACCOUNT_ID
python3 scripts/deploy_aws.py connect --account-id YOUR_ACCOUNT_ID
```

Keep the tunnel open and visit **http://localhost:8080**. Port 8080 must be available locally; stop your local ActionLoop stack if it occupies that port, without removing its volumes.

Retrieve demo account passwords only inside a trusted, authorized **Systems Manager Session Manager shell** on the instance:

```sh
sudo cat /opt/actionloop/state/credentials.local.txt
```

This intentionally displays passwords in that terminal. Do not run it in GitHub Actions, send the output to chat, or use Run Command output for retrieving credentials; SSM command history and configured session logging can retain output. Check your organization's session-logging policy before displaying credentials.

Validate login, dashboard, synthetic simulator, and a background report through the tunnel before claiming application acceptance. The automated health check alone does not certify these behaviors.

## Persistence, updates, and recovery

- Application code is under `/opt/actionloop/releases/<commit>`; `/opt/actionloop/current` points to the last healthy release.
- Private configuration is under `/opt/actionloop/state`, outside release archives. **Do not remove it or regenerate credentials independently of the database.**
- The fixed Compose project `actionloop-aws` preserves database/Redis/artifact volumes across code releases. Never use `docker compose down -v`.
- For manual Compose commands on the instance, select the current release and supply the recorded image tag:

  ```sh
  cd /opt/actionloop/current
  export AWS_IMAGE_TAG="$(cat .aws-image-tag)"
  sudo --preserve-env=AWS_IMAGE_TAG docker compose -p actionloop-aws \
    --env-file .env -f docker-compose.yml -f compose.aws.yml ps
  ```

- Migrations can change database schemas; there is **no automatic database rollback**. On failure, review SSM command details privately before retrying. The previous symlink does not roll back database changes or restart stopped writers.
- Take application-consistent database backups before updates. This pack does not configure automatic off-instance backups or test disaster recovery. A live EBS snapshot alone is not a verified application-consistent backup.
- Monitor disk space: rotated container logs are bounded, but old release directories, Docker images, PostgreSQL, and reports are not automatically pruned. Do not prune volumes.
- EC2/AMI replacement does not migrate volumes. The template retains replaced instances, preserving their attached root disks. Review change sets before any infrastructure update. Explicitly terminating an instance deletes its root disk, so take verified off-instance backups first.

## Cleanup

Stopping EC2 does not stop disk charges and is not full cleanup. After successful stack creation, the instance and bucket are retained on stack deletion. Explicit instance termination deletes the attached root disk; initial stack-creation failures automatically remove the new instance and its disk.

After securing any required backups, explicitly approve termination of this demo instance (including its root disk), deletion of its release bucket, and deletion of the CloudFormation stack. Inspect dependencies first: an undeleted retained instance can prevent network deletion. Do not delete shared OIDC providers, other applications, or unrelated resources. Verify all deletions and residual charges in the Console.

## Local checks

```sh
python3 -m unittest discover -s scripts/tests -p test_deploy_aws.py
bash -n infrastructure/aws/deploy.sh
cfn-lint infrastructure/aws/main.yaml
actionlint .github/workflows/deploy-aws.yml
```

Compose validation requires generated **throwaway** setup credentials. Do not print rendered Compose configuration, which includes secrets. Validate with `docker compose ... config --quiet` and run smoke tests under an isolated project, subnet, and temporary directory rather than the workstation's live database.

Offline checks do not prove AWS offer eligibility, quotas, IAM authorization, instance availability, real VM bootstrap, or deployed browser acceptance.
