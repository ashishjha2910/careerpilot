---
title: TCP/IP and the OSI model
summary: How data moves across a network in layers, and how a TCP connection is set up and torn down.
minutes: 60
match: TCP/IP and the OSI model | TCP/IP
---

## Why it matters

Every troubleshooting conversation in infrastructure starts with "which layer is broken?". If a site does not load, the cause could be a cable or Wi-Fi problem (layer 1–2), a routing or IP problem (layer 3), a blocked port or failed handshake (layer 4), or a bad certificate or HTTP error (layer 7). Thinking in layers lets you test from the bottom up instead of guessing.

## The two models

The **OSI model** has seven layers. It is a teaching model: real networks do not implement it exactly, but engineers use its layer numbers every day ("that's a layer 7 load balancer").

The **TCP/IP model** has four layers and describes how the internet actually works.

```text
 OSI model (7 layers)          TCP/IP model (4 layers)     Examples
 ---------------------         -----------------------     ---------------------------
 7 Application   \
 6 Presentation   }----------> Application                 HTTP, DNS, TLS*, SSH, SMTP
 5 Session       /
 4 Transport  --------------> Transport                    TCP, UDP
 3 Network    --------------> Internet                     IP (IPv4/IPv6), ICMP
 2 Data link  \
 1 Physical    }------------> Link                         Ethernet, Wi-Fi, ARP
```

*TLS sits between TCP and HTTP. People argue about whether it is layer 5, 6 or 7; in practice just say "TLS runs on top of TCP and under HTTP".

### What each layer adds

When you send data, each layer wraps it in its own header. This is called **encapsulation**.

```text
 Application data:                         [ HTTP request ]
 Transport adds ports:            [ TCP hdr | HTTP request ]                      = segment
 Network adds IP addresses: [ IP hdr | TCP hdr | HTTP request ]                    = packet
 Link adds MAC addresses:  [ Eth hdr | IP hdr | TCP hdr | HTTP request | Eth trl ] = frame
```

- **Link layer**: delivers frames to the next device on the same local network, using **MAC addresses**. ARP translates an IP address on your LAN into a MAC address.
- **Internet layer**: delivers packets end to end across many networks, using **IP addresses**. Routers read the destination IP and forward hop by hop. **ICMP** carries control messages such as "destination unreachable" and the echo used by `ping`.
- **Transport layer**: delivers data to the right program using **ports** (443 for HTTPS, 53 for DNS, 22 for SSH).
- **Application layer**: the protocol the program speaks (HTTP, DNS, SSH).

## TCP vs UDP

| | TCP | UDP |
| --- | --- | --- |
| Connection | Yes, set up with a handshake | No |
| Delivery | Reliable: lost data is resent, order is kept | Best effort: may be lost or arrive out of order |
| Overhead | Higher | Lower |
| Used by | HTTP/1.1, HTTP/2, SSH, SMTP, database connections | DNS (mostly), VoIP, video, QUIC (HTTP/3) |

HTTP/3 runs over **QUIC**, which is built on UDP but adds its own reliability and encryption.

## The TCP three-way handshake

Before any data flows, client and server agree on starting sequence numbers:

```text
 Client                                 Server (port 443)
   |  ---- SYN (seq=x) ------------------>  |   "I want to connect"
   |  <--- SYN-ACK (seq=y, ack=x+1) ------  |   "OK, here is my number"
   |  ---- ACK (ack=y+1) ---------------->  |   "Got it"
   |  ====== connection ESTABLISHED ======  |
```

Closing normally uses **FIN** packets from each side (each acknowledged). A **RST** (reset) aborts a connection immediately, for example when nothing is listening on the port.

What the symptoms tell you:

- **SYN sent, nothing comes back** → a firewall is silently dropping packets, or the host is down. Tools show a *timeout*.
- **SYN sent, RST comes back** → the host is up but nothing listens on that port. Tools show *connection refused*.
- **Handshake completes but the app fails** → the problem is above layer 4 (TLS, HTTP, application).

## Ports and sockets

A connection is identified by five values (the **5-tuple**): protocol, source IP, source port, destination IP, destination port. The client picks a random high **ephemeral port** (for example 51514); the server listens on a well-known port (443). That is why one server can handle thousands of clients on the same port.

