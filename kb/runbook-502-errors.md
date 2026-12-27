---
title: 502 and 504 gateway errors
type: runbook
team: Platform
version: 1.2
updated: 2026-07-29
---
## Symptoms

Users see intermittent 502 Bad Gateway or 504 Gateway Timeout responses while the service itself reports healthy.

## Diagnosis

Compare the service's keep-alive timeout with the load balancer's idle timeout. If the service closes idle connections first, the load balancer sends requests down a dead connection and returns a 502. A 504 means the service took longer than the load balancer allows.

## Fix

Set the service keep-alive timeout to at least 75 seconds, which is longer than the load balancer's 60 seconds. For a 504, find the slow endpoint before raising any timeout.
