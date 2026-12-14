# Multi-arch friendly: python:3.12-slim is published for amd64 and arm64 and all
# dependencies are pure-Python or ship manylinux wheels, so nothing is compiled.
#   docker buildx build --platform linux/amd64,linux/arm64 -t napdock:0.4.2 .
FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

COPY requirements.txt .
RUN pip install -r requirements.txt

# Unprivileged user the app runs as. The container starts as root only so that napdock/privileges.py can
# read which group owns /var/run/docker.sock, join it, and switch to this user before anything else runs
# (docker-compose.yml leaves the process just CAP_SETUID/CAP_SETGID for that moment).
RUN groupadd --system --gid 10001 napdock \
 && useradd --system --uid 10001 --gid napdock --no-create-home --shell /usr/sbin/nologin napdock \
 && mkdir /data && chown napdock:napdock /data

COPY napdock ./napdock
# Logo and favicon of the web page (served at /napdock-emblem.png)
COPY assets/napdock-emblem.png ./napdock/static/napdock-emblem.png
# Source files must be readable by the non-root user, whatever their mode on the host.
RUN chmod -R a+rX /app

# No USER line on purpose: see above.
VOLUME ["/data"]
EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/healthz', timeout=3)"]

CMD ["python", "-m", "napdock"]
