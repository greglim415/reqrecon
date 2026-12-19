# ADR-001: Host Atlas in a single Singapore region

- Status: Accepted
- Date: 2026-02-10
- Deciders: Ken Lim

## Context

Most approvers are based in APAC. The current tool is hosted in the US and page loads from Singapore take 3-4 seconds. Running more than one region doubles our operating cost for the first year.

## Decision

Atlas will be deployed in a single region: Singapore (ap-southeast-1). Database, file storage for receipts, and backups all live in that region.

## Consequences

- Lower latency for APAC approvers.
- EU users will see slightly higher latency.
- Adding a second region later requires a data migration plan.
