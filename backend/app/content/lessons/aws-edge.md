---
title: CloudFront, ACM and CloudWatch
summary: AWS's CDN (CloudFront), free managed TLS certificates (ACM), and monitoring with CloudWatch metrics, logs and alarms — the AWS versions of skills you already use with Akamai.
minutes: 75
match: CloudFront, ACM and CloudWatch | CloudFront
---

## Why it matters

If you know Akamai, CloudFront is the fastest AWS service for you to learn: the concepts — edge locations, origins, cache behaviours, TTLs, invalidations, TLS at the edge, WAF — are the same. Combining your CDN experience with AWS is exactly the "edge + cloud" profile many teams want.

## CloudFront concepts mapped to Akamai

| CloudFront | Akamai equivalent | What it is |
| --- | --- | --- |
| Distribution | Property | The configuration for one or more hostnames |
| Alternate domain names (CNAMEs) | Property hostnames | `www.example.com` served by the distribution |
| `dxxxx.cloudfront.net` | Edge hostname | What your DNS points to |
| Origin (S3, ALB, any HTTP server) | Origin server behavior | Where cache misses go |
| Cache behavior (path pattern) | Rule with path criteria | Per-path settings: origin, caching, methods, functions |
| Cache policy / origin request policy | Caching behavior + cache key settings | TTLs and what goes into the cache key |
| Invalidation | Fast Purge | Remove objects before TTL expires |
| Origin Shield | Tiered distribution / parent tier | Extra cache layer in front of the origin |
| CloudFront Functions / Lambda@Edge | EdgeWorkers | Code that runs at the edge |
| AWS WAF web ACL | App & API Protector | WAF rules attached to the distribution |

```text
 User --> CloudFront edge (cache, TLS with ACM cert, AWS WAF) --miss--> Origin Shield (optional)
                                                                          |
                                         +--------------------------------+-------------------+
                                         v                                                    v
                          S3 bucket (static assets, private,                   ALB -> app servers
                          read only via Origin Access Control)                 (dynamic/API paths)
```

Key points:

- **S3 origins should stay private.** Use **Origin Access Control (OAC)** so only CloudFront can read the bucket; users can't bypass the CDN.
- **Custom origins** (ALB/servers) should accept traffic only from CloudFront — for example with the AWS-managed CloudFront prefix list in the security group and a secret custom header checked by the origin.
- Changes to a distribution take a few minutes to deploy to all edge locations.
- Invalidations are charged beyond a free monthly allowance, which is another reason to use versioned asset names.

## ACM — AWS Certificate Manager

- Issues **free public TLS certificates** that **renew automatically** (validate domain ownership once, ideally with a DNS CNAME record in Route 53).
- Certificates attach to CloudFront, ALB, NLB and API Gateway; you can't download the private key for use on your own servers.
- **For CloudFront, the certificate must be in `us-east-1` (N. Virginia)**, whatever region your origin is in. For an ALB, it must be in the ALB's region. This trips up almost everyone once.
- Wildcards (`*.example.com`) and multiple SANs are supported.

## CloudWatch — metrics, logs and alarms

- **Metrics**: numeric time series. AWS services publish them automatically — EC2 CPU, ALB `HTTPCode_Target_5XX_Count` and `TargetResponseTime`, CloudFront `Requests`, `5xxErrorRate`, `CacheHitRate` (with additional metrics enabled).
- **Logs**: CloudWatch Logs collects application and system logs (install the CloudWatch agent on EC2). **Logs Insights** queries them with a simple query language.
- **Alarms**: watch a metric and notify (SNS → email/Slack) or act (Auto Scaling) when it crosses a threshold for N periods.
- **Dashboards**: put the key metrics on one screen.
- Related services: **CloudTrail** records API calls (who did what) for auditing; **VPC Flow Logs** record network flows.

A Logs Insights query to find the top error paths:

```text
fields @timestamp, status, path
| filter status >= 500
| stats count(*) as errors by path
| sort errors desc
| limit 10
```

## Commands to try

