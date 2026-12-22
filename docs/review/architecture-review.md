# Khazad Voice TTS — architecture flow and review

**Reviewed revision:** `72752f4239d3ce92f51ca69afa344a360cf983ee` (`main`), clean remote checkout.
**Scope:** read-only review of the narrator, configuration, OCR/Detection, SQLite quest/NPC data, TTS adapters, Voice Lab, calibration, models, launchers, installer entry points, plugin, and tests. No narrator, game capture, audio playback, or remote application code was run.

## Executive summary

Khazad is a desktop Python application with three capture modes feeding one orchestration module, `NarratorEngine`. The intended pipeline is:

```text
launcher / CLI / wizard
  -> EngineStartup: DB + TTS backend + NarratorEngine + global listeners
  -> mode-specific trigger and screen capture
  -> OCR title/body(/nameplate)
  -> SQLite NPC and quest lookup, with raw-OCR fallback
  -> persistent NPC voice selection
  -> QuestText lines -> optional voice mixing
  -> producer thread generates audio -> queue -> playback thread
  -> sounddevice output; F12 stops playback
```

The module seams are mostly sensible: `TTSBackend` is an adapter interface, `NPCDatabaseSQLite` owns persisted reference data, `ConfigManager` owns user configuration, and `NarratorEngine` coordinates recognition and playback. The largest correctness risks are not missing abstractions but **contract drift between those modules**: voice memory is saved to the wrong backend file, static-mode trigger configuration is not honored, database text is reduced to one segment and then reclassified by quotes, and several failure paths report or return success when no audio was produced.

## 1. Entry points and application startup

### Launchers and CLI

- Both platform launcher families ask whether to use normal mode or experimental voice mix, then invoke `python main.py --mode ... [--voice-mix]`:
  - `Windows/start_lotro.bat:21-29`, `Windows/start_eoa.bat:22-30`, `Windows/start_static.bat:22-30`
  - `Linux/start_lotro.sh:34-40`, `Linux/start_eoa.sh:34-40`, `Linux/start_static.sh:34-40`
- `Windows/configure.bat:48-59` and `Linux/configure.sh:77-91` activate the environment and launch `main.py --voice-lab`.
- `pyproject.toml:82-83` also exposes the `khazad = "main:main"` console script.
- `main.py:87-123` defines `--mode`, `--device`, `--calibrate`, `--voice-lab`, `--voice-mix`, plugin installation, and `--setup`.
- With no explicit command, `main.py:183-217` may run the first-run wizard and then presents the interactive menu at `main.py:144-180`.
- Explicit `--mode`, `--voice-lab`, `--calibrate`, and plugin-install commands bypass the first-run wizard (`main.py:189-200`). Every actual narrator start passes through `_start_engine`, which ensures player identity before constructing `EngineStartup` (`main.py:63-75`).

### First-run wizard

`src/wizard.py` is a console setup flow, not the Voice Lab:

1. Detect GPU and ask CPU/GPU (`src/wizard.py:48-76`).
2. Ask retail versus Echoes (`src/wizard.py:79-88`).
3. Ask and persist player name/race/class (`src/wizard.py:130-191`).
4. Optionally calibrate from a screenshot file (`src/wizard.py:211-253`).
5. Persist the selected game mode and launch `EngineStartup` directly (`src/wizard.py:256-286`).

The wizard runs on first use or `--setup` (`src/wizard.py:289-303`). Its stored `game_mode` is only a “configured” flag; it does **not** select the mode on later launches. The launcher/CLI still chooses the mode explicitly.

### `EngineStartup` construction

`src/engine_startup.py:31-60` performs eager, synchronous initialization:

- reads NPC-name freshness and plugin log path (`:36-40`);
- constructs `NPCDatabaseSQLite` and the selected TTS backend (`:42-48`);
- constructs `NarratorEngine` (`:50`);
- starts the global F12 keyboard listener (`:51`, `:62-77`);
- dispatches to retail, static, or Echoes mode (`:53-60`).

Database/TTS initialization failure is caught and terminates the process (`:42-48`). Model loading therefore blocks startup; there is no asynchronous readiness state.

## 2. Mode-specific data and control flow

