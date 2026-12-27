---
title: Database replication lag
type: runbook
team: Data
version: 1.3
updated: 2026-06-22
---
## Symptoms

Users do not see changes they have just saved, because reads go to a replica that is behind the primary.

## Diagnosis

Compare the replica's replay position with the primary's. Lag that grows during bulk imports is expected. Lag that grows at quiet times points to a network or disk problem on the replica.

## Fix

Send reads to the primary until lag is below five seconds. Split bulk imports into smaller batches.
