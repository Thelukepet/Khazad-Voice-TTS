# Khazad Voice TTS — full-project review

## Scope and review method

- Reviewed `main` at `72752f4239d3ce92f51ca69afa344a360cf983ee` (the requested `72752f4`). The checkout was clean at the start of the review.
- Inspected all Python files under `src/`, `main.py`, the Windows and Linux launchers/installers, `installer/`, tests, the LOTRO plugin, evaluation/happy-flow scripts, and the relevant data/configuration.
- This was a whole-project review, not a diff review. There is no repository coding-standards file or GLOSSARY. The code-review smell baseline was used only as judgement guidance, not as a list of hard violations.
- The GitHub issue cache at `/root/.hermes/cache/scratch/khazad-github-open-issues.json` was inaccessible (`EACCES`). Issues #47 and #48 below therefore use the summaries supplied in the review instructions, not the full issue text.
- No narrator, Windows installer, GPU service, Basalt service, or Defender scan was run. No commit, push, or GitHub comment was made.

## Executive summary

The application has a sensible high-level pipeline—launch/configuration, screen capture and triggers, OCR/database matching, voice selection, TTS generation, and playback—but several verified defects can prevent it from narrating complete or reliable output.

The highest-priority findings are:

1. **Quest matching returns only one database segment**, so a multi-part quest can be only partially narrated (`src/db_sqlite.py:920-973`, `src/engine.py:224-258`).
2. **TTS failures can either hang playback forever or silently discard all audio** (`src/engine.py:557-638`, `src/tts/omnivoice.py:163-194`).
3. **Kokoro voice memory is written to the OmniVoice file**, because save calls omit the backend (`src/engine.py:69,321,377,417`, `src/utils.py:404-419`).
4. **Installers can report success after required dependency installation failed**, making missing `kokoro`/`omnivoice` modules plausible (`installer/setup.py:1116-1150,1257-1263`; `Windows/install.bat:90-108`; `Linux/install.sh:116-128`).
5. **The wheel and its `khazad` entry point are incomplete**: a built wheel omits `main.py` and all top-level resources, and `import main` fails (`pyproject.toml:82-95`).

The test suite is green (**151 passed**), but it reports only **34% combined statement/branch coverage**, and important paths are untested or tested through duplicated logic. The application-flow companion is [`application-flow.html`](application-flow.html).

## Architecture and module map

| Area | Files and responsibilities |
|---|---|
| Process entry and modes | `main.py` parses CLI options and dispatches retail, Echoes, static, calibration, Voice Lab, and plugin installation. `src/engine_startup.py` owns mode-specific listeners and capture loops. |
| Installation and release | `installer/setup.py` is the Tkinter Windows bootstrapper; `installer/build_installer.py` creates a PyInstaller one-file EXE. `Windows/install.bat`, `Windows/configure.bat`, and `Linux/install.sh`, `Linux/configure.sh` are manual installers. `.github/workflows/build.yml` tests and builds/releases the EXE. |
| Configuration and domain models | `src/config/ConfigManager.py` owns the INI file, project/data paths, device and Tesseract settings. `src/models/` contains NPC, quest, line, source-type, and voice-selection dataclasses. |
| Capture and calibration | `src/utils.py` captures screens, loads templates/layouts, extracts retail/Echoes regions, and tails `Script.log`. `src/auto_calibrate.py` performs screenshot calibration; `src/calibrate_static.py` performs fixed-ROI calibration. `plugins/Dt192/getNPCName/Main.lua` writes the target NPC name to the LOTRO script log. |
| OCR and quest database | `src/ocr.py` preprocesses images and runs Tesseract/NLTK. `src/db_sqlite.py` loads NPC CSV/manual corrections and the SQLite quest database, resolves titles/NPCs, and fuzzy-matches quest text. `data/npc_data.db` is a checked-in database; `data/npc_data.csv`, `data/npc_manual.csv`, and `data/layout_echoes.json` are related data. |
| TTS and voices | `src/tts/__init__.py` selects Kokoro or OmniVoice. `src/tts/kokoro.py` is the CPU backend; `src/tts/omnivoice.py` is the GPU/voice-cloning backend. `src/tts/voice_library.py` scans `data/reference_audio/` and resolves audio/transcript pairs. |
| Playback and memory | `src/engine.py` builds `QuestText`, resolves and caches NPC voices, produces audio chunks, and consumes the queue. `src/audio.py` normalizes and plays audio through `sounddevice`; F12 calls `NarratorEngine.stop()`. |
| Voice Lab | `src/voice_lab/ui.py` is the Gradio UI. `screenshot_tester.py`, `guided_setup.py`, `engine_interface.py`, `library.py`, and `config_manager.py` provide screenshot tests, previews, Whisper/OmniVoice helpers, voice management, and settings persistence. |
| Tests and evaluation | `tests/` contains unit tests and synthetic calibration tests. `eval/run_eval.py` and `experiments/happy_flow.py` provide screenshot-based evaluation, but require real images, Tesseract, and a populated database. |

