# ticketflow

Turn epics and BLIs from other teams into Jira tickets for your team, and catch mistakes in them first.

- **Check:** compares an epic or BLI with the real codebase and flags claims that are wrong, made up or vague.
- **Draft:** breaks it down into tickets, using your ADRs, emails, chat messages and the code as sources.
- **Create:** after you review and tick the drafts, creates them in Jira.

You run it from Claude Code, which reaches Jira through your MCP connection. Nothing goes to Jira
until you have ticked it and confirmed.

```
epic / BLI ──check──> report: what's wrong with it
           ──draft──> drafts.md ──(you edit and tick)──> create ──> tickets in Jira
              ▲
   ADRs, emails, chat, code
```

---

## 1. Setup (once, about 15 minutes)

You need Python 3.9+ and Claude Code connected to Jira through MCP. There's nothing to install.

1. **Get the code:**

   ```powershell
   git clone https://github.com/greglim415/reqrecon.git
   cd reqrecon
   ```

   Later, `git pull` updates it.

2. **Create your config.** Copy `config.example.json` to `config.json` and fill in:

   | Field | What to put |
   |---|---|
   | `project` | Your team's Jira project key, where new tickets go, e.g. `"MYTEAM"` |
   | `labels` | Added to every ticket, so you can find them later, e.g. `["ticketflow"]` |
   | `team_context` | Team size, sprint length, how you like tickets written. Claude follows it. |
   | `extra_fields` | Fields your project requires. Start with `{}` and add only when Jira asks. |
   | `epic_link_field` | `"parent"` on Jira Cloud. On Jira Data Center, the Epic Link field ID, e.g. `"customfield_10014"` (ask your Jira admin or Claude). |

   `jira_url` and `auth` are only for the no-Claude-Code route (section 6).

3. **Get the codebase you'll check against,** e.g. clone the research team's repo to
   `C:\code\research-repo`. Run `git pull` in it before each check.

4. **Do a test run** with a small, low-stakes BLI, and create only one ticket. It tells you whether
   epic linking and required fields work in your Jira.

---

## 2. The flow, for each epic or BLI

Start `claude` in the `reqrecon` folder, then:

### Step 1: Check it

```
/ticketflow check RES-42 --code C:\code\research-repo
```

Claude reads RES-42 from Jira and checks every claim in it against the code. It writes
`.ticketflow/check-RES-42.md`, which starts with a verdict:

| Verdict | What to do |
|---|---|
| **Solid** | Go to step 3. |
| **Needs fixes** | Send feedback (step 2), and carry on in parallel. |
| **Largely unsupported** | Stop. Don't plan work on it until it's fixed. |

Each claim is marked **Supported**, **Contradicted**, **Not in code** (often invented by an LLM),
**Unverifiable** (e.g. a metric with no source) or **Vague**, with `file:line` evidence.

### Step 2: Send feedback (only if needed)

Ask Claude: *"Draft a comment for RES-42 from the check."* Edit it and post it yourself.
Claude never comments on or edits other teams' tickets.

### Step 3: Gather context

Make a folder for the item, e.g. `sources\RES-42\`, with one `.txt` or `.md` file per ADR, email
or chat thread. Paste in the content, with these two lines at the top:

```
Author: Ken Lim
Date: 2026-02-10

(paste the ADR, email or chat here)
```

- Use `yyyy-mm-dd` dates: sources are sorted by date, so the newest decision wins.
- Name files clearly (`ADR-001-hosting.md`, `email-legal.txt`): tickets cite them by file name.
- Only add what's relevant. Five good sources beat thirty noisy ones.

### Step 4: Draft the breakdown

```
/ticketflow draft sources\RES-42 RES-42 --code C:\code\research-repo
```

Claude reuses today's check, reads the tickets that already exist under RES-42 (so it won't
duplicate them), and writes `drafts.md`. Leave out `--code` if there's no codebase involved.

### Step 5: Review drafts.md

This is the important step. Each ticket looks like this:

```
## [ ] Story: Log every approval for audit
Epic: RES-42
Labels: ticketflow
Confidence: high

### Description
As an auditor, I want every approval logged, so that approvals can be verified.

### Acceptance criteria
- Given an approval, then the approver, time and amount are stored

### Open questions
- How do external auditors without corporate accounts get access?

