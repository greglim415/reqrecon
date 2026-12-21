# Reference code

**What it is:** a report on a codebase the item refers to or builds on (`reference_code` in
`config.json`), such as another team's code. It records what that code actually does for each
claim the item makes about it.

**How to collect it:** skip this if `reference_code` is empty. Only read the codebase: never change
it. Split the item into claims (what exists, what it does, names, numbers), check each one by
searching and reading the code, and write `reference-code-<KEY>.md`:

```
Kind: reference-code
Author: ticketflow
Date: <today, yyyy-mm-dd>

## Claims
| Claim (quoted from the item) | Supported, Contradicted, Not in code, Unverifiable or Vague | `path:line` |

## Code excerpts
<for each piece of evidence: `path:line`, then the lines copied exactly in a code block>
```

**How to weigh it:** the code is what's true today. A claim marked Not in code or Contradicted
must never become a ticket as if it were true: put it in open questions. The code excerpts can be
quoted like any other source.
