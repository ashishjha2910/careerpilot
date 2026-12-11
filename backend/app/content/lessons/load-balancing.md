---
title: Load balancing
summary: How load balancers spread traffic, layer 4 vs layer 7, balancing algorithms, health checks, sticky sessions and TLS termination.
minutes: 45
match: Load balancing | Load Balancing
---

## Why it matters

Almost every production website sits behind at least one load balancer, and a CDN is itself a giant, globally distributed load balancer and reverse proxy. Understanding health checks and timeouts explains a large share of 502/503/504 errors.

## What a load balancer does

A load balancer (LB) receives client connections on one address and forwards each request to one of several **backend** (origin) servers, so that:

- no single server is overloaded (**scalability**),
- a failed server is taken out of rotation automatically (**availability**),
- servers can be replaced or deployed one at a time without downtime.

```text
                       +-------------------+        health check: GET /health every 10 s
 Clients  ---->  VIP   |   Load balancer   | -----> app-1  10.0.1.11  (healthy)
 (internet)  :443      |  (L4 or L7)       | -----> app-2  10.0.1.12  (healthy)
                       +-------------------+ --X--> app-3  10.0.1.13  (failed 3 checks -> removed)
```

## Layer 4 vs layer 7

| | Layer 4 (transport) | Layer 7 (application) |
| --- | --- | --- |
| Sees | IPs and ports (TCP/UDP) | Full HTTP: host, path, headers, cookies |
| Can route by | Connection only | Hostname, URL path, header, cookie |
| TLS | Usually passed through | Usually terminated (decrypted) at the LB |
| Speed | Very fast, low overhead | More work per request, more features |
| AWS example | Network Load Balancer (NLB) | Application Load Balancer (ALB) |
| Other examples | HAProxy (TCP mode), IPVS | NGINX, HAProxy (HTTP mode), Envoy, CDNs |

Layer 7 lets you do `api.example.com → API servers` and `/images/* → image servers`, add headers, redirect HTTP to HTTPS, or attach a WAF.

## Balancing algorithms

- **Round robin** — each new request goes to the next server in turn. Simple; fine when servers and requests are similar.
- **Weighted round robin** — bigger servers get proportionally more traffic; also used for canary releases (send 5% to the new version).
- **Least connections** — send to the server with the fewest active connections; better when request durations vary.
- **IP hash / consistent hashing** — the same client (or the same URL, in caches) tends to land on the same server.

## Health checks

The LB regularly probes each backend (TCP connect, or an HTTP request such as `GET /health` expecting 200). After a number of failures (the *unhealthy threshold*) the server is removed; after a number of successes it returns.

Good health checks test what users need (the app can answer), but stay cheap and do not depend on every downstream system — otherwise one slow database marks *all* servers unhealthy at once and the LB returns 503 for everything.

## Sticky sessions

**Session affinity** (sticky sessions) pins a client to one backend, usually with a cookie set by the LB. It helps apps that keep session state in memory, but it spreads load unevenly and loses sessions when that server dies. The better design is **stateless** app servers with sessions stored in a shared store (Redis, a database) or in signed tokens.

## TLS termination and the client IP

At a layer 7 LB, TLS is usually **terminated**: the LB holds the certificate, decrypts the request, inspects it, and forwards it to the backend either as plain HTTP inside a private network or re-encrypted (end-to-end TLS).

Because the backend now sees the LB's IP as the source, the LB adds the original client address in a header:

```text
 X-Forwarded-For: 198.51.100.23, 203.0.113.5
                  ^ original client  ^ proxies added along the way
 X-Forwarded-Proto: https
```

Only trust these headers when they come from your own LB or CDN; anyone can send a fake `X-Forwarded-For`. Layer 4 LBs use the **PROXY protocol** for the same purpose.

## Timeouts

Each hop has timeouts: client → LB idle timeout, LB → backend connect and response timeouts. If the backend takes longer than the LB is willing to wait, the client gets **504**. If the backend closes idle keep-alive connections *sooner* than the LB expects, the LB may reuse a dead connection and return **502**. Rule of thumb: the backend's keep-alive timeout should be longer than the LB's idle timeout.

