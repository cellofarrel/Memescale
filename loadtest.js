import http from 'k6/http';
import { check, sleep } from 'k6';

// LO4: Define Normal vs High Load Scenarios
export const options = {
  scenarios: {
    normal_load: {
      executor: 'constant-vus',
      vus: 10, // 10 users
      duration: '30s',
    },
    stress_test: {
      executor: 'ramping-vus',
      startVUs: 0,
      stages: [
        { duration: '10s', target: 100 }, // Ramp up to 100 users fast
        { duration: '1m', target: 200 },  // Hold 200 users (High Load)
        { duration: '10s', target: 0 },   // Cool down
      ],
      startTime: '35s', // Starts after normal load finishes
    },
  },
};

// We need a dummy image for the test. 
// (For the real test, make sure you have a small 'test.jpg' in the folder)
const binFile = open('./test.jpg', 'b'); 

export default function () {
  // Test 1: Visit Homepage (Lightweight)
  const res1 = http.get('http://localhost:5000/');
  check(res1, { 'homepage status was 200': (r) => r.status === 200 });

  // Test 2: Generate Meme (CPU Heavy)
  const payload = {
    text: 'EXAM STRESS',
    image: http.file(binFile, 'test.jpg'),
  };
  
  const res2 = http.post('http://localhost:5000/generate', payload);
  check(res2, { 'generation status was 200': (r) => r.status === 200 });
  
  sleep(1);
}