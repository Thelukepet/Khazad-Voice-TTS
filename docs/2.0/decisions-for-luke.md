# Decisions for Luke

Answered on 24 December 2026. Luke took the recommended answer for all seven.

| # | Question | Answer | What changes |
|---|---|---|---|
| 1 | Which licence? `LICENSE` was Apache 2.0, `pyproject.toml` said MIT | Apache 2.0 | `pyproject.toml` now says `Apache-2.0`, the same as `LICENSE` |
| 2 | Which version number? GitHub already released v3.1.0 | v4.0.0 | `pyproject.toml` has 4.0.0. "2.0" stays the project name in these documents. The tag is set at the release |
| 3 | Sign the installer? A certificate costs money each year | No | Nothing. Checksums and pinned downloads stay (issue #48) |
| 4 | Shrink the git history? | No | Nothing. Players already get the smaller download |
| 5 | Should retail also read on a key by default? | No | Nothing. The key exists and starts empty, because middle click may already do something in the game |
| 6 | Keep the CUDA 12.1 choice? | Yes | Nothing. It stays with torch 2.5.1. Nobody here can test it |
| 7 | An NPC that the database does not have: voice of the most similar name, or the narrator (B14)? | Most similar name | Nothing. The guess can be wrong; 10 well-known names are corrected |
