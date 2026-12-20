---
title: Docker
summary: Containers explained — images, containers, Dockerfiles, layers, volumes, networks and Docker Compose — plus the security habits interviewers check for.
minutes: 75
match: Docker | Containers
---

## Why it matters

Containers are how most modern software is packaged and run, from a laptop to Kubernetes. Docker lets you ship an app with exactly the dependencies it needs, so "it works on my machine" becomes "it works everywhere". You already run CareerPilot with Docker Compose; this lesson explains what's happening underneath.

## Containers vs virtual machines

```text
 Virtual machines                            Containers
 +---------+ +---------+                     +---------+ +---------+
 | App A   | | App B   |                     | App A   | | App B   |
 | Libs    | | Libs    |                     | Libs    | | Libs    |
 | Guest OS| | Guest OS|                     +---------+ +---------+
 +---------+ +---------+                     |   Container runtime   |
 |      Hypervisor     |                     |   Host OS kernel      |
 |      Host hardware  |                     |   Host hardware       |
```

A container is an ordinary Linux process isolated with kernel features (**namespaces** for what it can see, **cgroups** for how much CPU/memory it may use). It shares the host kernel, so it starts in milliseconds and uses far less memory than a VM — but the isolation is weaker than a VM's.

## Core concepts

- **Image**: a read-only template — filesystem plus metadata (command, ports, environment). Built from a **Dockerfile**, stored in a **registry** (Docker Hub, GitHub Container Registry, AWS ECR).
- **Container**: a running (or stopped) instance of an image, with a thin writable layer on top.
- **Layers**: each Dockerfile instruction creates a cached layer. Order instructions so things that change rarely come first.
- **Tag**: a name for an image version, such as `python:3.12-slim` or `myapp:1.4.2`. `latest` is just a default tag, not "newest" — pin real versions.
- **Volume**: persistent storage outside the container's lifecycle (databases!). A **bind mount** maps a host folder into a container.
- **Network**: containers on the same user-defined network reach each other by **service/container name** through Docker's internal DNS.
- **Port publishing**: `-p 8080:80` maps host port 8080 to container port 80.

## A good Dockerfile

```dockerfile
FROM python:3.12-slim                      # small, maintained base image with a pinned version

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app

RUN useradd --create-home --uid 1000 app   # don't run as root

COPY requirements.txt .                    # copy dependency list first: this layer is cached
RUN pip install --no-cache-dir -r requirements.txt

COPY . .                                   # then the code, which changes often
USER app
EXPOSE 8000
HEALTHCHECK CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health')"
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
```

Add a `.dockerignore` (`.git`, `.env`, `venv/`, `__pycache__/`) so secrets and junk never enter the image. For compiled languages, **multi-stage builds** compile in a big image and copy only the result into a small runtime image.

## Docker Compose

Compose describes a multi-container app in one YAML file:

```yaml
services:
  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_PASSWORD: ${POSTGRES_PASSWORD}
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U postgres"]
      interval: 5s
  api:
    build: ./backend
    env_file: .env
    ports:
      - "127.0.0.1:8000:8000"     # bind to localhost only
    depends_on:
      db:
        condition: service_healthy
volumes:
  pgdata:
```

`api` reaches the database at hostname `db`. `docker compose up --build`, `docker compose logs -f api`, `docker compose down` (add `-v` only if you really want to delete the volume's data).

## Commands to try

```bash
docker run --rm hello-world
docker run -d --name web -p 8080:80 nginx:alpine && curl -sI localhost:8080 | head -1
docker ps                                  # running containers
docker logs web; docker exec -it web sh    # logs; a shell inside (exit to leave)
docker stats --no-stream                   # CPU/memory per container
docker inspect web --format '{{.NetworkSettings.IPAddress}}'
docker rm -f web

docker images; docker image history nginx:alpine   # the layers of an image
docker system df                           # disk used by images, containers, volumes
docker system prune                        # remove stopped containers and dangling images (asks first)

# Scan an image for known vulnerabilities (install Trivy first: see aquasecurity.github.io/trivy)
# trivy image python:3.12-slim
```

## Security habits

- Run as a **non-root user**; never mount the Docker socket into a container unless you understand it gives root on the host.
- Use small, pinned, maintained base images; rebuild regularly to pick up patches; scan images (Trivy, Docker Scout).
- Keep secrets out of images: no `COPY .env`, no secrets in `ENV` or build args. Inject at runtime (env files, secret managers, Compose/Kubernetes secrets).
- Publish ports on `127.0.0.1` unless they must be reachable from other machines.
- Set resource limits so one container can't starve the host.

## Common mistakes

- `COPY . .` before installing dependencies, so every code change reinstalls everything (slow builds).
- Using `:latest` and getting a different image tomorrow.
- Storing database data inside the container instead of a volume, then losing it on `docker rm`.
- `docker compose down -v` deleting a database volume by accident.
- Containers that log to files inside the container instead of stdout/stderr.

## Self-check quiz

**Q1. What is the difference between an image and a container?**

> **Answer:** An image is a read-only template; a container is a running (or stopped) instance of it with its own writable layer, process and network settings.

**Q2. Why copy `requirements.txt` and install dependencies before copying the rest of the code?**

> **Answer:** Docker caches layers. Dependencies change rarely, so that layer stays cached and only the code layer rebuilds after code changes, making builds much faster.

**Q3. How does the `api` service reach the database in the Compose file above?**

> **Answer:** By the service name `db` as a hostname; Compose puts both on a shared network with built-in DNS.

**Q4. Where should a Postgres container keep its data, and why?**

> **Answer:** In a named volume (or bind mount), because the container's own writable layer is deleted when the container is removed.

**Q5. Name two Docker security best practices.**

> **Answer:** Any two of: run as a non-root user; use minimal, pinned base images and scan them; never bake secrets into images; publish ports only where needed; set resource limits; don't mount the Docker socket.

## Interview questions

**How are containers different from virtual machines?**

> **Answer:** VMs virtualise hardware and each runs a full guest OS on a hypervisor, giving strong isolation but using more resources and starting slowly. Containers share the host kernel and isolate processes with namespaces and cgroups, so they're lightweight and start in milliseconds, with weaker isolation. Many platforms run containers inside VMs to get both.

**How would you reduce the size and attack surface of a Docker image?**

> **Answer:** Use a slim or distroless base image, multi-stage builds so build tools don't ship, install only needed packages with no cache, use `.dockerignore`, run as non-root, and scan the image for CVEs, rebuilding regularly.

**A container keeps restarting. How do you troubleshoot?**

> **Answer:** `docker ps -a` for the exit code, `docker logs <container>` for the error, and `docker inspect` for the command, environment, health check and OOMKilled flag. Common causes: a crash on startup from missing config or env vars, a dependency such as the database not ready, a failing health check, or the process being killed for exceeding memory limits. I'd reproduce with `docker run -it` and a shell if needed.

**What does Docker Compose add over plain `docker run`?**

> **Answer:** A declarative file describing several services with their images or builds, environment, ports, volumes, networks, health checks and start-up dependencies, so the whole stack starts, stops and rebuilds with one command and is version-controlled with the code.
