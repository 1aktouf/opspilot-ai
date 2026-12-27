---
title: Slow database queries
type: runbook
team: Data
version: 1.4
updated: 2026-08-03
---
## Symptoms

One endpoint is slow while others are fine, and database CPU is high. Connection pool use may rise as a result.

## Diagnosis

List the longest running queries and view the plan for the worst one. A sequential scan on a large table usually means a missing index. Check whether a recent release changed the query.

## Fix

Add the missing index with the concurrent option so that writes are not blocked. Cancel a single runaway query if it is holding up others.
