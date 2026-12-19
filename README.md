# reqrecon: requirements reconciler

Give it email threads, ADRs and team chat. It gives you back:

1. **Requirements**, each with who said it, when, where, and the exact quote
2. **Findings**: conflicts, superseded decisions, vague requirements, gaps
3. **Questions to ask**, grouped by person, with the conflicting quotes attached

Pure Python 3.9+ standard library. No `pip install`, so it runs on locked-down laptops.

> **Work data rule.** Only send real work emails and messages to AI tools your company has
> approved for that data. Never use a personal API key or a personal ChatGPT/Claude account
> for them. If you're unsure, ask your manager or security team first. The synthetic project
> in `evals/` is safe to use anywhere.

---

## 1. Try it on the synthetic project (5 minutes)

```
cd reqrecon-kit
python -m reqrecon ingest evals/synthetic_atlas/sources
```

That shows what was parsed: no AI involved yet. Then run the full pipeline:

```
python -m reqrecon run evals/synthetic_atlas/sources --out runs/atlas
python -m reqrecon score runs/atlas/result.json evals/synthetic_atlas/gold.json
```

Open `runs/atlas/brief.md`. The score shows how many of the 7 planted issues were found.

## 2. Connecting your AI tool

### Option A: manual (works everywhere, default)

`--provider manual` writes each prompt to `runs/<name>/manual/01_prompt.md`. You paste it into
your approved chat tool, paste the reply into `01_response.md`, save, and press Enter.
A run takes 4 or more round trips. Slow, but it works with any chat UI, and it lets you
**see exactly what the model sees**, which is great for learning.

### Option B: API (OpenAI-compatible endpoint)

Many company AI gateways and Azure OpenAI accept the OpenAI `/chat/completions` format.
Ask your platform team for the URL, auth style and model or deployment name, then:

```powershell
$env:REQRECON_URL = "https://<your-gateway>/v1/chat/completions"
$env:REQRECON_API_KEY = "<token>"
$env:REQRECON_MODEL = "<model or deployment>"
# Azure-style key header:   $env:REQRECON_AUTH = "api-key"
# Extra headers if needed:  $env:REQRECON_HEADERS = '{"AI-Resource-Group": "default"}'
python -m reqrecon run <folder> --out runs/x --provider openai
```

### Option C: something else (an internal SDK, for example)

Write a class in `reqrecon/llm.py` with one method, `_complete(system, user) -> str`, and add
it to `make_llm()`. Nothing else in the code changes.

Every response is cached in `runs/<name>/cache/`, keyed by the exact prompt. Re-running is free
and gives identical results, and when you change a prompt only the affected steps call the model
again. To get a fresh answer for an unchanged prompt, use a new `--out` folder.

## 3. Using it on real work

Put sources in one folder (subfolders are fine):

| Source | How to save it | Format |
|---|---|---|
| Email | Save as `.eml`, **or** copy-paste into a `.txt` with `From:`, `Date:`, `Subject:` lines, a blank line, then the body | `.eml` / `.txt` |
| ADRs, specs, meeting notes | Save as Markdown. `Date:`, `Status:` and `Deciders:` lines are picked up | `.md` |
| Chat | One message per line: `[2026-03-03 10:15] Alice Tan: message` | `.txt` |
| Chat export | Columns `timestamp,author,text` | `.csv` |

Several pasted items can share one `.txt`, separated by a line of `====`.
Always run `python -m reqrecon ingest <folder>` first and check the authors and dates look right.
If the parse is wrong, everything after it is wrong.

## 4. How it works

```
files --ingest--> messages --extract--> requirements --topics--> grouped
      --reconcile--> findings --questions--> questions --> brief.md + result.json
```

| File | What it does | Read it... |
|---|---|---|
| `schema.py` | The data shapes. The most important design decision. | first |
| `ingest.py` | Files to messages. No AI. | second |
| `pipeline.py` | The four steps, top to bottom | third |
| `prompts.py` | Every prompt in one place | with pipeline.py |
| `llm.py` | The only file that talks to a model | when connecting |
| `report.py` | Renders the brief | whenever |
| `score.py` | The eval | before changing anything |

**The core idea: the model proposes, the code checks.**
- Who, when and where always come from the files, never from the model.
- Quotes are checked word-for-word against the source; unverified ones are flagged.
- A message or requirement ID the model invents is dropped.
- A finding that cites no real requirement is dropped.

## 5. Learning path: exercises, in order

The code is a working baseline, deliberately simple in places. These exercises are where
the learning happens. Write the code yourself. Use AI to explain things and review your code,
not to write it. **Re-run the score after every change**, and keep a log of the numbers.

1. **Read and predict.** Read the files in the order above. Before your first real run,
   write down which of the 7 planted issues you think it will miss. Then run it.
   Were you right? Why?
2. **Email threads.** `strip_quoted_reply` throws away everything below "On ... wrote:".
   If you only saved the *last* email of a thread, the older messages are lost.
   Change it to split a thread into separate messages instead, each with its own author and date.
3. **Your real chat format.** Your company's chat export won't look like `[ts] name: text`.
   Write a parser for the format you actually have.
4. **Scale.** With more than 80 requirements, reconcile runs per topic and misses conflicts
   *across* topics (e.g. a legal rule vs a hosting ADR). Fix it: e.g. a second pass over
   only the `must` requirements and decisions, or finding candidate pairs with embeddings.
5. **A better eval.** The scorer matches keywords. Add 10 planted issues of your own
   (make them subtle: a decision that's only implied, a person without authority overriding
   someone). Then build an LLM-as-judge matcher, and **check it against your own labels by
   hand** before you trust it.
6. **Precision.** Recall alone rewards noise. For each unmatched finding, label it real or
   noise, and compute precision. Tune the reconcile prompt to improve precision without
   lowering recall.
7. **Question quality.** Nothing measures the questions yet. Write a rubric (addressed to
   the right person? answerable? not already answered by the sources?) and score them.
8. **Use it for real.** Run it before a sprint planning or a stakeholder meeting. Note which
   questions you actually asked and which conflicts were real. That's your real-world eval,
   and the story for your interviews.

## 6. Troubleshooting

- **SSL / certificate errors on the API:** corporate proxies use their own certificates.
  Python on Windows reads the Windows certificate store, so ask IT if it still fails.
- **"No JSON found":** the model replied in prose. The code retries once; if it keeps
  happening, look at the reply in `runs/<name>/cache/` (or `manual/`).
- **Weird dates or authors:** run `ingest` and fix the source format first.
