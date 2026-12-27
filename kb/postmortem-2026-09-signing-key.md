---
title: Postmortem: wrong token signing key
type: postmortem
team: Identity
version: 1.0
updated: 2026-09-05
---
## Impact

Nobody could sign in to staging for 40 minutes.

## Root cause

A release of the authentication service included a new token signing key, but the other services still expected the old one. Every new token was rejected.

## Resolution

The team first restarted the service, which made no difference. Rolling back the release restored the old key and logins worked at once.

## Lessons

Publish a new key to every service before using it to sign tokens. Keep the old key valid for 24 hours.
