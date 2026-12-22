# Khazad-Voice-TTS issues #47 and #48 — read-only investigation

## Scope and evidence limits

- Repository examined: `/root/.hermes/cache/scratch/khazad-voice-tts-github-main`, GitHub `main` at commit `02d51641c87e737a51e4c2d6bc1c25434f99b5a8` (2026-10-25). The checkout is a shallow/grafted clone with no release tags or installer history available.
- Issue/comment evidence: `issue47.json`, `issue47comments.json`, `issue48.json`, `issue48comments.json`, `github-all_issues.json`, and `github-relevant-comments.json` under `/root/.hermes/cache/scratch/`.
- No installer or other untrusted executable was run. No repository files were modified and no comments/posts were made.
- **No `Khazad-Voice-Setup.exe` or other Windows installer binary is present in the supplied clone or scratch files.** Therefore the reported v3.1.0 detection could not be independently reproduced or cleared. The clone's `pyproject.toml` says version `2.2.0` (`pyproject.toml:14`), not v3.1.0; the issue title is the only supplied evidence tying the detection to v3.1.0 (`issue48.json:11`).
- The issue #47 screenshot linked in the report was not available locally and was not fetched; its contents are not relied upon.

## Issue #47 — `No module named 'kokoro'` and OmniVoice silence

### Reported symptoms

- The reporter gets `[ENGINE_STARTUP] - ERROR - Initialization Failed: No module named 'kokoro'` when using CPU Kokoro through `start_lotro.bat` (`issue47.json:59`).
- A second user reports the same Kokoro error and says OmniVoice “doesn't emit any sounds even if it seems like it's working” (`issue47comments.json:31`). This is one comment reporting two related but not necessarily identical failures.
- #48's fetched comment list is empty (`issue48comments.json:1`), despite the aggregate issue metadata saying one comment; no #48 comment content is available to assess.

### Confirmed code causes

1. **The installer explicitly ignores failure to install the application dependencies, including Kokoro.** `pyproject.toml` declares `kokoro>=0.3.4` (`pyproject.toml:47`), but the installer reads that dependency list and runs `uv pip install ...` with `check=False` (`installer/setup.py:1103-1124`). `_run_cmd` only raises for a nonzero exit when `check` is true (`installer/setup.py:964-993`). The installer subsequently logs “Dependencies installed” and can report installation complete (`installer/setup.py:1150`, `1257-1263`) even when that dependency command failed. The same unchecked dependency installation exists in update mode (`installer/setup.py:1312-1331`). This is a direct, code-confirmed path by which a broken/incomplete environment reaches the reported import error; without the user's install log it is not possible to prove which command failed on that machine.

2. **The CPU backend imports Kokoro at module import time, so a missing package becomes the startup failure.** `src/tts/kokoro.py:9` has `from kokoro import KPipeline`; CPU selection imports that module in `src/tts/__init__.py:38-42`. `EngineStartup` catches the resulting exception and logs `Initialization Failed: {e}` (`src/engine_startup.py:42-48`), matching the reporter's error text. The dependency is present in `pyproject.toml` and locked as Kokoro 0.9.4 (`uv.lock:2203-2217`), so this is not evidence that Kokoro was intentionally omitted from project metadata.

3. **OmniVoice can silently produce empty audio on generation errors.** `src/tts/omnivoice.py:178-194` catches every generation exception, logs `Generation failed`, and returns an empty NumPy array. The engine only calls `play_audio` when `len(audio) > 0` (`src/engine.py:616-634`), and `play_audio` itself returns immediately for empty audio (`src/audio.py:58-59`). Thus generation failure is converted into apparent “working but silent” behavior. Invalid/missing voice IDs also return empty arrays (`src/tts/omnivoice.py:163-173`). These are confirmed silent-failure paths, **not proof** that either applies to the commenter's machine.

4. **There is a real GPU/CPU configuration mismatch worth checking.** The factory chooses OmniVoice only for the literal device choice `gpu`; any OmniVoice initialization exception automatically falls back to Kokoro (`src/tts/__init__.py:26-42`). OmniVoice then uses `ConfigManager.device`, which independently auto-selects CUDA only when `torch.cuda.is_available()` (`src/config/ConfigManager.py:222-242`). The installer also installs general dependencies before uninstalling/reinstalling torch (`installer/setup.py:1135-1192`), and its OmniVoice install is unchecked (`installer/setup.py:1500-1514`). These make GPU installation/state a plausible contributor, but the comment supplies no log proving a CUDA or OmniVoice failure.

