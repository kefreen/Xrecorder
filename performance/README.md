# Performance Tests

## Setup

Install k6:
```bash
brew install k6  # macOS
```

## Running Tests

```bash
# API Load Test
k6 run api-load-test.js

# Upload Load Test
k6 run upload-load-test.js

# Concurrent Users Test
k6 run concurrent-users.js

# With custom base URL
k6 run -e BASE_URL=http://production-url:8000 api-load-test.js
```

## Performance Budgets

- API response time: < 500ms (p95)
- Upload endpoint: < 5s (p95)
- Error rate: < 10%
- Concurrent users: 30+ simultaneous
