FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libblas-dev \
    liblapack-dev \
    gfortran \
    && rm -rf /var/lib/apt/lists/*

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

RUN pip install --no-cache-dir numpy>=1.20.0 requests>=2.25.0

COPY strategist.py .

RUN adduser --disabled-password --gecos '' strategist
RUN chown -R strategist:strategist /app
USER strategist

CMD ["python", "strategist.py"]