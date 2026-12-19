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

You need Python 3.9+ and Claude Code. ticketflow reaches Jira **only** through Claude Code's Jira
MCP connection: there are no Jira tokens or URLs in this repo.

1. **Connect Claude Code to Jira** (skip this if it's already connected).

   **First, check whether it's already connected.** In a terminal, run:

   ```powershell
   claude mcp list
   ```

   If a Jira or Atlassian server is listed as connected, start `claude` and ask:
   *"Using the Jira MCP tools, show me the summary of <a ticket key you know>."* If it answers,
   you're done with this step.

   **If not, add one.** Use the Jira MCP server your company approves. Ask your team or IT which one,
   because it decides where your Jira data goes. The two common setups:

   - **Jira Cloud** (`yourcompany.atlassian.net`): Atlassian's official Rovo MCP server. Copy the
     `claude mcp add` command from
     [Atlassian's getting-started guide](https://support.atlassian.com/atlassian-rovo-mcp-server/docs/getting-started-with-the-atlassian-remote-mcp-server/).
     It looks like `claude mcp add --transport http atlassian <URL from the guide>`. Then start
     `claude`, type `/mcp`, choose the Atlassian server and sign in in the browser.
   - **Jira Data Center / Server** (your own Jira URL, e.g. `jira.yourcompany.com`): a server that
     uses a personal access token, such as [mcp-atlassian](https://github.com/sooperset/mcp-atlassian)
     (needs `uv`). Create a token in Jira (profile picture > Profile > Personal Access Tokens), then:

     ```powershell
     claude mcp add jira -e JIRA_URL=https://jira.yourcompany.com -e JIRA_PERSONAL_TOKEN=<token> -- uvx mcp-atlassian
     ```

     Check `claude mcp add --help` if your Claude Code version uses different flags. Keep the token
     out of this repo.

   Then run the check above again.

2. **Get the code:**

   ```powershell
   git clone https://github.com/greglim415/reqrecon.git
   cd reqrecon
   ```

   Later, `git pull` updates it.

3. **Create your config.** Copy `config.example.json` to `config.json` and fill in:

   | Field | What to put |
   |---|---|
   | `project` | Your team's Jira project key, where new tickets go, e.g. `"MYTEAM"` |
   | `labels` | Added to every ticket, so you can find them later, e.g. `["ticketflow"]` |
   | `team_context` | Team size, sprint length, how you like tickets written. Claude follows it. |
   | `extra_fields` | Fields your project requires. Start with `{}` and add only when Jira asks. |
   | `epic_link_field` | `"parent"` on Jira Cloud. On Jira Data Center, the Epic Link field ID, e.g. `"customfield_10014"` (ask your Jira admin or Claude). |

   Then the paths, so you don't have to type them every run (double backslashes in JSON, e.g.
   `"C:\\code\\my-team-repo"`). Leave any of them `""` if you don't use it:

   | Field | What to put | Same as |
   |---|---|---|
   | `team_code` | Your team's codebase. Scanned before drafting, so tickets skip what exists. | `--team-code` |
   | `research_code` | The research team's codebase, to check their epics and BLIs against. | `--research-code` |
   | `adr_repo` | The ADR repo. | `--adrs` |
   | `adr_path` | The folder the ADRs are in, inside that repo. Default `docs/adr`. | `--adr-path` |
   | `other_sources` | A folder with one subfolder of emails and chat per item, e.g. `other-sources` → `other-sources\RES-42\`. | `--other-sources` |

   An option on the command line always wins over the config. To skip a configured one for a single
   run, say so, e.g. `/ticketflow draft RES-42 --no-adrs`.

4. **Clone the repos you'll use** to the paths you put in `config.json`:
   - **your team's codebase**, the one your team will change;
   - **the research team's codebase**;
   - **the ADR repo**.

   Then check your settings: `python -m ticketflow config`. It shows each path and whether it exists
   and is a git clone.

   Claude runs `git pull` on your team's repo and the ADR repo before using them. For the research
   repo, run `git pull` yourself before each check. Claude only reads these repos, never changes them.

   To read the comments on ADR pull requests, ticketflow uses the GitHub CLI. Install it from
   [cli.github.com](https://cli.github.com), then sign in once:

   ```powershell
   gh auth login                                   # github.com
   gh auth login --hostname <your GitHub host>     # GitHub Enterprise, e.g. github.yourcompany.com
   ```

   Check with `gh auth status`.

5. **Do a test run** with a small, low-stakes BLI, and create only one ticket. It tells you whether
   epic linking and required fields work in your Jira.

---

## 2. The flow, for each epic or BLI

Start `claude` in the `reqrecon` folder, then:

### Step 1: Check it

```
/ticketflow check RES-42
```

Claude reads RES-42 from Jira and checks every claim in it against the research code (`research_code`
in `config.json`, or `--research-code <folder>`). It writes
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

### Step 3: Add emails and chat (optional)

Claude collects most context itself in step 4: the epic or BLI from Jira, the ADRs and their PR
discussions, the code check, and the scan of your team's code. The only things it can't reach are
**emails and chat**. If they matter, make a folder for the item inside your `other_sources` folder,
e.g. `other-sources\RES-42\`, with one `.txt` file per email or chat thread. It's picked up
automatically; no folder means no emails or chat, which is fine. Paste in the content, with these two lines at the top:

```
Author: Ken Lim
Date: 2026-02-10

(paste the email or chat here)
```

- Use `yyyy-mm-dd` dates: sources are sorted by date, so the newest decision wins.
- Name files clearly (`email-legal.txt`, `chat-scope-2026-02.txt`): tickets cite them by file name.
- Only add what's relevant. Five good sources beat thirty noisy ones.

### Step 4: Draft the breakdown

```
/ticketflow draft RES-42
```

That uses everything set in `config.json`. Options, only when you need them:

| Option | Does |
|---|---|
| `--adr-prs <n ...>` | Use these ADR pull requests, e.g. `--adr-prs 57 63`, whatever branch they target and whether merged, open or closed. Leave it out and Claude finds the relevant ones itself. |
| `--other-sources <folder>` | Take emails and chat from this folder instead of `other-sources\RES-42`. |
| `--team-code`, `--research-code`, `--adrs`, `--adr-path` | Use a different path than `config.json` for this run. |
| `--no-adrs`, `--no-research-code`, `--no-team-code`, `--no-other-sources` | Skip that source for this run. |

Claude collects everything into one working folder, `.ticketflow\RES-42\sources\`, rebuilt on
every run (your `other-sources` folder is only read):

1. **The epic or BLI itself** from Jira, with its comments, so tickets can quote it.
2. **ADRs and PR discussions:** Claude picks the relevant ADRs and pull requests, and tells you
   which. Objections in PRs often never make it into the ADR itself, so they're treated as possible
   conflicts. ADRs in open or unmerged PRs are labelled as proposals and never treated as decisions.
3. **The code check** of the research team's claims (reused if you ran step 1 today).
4. **A scan of your team's codebase:** what already exists, what's partly built, what's new, and
   which files are risky to touch. It's saved as `team-code-RES-42.md` in that folder: worth reading
   yourself.

Then it reads the tickets that already exist under RES-42 (so it won't duplicate them) and writes
`drafts.md`. Tickets skip work your code already does, say "extend X" for partly built features,
and name the files they'll change. Every file and function name in the drafts is checked against
your code.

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

Add the new email to the item's `other-sources` folder and run step 4 again. New or changed ADRs and
new PR comments are picked up automatically, because step 4 pulls the ADR repo each time. Your previous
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
| Claude says it has no Jira tools | Jira MCP isn't connected in this session. Run `claude mcp list`, then `/mcp` inside Claude to sign in (section 1, step 1). |
| `gh` fails when importing ADRs | Run `gh auth status`. For GitHub Enterprise, sign in with `gh auth login --hostname <your GitHub host>`. |
| No PR discussions were imported | The ADRs were committed directly, or the PRs went into a branch your clone hasn't checked out. Pass the PR numbers with `--adr-prs`. |
| Claude can't read a ticket | Your Jira account may not have access to that project. Open the ticket in the browser to check. |
| Jira says a field is required | Add it to `extra_fields` in `config.json`, e.g. `{"components": [{"name": "Backend"}]}` |
| Linking to the epic fails | Set the `Epic:` line in `drafts.md` to your own epic, or leave it empty. Check `epic_link_field`. |
| Sources show as `undated` | Add a `Date: yyyy-mm-dd` line near the top of the file. Check with `python -m ticketflow sources <folder>`. |
| Every ticket is low confidence | The epic or BLI is too thin to quote. Add emails or chat to `other-sources\RES-42`, or set `adr_repo`. |
| A source was skipped | Run `python -m ticketflow config`: a path marked MISSING is wrong in `config.json`. |
| The check lists plain words as "not found" | Expected: anything that looks like code is checked. Claude judges which misses matter. |

---

## 6. Data rules

- Only use AI tools and a Jira MCP server your company has approved for this data.
- `config.json`, `drafts.md`, `prompt.md`, `reply.md`, `.ticketflow/` and `other-sources/` stay out
  of git (see `.gitignore`).

## What's in the repo

| Path | What it does |
|---|---|
| `.claude/skills/ticketflow/SKILL.md` | The steps Claude follows for check, draft and create |
| `ticketflow/sources.py` | Reads source files: author, date, text |
| `ticketflow/draft.py` | Builds the prompt, checks the AI's citations and quotes, writes `drafts.md` |
| `ticketflow/adrs.py` | Copies ADRs and their PR discussions from a repo clone (git + gh) |
| `ticketflow/codecheck.py` | Finds code names in a ticket that don't exist in the codebase |
| `ticketflow/tickets.py` | Reads `drafts.md` back, lists ticked tickets, records created keys |
| `examples/atlas/` | A small fake project to try things on |
