---
id: KB-104
title: Troubleshooting API HTTP 429 Rate Limits and Webhook Retries
category: Technical Support
auto_resolvable: true
tags: 429, rate limit, api, throttle, webhook, retry, backoff, quota
---

# Troubleshooting API HTTP 429 Rate Limits

CloudPulse enforces per-workspace API rate limits:
- **Free:** 60 requests / minute
- **Pro:** 600 requests / minute
- **Enterprise:** 5,000 requests / minute (burstable)

## Recommended Fixes
1. Inspect the `Retry-After` and `X-RateLimit-Remaining` response headers.
2. Implement **exponential backoff with jitter** starting at 1 second.
3. Use the `/v2/batch` endpoint to combine up to 100 operations into a single HTTP request.
4. For webhook delivery failures, CloudPulse retries automatically 5 times over 24 hours; ensure your endpoint responds with `200 OK` within 5 seconds.
