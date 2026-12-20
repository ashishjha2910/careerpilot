---
title: CI/CD with GitHub Actions
summary: Continuous integration and delivery with GitHub Actions — workflows, jobs, steps, runners, secrets, caching, deployment environments and pipeline security.
minutes: 60
match: CI/CD with GitHub Actions | CI with GitHub Actions | GitHub Actions | CI/CD
---

## Why it matters

**Continuous integration (CI)** runs tests and checks automatically on every change, so problems are caught in minutes rather than in production. **Continuous delivery/deployment (CD)** ships tested changes automatically or with one approval. GitHub Actions is built into GitHub, free for public repositories, and is what CareerPilot's CI badge comes from.

## The building blocks

```text
 Event (push / pull_request / schedule / manual)
   └─ Workflow  (.github/workflows/ci.yml)
        ├─ Job "backend"   runs-on: ubuntu-latest   ─┐  jobs run in parallel by default
        │    ├─ step: checkout code                  │  (use needs: to make one wait for another)
        │    ├─ step: set up Python                  │
        │    ├─ step: install dependencies           │
        │    └─ step: run tests                      │
        └─ Job "deploy"   needs: [backend]  environment: production (requires approval)
```

- **Workflow**: a YAML file in `.github/workflows/`, triggered by events.
- **Job**: a set of steps on one **runner** (a fresh VM such as `ubuntu-latest`). Each job starts clean.
- **Step**: either a shell command (`run:`) or a reusable **action** (`uses: actions/checkout@v4`).
- **Matrix**: run the same job across versions, such as Python 3.11 and 3.12.
- **Services**: sidecar containers such as PostgreSQL for integration tests.
- **Artifacts and caches**: pass files between jobs; cache dependencies to speed up runs.

## A real CI workflow

This is essentially CareerPilot's backend job:

```yaml
name: CI
on:
  push:
    branches: [main]
  pull_request:

permissions:
  contents: read              # least privilege for the automatic GITHUB_TOKEN

jobs:
  backend:
    runs-on: ubuntu-latest
    services:
      postgres:
        image: postgres:16-alpine
        env: { POSTGRES_USER: app, POSTGRES_PASSWORD: app, POSTGRES_DB: app_test }
        ports: ["5432:5432"]
        options: --health-cmd "pg_isready -U app" --health-interval 3s --health-retries 20
    env:
      TEST_DATABASE_URL: postgresql+psycopg://app:app@localhost:5432/app_test
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: "3.12", cache: pip }
      - run: pip install -r requirements-dev.txt
      - run: ruff check .
      - run: pytest -q
```

A failing step fails the job; a failing job marks the commit with a red ✗ and, with **branch protection**, blocks merging the pull request.

## Secrets and environments

- Store credentials in **Settings → Secrets and variables → Actions** and use them as `${{ secrets.NAME }}`. They're masked in logs.
- Pull requests from forks don't receive your secrets — an important safety feature.
- Prefer **OIDC** for cloud access: the workflow exchanges a short-lived GitHub token for temporary cloud credentials (for example an AWS IAM role), so no long-lived cloud keys are stored at all.
- **Environments** (such as `production`) can require manual approval and hold their own secrets.

```yaml
  deploy:
    needs: backend
    if: github.ref == 'refs/heads/main'
    runs-on: ubuntu-latest
    environment: production          # waits for an approver if configured
    permissions:
      id-token: write                # allow OIDC
      contents: read
    steps:
      - uses: actions/checkout@v4
      - uses: aws-actions/configure-aws-credentials@v4
        with:
          role-to-assume: arn:aws:iam::123456789012:role/github-deploy
          aws-region: ap-south-1
      - run: aws s3 sync ./site s3://my-site-bucket --delete
```

## Pipeline security

CI pipelines hold the keys to production, so attackers target them.

- Set `permissions:` to the minimum; the default token can be write-capable.
- Pin third-party actions to a release (or, for strict setups, a full commit SHA); review what an action does before using it.
- Be careful with `pull_request_target` and with using untrusted input (PR titles, branch names) directly inside `run:` scripts — that can allow script injection.
- Enable secret scanning, push protection and Dependabot (which can also update your actions).

## Commands to try

```bash
# In any of your repos (CareerPilot already has one):
mkdir -p .github/workflows
cat > .github/workflows/hello.yml <<'EOF'
name: hello
on: [push, workflow_dispatch]
permissions:
  contents: read
jobs:
  check:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - run: echo "Running on $(uname -a)"
      - run: python3 --version && ls -la
EOF
git add .github/workflows/hello.yml && git commit -m "Add hello workflow" && git push

# Watch runs from the terminal with the GitHub CLI
gh run list --limit 5
gh run watch                      # follow the latest run live
gh run view --log-failed          # only the failing steps' logs
gh workflow run hello.yml         # trigger the manual (workflow_dispatch) event
```

## Common mistakes

- Workflows that only run on `push` to main, so broken PRs aren't caught before merge.
- Long-lived cloud access keys stored as secrets instead of OIDC roles.
- No dependency caching, making every run slow.
- Printing secrets with `echo` or `set -x` (masking helps but isn't perfect).
- Tests that pass locally but depend on services CI doesn't provide.

## Self-check quiz

**Q1. What's the difference between CI and CD?**

> **Answer:** CI automatically builds and tests every change to catch problems early; CD automatically prepares (delivery) or releases (deployment) tested changes to an environment.

**Q2. Two jobs in one workflow: do they run in sequence or in parallel?**

> **Answer:** In parallel by default; add `needs: [other-job]` to make one wait for another.

**Q3. Why is OIDC better than storing AWS access keys as GitHub secrets?**

> **Answer:** It issues short-lived credentials per run through an IAM role trust relationship, so there are no long-lived keys to leak or rotate.

**Q4. How do you stop a broken PR from being merged?**

> **Answer:** Run CI on `pull_request` events and enable branch protection on `main` requiring the CI checks (and reviews) to pass before merging.

**Q5. Why set `permissions: contents: read` at the top of a workflow?**

> **Answer:** It limits the automatic `GITHUB_TOKEN` to read-only access, so a compromised step can't push code or change the repository.

## Interview questions

**Describe a CI/CD pipeline you've built or would build.**

> **Answer:** On every pull request, GitHub Actions checks out the code, installs dependencies with caching, runs linting, unit tests and integration tests against a PostgreSQL service container, and builds the frontend. Branch protection requires it to pass before merging. On merge to main, a deploy job builds a Docker image, pushes it to a registry and deploys to staging, with production behind an environment approval, using OIDC to assume a cloud role instead of stored keys.

**How do you keep secrets safe in CI/CD?**

> **Answer:** Store them in the platform's secret store or a secrets manager, scope them per environment, prefer OIDC for cloud access, grant the workflow token minimum permissions, don't expose secrets to untrusted fork PRs, avoid printing them, rotate them regularly, and enable secret scanning.

**A pipeline started failing with no code change. How do you investigate?**

> **Answer:** Read the failing step's logs (`gh run view --log-failed`), then look for external changes: a new version of a dependency or action (unpinned versions), a changed runner image, an expired credential or certificate, a third-party service outage, or flaky tests. Re-run to check for flakiness, pin or roll back the changed dependency, and fix the root cause.

**What is branch protection and why use it?**

> **Answer:** Repository rules on important branches such as main that require pull requests, passing status checks and reviews before merging, and block force-pushes and deletions. It ensures every change to production code has been tested and reviewed.
