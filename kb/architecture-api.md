---
title: API service architecture
type: architecture
team: Platform
version: 2.0
updated: 2026-09-01
---
## Overview

The API service handles orders and accounts. It runs as `api-staging` and `api-prod` behind a load balancer, and reads and writes one PostgreSQL database per environment.

## Database connections

Each staging instance has a pool of 20 database connections and each production instance has 40. Requests wait up to 5 seconds for a free connection, then fail with a 503 error.

## Dependencies

The API calls the payments service for checkout. If payments is slow, only checkout endpoints slow down. All other endpoints depend only on the database.
