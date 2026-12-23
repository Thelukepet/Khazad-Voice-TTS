# Working on Khazad

This page shows where each step lives and how to test it. You need no game and no graphics card for most changes.

## Start

```bash
git clone --depth 1 <this repository>    # downloads about 370 MB, of which 237 MB are screenshots for the tests
uv run --with pytest --with lupa pytest  # makes .venv at the first run, then runs all tests
uv run python main.py --check            # tests every part on this computer and speaks one sentence
```

You also need [uv](https://docs.astral.sh/uv/) and Tesseract. Without Tesseract, the tests that read screenshots are skipped.

## From a click to a voice

```mermaid
flowchart LR
  A["triggers<br/>a click on an NPC,<br/>or the read key"] --> B["screen<br/>screenshot, and find<br/>the quest window"]
  B --> C["reading<br/>OCR, and clean up<br/>its mistakes"]
  C --> D["quests<br/>look up the<br/>right text"]
  D --> E["voices<br/>choose a voice<br/>and remember it"]
  E --> F["speech<br/>make the sound<br/>and play it"]
```

`khazad/app/modes.py` waits for the trigger and takes the screenshot. `khazad/app/narrator.py` runs the steps after that. Each
step has its own folder:

| Folder | What it does | Start reading at | Its tests, in `tests/` |
|---|---|---|---|
| `khazad/triggers/` | Follows `Script.log`, waits for keys, installs the game plugin | `script_log.py`, `keys.py` | `test_script_log.py`, `test_keys.py`, `test_game_plugin.py` |
| `khazad/screen/` | Takes the screenshot, finds the quest window, calibration | `finding.py` | `test_finding_the_window.py`, `test_layout_and_templates.py`, `test_auto_calibrate.py`, `test_static_calibration.py` |
| `khazad/reading/` | From picture to clean text | `reader.py` | `test_reader.py`, `test_cleanup.py`, `test_sentences.py`, `test_models.py` |
| `khazad/quests/` | Quest and NPC database, the player's name in the text | `database.py` | `test_quest_texts.py`, `test_npc_lookup.py`, `test_word_choices.py`, `test_player_var_extraction.py` |
| `khazad/voices/` | Chooses a voice and remembers it | `choosing.py` | `test_voices.py`, `test_voice_memory.py`, `test_memory_files.py`, `test_narrator_choice.py` |
| `khazad/speech/` | Kokoro, OmniVoice, and playing the sound | `speaker.py` | `test_speech_queue.py`, `test_speech_errors.py` |

The other folders:

| Folder | What it does |
|---|---|
| `khazad/app/` | Arguments, menu, first questions, running a mode, and `--check`. Tests: `test_starting_modes.py`, `test_engine.py`, `test_command_line.py`, `test_wizard.py`, `test_self_check.py` |
| `khazad/lab/` | Voice Lab, the settings and test pages in the browser |
| `khazad/settings/` | `config.ini`, the user folder, and taking over files of version 3 |
| `khazad/assets/` | Shipped files: database, voices, templates and the game plugin. The program never changes them |
| `Linux/`, `Windows/` | The files that players start. What they share is in `_shared.sh`, `_prepare.bat` and `_start.bat` |
| `installer/` | One list of install steps for all systems. See `installer/README.md` |
| `tests/` | How the tests work is in `tests/README.md` |
| `eval/`, `experiments/` | A script that measures how well real screenshots are read, and those screenshots |
| `docs/2.0/` | Why things are as they are: decisions, faults that were found, and what still needs a test in the game |

The steps never import `khazad/app/` or `khazad/lab/`. A test guards that. The words we use are in `GLOSSARY.md`.

## Test one step

```bash
uv run --with pytest pytest tests/test_reader.py                      # one file
uv run python eval/run_eval.py                                        # retail screenshots: is the right quest found?
uv run python eval/run_eval.py --shots experiments/eoa_screenshots --mode echoes
uv run python main.py --voice-lab                                     # Screenshot Tester: your own screenshot, step by step
uv run python main.py --mode static --device cpu                      # the real program: press the read key on any text
```

The tests never touch your own settings in `~/.khazad-voice-tts`. The other commands do use them, so your own calibration can
change what the evaluation finds. For a clean result, put `HOME=$(mktemp -d)` in front of it.

The Echoes screenshots have no expected titles yet, so there the evaluation shows what it found, without right or wrong.

## Rules that are easy to break

- **Shortcuts and old installers count on some names.** Keep `main.py` in the root with its arguments, the names of the files in
  `Linux/` and `Windows/`, and `[project].dependencies` in `pyproject.toml`.
- **Never add a folder `data` or `templates` in the root.** The installer of version 3 skips the first, and deletes what is in the
  second.
- **The user's files belong in the user folder.** Write them with `khazad/settings/files.py`, so that a crash does not break them.
- **Importing a module makes no files or folders.**
- **A new version of a package:** change `pyproject.toml`, then run `python installer/versions.py --lock`.
- **A new folder that only developers need:** add it to `.gitattributes`, so that players do not download it.

## What cannot be tested automatically

The live game, Windows windows and `.bat` files, and speech on a graphics card. `docs/2.0/NOT-VERIFIED.md` has the steps to try
them by hand.
