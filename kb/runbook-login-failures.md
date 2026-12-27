---
title: Login and authentication failures
type: runbook
team: Identity
version: 1.6
updated: 2026-11-04
---
## Symptoms

Users cannot sign in and the authentication service returns 401 responses for passwords that are correct. Users who are already signed in may be logged out.

## Diagnosis

Check whether the failures began with a deployment or a configuration change. If every login fails, compare the token signing key version on the authentication service with the version other services expect. If only some logins fail, check for clock drift between servers, because tokens are rejected when clocks differ by more than 60 seconds.

## Fix

If the signing key changed in the last release, roll that release back. Restarting does not help, because the service loads the same wrong key again. If clocks have drifted, restart time synchronisation on the affected host.

## Security

Never turn off token checks to restore access. If you suspect stolen credentials, involve the security team before changing anything.
