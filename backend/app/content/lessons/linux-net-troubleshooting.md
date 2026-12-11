---
title: Networking commands and troubleshooting
summary: A bottom-up method and the exact Linux commands to find where a connection is failing — interface, route, DNS, port, TLS or application.
minutes: 60
match: Networking commands and troubleshooting | Troubleshooting
---

## Why it matters

"The site is down" or "the API can't reach the database" lands on infrastructure engineers constantly. Interviewers love troubleshooting questions because they show method. The method is simple: **test each layer from the bottom up, and change one thing at a time.**

## The method

```text
 Symptom: "app.example.com is not working"

 1. Is it everyone or just me?        -> try another network / a public checker / a colleague
 2. Interface and IP OK?              -> ip -br addr, ip route
 3. Does DNS resolve correctly?       -> dig app.example.com (compare resolvers + authoritative)
 4. Is the host reachable?            -> ping (may be blocked), traceroute / mtr
 5. Is the port open?                 -> nc -vz host 443   (timeout = filtered, refused = closed)
 6. Does TLS work?                    -> openssl s_client -connect host:443 -servername host
 7. What does HTTP say?               -> curl -v  (status code, headers, redirects, timing)
 8. Server side: listening? logs?     -> ss -tlnp, systemctl status, journalctl, app logs
```

Write down what you tested and what you saw. It speeds up the fix and makes a good incident report.

## The toolkit

### Interfaces, addresses and routes

```bash
ip -br addr                # each interface, state (UP/DOWN) and IP/CIDR
ip route                   # default gateway and routes
ip route get 10.0.2.15     # which interface and gateway a destination would use
ip neigh                   # ARP table (IP -> MAC on the local network)
```

### DNS

```bash
dig app.example.com +short
dig @1.1.1.1 app.example.com +short        # compare with a public resolver
cat /etc/resolv.conf                        # which resolver this machine uses
getent hosts app.example.com                # resolve the way applications do (includes /etc/hosts)
```

If `dig` works but the application can't resolve, check `/etc/hosts` and `/etc/nsswitch.conf` — `getent` follows the same path as apps.

### Reachability and path

```bash
ping -c 4 10.0.2.15
traceroute -n app.example.com        # hop-by-hop path; * * * means a hop doesn't reply (not always a problem)
mtr -rwc 50 app.example.com          # traceroute + packet loss per hop over 50 probes (sudo apt install mtr-tiny)
```

Loss that appears at one hop and continues to the destination is real; loss at a single middle hop only is usually that router de-prioritising ICMP replies.

### Ports and connections

```bash
nc -vz app.example.com 443           # can I complete a TCP handshake?
ss -tlnp                             # what is listening locally, on which address, owned by which process
ss -tnp state established            # current connections
sudo lsof -i :8000                   # who has port 8000 open
```

Read `ss -tlnp` carefully:

```text
 State   Local Address:Port   Process
 LISTEN  127.0.0.1:8000       users:(("uvicorn",pid=812))   <- only reachable from this machine
 LISTEN  0.0.0.0:443          users:(("nginx",pid=640))     <- all IPv4 interfaces
 LISTEN  [::]:443             users:(("nginx",pid=640))     <- all IPv6 interfaces
```

An app bound to `127.0.0.1` cannot be reached from other machines no matter what the firewall says — a very common "it works locally" bug.

### HTTP and TLS

```bash
curl -v https://app.example.com/health
curl -s -o /dev/null -w '%{http_code} dns=%{time_namelookup} connect=%{time_connect} tls=%{time_appconnect} ttfb=%{time_starttransfer}\n' https://app.example.com
curl -sv --resolve app.example.com:443:203.0.113.10 https://app.example.com/ -o /dev/null   # test one specific server
openssl s_client -connect app.example.com:443 -servername app.example.com </dev/null 2>/dev/null | openssl x509 -noout -dates -subject
```

The `-w` timing line tells you *where* time goes: slow DNS, slow connect (network/distance), slow TLS, or slow first byte (the application or origin).

### Packet capture

When logs disagree, capture what's on the wire:

```bash
sudo tcpdump -i any -n port 53                          # DNS traffic
sudo tcpdump -i any -n host 10.0.2.15 and port 5432     # traffic to the database
sudo tcpdump -i any -n -w /tmp/cap.pcap port 443        # save to open later in Wireshark
```

