---
title: Payments API guide
type: guide
team: Payments
version: 3.1
updated: 2026-10-23
---
## Authentication

Send the API key in the Authorization header. Keys for staging and production are different and cannot be swapped.

## Idempotency

Send an Idempotency-Key header with every charge request. If a request times out, repeat it with the same key and the customer is charged only once.

## Webhooks

The payments service sends a webhook when a charge succeeds or fails. It retries for 24 hours if your endpoint does not return a 200 response. Check the signature before trusting a webhook.
