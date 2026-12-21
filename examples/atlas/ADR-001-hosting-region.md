Kind: adr
Author: Ken Lim
Date: 2026-02-10
Status: accepted

# ADR-001: Host Atlas in a single Singapore region

- Status: Accepted
- Date: 2026-02-10
- Deciders: Ken Lim

## Decision
Atlas will be deployed in a single region: Singapore (ap-southeast-1). Database, receipt storage and backups all live in that region.

## Consequences
- Lower latency for APAC approvers; EU users see slightly higher latency.
