---
id: KB-106
title: Payment Gateway 502/503 Incident & Checkout Outage Runbook
category: Technical Support
auto_resolvable: false
tags: 502, 503, outage, down, payment gateway, checkout error, webhook timeout, production incident
---

# Payment Gateway 502/503 Incident Runbook

When customers report `502 Bad Gateway`, `503 Service Unavailable`, or checkout webhook timeouts:

1. Cross-check the live incident feed (`check_active_outages`) for active Payments & Checkout API incidents (e.g., `INC-2026-409`).
2. Tag the ticket as **Outage-Linked** and escalate to **P0** if the customer is in production or on an Enterprise tier.
3. Route immediately to `tech-tier2` (or `enterprise-vip` for Enterprise accounts) and attach the customer's workspace ID and error timestamps to the incident bridge.
4. Provide customers with the status page link (`https://status.cloudpulse.io`) and reassure them that idempotency keys prevent double billing during retries.
