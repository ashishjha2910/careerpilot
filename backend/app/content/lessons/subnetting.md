---
title: Subnetting, routing and firewalls
summary: IPv4 addresses and CIDR, how to calculate subnets in your head, how routing tables pick a path, and how stateful firewalls decide what gets through.
minutes: 90
match: Subnetting, routing and firewalls | Subnetting
---

## Why it matters

Cloud networks (AWS VPCs, security groups), firewall rules, WAF IP lists and CDN origin allow-lists are all written in CIDR notation. You need to read `10.0.16.0/20` and immediately know how big it is and which addresses it contains.

## IPv4 addresses and CIDR

An IPv4 address is 32 bits, written as four 8-bit numbers (octets): `192.168.10.37`.

**CIDR notation** `/n` says how many leading bits are the **network** part; the rest identify hosts inside it.

```text
 192.168.10.37/24
 11000000.10101000.00001010 . 00100101
 |<----- 24 network bits ->| |<-8 host bits->|

 Network address:   192.168.10.0      (all host bits 0)
 Broadcast address: 192.168.10.255    (all host bits 1)
 Usable hosts:      192.168.10.1 - 192.168.10.254  (2^8 - 2 = 254)
 Subnet mask:       255.255.255.0
```

### The table to memorise

| CIDR | Mask | Addresses | Usable hosts (classic) |
| --- | --- | --- | --- |
| /32 | 255.255.255.255 | 1 | a single host |
| /30 | 255.255.255.252 | 4 | 2 |
| /29 | 255.255.255.248 | 8 | 6 |
| /28 | 255.255.255.240 | 16 | 14 |
| /27 | 255.255.255.224 | 32 | 30 |
| /26 | 255.255.255.192 | 64 | 62 |
| /25 | 255.255.255.128 | 128 | 126 |
| /24 | 255.255.255.0 | 256 | 254 |
| /20 | 255.255.240.0 | 4,096 | 4,094 |
| /16 | 255.255.0.0 | 65,536 | 65,534 |
| /8 | 255.0.0.0 | 16,777,216 | — |

Rule: addresses = 2^(32 − n). Each step of one bit halves or doubles the size.

**AWS note:** AWS reserves 5 addresses in every subnet (network, router, DNS, future use, broadcast), so a /24 subnet in a VPC gives 251 usable addresses, and the smallest allowed subnet is /28.

### Private and special ranges (RFC 1918 and friends)

- `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16` — private, not routed on the internet.
- `127.0.0.0/8` — loopback (`127.0.0.1` = this machine).
- `169.254.0.0/16` — link-local (and the cloud metadata service at `169.254.169.254` — a favourite SSRF target).
- `100.64.0.0/10` — carrier-grade NAT.
- `0.0.0.0/0` — "everything": the default route, or "any address" in a firewall rule.

## Calculating a subnet quickly

Find the **block size** in the octet where the mask stops being 255: block = 256 − mask value.

Example: which network is `172.16.45.200/20` in?

1. /20 → mask `255.255.240.0`. The interesting octet is the third one, value 240.
2. Block size = 256 − 240 = **16**. Networks in the third octet start at 0, 16, 32, 48 ...
3. 45 falls in the block starting at **32**.
4. Network `172.16.32.0/20`, broadcast `172.16.47.255`, hosts `172.16.32.1 – 172.16.47.254`.

Splitting: a `/24` split into 4 equal subnets → borrow 2 bits → four `/26` networks: `.0`, `.64`, `.128`, `.192`.

## Routing

Every host and router has a **routing table**. For each packet it chooses the route with the **longest matching prefix** (the most specific route). If nothing more specific matches, the **default route** (`0.0.0.0/0`) sends it to the **default gateway**.

```text
 Destination        Gateway        Interface
 10.0.1.0/24        (direct)       eth0        <- same subnet: deliver directly via ARP
 10.0.0.0/16        10.0.1.1       eth0        <- rest of the VPC via the router
 0.0.0.0/0          10.0.1.1       eth0        <- everything else (internet) via default gateway

 Packet to 10.0.7.9  -> matches /16 and /0, longest is /16  -> 10.0.1.1
 Packet to 8.8.8.8   -> matches only /0                     -> 10.0.1.1 (then NAT to the internet)
```

**NAT (Network Address Translation)** rewrites private source addresses to a public one on the way out, so many private hosts can share one public IP. In AWS, a NAT gateway lets private subnets reach the internet without being reachable from it.

## Firewalls

A firewall allows or denies traffic by source, destination, protocol and port.

