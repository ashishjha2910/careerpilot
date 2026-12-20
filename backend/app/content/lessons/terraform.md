---
title: Terraform
summary: Infrastructure as Code with Terraform — providers, resources, variables, state, the plan/apply workflow, modules, and the safety practices teams use.
minutes: 75
match: Terraform | Infrastructure as Code
---

## Why it matters

Clicking in a cloud console doesn't scale and can't be reviewed. **Infrastructure as Code (IaC)** describes servers, networks, DNS records and CDN configurations in files that are versioned in Git, reviewed in pull requests and applied repeatably. Terraform is the most widely used IaC tool, and it has providers for AWS, Azure, GCP, Cloudflare and Akamai.

## How Terraform works

```text
 *.tf files (desired state)  ─┐
                              ├─> terraform plan  ──> "+ create 3, ~ change 1, - destroy 0"  ──> review
 terraform.tfstate (known) ──┘                                                                     │
                                                                                                    v
 Cloud APIs (real state) <─────────────────────── terraform apply ──────────────────────────────────┘
```

- **Declarative**: you describe *what* should exist; Terraform works out the API calls to get there.
- **Providers** talk to APIs (`hashicorp/aws`, `akamai/akamai`, `cloudflare/cloudflare`).
- **Resources** are things Terraform manages (`aws_s3_bucket`, `aws_route53_record`).
- **Data sources** read things it doesn't manage (an existing VPC, the latest AMI).
- **State** maps your code to real resource IDs. Terraform compares code, state and reality to build a plan.

## The language (HCL) in one file

```hcl
terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = { source = "hashicorp/aws", version = "~> 5.0" }
  }
}

provider "aws" {
  region = var.region
}

variable "region" {
  type    = string
  default = "ap-south-1"
}

variable "project" {
  type = string
}

resource "aws_s3_bucket" "site" {
  bucket = "${var.project}-site-${random_id.suffix.hex}"
  tags   = { Project = var.project, ManagedBy = "terraform" }
}

resource "aws_s3_bucket_public_access_block" "site" {
  bucket                  = aws_s3_bucket.site.id     # reference creates a dependency
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "random_id" "suffix" {
  byte_length = 3
}

output "bucket_name" {
  value = aws_s3_bucket.site.bucket
}
```

References such as `aws_s3_bucket.site.id` tell Terraform the order to create things. Values come from defaults, `terraform.tfvars`, `-var` flags or `TF_VAR_project` environment variables.

## The workflow

```bash
terraform init        # download providers, set up the backend
terraform fmt         # format code
terraform validate    # syntax and basic checks
terraform plan        # show exactly what will change — READ IT
terraform apply       # make the changes (asks for confirmation)
terraform destroy     # delete everything this configuration manages
```

Read every plan line, especially anything marked `-/+` (**destroy and recreate**) — for a database or load balancer that means downtime or data loss.

## State: the part that matters most

- State can contain **secrets** (passwords, keys) in plain text. Never commit `terraform.tfstate` to Git.
- Teams use a **remote backend** — for AWS, an S3 bucket (versioned, encrypted, private) with state **locking** so two people can't apply at once.
- **Drift** is when someone changes infrastructure outside Terraform; the next `plan` shows it and would revert it.
- Bring existing resources under management with `import` blocks; rename resources in code with `moved` blocks instead of destroying and recreating.

```hcl
terraform {
  backend "s3" {
    bucket       = "ashish-tf-state"
    key          = "lab/terraform.tfstate"
    region       = "ap-south-1"
    encrypt      = true
    use_lockfile = true      # S3-native locking (older setups use a DynamoDB table)
  }
}
```

## Modules and environments

A **module** is a folder of Terraform code you call with inputs, like a function: `module "vpc" { source = "terraform-aws-modules/vpc/aws" ... }`. Use modules to avoid copy-paste and keep **dev, staging and prod** consistent, with separate state per environment (separate folders or workspaces).

## Commands to try

You can learn without an AWS account using the `local` and `random` providers:

```bash
# Install: https://developer.hashicorp.com/terraform/install  (Ubuntu: add the HashiCorp apt repo, then apt install terraform)
mkdir -p ~/tf-lab && cd ~/tf-lab
cat > main.tf <<'EOF'
variable "names" {
  type    = list(string)
  default = ["web-01", "web-02"]
}

resource "random_pet" "suffix" {}

resource "local_file" "inventory" {
  filename = "${path.module}/inventory.txt"
  content  = join("\n", [for n in var.names : "${n}-${random_pet.suffix.id}"])
}

output "hosts" {
  value = local_file.inventory.content
}
EOF
terraform init && terraform plan && terraform apply -auto-approve
cat inventory.txt
terraform apply -var='names=["web-01","web-02","web-03"]'   # see an in-place change planned
terraform state list
terraform destroy -auto-approve
```

Next step with AWS: build the VPC from the AWS networking lesson in Terraform, apply, check it in the console, then `destroy`.

## Common mistakes

- Committing state files or `*.tfvars` containing secrets.
- Running `apply` without reading the plan.
- Making manual console changes to Terraform-managed resources (drift).
- Not pinning provider versions, so an upgrade changes behaviour unexpectedly.
- One giant state file for everything — slow plans and a huge blast radius.

## Self-check quiz

**Q1. What does Terraform state store, and why must it be protected?**

> **Answer:** The mapping between resources in code and real resource IDs, plus their attributes — which can include secrets in plain text. It must be stored privately, encrypted, versioned and locked.

**Q2. What does `-/+` in a plan mean?**

> **Answer:** The resource will be destroyed and recreated (replaced), usually because a property that can't be changed in place was modified.

**Q3. What is drift?**

> **Answer:** Differences between real infrastructure and Terraform's code/state caused by changes made outside Terraform. `plan` reveals it.

**Q4. Why use a remote backend with locking?**

> **Answer:** So the whole team shares one up-to-date state and two people can't run apply at the same time and corrupt it.

**Q5. What's the difference between a resource and a data source?**

> **Answer:** A resource is created and managed by Terraform; a data source only reads information about something that already exists.

## Interview questions

**What is Infrastructure as Code and why use it?**

> **Answer:** Defining infrastructure in version-controlled code instead of manual steps. It makes environments reproducible and consistent, changes reviewable through pull requests, history auditable, recovery faster, and lets you test and automate deployments through CI/CD.

**Walk me through how you'd make a change to production infrastructure with Terraform.**

> **Answer:** Create a branch, change the code, run fmt and validate, and open a pull request where CI runs `terraform plan` and posts the output. Reviewers check the plan, especially replacements and deletions. After approval, apply from CI (or with controlled access) against the remote state with locking, verify the result, and monitor. Roll back by reverting the commit and applying again.

**How do you manage multiple environments?**

> **Answer:** Reusable modules for shared components, with a separate root configuration and state per environment (dev, staging, prod), each with its own variables. Changes are promoted through environments in order, and production access is restricted.

**Someone changed a security group manually in the console. What happens on the next Terraform run?**

> **Answer:** `terraform plan` detects the drift and proposes changing it back to what the code says. The team should decide whether the manual change was correct; if so, update the code to match, otherwise apply to revert it, and discourage manual changes to managed resources.
