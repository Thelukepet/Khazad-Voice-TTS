# New flow (2.0)

How Khazad works now, from start to sound. **Yellow steps are new or changed.** Codes such as A1 are faults from
[AUDIT.md](AUDIT.md) that the step solves. Compare each section with the same number in [FLOW-current.md](FLOW-current.md),
which shows version 3.1.

## 1. Overview

```mermaid
flowchart LR
  A["Start<br/>shortcut, .bat, .sh, menu"] --> B["Load<br/>database and voice engine"]
  B --> C["Trigger<br/>NPC in log, or your read key"]
  C --> D["Take screenshot"]
  D --> E["Find quest window<br/>at any size"]
  E --> F["Read title and text<br/>(Tesseract OCR)"]
  F --> G["Look up clean text<br/>in all quests with that title"]
  G --> H["Choose voice<br/>for this NPC"]
  H --> I["Make speech<br/>Kokoro or OmniVoice"]
  I --> J["Play sound<br/>your stop key stops"]
  I -- "error" --> K["Say what failed<br/>and go on"]
  classDef new fill:#fff3d0,stroke:#e0b040,color:#000
  class C,E,F,G,H,I,J,K new
```

The steps are the same as before. What happens inside them changed.

## 2. Install

Three installers, one list of steps.

```mermaid
flowchart LR
  A["Setup.exe"] --> P["bootstrap.py<br/>uv, Python, Khazad"]
  P --> D["steps.py<br/>one list of steps"]
  B["install.bat"] --> D
  C["install.sh"] --> D
  D --> E["PyTorch for the<br/>graphics card"]
  E --> F["Tested versions of<br/>all packages (A2, A3)"]
  F --> G["Sentence data<br/>and shortcuts"]
  G --> H["Check: test every part,<br/>speak one sentence"]
  H -- "works" --> I["Says complete"]
  H -- "problem" --> J["Says what to do"]
  E -- "fails" --> K["Stops with<br/>a message (A4)"]
  F -- "fails" --> K
  classDef new fill:#fff3d0,stroke:#e0b040,color:#000
  class P,D,E,F,H,J,K new
```

## 3. Start

```mermaid
flowchart LR
  A["main.py"] --> M["First start of 2.0:<br/>copy your 3.x files (D1 to D3)"]
  M --> B{"--mode given?"}
  B -- "no, first time" --> C["Setup wizard"]
  B -- "no, later" --> D["Menu, 10 choices<br/>10 = Check Khazad"]
  B -- "yes" --> E["Ask character name<br/>if unknown"]
  D --> E
  C --> H{"CPU or GPU<br/>suggests your last choice"}
  E --> H
  H -- "CPU" --> I["Kokoro<br/>says how to repair itself (A1)"]
  H -- "GPU" --> J["OmniVoice"]
  J -- "fails" --> L["Kokoro takes over<br/>and tells you why"]
  I --> K["One routine runs<br/>every mode (E5)"]
  J --> K
  L --> K
  classDef new fill:#fff3d0,stroke:#e0b040,color:#000
  class M,D,H,I,L,K new
```

`main.py --check` skips all of this. It also works when packages are missing.

## 4. Trigger and capture

```mermaid
flowchart LR
  subgraph R["Retail"]
    R1["Plugin marks<br/>each NPC (C7)"] --> R2["Watcher looks 5 times<br/>per second (C5, C6)"]
    R2 --> R3["Up to 10 screenshots<br/>in 10 seconds (C8)"]
    R4["Your read key<br/>optional"] --> R5["One screenshot"]
  end
  subgraph S["Static"]
    S1["Your read key<br/>standard: middle click (C4)"] --> S2["One screenshot"]
    S3["Script.log gives<br/>NPC name only"] --> S2
  end
  subgraph X["Echoes of Angmar"]
    X1["Your read key<br/>standard: middle click"] --> X2["One screenshot"]
  end
  R3 --> Z["Find quest window"]
  R5 --> Z
  S2 --> Z
  X2 --> Z
  classDef new fill:#fff3d0,stroke:#e0b040,color:#000
  class R1,R2,R3,R4,R5,S1,X1 new
```

Only the newest trigger waits. A newer click or the stop key also ends a search that is still running.

## 5. Find the quest window

```mermaid
flowchart LR
  A["Screenshot<br/>its own size counts"] --> B{"Mode<br/>only this decides (C3)"}
  B -- "static" --> C["Your fixed box"]
  B -- "retail, Echoes" --> D{"Your calibrated<br/>templates fit?"}
  D -- "yes" --> H["Cut out title, text<br/>and in Echoes the name"]
  D -- "no" --> E["Try sizes: the last that worked,<br/>from the width, and 1.0"]
  E -- "found" --> H
  E -- "not found" --> F["Search 20 sizes<br/>(C1, C2)"]
  F -- "found" --> G["Remember it for<br/>this screen"]
  G --> H
  F -- "not found" --> I["Retail looks again.<br/>Others give a message"]
  C --> T["Text only"]
  classDef new fill:#fff3d0,stroke:#e0b040,color:#000
  class A,B,D,E,F,G,I new
```

The sensitivity setting now also works in Echoes (C9). Calibrating from a screenshot searches in the same way.

