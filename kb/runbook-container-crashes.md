---
title: Containers that crash on startup
type: runbook
team: Platform
version: 1.2
updated: 2026-10-28
---
## Symptoms

A container starts, exits within seconds and starts again. The platform reports a crash loop and waits longer before each attempt.

## Diagnosis

Read the log of the previous attempt, not the current one. Exit code 137 means the container was killed for using too much memory. Exit code 1 usually means a configuration error.

## Fix

Correct the setting or raise the memory limit, then redeploy. If the crash began with a release, roll back first and investigate afterwards.
