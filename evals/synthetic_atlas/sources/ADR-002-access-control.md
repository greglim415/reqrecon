# ADR-002: Corporate SSO is the only way to sign in

- Status: Accepted
- Date: 2026-02-17
- Deciders: Ken Lim, Sara Ng

## Context

Security requires that every user of a finance system is provisioned and deprovisioned centrally.

## Decision

All access to Atlas goes through corporate SSO. There will be no local accounts and no shared logins.

## Consequences

- Joiners and leavers are handled by the identity team.
- Anyone without a corporate account cannot use Atlas.
