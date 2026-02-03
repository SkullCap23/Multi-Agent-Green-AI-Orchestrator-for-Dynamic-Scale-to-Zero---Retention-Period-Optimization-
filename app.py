from flask import Flask, request
from prometheus_client import Counter, Histogram, generate_latest, CONTENT_TYPE_LATEST
import time
import os
from datetime import datetime

app = Flask(__name__)

http_requests_total = Counter(
    'http_requests_total',
    'Total number of HTTP requests',
    ['method', 'endpoint', 'status_code']
)

http_request_duration_seconds = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint']
)

WORK_DELAY = 0.1 

@app.route("/")
def hello_world():
    start_time = time.time()
    
    print(f"Request received at {datetime.now().isoformat()} - feeding intelligence system!")
    
    time.sleep(WORK_DELAY)
    
    pod_name = os.environ.get("HOSTNAME", "unknown")
    
    http_requests_total.labels(method='GET', endpoint='/', status_code='200').inc()
    request_duration = time.time() - start_time
    http_request_duration_seconds.labels(method='GET', endpoint='/').observe(request_duration)
    
    return f"Hello from pod: {pod_name}! (This request will be analyzed by our intelligent system)\n"

@app.route("/healthz")
def healthz():
    return "OK", 200

@app.route("/metrics")
def metrics():
    return generate_latest(), 200, {'Content-Type': CONTENT_TYPE_LATEST}

if __name__ == "__main__":
    app.run(host='0.0.0.0', port=5000)