- **Stateful** firewalls (iptables/nftables with conntrack, AWS **security groups**) remember connections: if you allow an outbound request, the reply is allowed automatically.
- **Stateless** filters (AWS **network ACLs**) check each packet alone, so you must allow return traffic explicitly, including the ephemeral port range (1024–65535).
- Rules are usually evaluated **in order, first match wins** (iptables, NACLs), with a default policy at the end. Security groups are allow-only: no deny rules, all rules are considered.
- **Default deny**: allow only what you need, deny everything else.

A typical web server policy: allow TCP 443 (and 80 for redirects) from anywhere, allow TCP 22 only from your admin IP or a bastion, allow established/related replies, drop everything else.

## Commands to try

```bash
# Your addresses and routes
ip -br addr                    # interfaces and their CIDRs
ip route                       # routing table
ip route get 8.8.8.8           # which route and source IP the kernel would use

# Subnet calculator (install once: sudo apt install -y ipcalc)
ipcalc 172.16.45.200/20

# Check yourself in Python: network, broadcast, size, and membership
python3 -c "import ipaddress as i; n=i.ip_network('172.16.45.200/20', strict=False); print(n, n.broadcast_address, n.num_addresses, i.ip_address('172.16.40.1') in n)"

# Split a /24 into four /26s
python3 -c "import ipaddress as i; print(list(i.ip_network('192.168.10.0/24').subnets(new_prefix=26)))"

# Look at firewall rules (read-only; needs sudo)
sudo nft list ruleset          # or: sudo iptables -L -n -v
```

A minimal stateful nftables policy for a web server, to read and understand (do **not** apply it over SSH without console access):

```text
table inet filter {
  chain input {
    type filter hook input priority 0; policy drop;
    ct state established,related accept
    iif "lo" accept
    tcp dport { 80, 443 } accept
    ip saddr 203.0.113.50 tcp dport 22 accept
    icmp type echo-request accept
  }
}
```

## Common mistakes

- Forgetting network and broadcast addresses when counting hosts (and AWS's 5 reserved addresses).
- Opening SSH (22) or databases (5432, 3306) to `0.0.0.0/0`.
- Stateless NACLs that allow inbound 443 but block the outbound ephemeral ports, so replies never leave.
- Overlapping CIDRs between VPCs or offices, which makes peering and VPNs impossible later. Plan address space up front.

## Self-check quiz

**Q1. How many addresses are in a /27, and how many are usable in a normal LAN?**

> **Answer:** 32 addresses; 30 usable (minus network and broadcast). In an AWS subnet, 27 would be usable.

**Q2. What network and broadcast address does 10.20.130.77/18 belong to?**

> **Answer:** /18 → mask 255.255.192.0, block size 64 in the third octet (0, 64, 128, 192). 130 is in the 128 block, so the network is 10.20.128.0/18 and the broadcast is 10.20.191.255.

**Q3. A routing table has 10.0.0.0/8 via A and 10.1.0.0/16 via B. Where does a packet to 10.1.5.5 go?**

> **Answer:** Via B, because 10.1.0.0/16 is the longest (most specific) matching prefix.

**Q4. Why don't you need an outbound rule for replies in a security group, but you do in a network ACL?**

> **Answer:** Security groups are stateful and automatically allow return traffic for allowed connections. NACLs are stateless and evaluate every packet independently, so return traffic (to ephemeral ports) must be allowed explicitly.

**Q5. Which address ranges are private under RFC 1918?**

> **Answer:** 10.0.0.0/8, 172.16.0.0/12 and 192.168.0.0/16.

## Interview questions

**Explain CIDR and subnetting to a non-network engineer.**

> **Answer:** An IP address has a network part and a host part. The /number says how many bits are the network part, so a smaller number means a bigger network: a /24 has 256 addresses, a /16 has 65,536. Subnetting divides a large range into smaller ones, for example splitting a /24 into four /26s of 64 addresses each, so you can separate public, private and database tiers and apply different rules to each.

**What is the difference between a security group and a network ACL in AWS?**

> **Answer:** A security group is attached to an instance or network interface, is stateful, supports only allow rules and evaluates all rules together. A network ACL applies to a whole subnet, is stateless, supports allow and deny rules and evaluates them in number order, first match wins, so return traffic must be allowed explicitly.

**How does a host decide where to send a packet?**

> **Answer:** It looks up the destination in its routing table and uses the longest matching prefix. If the destination is on a directly connected subnet, it resolves the MAC address with ARP and sends it directly; otherwise it sends it to the gateway listed for the matching route, falling back to the default route.

**Why is 169.254.169.254 important for security?**

> **Answer:** In cloud environments it is the instance metadata service, which can hand out temporary credentials. If an application can be tricked into fetching arbitrary URLs (SSRF), an attacker may reach it and steal those credentials. Mitigations include blocking link-local addresses in outbound fetchers and enforcing IMDSv2 on AWS.
