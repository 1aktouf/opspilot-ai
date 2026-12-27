---
title: API rate limiting and 429 responses
type: runbook
team: Platform
version: 1.2
updated: 2026-09-09
---
## Symptoms

A client receives 429 Too Many Requests responses while other clients are unaffected.

## Diagnosis

Check the client's request rate against its limit. The default is 100 requests a minute for each API key. A sudden jump is often a client retrying without waiting.

## Fix

Ask the client to wait for the time in the Retry-After header and to back off exponentially. Raise a limit only with the approval of the API owner.
