# Tests

```bash
uv run --with pytest pytest                        # everything, except the game plugin in Lua
uv run --with pytest pytest tests/test_voices.py   # one file
uv run --with pytest --with lupa pytest            # also runs the game plugin, in a real Lua 5.1
```

## Your own settings are safe

The program keeps settings, calibration and voice memory in `~/.khazad-voice-tts`. `conftest.py` gives the tests a
temporary home folder before the program is imported, and every test starts with an empty user folder. After the last
test the real folder is compared with how it was before. If it changed, the run fails.

## What is replaced

The tests run the real program. Only the outside world is replaced, in `driver.py`: mouse and keyboard, the screen, the
speakers, the clock and the voice engine. The voice engine's voice IDs say whom they were picked for, such as `Male Dwarf`.

| Fixture | Use it to |
|---|---|
| `app` | start a mode through `main.py`, click an NPC, and check what is heard |
| `reader` | speak given sentences. Finding the window and OCR are skipped |
| `database` | use the shipped quest and NPC database |
| `user_folder` | look at or prepare files in the user folder |
| `restart` | read the settings from disk again, as a new start does |

Which test file belongs to which step is in `CONTRIBUTING.md`. Screenshots of the game are in `experiments/`. Tests that read them need Tesseract and are skipped without it.

The installers have their own stand-ins, in `test_install_steps.py` (a command runner that only remembers the commands) and in
`test_installer_update.py` (the windows, and files instead of downloads). `test_launchers.py` runs the Linux scripts with a Python that
only writes down its arguments. The `.bat` files are only read.

## Known faults

`fault("B5", "...")` marks a test that states the right behaviour while the program still does it wrong. The ID is from
`docs/2.0/AUDIT.md`. Such a test is expected to fail. When you fix the fault, the run reports `XPASS(strict)`: remove the
mark, and move the test out of `test_known_faults.py`.
