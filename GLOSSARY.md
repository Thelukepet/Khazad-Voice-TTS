# Glossary

| Word | Meaning | Do not say |
|---|---|---|
| Mode | Where the app is used: retail, Echoes or static | profile |
| Retail | The normal LOTRO game. The plugin gives the NPC name | live |
| Echoes | The Echoes of Angmar server. The NPC name is read from the screen | classic, EoA in code |
| Static | Retail with a fixed box on the screen instead of finding the window | manual mode |
| Trigger | What starts a reading: a new NPC in `Script.log`, or the read key | event |
| Game plugin | getNPCName, a small program inside LOTRO that writes the name of the clicked NPC to `Script.log` | addon |
| Mark | `KhazadNPC:`, which the game plugin puts in front of each name | prefix |
| Read key, stop key | The key or mouse button that starts or stops reading | hotkey |
| Quest window | The window in the game with title and text | dialog |
| Template | A small image, such as a corner, used to find the quest window | anchor |
| Scale | How large the game interface is drawn, compared with the shipped templates | zoom |
| Calibration | Taking templates and distances from the user's own screenshot | setup |
| Reading | The result for one screenshot: title, text, NPC, source and score | capture |
| Passage | One text in the quest database, such as the offer or one conversation | segment |
| Source | Where the spoken text came from: database or OCR | origin |
| Engine | What makes the speech: Kokoro (CPU) or OmniVoice (GPU) | backend |
| People | Races that share their voices: man, elf, dwarf or hobbit | |
| Voice group | Voices for one people and gender, such as `dwarf_male` | category |
| Narrator voice | The voice for unknown NPCs, animals and things, and for text outside quotes | default voice |
| Nameplate | The black box with the NPC name on the screen in Echoes | name box |
| Voice memory | The file that remembers which voice an NPC has | NPC memory |
| Voice mix | NPC voice for quoted text, narrator voice for the rest | dual voice |
| Shipped files | Files that come with the app; the app never changes them | embedded resources |
| User folder | `~/.khazad-voice-tts/`, with everything that belongs to the user | data folder |