## Commands to try

Run a tiny two-backend lab with NGINX in Docker (needs Docker Desktop with WSL integration):

```bash
mkdir -p ~/lb-lab && cd ~/lb-lab
cat > nginx.conf <<'CONF'
events {}
http {
  upstream app {
    server app1:5678;
    server app2:5678;
  }
  server {
    listen 80;
    location / {
      proxy_pass http://app;
      proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
  }
}
CONF
docker network create lblab
docker run -d --name app1 --network lblab hashicorp/http-echo -listen=:5678 -text="hello from app1"
docker run -d --name app2 --network lblab hashicorp/http-echo -listen=:5678 -text="hello from app2"
docker run -d --name lb --network lblab -p 8080:80 -v "$PWD/nginx.conf:/etc/nginx/nginx.conf:ro" nginx:alpine

for i in 1 2 3 4; do curl -s localhost:8080; done   # alternates app1 / app2 (round robin)
docker stop app2
for i in 1 2 3; do curl -s localhost:8080; done     # NGINX marks app2 failed and keeps serving app1

# Clean up
docker rm -f lb app1 app2 && docker network rm lblab
```

Open-source NGINX does *passive* health checks (it notices failed requests); active probes need NGINX Plus, HAProxy or a cloud LB.

## Common mistakes

- Health check endpoints that hit the database or other services, causing all backends to fail together.
- Trusting `X-Forwarded-For` from the internet for security decisions or rate limits.
- Storing sessions in server memory and then scaling out without sticky sessions (users get logged out randomly).
- Mismatched timeouts between LB and backend causing intermittent 502s.

## Self-check quiz

**Q1. You need to send `/api/*` to one group of servers and everything else to another. Do you need an L4 or an L7 load balancer?**

> **Answer:** Layer 7, because routing on the URL path requires reading the HTTP request.

**Q2. Why can a bad health check take down a whole site?**

> **Answer:** If the check depends on a shared dependency (for example the database) and that dependency slows down, every backend fails the check at once and the LB removes them all, returning 503 even though the servers could still serve some traffic.

**Q3. What header tells the backend the original client IP behind an HTTP load balancer?**

> **Answer:** `X-Forwarded-For` (the first address is the original client, as long as only trusted proxies added entries). `X-Real-IP` and the standard `Forwarded` header are alternatives; L4 LBs can use the PROXY protocol.

**Q4. When is least-connections better than round robin?**

> **Answer:** When requests take very different amounts of time, so some servers build up long-running connections; least-connections sends new work to the least busy server.

**Q5. What is TLS termination?**

> **Answer:** Decrypting TLS at the load balancer (which holds the certificate), so it can inspect and route HTTP, then forwarding to backends either in plain HTTP on a private network or re-encrypted.

## Interview questions

**What is the difference between a layer 4 and a layer 7 load balancer?**

> **Answer:** A layer 4 LB forwards TCP/UDP connections based on IP and port without understanding the content, so it is very fast and protocol-agnostic. A layer 7 LB understands HTTP, so it can route by host, path, header or cookie, terminate TLS, rewrite headers, redirect, cache or apply a WAF, at the cost of more processing per request.

**Users get intermittent 502 errors behind a load balancer. What would you check?**

> **Answer:** Backend health and logs at the times of the errors, whether a backend is crashing or restarting, and timeout settings — especially backend keep-alive shorter than the LB's idle timeout, which makes the LB reuse closed connections. I would also check whether the errors correlate with deployments (servers removed without draining), TLS problems between LB and backend, and resource limits such as connection or file-descriptor exhaustion.

**Why are sticky sessions often considered an anti-pattern?**

> **Answer:** They spread load unevenly, make autoscaling and deployments harder, and lose user sessions when a server fails. Keeping app servers stateless, with sessions in a shared store or a signed token, lets any server handle any request.

**How does a CDN relate to a load balancer?**

> **Answer:** A CDN is a globally distributed layer 7 reverse proxy: DNS or anycast steers users to a nearby edge server, which caches content and forwards cache misses to the origin, often across several origins with health checks and failover. It does load balancing at global scale, plus caching and security features such as a WAF and DDoS protection.
