---
title: Redis cache failures
type: runbook
team: Platform
version: 1.3
updated: 2026-07-17
---
## Symptoms

The cache hit rate drops sharply and database load rises at the same moment. Pages load, but slowly.

## Diagnosis

Check whether the Redis cache is reachable and whether it has reached its memory limit. An eviction rate above zero means it is full.

## Fix

Raise the memory limit or shorten how long items are kept. After emptying a cache, let traffic back in gradually so that the database is not overwhelmed.
