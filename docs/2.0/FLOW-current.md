# Old flow (version 3.1, the baseline)

How Khazad worked before 2.0, from start to sound. Red steps have a known fault; the ID points to [AUDIT.md](AUDIT.md).
The new flow is in [FLOW-new.md](FLOW-new.md).

## 1. Overview

```mermaid
flowchart LR
  A["Start<br/>shortcut, .bat, .sh, menu"] --> B["Load<br/>database and voice engine"]
  B --> C["Trigger<br/>NPC in log or middle click"]
  C --> D["Take screenshot"]
  D --> E["Find quest window"]
  E --> F["Read title and text<br/>(Tesseract OCR)"]
  F --> G["Look up clean text<br/>in quest database"]
  G --> H["Choose voice<br/>for this NPC"]
  H --> I["Make speech<br/>Kokoro or OmniVoice"]
  I --> J["Play sound<br/>F12 stops"]
```

## 2. Install

Three separate installers do the same work in different ways.

```mermaid
flowchart LR
  A["Setup.exe"] --> D["Python environment"]
  B["install.bat"] --> D
  C["install.sh"] --> D
  D --> E["Newest packages,<br/>uv.lock ignored (A2)"]
  E --> F["PyTorch for the<br/>chosen CUDA version"]
  F --> G["NLTK data, FFmpeg"]
  G --> H["Says complete,<br/>even after errors (A4)"]
  classDef bad fill:#ffe0e0,stroke:#d05050,color:#000
  class E,H bad
```

Pressing Update in `Setup.exe` replaces everything except `venv` and `data`. That deletes calibration templates (D1) and
keeps old voices and database (D2).

## 3. Start

```mermaid
flowchart LR
  A["main.py"] --> B{"--mode given?"}
  B -- "no, first time" --> C["Setup wizard"]
  B -- "no, later" --> D["Menu, 9 choices"]
  B -- "yes" --> E["Ask character name<br/>if unknown"]
  D --> E
  C --> F["EngineStartup"]
  E --> F
  F --> G["Open quest database"]
  G --> H{"CPU or GPU"}
  H -- "CPU" --> I["Kokoro<br/>can close the program (A1)"]
  H -- "GPU" --> J["OmniVoice"]
  J -- "fails" --> I
  I --> K["Chosen mode runs<br/>until Ctrl+C"]
  J --> K
  classDef bad fill:#ffe0e0,stroke:#d05050,color:#000
  class I bad
```

## 4. Trigger and capture

```mermaid
flowchart LR
  subgraph R["Retail"]
    R1["Plugin writes NPC<br/>to Script.log"] --> R2["Watcher reads line<br/>busy loop (C5, C6)"]
    R2 --> R3["Up to 3 screenshots<br/>in 3 seconds (C8)"]
  end
  subgraph S["Static"]
    S1["Middle click,<br/>chosen key ignored (C4)"] --> S2["One screenshot"]
    S3["Script.log gives<br/>NPC name only"] --> S2
  end
  subgraph X["Echoes of Angmar"]
    X1["Middle click"] --> X2["One screenshot"]
  end
  R3 --> Z["Find quest window"]
  S2 --> Z
  X2 --> Z
  classDef bad fill:#ffe0e0,stroke:#d05050,color:#000
  class R2,R3,S1 bad
```

## 5. Find the quest window

```mermaid
flowchart LR
  A["Screenshot"] --> B{"Mode"}
  B -- "retail or static" --> C{"quest_window_mode<br/>in config.ini (C3)"}
  C -- "static" --> D["Fixed box"]
  C -- "auto" --> E["Scale templates by<br/>screen width (C1, C2)"]
  E --> F["Match leaves, corner,<br/>crossing, filter icon"]
  F --> G["Title image<br/>and text image"]
  D --> H["Text image only"]
  B -- "echoes" --> I["Match 2 plants<br/>and 2 corners"]
  I --> J["Title, text and<br/>fixed NPC name box"]
  F -- "not found" --> K["Retail: try again<br/>or skip"]
  classDef bad fill:#ffe0e0,stroke:#d05050,color:#000
  class C,E bad
```

