---
title: Postmortem: stalled staging workers
type: postmortem
team: Platform
version: 1.0
updated: 2026-07-14
---
## Impact

No background jobs ran in staging for two hours. The queue reached 9,000 jobs and the release test was delayed by a day.

## Root cause

All eight worker processes were waiting on a connection to a file storage server that had been replaced. The connection had no timeout, so the workers waited forever.

## Resolution

Restarting the workers cleared the dead connections and the queue drained in seven minutes. The team then added a 30 second timeout to storage calls.
