---
title: Third-party provider outages
type: runbook
team: Platform
version: 1.1
updated: 2026-09-30
---
## Symptoms

One feature fails while the rest of the service works. Calls to an outside provider time out or return errors, and `provider_errors_pct` is high.

## Diagnosis

Check the provider's status page first. Restart the service once in staging to rule out stale connections. If errors continue after the restart, the fault is on the provider's side.

## Fix

Turn on the fallback provider if the service has one, or pause the feature and show users a message. Queue requests so that they can be sent after the provider recovers. Do not keep restarting.

## Escalation

Open a support case with the provider and include request IDs and timestamps. Record the case number in the incident ticket.