### Retail: automatic NPC-log trigger

1. The LOTRO plugin handles `TargetChanged`, obtains the target name, and writes it with `Turbine.Engine.ScriptLog` (`plugins/Dt192/getNPCName/Main.lua:5-12`). The plugin manifest is `plugins/Dt192/getNPCName.plugin:1-11`.
2. `EngineStartup.start_retail` starts `watch_npc_file` in a daemon thread (`src/engine_startup.py:163-168`).
3. `watch_npc_file` waits for the log, remembers its initial size, and treats **every nonempty appended line as an NPC name** (`src/utils.py:605-647`). It does not parse a log record or filter unrelated Script.log lines.
4. The callback suppresses a repeated name for two seconds, captures the full screen up to three times with increasing delays, and calls `NarratorEngine.process_retail` (`src/engine_startup.py:105-161`).
5. Only a truthy `process_retail` result stamps the NPC as played (`:140-150`). The main loop then sleeps forever until Ctrl-C (`:170-174`).

The plugin supplies a target name, but the Python watcher assumes the log contains only names. Any other appended Script.log output becomes a capture trigger and a voice-lookup key.

### Echoes: middle-click capture

1. A global mouse listener sets `capture_trigger` on middle-button press (`src/engine_startup.py:190-195`).
2. The main loop clears the event, waits 250 ms, and calls `capture_screen_areas("echoes")` (`:197-206`).
3. `capture_screen_areas` grabs the screen and calls `extract_echoes_areas` (`src/utils.py:1136-1164`).
4. `extract_echoes_areas` template-matches four anchors, crops body/title, and uses the calibrated fixed NPC box (`src/utils.py:1030-1130`).
5. If body and name images exist, `NarratorEngine.process_capture` runs (`src/engine_startup.py:208-213`).

The NPC name box is fixed screen coordinates, not dynamically located during capture. The README also notes this constraint (`README.md:218-224`). An unset calibration box produces a black placeholder image (`src/utils.py:1105-1115`), after which OCR still runs rather than cleanly skipping name lookup.

### Static: middle-click plus NPC tracking

1. A global middle-button listener sets `retail_capture_trigger` (`src/engine_startup.py:240-246`).
2. A separate log watcher only tracks the latest NPC name and timestamp (`:248-261`); it does not trigger capture.
3. On click, the loop captures using `mode_prefix="retail"` (`:264-273`). Because `capture_screen_areas("retail")` always returns the full screenshot (`src/utils.py:1160-1161`), `process_retail` calls `extract_quest_areas`.
4. `extract_quest_areas` switches to fixed-box extraction only when global config `TTSSettings.quest_window_mode == "static"` (`src/utils.py:966-1003`). Otherwise it performs retail template detection (`:1005-1024`).
5. The tracked NPC is used only if fresh; otherwise the sentinel `[MANUAL]` is passed (`src/engine_startup.py:274-290`).

Thus `--mode static` selects the **trigger/controller**, while the INI `quest_window_mode` independently selects **crop geometry**. Starting the static launcher does not itself force static cropping.

## 3. Screen capture and calibration modules

### `src/utils.py`

This is the largest utility module and owns several distinct responsibilities:

- screen resolution/DPI and scale calculation (`:47-122`);
- template loading/scaling and OpenCV matching (`:125-226`, `:652-713`);
- logging (`:229-255`);
- legacy/layout/memory paths and JSON persistence (`:261-419`);
- calibrated template and layout loading (`:425-599`);
- Script.log tailing (`:605-647`);
- retail title/body extraction (`:731-1024`);
- Echoes body/name/title extraction (`:1030-1130`);
- screen capture entry point (`:1136-1166`).

Retail auto-detection matches start/end leaves, body corner, intersection, and icon. If leaf geometry is implausible or weak, it can derive title geometry from the body corner (`src/utils.py:782-833`). Body dimensions come from corner/intersection/icon positions and calibrated offsets (`:854-926`).

Echoes detection requires all four anchor scores to meet a hard-coded `0.7` threshold (`src/utils.py:1069-1082`), independently of the configurable `Detection.template_threshold` used by retail (`:742-743`). This makes calibration and runtime sensitivity inconsistent across modes.

