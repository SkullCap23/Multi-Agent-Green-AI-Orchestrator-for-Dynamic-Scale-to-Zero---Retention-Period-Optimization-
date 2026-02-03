
import http from 'k6/http';
import { sleep } from 'k6';

const SERVICE_URL = 'http://test-service.default.svc.cluster.local';

export const options = {
  "scenarios": {
    "traffic_burst": {
      "executor": "constant-arrival-rate",
      "rate": 20,
      "timeUnit": "1s",
      "duration": "2m",
      "preAllocatedVUs": 10,
      "maxVUs": 30,
      "startTime": "0s"
    },
    "quiet_period": {
      "executor": "constant-arrival-rate",
      "rate": 0,
      "timeUnit": "1s",
      "duration": "8m",
      "preAllocatedVUs": 1,
      "maxVUs": 1,
      "startTime": "2m"
    }
  }
};

export default function() {
    console.log('Testing burst_load pattern...');
    const response = http.get(SERVICE_URL);
    
    if (response.status !== 200) {
        console.error(`Request failed with status ${response.status}`);
    }
    
    sleep(1);
}
