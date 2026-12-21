# Message

**What it is:** a chat thread or message about the item: Teams, Slack, or any other chat.

**How to collect it:** the user saves it in `<other_sources>/<KEY>/`, one file per thread, with
the text pasted in exactly as written, under this header:

```
Kind: message
Author: <who wrote it, or the channel's name for a thread>
Date: <yyyy-mm-dd of the first message>
```

**How to weigh it:** informal. Decisions are often buried in a reply ("ok for me"): quote the
message that makes the decision, not the one that asks. A later message can update an earlier
source. A message that goes against a decided ADR or a requirement document is a conflict.
