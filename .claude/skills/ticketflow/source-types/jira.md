# Jira item

**What it is:** the epic or BLI being broken down, and the Jira items linked to it that matter.

**How to collect it:** through the Jira MCP tools. Save one file per item, `jira-<KEY>.md`, with
the text copied exactly:

```
Kind: jira
Author: <reporter>
Date: <created, yyyy-mm-dd>

# <KEY>: <summary>
<description>

## Comments
[<yyyy-mm-dd>] <author>: <comment>
```

**How to weigh it:** it sets the scope of the work, but it may be LLM-written or out of date:
check its specific claims (names, numbers, what exists) against the other sources before
trusting them. Comments can update the description: use the newest.
