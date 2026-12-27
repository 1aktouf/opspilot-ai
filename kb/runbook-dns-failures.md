---
title: DNS resolution failures
type: runbook
team: Network
version: 1.0
updated: 2026-05-11
---
## Symptoms

Services log name not resolved or no such host errors. The failure may affect only some hosts.

## Diagnosis

Look up the name from inside the affected container and from your own machine. If only the container fails, the internal resolver is at fault. If both fail, check the DNS record and when it last changed.

## Fix

Correct the record and wait for the old one to expire. Lower the time to live to 60 seconds a day before any planned change.