### Sources
- S2 email-kickoff.txt (Priya Raman, 2026-01-12): "Every approval must be logged..."
```

Go through it in this order:

1. **Conflicts at the top of the file:** resolve them, or send them to the stakeholders as questions.
2. **`Confidence: low` and `QUOTE NOT FOUND` tickets:** fix them or delete them.
3. **Each ticket:** right size? Testable acceptance criteria? Edit anything freely.
4. **The `Epic:` line:** if RES-42 is a BLI, or it's in another team's project, Jira may refuse the
   link. Put your own team's epic there, or leave it empty.
5. **Tick the ones you want:** change `[ ]` to `[x]`.

### Step 6: Create

```
/ticketflow create
```

Claude lists the ticked tickets and asks you to confirm, then creates them. Each `[x]` becomes
`[created MYTEAM-123]`, so running it again never creates duplicates.

### Step 7: Close the loop

- Send each ticket's open questions to whoever can answer them.
- Take the new tickets to refinement with your team.

---

## 3. When requirements change

Add the new email or ADR to the item's `sources` folder and run step 4 again. Your previous
`drafts.md` is kept as `drafts.previous.md`, so no edits are lost.

Claude skips tickets that already exist, but it only finds tickets linked to the item (through the
`Epic:` line). If you created tickets with that line empty, tell Claude which ones exist so it
doesn't draft them again.

## 4. Making it better over time

- **Notice what you edit most** in `drafts.md` (e.g. "tickets are too big") and add a rule for it
  to `team_context` in `config.json`.
- **Keep the check reports.** "40% of claims weren't in the code" over a few weeks is a factual way
  to start a conversation with the research team about their process.
- **Change the workflow** by editing `.claude/skills/ticketflow/SKILL.md`. It's plain English.

## 5. Troubleshooting

| Problem | Fix |
|---|---|
| Jira says a field is required | Add it to `extra_fields` in `config.json`, e.g. `{"components": [{"name": "Backend"}]}` |
| Linking to the epic fails | Set the `Epic:` line in `drafts.md` to your own epic, or leave it empty. Check `epic_link_field`. |
| Sources show as `undated` | Add a `Date: yyyy-mm-dd` line near the top of the file. Check with `python -m ticketflow sources <folder>`. |
| Every ticket is low confidence | There's nothing to quote. Add the epic text or related emails to the sources folder. |
| The check lists plain words as "not found" | Expected: anything that looks like code is checked. Claude judges which misses matter. |

---

## 6. Without Claude Code

Everything also works with any approved AI chat tool, plus the Jira REST API or CSV import.

```powershell
python -m ticketflow prompt sources\RES-42 --epic RES-42   # writes prompt.md (reads Jira via REST)
# paste prompt.md into your AI tool, save its reply as reply.md
python -m ticketflow drafts sources\RES-42 reply.md        # writes drafts.md; review and tick it
python -m ticketflow push drafts.md                        # dry run: shows what would be sent
python -m ticketflow push drafts.md --yes                  # creates the ticked tickets
python -m ticketflow csv drafts.md                         # or: tickets.csv for Jira's CSV importer
python -m ticketflow names ticket.md C:\code\research-repo # names in a ticket that aren't in the code
```

For `--epic` and `push`, set `jira_url` and `auth` in `config.json` (`"bearer"` for Data Center,
`"basic"` for Cloud) and your token:

```powershell
$env:JIRA_TOKEN = "<token>"
$env:JIRA_EMAIL = "<you@company.com>"   # Jira Cloud only
```

Leave out `--epic` to skip Jira entirely, and put the epic's text in the sources folder instead.
Try it on the example: `python -m ticketflow prompt examples\atlas`.

---

## 7. Data rules

- Only use AI tools your company has approved for this data.
- `config.json`, `drafts.md`, `prompt.md`, `reply.md` and `.ticketflow/` stay out of git
  (see `.gitignore`). Keep your `sources` folders out of this repo too.

## What's in the repo

| Path | What it does |
|---|---|
| `.claude/skills/ticketflow/SKILL.md` | The steps Claude follows for check, draft and create |
| `ticketflow/sources.py` | Reads source files: author, date, text |
| `ticketflow/draft.py` | Builds the prompt, checks the AI's citations and quotes, writes `drafts.md` |
| `ticketflow/codecheck.py` | Finds code names in a ticket that don't exist in the codebase |
| `ticketflow/jira.py` | Reads `drafts.md`, talks to the Jira REST API, writes CSV |
| `examples/atlas/` | A small fake project to try things on |
