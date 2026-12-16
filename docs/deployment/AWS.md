# Optional AWS deployment reference

Use the [platform-neutral Compose guide](README.md) for a future hosted installation. The course submission is exercised through the local launcher.

## Use an existing EC2 host

The [Learner Lab reference](AWS_LEARNER_LAB.md) shows how to prepare an EC2 instance, copy the code without local secrets, and start the container stack. Use an approved host and confirm who is responsible for access, billing, and backups. A private preview can use a loopback bind and an SSH tunnel. Use a reviewed HTTPS configuration for shared access.

## Run the EC2 workflow manually

The [existing EC2 deployment workflow](../../.github/workflows/deploy-ec2.yml) targets a prepared host. Set the repository variable `EC2_HOST` to that host and configure the workflow's required SSH secret using GitHub repository settings. Keep the SSH private key in the protected secret store.

In GitHub **Actions**, select **Deploy ActionLoop to EC2**, choose **Run workflow**, and select the branch and deployment environment. Use this command if GitHub CLI is configured for the team repository and the chosen branch is approved for deployment:

```bash
gh workflow run deploy-ec2.yml --ref APPROVED_BRANCH
```

Check the run’s health result, then verify the intended network boundary, authentication, and data isolation before giving users the address. Review the [acceptance and recovery guide](../release-v2/DEPLOYMENT_AND_ACCEPTANCE.md) for the full checks. A merge or push does not launch this workflow.
