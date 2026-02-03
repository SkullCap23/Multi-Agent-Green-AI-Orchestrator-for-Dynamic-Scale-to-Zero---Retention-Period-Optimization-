
import http from 'k6/http';
import { sleep } from 'k6';

const SERVICE_URL = 'http://test-service.default.svc.cluster.local';

export const options = {
  "scenarios": {
    "sparse_traffic": {
      "executor": "constant-arrival-rate",
      "rate": 1,
      "timeUnit": "5m",
      "duration": "20m",
      "preAllocatedVUs": 1,
      "maxVUs": 2
    }
  }
};

export default function() {
    console.log('Testing sparse_load pattern...');
    const response = http.get(SERVICE_URL);
    
    if (response.status !== 200) {
        console.error(`Request failed with status ${response.status}`);
    }
    
    sleep(1);
}
