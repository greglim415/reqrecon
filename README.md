# ticketflow

Turn ADRs, emails, chat messages and Jira epics into Jira tickets for your team.
You review every ticket before anything is created. Plain Python 3.9+, nothing to install.

```
your files + Jira epics ──prompt──> prompt.md ──(your AI tool)──> reply.md
        ──drafts──> drafts.md (you edit and tick) ──push──> Jira
```

## Easiest: Claude Code with a Jira MCP connection

If your Claude Code CLI is connected to Jira through MCP, you don't need a Jira token or the
copy-paste step. Claude writes the drafts and talks to Jira for you.

1. Copy `config.example.json` to `config.json` and fill in `project`, `labels`, `extra_fields`,
   `epic_link_field` and `team_context` (see the table below; `jira_url` and `auth` aren't needed).
2. Put your sources in a folder (see "Every time", step 1).
3. Start `claude` in this repo and run:

   ```
   /ticketflow draft my-sources ATLAS-1 ATLAS-2
   ```

   Claude reads the epics and their existing tickets through MCP, drafts tickets into `drafts.md`,
   and summarises the conflicts and weak spots.
4. Edit `drafts.md` and tick `[x]` on the tickets you want.
5. Run `/ticketflow create`. Claude lists the tickets, asks you to confirm, creates them through
   MCP, and marks each one `[created KEY]` in `drafts.md`.

### Checking epics and BLIs against the code

When another team's epics or BLIs describe a codebase (for example, LLM-written from their code),
check them before you build on them:

```
/ticketflow check RES-42 --code C:\path\to\their\repo
```

Claude writes `.ticketflow/check-RES-42.md` with a verdict and every claim marked Supported,
Contradicted, Not in code, Unverifiable or Vague, with `file:line` evidence. It never edits their
ticket or their code.

To use the code as a source when breaking items down, add `--code` to `draft`:

```
/ticketflow draft my-sources RES-42 --code C:\path\to\their\repo
```

It runs the check first, so made-up claims become open questions instead of tickets.

You can also run the non-AI part on its own. Save a ticket's text to a file, then:
`python -m ticketflow names ticket.md C:\path\to\repo` lists the functions, files and config keys
it mentions that don't exist in the code, with "did you mean" suggestions.

The steps Claude follows are in `.claude/skills/ticketflow/SKILL.md`. Edit that file to change
the workflow.

The rest of this README covers using ticketflow without Claude Code: any AI chat tool, plus the
Jira REST API or CSV import.

## Setup (once)

1. Copy `config.example.json` to `config.json` and fill it in:

   | Field | What to put |
   |---|---|
   | `jira_url` | e.g. `https://jira.yourcompany.com` |
   | `auth` | `"bearer"` for Jira Data Center (personal access token), `"basic"` for Jira Cloud (email + API token) |
   | `project` | Project key, e.g. `ATLAS` |
   | `epic_link_field` | `"parent"` on Jira Cloud. On Data Center, the Epic Link field id, e.g. `"customfield_10014"` (ask your Jira admin) |
   | `labels` | Added to every ticket, so you can find them later |
   | `extra_fields` | Any fields your project requires, e.g. `{"components": [{"name": "Backend"}]}` |
   | `team_context` | Team size, sprint length, how you like stories written. The AI follows it. |

2. Set your Jira token (Jira Cloud also needs your email):

   ```powershell
   $env:JIRA_TOKEN = "<token>"
   $env:JIRA_EMAIL = "<you@company.com>"
   ```

## Every time

**1. Put your sources in a folder**, one `.txt` or `.md` file per ADR, email or chat thread,
with these lines near the top:

```
Author: Ken Lim
Date: 2026-02-10
```

Use `yyyy-mm-dd` dates. Sources are sorted by date, so the AI knows which decision is newest.
Name files clearly (`ADR-001-hosting.md`, `email-legal.txt`): the file name is how tickets cite them.
Check what was loaded with `python -m ticketflow sources <folder>`.

**2. Build the prompt**, reading the epics (and the tickets already under them) from Jira:

```powershell
python -m ticketflow prompt my-sources --epic ATLAS-1 ATLAS-2
```

Paste `prompt.md` into your approved AI tool and save its reply as `reply.md`.

**3. Turn the reply into drafts:**

```powershell
python -m ticketflow drafts my-sources reply.md
```

Open `drafts.md`. Resolve the conflicts listed at the top, edit anything, and change `[ ]` to `[x]`
on the tickets you want. Check anything marked `Confidence: low` or `QUOTE NOT FOUND`.

**4. Create them:**

```powershell
python -m ticketflow push drafts.md
python -m ticketflow push drafts.md --yes
```

The first command is a dry run that shows exactly what would be sent. `--yes` creates the tickets
and marks each one `[created ATLAS-123]` in `drafts.md`, so running it again never duplicates.
No API token? `python -m ticketflow csv drafts.md` writes `tickets.csv` for Jira's CSV importer.

Try it with the example first: `python -m ticketflow prompt examples/atlas`.

## Rules

- Only paste work content into AI tools your company has approved for it.
- `drafts.md`, `prompt.md`, `reply.md` and `config.json` contain work data, and `.gitignore` keeps
  them out of git. Keep your sources folder out of this repo too.

## How it works

| File | Does |
|---|---|
| `sources.py` | Reads your files: author, date, text. No AI. |
| `draft.py` | Builds the prompt. Checks the reply: citations must point at real sources, and quotes must appear word for word in them. Writes `drafts.md`. |
| `jira.py` | Reads epics, finds existing tickets, creates the tickets you ticked. |

The AI suggests and the code checks it: nothing reaches Jira that you didn't tick.

## Ideas to build next

1. **Measure it.** Keep the drafts you edited next to the AI's originals. What do you change most?
   Fix the prompt for that, then compare again.
2. **Size the work.** Ask for story points and check them against what your team actually logs.
3. **Update instead of create.** When a new decision changes an existing ticket, draft a comment
   or an edit for it rather than a new ticket.
