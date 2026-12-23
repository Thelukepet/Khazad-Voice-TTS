# The installers

There are three ways to install Khazad, and one list of steps: `steps.py`.

```mermaid
flowchart LR
    exe["Khazad-Voice-Setup.exe<br/>setup.py: windows"] --> boot["bootstrap.py<br/>gets uv, Python 3.12<br/>and Khazad"]
    boot --> steps["steps.py<br/>the list of steps"]
    bat["Windows/install.bat<br/>looks for Python"] --> steps
    sh["Linux/install.sh<br/>looks for Python"] --> steps
    steps --> check["main.py --check"]
    check --> ok["complete"]
    check --> no["not ready yet,<br/>and what to do"]
```

| File | What it does |
|---|---|
| `steps.py` | Makes the Python environment, installs the packages, makes shortcuts and runs the check |
| `graphics.py` | The menu of graphics choices, and which one fits this computer |
| `versions.py`, `requirements.txt` | The versions of torch and of all other packages |
| `bootstrap.py` | Only for the `.exe`: downloads uv and Khazad, and replaces an older version |
| `setup.py` | Only for the `.exe`: the windows |
| `build_installer.py` | Makes the `.exe` |

## The steps

1. Look for Tesseract and FFmpeg. On Windows, install FFmpeg with winget.
2. Make the Python environment in `venv`. One that works is kept.
3. Install torch for the graphics card.
4. Install all other packages.
5. Download the sentence data.
6. Make the shortcuts and the command `khazad`.
7. Check every part and make one spoken sentence.

When step 2, 3 or 4 fails, the installation stops and says what to do. Khazad also works without 1, 5 and 6, so those only
give a note. Only the check decides whether it says "complete".

`python installer/steps.py --help` shows the options. The exit code is 0 when Khazad works, 1 when a step failed, and 3 when
everything is installed but the check found a problem.

## The Windows program

- It needs no Python, Git or pip on the computer. uv gets Python 3.12.
- It downloads Khazad from GitHub `main`, and then runs `steps.py` **of that version**. So an older `.exe` can install a newer
  Khazad. Keep these options of `steps.py` working: `--uv`, `--graphics`, `--no-questions`, `--fresh` and `--only-check`.
- **Update** replaces the program files, and keeps `venv` and the earlier graphics choice. That choice is in `graphics-choice.txt`,
  and is only replaced when it does not work on the card. **Full Reinstall** also makes `venv` again.
- When a file cannot be replaced, the old version is put back.
- The player's own files are in `%USERPROFILE%\.khazad-voice-tts`. The installer does not replace or remove them. It only
  adds sentence data and the voice model. It also keeps an old `data/`.
- uv has a fixed version, and its checksum is in `bootstrap.py`. To use a newer one, change `UV_VERSION` and take `UV_SHA256` from the
  same address with `.sha256` behind it.
- When Python cannot download something, it tries `curl` of Windows, which knows more certificates.

### Build it

```bash
pip install pyinstaller Pillow
python installer/build_installer.py --clean    # makes installer/dist/Khazad-Voice-Setup.exe
```

GitHub does this for every tag `v*`, and puts the checksum of the `.exe` next to it in the release.

## Known limits

- Everything is downloaded, so there is no installation without internet.
- Tesseract is not installed for you. The check says where to get it.
- The `.exe` is not signed, so Windows Defender can warn about it.
- There is no uninstaller. Remove the install folder, the shortcuts and `.khazad-voice-tts` in your user folder.