### Related closed-issue evidence

- Closed #42 reports that a uv-created venv lacked `pip.exe`, causing `pip install` failures in `configure.bat` (`github-all_issues.json:606`). The maintainer's only fetched response was “try again with the new version” (`github-relevant-comments.json:271`). The current `Windows/configure.bat:53-55` still invokes bare `pip`, so that historical problem is not demonstrably fixed in this checkout. This supports investigating launcher/venv consistency, but does not establish #47's cause.
- Closed #40's maintainer said a specific spaCy version was added to the TOML (`github-relevant-comments.json:175`), and the reporter replied “Solved. Thanks” (`github-relevant-comments.json:222`). Current metadata has `spacy<3.8.12` (`pyproject.toml:50`). This shows dependency pinning was previously used for an install failure; it is not evidence of the #47 failure.
- Closed #37 contains repeated manual dependency/venv troubleshooting and a final note that the fix involved the correct Python version and installing on `C:/` rather than `D:/` (fetched comments in `github-relevant-comments.json`, issue #37). It is useful context for environment-specific installation failures, not confirmation of #47.

### Recommended fixes for #47

1. **Make installation transactional and fail visibly.** Remove `check=False` from required dependency installation in both fresh install and update paths (`installer/setup.py:1116-1124`, `1323-1331`); capture and show the actual uv exit code/output. Do not print “Dependencies installed” or “Installation Complete” after a required step failed. Verify afterward with the target venv Python that `import kokoro`, `import omnivoice`, and `import torch` succeed, and fail installation if they do not.
2. **Use one locked, explicit installation path.** Install from the downloaded `pyproject.toml`/`uv.lock` with the selected venv Python (for example `uv pip install --python <venv python> ...` or `uv sync --locked` in a controlled project environment), rather than multiple unchecked, separately resolved dependency commands. Pin supported Kokoro/OmniVoice/torch combinations and test them on Windows Python 3.12.
3. **Fix launchers to avoid bare `pip`.** Replace `Windows/configure.bat:55` with the absolute venv Python and a module invocation, bootstrapping `ensurepip` only if needed; apply the same pattern to other Windows launchers. This addresses the previously reported uv-venv problem without relying on activation scripts.
4. **Improve diagnostics and fallback behavior.** In `src/tts/__init__.py:26-42`, log the full OmniVoice exception and do not silently fall back to a backend whose dependencies may also be missing. In `src/tts/omnivoice.py:192-194`, propagate generation errors or return a explicit failure status so the engine can report “no audio generated” instead of appearing to play silently. Add a startup self-check that prints the venv Python path, installed package versions, selected device, and `torch.cuda.is_available()`.
5. **Regression tests:** simulate a failed `uv pip install` and assert installation fails; simulate OmniVoice generation raising an exception and assert a visible error rather than empty successful playback; test CPU startup in an environment where `kokoro` is absent and assert an actionable dependency message.

## Issue #48 — Defender `Trojan:Win32/Bearfoos.B!ml`

### What is confirmed

- The report alleges Chrome/Edge blocked the v3.1.0 download and Defender identified `Trojan:Win32/Bearfoos.B!ml` (`issue48.json:11`, `issue48.json:63`). The `!ml` suffix denotes a machine-learning detection, not by itself proof of malicious code; no scan result, hash, sample, or maintainer response was supplied.
- The installer is a PyInstaller one-file, windowed executable (`installer/build_installer.py:121-145`). CI builds it on `windows-latest` with unpinned `pip install pyinstaller Pillow` (`.github/workflows/build.yml:30-48`), uploads the EXE as an artifact (`.github/workflows/build.yml:52-57`), and publishes that artifact to GitHub Releases on tags (`.github/workflows/build.yml:59-78`). There is no signing, malware-scanning, checksum, or Authenticode step in the workflow.
- The EXE is only a bootstrapper in the reviewed source: it downloads a movable `latest` uv binary and the moving GitHub `main` source archive (`installer/setup.py:32-43`), downloads with `urllib.request.urlopen` (`installer/setup.py:997-1012`), extracts archives with `extractall` (`installer/setup.py:1424-1429`, `1469-1471`, `1518-1532`), installs packages and FFmpeg through subprocesses (`installer/setup.py:1116-1148`, `1182-1192`, `1216-1232`), and invokes PowerShell to create shortcuts (`installer/setup.py:1639-1664`). These are security-relevant supply-chain behaviors to review, **not evidence of Bearfoos infection**.
- A leftover private-distribution mechanism reads `GITEA_TOKEN` (`installer/setup.py:28-40`) and conditionally adds an Authorization header when a URL contains `192.168.2.41` (`installer/setup.py:1001-1009`). No token value is present in the reviewed source. This code does not explain a Defender detection on the public GitHub download path, but it should be removed or isolated from public release builds because embedded credentials/environment handling is unnecessary attack surface.
- The repository contains no obvious encoded-payload/`eval`/`exec` mechanism in the installer, but source review alone cannot establish that the compiled v3.1.0 binary matches this checkout or is clean.

