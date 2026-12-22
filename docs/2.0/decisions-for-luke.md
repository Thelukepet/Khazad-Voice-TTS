# Decisions for Luke

Only you can make these. The last column is the reversible choice used until you answer.

| # | Question | Why it matters | Until you decide |
|---|---|---|---|
| 1 | Which licence? `LICENSE` is Apache 2.0, `pyproject.toml` says MIT | They contradict each other. Contributors sent code under one of them | Both files stay as they are |
| 2 | Which version number? GitHub already released v3.1.0, and v2.0 in April | A release called 2.0 would look older than what users have | "2.0" stays the project name; no release tag is made |
| 3 | Sign the installer? A certificate costs money each year | Unsigned new `.exe` files are often flagged (issue #48) | No signing; checksums and pinned downloads only |
| 4 | Shrink the git history? `.git` is 389 MB, screenshots are 239 MB | Rewriting history breaks existing clones and forks | History stays |
