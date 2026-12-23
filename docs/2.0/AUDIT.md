# Code audit (baseline)

What is wrong today, how it was checked, and what the earlier review in `docs/review/` got right or wrong.

- **Ran**: reproduced here by running the real code.
- **Read**: follows from the code, not run.

Line numbers are for `f7072a5`. Since ticket #2 most faults have a test that fails until they are fixed: see
`tests/test_known_faults.py`.

## A. Users cannot start, or hear nothing

| ID | Problem | Checked | Issue |
|---|---|---|---|
| A1 | **Kokoro closes the program on a one-click install.** The installer makes the environment with `uv`, which has no `pip`. On first start Kokoro's text library asks `pip` for a language model, fails, and calls `SystemExit(1)`. `except Exception` in `engine_startup.py:45` does not catch that, so there is no message. Fixed in ticket #13: Khazad says how to repair it. The installers get the model in ticket #15 | Ran, on Linux with the same `uv` steps | #44, #47 likely |
| A2 | **A fresh install picks untested versions.** `uv.lock` is ignored by all three installers. Today that gives torch 2.16, where Kokoro stops with `torch.jit has no attribute 'script'`. With the locked torch 2.12 plus the language model it speaks: 11 s to start, 2.5 s to make 3 s of audio. Kokoro speaks with torch 2.16 since ticket #13. Fixed versions since ticket #15 | Ran | #47, #40, #42 |
| A3 | `nltk` 3.10.1 contains the import block from issue #42. Versions 3.9.4, 3.10.0, 3.10.2 and 3.10.3 do not have that file, and 3.10.4 imports fine. Same cause as A2: nothing was pinned. Fixed in ticket #15 with 3.9.4 | Ran | #42 |
| A4 | Installers say "complete" after required packages failed (`installer/setup.py:1124`, `Windows/install.bat:91`, `Linux/install.sh:119`). Fixed in ticket #16 | Read | #47 |
| A5 | If speech generation raises an error, the program waits forever (`engine.py:557-611`). Fixed in ticket #13 | Ran | #47 |
| A6 | OmniVoice turns errors into empty audio, and the engine skips it silently and counts it as played (`omnivoice.py:192`, `engine.py:627`). Fixed in ticket #13 | Ran for the engine, read for OmniVoice | #47 |
| A7 | `Windows/configure.bat` calls bare `pip`, which `uv` environments lack. Its `&` in `title` runs `LAB` as a command. Its FFmpeg "y" answer never works, because `!install_choice!` needs delayed expansion. Fixed in ticket #16 | Read | #42 |
| A8 | If the screen grab fails in Echoes, two values are returned where three are expected, and the program stops (`utils.py:1155`). Fixed in ticket #6 | Ran for the return value | |
| A9 | Reading stops when the NLTK sentence data is missing. The app downloads `punkt`, but NLTK needs `punkt_tab`. Only the installers fetch that one. Fixed in ticket #8 | Ran, in an empty home folder | |

## B. Wrong or missing speech