### Data observed during review

Read-only SQLite inspection of `data/npc_data.db` found **6,373 NPC rows, 14,974 quest rows, and 106,011 quest-text segments**. The reference-audio tree contains 402 files, including WAV/FLAC audio and transcript text. These are data facts, not evidence that a live TTS model generated audio.

## Findings, ranked by severity

### F1 — High: quest database matching drops all but one segment

**Evidence:** `NPCDatabaseSQLite.match_quest_text()` scores every segment against the entire OCR body and returns only `segments[best_idx]` (`src/db_sqlite.py:920-973`). `NarratorEngine.process_retail()` then replaces the complete OCR body with that single `db_match["text"]` (`src/engine.py:224-258`). The existing `_build_quest_from_db()` can build multiple lines, but it is not used by this path and refers to a nonexistent `get_quest_text()` interface (`src/engine.py:475-507`).

**Verified reproduction:** using a temporary copy of the real database for quest **“The Bird and Baby”**, the database had four segments totaling 1,560 characters. Matching the concatenated text returned only the **bestower** segment: 954 characters at 75.9% score. The description, objective, and dialog segments were omitted.

**Impact:** pristine-text replacement can silently narrate only part of the visible quest, and whole-body scores can fall below the 0.5 threshold when several segments are present.

**Fix:** implement a multi-segment matcher that identifies all supported segments and their OCR coverage, returns them in display order, and preserves `text_type`/`is_dialogue` metadata. Build `QuestText` from that ordered list rather than replacing the body with one segment. Add a real multi-segment regression test and a test for partial OCR coverage.

### F2 — High: TTS exceptions deadlock playback; empty results are silent success

**Evidence:** the producer in `src/engine.py:557-601` has no `try/except/finally`. If `generate()` raises, it never executes the `None` sentinel at line 599, while the consumer waits indefinitely at lines 606-614. OmniVoice converts invalid voice IDs and generation exceptions into empty arrays (`src/tts/omnivoice.py:163-194`); the consumer then simply skips `len(audio) == 0` (`src/engine.py:627-634`). `process_retail()` still returns `True` after `_start_streaming()` (`src/engine.py:255-258`), so the retail caller can record a trigger as played despite no sound.

**Verified reproductions:**
- A fake OmniVoice backend returning `[]` resulted in **zero `play_audio` calls** and a normal “Playback ended” log.
- A fake Kokoro backend raising `RuntimeError` left `_start_streaming()` blocked after 0.5 seconds; it exited only after the test explicitly set `stop_event`.

**Impact:** a generation error can stall a retail watcher or manual capture loop, while an OmniVoice error can produce no audible output without a user-visible failure.

**Fix:** wrap the producer in `try/except/finally`, always emit a terminal sentinel, and report per-line errors to the caller. Treat empty waveforms as failures with a visible log/status rather than silently skipping them. Return a structured playback result (including whether any audio was played) from `_start_streaming()` and make `process_retail()` return that result. Add exception, empty-array, and cancellation tests with bounded thread joins.

