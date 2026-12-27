---
title: Email delivery problems
type: runbook
team: Messaging
version: 1.0
updated: 2026-06-30
---
## Symptoms

Customers do not receive order confirmations or password reset emails, although the system marks them as sent.

## Diagnosis

Check the bounce and spam complaint rates with the email provider. Confirm that the SPF and DKIM records for the sending domain are still valid.

## Fix

Correct the domain records and remove addresses that bounce permanently. Send again in small batches so that providers do not block the domain.
