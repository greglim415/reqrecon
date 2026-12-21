# Email

**What it is:** an email about the item.

**How to collect it:** the user saves it in `<other_sources>/<KEY>/`, one file per email or
thread, with the text pasted in exactly as written, under this header:

```
Kind: email
Author: <sender>
Date: <yyyy-mm-dd>
Subject: <subject, optional>
```

**How to weigh it:** one person's view or requirement. A newer email can update an older source
on the same point. An email that goes against a decided ADR or a requirement document is a
conflict.