### `src/auto_calibrate.py`

Voice Lab/wizard screenshot calibration:

- bootstraps from shipped default templates rather than existing user templates (`:58-74`, `:150-167`);
- retails: finds and validates five anchors, crops `user_*.png`, and writes `layout_retail.json` (`:185-351`);
- Echoes: finds four anchors, crops `echoes_*.png`, detects or preserves the NPC box, and writes `layout_echoes.json` (`:433-585`);
- dispatches only `retail` and `echoes` (`:588-607`).

`src/calibrate_static.py` is the separate manual static-body calibrator. It captures after a countdown, asks the user to draw a body ROI, and writes fixed coordinates plus trigger settings (`src/calibrate_static.py:122-200`, especially `:107-119`).

## 4. OCR and text normalization

### `src/ocr.py`

- Lazy one-time setup sets the Tesseract executable and downloads NLTK `punkt` (`:20-28`). It does not download `punkt_tab`, although current NLTK sentence tokenization may require it; installers download both (`Linux/install.sh:125-128`, `Windows/install.bat:99-102`).
- Body preprocessing is grayscale -> 2x cubic resize -> fixed binary threshold (`:31-46`).
- Title/name preprocessing isolates an RGB channel, 3x upscales, blurs, thresholds, and inverts (`:55-102`).
- `run_ocr` uses PSM 6, merges lines, truncates at the first `REWARDS`, strips leading artifacts, sentence-tokenizes, and applies cleanup (`:174-201`).
- Retail title OCR runs four channel/threshold passes and returns unique candidates (`:214-249`).
- Echoes nameplate OCR finds a dark plate, thresholds bright text, pads the image, and uses a letters-only whitelist (`:264-317`).

The cleanup replacements are heuristic and deliberately word-bounded for some errors (`:126-171`). They can still alter legitimate text—for example standalone `1` becomes `I`, and whole-word `Ore` becomes `Orc`—so raw-OCR fallback narration is not guaranteed faithful.

## 5. SQLite NPC and quest database

### Initialization and persisted schema

`NPCDatabaseSQLite.__init__` (`src/db_sqlite.py:348-454`):

- opens/creates a SQLite DB derived from the configured CSV path (`:353-354`, `:456-479`);
- creates `npcs`, `quests`, and `quest_text` tables if absent (`:481-525`);
- imports NPC CSV only when the NPC table is empty (`:368-372`, `:529-565`);
- loads `npc_manual.csv` overrides (`:378-381`, `:567-597`);
- imports quest XML only when the quest table is empty and both XML files exist (`:383-395`);
- loads quest titles and text segments into in-memory dictionaries (`:397-448`).

The reviewed checkout contains a populated `data/npc_data.db` (6,373 NPCs, 14,974 quests, 106,011 text segments when opened read-only), while the XML source files named in config are not tracked/present. Consequently, a fresh checkout can use the bundled DB, but rebuilding quest data requires externally supplied XML at `ConfigManager`’s configured paths (`src/config/ConfigManager.py:121-128`).

The SQLite connection uses `check_same_thread=False` (`src/db_sqlite.py:476-479`), but there is no connection lock or explicit transaction boundary around all reads/writes. Current quest/NPC reads are mostly after initialization, so this is primarily a future concurrency risk rather than a demonstrated live failure.

### NPC lookup

`lookup` priority is (`src/db_sqlite.py:599-675`):

1. exact manual override (`:618-622`);
2. exact lowercase SQL match (`:624-632`);
3. fuzzy candidates with surname-token guard and blended scores (`:634-673`);
4. unknown result (`:675`).

The fuzzy path can still assign a wrong race/gender to a similar OCR name; the surname guard reduces but does not eliminate that risk.

### Quest title/body matching

- Title resolution tries exact, normalized, then RapidFuzz matching (`src/db_sqlite.py:817-855`).
- Multiple title OCR candidates are ranked by fuzzy score (`:857-887`).
- `match_quest_text` resolves the title, compares the **entire OCR body** against each stored segment using `fuzz.ratio`, and accepts the best segment only at score >= 0.5 (`:889-945`).
- On a match it returns only that segment’s `text`, `npc_name`, `text_type`, `is_dialogue`, player name, and score (`:947-974`).

