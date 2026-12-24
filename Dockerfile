# Small official Python image (Debian without the build tools).
FROM python:3.11-slim

# Print log lines immediately instead of buffering them, so Docker sees them at once.
ENV PYTHONUNBUFFERED=1

WORKDIR /srv

# Dependencies first: this layer is reused from the cache when only the code changes.
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Only the application itself, not the tests or the monitoring files.
COPY app/ app/

# Run as an ordinary user, not as root.
RUN useradd appuser
USER appuser

# Documents the port the service listens on.
EXPOSE 8080

# Docker marks the container unhealthy when /health stops answering.
# Python is used because the slim image has no curl.
HEALTHCHECK --interval=10s --timeout=3s \
  CMD ["python", "-c", "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/health')"]

# 0.0.0.0 makes the service reachable from outside the container.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8080"]
