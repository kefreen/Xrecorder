import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  vus: 5,
  duration: '1m',
  thresholds: {
    http_req_duration: ['p(95)<5000'],  // Uploads can be slower
    http_req_failed: ['rate<0.2'],
  },
};

const BASE_URL = __ENV.BASE_URL || 'http://localhost:8000';

export default function () {
  // Simulate file upload (small test payload)
  const testAudioData = open('/dev/urandom', 'b').slice(0, 1024);

  const formData = {
    file: http.file(testAudioData, 'test_audio.mp3', 'audio/mpeg'),
    language: 'pt-BR',
  };

  const res = http.post(`${BASE_URL}/api/upload`, formData);

  check(res, {
    'upload accepted': (r) => r.status === 200 || r.status === 201 || r.status === 422,
  });

  sleep(2);
}
