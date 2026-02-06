import http from 'k6/http';
import { check, sleep } from 'k6';
import { Counter } from 'k6/metrics';

const requestCount = new Counter('request_count');

export const options = {
  scenarios: {
    light_load: {
      executor: 'constant-vus',
      vus: 5,
      duration: '30s',
    },
    medium_load: {
      executor: 'constant-vus',
      vus: 15,
      duration: '30s',
      startTime: '30s',
    },
    heavy_load: {
      executor: 'constant-vus',
      vus: 30,
      duration: '30s',
      startTime: '1m',
    },
  },
  thresholds: {
    http_req_duration: ['p(99)<2000'],
    http_req_failed: ['rate<0.05'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export default function () {
  const endpoints = [
    '/api/admin/health',
    '/api/transcriptions',
    '/api/analytics/dashboard',
  ];

  const endpoint = endpoints[Math.floor(Math.random() * endpoints.length)];
  const res = http.get(`${BASE_URL}${endpoint}`);

  check(res, {
    'status is 200': (r) => r.status === 200,
    'response time OK': (r) => r.timings.duration < 1000,
  });

  requestCount.add(1);
  sleep(0.5 + Math.random());
}
