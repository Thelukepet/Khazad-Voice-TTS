# Spec: Khazad Voice TTS 2.0

Published as issue #1. Tickets: [TICKETS.md](TICKETS.md).

## Problem Statement

Players install Khazad and it closes without a message, or stays silent. On an ultrawide or unscaled 4K screen the quest
window is not found. Some quests are read with the wrong text, many NPCs sound like the narrator, and CPU voices change
at every start. Updating can delete the player's calibration.

For the maintainer, one file holds nine subjects, the same recognition code exists four times, and the tests write into
his own settings.

## Solution

2.0 keeps every feature and installs on top of 3.x. It installs fixed versions, checks itself and says what is wrong. It
finds the quest window on any screen size, picks the right quest, and gives each NPC a fitting voice that stays. All
files of the user are in one folder that updates never touch. The code follows the steps from trigger to sound.

```mermaid
flowchart LR
  A["Trigger<br/>new NPC or read key"] --> B["Screenshot"]
  B --> C["Reader<br/>one path for all"]
  C --> D["Find window<br/>on any scale"]
  D --> E["OCR and cleanup"]
  E --> F["Match with all quests<br/>of that title"]
  F --> G["Reading<br/>title, text, NPC, source"]
  G --> H["Choose voice<br/>one race table"]
  H --> I["Speak<br/>errors are shown"]
  C -. "same code" .-> J["Voice Lab tester<br/>and evaluation"]
  classDef new fill:#dff5e1,stroke:#3c9a50,color:#000
  class A,C,D,E,F,G,H,I,J new
```

Green steps change in 2.0.

## User Stories

### Install and update

1. As a new player, I want the installer to use versions that are known to work together, so that the app starts the first time.
2. As a new player, I want the installer to stop and tell me when a required step fails, so that I do not think it is ready.
3. As a new player, I want the installer to test one spoken sentence at the end, so that I know it works.
4. As a CPU player, I want the language model for Kokoro to be installed for me, so that the app does not close at the start.
5. As a player with an NVIDIA card, I want a torch version that fits my CUDA choice, so that voice cloning works.
6. As a Linux player, I want the same install steps as on Windows, so that I get the same result.
7. As a 3.x player, I want to press Update in my old installer and get a working 2.0, so that I need no reinstall.
8. As a 3.x player, I want my shortcuts and launchers to keep working, so that nothing changes for me.
9. As a player with a slow connection, I want a download without test screenshots, so that it is much smaller.
10. As a careful player, I want a checksum with each release, so that I can check the file.

### Settings and own files

11. As a 3.x player, I want my settings, calibration, voices and NPC corrections to be taken over, so that I need not redo them.
12. As a player, I want an update to leave my own files alone, so that I never lose them.
13. As a player, I want updates to bring new voices and database fixes, so that the app improves.
14. As a player, I want to move the install folder, so that the app still finds its files.
15. As a player, I want a crash while saving not to break my settings, so that I do not start over.
16. As a Voice Lab user, I want saving one page to leave the values of other pages alone, so that nothing is undone.

### Recognition

17. As an ultrawide player, I want the quest window to be found, so that I can use automatic mode.
18. As a 4K player, with or without a larger interface, I want the quest window to be found.
19. As a player who calibrated, I want my own templates to be used first, so that my result stays the same.
20. As a player, I want a quest that shares its title with others to be read with the right text.
21. As an Echoes player, I want to hear the words on my screen, so that text and voice agree.
22. As an Echoes player, I want no junk before the text and no objective text after it.
23. As a player, I want no colour codes or `${...}` codes to be spoken.
24. As a player, I want real ore to stay ore and orcs to stay orcs.
25. As a player, I want to be addressed in the right form when I give my character's gender.
26. As a player without internet, I want reading to keep working after the first start.

### Triggers and keys

27. As a retail player, I want reading to start by itself when I click an NPC, as today.
28. As a retail player, I want to turn automatic reading off, so that I decide when it reads.
29. As a player, I want to choose the read key and the stop key.
30. As a static player, I want the key I chose in calibration to work.
31. As a player, I want retail mode to work normally after I tried static mode.
32. As a player with a slow PC, I want reading to start when the quest window opens a few seconds late.
33. As a player, I want chat and lost targets not to start a reading.
34. As a player, I want the app to keep working when `Script.log` is cleared.
35. As a player, I want the app to use almost no processor time while it waits.
36. As a player who clicks several NPCs, I want only the newest to be read next.
37. As a player, I want the app to remember CPU or GPU as the suggested choice.