This is a significant behavior constraint: a quest window containing description + bestower dialogue + objectives is narrated as **one best-matching database segment**, not the full visible quest. Other visible segments are discarded. The database match also calls `_resolve_quest_id` again rather than reusing the already resolved quest from `resolve_quest_id_best` (`src/engine.py:207-226`).

### Player identity variables

- Stored XML text preserves `${PLAYER}`, `${PLAYER_NAME}`, `${RACE}`, and `${CLASS}` while removing counter variables and RGB markup (`src/db_sqlite.py:21-59`, `:306-325`).
- At match time, `_extract_var_values` aligns OCR tokens to DB anchors (`:126-275`).
- `_replace_player_vars` chooses OCR extraction, then configured identity, then generic fallback (`:278-303`).

The replacement regex recognizes only exact closed tokens such as `${PLAYER}` (`:48-49`). It does not handle parameterized forms such as `${PLAYER:lady[f]|fellow}` or `${RACE:...}`. Read-only inspection of the bundled DB found 42 segments containing `${PLAYER:...` and 14 containing `${RACE:...`; `_clean_xml_text` leaves those forms untouched. Such text can therefore be spoken with raw game markup rather than resolved identity values.

## 6. Core orchestration: `NarratorEngine`

### Retail and Echoes recognition paths

`process_retail` (`src/engine.py:183-258`):

1. extract title/body from full screenshot (`:198-202`);
2. OCR title candidates and resolve quest (`:204-211`);
3. OCR body (`:213-218`);
4. optionally replace body with one DB segment (`:224-235`);
5. sentence-tokenize final text into `QuestText` (`:237-253`);
6. resolve voice and start streaming (`:255-258`).

`process_capture` (`src/engine.py:101-181`) performs Echoes nameplate OCR, body OCR, a single title hint, DB match, `QuestText` construction, voice resolution, and streaming. Its title fallback tries the title crop and then the whole body with PSM 7 (`:122-145`), duplicating logic also present in Voice Lab screenshot testing.

Both paths return/inconsistently signal failure:

- `process_retail` returns `False` only when body extraction fails (`:199-202`);
- empty body OCR returns `None` (`:213-216`);
- successful call to `_start_streaming` returns `True` regardless of whether audio generation produced samples (`:255-258`).

`process_capture` returns `None` on all paths.

### Voice selection and memory

`NarratorEngine.__init__` loads memory using the actual backend ID and prunes stale OmniVoice assignments (`src/engine.py:62-74`, `:293-321`). `_resolve_voice` then (`:323-426`):

1. uses lowercase NPC name as cache key;
2. reuses a remembered voice, refreshing OmniVoice IDs by source filename where possible;
3. looks up DB gender/race for new NPCs;
4. chooses backend voice or narrator default;
5. writes the entry to memory.

OmniVoice memory entries store `voice_file` so index shifts can be resolved (`:406-415`). Kokoro uses static voice IDs and random race/gender pools (`src/tts/kokoro.py:34-66`, `:84-102`).

### Streaming and playback

`_start_streaming` (`src/engine.py:509-638`):

- suppresses new playback for two seconds after stop (`:524-527`);
- clears the shared stop event (`:529-530`);
- optionally tags quoted lines and picks a narrator voice (`:534-555`);
- starts a daemon producer thread (`:557-601`);
- consumes the queue in the calling thread and plays audio (`:603-638`).

OmniVoice batches up to `omnivoice_chunk_size` lines and groups consecutive lines with the same voice (`:560-586`). Kokoro generates one line at a time (`:587-597`). A `None` queue item marks producer completion (`:599`).

`stop()` sets the event, stops sounddevice, clears the queue under its mutex, and sets suppression (`src/engine.py:79-99`). `play_audio` normalizes RMS, applies volume, plays non-blockingly, and polls the stop event (`src/audio.py:37-91`).

There is no generation cancellation inside either TTS adapter: the producer checks `stop_event` only **after** `tts.generate` returns (`src/engine.py:580-584`, `:592-596`). F12 can stop current audio, but an in-flight model generation cannot be interrupted.

## 7. TTS modules and adapters

