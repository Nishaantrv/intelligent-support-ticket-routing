---
id: KB-107
title: Security Incident, Suspected Breach, and GDPR/Legal Escalation Protocol
category: Security & Compliance
auto_resolvable: false
tags: breach, hacked, unauthorized access, api key leaked, vulnerability, cve, gdpr, legal, subpoena, data leak
---

# Security Incident & Compliance Escalation Protocol

Any ticket reporting unauthorized login activity, leaked credentials, suspected data exfiltration, security vulnerabilities, or legal/GDPR notices MUST be handled under strict security escalation:

1. Classify as **Security & Compliance** with **P0** priority (or **P1** for routine GDPR data export inquiries).
2. **Never auto-resolve** security or legal tickets.
3. Immediately route to `secops-legal` and flag for **Human-in-the-Loop (HITL)** supervisor visibility.
4. Advise the customer (via human responder) to rotate compromised API tokens and review **Audit Logs → Active Sessions** immediately.
