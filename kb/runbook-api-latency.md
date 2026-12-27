---
title: High API latency
type: runbook
team: Platform
version: 1.4
updated: 2026-09-18
---
## Symptoms

The p95 latency of an API service stays above 1 second for more than five minutes. Error rate may rise slightly. CPU and memory often look normal, which points to waiting on a dependency instead of a lack of compute.

## Diagnosis

Check `db_pool_in_use` against `db_pool_size` first. If the pool is full while CPU is below 60%, requests are queuing for a database connection. Then check for a deployment in the last two hours. A pool that fills shortly after a release usually means the new version leaks connections. If the pool has spare capacity, look at downstream dependencies and slow queries instead.

## Immediate fix

For a full connection pool in staging, restart the service. A restart closes leaked connections and normally brings p95 latency back under 300 ms within two minutes. This is temporary: if the release leaks connections, the pool will fill again.

## Permanent fix

Roll back the release that introduced the leak, then fix the code so each connection returns to the pool in a `finally` block or context manager. Add a load test that holds the pool for ten minutes before releasing again.

## Risks

A restart drops requests that are in flight, usually for less than 15 seconds. Do not restart a production API service from this runbook. Production needs the on-call lead and a rolling restart.