| ID | Problem | Checked | Issue |
|---|---|---|---|
| B1 | **736 quests can never be found.** 571 titles are shared by 1,307 quests, and only the last one with each title is kept (`db_sqlite.py:412`). "Book 5, Chapter 1: Separate Ways" exists 7 times. Fixed in ticket #7 | Ran (database counts) | #41 likely |
| B2 | **Echoes reads retail text.** Only 4 of 14 screenshots match the database, and one of those, at 52%, speaks a different passage than the one on screen. The 50% limit is too low for Echoes. Fixed in ticket #7 | Ran | #41 |
| B3 | Echoes OCR starts with junk such as `1h ia,` in 10 of 14 screenshots, and can end with objective text such as `Follow Otur`. Both are spoken. Fixed in ticket #8 | Ran | #15 |
| B4 | `<rgb=#FFFF00>` is spoken for 227 text parts. The cleanup pattern misses markup that spans lines. Seen on the screenshot "Difficulty 1: Adventurous". Fixed in ticket #8 | Ran | |
| B5 | OCR cleanup breaks good text: `'Tis` becomes `'Iis`, `'let` becomes `Iet`, `1 piece of Ore` becomes `I piece of Orc`. Fixed in ticket #8 | Ran | #21 |
| B6 | 55 text parts contain `${PLAYER:she[f]\|he}` style choices that are never resolved. Fixed in ticket #8 | Ran (counts) | |
| B7 | **35% of NPCs (2,216 of 6,373) get the narrator voice on GPU**, because races like `Men`, `Race of Man`, `Beorning` have no voice folder (`omnivoice.py:92`). Kokoro does map most of them. Fixed in ticket #12: 121 are left, on purpose | Ran (counts), not on a GPU | #23 |
| B8 | Kokoro voices are saved in the OmniVoice file (`engine.py:321,377,417`). They are forgotten at the next start, and they overwrite the OmniVoice voices. Fixed in ticket #4 | Ran | #5 |
| B9 | One quest window is matched to one text part. **Earlier review overstated this:** all 23 matched retail screenshots showed one part, and only notes such as "This is a repeatable quest" were dropped | Ran | |
| B10 | An unknown NPC is stored as Narrator for good, so later database fixes never reach it. Fixed in ticket #4 | Ran | |
| B11 | **The narrator voice is not used when there is no NPC name.** The stand-in names are looked up as if they were NPCs, and the closest name wins: `[MANUAL]` (static mode) becomes Maendal, a Gondorian man, and `Unknown` (Echoes, nameplate not read) becomes Lunwen, a woman. Found in ticket #2, fixed in ticket #12 | Ran | |
| B12 | The Echoes nameplate "Dori" is read as "Dor", which becomes Dior, a man instead of a dwarf. In 2 of the 12 screenshots with a visible nameplate. Found in ticket #2, fixed in ticket #12 | Ran | |
| B13 | The marks for the player's name, race and class were compared as letters, because they were removed after the text was made lowercase (`${PLAYER}` against `${player}`). Good matches scored lower: 86% instead of 99% on one screenshot. Found and fixed in ticket #7 | Ran | |
| B14 | **A speaker that the database does not have gets the voice of the most similar name.** 1,073 names in the quest texts, with 8,227 texts: "Aragorn" became Agorin, an elf woman. Ticket #12 corrects 10 well-known names and two task boards; the rest is left. See `decisions-for-luke.md` | Ran | |

## C. Detection and triggers

| ID | Problem | Checked | Issue |
|---|---|---|---|
| C1 | **Ultrawide is not found**: 0 of 8 at 3440x1440. The scale comes from screen width, so templates grow 1.34 times while the game UI does not. README promises ultrawide. Fixed in ticket #9 | Ran, padded screenshots | #46, #1 |
| C2 | 4K without UI scaling: 0 of 8. 4K with the UI scaled up: 6 of 8. 1080p with the UI scaled down: 5 of 8. Fixed in ticket #9 | Ran, synthetic | #46, #1, #15 |
| C3 | `--mode static` does not switch to the fixed box, and after static calibration `start_lotro` keeps using it. README says starting `start_lotro` switches back. Fixed in ticket #11 | Ran for retail after calibration, read for `--mode static` | #46 |
| C4 | The trigger key you choose in static calibration is saved and never used. Fixed in ticket #11 | Ran | #46 |
| C5 | The `Script.log` watcher uses 100% of a CPU core while idle (`utils.py:629`). It also slows down reading: on the 4-core test machine one Tesseract read took 0.7 to 10.7 s instead of 0.2 s. With `OMP_THREAD_LIMIT=1` it stayed 0.2 s. Fixed in ticket #10 | Ran | #43 possible |
| C6 | If `Script.log` is cleared or replaced by a shorter file, new NPCs are missed. Fixed in ticket #10 | Ran | #7 possible |
| C7 | Every line in `Script.log` counts as an NPC, and the plugin logs again when a target is lost, using the old name. Fixed in ticket #10 | Read | #12, #6 |
| C8 | A quest window that opens later than 3 s after the click, or a follow-up quest, never triggers. The late window is fixed in ticket #11, a follow-up needs the read key | Ran for the late window, read for the follow-up | #31, #1 |
| C9 | Echoes ignores the sensitivity slider (fixed 0.7). Fixed in ticket #9 | Ran | |