Calibration from a screenshot replaces the shipped templates with crops of the user's own screen and saves a layout file.

## 6. From image to text

```mermaid
flowchart LR
  A["Title image"] --> B["OCR in 4 colour passes<br/>(Echoes engine: 1 pass)"]
  B --> C["Find quest by title<br/>736 unreachable (B1)"]
  D["Text image"] --> E["OCR and cleanup (B3, B5)"]
  C --> F{"Best text part<br/>50% alike? (B2)"}
  E --> F
  F -- "yes" --> G["Database text<br/>markup may remain (B4, B6)"]
  F -- "no" --> H["OCR text"]
  G --> I["Split in sentences"]
  H --> I
  classDef bad fill:#ffe0e0,stroke:#d05050,color:#000
  class C,E,F,G bad
```

This path is written four times: retail engine, Echoes engine, Voice Lab tester and evaluation script (E3). Ticket #6 made it one path, with four colour passes for Echoes too.

## 7. Choose the voice

```mermaid
flowchart LR
  A["NPC name<br/>database, else log or OCR"] --> B{"Known in<br/>voice memory?"}
  B -- "yes, voice exists" --> G["Same voice as before"]
  B -- "no" --> C["Look up race and gender<br/>manual, exact, fuzzy"]
  C -- "found" --> D["Random voice for<br/>race and gender (B7)"]
  C -- "not found" --> E["Narrator voice"]
  D --> F["Save in voice memory<br/>wrong file for Kokoro (B8)"]
  E --> F
  F --> G
  classDef bad fill:#ffe0e0,stroke:#d05050,color:#000
  class D,F bad
```

## 8. Speak

```mermaid
flowchart LR
  A["Sentences"] --> B{"Voice mix on?"}
  B -- "no" --> C["All in NPC voice"]
  B -- "yes" --> D["Quoted: NPC voice<br/>other: narrator voice"]
  C --> E["Producer thread<br/>makes audio (A5, A6)"]
  D --> E
  E --> F["Queue"]
  F --> G["Player<br/>volume and playback"]
  H["F12"] --> I["Empty queue, stop sound,<br/>2 second pause"]
  I --> G
  classDef bad fill:#ffe0e0,stroke:#d05050,color:#000
  class E bad
```

## 9. Voice Lab

```mermaid
flowchart LR
  A["Voice Lab<br/>in the browser"] --> B["Guided Setup<br/>retail only (D6)"]
  A --> C["Configuration"]
  A --> D["OmniVoice tester<br/>and custom voices"]
  A --> E["Screenshot Tester<br/>and calibration"]
  B --> F["config.ini"]
  C --> F
  D --> G["data/reference_audio<br/>in the install folder"]
  E --> H["layout file in user folder"]
  E --> I["templates in the<br/>install folder (D1)"]
  classDef bad fill:#ffe0e0,stroke:#d05050,color:#000
  class B,I bad
```

## Which file does what

These are the files of the baseline, on branch `main`. Ticket #3 moved them. The right column shows where the code is now.

| Step | Files | Now |
|---|---|---|
| Install | `installer/setup.py`, `Windows/install.bat`, `Linux/install.sh` | the same |
| Start | `main.py`, `src/wizard.py`, `src/engine_startup.py` | `khazad/app/`, `main.py` |
| Trigger and capture | `src/engine_startup.py`, `src/utils.py`, `plugins/Dt192/` | `khazad/triggers/`, `khazad/screen/grab.py`, `khazad/assets/plugins/Dt192/` |
| Find the window | `src/utils.py`, `src/auto_calibrate.py`, `src/calibrate_static.py` | `khazad/screen/` |
| Image to text | `src/ocr.py`, `src/db_sqlite.py`, `src/engine.py` | `khazad/reading/`, `khazad/quests/` |
| Voice | `src/engine.py`, `src/tts/` | `khazad/voices/` |
| Speak | `src/engine.py`, `src/audio.py` | `khazad/speech/` |
| Voice Lab | `src/voice_lab/` | `khazad/lab/` |
