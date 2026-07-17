# Scalable E-Commerce App — Deployment Guide

## What's in this project
- `app.py` + `templates/` + `static/` — the Flask app (products, orders, S3 image upload, `/health` endpoint)
- `requirements.txt` — Python dependencies
- `deploy/user_data.sh` — bootstrap script (used if you set things up manually on a single EC2 instance)
- `infra/cloudformation.yaml` — **one-shot template** that creates RDS, S3, Security Groups, Load Balancer, Launch Template, and Auto Scaling Group for you

## Step 1 — Push the app code to GitHub
```bash
cd ecommerce-app
git init
git add .
git commit -m "Initial e-commerce app"
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```
CloudFormation's launch template `git clone`s this repo onto every EC2 instance it creates — so this step is required before Step 2.

## Step 2 — Deploy the whole stack with CloudFormation
No manual console clicking needed for RDS/S3/ALB/ASG — one command:

```bash
aws cloudformation create-stack \
  --stack-name ecommerce-stack \
  --template-body file://infra/cloudformation.yaml \
  --capabilities CAPABILITY_IAM \
  --parameters \
    ParameterKey=VpcId,ParameterValue=<your-vpc-id> \
    ParameterKey=SubnetIds,ParameterValue="<subnet-1>,<subnet-2>" \
    ParameterKey=KeyPairName,ParameterValue=<your-key-pair-name> \
    ParameterKey=DBPassword,ParameterValue=<a-strong-password> \
    ParameterKey=GitRepoURL,ParameterValue=https://github.com/<your-username>/<your-repo>.git
```

Find your VPC/subnet IDs: EC2 Console → your account's default VPC → Subnets (pick 2 in different Availability Zones).

Takes ~10-12 minutes (RDS is the slow part). Track progress:
```bash
aws cloudformation describe-stacks --stack-name ecommerce-stack --query "Stacks[0].StackStatus"
```

## Step 3 — Get your app URL
```bash
aws cloudformation describe-stacks --stack-name ecommerce-stack \
  --query "Stacks[0].Outputs"
```
This gives you the Load Balancer DNS name — open it in a browser. That's your live, load-balanced, auto-scaling app.

## Step 4 — Test auto scaling (optional, for the demo/viva)
SSH into an instance and stress the CPU, or use a load testing tool against the ALB URL:
```bash
sudo yum install -y stress
stress --cpu 2 --timeout 300
```
Watch the Auto Scaling Group in the console — new instances should launch as average CPU crosses 65%.

## Manual console setup (if you don't want to use CloudFormation)
Follow the phase-by-phase breakdown from earlier in this conversation — RDS → S3 → EC2 → AMI → Launch Template → ALB → ASG, using `deploy/user_data.sh` as the EC2 user-data script (replace the `__PLACEHOLDER__` values first).

## Cleanup (important — avoid AWS charges)
```bash
aws cloudformation delete-stack --stack-name ecommerce-stack
```
