---
title: Database lock contention
type: runbook
team: Data
version: 1.1
updated: 2026-07-08
---
## Symptoms

Updates hang or fail with lock timeout errors while reads continue to work. The number of waiting transactions keeps rising.

## Diagnosis

Find the transaction at the head of the lock queue. It is often a migration, or a session left idle in a transaction.

## Fix

End the blocking session after confirming with its owner. Set a five second lock timeout on every migration.