```bash
# CloudFront: list distributions with domain, aliases and status
aws cloudfront list-distributions --query "DistributionList.Items[].[Id,DomainName,Aliases.Items[0],Status]" --output table

# Invalidate one path (costs nothing within the monthly free allowance)
aws cloudfront create-invalidation --distribution-id EXXXXXXXXX --paths "/index.html"

# ACM: certificates usable by CloudFront live in us-east-1
aws acm list-certificates --region us-east-1 --query "CertificateSummaryList[].[DomainName,Status]" --output table
aws acm request-certificate --region us-east-1 --domain-name www.example.com --validation-method DNS

# CloudWatch: recent EC2 CPU for one instance (5-minute averages, last hour)
aws cloudwatch get-metric-statistics --namespace AWS/EC2 --metric-name CPUUtilization \
  --dimensions Name=InstanceId,Value=i-0123456789abcdef0 --statistics Average --period 300 \
  --start-time "$(date -u -d '-1 hour' +%FT%TZ)" --end-time "$(date -u +%FT%TZ)"

# An alarm: notify when the ALB returns more than 50 target 5xx errors in 5 minutes
aws cloudwatch put-metric-alarm --alarm-name alb-5xx --namespace AWS/ApplicationELB \
  --metric-name HTTPCode_Target_5XX_Count --dimensions Name=LoadBalancer,Value=app/my-alb/123abc \
  --statistic Sum --period 300 --evaluation-periods 1 --threshold 50 --comparison-operator GreaterThanThreshold \
  --alarm-actions arn:aws:sns:ap-south-1:123456789012:ops-alerts

# Check from outside: is it served by CloudFront, and was it a cache hit?
curl -sI https://aws.amazon.com | grep -iE 'x-cache|via|x-amz-cf-pop|age'
```

`X-Cache: Hit from cloudfront` means an edge hit; `X-Amz-Cf-Pop` shows which edge location served you (for example a Mumbai PoP code).

## Common mistakes

- Requesting the CloudFront certificate in the wrong region (not `us-east-1`).
- Public S3 buckets behind CloudFront, so users can skip the CDN and WAF.
- Including all headers or cookies in the cache key and getting almost no cache hits.
- Alarms nobody receives (no SNS subscription confirmed) or alarms so noisy they get ignored.

## Self-check quiz

**Q1. In which region must an ACM certificate be for CloudFront?**

> **Answer:** `us-east-1` (N. Virginia), regardless of where the origin runs.

**Q2. How do you stop users from bypassing CloudFront and reading an S3 bucket directly?**

> **Answer:** Keep the bucket private with Block Public Access and grant read access only to the distribution using Origin Access Control in the bucket policy.

**Q3. What's the CloudFront equivalent of an Akamai Fast Purge?**

> **Answer:** An invalidation (`create-invalidation` with the paths to remove).

**Q4. What header tells you whether CloudFront served a response from cache?**

> **Answer:** `X-Cache` — for example "Hit from cloudfront" or "Miss from cloudfront".

**Q5. What is the difference between CloudWatch and CloudTrail?**

> **Answer:** CloudWatch handles performance metrics, logs and alarms; CloudTrail records API activity — who did what, when and from where — for auditing and security investigations.

## Interview questions

**How would you serve a static website securely on AWS?**

> **Answer:** Store files in a private S3 bucket with Block Public Access, put a CloudFront distribution in front using Origin Access Control, attach an ACM certificate from us-east-1 for the custom domain, redirect HTTP to HTTPS, add security headers via a response headers policy, optionally attach AWS WAF, use versioned asset names with long TTLs, and point the domain at CloudFront with Route 53 alias records.

**You know Akamai. How does CloudFront compare?**

> **Answer:** The model is the same: a distribution is like a property, cache behaviors are like path-based rules, invalidations are like Fast Purge, Origin Shield is a parent tier, CloudFront Functions and Lambda@Edge are like EdgeWorkers, and AWS WAF plays the role of App & API Protector. Differences are in management — CloudFront is configured via the AWS console, CLI, CloudFormation or Terraform and integrates natively with S3, ALB, ACM and IAM, while Akamai uses Property Manager with explicit staging and production activations.

**What would you alert on for a web application behind an ALB?**

> **Answer:** Elevated target 5xx and ELB 5xx counts or rates, high target response time (p95/p99), unhealthy host count, sudden drops in request count (possible outage upstream), plus instance or container CPU/memory and certificate expiry. Alerts should be actionable, with thresholds over several periods to avoid noise.

**Why use DNS validation for ACM certificates?**

> **Answer:** You add one CNAME record once, and ACM can renew the certificate automatically for as long as that record exists, with no emails to approve and no expiry surprises.