### F3 — High: backend-specific NPC memory is read and written to different files

**Evidence:** initialization loads `load_npc_memory(self.mode, self.backend_id)` (`src/engine.py:69`), but all saves call `save_npc_memory(self.memory, self.mode)` without the backend (`src/engine.py:321,377,417`). The save function defaults to `"omnivoice"` (`src/utils.py:404-419`).

**Verified reproduction:** a Kokoro engine resolved one NPC and created only `npc_memory_retail_omnivoice.json`; `npc_memory_retail_kokoro.json` was absent.

**Impact:** Kokoro assignments are not persisted under their own backend and can overwrite/clobber OmniVoice assignments. This undermines the intended backend isolation and can produce inconsistent voice selection after switching engines.

**Fix:** pass `self.backend_id` to every save, including stale-voice pruning and ID refreshes. Add an engine-level test that asserts the exact filename and verifies that Kokoro and OmniVoice memories remain isolated across instances.

### F4 — High: required dependency failures are ignored by all installer paths

**Evidence:** the Windows bootstrapper calls `_run_cmd(..., check=False)` for OmniVoice, the complete `pyproject.toml` dependency set, NLTK, and Voice Lab packages (`installer/setup.py:1090,1116-1148,1207-1214,1500-1514`), then logs success and calls `_install_finished(True)` (`installer/setup.py:1257-1263`). Updates repeat the same pattern (`installer/setup.py:1312-1345`). The manual installers merely warn and continue after `pip install .` fails (`Windows/install.bat:90-108`, `Linux/install.sh:116-128`).

**Impact:** a broken or partial environment can be presented as “Installation Complete,” followed by `ModuleNotFoundError` at runtime. This is a confirmed installer defect and a plausible explanation for issue #47, but the affected user's actual environment was not available for confirmation.

**Fix:** make required dependencies fail the installation. Only optional tools should use non-fatal checks. Before reporting success, run an import/launcher smoke test in the created environment (for example, import `main`, `kokoro`, and `omnivoice` as applicable) and verify that required data files exist. Apply the same checks to updates and both manual installers.

### F5 — High security: mutable downloads are executed without integrity verification or a release-signing step

**Evidence:** the installer downloads `uv` from a `releases/latest` URL and source from the mutable `main.zip` URL (`installer/setup.py:32-43`). `_download()` performs no hash or signature check (`installer/setup.py:997-1012`); the downloaded `uv.exe` is subsequently executed (`installer/setup.py:1405-1435`), and the source is extracted and installed (`installer/setup.py:1439-1453`). The release workflow builds and uploads the PyInstaller EXE without an Authenticode/signing step (`.github/workflows/build.yml:44-57`; `installer/build_installer.py:121-167`).

**Impact:** a changed upstream archive or compromised download channel would directly become executable installation content. This is a supply-chain weakness, **not evidence that the current source is malicious**.

**Fix:** pin the source to an immutable commit/tag and pin `uv` to a reviewed version. Verify SHA-256 hashes or signatures before extraction/execution, publish the expected hashes with the release, and sign the EXE with Authenticode. Add a reproducible build and artifact-verification step.

### F6 — Medium-high: the script-log watcher busy-spins and misses rotated logs

**Evidence:** once `Script.log` exists, `watch_npc_file()` loops without a sleep when its size is unchanged (`src/utils.py:629-646`). It only sleeps when the file is absent. It also tracks only `last_size`; if the file is truncated/recreated smaller, new content is ignored until it grows beyond the old size. Both retail and static modes start this watcher (`src/engine_startup.py:163-168,256-261`).

**Impact:** an idle static-mode watcher can consume a full CPU core, and log rotation can stop NPC triggers indefinitely. The busy-loop and size logic are confirmed by control-flow inspection; CPU usage was not measured in a live run.

