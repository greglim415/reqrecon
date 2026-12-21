# Jira item

**What it is:** an epic, BLI or other Jira item about the work, read through the Jira MCP tools.

**How to collect it:** skip this without Jira MCP tools. Read the items whose keys the user named
for this run or the picked files mention, and the items linked to those that matter to the work.
Don't search Jira for more. Save one file per item, `jira-<KEY>.md`, with the text copied exactly:

```
Kind: jira
Author: <reporter>
Date: <created, yyyy-mm-dd>

# <KEY>: <summary>
<description>

## Comments
[<yyyy-mm-dd>] <author>: <comment>
```

**How to weigh it:** an epic or BLI sets the scope of the work, but it may be LLM-written or out
of date: check its specific claims (names, numbers, what exists) against the other sources before
trusting them. Comments can update the description: use the newest.
