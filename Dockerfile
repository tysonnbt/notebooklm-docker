FROM python:3.12-slim

# Prevent Python from buffering stdout/stderr
ENV PYTHONUNBUFFERED=1

# Create non-root user
RUN useradd --create-home --shell /bin/bash nlmuser

# Install dependencies
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application
COPY app.py .

# Pre-create auth directory with correct ownership
RUN mkdir -p /home/nlmuser/.notebooklm-mcp-cli \
    && chown -R nlmuser:nlmuser /home/nlmuser/.notebooklm-mcp-cli

# Switch to non-root user
USER nlmuser

EXPOSE 8000

# Health check using httpx (already installed as dependency)
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 \
    CMD python -c "import httpx; r = httpx.get('http://localhost:8000/health'); assert r.status_code == 200"

CMD ["python", "app.py"]
