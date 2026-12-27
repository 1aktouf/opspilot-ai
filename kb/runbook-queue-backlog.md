---
title: Background job queue backlog
type: runbook
team: Platform
version: 1.5
updated: 2026-10-19
---
## Symptoms

Queued jobs keep rising while the number completed per minute stays near zero. Users report delayed exports, invoices or emails, but the API itself stays fast.

## Diagnosis

Check `queue_depth` and `jobs_per_minute` on the worker service. A deep queue with almost no throughput and low CPU means the workers are stuck, usually waiting on a lock or a dead connection. A deep queue with high CPU means the workers are healthy but overloaded, so add workers instead.

## Fix

For stuck workers in staging, restart the worker service. Unfinished jobs return to the queue after the restart and run again, so nothing is lost. The backlog normally clears within ten minutes.

## Risks

A job that was half finished runs again from the start. Jobs that send email or take payment must be safe to repeat before anyone restarts the workers.
