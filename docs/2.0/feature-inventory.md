# Feature inventory (baseline, before any 2.0 code change)

Everything a user can see, start, configure or lose. The 2.0 version must keep each row, or migrate it automatically.
Step D checks the final product against this list. Baseline: branch `main` at `f7072a5`, 151 tests, 35% line coverage.

"Protected" says whether a test would fail if the behaviour broke: **yes**, **partly**, or **no**.

## 1. Entry points

| ID | Entry point | What the user gets | Protected |
|---|---|---|---|
| E1 | `python main.py` (no arguments) | First run: setup wizard, then the narrator starts. Later: menu with 9 choices. Since #14 choice 10 is E14 | wizard partly, menu no |
| E2 | `--mode retail\|static\|echoes` | Starts that mode directly, never the wizard | no |
| E3 | `--device cpu\|gpu` | Skips the audio engine question. Without it the user is asked at every start | no |
| E4 | `--voice-mix` | Two voices: NPC for quoted text, narrator for the rest (experimental) | partly |
| E5 | `--calibrate static` | 10 second countdown, screenshot, draw one box, choose a read key. Since #11 that key works | no |
| E6 | `--voice-lab` | Opens the Gradio configuration suite in the browser | no |
| E7 | `--install-retail-plugin` | Copies `khazad/assets/plugins/Dt192` to `~/Documents/The Lord of the Rings Online/plugins`. Since #10 to the folder with `Script.log`, and only its own two files. An older plugin is also updated at the start of Retail and Static | no |
| E8 | `--setup` | Runs the wizard again | yes |
| E9 | `Windows/start_lotro.bat`, `start_eoa.bat`, `start_static.bat` | Asks normal or voice mix, then E2. Since #17 they share `_start.bat`, and also show the exit code after an error | partly, `test_launchers.py` reads them |
| E10 | `Windows/configure.bat`, `calibrate_static.bat`, `install.bat` | Voice Lab, static calibration, manual install. Since #16 also `check.bat`, and `install.bat` makes the desktop shortcuts too | no |
| E11 | `Linux/*.sh`, same six names | Same as E9 and E10. `install.sh` also takes `--python-bin` and writes three `.desktop` files. Since #16 also `check.sh`. Since #17 they share `_shared.sh`, and the window of a mode stays open after an error | yes, `test_launchers.py` |
| E12 | `Khazad-Voice-Setup.exe` | Install, update or reinstall wizard; GPU detection; launch buttons; four desktop shortcuts. Since #16 it runs the same steps as the scripts, checks at the end, and an update keeps the earlier graphics choice | no |
| E13 | `khazad` console command | Declared in `pyproject.toml`; the built wheel has no `main.py`, so it does not work outside a source tree. Since #16 the installers link it to the install folder, and it works | no |
| E14 | `--check`, with `--device` and `--no-sound` | New in #14. Tests every part, speaks one sentence, and returns 0 when all required parts work | yes |

**Outside contracts.** Desktop shortcuts already on users' machines run `venv\Scripts\python.exe main.py --mode ...` from
the install folder. The released 3.x installer downloads GitHub `main` when a user presses Update, reads
`[project].dependencies` from `pyproject.toml`, and keeps the user's old `data/` and `venv/`. So `main.py` in the root, its
flags, and that dependency list are contracts, and new code must start with an old `data/` folder.

## 2. Game modes

| ID | Feature | Retail | Echoes of Angmar | Static | Protected |
|---|---|---|---|---|---|
| M1 | Trigger | New line in `Script.log` (plugin). Since #10 only marked lines, once one was seen. Since #11 also a read key, or only that | Middle click. Since #11 a read key you choose | Middle click. Since #11 a read key you choose | yes |
| M2 | Finding the window | 5 templates, multi-scale fallback, corner fallback. Since #9 at any interface size | 4 templates. Since #9 at any interface size, with the sensitivity setting | Fixed box from `config.ini`. Since #11 only here, whatever `quest_window_mode` says | partly |
| M3 | Window may move or resize | yes | yes | no | partly |
| M4 | NPC name | From `Script.log`. With the read key at most 60 s old | OCR of a fixed nameplate box | From `Script.log`, at most 60 s old | partly |
| M5 | Quest title | OCR, 4 colour passes | OCR, 1 pass, then body as fallback | none | partly |
| M6 | Quest text | OCR, replaced by database text when it matches at 60% or more (50% in 3.x) | same, at 85% or more | OCR only, no title so no database | partly |
| M7 | Retries while the window opens | 3 captures (0.5, 1.0, 1.5 s). Since #11 ten in 10 s, until a newer click or a key | none | none | yes |
| M8 | Same NPC within 2 s is skipped | yes | no | no | yes |
| M9 | F12 stops speech, 2 s pause before a new start. Since #11 you can choose the key, and only the same NPC waits 2 s | yes | yes | yes | yes |

## 3. Text and voices

| ID | Feature | Protected |
|---|---|---|
| V1 | Offline quest database: 14,974 quests, 106,011 text parts | partly |
| V2 | NPC lookup: `npc_manual.csv`, exact, fuzzy with surname guard; 6,373 NPCs | partly |
| V3 | `${PLAYER}`, `${RACE}`, `${CLASS}`: read from screen, else wizard answers, else a generic word. Since ticket #8 also words that depend on gender or race, such as brother or sister | yes |
| V4 | OCR cleanup of known misreads, cut at `REWARDS`. Since ticket #8 Echoes also leaves out the icon in front and the objective below | yes |
| V5 | Kokoro (CPU) voices by race and gender | no |
| V6 | OmniVoice (GPU) voice cloning, 217 reference samples in 9 categories | no |
| V7 | GPU failure falls back to Kokoro | no |
| V8 | An NPC keeps its voice between sessions; survives added or removed voice files | yes, except the file name used |
| V9 | Configurable narrator voice | yes |
| V10 | Volume per engine, shared speed, diffusion steps, chunk size | no |
| V11 | Speech starts while later sentences are still being generated | no |

