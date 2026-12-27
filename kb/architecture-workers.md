---
title: Background worker architecture
type: architecture
team: Platform
version: 1.3
updated: 2026-09-12
---
## Overview

The worker service runs exports, invoices and scheduled reports. It runs as `worker-staging` and takes jobs from a queue shared by eight worker processes.

## Delivery

Each job is removed from the queue only after it finishes. A job that is not finished within 15 minutes goes back to the queue. After five failed attempts it moves to the failed jobs list.
