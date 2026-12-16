# Run ActionLoop on an existing AWS Learner Lab EC2 instance

Use this path for a scheduled review with separate Analyst and Approver accounts. It runs the web app, API, PostgreSQL, Redis, and background jobs on one existing instance. The first deployment starts with fictional data and generates credentials on the server. Live AI and live email are optional. The GitHub EC2 workflow uses a manually dispatched, configured EC2 host.

## 1. Confirm the lab and server

1. Select **Start Lab**, then **AWS → EC2 → Instances**. Select your existing instance. Check its region, operating system, instance size, free disk space, and public IPv4 address. A Linux instance with 4 GiB RAM and a 40 GiB encrypted EBS volume is a starting point for a small review group. An existing Ubuntu instance uses the `ubuntu` SSH account. Check the lab’s **Readme** and credit balance before enabling or changing any chargeable resources.
2. In the instance security group, restrict SSH (TCP 22) to your public IP. For the shared HTTPS path, allow TCP 80 for certificate issuance and redirect, and TCP 443 for reviewers. Leave the application, database, and Redis ports private. [AWS security group examples](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/security-group-rules-reference.html)
3. Point a hostname you control at the instance’s public IP with a DNS A record. Get the hostname from your course administrator if your team lacks a domain. Check the address after a lab restart because the automatically assigned public IP can change. [EC2 stop and start](https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/how-ec2-instance-stop-start-works.html)
4. In an SSH session, check `python3 --version` and `docker compose version`. The stack needs Docker Engine and Compose 2.30 or later on the server. [Install Docker Engine on Ubuntu](https://docs.docker.com/engine/install/ubuntu/)

## 2. Transfer the reviewed release

If this instance already runs ActionLoop, record its Compose project name and deployment directory first. Back up PostgreSQL and the private settings using the [operations guide](../.legacy/OPERATIONS.md). Update the same deployment directory and keep its private files and named volumes. An old private deployment from [the Systems Manager guide](../.legacy/AWS_DEPLOYMENT.md) uses its own project and state directory and needs a separately planned migration to HTTPS.

From the project directory on your PC, run the following after the desired release commit passes checks. Replace the uppercase placeholders. The archive includes reviewed tracked files from the commit. Keep your SSH key on your PC and the instance passwords on the instance.

```bash
git archive --format=tar.gz --output=/tmp/actionloop-learner-lab.tar.gz HEAD
scp -i ~/.ssh/YOUR_LAB_KEY.pem /tmp/actionloop-learner-lab.tar.gz ubuntu@EC2_PUBLIC_DNS:~/
ssh -i ~/.ssh/YOUR_LAB_KEY.pem ubuntu@EC2_PUBLIC_DNS
```

For a first install, run these commands in the instance terminal.

```bash
mkdir -p ~/actionloop
tar -xzf ~/actionloop-learner-lab.tar.gz -C ~/actionloop
cd ~/actionloop
sudo python3 scripts/deploy.py production --data-mode synthetic --domain YOUR_APP_HOSTNAME
```

Keep the same app hostname, Compose project, and private files for subsequent releases. Use the existing configuration when updating a live instance. On a fresh instance, the command generates `credentials.local.txt` and the deployment settings there. Retrieve the required account passwords only through your authorized session. Give each reviewer their own ActionLoop account. If you use report links, set `EMAIL_APP_BASE_URL=https://YOUR_APP_HOSTNAME` in the server’s private `config/email.env` before running the deployment command. Leave live mail disabled during the rehearsal.

## 3. Check the link with two users

1. From your PC, open `https://YOUR_APP_HOSTNAME/api/health`. Confirm `status` is `ok`, `database` is `postgresql`, and `external_model_enabled` is `false` for the first test. Then open `https://YOUR_APP_HOSTNAME/sign-in` in a browser.
2. Walk through [the workload case](../guides/WORKLOAD_CASE.md) as the Analyst. Copy **Share the intervention** and open the link from a second computer as the Approver. Submit the draft from the first browser. The second browser should show **Begin independent review** within about ten seconds while visible.
3. Finish the independent review, delivery, evaluation, and disposition. Reopen the same intervention on both computers and check the recorded timeline. Also open **Growth** and **Reporting** and confirm the authorized workspace loads.

For an operator-only rehearsal without a hostname, keep the app on the host’s loopback interface and forward it through your approved SSH session:

```bash
ssh -i ~/.ssh/YOUR_LAB_KEY.pem -N -L 8185:127.0.0.1:8080 ubuntu@EC2_PUBLIC_DNS
```

On a fresh instance, start the loopback stack beforehand with `ALLOWED_ORIGINS=http://localhost:8185,http://127.0.0.1:8185 sudo --preserve-env=ALLOWED_ORIGINS python3 scripts/deploy.py local`. Open `http://localhost:8185/sign-in` after the tunnel connects. This route is for the connected operator. Use the HTTPS path for a link you can send to reviewers.

Ending the lab stops EC2. Plan a rehearsal while the session is active. On the instance, check services with `sudo python3 scripts/deploy.py production --action status`. For a planned production stop, use `sudo python3 scripts/deploy.py production --action down` from the same directory. The stop keeps named volumes. [AWS Academy Learner Lab guide](https://d1.awsstatic.com/AWS%20Academy%20Learner%20Lab%20Educator%20Guide.pdf)