**Fix:** poll with a short sleep, track file identity/mtime as well as size, and reset the offset when the file shrinks or is replaced. Add tests for an unchanged file, append, truncate, delete/recreate, and callback failure.

### F7 — Medium-high: calibration and updates mix embedded resources with user data

**Evidence:** `ConfigManager` defines embedded resources under `base_dir` and generated data under `USER_DATA_DIR` (`src/config/ConfigManager.py:23-30,120-131`), but auto-calibration writes `user_*.png`/`echoes_*.png` into `TEMPLATES_DIR` (`src/auto_calibrate.py:139-147,317-343,489-502`), and the loader reads user templates from that same install directory (`src/utils.py:27,442-495`). The Windows updater preserves all of `data` but not `templates` (`installer/setup.py:1480-1491`). Separately, the database is populated only when its tables are empty (`src/db_sqlite.py:368-395`).

**Impact:** calibration can fail on a read-only installation, can be shared incorrectly between users, and is deleted by an update. Conversely, updated NPC CSV/database/reference-audio resources are preserved indefinitely, while database changes never refresh a nonempty database. `_save_template()` also ignores `cv2.imwrite()`'s Boolean result, so a failed image write can still be reported as saved calibration.

**Fix:** keep immutable embedded resources separate from per-user templates and layouts under `USER_DATA_DIR`; check every write. During updates, preserve only user-generated files and update embedded data deliberately. Version the database and rebuild/migrate it when source data changes.

### F8 — Medium: the built wheel and `khazad` command are not usable as packaged

**Evidence:** `pyproject.toml:82-95` declares `khazad = "main:main"` but discovers only `src*`; it does not include `main.py` as a module or the top-level `data/`, `templates/`, and `plugins/` resources. `ConfigManager` searches for a project `pyproject.toml` and otherwise falls back to a directory that does not contain those resources (`src/config/ConfigManager.py:60-69`).

**Verified reproduction:** a wheel built from `git archive HEAD` in `/tmp` contained `src/` but not `main.py`, `data/npc_data.db`, `data/reference_audio/`, `templates/`, or `plugins/`. Importing `main` from the installed wheel failed with `ModuleNotFoundError: No module named 'main'`.

**Impact:** the advertised console script fails, and even a repaired entry point would lack required runtime resources. The source-tree launchers used by the current installers do not exercise this packaging path.

**Fix:** either explicitly support only source-tree installation and remove the console script, or package `main.py` and resources correctly using package data/resource APIs. Add a clean-wheel install and `khazad --help` smoke test in CI.

### F9 — Medium: static calibration offers trigger keys that the runtime ignores

**Evidence:** `src/calibrate_static.py:164-204` asks for a keyboard/mouse trigger and saves `quest_trigger_key`, but `EngineStartup.start_static()` hard-codes `mouse.Button.middle` (`src/engine_startup.py:234-242`). No runtime consumer of `quest_trigger_key` was found. The calibration instructions also say to start Retail mode (`src/calibrate_static.py:202-204`), whereas the manual loop is in `start_static()`.

**Impact:** choosing `f8` or another advertised key gives a false success message but does not configure that key. Retail/static instructions can lead users to the wrong trigger path.

**Fix:** implement a single trigger abstraction that honors the saved keyboard/mouse setting in both relevant modes, or remove the option and document middle-click only. Correct the mode instructions and test the actual `EngineStartup` listener rather than duplicated test logic.

### F10 — Medium: Voice Lab screenshot testing uses a different title candidate from the engine

**Evidence:** `src/voice_lab/screenshot_tester.py:164-180` first resolves the best candidate, but then calls `match_quest_text()` with the **first** OCR candidate. The engine instead resolves candidates and passes the canonical title to the matcher (`src/engine.py:207-226`).

**Verified reproduction:** with candidates `["Wrong Title", "Right Title"]`, a fake database resolved “Right Title” but received “Wrong Title” for body matching and returned `BODY NOT MATCHED`.

