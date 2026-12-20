---
title: EC2, IAM and S3
summary: The three AWS services everything else builds on — identity and permissions (IAM), virtual servers (EC2) and object storage (S3) — plus the shared responsibility model.
minutes: 90
match: EC2, IAM and S3 | AWS core | AWS
---

## Why it matters

Almost every AWS architecture uses IAM, EC2 and S3, and almost every AWS security incident involves one of them: leaked access keys, an over-permissive role, an open security group, or a public S3 bucket. Know these three well before anything else.

## Global structure

- **Region** (`ap-south-1` = Mumbai): an independent geographic area. Most resources live in one region.
- **Availability Zone (AZ)**: one or more separate data centres inside a region (`ap-south-1a`, `1b`, `1c`). Spread servers across AZs for high availability.
- **Account**: the security and billing boundary. Companies use many accounts (prod, dev, security) managed with AWS Organizations.

### Shared responsibility model

AWS secures the cloud itself (hardware, data centres, the hypervisor). **You** secure what you put in it: IAM users and policies, OS patching on EC2, security groups, encryption choices, S3 bucket permissions, your application.

## IAM — who can do what

```text
 Principal (who)           Policy (what is allowed)                      Resource (on what)
 - IAM user (a person)     {"Effect": "Allow",                            arn:aws:s3:::my-bucket/*
 - IAM role (assumed by     "Action": ["s3:GetObject"],
   EC2, Lambda, people)     "Resource": "arn:aws:s3:::my-bucket/*"}
 - root user (avoid!)
```

- **Users** are long-lived identities, ideally for humans only and protected with MFA. Better still, use **IAM Identity Center (SSO)**.
- **Roles** give *temporary* credentials. EC2 instances, Lambda functions, CI pipelines and other accounts **assume roles** instead of storing access keys.
- **Policies** are JSON documents of `Effect`, `Action`, `Resource` and optional `Condition`. Everything is **denied by default**; an explicit **Deny** always wins over an Allow.
- **Root user**: the account's original login with unlimited power. Enable MFA, lock away the credentials, never use it day to day.
- **Least privilege**: grant only the actions and resources needed. Start narrow; widen when something legitimately fails.

## EC2 — virtual servers

- **AMI**: the image an instance boots from (Amazon Linux, Ubuntu…).
- **Instance type**: CPU/memory size, for example `t3.micro`, `m7i.large`.
- **EBS volume**: the instance's network-attached disk; snapshots back it up.
- **Key pair**: SSH key for login (or use **Session Manager**, which needs no open SSH port).
- **Security group**: a stateful firewall on the instance (see the Subnetting lesson).
- **Instance profile**: attaches an IAM role so code on the instance gets temporary credentials from the **metadata service** at `169.254.169.254`. Require **IMDSv2** (session tokens) to blunt SSRF attacks.
- **User data**: a script run on first boot to install and configure software.
- Scale with an **Auto Scaling group** behind a load balancer.

Pricing models: On-Demand (pay per second), Savings Plans/Reserved (commit for a discount), Spot (cheap but can be interrupted).

## S3 — object storage

- Stores **objects** (files plus metadata) in **buckets**. Bucket names are globally unique. Objects are addressed by **key**, such as `logs/2026/12/11/app.log`.
- Designed for very high durability. Storage classes trade price for access speed (Standard, Infrequent Access, Glacier tiers).
- **Block Public Access** is on by default for new buckets — keep it on unless you are deliberately hosting public content (and even then, prefer CloudFront in front).
- Access is controlled by IAM policies, **bucket policies** and optionally pre-signed URLs for temporary access.
- Turn on **default encryption** (SSE-S3 or SSE-KMS), **versioning** for important data, and **lifecycle rules** to move or delete old objects.

## Commands to try

The AWS **Free Tier** covers small experiments, but set a **billing alarm/budget** first and delete what you create.

