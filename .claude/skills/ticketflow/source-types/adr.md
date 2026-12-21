# ADR (Architecture Decision Record)

**What it is:** a technical decision from the ADR repo (`adr_repo` in `config.json`; the ADRs are
in `adr_path` inside it).

**How to collect it:** skip this if `adr_repo` is empty.
1. Run `git -C <adr_repo> pull`. Only read the repo: never commit or push there.
2. List the ADRs in `<adr_repo>/<adr_path>` with their titles, and pick the ones relevant to the
   item. Tell the user which ones you picked and why, one line each.
3. Copy each picked ADR word for word into the sources folder, with this header above it:

   ```
   Kind: adr
   Author: <the ADR's deciders, or the author of its first commit>
   Date: <the ADR's date, or the date of its latest commit>
   Status: accepted | proposed | rejected | superseded
   ```

   An ADR that only exists in an open pull request is `proposed`.

**How to weigh it:** depends on the Status.
- `accepted`: a decision in force. It outweighs messages, emails and documents; anything that
  goes against it is a conflict.
- `proposed`: still being discussed. Never draft tickets as if it were decided: anything that
  depends on it becomes an open question.
- `rejected`: turned down. Background only.
- `superseded`: replaced by a newer ADR. Use the newer one.