## D. User data at risk

| ID | Problem | Checked |
|---|---|---|
| D1 | The installer's Update deletes calibration templates, because they are in the install folder (`setup.py:1481-1488`). Fixed in ticket #5 | Ran |
| D2 | Update keeps the whole `data/` folder, so users never get new voices or database fixes. Fixed in ticket #5 | Ran |
| D3 | `config.ini` stores absolute install paths. Reinstalling elsewhere keeps pointing at the old folder. Fixed in ticket #5 | Ran |
| D4 | Files are written in place. A crash while saving leaves a broken file, and a broken voice memory is silently treated as empty. Fixed in ticket #4 | Ran |
| D5 | **Running the tests writes in the developer's real `~/.khazad-voice-tts/`**: both layout files, `config.ini` and voice memory | Ran. Fixed in ticket #2 |
| D6 | Guided Setup saves the values from when the page opened, undoing changes made in the other tab. Fixed in ticket #4 | Ran |

## E. Structure

| ID | Problem |
|---|---|
| E1 | `src/utils.py` (1,166 lines) holds nine subjects: screen, templates, logging, paths, voice memory, layouts, log watcher, both extractors, capture. Fixed in ticket #3 |
| E2 | `installer/setup.py` (1,707 lines) mixes windows and install steps, so no step can be tested. Fixed in ticket #16 |
| E3 | The path from screenshot to text exists four times: retail and Echoes in `engine.py`, `voice_lab/screenshot_tester.py`, `eval/run_eval.py`. They already differ: the tester passes the first title reading, the engine the best one. Fixed in ticket #6 |
| E4 | Importing `src.utils` creates folders and writes `config.ini`. Fixed in ticket #3 |
| E5 | `EngineStartup.__init__` never returns, so it cannot be tested. The three modes repeat the listener code. Fixed in ticket #11 |
| E6 | Unused: `text_splitter.py`, `_build_quest_from_db`, `NPC` model, `load_coords`, `save_coords`, `run_name_ocr`, `run_title_ocr`, `get_random_npcs`, `soundcard`, and the config keys in the inventory. Removed in ticket #3, and the package `soundcard` in ticket #15 |
| E7 | `templates/` is in `.gitignore` although its files are tracked, so a new template is silently left out. Fixed in ticket #5 |
| E8 | Four near-identical launchers per platform; the Linux desktop files point to a missing `installer/logo.ico`. The icon is fixed in ticket #16, the launchers in ticket #17 |
| E9 | The installer contains a private LAN address and Gitea token code (no token value). Removed in ticket #16 |
| E10 | The zip that installers download contains 237 MB of test screenshots. Fixed in ticket #17 |

## Earlier review: what changed after checking

| Earlier claim | Verdict |
|---|---|
| One matched segment means most of the quest is not read (rated High) | Overstated, see B9. Low for retail |
| Kokoro memory goes to the wrong file | Confirmed |
| Errors hang playback, empty audio is silent | Confirmed |
| Installers ignore failures | Confirmed by reading. The stronger cause, A1 and A2, was missed |
| Wheel lacks `main.py` and resources | Confirmed by building it |
| Watcher spins and misses rotated logs | Confirmed, measured at 100% |
| Transcript fallback may attach the wrong text | Possible: 51 of 217 audio files have no transcript of their own. Not checked by listening |
| Defender detection | Still open; the `.exe` was not examined |

## Measurements to compare against later

| Measure | Baseline |
|---|---|
| Tests | 151 passed, 35% line coverage |
| Retail titles | 24 of 24 correct |
| Retail bodies matched | 23 of 24 |
| Echoes windows found | 14 of 14 |
| Echoes bodies matched | 4 of 14, at least 1 wrong |
| Screenshot to text, one CPU core | about 0.8 to 2.0 s, of which finding the window 0.3 s |
