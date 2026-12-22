# Draft GitHub issue responses — not posted

## Issue #47 — Engine Kokoro not found

Thanks for the report. I found a real installer bug that can produce this state: the Windows bootstrapper runs required dependency installation with `check=False`, including the installation of `pyproject.toml` dependencies (which include Kokoro), and then reports “Dependencies installed” and “Installation Complete” even if that command failed. The manual installers also warn and continue when the main package installation fails. See `installer/setup.py` around lines 1103–1150 and 1257–1263, and `Windows/install.bat` lines 90–108.

The runtime code also has a related silent-failure path: OmniVoice catches generation exceptions and returns an empty audio array, while the engine skips empty arrays without reporting a playback failure. That can look like the application is working but producing no sound. See `src/tts/omnivoice.py` lines 163–194 and `src/engine.py` lines 616–634.

For diagnosis, please check the exact Python environment used by the launcher:

```bat
venv\Scripts\python.exe -c "import sys; print(sys.executable); import kokoro; print(kokoro.__file__)"
venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.cuda.is_available())"
```

The fix I recommend is to make required dependency failures fatal, use one locked dependency installation path, and run an import smoke test before reporting installation success. I would also change OmniVoice generation failures to produce a visible error rather than silently skipping playback. I have not confirmed which of those caused your particular installation; the installer log or the output of the commands above would identify it.

## Issue #48 — Defender detection on setup EXE

Thanks for reporting this. I have not been able to clear or reproduce the detection because I did not execute the Windows installer or obtain the exact artifact from your machine. A Defender detection name alone is not enough to establish either malware or a false positive.

The release workflow does build a one-file PyInstaller executable without an Authenticode signing or artifact-scanning step, and the bootstrapper downloads `uv` from a `releases/latest` URL and source from the mutable `main.zip` URL without verifying hashes before executing/installing them. Those are concrete supply-chain weaknesses, but they are not evidence that the released EXE contains Bearfoos.

Please preserve the exact `Khazad-Voice-Setup.exe` file and its SHA-256 hash and Defender detection details. I recommend analyzing that exact artifact in an isolated Windows environment and comparing it with a clean rebuild from the reviewed source. The release should then be rebuilt with pinned inputs, verified hashes, and Authenticode signing before redistribution. I would not ask users to disable Defender or submit a blanket trust request without exact-artifact evidence.