## 4. Voice Lab

| ID | Feature | Protected |
|---|---|---|
| L1 | Guided Setup: test a retail screenshot, hear the voice, save volume and speed | no |
| L2 | Configuration: volumes, speed, steps, chunk size, narrator voice, Tesseract path, detection threshold | saving only |
| L3 | OmniVoice tester: library sample or upload, Whisper transcript, preview | no |
| L4 | Save a custom voice (WAV, at most 20 s, transcript beside it) | yes |
| L5 | Screenshot Tester for retail and Echoes. Since ticket #6 it shows the text that is spoken also when the database has no match | yes, `test_reader.py` |
| L6 | Calibrate from a screenshot, retail and Echoes | yes |

## 5. Files that belong to the user

| Where | File | Written by | Note for 2.0 |
|---|---|---|---|
| `~/.khazad-voice-tts/` | `config.ini` | every start, wizard, Voice Lab, static calibration | Stores **absolute paths** to `data/`, `templates/` and voices. Moving folders breaks existing users unless migrated. Since ticket #5 only paths that the user chose are in it |
| `~/.khazad-voice-tts/nltk_data/` | sentence data | first reading, only when it is missing | Since ticket #8. Can be deleted, it is downloaded again |
| `~/.khazad-voice-tts/` | `layout_retail.json`, `layout_echoes.json` | calibration | Keep format, including `npc_box` |
| `~/.khazad-voice-tts/` | `npc_memory_<mode>_<engine>.json` | narrator | Up to 3.x Kokoro voices were saved in the `omnivoice` file. Since ticket #4 they are moved at the first start |
| `~/.khazad-voice-tts/` | `npc_memory_<mode>.json`, `npc_memory_<mode>_lux.json` | old versions | Migration exists, keep it |
| `~/.khazad-voice-tts/models/` | Hugging Face and Torch downloads | first start | Do not make users download again |
| install folder | `templates/user_*.png`, `templates/echoes_*.png` | calibration | Since ticket #5 in `~/.khazad-voice-tts/templates/`, copied at the first start |
| install folder | `data/reference_audio/<category>/*.wav` and `.txt` | Voice Lab | Since ticket #5 in `~/.khazad-voice-tts/voices/`, copied at the first start |
| install folder | `data/npc_manual.csv` | edited by hand | Since ticket #5 in `~/.khazad-voice-tts/npc_manual.csv`, copied at the first start |

### `config.ini` keys

Since ticket #3 the keys in the last column are no longer written. They stay in the file of a user who has them. Since
ticket #11 the first start copies the key in `quest_trigger_key` to `static_read_key`.

| Section | Keys in use | Written but read by nothing |
|---|---|---|
| Paths | `ref_audio_dir`, `templates_dir`, `npc_data_path`, `quests_xml_path`, `quest_labels_xml_path` | `data_dir` (since ticket #3), `user_data_dir`, `screenshots_dir` |
| Detection | `base_resolution_x`, `template_threshold` | `static_template_threshold`, and since #9 `base_resolution_y` |
| TextBoxOffsets | | all five |
| DefaultRetailMode | `plugin_script_log_path`, four `layout_*` offsets | |
| DefaultRetailOffsets | four `body_*` values (used for **Echoes**, despite the name) | |
| TTSSettings | volumes, `tts_speed`, `tts_wave_steps`, `sample_rate`, `quest_window_*`, `npc_name_max_age`, `omnivoice_chunk_size`, `narrator_voice_file` | `quest_trigger_mode`, `quest_trigger_key`, and since #11 `quest_window_mode` |
| Keys (since ticket #11) | `automatic_reading`, `retail_read_key`, `echoes_read_key`, `static_read_key`, `stop_key` | |
| PlayerIdentity | name, race, class, and since ticket #8 an optional gender | |
| OCRSettings, LogSettings | `tesseract_cmd`, `log_level`, `debug_template_scores` | |
| Wizard, System | `game_mode` (only as "wizard was done"), `device`, since #11 the last voice engine, which the question suggests | |

## 6. Platform differences

| Topic | Windows | Linux |
|---|---|---|
| `Script.log` | Real Documents folder from the registry | `~/Documents/...` only; Wine or Proton paths need a manual edit |
| Plugin install (E7) | Always `~/Documents`, ignores the registry. Since #10 beside `Script.log` | same |
| Tesseract | Three known folders | `tesseract` on the PATH |
| Installer | `.exe` or `.bat` | `.sh` |
| OmniVoice version | pinned `0.1.4` | `install.sh` takes the newest first. Since #15 also `0.1.4` |

## 7. Tests to add before changing behaviour

**Update, ticket #2:** done, except Voice Lab's pages. The rest of this document describes the baseline. The tests are
explained in `tests/README.md`; line coverage went from 35% to 77%.

No test covers: the argument parser and menu, `EngineStartup` (all three modes), the producer and player loop, Kokoro
voice choice, the voice library loader, Voice Lab settings and voice saving, static calibration, `ConfigManager`
persistence, and the installer's update step. `tests/test_manual_npc_tracking.py` tests a copy of the logic, not the
program. Every ticket that touches one of these first adds a characterization test.
