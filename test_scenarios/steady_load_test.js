
import http from 'k6/http';
import { sleep } from 'k6';

const SERVICE_URL = 'http://test-service.default.svc.cluster.local';

export const options = {
  "scenarios": {
    "steady_traffic": {
      "executor": "constant-arrival-rate",
      "rate": 2,
      "timeUnit": "1m",
      "duration": "10m",
      "preAllocatedVUs": 2,
      "maxVUs": 5
    }
  }
};

export default function() {
    console.log('Testing steady_load pattern...');
    const response = http.get(SERVICE_URL);
    
    if (response.status !== 200) {
        console.error(`Request failed with status ${response.status}`);
    }
    
    sleep(1);
}
