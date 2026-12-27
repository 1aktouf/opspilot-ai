---
title: Reading the monitoring dashboards
type: guide
team: Platform
version: 1.4
updated: 2026-08-14
---
## Key numbers

The p95 latency is the time within which 95% of requests finish. Error rate is the share of requests that return a 5xx response. Watch both, because a service can fail quickly and still look fast.

## Normal ranges

A healthy service has p95 latency under 300 ms, an error rate below 0.5%, CPU below 70% and memory below 80%.
