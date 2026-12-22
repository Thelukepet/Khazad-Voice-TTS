# Khazad Voice TTS

Reads quest text in The Lord of the Rings Online aloud. Start with `docs/2.0/` for the current state and plans.

- Code: `khazad/`, with one folder per step from trigger to sound. The folder names are explained in `docs/2.0/grilling.md`, Q6.
- Importing a module must not create files or folders.
- Tests: `uv run --with pytest pytest`
- Work on branch `2.0`, not on `main`.

## Agent skills

### Issue tracker

Issues are in Gitea, repo `luthryth/Khazad-Voice-TTS-2.0`; GitHub is read only. See `docs/agents/issue-tracker.md`.

### Domain docs

Single-context: `GLOSSARY.md` in the root. See `docs/agents/domain.md`.
