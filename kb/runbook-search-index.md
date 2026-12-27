---
title: Search results missing or out of date
type: runbook
team: Search
version: 1.1
updated: 2026-08-19
---
## Symptoms

New products do not appear in search, or deleted products still do. Search itself responds quickly.

## Diagnosis

Compare the time of the last successful index build with the current time. The index should rebuild every 15 minutes. Check the indexing job for errors.

## Fix

Run the indexing job by hand. If it fails, look for a product with missing required fields and correct that record.
