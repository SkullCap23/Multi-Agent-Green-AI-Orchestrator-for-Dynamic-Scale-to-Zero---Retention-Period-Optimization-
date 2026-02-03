import http from 'k6/http';
import { sleep } from 'k6';

// --- IMPORTANT: UPDATE THIS URL ---
const SERVICE_URL = 'http://sample-hibernator-app.default.136.115.202.132.sslip.io';

export const options = {
  scenarios: {
    pattern_test: {
      executor: 'constant-arrival-rate',
      rate: 1, // One iteration per 20 seconds
      timeUnit: '20s',
      duration: '3m', // Run this pattern for 3 minutes
      preAllocatedVUs: 1,
      maxVUs: 5,
    },
  },
};

export default function () {
  console.log(`Sending a request at: ${new Date().toISOString()}`);
  http.get(SERVICE_URL);
}