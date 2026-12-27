---
title: Disk space running out
type: runbook
team: Platform
version: 1.3
updated: 2026-05-20
---
## Symptoms

Writes fail with no space left on device, a node reports disk pressure, or a database stops accepting writes.

## Diagnosis

Find what grew. Unrotated logs, old container images and database write-ahead logs are the usual causes. Compare usage with the previous day before deleting anything.

## Fix

Rotate and compress logs, then prune unused container images. Never delete database write-ahead log files by hand, because that can corrupt the database. Extend the volume if usage is legitimate growth.