### Interface and factory

`TTSBackend` defines the caller contract: `pick_voice`, `pick_narrator_voice`, `pick_default_voice`, and `generate` (`src/tts/base.py:10-82`). Implementations also need `backend_id` and `samplerate`, although those are not declared on the abstract interface.

`get_tts_backend` maps `gpu` to OmniVoice and everything else to Kokoro (`src/tts/__init__.py:12-42`). OmniVoice initialization failure falls back to Kokoro (`:26-37`), so a user-requested GPU run can silently continue on CPU.

### Kokoro adapter

`src/tts/kokoro.py` loads `KPipeline` on CPU (`:68-82`), maps race/gender to static voices (`:84-102`), and generates/concatenates chunks (`:126-139`). Generation exceptions are not caught here; they propagate into the producer thread.

### OmniVoice adapter

`src/tts/omnivoice.py`:

- loads model and voice library at construction and warms up (`:29-76`);
- chooses random category samples (`:81-98`);
- selects a stable configured narrator by filename (`:100-161`);
- resolves `category|index` voice IDs and generates audio (`:163-194`).

Invalid voice IDs and generation errors return an empty array rather than raising (`:163-194`). The engine then queues and logs that item, but playback skips it because `len(audio) == 0` (`src/engine.py:616-634`). The overall operation can still be reported as played.

### Voice library

`src/tts/voice_library.py:23-103` scans category directories, loads `.flac` then `.wav`, prefers same-stem sidecar transcripts, and falls back to bulk transcript lines by sorted file index. Missing transcript lines reuse `fallback_lines[0]` (`:82-88`), which can attach unrelated reference text to an audio sample.

IDs are list positions within each format/category accumulation (`:90-101`). Adding/removing/renaming files changes indices; the engine’s `voice_file` memory mechanism is intended to compensate for this.

### Text splitter

`src/tts/text_splitter.py:19-94` can split quoted dialogue from narration, but no production module imports it. The only imports are its own tests. Actual voice mixing instead uses `NarratorEngine._tag_quoted_lines` (`src/engine.py:428-464`), a line-state machine based only on leading/trailing single quotes.

## 8. Models

- `QuestTextLine` and `QuestText` are dataclasses carrying text, source, confidence, quote state, NPC/title metadata (`src/models/quest.py:11-49`, `:52-140`).
- `VoiceSelection` is the output of voice resolution (`src/models/voice.py:8-39`).
- `NPC` is a data model with unknown/voice helpers (`src/models/npc.py:10-54`), but the live engine uses DB tuples/dictionaries rather than this class.

`TextSourceType.HYBRID` exists but the current retail/Echoes paths only produce `OCR` or `OFFLINE_DB` (`src/engine.py:147-177`, `:219-253`).

## 9. Configuration and persisted state

`ConfigManager` is a process-wide singleton (`src/config/ConfigManager.py:10-20`). On construction it:

- locates project root by finding `pyproject.toml` (`:60-69`);
- creates `~/.khazad-voice-tts` (`:33-43`);
- reads `config.ini`, inserts missing defaults, and rewrites the file (`:49-58`, `:110-204`).

Important defaults include detection scale/threshold, retail and Echoes offsets, TTS rate/volume/speed/chunking, static box, NPC name max age, narrator file, player identity, OCR command, and logging (`:118-197`).

Runtime files are split between:

- embedded project data/templates/reference audio;
- user data under `~/.khazad-voice-tts`: INI, layouts, NPC memory, screenshots, and model caches (`src/config/ConfigManager.py:21-34`).

`main.py:14-15` sets Hugging Face and Torch cache locations only when `main.py` is imported as the entry module. Other entry paths that construct backends without importing `main` do not necessarily receive those environment settings.

## 10. Voice Lab

`main.py:29-34` builds and launches a Gradio UI. `src/voice_lab/ui.py` provides four tabs:

1. **Guided Setup** (`:57-180`): uploaded retail screenshot -> recognition result -> backend voice preview -> save volume/speed.
2. **System Configuration** (`:182-290`): volume, shared speed, diffusion steps, chunk size, narrator file, Tesseract path, detection threshold.
3. **OmniVoice Tester & Custom Voice Adder** (`:292-550`): existing/uploaded reference audio, Whisper transcription, preview, and save to library.
4. **Screenshot Tester** (`:552-665`): retail/Echoes recognition plus screenshot calibration.

