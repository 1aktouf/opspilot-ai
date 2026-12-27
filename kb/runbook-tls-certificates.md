---
title: Expired TLS certificates
type: runbook
team: Security
version: 1.1
updated: 2026-06-14
---
## Symptoms

Clients fail with certificate expired or handshake errors, and every request to the hostname fails at once.

## Fix

Check the certificate's expiry date, then run the renewal job for the hostname. If renewal fails, confirm the job still has permission to create the DNS validation record. Reload the load balancer after the new certificate is stored.

## Prevention

Alert 21 days before expiry. The renewal job runs daily and should renew 30 days ahead.
