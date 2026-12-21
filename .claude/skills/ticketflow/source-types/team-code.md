# Team code

**What it is:** a scan of your own team's codebase (`team_code` in `config.json`): the code the
tickets will change. It records what already exists for the item, so tickets don't ask for work
that's done and name the files they'll really touch.

**How to collect it:** skip this if `team_code` is empty. Run `git -C <team_code> pull` first, and
only read the codebase: never change it. Search and read the code for each requirement in the item,
then write `team-code-<KEY>.md`:

```
Kind: team-code
Author: ticketflow
Date: <today, yyyy-mm-dd>

## Already exists      (requirement, then where: `path:line`)
## Partly exists       (what's there, what's missing, `path:line`)
## Doesn't exist yet   (requirement, and the module it would most likely go in)
## Risks               (code the tickets will touch that looks fragile, untested or shared)
## Code excerpts       (`path:line`, then the lines copied exactly in a code block)
```

Only list paths you actually opened. The user will read this file too: mention its highlights.

**How to weigh it:** don't draft tickets for what already exists. For something partly built,
write the ticket as "extend X", not "build X". When a ticket names files or modules, use only paths
from this scan.
