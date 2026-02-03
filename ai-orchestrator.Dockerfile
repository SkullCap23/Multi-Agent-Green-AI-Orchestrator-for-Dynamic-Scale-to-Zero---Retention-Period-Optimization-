FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements
COPY ai_orchestrator/requirements.txt /app/requirements.txt
COPY requirements.txt /app/base_requirements.txt

# Install Python dependencies
RUN pip install --no-cache-dir -r /app/requirements.txt && \
    pip install --no-cache-dir -r /app/base_requirements.txt && \
    pip install --no-cache-dir langchain-google-genai

# Copy application code
COPY strategist.py /app/strategist.py
COPY ai_orchestrator/ /app/ai_orchestrator/
COPY dashboard.html /app/dashboard.html

# Create .env file placeholder (will be overridden by K8s secrets)
RUN touch /app/ai_orchestrator/.env

EXPOSE 8000

# Run the application
CMD ["python", "-m", "uvicorn", "ai_orchestrator.main:app", "--host", "0.0.0.0", "--port", "8000"]