**Impact:** the diagnostic UI can report a failure or different narrated text from the one the narrator would use.

**Fix:** share one title-resolution/body-match interface between the engine, screenshot tester, and evaluation harness. Pass the canonical title or quest ID consistently and add multi-candidate tests.

### F11 — Medium: Voice Lab relies on undeclared dependencies and working-directory-relative paths

**Evidence:** `src/voice_lab/library.py:17` uses `Path("data/reference_audio")`, and `save_voice()` writes beneath that relative path (`src/voice_lab/library.py:194-204`), unlike the absolute paths in `ConfigManager`. `src/voice_lab/engine_interface.py:15-30` imports `whisper`, but `pyproject.toml:33-61` does not declare `openai-whisper`; the launchers install it ad hoc (`Windows/configure.bat:48-59`, `Linux/configure.sh:77-90`). The Windows bootstrapper also ignores failure of that package installation (`installer/setup.py:1135-1148`).

**Impact:** launching `main.py --voice-lab` from another working directory can show an empty voice library or write voices in the wrong location. A normal package install without the launcher workaround can fail auto-transcription. FFmpeg is also made a prerequisite for the whole configuration UI even though it is only needed for some audio workflows.

**Fix:** resolve embedded voices through `ConfigManager`/resource paths and store user-added voices in a user-data directory. Declare a `voice-lab` extra (or core dependency) for Whisper/Gradio and fail with a clear message when it is absent. Make FFmpeg checks feature-specific.

### F12 — Medium: the Linux installer can bypass the venv and ignores required failures

**Evidence:** `--python-bin` can supply an absolute interpreter (`Linux/install.sh:42-50`). After `source venv/bin/activate`, the script still invokes that saved `$PYTHON_CMD` for pip and NLTK (`Linux/install.sh:75-81,128`), so an absolute path bypasses the activated venv. A bare `python3`/`python3.12` command name will normally resolve through the activated PATH; this is a conditional, not universal, interpreter bug. The script also continues after `pip install .` fails (`Linux/install.sh:116-128`). The generated desktop entries reference `installer/logo.ico` (`Linux/install.sh:130-160`), but the repository has `installer/logo.jpg` and a root `logo.ico`, not that icon path.

**Impact:** with an absolute `--python-bin`, setuptools/NLTK can be installed into the system interpreter rather than the application venv. A failed main installation can still end in a success message, and desktop icons are broken.

**Fix:** consistently use the activated `python -m pip` (or explicitly resolve the venv interpreter), fail on required installation errors, create the applications directory, and use an existing icon path. Add a Linux installer smoke test with both a bare command name and an absolute `--python-bin` in a disposable environment.

### F13 — Medium data-integrity risk: reference-audio transcript fallback is ambiguous

**Evidence:** `load_voice_library()` uses a sidecar transcript first, but otherwise indexes a bulk transcript and, if the index is unavailable, silently uses `fallback_lines[0]` (`src/tts/voice_library.py:63-88`). In this checkout, every category's bulk FLAC transcript contains one line while categories contain from 1 to 10 FLAC files; all FLAC files lack sidecars. Many WAV files also rely on the same fallback when sidecars are absent.

**Impact:** the code does not establish a one-to-one audio/transcript mapping for those files. Incorrect reference text can cause poor cloning or generation failure. **This is a risk requiring audio/transcript validation, not a confirmed cause of issue #47**; no transcription or audio playback was performed.

**Fix:** replace the first-line fallback with an explicit manifest or required sidecar for every audio file. Reject ambiguous entries with a useful diagnostic, and validate reference transcripts against the actual audio in a controlled evaluation set.

### F14 — Low: UI and documentation drift can mislead configuration