Supporting module responsibilities:

- `config_manager.py`: read/write INI-backed settings (`:10-113`);
- `engine_interface.py`: lazy Whisper and a **separate** OmniVoice model instance for previews (`:15-55`, `:58-143`);
- `guided_setup.py`: separate cached DB/backends and a preview voice-resolution implementation (`:15-36`, `:49-99`);
- `screenshot_tester.py`: recognition-only screenshot pipeline and DB match reporting (`:19-25`, `:28-197`);
- `library.py`: reference-audio cache, trimming, and saving new WAV/sidecar transcripts (`:47-68`, `:127-226`).

Voice Lab previews do not use `NarratorEngine`; they reimplement parts of recognition and voice selection. In particular, `guided_setup.resolve_voice` calls `pick_voice` even when DB lookup fails, rather than using `pick_default_voice` (`src/voice_lab/guided_setup.py:61-65`). This can produce a different voice from the live engine for unknown NPCs.

The Guided Setup tab is hard-coded to retail (`src/voice_lab/ui.py:107-118`), despite its device selector. The general Screenshot Tester supports both modes (`:568-572`, `:582-592`).

Voice saving writes into the relative path `data/reference_audio` (`src/voice_lab/library.py:16-18`, `:163-226`), whereas the runtime backend reads the absolute configured `Paths.ref_audio_dir` (`src/tts/omnivoice.py:44-49`). These coincide only when the process working directory is the project root. Launchers do change to project root, but other invocation styles can write somewhere the narrator does not read.

## 11. Likely correctness risks

Severity reflects likelihood and user-visible impact, based on static control-flow review plus read-only DB/probe checks.

### High

1. **Kokoro voice assignments are persisted to the OmniVoice memory file.**
   `NarratorEngine` loads with `self.backend_id` (`src/engine.py:67-70`), but every save calls `save_npc_memory(self.memory, self.mode)` without the backend (`:321`, `:377`, `:417`). The utility default is `backend="omnivoice"` (`src/utils.py:404-419`). A Kokoro run therefore writes `npc_memory_<mode>_omnivoice.json`, not `npc_memory_<mode>_kokoro.json`. A scratch probe confirmed that resolving a Kokoro NPC created only the OmniVoice file. Consequences include cross-backend memory contamination, lost Kokoro persistence, and possible stale-ID reassignment. Existing voice-memory tests mock saving and do not assert the destination backend (`tests/test_voice_memory.py:38-113`); utility tests pass the backend explicitly (`tests/test_utils.py:57-76`).

2. **Static launcher does not guarantee static crop geometry, and saved trigger key is ignored.**
   Static capture calls `process_retail`, which always calls `extract_quest_areas` (`src/engine.py:198-200`). That function chooses fixed coordinates only from INI `quest_window_mode` (`src/utils.py:966-1003`). Static calibration writes that setting (`src/calibrate_static.py:107-119`), but nothing in `EngineStartup.start_static` enforces it. Additionally, calibration accepts/stores `quest_trigger_key` (`src/calibrate_static.py:164-192`), while both Echoes and static listeners are hard-coded to middle mouse (`src/engine_startup.py:190-195`, `:240-246`). A user who chooses F8 or another key in calibration will not get that trigger.

3. **Quest DB matching narrates one segment, not the complete quest text.**
   `match_quest_text` compares the full body to individual segments and returns one best segment (`src/db_sqlite.py:920-974`). Both engine paths replace the entire OCR body with that single segment (`src/engine.py:153-177`, `:224-253`). Description, dialogue, and objective segments are stored separately (`src/db_sqlite.py:725-786`). This can omit most of what is visible and changes the quest-giver NPC to the matched segment’s `npc_name` (`:947-970`).

### Medium-high

