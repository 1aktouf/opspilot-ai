---
title: Rolling back a release
type: runbook
team: Platform
version: 2.1
updated: 2026-10-02
---
## When to roll back

Roll back when a problem started within two hours of a deployment and the previous version was healthy. Prefer a rollback over a forward fix whenever users are affected and the cause is not yet understood.

## Steps

Open the deployment pipeline for the service, choose the last healthy version and select Redeploy. Confirm that no database migration shipped with the bad release. Watch error rate and p95 latency for ten minutes after the rollback finishes.

## Migrations

If the bad release included a database migration, do not roll back the application alone. Ask the database team whether the migration is backward compatible first.
