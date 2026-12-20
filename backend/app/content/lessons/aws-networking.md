---
title: VPC, Route 53 and load balancers
summary: Building a network in AWS — VPCs, public and private subnets, route tables, internet and NAT gateways, security groups vs NACLs, Route 53 DNS and Elastic Load Balancing.
minutes: 90
match: VPC, Route 53 and load balancers | VPC
---

## Why it matters

Every EC2 instance, database and load balancer lives inside a VPC. "Why can't X reach Y?" in AWS is almost always a route table, security group, NACL or DNS question — the same layers you learned in the networking lessons, applied to the cloud.

## The standard VPC layout

```text
 VPC 10.0.0.0/16  (ap-south-1)
 ┌───────────────────────────────────────────────────────────────────────────────┐
 │  AZ a                                   AZ b                                  │
 │  ┌────────────────────────┐             ┌────────────────────────┐            │
 │  │ Public 10.0.1.0/24     │             │ Public 10.0.2.0/24     │  route:    │
 │  │  ALB node, NAT gateway │             │  ALB node              │  0.0.0.0/0 → IGW
 │  └────────────────────────┘             └────────────────────────┘            │
 │  ┌────────────────────────┐             ┌────────────────────────┐            │
 │  │ Private 10.0.11.0/24   │             │ Private 10.0.12.0/24   │  route:    │
 │  │  App servers (EC2)     │             │  App servers (EC2)     │  0.0.0.0/0 → NAT
 │  └────────────────────────┘             └────────────────────────┘            │
 │  ┌────────────────────────┐             ┌────────────────────────┐            │
 │  │ DB 10.0.21.0/24 (RDS)  │             │ DB 10.0.22.0/24 (RDS)  │  no internet route
 │  └────────────────────────┘             └────────────────────────┘            │
 └──────────────── Internet Gateway (IGW) ──────────────────────────────────────┘
```

- **VPC**: your private network with a CIDR block (for example `10.0.0.0/16`). Plan it so it never overlaps with offices or other VPCs.
- **Subnet**: a slice of the VPC in **one AZ**. A subnet is "public" only because its route table sends `0.0.0.0/0` to an **Internet Gateway**.
- **Route table**: decides where traffic leaves the subnet. Every table has a `local` route for the VPC CIDR.
- **Internet Gateway (IGW)**: two-way internet access for resources with public IPs in public subnets.
- **NAT gateway**: lives in a public subnet; lets private instances reach the internet (updates, APIs) *outbound only*.
- **VPC endpoints**: reach S3, DynamoDB and other AWS services privately without going through NAT (cheaper and more secure).
- **VPC peering / Transit Gateway**: connect VPCs; **Site-to-Site VPN / Direct Connect**: connect to offices and data centres.

## Security groups vs network ACLs

| | Security group | Network ACL |
| --- | --- | --- |
| Attached to | Network interface (instance, ALB, RDS) | Subnet |
| State | Stateful (replies allowed automatically) | Stateless (allow return traffic explicitly) |
| Rules | Allow only | Allow and deny, numbered, first match wins |
| Typical use | Main access control | Coarse subnet-wide blocks |

A strong pattern is **security group referencing**: the app servers' group allows port 8000 *from the ALB's security group*, and the database group allows 5432 *from the app servers' group*. No IP addresses to maintain.

## Elastic Load Balancing

- **Application Load Balancer (ALB)**: layer 7 — HTTP/HTTPS, routing by host and path, TLS termination with ACM certificates, WAF integration, health checks to **target groups**.
- **Network Load Balancer (NLB)**: layer 4 — TCP/UDP/TLS, very high throughput, static IPs per AZ, preserves client IP.
- **Gateway Load Balancer**: inserts third-party firewalls/appliances.

ALBs live in at least two public subnets (for an internet-facing LB); targets usually sit in private subnets.

## Route 53

AWS's DNS service: hosts **public** and **private hosted zones**, registers domains, and runs **health checks**.

- **Alias records**: Route 53's answer to "CNAME at the apex" — point `example.com` directly at an ALB, CloudFront distribution or S3 website, at no query cost.
- **Routing policies**: simple, weighted (canary, blue/green), latency-based, failover (with health checks), geolocation, geoproximity, multivalue.
- **Private hosted zones** resolve internal names only inside associated VPCs.

## Commands to try

