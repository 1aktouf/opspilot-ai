---
title: Production database storage
type: runbook
team: Data
version: 2.2
updated: 2026-10-12
---
## Alert levels

The database storage alert opens at 80% used. Above 90%, treat it as a high severity incident, because PostgreSQL stops accepting writes when the disk is full.

## Diagnosis

Check the size of the write-ahead log first. An inactive replication slot makes the database keep every log file, which fills the disk quickly. Then look for the largest tables and for tables that need vacuuming.

## Fix

Raise a ticket for the database team to extend the volume, which can be done without downtime. Ask them to drop the inactive replication slot once they confirm nothing uses it. Only the database team may do this in production.
