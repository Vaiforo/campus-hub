import { check } from 'k6';
import http from 'k6/http';

const baseUrl = __ENV.BASE_URL || 'http://127.0.0.1:5000';

export const options = {
  stages: [
    { duration: '1m', target: 50 },
    { duration: '1m', target: 50 },
    { duration: '30s', target: 0 },
  ],
  discardResponseBodies: true,
  thresholds: {
    checks: ['rate>0.99'],
    'http_req_duration{name:GET /posts}': ['p(95)<500'],
    'http_req_duration{name:POST /posts}': ['p(95)<2000'],
  },
};

export default function () {
  if (Math.random() < 0.9) {
    const response = http.get(`${baseUrl}/posts`, { tags: { name: 'GET /posts' } });
    check(response, { 'GET /posts returns 200': (res) => res.status === 200 });
  } else {
    const body = JSON.stringify({ author: 'k6', title: 'Campus update' });
    const response = http.post(`${baseUrl}/posts`, body, {
      headers: { 'Content-Type': 'application/json' },
      tags: { name: 'POST /posts' },
    });
    check(response, { 'POST /posts returns 201': (res) => res.status === 201 });
  }
}