### Voices and speech

38. As a GPU player, I want men, Rohirrim and Beornings to have a fitting voice instead of the narrator.
39. As a CPU player, I want an NPC to keep its voice after a restart.
40. As a player who uses both engines, I want each to remember its own voices.
41. As a player, I want an unknown NPC to get a real voice once the database knows it.
42. As a player, I want a clear message when speech fails, and the next sentence to go on.
43. As a player, I want F12 to stop at once, as today.
44. As a GPU player with a problem, I want the app to go on with the CPU voice and say so.

### Maintenance

45. As the maintainer, I want folders named after the steps of the flow, so that I find code quickly.
46. As the maintainer, I want one path from screenshot to text, so that Voice Lab shows what the narrator does.
47. As the maintainer, I want tests that never touch my own settings.
48. As the maintainer, I want tests that go from a trigger to a fake speaker, so that a broken step is seen.
49. As the maintainer, I want users to paste one check report in an issue, so that I can see their problem.
50. As the maintainer, I want to read back every improvement with its proof.

## Implementation Decisions

- One package named after the app replaces `src`. Its folders follow the flow: app, triggers, screen, reading, quests,
  voices, speech, lab, settings, assets. A short start script stays in the root.
- Contracts with installed 3.x copies: the start script and its flags, launcher names, and the dependency list in the
  project file. Shipped files get a new folder, because old installers never replace the old data folder.
- A `Reader` takes a screenshot and a mode, and returns a `Reading` with title, text, NPC, source, score and crops. The
  narrator, Voice Lab and evaluation use only this.
- Window detection uses the size of the screenshot. It tries the last good scale, the width scale and 1.0, then searches
  all scales once. The found scale is stored per screen size.
- Quest matching compares the text with all quests of the title. Ties go to the clicked NPC. Limits: 60% retail, 85%
  Echoes.
- `--mode` alone decides how the window is found.
- New settings: read key, stop key, automatic reading, character gender. Defaults keep today's behaviour.
- The plugin marks its lines and writes only when there is a target. The app also accepts unmarked lines.
- One table maps race and gender names to a voice group, for both engines.
- Voice memory holds only real choices and is separate per engine. Old mixed files are split once.
- User files are written to a temporary file and swapped. Broken files are kept as a copy.
- Migration copies and never deletes. It runs once and can safely run again.
- Direct packages get exact versions, including the spaCy language model. New installers also fix indirect packages.
  Torch: 2.5.1 for CUDA 12.1, 2.12.0 for 12.6 and CPU, 2.11.0 for 12.8.
- When torch no longer has `torch.jit.script`, the app adds a stand-in before loading Kokoro.
- One list of install steps serves the Windows program and both scripts.
- A check command tests all parts, speaks one sentence, and returns an error code.

## Testing Decisions

A good test looks at what comes out, not at how it is made.

Two places to test, both as high as possible:

1. **The app**: start it with arguments, a temporary home folder, a trigger, a screenshot, a fake voice and a fake
   speaker. Check what is spoken, in which voice, and what is saved.
2. **The reader**: a real screenshot in, a reading out. The 38 screenshots with known titles are the reference. The
   padded ultrawide and 4K versions are made in the test.

Install steps are tested with a fake command runner. Migration is tested with a copy of a 3.x folder layout.
Existing examples: the voice memory, wizard and calibration tests. The baseline numbers in `AUDIT.md` may not get worse.

Not testable here: Windows, a GPU, the live game. Each ticket adds its steps to `NOT-VERIFIED.md`.

## Out of Scope

- Other OCR or speech engines, and a new interface for Voice Lab.
- AppImage, signing, licence, version number and git history.
- Reading follow-up quests automatically.
- Lower or older Kokoro voices.
- Any change on GitHub.

## Further Notes

Decisions with reasons: `docs/2.0/grilling.md`. What must keep working: `docs/2.0/feature-inventory.md`.
Known faults with IDs: `docs/2.0/AUDIT.md`. Open choices for Luke: `docs/2.0/decisions-for-luke.md`.