## Worked example

"The API returns 502 from the load balancer."

1. `curl -v https://api.example.com/health` → 502 from the LB: the LB is fine, the backend is not answering properly.
2. On the backend: `systemctl status api` → active. `ss -tlnp | grep 8000` → listening on `127.0.0.1:8000`.
3. The LB connects to the instance's private IP `10.0.1.11:8000`, but the app only listens on localhost.
4. Fix: start the app with `--host 0.0.0.0` (or the private IP), restart, re-test `curl` from another host, then through the LB.

## Commands to try

```bash
# Run the whole ladder against a real site and note each result
host=example.com
ip -br addr; ip route | head -3
dig "$host" +short
ping -c 2 "$host" || echo "ping blocked or failing"
nc -vz "$host" 443
echo | openssl s_client -connect "$host":443 -servername "$host" 2>/dev/null | openssl x509 -noout -dates
curl -s -o /dev/null -w '%{http_code} ttfb=%{time_starttransfer}s\n' "https://$host"

# Reproduce "listening only on localhost"
python3 -m http.server 8001 --bind 127.0.0.1 &
ss -tlnp | grep 8001
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8001/     # 200 locally
kill %1
```

## Common mistakes

- Jumping straight to the application while DNS points at the wrong IP.
- Concluding a host is down because ping fails.
- Forgetting that cloud security groups / NACLs and the host firewall are separate layers that both must allow traffic.
- Changing several things at once, so you never learn which one fixed it.

## Self-check quiz

**Q1. `nc -vz db.internal 5432` hangs and times out. Name two likely causes.**

> **Answer:** A firewall, security group or network ACL is dropping the traffic, or there is no route to the host (wrong subnet/route table, host down). A closed port would have been refused immediately.

**Q2. `ss -tlnp` shows `127.0.0.1:3000` for your app. Why can't the load balancer reach it?**

> **Answer:** The app is listening only on the loopback interface, so it accepts connections from the same machine only. It must bind to `0.0.0.0` or the instance's private IP.

**Q3. `dig` returns the right IP but `curl` connects somewhere else. Where would you look?**

> **Answer:** `/etc/hosts` and the resolver order in `/etc/nsswitch.conf` (check with `getent hosts name`), plus any proxy settings such as `HTTPS_PROXY`.

**Q4. The curl timing line shows `connect=0.02` but `ttfb=4.8`. Where is the delay?**

> **Answer:** After the connection and TLS are set up: the server or application (or the origin behind a CDN) is slow to produce the first byte.

**Q5. Which command shows packet loss per hop over many probes?**

> **Answer:** `mtr` (for example `mtr -rwc 50 host`).

## Interview questions

**A user says a website is slow. How do you investigate?**

> **Answer:** First establish scope — everyone or one user, one region, all pages or one. Then measure where the time goes with curl's timing variables or browser dev tools: DNS, connect, TLS, time to first byte, download. Slow DNS points to resolvers or TTLs; slow connect to network path or distance (check with mtr); slow TTFB to the application, database or origin (check server metrics and logs, CDN cache hit ratio); slow download to large assets or bandwidth. Then fix the slowest part and re-measure.

**How do you check whether a port is open on a remote server, and how do you interpret the result?**

> **Answer:** `nc -vz host port` or `curl -v telnet://host:port`. Success means the TCP handshake completed. "Connection refused" means the host answered with RST, so it's reachable but nothing listens on that port. A timeout means packets are dropped, usually by a firewall or security group, or the host is unreachable.

**An application on EC2 works with curl on the instance itself but not from your laptop. What do you check?**

> **Answer:** Whether the app listens on all interfaces rather than 127.0.0.1 (`ss -tlnp`), the host firewall, the security group inbound rule for that port and my IP, the subnet's network ACL, whether the instance has a public IP or I'm going through a load balancer, and the route table for an internet gateway. I'd test layer by layer with `nc` and `curl -v`.

**When would you use tcpdump?**

> **Answer:** When higher-level tools and logs don't explain the problem — for example to prove whether packets arrive at a server at all, whether a SYN gets a reply, what DNS queries an app actually sends, or whether a client or a middlebox resets connections. I filter tightly by host and port and can save to a pcap for Wireshark.
