# From 3.x to 2.0

"2.0" is the name of this project. You still have to choose the number for the release, see
[decisions-for-luke.md](decisions-for-luke.md), number 2.

## For players

Nothing needs to be done by hand. Update, start Khazad, and restart the game once.

```mermaid
flowchart LR
  A["Press Update<br/>in the installer"] --> B["Program files<br/>are replaced"]
  B --> C["First start copies your<br/>files to the user folder"]
  C --> D["Retail and Static update<br/>the game plugin"]
  D --> E["Restart the game"]
  classDef new fill:#fff3d0,stroke:#e0b040,color:#000
  class C,D,E new
```

| Yours | What happens |
|---|---|
| Settings | Stay in the same file. Paths to the old install folder are removed |
| Calibration, own voices, NPC corrections | Copied to the user folder once. Nothing is deleted |
| Voice memory | Kept. Kokoro voices move to their own file |
| Read key of the static calibration | Taken over, and now it works |
| Shortcuts and start files | Keep working |

The old folders `src`, `data`, `templates` and `plugins` stay on the disk and are not used any more. They can be deleted after
the first start of 2.0.

### Going back to 3.x

The files of 3.x are still there, so it works again. Three things to know:

- What you add in 2.0, such as an own voice, is not seen by 3.x.
- Install the game plugin of 3.x again, otherwise it takes `KhazadNPC: Dori` for a name.
- Accents in `config.ini` can be read wrongly by 3.x on Windows.

## For you, before the release

The installers download GitHub `main`. So pushing 2.0 there **is** the release for everyone who presses Update.

1. Review the pull request, and do the steps under "Test first" below on your own PC.
2. Answer the questions about the licence and the version number (decisions 1 and 2).
3. Put 2.0 on GitHub `main`.
4. Test Update with an installed 3.1.0 (step 57).
5. Only then set a tag `v*`. That makes the new `.exe` and its checksum. The new `.exe` cannot install a version without
   `installer/steps.py`, so never release it before step 3.
6. Post the replies in [github-replies.md](github-replies.md).

### Test first

The numbers are steps in [NOT-VERIFIED.md](NOT-VERIFIED.md). These cover the largest risks:

| Step | What |
|---|---|
| 60 | `Windows\install.bat` in a new folder |
| 53, 54 | The check, with CPU and with your graphics card |
| 66 | Double-click every start file |
| 34 | The new game plugin |
| 17 | Your own files after an update |
| 48 | OmniVoice reads a long quest |
| 40 | Your own keys while the game is active |
