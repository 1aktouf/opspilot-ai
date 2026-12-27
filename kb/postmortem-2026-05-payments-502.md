---
title: Postmortem: payments 502 errors
type: postmortem
team: Payments
version: 1.0
updated: 2026-05-28
---
## Impact

For three hours, 2.6% of production payment requests returned a 502 error. Customers could retry, and nobody was charged twice.

## Root cause

A load balancer update raised its idle timeout to 60 seconds, but the payments service still closed idle connections after 30 seconds. The load balancer sent requests down connections that were already closed.

## Resolution

The payments team raised the keep-alive timeout to 75 seconds. Errors stopped as soon as the change was live.

## Lessons

Load balancer changes now need a check of every service's keep-alive timeout.
