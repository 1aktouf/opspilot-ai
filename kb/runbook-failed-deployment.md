---
title: Failed or stuck deployments
type: runbook
team: Platform
version: 1.7
updated: 2026-11-16
---
## Symptoms

The deployment pipeline stops at the rollout stage, or new instances never pass their health check.

## Diagnosis

Read the new instance's startup log. Missing environment variables and failed database migrations are the usual causes. The old version keeps serving traffic while the rollout is stuck.

## Fix

Cancel the rollout, add the missing setting and deploy again. Do not skip the health check to force a release through.