- Guided Setup saves the other settings from the `defaults` snapshot captured when the UI was created (`src/voice_lab/ui.py:145-154`), so saving volume/speed can overwrite changes made in another tab. **Fix:** read current settings immediately before saving or save only the edited fields.
- The UI limits diffusion steps to 16 (`src/voice_lab/ui.py:235-242,383-389`), while the README tells users to raise them to 32 (`README.md:145-148`). **Fix:** align the slider and documentation.
- `src/models/README.md:75-83` describes quote detection as future work even though `NarratorEngine._tag_quoted_lines()` exists (`src/engine.py:428-464`). **Fix:** update the model documentation and distinguish the unused `text_splitter.py` helper from the active engine path.

## Assessment of GitHub issue #47

**Supplied summary:** CPU Kokoro reports `No module named 'kokoro'`; OmniVoice emits no sound.

### Confirmed by source inspection and safe reproductions

- `pyproject.toml:47-48` declares both `kokoro>=0.3.4` and `omnivoice==0.1.4`; a complete, correctly targeted dependency installation should provide those imports. The review virtual environment does not contain either backend, but that environment is not the reporter's installation and is not evidence about the issue.
- All installer paths can ignore required dependency failures and still report success (F4). This is a concrete way to obtain a missing-module installation.
- The CPU factory imports Kokoro directly (`src/tts/__init__.py:38-42`). The GPU factory catches any OmniVoice initialization exception and then tries Kokoro (`src/tts/__init__.py:26-37`), so a GPU initialization failure can be followed by a Kokoro import failure if that fallback is also missing.
- OmniVoice returns an empty waveform for invalid voice IDs and generation exceptions (`src/tts/omnivoice.py:163-194`), and the engine silently skips empty audio (F2). The empty-audio reproduction confirmed zero playback calls.
- The voice-memory backend bug (F3) can mix assignments across engines, although the engine contains reroll logic; it is not proven to be the reporter's cause.

### Hypotheses not confirmed by this review

- The exact `No module named 'kokoro'` message is most consistent with an incomplete dependency installation or use of the wrong Python environment. The installer defect makes this plausible, but no reporter log, installer log, or virtual-environment inspection was available.
- OmniVoice silence could arise from empty generation, an invalid/stale voice ID, missing reference audio/transcript, model download/network failure, or fallback to another backend. The source contains paths for each, but no live model run was performed.
- The ambiguous reference-transcript fallback (F13) is a specific hypothesis to investigate, not a confirmed audio mismatch.

**Recommended diagnostics:** inspect the installer log and run the installed venv's Python with `import kokoro`, `import omnivoice`, and `import main`; launch once with explicit `--device cpu` and once with `--device gpu`; capture the TTS factory and `Generation failed`/`Invalid voice_id` logs; verify the selected voice ID exists in `load_voice_library()`; and validate reference transcripts. Do not infer the reporter's cause without those artifacts.

## Assessment of GitHub issue #48

**Supplied summary:** Windows Defender reports `Trojan:Win32/Bearfoos.B!ml` for `Khazad-Voice-Setup.exe` 3.1.0.

### Confirmed static facts

- The EXE is built as a PyInstaller **one-file, windowed** bootstrapper (`installer/build_installer.py:121-167`).
- At runtime it downloads and executes `uv`, downloads mutable source from GitHub `main`, installs Python/packages, writes to `C:\Khazad-Voice-TTS`, attempts FFmpeg installation, and creates shortcuts (`installer/setup.py:32-43,997-1012,1030-1263,1405-1453,1556-1624`).
- The CI workflow builds and uploads the EXE but has no signing or antivirus-verification step (`.github/workflows/build.yml:44-57`).
- No `Khazad-Voice-Setup.exe` was present in this checkout, and the issue cache was inaccessible. Therefore the actual 3.1.0 artifact, its hash, signature, and Defender evidence were not examined.

### Assessment

A Defender detection name is not, by itself, proof of malicious source behavior or proof that the artifact is safe. The dynamic downloader, one-file packaging, package installation, and filesystem/shortcut changes are plausible reasons for heuristic scrutiny, but **that causal explanation is a hypothesis only**. This review did not find a hard-coded GITEA token; the token is conditionally sent only when a URL contains the hard-coded private address (`installer/setup.py:1002-1008`). That observation is not a substitute for a malware analysis.