4. **Voice mixing discards DB dialogue metadata and relies on fragile quote state.**
   The DB returns `is_dialogue` from `text_type` (`src/db_sqlite.py:947-960`), but engine match handling keeps only `text` and `npc_name` (`src/engine.py:153-160`, `:224-231`). `_start_streaming` then calls `_tag_quoted_lines`, ignoring any preexisting metadata (`:538-555`). The state machine opens on a leading `'` and closes on a trailing `'` (`:452-464`). Real DB text contains narration and dialogue in the same segments, apostrophes inside words, and some double-quoted phrases. In a read-only scan of the bundled DB, quote tagging marked 50 description lines and 69 objective lines as quoted. Mid-sentence quoted dialogue can also remain unquoted because only line starts/ends are considered. `src/tts/text_splitter.py` is not connected to production.

5. **Retail log watcher treats every appended nonempty line as an NPC trigger.**
   `watch_npc_file` performs no parsing/filtering (`src/utils.py:629-645`), while the plugin writes raw target names (`plugins/Dt192/getNPCName/Main.lua:5-12`). Unrelated game log output can cause captures and incorrect voice lookup. Log rotation/truncation is also not handled: the watcher only reads when `size > last_size` (`src/utils.py:631-639`), so a rotated smaller log can stop producing events until it grows beyond the old size.

6. **Raw parameterized identity markup can reach TTS.**
   `_VAR_TOKEN_RE` and replacement handle only exact `${PLAYER}`/`${RACE}`/`${CLASS}` tokens (`src/db_sqlite.py:35-49`, `:278-303`), while XML cleanup preserves identity variables generally (`:306-325`). The bundled DB contains parameterized `${PLAYER:...}` and `${RACE:...}` forms that are not resolved. This conflicts with the intended identity flow documented at `src/config/ConfigManager.py:181-187` and `main.py:63-70`.

### Medium

7. **Empty/failed audio can be treated as successful playback.**
   OmniVoice returns empty arrays on invalid IDs/generation failure (`src/tts/omnivoice.py:163-194`). The producer still queues the item (`src/engine.py:578-597`), and `process_retail` returns `True` after `_start_streaming` regardless of generated samples (`:255-258`). The retail duplicate-suppression logic then stamps the NPC as played (`src/engine_startup.py:140-150`). Empty audio is silently skipped at `src/engine.py:627-634`.

8. **Stop does not cancel in-flight generation, and playback state is shared across requests.**
   The stop event is checked only after synchronous `generate` calls (`src/engine.py:580-596`). A new `_start_streaming` clears the same event and reuses the same queue (`:529-530`, `:73-74`), so overlapping retail triggers/manual clicks can leave an old producer writing into a new playback session. There is no per-playback generation ID or producer cancellation handle.

9. **Voice Lab preview voice selection diverges from live fallback.**
   `guided_setup.resolve_voice` always calls `pick_voice(gender, race)` (`src/voice_lab/guided_setup.py:61-65`), even for unknown NPCs. Live `_resolve_voice` uses `pick_default_voice` when gender/race are missing (`src/engine.py:390-398`). The preview can therefore promise a different result from the narrator.

10. **Voice Lab library path is working-directory dependent.**
    Saving uses `Path("data/reference_audio")` (`src/voice_lab/library.py:16-18`, `:200-224`); runtime uses configured absolute `ref_audio_dir` (`src/tts/omnivoice.py:44-49`). Launchers mitigate this by changing directory, but direct/installed invocation can save voices where the engine cannot load them.

11. **OCR initialization has network and NLTK-data coupling.**
    `_ensure_initialized` calls `nltk.download("punkt")` on first OCR use (`src/ocr.py:20-28`). Offline first use can fail or stall, and only `punkt` is downloaded here while installers also install `punkt_tab`. Title OCR in `process_capture` bypasses `_ensure_initialized` because it directly calls pytesseract after another OCR call has usually initialized it (`src/engine.py:113-145`).

12. **Configuration is rewritten at import/construction and is not concurrency-safe.**
    `ConfigManager.__init__` writes defaults back to disk (`src/config/ConfigManager.py:49-58`). `utils.py` instantiates it at module import (`:20-34`), and Voice Lab settings saves rewrite the same singleton’s INI (`src/voice_lab/config_manager.py:91-108`). Concurrent Voice Lab/narrator processes can overwrite each other’s settings; the UI itself warns about two models but not config write races (`src/voice_lab/ui.py:155-164`).

