# ADR pull request discussion

**What it is:** everything said on a pull request that added or changed an ADR: the description,
comments, line comments and reviews. Objections and conditions raised there often never make it
into the ADR itself.

**How to collect it:** skip this if `adr_repo` is empty. Needs the GitHub CLI (`gh auth status`
must succeed).
1. Find the pull requests that changed the ADRs you picked, plus open PRs that propose new or
   changed ADRs relevant to the item. If the user named PR numbers, use those.
2. Tell the user which PRs you picked and why, one line each.
3. Save each discussion word for word, oldest entry first, with this header:

   ```
   Kind: adr-pr
   Author: PR #<number> discussion
   Date: <yyyy-mm-dd of the latest entry>
   Status: open | merged | closed
   ADRs: <the ADR files it changes>
   ```

**How to weigh it:** an objection or condition that wasn't resolved in the discussion is a
conflict, even if the PR was merged. On an `open` or `closed` PR, nothing is decided.