```bash
# Install the AWS CLI v2 (Linux/WSL)
curl -s "https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip" -o awscliv2.zip && unzip -q awscliv2.zip && sudo ./aws/install
aws configure sso            # preferred; or `aws configure` with an IAM user's keys (never root keys)

aws sts get-caller-identity  # who am I? (account and ARN)
aws ec2 describe-regions --query "Regions[].RegionName" --output text

# S3 basics
aws s3 mb s3://ashish-lab-$RANDOM --region ap-south-1
aws s3 ls
echo "hello" > hello.txt && aws s3 cp hello.txt s3://YOUR-BUCKET/
aws s3api get-public-access-block --bucket YOUR-BUCKET
aws s3 presign s3://YOUR-BUCKET/hello.txt --expires-in 300     # temporary download link
aws s3 rb s3://YOUR-BUCKET --force                              # clean up

# EC2: list instances with name, state and public IP
aws ec2 describe-instances --query "Reservations[].Instances[].[Tags[?Key=='Name']|[0].Value,State.Name,PublicIpAddress]" --output table
```

A least-privilege policy for a script that only reads one bucket:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    { "Effect": "Allow", "Action": ["s3:ListBucket"], "Resource": "arn:aws:s3:::reports-bucket" },
    { "Effect": "Allow", "Action": ["s3:GetObject"], "Resource": "arn:aws:s3:::reports-bucket/*" }
  ]
}
```

## Common mistakes

- Access keys in code or Git (bots find them within minutes). Use roles, SSO and secret managers.
- `"Action": "*"`, `"Resource": "*"` policies "to make it work".
- Security groups open to `0.0.0.0/0` on SSH, RDP or databases.
- Public buckets holding private data; disabling Block Public Access without understanding why.
- Forgetting to stop or delete lab resources and getting a surprise bill.

## Self-check quiz

**Q1. Why should an EC2 instance use an IAM role instead of stored access keys?**

> **Answer:** A role gives short-lived, automatically rotated credentials through the instance metadata service, so there are no long-lived secrets on disk to leak or rotate manually.

**Q2. A policy allows `s3:*` on a bucket, and another attached policy explicitly denies `s3:DeleteObject`. Can the user delete objects?**

> **Answer:** No. An explicit Deny always overrides any Allow.

**Q3. What is the difference between a region and an Availability Zone?**

> **Answer:** A region is a separate geographic area (for example Mumbai); an AZ is an isolated data-centre location within a region. Deploying across multiple AZs protects against a single data-centre failure.

**Q4. Under the shared responsibility model, who patches the OS on an EC2 instance?**

> **Answer:** You (the customer). AWS is responsible for the underlying hardware and hypervisor.

**Q5. Why does s3:ListBucket use the bucket ARN while s3:GetObject uses `bucket/*`?**

> **Answer:** Listing is an action on the bucket itself, while getting an object is an action on objects inside it, so each needs the matching resource ARN.

## Interview questions

**How would you secure a new AWS account?**

> **Answer:** Enable MFA on root and lock it away; create admin access through IAM Identity Center with MFA instead of IAM users; enable CloudTrail in all regions and send logs to a protected bucket; turn on GuardDuty and Security Hub; keep S3 Block Public Access on at account level; set budgets and billing alarms; use least-privilege roles; and separate workloads into multiple accounts with AWS Organizations and guardrail policies.

**What's the difference between an IAM user and an IAM role?**

> **Answer:** A user is a long-term identity with permanent credentials (password or access keys). A role has no permanent credentials; trusted principals (services, other accounts, federated users) assume it and receive temporary credentials. Roles are preferred for workloads and cross-account access.

**An S3 bucket was found to be public. What do you do?**

> **Answer:** Immediately block public access, then review the bucket policy, ACLs and access points to find what made it public. Use access logs or CloudTrail data events to see what was accessed and by whom, assess what data was exposed, follow the incident process (notify security/legal if needed), and prevent recurrence with account-level Block Public Access and config rules that alert on public buckets.

**What is IMDSv2 and why does it matter?**

> **Answer:** Version 2 of the EC2 instance metadata service requires a session token obtained with a PUT request before reading metadata. That blocks many SSRF attacks that could otherwise fetch an instance role's credentials with a simple GET to 169.254.169.254.