**Recommended next steps:** obtain the exact EXE and Defender detection log, record its SHA-256 and Authenticode status, reproduce only in an isolated Windows VM, and submit the artifact through the appropriate Microsoft/VirusTotal channels. Rebuild with pinned verified inputs and Authenticode signing before redistributing. Do not run the installer on the review machine.

## Test and validation performed

| Check | Result |
|---|---|
| Python AST parsing | **47 Python files parsed successfully** (`main.py`, `src/`, `tests/`, `installer/`, eval/experiment scripts). |
| Linux shell syntax | `bash -n Linux/*.sh` passed. Windows `.bat` files were inspected but not executed. |
| Unit tests | **151 passed** with the project virtual environment and an isolated temporary `HOME`. |
| Coverage run | **151 passed; 34% combined statement/branch coverage** reported by `pytest-cov`. |
| Wheel smoke test | Wheel built in `/tmp`; missing `main.py` and resources confirmed; `import main` failed as described in F8. |
| Targeted safe reproductions | Confirmed single-segment DB truncation, wrong-backend memory filename, empty-audio skip, producer-exception blockage, and Voice Lab candidate mismatch. |
| Data inspection | SQLite counts and reference-audio/transcript inventory inspected read-only or on temporary copies. |

### Important validation gaps

- `src/engine_startup.py`, `src/calibrate_static.py`, all `src/voice_lab/` modules, and `src/tts/kokoro.py` are at or near **0% coverage** in the coverage run. `src/audio.py` is 24%, `src/db_sqlite.py` 37%, and `src/engine.py` 40%.
- `tests/test_engine.py:157-180` names `test_start_streaming_basic` but never calls `_start_streaming()`; it only asserts that objects exist.
- `tests/test_manual_npc_tracking.py:11-45` explicitly replicates the manual-mode logic instead of exercising `EngineStartup`, so it cannot catch listener/config drift such as F9.
- `tests/test_voice_memory.py` mocks `save_npc_memory` and does not assert its backend argument; `tests/test_utils.py:57-93` tests the utility with an explicit backend, not the engine's omission (F3).
- There are no installer execution tests, clean-wheel entry-point tests, real Kokoro/OmniVoice integration tests, watcher rotation tests, multi-segment quest tests, or Voice Lab screenshot/candidate tests.
- No live screen capture, Tesseract OCR, audio playback, GPU inference, Windows Defender scan, or actual Windows installer/update was run. Runtime claims about those paths remain unverified.

## Prioritized fix list

### P0 — correctness and security

1. Fix multi-segment quest matching (F1) and add a real quest regression test.
2. Make TTS producer/consumer failure handling bounded and visible; never report played when no audio was produced (F2).
3. Pass the backend through every NPC-memory save and test engine-level persistence (F3).
4. Make required installer/dependency failures fatal and add import/launcher smoke tests (F4, F12).
5. Pin and verify installer inputs and sign the release EXE (F5).

### P1 — reliability and installation

6. Fix the watcher polling/rotation behavior (F6).
7. Separate user calibration data from embedded resources; repair update preservation and database refreshes (F7).
8. Repair or remove the broken wheel/console entry point and package resources (F8).
9. Honor or remove static trigger-key options and test the real listeners (F9).
10. Unify engine, Voice Lab, and evaluation title matching (F10).

### P2 — testability and data quality

11. Declare Voice Lab dependencies, use absolute resource paths, and make FFmpeg optional per feature (F11).
12. Replace ambiguous transcript fallback with an explicit validated manifest (F13).
13. Correct UI/documentation drift and add installer, watcher, streaming, and clean-package CI coverage (F14 and gaps above).

## Application flow

The source-derived, offline flow diagram is in [`docs/review/application-flow.html`](application-flow.html). It is a static review aid, not a recording of a successful narrator run.
