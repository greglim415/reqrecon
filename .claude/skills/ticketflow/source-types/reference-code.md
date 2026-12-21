# Reference code

**What it is:** a report on a codebase a Jira item refers to or builds on (`reference_code`
in `config.json`), such as another team's code. It records what that code actually does for each
claim the Jira item makes about it.

**How to collect it:** skip this if `reference_code` is empty. Only read the codebase: never change
it. For each epic or BLI among the Jira sources, split it into claims (what exists, what it does,
names, numbers), check each one by searching and reading the code, and write
`reference-code-<KEY>.md`:

```
Kind: reference-code
Author: ticketflow
Date: <today, yyyy-mm-dd>

## Claims
| Claim (as the Jira item puts it) | Supported, Contradicted, Not in code, Unverifiable or Vague | `path:lines` |
```

Point at code as `path:lines`, e.g. `src/model/train.py:40-52`, with the path inside
`reference_code`. Never copy code into the report: tickets cite the code itself (root
`reference_code`), and `verify` reads it from the real files.

**How to weigh it:** the code is what's true today. A claim marked Not in code or Contradicted
must never become a ticket as if it were true: put it in open questions, and cite the code that
shows it.
