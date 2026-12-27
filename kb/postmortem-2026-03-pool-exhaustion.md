---
title: Postmortem: staging API pool exhaustion
type: postmortem
team: Platform
version: 1.0
updated: 2026-03-22
---
## Impact

The staging API had p95 latency above 2 seconds for 55 minutes. The QA team could not complete regression tests. No customers were affected.

## Root cause

Release v2.9.0 added a retry wrapper that opened a new database connection for each attempt and never returned the failed one to the pool. All 20 connections were in use 35 minutes after the deployment.

## Resolution

Restarting the service cleared the leaked connections and latency recovered in 90 seconds. The team then rolled back to v2.8.4 so that the pool would not fill again.

## Lessons

Pool usage was visible on the dashboard but had no alert. The team added an alert at 85% pool usage and a review checklist item for retry code.
