---
title: Memory leaks and out-of-memory restarts
type: runbook
team: Platform
version: 1.2
updated: 2026-08-27
---
## Symptoms

Memory use climbs steadily for hours without levelling off. The service slows down, and the platform may kill it with an out-of-memory error.

## Diagnosis

Look at `memory_pct` over the last day. A sawtooth pattern of slow growth and sudden drops means the process is being killed and restarted. Compare the start of the growth with recent deployments. Large caches without a size limit are the most common cause.

## Fix

In staging, restart the service to free the memory and restore normal response times. Then take a heap snapshot after one hour to find what is growing. Set a maximum size on every in-memory cache.

## Prevention

Alert when memory stays above 85% for ten minutes. Run a four hour soak test before releasing changes to caching code.
