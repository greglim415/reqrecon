# ticketflow

Turn epics and BLIs into Jira tickets for your team, and catch mistakes in them first.

- **Check:** compares an epic or BLI with the code it talks about, and flags claims that are wrong,
  made up or vague.
- **Draft:** breaks it down into tickets, using messages, emails, documents and code as sources.
  Every ticket quotes its sources, and every quote is checked against them.
- **Create:** after you review and tick the drafts, creates them in Jira.

You run it from Claude Code, which reaches Jira through your MCP connection. Nothing goes to Jira
until you have ticked it and confirmed.

```
epic / BLI ──check──> verdict: what's wrong with it
           ──draft──> drafts.md ──(you edit and tick)──> create ──> tickets in Jira
              ▲
   messages, emails, documents, code
```

---

## 1. Setup (once, about 10 minutes)

You need Python 3.9+ and Claude Code. ticketflow reaches Jira **only** through Claude Code's Jira
MCP connection: there are no Jira tokens or URLs in this repo.

1. **Connect Claude Code to Jira** (skip this if it's already connected).

   **First, check whether it's already connected.** In a terminal, run `claude mcp list`. If a Jira
   or Atlassian server is listed as connected, start `claude` and ask: *"Using the Jira MCP tools,
   show me the summary of <a ticket key you know>."* If it answers, you're done with this step.

   **If not, add one.** Use the Jira MCP server your company approves. Ask your team or IT which
   one, because it decides where your Jira data goes. The two common setups:

   - **Jira Cloud** (`yourcompany.atlassian.net`): Atlassian's official Rovo MCP server. Copy the
     `claude mcp add` command from
     [Atlassian's getting-started guide](https://support.atlassian.com/atlassian-rovo-mcp-server/docs/getting-started-with-the-atlassian-remote-mcp-server/).
     Then start `claude`, type `/mcp`, choose the Atlassian server and sign in in the browser.
   - **Jira Data Center / Server** (your own Jira URL): a server that uses a personal access token,
     such as [mcp-atlassian](https://github.com/sooperset/mcp-atlassian) (needs `uv`). Create a
     token in Jira (profile picture > Profile > Personal Access Tokens), then:

     ```powershell
     claude mcp add jira -e JIRA_URL=https://jira.yourcompany.com -e JIRA_PERSONAL_TOKEN=<token> -- uvx mcp-atlassian
     ```

     Keep the token out of this repo.

2. **Get the code:**

   ```powershell
   git clone https://github.com/greglim415/ticketflow.git
   cd ticketflow
   ```

3. **Create your config.** Copy `config.example.json` to `config.json` and fill it in. Use double
   backslashes in paths, e.g. `"C:\\code\\my-team-repo"`, and leave a path `""` to skip that source.

   | Field | What to put |
   |---|---|
   | `project` | Your team's Jira project key, where new tickets go, e.g. `"MYTEAM"` |
   | `labels` | Added to every ticket, so you can find them later, e.g. `["ticketflow"]` |
   | `team_context` | Team size, sprint length, how you like tickets written. Claude follows it. |
   | `extra_fields` | Fields your project requires. Start with `{}` and add only when Jira asks. |
   | `epic_link_field` | `"parent"` on Jira Cloud. On Jira Data Center, the Epic Link field ID, e.g. `"customfield_10014"`. |
   | `team_code` | A clone of your team's codebase, the one the tickets will change. |
   | `reference_code` | A clone of the codebase the epics talk about, e.g. another team's, to check their claims. |
   | `other_sources` | A folder with one subfolder per item for your messages, emails and documents, e.g. `other-sources\RES-42\`. |

   Claude only reads the codebases, never changes them. It pulls `team_code` before using it; pull
   `reference_code` yourself.

4. **Do a test run** with a small, low-stakes item, and create only one ticket. It tells you
   whether epic linking and required fields work in your Jira.

---

## 2. The flow, for each epic or BLI

Start `claude` in the `ticketflow` folder, then:

### Step 1: Check it (optional)

```
/ticketflow check RES-42
```

Claude reads RES-42 and checks every claim in it against `reference_code`. You get a verdict:

| Verdict | What to do |
|---|---|
| **Solid** | Go on to step 2. |
| **Needs fixes** | Ask Claude to draft a comment for the item's authors, then post it yourself. Carry on in parallel. |
| **Largely unsupported** | Stop. Don't plan work on it until it's fixed. |

### Step 2: Add messages, emails and documents (optional)

Claude collects the Jira item and the code itself. What it can't reach is your **messages, emails
and documents**. If they matter, put them in a folder for the item, e.g. `other-sources\RES-42\`,
one `.txt` or `.md` file each, starting with this header:

```
Kind: email
Author: Priya Raman
Date: 2026-02-10

(paste the email here, exactly as written)
```

- `Kind` is `message`, `email` or `document`.
- Use `yyyy-mm-dd` dates: when sources disagree, the newest one wins.
- Name files clearly (`email-legal.txt`, `chat-scope.txt`): tickets cite them by file name.
- Only add what's relevant. Five good sources beat thirty noisy ones.

### Step 3: Draft

```
/ticketflow draft RES-42
```

Claude collects every source into `.ticketflow\RES-42\sources\` (rebuilt each run): your files, the
Jira item, a check of `reference_code` and a scan of `team_code`. The scan, `team-code-RES-42.md`,
shows what your code already has for the item, and is worth reading yourself.

Then it writes `drafts.md`, and checks every quote in it against the sources with
`python -m ticketflow verify`.

### Step 4: Review drafts.md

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
- email-kickoff.txt: "Every approval must be logged with who approved, when, and the amount"
```

Go through it in this order:

1. **Conflicts at the top of the file:** resolve them, or send them to the stakeholders.
2. **`Confidence: low` tickets, and citations marked `(CHECK: ...)`:** fix them or delete them.
3. **Each ticket:** right size? Testable acceptance criteria? Edit anything freely.
4. **The `Epic:` line:** if Jira may refuse the link (e.g. the item is in another team's project),
   put your own team's epic there, or leave it empty.
5. **Tick the ones you want:** change `[ ]` to `[x]`.

### Step 5: Create

```
/ticketflow create
```

Claude checks the quotes again (your edits can break them), lists the ticked tickets and asks you
to confirm, then creates them. Each `[x]` becomes `[created MYTEAM-123]`, so running it again never
creates duplicates.

---

## 3. When requirements change

Add the new message or email to the item's folder and run the draft again. Your previous
`drafts.md` is kept as `drafts.previous.md`. Claude skips tickets that already exist under the
item; if you created tickets with an empty `Epic:` line, tell Claude which ones exist.

## 4. Making it better over time

- **Lessons:** when the quote check keeps catching the same kind of mistake, Claude proposes a
  lesson for `.claude/skills/ticketflow/lessons.md`. It's only added if you approve, and Claude
  reads it before every draft.
- **Notice what you edit most** in `drafts.md` (e.g. "tickets are too big") and add a rule for it
  to `team_context` in `config.json`.
- **Add a kind of source:** write a file in `.claude/skills/ticketflow/source-types/`, e.g.
  `meeting-notes.md`, saying what it is, how to collect it and how to weigh it. Copy an existing
  one to start. Its file name becomes a `Kind:`.

## 5. Troubleshooting

| Problem | Fix |
|---|---|
| Claude says it has no Jira tools | Jira MCP isn't connected in this session. Run `claude mcp list`, then `/mcp` inside Claude to sign in. |
| Claude can't read a ticket | Your Jira account may not have access to that project. Open it in the browser to check. |
| A source has header problems | Run `python -m ticketflow sources .ticketflow\RES-42\sources`: it lists each file's problems. |
| Jira says a field is required | Add it to `extra_fields` in `config.json`, e.g. `{"components": [{"name": "Backend"}]}` |
| Linking to the epic fails | Set the `Epic:` line in `drafts.md` to your own epic, or leave it empty. Check `epic_link_field`. |
| Every ticket is low confidence | The item is too thin to quote. Add messages, emails or documents to its folder. |

## 6. Data rules

- Only use AI tools and a Jira MCP server your company has approved for this data.
- `config.json`, `drafts*.md`, `.ticketflow/` and `other-sources/` stay out of git.

## What's in the repo

| Path | What it does |
|---|---|
| `.claude/skills/ticketflow/SKILL.md` | The steps Claude follows for check, draft and create |
| `.claude/skills/ticketflow/source-types/` | One file per kind of source: what it is, how to collect it, how to weigh it |
| `.claude/skills/ticketflow/lessons.md` | Lessons from past runs, read before every draft |
| `ticketflow/sources.py` | Reads source files and checks their headers |
| `ticketflow/verify.py` | Checks every quote in `drafts.md` against its source |
| `examples/atlas/` | A small made-up project to try things on |