### Hypotheses — not confirmed

- **False positive / newly built unsigned binary reputation:** plausible because the workflow builds a fresh one-file PyInstaller EXE on each tagged release and has no signing or reputation-establishment step (`.github/workflows/build.yml:44-78`). This cannot be confirmed without the exact v3.1.0 hash and vendor scan results.
- **Compromised build/dependency or release artifact:** possible in principle because build tools are unpinned and the installer downloads and executes moving remote content (`installer/setup.py:43`, `1420-1429`; `.github/workflows/build.yml:44-48`). There is no evidence in the supplied material that this occurred.
- **Actual malicious code in the released EXE:** not established. The exact binary is absent, and the reviewed source does not contain a confirmed Bearfoos payload. Do not tell users to disable Defender or declare the detection a false positive without analyzing the exact artifact.

### Recommended fixes/actions for #48

1. **Treat this as a release-security incident until the exact artifact is cleared.** Preserve and hash the reported v3.1.0 EXE; have the maintainer obtain the reporter's Defender detection details/hash if needed, then scan that exact file with multiple up-to-date engines (for example Microsoft Defender for Endpoint offline scan on an isolated Windows system plus VirusTotal where appropriate). Do not execute it on a production machine. Compare the hash with a clean CI rebuild and inspect PE sections, imported DLLs, packed resources, and PyInstaller bundle contents.
2. **Withdraw or replace the affected release artifact if it cannot be cleared**, publish a new signed build, and publish its SHA-256 checksum and build commit. Ask Microsoft to review the detection only after providing the exact hash and scan evidence; do not request a blanket trust bypass.
3. **Harden the release pipeline:** pin PyInstaller/Pillow versions and hashes, use a controlled build environment, add dependency/supply-chain scanning and artifact malware scanning, and sign the EXE with an Authenticode certificate using `signtool` before upload. Keep signing credentials in CI secrets, never in source.
4. **Make runtime downloads verifiable and reproducible:** replace the `releases/latest` uv URL (`installer/setup.py:43`) with a pinned version and expected SHA-256; use an immutable source tag/archive rather than `main.zip` (`installer/setup.py:32-34`); verify hashes before extraction and reject unsafe ZIP paths. Prefer `uv`'s verified release/install mechanism where practical.
5. **Remove private Gitea/token code from the public installer** (`installer/setup.py:28-40`, `1001-1009`) or move it to a separate maintainer-only build. Replace PowerShell shortcut creation with a safer/native approach where feasible, and avoid automatic `winget` execution without explicit user confirmation (`installer/setup.py:1216-1232`).
6. **Add release verification:** CI should build twice from the same pinned inputs, compare hashes where reproducible, scan the resulting EXE, verify the signature, and attach checksums/signature verification instructions to the release. A source-only review cannot substitute for scanning the actual distributed binary.

## Bottom line

- **#47:** A confirmed installer defect allows required dependencies (including Kokoro) to fail without failing installation. OmniVoice also has confirmed empty-audio error paths. The exact trigger on each reporter's machine remains unproven without install/runtime logs.
- **#48:** The detection is serious but unsubstantiated by the available binary evidence. The release process lacks signing and artifact scanning, and the installer has unverified moving downloads; these are concrete hardening gaps, not proof of malware. Exact-artifact analysis is required before calling it either malicious or a false positive.
