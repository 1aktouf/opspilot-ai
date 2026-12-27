---
title: Production change policy
type: policy
team: Operations
version: 3.0
updated: 2026-08-11
---
## Who can change production

Only the on-call lead can restart, roll back or scale a production service. Automated assistants, OpsPilot included, may read production metrics but must not change production.

## Restarting production services

Production services use a rolling restart so capacity never drops below 75%. Open a change ticket, get the on-call lead's approval, then restart one instance at a time and check health between instances.

## Emergency changes

In a severity one incident the on-call lead can approve a change verbally. Record who approved it and when in the incident ticket within one hour.
