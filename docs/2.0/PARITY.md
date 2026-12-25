# Is every feature still there?

The final 2.0 against every row of [feature-inventory.md](feature-inventory.md), checked on 2026-12-23.

**Result:** no feature is lost. Every row works here, or could not be tried here and is listed as such.

How it was checked:

- **Ran**: the real program, in a new installation made by `Linux/install.sh`. Kokoro was real. Keys and speakers do not exist
  on this machine, so those were replaced.
- **Test**: an automated test drives it. All 874 tests pass in one run.
- **You**: needs Windows, a graphics card or the game. The number is the step in [NOT-VERIFIED.md](NOT-VERIFIED.md).

## Entry points

| ID | What | Checked | You |
|---|---|---|---|
| E1 | `main.py`: wizard first, menu later | Ran, both. Choices 1 to 9 are the same, 10 is new | |
| E2, E3 | `--mode`, `--device` | Ran, all modes. With `--device gpu` and no model, Kokoro took over with a message | 11 |
| E4 | `--voice-mix` | Ran to the start, the two voices by test | |
| E5 | `--calibrate static` | Ran up to the screenshot, box and key by test | 7, 13 |
| E6 | `--voice-lab` | Ran in a real browser, all tabs | |
| E7 | `--install-retail-plugin` | Ran, the plugin was in the game folder | 34, 37 |
| E8 | `--setup` | Ran | |
| E9, E10 | `Windows/*.bat` | Only read by tests | 60 to 62, 66 |
| E11 | `Linux/*.sh`, all of them | Ran | 69 |
| E12 | `Khazad-Voice-Setup.exe` | The steps behind the windows ran on Linux | 58, 63, 64 |
| E13 | `khazad` command | Ran. It did not work in 3.1 | |
| E14 | `--check` | Ran, speaks 3.9 seconds | 53 to 55 |

## Game modes

| ID | What | Checked | You |
|---|---|---|---|
| M1 | Triggers in the three modes | Test, with real files and imitated keys | 34, 40 |
| M2, M3 | Finding the window, also moved or resized | Test, on 38 real screenshots | 30, 31 |
| M4 | NPC name | Test, nameplates from real screenshots | 46 |
| M5, M6 | Title and text | Ran the evaluation: 24 of 24 titles, 23 of 24 texts, as in 3.1 | 23 to 26 |
| M7 | Waiting for a late window | Test | 41 |
| M8, M9 | Same NPC skipped, stop key | Test | 6, 44 |

## Text and voices

| ID | What | Checked | You |
|---|---|---|---|
| V1, V2 | Quest and NPC database | Ran and test | |
| V3, V4 | Your name in the text, OCR cleanup | Test, on all database texts | 27 |
| V5 | Kokoro voices | Ran | |
| V6 | OmniVoice voices | Choice of voice by test, never the real model | 11, 45, 48 |
| V7 | Kokoro takes over from OmniVoice | Ran | 49 |
| V8 | NPC keeps its voice | Ran, updates from 3.0.1 and 3.1.0 | 15 |
| V9 | Narrator voice you choose | Test | 19 |
| V10 | Volume, speed, steps, chunk size | Test | |
| V11 | Speech starts while the rest is made | Test | |

## Voice Lab

| ID | What | Checked | You |
|---|---|---|---|
| L1 | Guided Setup | Ran in a browser in ticket #6, saving by test | |
| L2 | Configuration | Ran in a browser | |
| L3 | OmniVoice tester | Loading and playing recordings ran in a browser. Making speech did not | 59 |
| L4 | Save an own voice | Ran in a browser | 19 |
| L5, L6 | Screenshot Tester, calibration | Ran in a browser in ticket #6, calibration by test | 30 |

## Your files

| What | Checked |
|---|---|
| `config.ini` | Every setting that 3.1 used has the same name and the same standard value. One is replaced: `quest_window_mode`, because now the mode decides. `quest_trigger_key` becomes `static_read_key` |
| Calibration, own voices, corrections | Ran: real 3.0.1 and 3.1.0 installs, updated with their own update code. All arrive, and the old folder is unchanged |
| Voice memory | Ran: 8 of 8 NPCs keep their voice from 3.0.1, and 7 of 8 from 3.1.0. The other one is Elrond, who goes from the narrator to an elf voice on purpose |
| Downloaded voice models | The same folder, so no new download |

## Changed on purpose

None of these removes a feature:

- Retail no longer reads the static box after a static calibration. Start Static mode for that.
- After the stop key there is no silent pause of 2 seconds any more.
- With CPU voices, animals and monsters are read by the narrator.
- Voice Lab refuses an own voice without a transcript, because OmniVoice cannot use it.