```bash
# Explore the default VPC in your region (read-only)
aws ec2 describe-vpcs --query "Vpcs[].[VpcId,CidrBlock,IsDefault]" --output table
aws ec2 describe-subnets --query "Subnets[].[SubnetId,AvailabilityZone,CidrBlock,MapPublicIpOnLaunch]" --output table
aws ec2 describe-route-tables --query "RouteTables[].Routes[].[DestinationCidrBlock,GatewayId,NatGatewayId]" --output table
aws ec2 describe-security-groups --query "SecurityGroups[].[GroupId,GroupName]" --output table

# Find security groups open to the whole internet
aws ec2 describe-security-groups --filters Name=ip-permission.cidr,Values=0.0.0.0/0 \
  --query "SecurityGroups[].[GroupId,GroupName,IpPermissions[].FromPort]" --output json

# Route 53
aws route53 list-hosted-zones --output table
aws route53 list-resource-record-sets --hosted-zone-id ZONEID --output table

# Plan subnets for a VPC with Python
python3 -c "import ipaddress as i; [print(n) for n in list(i.ip_network('10.0.0.0/16').subnets(new_prefix=24))[:6]]"
```

Hands-on goal: build the layout above with Terraform (see the Terraform lesson) — VPC, 2 public + 2 private subnets, IGW, one NAT gateway, an ALB and two EC2 targets — then destroy it. NAT gateways and ALBs cost money by the hour, so tear down the same day.

## Common mistakes

- Putting databases in public subnets or giving them public IPs.
- Forgetting the private subnet's route to the NAT gateway (instances can't install packages).
- Overlapping CIDRs that make peering impossible later.
- Security groups allowing `0.0.0.0/0` on the app port, bypassing the load balancer and WAF.
- Paying for heavy S3 traffic through NAT when a free gateway endpoint would do.

## Self-check quiz

**Q1. What actually makes a subnet "public"?**

> **Answer:** Its route table has a route for `0.0.0.0/0` to an Internet Gateway (and instances need public IPs to be reachable).

**Q2. Private instances can't download updates. What's the usual missing piece?**

> **Answer:** A NAT gateway (in a public subnet) and a `0.0.0.0/0` route to it in the private subnet's route table — or a VPC endpoint for AWS services such as S3.

**Q3. How do you allow only the load balancer to reach your app servers without listing IP addresses?**

> **Answer:** In the app servers' security group, allow the app port with the ALB's security group as the source.

**Q4. When would you choose an NLB over an ALB?**

> **Answer:** For non-HTTP TCP/UDP traffic, extremely high throughput or low latency, static IP addresses, or when the backend must see the client IP directly at layer 4.

**Q5. How can `example.com` (the apex) point to an ALB in Route 53?**

> **Answer:** With an Alias A/AAAA record targeting the ALB, since a CNAME isn't allowed at the zone apex.

## Interview questions

**Design a highly available, secure network for a web application in AWS.**

> **Answer:** A VPC with non-overlapping CIDR, spread over at least two AZs. Public subnets hold an internet-facing ALB (with ACM certificate and WAF) and NAT gateways; private subnets hold app instances in an Auto Scaling group; isolated subnets hold the database (Multi-AZ RDS). Security groups chain ALB → app → DB by group reference, NACLs stay mostly default, VPC endpoints serve S3, Route 53 alias records point at the ALB (or at CloudFront in front of it), and VPC Flow Logs plus CloudTrail provide visibility.

**An EC2 instance in a private subnet can't connect to an RDS database. How do you troubleshoot?**

> **Answer:** Check the RDS security group allows the DB port from the instance's security group, any NACL on both subnets allows the traffic and return ephemeral ports, both are in the same VPC (or properly peered/routed), DNS resolves the RDS endpoint to a private IP, and the database is available. Test with `nc -vz endpoint 5432` from the instance and look at VPC Flow Logs for REJECT records.

**What's the difference between security groups and NACLs?**

> **Answer:** Security groups are stateful, attached to network interfaces, allow-only, and evaluate all rules together. NACLs are stateless, apply to whole subnets, support allow and deny, and are evaluated in rule-number order, so return traffic must be allowed explicitly.

**Explain Route 53 failover routing.**

> **Answer:** You create a primary and a secondary record for the same name with a health check on the primary. Route 53 answers with the primary while it's healthy and switches answers to the secondary when the health check fails, giving DNS-level disaster recovery (bounded by the record's TTL).
