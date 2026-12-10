# ⚡ EC2 Deployment Quick Start (5 Minutes)

Deploy ActionLoop AI to your EC2 instance in 3 simple steps.

---

## 🎯 Quick Setup (5 Minutes Total)

### **STEP 1️⃣: Prepare EC2 Instance** (~3 minutes)

**On your local machine:**

```bash
# Transfer setup script to EC2
scp -i /Users/boratonaj/Documents/GWU_Study_Course/Fall_Class_2026/NLP/NLP_AWS/Olabode_Ajayi_NLP_AWS_KEY.pem \
    scripts/setup-ec2-instance.sh \
    ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com:~

# SSH into EC2
ssh -i /Users/boratonaj/Documents/GWU_Study_Course/Fall_Class_2026/NLP/NLP_AWS/Olabode_Ajayi_NLP_AWS_KEY.pem \
    ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com

# Run setup script
bash ~/setup-ec2-instance.sh
```

**Wait for it to complete** (you'll see "✅ EC2 Instance Setup Complete!")

---

### **STEP 2️⃣: Add GitHub Secret** (~1 minute)

1. Open GitHub Settings:
   ```
   https://github.com/boratonAJ/ActionLoop-AI-V2/settings/secrets/actions
   ```

2. Click **"New repository secret"**

3. Add your SSH key:
   - **Name:** `EC2_SSH_PRIVATE_KEY`
   - **Value:** Copy entire contents of your `.pem` file:
     ```
     cat /Users/boratonaj/Documents/GWU_Study_Course/Fall_Class_2026/NLP/NLP_AWS/Olabode_Ajayi_NLP_AWS_KEY.pem
     ```
   - Paste the output into the **Value** field

4. Click **"Add secret"**

---

### **STEP 3️⃣: Deploy!** (~1 minute)

**Pick ONE deployment method:**

#### **Option A: Automatic (Push to Main)**
```bash
git add .
git commit -m "Deploy to EC2"
git push origin main
```

#### **Option B: Manual via GitHub UI**
1. Go to: https://github.com/boratonAJ/ActionLoop-AI-V2/actions
2. Click **"Deploy ActionLoop to EC2"**
3. Click **"Run workflow"** button
4. Watch the logs!

#### **Option C: Manual via CLI**
```bash
gh workflow run deploy-ec2.yml --ref main
```

---

## ✅ Deployment Complete!

**Check status:**
- GitHub Actions: https://github.com/boratonAJ/ActionLoop-AI-V2/actions
- Application will be live in ~5-10 minutes

**Access your app:**
- Frontend: http://ec2-3-82-9-8.compute-1.amazonaws.com:3000
- Backend: http://ec2-3-82-9-8.compute-1.amazonaws.com:8000
- Health: http://ec2-3-82-9-8.compute-1.amazonaws.com:8000/health

---

## 🔍 Verify Deployment

```bash
# SSH into EC2
ssh -i /Users/boratonaj/Documents/GWU_Study_Course/Fall_Class_2026/NLP/NLP_AWS/Olabode_Ajayi_NLP_AWS_KEY.pem \
    ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com

# Check containers
cd /opt/actionloop/ActionLoop-AI-V2
docker-compose ps

# View logs
docker-compose logs --tail=20
```

---

## 🚨 Troubleshooting

**SSH not working?**
```bash
chmod 600 /Users/boratonaj/Documents/GWU_Study_Course/Fall_Class_2026/NLP/NLP_AWS/Olabode_Ajayi_NLP_AWS_KEY.pem
```

**Workflow failed?**
- Check GitHub Actions logs: https://github.com/boratonAJ/ActionLoop-AI-V2/actions
- Check EC2 instance is running
- Verify SSH key is set in GitHub secrets

**Application not accessible?**
```bash
# SSH into EC2 and check
ssh -i /Users/boratonaj/Documents/GWU_Study_Course/Fall_Class_2026/NLP/NLP_AWS/Olabode_Ajayi_NLP_AWS_KEY.pem \
    ubuntu@ec2-3-82-9-8.compute-1.amazonaws.com

cd /opt/actionloop/ActionLoop-AI-V2
docker-compose logs
```

---

**Full docs:** See [EC2_DEPLOYMENT_GUIDE.md](EC2_DEPLOYMENT_GUIDE.md)

**You're ready! 🚀**