13. **Calibration/runtime thresholds and geometry are not uniform.**
    Retail uses configurable threshold (`src/utils.py:742-743`); Echoes hard-codes `0.7` (`:1075-1082`). User-calibrated templates are loaded as-is without rescaling (`src/utils.py:442-495`), while layout offsets alone are resolution-scaled (`:535-561`). Changing resolution after calibration can therefore leave templates and offsets inconsistent.

14. **Return-value and exception contracts are inconsistent.**
    `process_retail` returns `False`, `None`, or `True` (`src/engine.py:199-202`, `:213-216`, `:255-258`); `process_capture` always returns `None`. Kokoro generation exceptions propagate (`src/tts/kokoro.py:126-139`) into a daemon producer with no exception handler (`src/engine.py:557-601`), potentially ending production without a `None` sentinel and leaving the consumer polling forever (`:606-614`).

### Lower / architectural debt

15. **Dead or duplicate orchestration paths increase drift.**
    `_build_quest_from_db` expects `get_quest_text` segments (`src/engine.py:466-507`), but `NPCDatabaseSQLite` has no `get_quest_text`; the only references are stale test mocks (`tests/test_engine.py:46-53`). `src/tts/text_splitter.py` is test-only. Voice Lab duplicates title OCR and voice resolution instead of calling the engine’s seam.

16. **Static config keys are only partially consumed.**
    `quest_trigger_mode` and `quest_trigger_key` are defaults (`src/config/ConfigManager.py:175-176`) and calibration outputs, but runtime listener behavior is hard-coded. Tests only verify that the keys exist (`tests/test_manual_npc_tracking.py:244-266`), not that they control behavior.

17. **Manual tracking tests replicate rather than execute production logic.**
    `tests/test_manual_npc_tracking.py:23-49` explicitly mirrors inline logic from an older `main.py` branch; its capture-loop simulations call mocked engines directly (`:292-350`). They do not instantiate `EngineStartup.start_static`, so they cannot catch the actual trigger/crop config drift.

18. **Streaming test does not exercise streaming.**
    `tests/test_engine.py:157-181` constructs a `QuestText` and `VoiceSelection` but never calls `_start_streaming`; the comment acknowledges this. This leaves producer/consumer cancellation, empty audio, and overlapping playback uncovered.

## 12. Test assessment

An isolated scratch environment ran the repository suite without starting the narrator:

```text
151 passed in 3.66s
```

Coverage is strongest for models, OCR cleanup, variable extraction, NPC lookup, calibration geometry, and utility persistence. Important gaps correspond to the risks above:

- no assertion that engine memory saves use the active backend;
- no real `EngineStartup` mode-listener test;
- no full quest multi-segment narration test;
- no production test of voice mixing against real mixed DB text;
- no producer/consumer streaming test (`tests/test_engine.py:157-181`);
- manual-mode tests replicate logic instead of invoking production (`tests/test_manual_npc_tracking.py:23-49`).

## 13. Suggested architectural direction

The current seams can be retained, but their interfaces need to carry complete behavior rather than bare data:

1. **Make voice memory a backend-aware repository.** Pass `self.backend_id` on every load/save and test the actual filename written.
2. **Introduce one capture-plan object per mode.** It should explicitly define trigger source, crop strategy, NPC source, and extraction function, eliminating the split between CLI mode and INI `quest_window_mode`.
3. **Return a recognition result, not ad hoc `None`/bool.** Include status, raw text, matched DB segments, NPC, and errors. Let the startup layer decide retry versus played based on actual audio production.
4. **Preserve quest structure through DB matching.** Match visible body to one or more ordered DB segments and retain `text_type`/`is_dialogue`; do not reconstruct dialogue solely from quotes.
5. **Give playback a per-run identity and cancellation handle.** Prevent old producers from feeding a new run and allow generation cancellation or at least deterministic draining.
6. **Make Voice Lab call the same recognition/voice interfaces as the engine.** Its current duplicate implementations are a continuing source of preview/live divergence.

No repository files were modified. The only created artifacts are the requested report and scratch copies/test environment under `/root/.hermes/cache/scratch`.
