# Decisions for Luke

Only you can make these. The last column is the reversible choice used until you answer.

| # | Question | Why it matters | Until you decide |
|---|---|---|---|
| 1 | Which licence? `LICENSE` is Apache 2.0, `pyproject.toml` says MIT | They contradict each other. Contributors sent code under one of them | Both files stay as they are |
| 2 | Which version number? GitHub already released v3.1.0, and v2.0 in April | A release called 2.0 would look older than what users have | "2.0" stays the project name; no release tag is made |
| 3 | Sign the installer? A certificate costs money each year | Unsigned new `.exe` files are often flagged (issue #48) | No signing; checksums and pinned downloads only |
| 4 | Shrink the git history? `.git` is 389 MB, screenshots are 239 MB | Rewriting history breaks existing clones and forks | History stays |
| 5 | Should retail also read on a key by default? | Middle click may already do something in the game | The key exists but starts empty |
| 6 | Keep the CUDA 12.1 choice? | Its newest torch is 2.5.1, from 2024. Nobody here can test it | The choice stays, with that version fixed |
| 7 | An NPC that the database does not have gets the voice of the NPC with the most similar name (B14). Use the narrator instead when the name comes from the game itself? | The guess can be wrong: a woman with the voice of a man. The narrator is never wrong, but then about 1,000 speakers sound the same | It keeps guessing, as before. 10 well-known names are corrected |
