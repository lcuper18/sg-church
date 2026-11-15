# Use Python 3.12
FROM python:3.12-slim

# Set environment variables
ENV PYTHONUNBUFFERED=1
ENV PYTHONDONTWRITEBYTECODE=1
ENV PIP_NO_CACHE_DIR=1
ENV PIP_DISABLE_PIP_VERSION_CHECK=1

# Set work directory
WORKDIR /app

# System dependencies: only the PostgreSQL client (pg_dump, for backups). Every Python
# package installs from a prebuilt wheel, so no compiler is needed in the image.
RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# The app never runs as root: docker-as-app.sh fixes the ownership of the volumes and then
# drops to this user.
RUN useradd --system --uid 10001 --home-dir /app --shell /usr/sbin/nologin app

# Copy application code
COPY . .
RUN chmod +x docker-entrypoint.sh docker-as-app.sh \
    && mkdir -p /app/media /app/backups /app/data /app/staticfiles \
    && chown -R app:app /app/media /app/backups /app/data /app/staticfiles

# Expose port
EXPOSE 8000

ENTRYPOINT ["./docker-as-app.sh"]
# Run migrations, collect static, then exec gunicorn (see docker-entrypoint.sh)
CMD ["./docker-entrypoint.sh"]