## 6. From image to text

```mermaid
flowchart LR
  A["Title image"] --> B["OCR in 4 colour passes<br/>also in Echoes"]
  B --> C["All quests with<br/>this title (B1)"]
  D["Text image"] --> E["OCR"]
  E --> F["Remove icon and<br/>Echoes objective (B3)"]
  F --> G["Correct only words that<br/>are really misread (B5)"]
  C --> H{"Best text fits?<br/>retail 60%, Echoes 85% (B2)"}
  G --> H
  H -- "yes" --> I["Database text, no codes,<br/>right word for you (B4, B6)"]
  H -- "no" --> J["OCR text"]
  I --> K["Split in sentences<br/>also without internet (A9)"]
  J --> K
  classDef new fill:#fff3d0,stroke:#e0b040,color:#000
  class B,C,F,G,H,I,K new
```

This path is now written once, in `khazad/reading/reader.py`. The narrator, Voice Lab and the evaluation all use it (E3).

## 7. Choose the voice

```mermaid
flowchart LR
  A["NPC name<br/>database, else log or OCR"] --> N{"Is there<br/>a name?"}
  N -- "no" --> E["Narrator voice<br/>not remembered (B10, B11)"]
  N -- "yes" --> B{"Own voice in memory<br/>of this engine? (B8)"}
  B -- "yes" --> G["Same voice as before"]
  B -- "no" --> C["Look up race and gender<br/>your corrections first"]
  C -- "not found" --> E
  C -- "found" --> T["One table of peoples<br/>for both engines (B7)"]
  T -- "people" --> D["Random voice for race<br/>and gender, remembered"]
  T -- "animal or thing" --> R["Narrator voice"]
  classDef new fill:#fff3d0,stroke:#e0b040,color:#000
  class N,E,B,C,T,R new
```

An NPC that 3.x remembered with the narrator voice gets a voice of its own once, when the table has one for it.

## 8. Speak

```mermaid
flowchart LR
  A["Sentences"] --> B{"Voice mix on?"}
  B -- "no" --> C["All in NPC voice"]
  B -- "yes" --> D["Quoted: NPC voice<br/>other: narrator voice"]
  C --> E["Make audio in<br/>its own thread"]
  D --> E
  E --> F{"Is there sound?"}
  F -- "yes" --> G["Play it"]
  F -- "error or silence" --> M["Say which sentence<br/>and why (A5, A6)"]
  M --> N["Next sentence. After 3 in a<br/>row, skip the rest"]
  E -- "busy over 120 s" --> H["Say so and<br/>skip the rest"]
  K["Your stop key"] --> S["Silence at once.<br/>You can read again directly"]
  classDef new fill:#fff3d0,stroke:#e0b040,color:#000
  class F,M,N,H,K,S new
```

## 9. Voice Lab

```mermaid
flowchart LR
  A["Voice Lab<br/>in the browser"] --> B["Guided Setup"]
  A --> C["Configuration<br/>also keys and gender"]
  A --> D["OmniVoice tester<br/>and custom voices"]
  A --> E["Screenshot Tester<br/>shows what is spoken"]
  B --> F["Saves only what<br/>you changed (D6)"]
  C --> F
  F --> U["Your user folder"]
  D --> U
  E -- "calibrate" --> U
  classDef new fill:#fff3d0,stroke:#e0b040,color:#000
  class C,E,F,U new
```

## 10. Your own files and updates

This part did not exist before: 3.x kept your files between its own.

```mermaid
flowchart LR
  subgraph I["Install folder: replaced by an update"]
    A["khazad/assets<br/>database, voices,<br/>templates, plugin"]
  end
  subgraph U["User folder: never touched by an update"]
    B["Settings, calibration,<br/>own voices, corrections,<br/>voice memory"]
  end
  O["Old data/ and templates/<br/>of 3.x"] -- "copied once,<br/>nothing deleted" --> B
  A --> K["Khazad"]
  B -- "yours goes first" --> K
  K --> S["Save: write a new file,<br/>then swap it (D4)"]
  S --> B
  classDef new fill:#fff3d0,stroke:#e0b040,color:#000
  class A,B,O,S new
```

The user folder is `~/.khazad-voice-tts`, on Windows `%USERPROFILE%\.khazad-voice-tts`. The place is the same as in 3.x.

## Which file does what

| Step | Files |
|---|---|
| Install | `installer/steps.py`, `versions.py`, `graphics.py`. Only for the `.exe`: `setup.py`, `bootstrap.py` |
| Start | `main.py`, `khazad/app/command_line.py`, `wizard.py`, `self_check.py` |
| Run a mode | `khazad/app/modes.py` waits for a trigger, `narrator.py` runs the steps after the screenshot |
| Trigger | `khazad/triggers/` |
| Find the window | `khazad/screen/` |
| Image to text | `khazad/reading/`, `khazad/quests/` |
| Voice | `khazad/voices/` |
| Speak | `khazad/speech/` |
| Voice Lab | `khazad/lab/` |
| Settings and your files | `khazad/settings/` |

[CONTRIBUTING.md](../../CONTRIBUTING.md) says where to start reading in each folder, and which tests belong to it.