Common ports to know: 22 SSH, 25 SMTP, 53 DNS, 80 HTTP, 443 HTTPS, 3306 MySQL, 5432 PostgreSQL, 6379 Redis.

## Commands to try

Run these in WSL or any Linux shell.

```bash
# Is the host reachable at layer 3? (ICMP echo; some hosts block ping, so no reply is not proof it is down)
ping -c 4 example.com

# Which routers does traffic pass through?
traceroute example.com          # or: tracepath example.com

# Can I complete a TCP handshake to port 443? (layer 4 test)
nc -vz example.com 443          # "succeeded" = handshake worked

# What is listening on my own machine, and which program owns it?
ss -tlnp                        # t=TCP, l=listening, n=numeric, p=process

# Watch a real handshake (needs sudo). In a second terminal run: curl -sI https://example.com
sudo tcpdump -i any -n 'tcp port 443 and (tcp[tcpflags] & (tcp-syn|tcp-fin|tcp-rst) != 0)'
```

In the `tcpdump` output, look for flags `[S]` (SYN), `[S.]` (SYN-ACK), `[.]` (ACK), `[F.]` (FIN) and `[R]` (RST).

## Common mistakes

- Treating "ping fails" as "host down". Many servers and cloud firewalls block ICMP while still serving HTTPS.
- Confusing **timeout** (packets dropped, usually a firewall) with **connection refused** (host answered, port closed).
- Forgetting that DNS mostly uses UDP port 53, but falls back to TCP for large responses and zone transfers.

## Self-check quiz

**Q1. A `curl` to a server hangs for 30 seconds and then times out. Another server immediately says "connection refused". What is the likely difference?**

> **Answer:** The timeout means the SYN got no reply at all, which usually means a firewall is silently dropping traffic (or the host is unreachable). "Connection refused" means the host replied with a TCP RST: it is reachable, but nothing is listening on that port.

**Q2. Which layer adds port numbers, and which adds IP addresses?**

> **Answer:** The transport layer (TCP/UDP) adds ports; the network/internet layer (IP) adds IP addresses.

**Q3. Put the handshake packets in order: ACK, SYN, SYN-ACK.**

> **Answer:** SYN, SYN-ACK, ACK.

**Q4. Why can one web server accept thousands of connections on port 443 at the same time?**

> **Answer:** Each connection is identified by the full 5-tuple. Clients use different source IPs and ephemeral source ports, so every connection is unique even though the destination port is the same.

**Q5. Name one protocol that uses UDP and one that uses TCP.**

> **Answer:** UDP: DNS (normal queries), QUIC/HTTP/3, VoIP. TCP: HTTP/1.1 and HTTP/2, SSH, SMTP, PostgreSQL.

## Interview questions

**Explain the difference between TCP and UDP, and when you would choose each.**

> **Answer:** TCP is connection-oriented and reliable: it uses a handshake, sequence numbers, acknowledgements and retransmission, and keeps data in order. UDP sends independent datagrams with no handshake or delivery guarantee, so it has less overhead and latency. Choose TCP when every byte must arrive in order (web pages, file transfer, databases). Choose UDP when speed matters more than perfect delivery or the application handles reliability itself (DNS queries, real-time voice/video, QUIC).

**Walk me through what happens at each layer when you open https://example.com.**

> **Answer:** The browser resolves the name with DNS (application layer, usually UDP 53). It opens a TCP connection to the IP on port 443 with the three-way handshake (transport). IP routes the packets hop by hop to the server (network), and on each local hop Ethernet/Wi-Fi frames carry them using MAC addresses found via ARP (link). TLS then negotiates encryption and verifies the certificate, and finally the browser sends an HTTP request and receives the response (application).

**A user can ping a server but cannot load the website. How do you troubleshoot?**

> **Answer:** Ping proves layer 3 works, so move up. Test layer 4 with `nc -vz host 443` or `curl -v`: a timeout points to a firewall or security group, refused points to a stopped service. If TCP connects, check TLS (`openssl s_client -connect host:443 -servername host`) for certificate errors, then HTTP status codes and server logs. Also confirm DNS returns the IP you pinged.

**What is the difference between a TCP RST and a FIN?**

> **Answer:** FIN is a graceful close: one side says it has finished sending, and the other acknowledges, so no data is lost. RST aborts the connection immediately, for example when a packet arrives for a port with no listener, or an application or firewall kills the connection.
