<div align="center">
  <img src="installer/logo.jpg" width="128" height="128">
  <h1>⚒️ Khazad Voice TTS</h1>
  <strong>Immersive AI Narrator for The Lord of the Rings Online</strong><br><br>
  
</div>

**Khazad Voice TTS** is an external utility designed to provide real-time narration for *The Lord of the Rings Online* (LOTRO). By combining Optical Character Recognition (OCR) with advanced Text-to-Speech (TTS) models, this tool captures quest text from your screen and narrates it aloud using context-aware AI voices.

<div align="center">
  <table style="border: none;">
    <tr>
      <td align="center" style="border: none;">
        <strong>GPU Model (OmniVoice, outdated voices)</strong><br>
        <a href="https://youtu.be/FYs8fVtgIXU">
          <img src="https://img.youtube.com/vi/FYs8fVtgIXU/0.jpg" width="400">
        </a>
      </td>
      <td align="center" style="border: none;">
        <strong>CPU Model (Kokoro82M)</strong><br>
        <a href="https://www.youtube.com/watch?v=aR_5aRTrMQg">
          <img src="https://img.youtube.com/vi/aR_5aRTrMQg/0.jpg" width="400">
        </a>
      </td>
    </tr>
  </table>
</div>

## Table of Contents

* [Key Features](#key-features)
* [What Is New](#what-is-new)
* [Prerequisites](#prerequisites)
* [Installation](#installation)
   * [Windows (One-Click Installer)](#windows-one-click-installer)
   * [Linux (Manual)](#linux-manual)
* [Configuration & Performance Test](#-configuration--performance-test)
* [Calibration (Important)](#calibration-important)
* [Usage & Modes](#usage--modes)
   * [Keys](#keys)
* [🧪 OmniVoice Tester & Custom Voices](#-omnivoice-tester--custom-voices)
* [FAQ & Troubleshooting](#faq--troubleshooting)
* [Credits](#credits)

---

## Key Features

* **Dual AI Engines:**
    * **CPU Mode (Kokoro):** A lightweight, fast inference model compatible with most standard CPUs.
    * **GPU Mode (OmniVoice):** A high-fidelity voice cloning engine for superior audio quality (requires an NVIDIA GPU).
* **Resolution Independent:**
    * Finds the quest window at any interface size and remembers what worked. Usually no calibration is needed.
    * Includes a **Calibration Tool** for custom UI skins.
    * Works on **1080p, 1440p, 4K**, and Ultrawide monitors.
    * Supports dynamic window resizing (you can widen/shorten the quest window and the bot adapts automatically).
    * Supports static quest window mode (reads from the same part of the screen for custom skins at the cost of being able to move / resize the quest window)
* **Dual Game Support:**
    * Compatible with **Official Servers (Retail)** via automatic detection.
    * Compatible with **Private Servers (Echoes of Angmar/Classic)** via manual selection.
* **Cross-Platform:**
    * Runs natively on **Windows** and **Linux**.

---

## What Is New

Compared with version 3.1:

* **Finds the quest window on more screens**, such as ultrawide and 4K, usually without calibration.
* **Reads the right quest** when several quests share a title. Echoes of Angmar speaks the words on your screen.
* **Choose your own keys** to read and to stop, and turn automatic reading off if you like.
* **More fitting voices**, and an NPC keeps its voice, also with the CPU engine.
* **Says what is wrong.** Run `Windows/check.bat` or `./Linux/check.sh` when something does not work.
* **Updates leave your own files alone.** Settings, calibration and voices of version 3 are taken over at the first start. Restart the game once after that, for the new plugin.

---

## Prerequisites

### 1. Tesseract OCR
Required for converting screen captures into text.

* **Windows:**
    * **Download:** [UB-Mannheim Tesseract Wiki](https://github.com/UB-Mannheim/tesseract/wiki) (Download the Windows installer).
    * **Installation Path:** The application expects Tesseract to be installed at the default location:
      ```text
      C:\Program Files\Tesseract-OCR\tesseract.exe
      ```
    * **Guide:** [How to install Tesseract on Windows](https://linuxhint.com/install-tesseract-windows/)

* **Linux:**
    * Install via your package manager:
      ```bash
      sudo apt install tesseract-ocr  # Debian/Ubuntu
      sudo dnf install tesseract      # Fedora
      sudo pacman -S tesseract        # Arch
      ```

### 2. getNPCName Plugin (Retail Mode Only)
Required for Retail mode to identify NPC metadata (Race/Gender) for accurate voice selection.
* **Included:** The plugin is located in the `khazad/assets/plugins/Dt192` directory of this repository *(Credit: dt192)*.
* **Installation:** Start Khazad without arguments and choose "Install LOTRO Plugin", or run `main.py --install-retail-plugin`. You can also copy the `Dt192` folder from `khazad/assets/plugins/` into your LOTRO Plugins folder yourself.
* **Updates:** Khazad updates an older plugin when you start Retail or Static mode. Restart the game after that. Other plugins are not touched.
* **Another place:** the plugin goes in the folder that holds `Script.log`. With Wine or Proton, set `plugin_script_log_path` in `config.ini` to that file first.
* **Guide:** [LotroInterface Plugin Installation Guide](https://www.lotrointerface.com/wiki/Install_plugins)

---

## Installation

### Windows (One-Click Installer)

1. Download **`Khazad-Voice-Setup.exe`** from the [latest release](https://github.com/Thelukepet/Khazad-Voice-TTS/releases).
2. Run the installer, it will automatically:
   * Install Python 3.12 (via `uv`).
   * Download all dependencies and voice models.
   * Detect your GPU and install the correct PyTorch drivers.
   * Create desktop shortcuts for launching and configuring.
   * Check every part and speak one sentence. It only says "complete" when that works. Otherwise it says what to do, and you can check again.
3. Once complete, you can start playing. The installer also explains calibration, which is only needed for Echoes of Angmar or when the quest window is not found (see [Calibration](#calibration-important) below).

That's it! No manual Python or Git installation required.

> **Manual alternative:** If you prefer, download the zip of this repository (**Code**, then **Download ZIP**), unpack it and run **`Windows/install.bat`**. You will need **Python 3.12** installed and on your PATH. Python 3.13 and newer do not work. The steps are the same as in the one-click installer.

> **Is the download the real one?** Next to the installer is `Khazad-Voice-Setup.exe.sha256`. Run `certutil -hashfile Khazad-Voice-Setup.exe SHA256` in a command window and compare the two texts.

### Linux (Manual)

1.  Download the zip (**Code**, then **Download ZIP**) and unpack it. A clone also works, but is much larger: it includes the test screenshots.
2.  Install Python3.12 _specifically_.
    * If your Distribution doesn't provide this version of Python, use `pyenv` or `uv` to install it. Python 3.13 and newer do not work.
    * On Debian and Ubuntu you also need the package `python3.12-venv`.
3.  Install PortAudio, which plays the sound:
      ```bash
      sudo apt install libportaudio2   # Debian/Ubuntu
      sudo dnf install portaudio       # Fedora
      sudo pacman -S portaudio         # Arch
      ```
4.  Run the installer:
    ```bash
    ./Linux/install.sh [--python-bin <PATH>]
    ```
    * If needed, you can specify the Python binary to be used.
    * `--graphics 4` answers the question about the graphics card. `--fresh` makes the Python environment again. `--help` shows all options.
5.  Follow the on-screen prompts:
    * The script looks for a version of Python that works, and says which one you need when there is none.
    * Select your CUDA version when prompted, or press Enter for the one that fits your card. Choose **12.6** for most cards (driver 560+), **12.1** for older drivers (527+), or **12.8** for RTX 50-series (driver 570+).
    * At the end it checks every part and speaks one sentence. That also downloads the voice model.
6.  To update later, download the new version over the old one and run the installer again. It keeps what is already right.

---

## ⚙️ Configuration & Performance Test

After installation, launch the Configuration Suite to tune the engine for your hardware.

* **Windows:** Run **`Windows/configure.bat`** (or use the desktop shortcut)
* **Linux:** Run **`./Linux/configure.sh`**

### 1. System Configuration
Use this tab to adjust volume, speed, and quality settings.

![Configuration Suite Screenshot](docs/images/configuration_suite.png)

* **CPU Users (Kokoro):**
    * Stick to the **CPU Mode** panel.
* **GPU Users (OmniVoice):**
    * Use the **GPU Mode** panel.
    * **Diffusion Steps:** Default is `16`, the best quality. Lower to `8` for more speed.
    * Set **Chunk Size** to `1 (Ultra Fast)` if the speed is still too slow after lowering the Diffusion Steps.
* **Detection:**
    * If you did not install Tesseract in the default `C:/` drive (Windows), enter your custom path here. Linux users generally do not need to change this if installed via package manager.

### 2. Performance Check (OmniVoice)
If you are using the GPU model, switch to the **OmniVoice Tester & Custom Voice Adder** tab to verify your system speed.

![OmniVoice Tester Screenshot](docs/images/tts_tester.png)

1.  Select a sample text and click **Generate Preview**.
2.  **Check Speed:** The first generation may take a moment to load the model. Subsequent generations should take **1-3 seconds**.
3.  If generation takes **> 5 seconds**, go back to Configuration and **lower the Diffusion Steps**.

---

## Calibration (Important)

On the official servers you usually do not need this: Khazad finds the quest window at any screen and interface size. The first time at an unusual size takes a few seconds, after that it is remembered. Calibrate when the window is not found, for example with a custom UI skin.

For Echoes of Angmar calibrate once, so that Khazad knows where the NPC name is. Do it again when you move the name box or change the interface size.

### Automatic Calibration (Recommended)

The easiest way: take a screenshot of your game with a quest window open and let Khazad find the anchors itself - no box-drawing.

1. Open the game and a quest window (fully visible, not covered by other panels).
2. Take a screenshot (e.g. `Win + Print Screen` on Windows).
3. Either:
   - open the **Voice Lab** (`Windows/configure.bat` or `./Linux/configure.sh`), go to the **Screenshot Tester** tab, upload the screenshot and press **✨ Calibrate from this screenshot**, or
   - run the setup wizard (`venv/bin/python main.py --setup`, on Windows `venv\Scripts\python.exe main.py --setup`) and answer **y** when it offers screenshot calibration, then enter the screenshot's file path.

Khazad locates the quest-window anchors on your screenshot, writes the calibration files, and reports the match quality. If it cannot find the window reliably, it tells you what was weak - retake the screenshot with the window fully visible, or fall back to Static Mode (below).

### Static Quest Window Mode (Fallback)

Use this if the quest window is not found with your UI skin, also after calibration. It manually defines a fixed reading zone. The trade-off is that the quest window must NOT be moved after calibration.

1. Open LOTRO with a quest window visible.
2. Run `Windows/calibrate_static.bat` (or `./Linux/calibrate_static.sh`).
3. Draw a single box around the quest text, like the blue one here:

   ![A quest window with a blue box around the text on the left](docs/images/static_quest_window_mode.png)

4. Choose the key or mouse button that reads the text.
5. Launch using `Windows/start_static.bat` (or `./Linux/start_static.sh`).

The tool will save your calibration coordinates automatically.

> **To switch back to auto mode:** Simply launch with `start_lotro.bat` instead of `start_static.bat`.

---

## Usage & Modes

To launch the application, run the file corresponding to your game version.

### 1. Retail (Live Servers)

* **Windows:** `Windows/start_lotro.bat` (or desktop shortcut)
* **Linux:** `./Linux/start_lotro.sh`

**How it works:**
1. Monitors the game's `Script.log` file to detect when an NPC interaction begins.
2. Looks for the quest window for 10 seconds, so you have time to pick a quest from a list first. It stops looking when you click another NPC.
3. Captures and reads the text automatically.

For a follow-up quest in the same window, choose a read key for Retail and press it.

* **Note:** Because this uses the calibration data, you are free to move and resize the quest window in-game; the bot will adapt dynamically.
* Press **F12** at any time to stop current playback. You can [choose other keys](#keys).

### 2. Echoes of Angmar (Classic Mode)

* **Windows:** `Windows/start_eoa.bat` (or desktop shortcut)
* **Linux:** `./Linux/start_eoa.sh`

**How it works:**
1. Open a quest window in-game.
2. Click the **Middle Mouse Button** anywhere on the screen.
3. The tool captures and reads the text based on your calibration and narrates it.

* **Note:** You can freely move the quest window in-game, but the NPC name box (tooltip box) should remain at the same location.
* Press **F12** at any time to stop current playback. You can [choose other keys](#keys).

### 3. Static Mode (Retail Fallback)

* **Windows:** `Windows/start_static.bat` (or desktop shortcut)
* **Linux:** `./Linux/start_static.sh`

**How it works:**
1. After running the static calibration, launch using the static mode shortcut.
2. Click the **Middle Mouse Button** to capture and narrate the quest text.
3. The tool reads from the fixed screen coordinates you defined during calibration.

* **Note:** The quest window must NOT be moved after calibration. Only Static mode uses the box; Retail always finds the window itself.
* Press **F12** at any time to stop current playback. You can [choose other keys](#keys).

### Keys

Choose them in the Configuration Suite (`Windows/configure.bat` or `./Linux/configure.sh`), tab Configuration, or in `config.ini` in your user folder. Restart Khazad after a change.

| `config.ini`, section `[Keys]` | What it does | Standard |
|---|---|---|
| `automatic_reading` | Retail reads when you click an NPC. `False`: only the read key reads | `True` |
| `retail_read_key` | Reads the open quest window in Retail | empty. `middle_mouse` when automatic reading is off |
| `echoes_read_key` | The same in Echoes of Angmar | `middle_mouse` |
| `static_read_key` | The same in Static mode. The static calibration asks for it too | `middle_mouse` |
| `stop_key` | Stops the voice, in every mode | `f12` |

You can use a letter or another single character, `f1` to `f20`, `insert`, `delete`, `home`, `end`, `page_up`, `page_down`, `pause`, `space`, `tab`, `enter`, `esc`, `up`, `down`, `left_arrow`, `right_arrow`, and the mouse buttons `middle_mouse`, `right_mouse`, `mouse4` and `mouse5`. A letter also counts when you type it in the chat of the game. With a key that does not exist, Khazad says so and uses the standard one.

---

## 🧪 OmniVoice Tester & Custom Voices

Want to add a specific voice to the game? The **Configuration Suite** allows you to test audio samples, verify how they sound with the AI, and automatically install them into the correct game folders.

**How to use:**

1.  Run **`Windows/configure.bat`** (or `./Linux/configure.sh`).
    * *Note: This may ask to install FFmpeg via Winget/package manager on the first run. You can say no and install it later.*
2.  Switch to the **OmniVoice Tester & Custom Voice Adder** tab.
3.  **Input Audio:**
    * **Upload:** Drag and drop a `.wav` or `.mp3` file of a voice you want to clone. Should be at least 4 seconds long and ideally around 20 seconds. Longer audio samples will be trimmed to 20s.
    * **Library:** Or select an existing voice from the library to test.
4.  **Test:** Type a sentence and click **Generate** to hear how the AI clones that voice.
5.  **Install:**
    * Select the target **Category** (e.g., dwarf_male).
    * Give the voice a unique name.
    * Click **Save Voice**.
6.  The tool will automatically convert, trim, and place the files. The next time you play, NPCs of that category may randomly use your new voice!

---

## FAQ & Troubleshooting

**Q: Something does not work. How do I find out what?**

* Run `Windows/check.bat` or `./Linux/check.sh`. You can also start Khazad without arguments and choose **Check Khazad**, or run the check in a command window in the folder of Khazad:
  ```text
  venv\Scripts\python.exe main.py --check        (Windows)
  venv/bin/python main.py --check                 (Linux)
  ```
* It tests every part and speaks one sentence. Behind each part is `OK`, `FAIL` with a step that repairs it, or `NOTE` for something you may not need.
* It uses the voice engine you chose last. Add `--device cpu` or `--device gpu` for the other one, and `--no-sound` to skip playing the sentence.
* Still stuck? Paste the whole text in an [issue](https://github.com/Thelukepet/Khazad-Voice-TTS/issues). Your character name is left out and your home folder is shortened.

**Q: The voices are too slow / too silent for me.**

* Run the configuration script and adjust the **Volume** and **TTS Speed** sliders. You can test the changes immediately in the "Tester" tab.

**Q: The bot isn't detecting the quest window in Retail mode.**

* Retry the screenshot calibration (Voice Lab, Screenshot Tester tab) with the quest window fully visible.
* If that does not work consistently, run configuration and lower the **Detection Sensitivity (Threshold)** slider (e.g., to 0.4).
* **Alternative:** Try the **Static Quest Window Mode** (`Windows/calibrate_static.bat` or `./Linux/calibrate_static.sh`) to manually define the quest text area.

**Q: How do I reset the voice memory?**

* To wipe the saved voice associations for NPCs (resetting who sounds like what), close the program and delete the files whose names start with `npc_memory_` from your user folder (`~/.khazad-voice-tts/` on Linux, or `%USERPROFILE%\.khazad-voice-tts\` on Windows).

**Q: Can I add my own custom voice references?**

* Yes! Use the **OmniVoice Tester & Custom Voice Adder** in the configuration suite. It handles the file placement and transcription for you.
* Your voices are saved in `voices` in your user folder, with one folder per group, such as `elf_male`. Next to each recording is a `.txt` file with what is said in it.

**Q: An NPC has the voice of the wrong race or gender. Can I correct that?**

* Yes. Make a file `npc_manual.csv` in your user folder with one line per NPC, for example `Golodir,Male,Man`. The race is Dwarf, Elf, Hobbit or Man, or Object for a thing that the narrator should read. If the NPC had the narrator voice, that is all. Otherwise remove the NPC from the files whose names start with `npc_memory_`, so it gets a new voice.

**Q: What happens to my own files when I update?**

* Everything of yours is in the user folder: settings, calibration, voices, NPC corrections and voice memory. Updates never touch it.
* Did you use version 3? The first start copies your files from the old install folder. Nothing is deleted there. The old folders `src`, `data`, `templates` and `plugins` are no longer used after that.

**Q: I'm a Windows user and installed via the .exe, where are my files?**

* By default the installer places everything in `C:\Khazad-Voice-TTS`. Desktop shortcuts are created for all launchers and the configuration suite.

---

## Future Roadmap

* ☑️ **Narrator & NPC Voice Splitting**: Intelligent detection to distinguish between spoken dialogue (quoted text) and descriptive text (unquoted).
* ☑️ **Configuration UI & TTS Tester (added in V1.3)**: A user-friendly interface to adjust reading speed, audio quality and testing new Voices
* ☑️ **Windows One-Click Installer (added in V1.4)**: A standalone `.exe` that handles Python, dependencies, and setup automatically
* **Repeat key**: A key to play the previous line again. (Reading and stopping already have a [key you choose](#keys).)
* **Quest History Plugin**: An in-game LOTRO plugin to display the last ~10 narrated quests.

---

## Credits
* **Quest Database:** Built using raw game data provided by the [LOTRO Companion / lotro-data](https://github.com/LotroCompanion/lotro-data) repository.
* **LOTROToSpeech by ils94:** Inspired by the original [LOTROToSpeech](https://github.com/ils94/LOTROToSpeech) project.
* **Kokoro:** Powered by the [Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) model.
* **OmniVoice:** GPU backend powered by [OmniVoice](https://github.com/k2-fsa/OmniVoice) by k2-fsa: 600+ language zero-shot TTS with voice cloning.
* **Qwen3-TTS:** [Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign](https://huggingface.co/Qwen/Qwen3-TTS-12Hz-1.7B-VoiceDesign) model used for creating the .flac reference audio files.
* **XTTS-v2:** [coqui/XTTS-v2](https://huggingface.co/coqui/XTTS-v2) model used to generate the .wav reference audio files using the standard TTS speakers.
* **Voice Reference (Dr John Hall):** "[Voice of Dr John Hall](https://commons.wikimedia.org/wiki/File:Dr_John_Hall_voice.ogg)" by VocalEyes, via Wikimedia Commons. Used under Creative Commons Attribution (CC BY) license. Modified for use as a voice cloning reference.

## Contributions
Want to change something yourself? [CONTRIBUTING.md](CONTRIBUTING.md) shows where each step lives and how to test it.

* **Linux Port:** Thanks to [Marco Di Fresco](https://github.com/marcodifresco) for porting the application to Linux (Bash scripts and cross-platform compatibility).
* **GPU Driver & CUDA Improvements:** Thanks to [cyberox](https://github.com/cyberox) for adding CUDA 12.6 support, improving GPU auto-detection, and modernizing the installer's driver selection across all platforms.
* **Linux Fixes & Improvements:** Thanks to [Jonas-Schoenbach](https://github.com/Jonas-Schoenbach) for desktop file integration, `--python-bin` and `--device` CLI arguments, Tesseract Linux support, and various Linux usability fixes.
