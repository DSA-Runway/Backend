FROM python:3.13-slim

WORKDIR /app

# System dependencies for building wheels and matplotlib rendering
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libfreetype6-dev \
    libpng-dev \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Run as non-root user
RUN useradd --create-home --uid 10001 appuser \
    && mkdir -p /app/agent_libraries/output /app/agent_libraries/local_storage \
    && chown -R appuser:appuser /app
USER appuser
ENV HOME=/home/appuser \
    MPLCONFIGDIR=/home/appuser/.config/matplotlib

EXPOSE 8000

CMD ["python", "-m", "uvicorn", "agent_libraries.api_server:app", "--host", "0.0.0.0", "--port", "8000"]
