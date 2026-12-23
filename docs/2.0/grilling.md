# Grilling: which improvements, and how

Every design question for 2.0, with the answer and the reason. Claude asked and answered them, because Luke asked for
unattended work. IDs such as B1 refer to [AUDIT.md](AUDIT.md).
Answers that only Luke can give are in [decisions-for-luke.md](decisions-for-luke.md).

## Facts measured for this session

| Question | Result |
|---|---|
| Can the template scale be found by trying sizes? | Yes. 16 scales on 8 retail screenshots in 5 shapes: right scale in 39 of 40, including 8 of 8 ultrawide and 8 of 8 unscaled 4K (both made by padding). The miss was a shrunk 1080p image |
| What does a full search cost? | 1.2 s at 1080p, 3.6 s at 1440p, 8 s at 4K, with three searches running at once |
| Which match score separates right from wrong? | Retail: right 93 to 100, wrong at most 43 (24 screenshots). Echoes: right 69, 89 and 94, wrong at most 52 (14 screenshots) |
| Do duplicate titles have clearly different texts? | Mostly. 571 titles hold 5,831 different texts; 120 of those occur with more than one NPC |
| Can the newest torch work with Kokoro? | Yes. Version 2.16 lacks `torch.jit.script`. With a one-line stand-in, Kokoro made speech here on the CPU |
| Which torch exists per graphics choice? | CUDA 12.1 stops at 2.5.1, 12.8 at 2.11.0. 12.6 and CPU both have 2.12.0, the version in `uv.lock` |
| Can the app read without the NLTK download? | No, it stops. It downloads `punkt` but needs `punkt_tab` (new: A9) |
| How big is the download? | Screenshots for testing are 237 MB of what every installer downloads (new: E10) |

## Round 1: the frame

**Q1. Rewrite, or improve step by step?**
Step by step. Recognition already works well in retail (24 of 24 titles). A rewrite would risk that, and nobody here can
test in the live game.

**Q2. Must 2.0 install on top of 3.x?**
Yes. Installer 3.x downloads GitHub `main` when a user presses Update. So `main.py`, its flags, the launcher names and
the dependency list in `pyproject.toml` stay valid.

**Q3. Can an old installer give users a good 2.0?**
Mostly. It copies every top-level folder except `data`, `venv` and `_uv`, and never deletes folders that are gone from
the new version. New shipped files therefore go in a new folder, and the user's old `data/` and `templates/` stay on
disk to be read once. It always installs the newest torch, so the code must also cope with that.

**Q4. Drop any feature?**
No. Everything in the inventory stays. Only code and settings that nothing reads are removed.

**Q5. Keep Voice Lab in Gradio?**
Yes. It works and users know it.

## Round 2: structure

**Q6. Which folder layout?**
One Python package named `khazad` instead of `src`, split by step of the flow:

| Folder | Holds |
|---|---|
| `khazad/app` | command line, menu, wizard, starting a mode, self check |
| `khazad/triggers` | `Script.log` watcher, keys and mouse |
| `khazad/screen` | screenshot, finding the window, calibration |
| `khazad/reading` | OCR, text cleanup, the one reader |
| `khazad/quests` | quest and NPC database |
| `khazad/voices` | choosing and remembering voices, voice library |
| `khazad/speech` | Kokoro, OmniVoice, queue and playback |
| `khazad/lab` | Voice Lab |
| `khazad/settings` | settings, user folder, migration |
| `khazad/assets` | shipped templates, voices and database |

`main.py` stays in the root as a few lines. Reason: the name of a folder tells you which step it is, and the built wheel
becomes complete.

**Q7. Move `src` in one go or keep both for a while?**
One go. It is about 7,000 lines with no outside importers, and tests cover the move.

**Q8. One path from screenshot to text?**
Yes. One `Reader` takes an image and gives back a `Reading`: title, text, NPC, source, score and crops. The narrator,
Voice Lab and the evaluation script all use it. This is also the main place to test.

Settled while building (ticket #6):
- Static mode still followed the setting `quest_window_mode`, as before. Since ticket #11 `--mode` decides.
- The title of a reading is the title in the database, also for Echoes. The OCR readings are kept next to it.
- When no text can be read, Voice Lab says `NO TEXT`. It said `OK` before, although the narrator stays silent.

**Q9. Where do user files live?**
All in `~/.khazad-voice-tts/`: calibration templates, custom voices and an own `npc_manual.csv`, next to the settings
already there. Shipped files are read only.

**Q10. How are existing users moved?**
Once, at the first start, by copying. Nothing is deleted.
- `user_*.png` and `echoes_*.png` from the old `templates/`.
- Voices in the old `data/reference_audio` that were never shipped. A list of all file names ever shipped comes from git.
- Lines in the old `npc_manual.csv` that differ from the shipped file.
- Paths in `config.ini` that point to a default place are dropped. Paths a user chose are kept.

Changed while building (ticket #5):
- The list holds the content of each file as well as its name, so a shipped voice that a user recorded again is kept.
- Old shipped voices are copied too when a remembered NPC or the narrator setting uses them. 89 of the 149 voices of 3.0 are
  no longer shipped. Without this those NPCs would change voice.
- An incomplete set of templates is not copied. 3.x did not use it either.

**Q11. What about the test screenshots?**
They stay in the repo, because they are the only real test inputs. `.gitattributes` keeps them out of the zip that
installers download. The unused notebook and `happy_flow.py` go; git keeps them.

## Round 3: recognition

**Q12. How is the window found on any screen?**
Use the size of the screenshot itself, not the reported screen size. That also removes the possible Windows scaling
fault. Try the last scale that worked, then the scale from the width, then 1.0. Only if those fail, search all scales
once per trigger. Remember the result per screen size.

Added while building ticket #9:
- In retail the search waits for the last look, because the window may still have to open. It is skipped once a window was
  found since the start, so that a click on an NPC without a quest stays cheap. After changing the size of the game
  interface, restart Khazad.
- The saved distances of a calibration are only used together with its templates. 3.x updates deleted the templates and
  left the distances, which then did not belong to the shipped templates.
- With a lowered sensitivity a wrong scale can seem to fit. A find below 70% only counts after a search found nothing better.
- Own templates that fit for less than 70% give way to shipped ones that fit for 70% or more at a known scale.
- Saved distances are no longer scaled with the screen, because the own templates are not scaled either.
- Screenshot calibration uses the same way to find the scale.

**Q13. Do calibrated templates still win?**
Yes. They are the user's own choice. The search is used when they do not match.

**Q14. What if many quests share a title?**
Compare the text with every quest of that title and take the best. If two are equal, prefer the one with the NPC the
player clicked.

**Q15. When is database text trusted?**
Retail from 60%, Echoes from 85%. Retail has a wide gap between 43 and 93, so 60 loses nothing. Echoes has its own
wording: a passage at 69% is the right one but reads differently from the screen. There the OCR text is spoken.

Settled while building Q14 and Q15 (ticket #7):
- An Echoes text between 60% and 85% still tells who speaks, when the nameplate could not be read.
- With equal texts, a nameplate that is misread a little ("Dor" for "Dori") still counts as the clicked NPC.
- With equal texts of several NPCs, when none of them was clicked, the clicked NPC speaks and not a random one of them.
- Titles that differ only in punctuation are compared together too, because OCR loses punctuation.

**Q16. Echoes junk such as `1h ia,`?**
Remove a short run of junk before the first quote mark, and objective text after the last one. Only for Echoes, checked
against all 14 screenshots.

**Q17. "Ore" or "Orc"?**
In the database "Orc" appears in 2,093 texts and "Ore" in 10. Keep the correction, except next to mining words such as
"piece of". The fixes for `'T`, `'l` and `1` apply only where the result is a word.

**Q18. Choices such as `${PLAYER:lady[f]|fellow}`?**
Add an optional gender to the character settings. When empty, use the form without a mark, as the game text does.

**Q19. What if NLTK data is missing?**
Fetch the right file. If that fails, split sentences with a simple rule and keep reading.

Settled while building Q16 to Q19 (ticket #8):
- The word on the screen decides between two forms, as it already did for the player's name. The gender in the settings is
  used when OCR did not read that word. So a second character of the other gender also hears the right word.
- Some of these texts depend on race. They work the same way, with the race from the wizard.
- The objective in Echoes is found by its place and its missing full stop, not only by the last quote mark. OCR reads that
  mark as `!` in three of the screenshots.
- The junk rule also runs in retail. It replaces an older rule there that could remove good words.
- A loose `1` becomes `I` only before or after words that go with "I". Else it is a number.
- The download of the sentence data gets 10 seconds at most, and is only tried when the data is missing.

## Round 4: triggers and keys

**Q20. Keys (wish #46)?**
Three settings: read key, stop key (F12), and automatic reading on or off. Defaults equal today's behaviour. In retail
the read key starts empty, so nobody's middle click changes meaning.

**Q21. What happens to a trigger key chosen in static calibration?**
It starts working, because the user chose it.

**Q22. Does `--mode` decide the detection?**
Yes, always. Calibrating static mode no longer changes retail.

**Q23. Quest window opens late (C8)?**
Look for 10 seconds instead of 3, and stop when a newer NPC is clicked. Follow-up quests in the same window use the read
key. Reading those automatically could speak at the wrong moment, and that cannot be tested here.

**Added in ticket #11:**
- Each mode has its own read key. With one key for all, a key chosen for static would also change Echoes, or start working
  in retail for people who never asked for it.
- Retail without automatic reading and without a read key could do nothing, so the middle mouse button reads then.
- The left mouse button cannot be chosen: every click in the game would start a reading. Version 3 also turned it into the
  middle button. Ctrl, Shift and Alt cannot be chosen either.
- Names of keys are typed, not picked from a list. A Gradio list completes the letter `t` to the first name with a t in it.
- A keyboard key counts when it is released, as F12 did.
- The search over all interface sizes is on the third look, 3 seconds after the click, once per click. With an interface
  size that was never found before, a window that opens later is missed. The read key does search, and then the size is known.
- A stop or a newer click also counts while the screenshot is being recognized. Before, the text was still spoken.
- The pause of 2 seconds after a stop is gone, because it swallowed the read key without a word. The same NPC still does not
  start again within 2 seconds, which is what the pause was for: a plugin before 0.2 writes the name again when you click away.

**Q24. Triggers that arrive during speech?**
Keep only the newest. Speech is not interrupted, as today.

**Q25. Chat and repeats in `Script.log` (C7)?**
The plugin writes only when there is a target, and marks its lines. The app accepts old unmarked lines until it sees a
marked one. An installed older plugin is updated at start; only our own two files are touched.

**Q26. The watcher?**
Check 5 times per second, and start again from the top when the file gets shorter.

**Added in ticket #10:**
- The file is also read from the top when it was replaced by one that is as long or longer.
- A last line without a line end counts after 0.2 s without change. How the game ends its lines cannot be checked here.
- The plugin goes in the folder that holds `Script.log`, so both always belong to the same game. An outdated path in the
  settings gives way to the Documents folder that Windows reports.
- Known and left: when the log is cleared and gets exactly the same single name within 0.2 s, that click is missed. File
  times could show it, but they may also change without a new line, and then an old name would be read again.
- Only an older version is replaced. A newer or unknown plugin stays.

## Round 5: voices and speech

**Q27. NPCs with the narrator voice on GPU (B7)?**
One table maps every race name to a voice group, shared by both engines. `Men`, `Race of Man`, `Rohirrim` and
`Beorning` become man, `Zhélruka` dwarf, and so on. Animals and spirits keep the narrator. Spelling faults in gender are
mapped too.

Added in ticket #12:
- Beings that speak like people but have no voices of their own, such as ents, orcs, Gandalf (Maia) and the dead, use the
  voices for men. Kokoro did that already. So "spirits" in the answer above no longer holds; animals, monsters and things
  do keep the narrator, now with Kokoro too.
- A voice group that the user made for exactly one race, such as `high_elf_male`, goes before the table.
- The table is in `khazad/voices/peoples.py`. A test fails when the database gets a race that is not in it.
- A remembered narrator voice is looked up again in the database, so a correction in `npc_manual.csv` works for it too.

**Q28. And NPCs already remembered as narrator?**
They get a new voice once, if the table now knows their race. All other remembered voices stay.

**Q29. Unknown NPCs?**
Speak with the narrator voice, but do not store that. A later database fix then works.

**Q30. Kokoro voices in the OmniVoice file (B8)?**
Move them to the Kokoro file at the first start. Voices that were overwritten cannot be restored.

**Q31. What if making speech fails?**
Skip that sentence, show a clear message, and go on. Three failures in a row stop the reading. The program never waits
forever and never closes without a message.

**Q32. How is torch 2.16 handled?**
Add the stand-in for `torch.jit.script` only when it is missing. New installers use fixed versions, so they do not need it.

## Round 6: install

**Q33. Which versions?**
The direct packages get exact versions in `pyproject.toml`, including the spaCy language model as a download link. The
3.x installer reads that list too. New installers also use a list of all indirect packages, exported from `uv.lock`.

**Q34. Which torch per graphics choice?**
2.5.1 for CUDA 12.1, 2.12.0 for 12.6, 2.11.0 for 12.8, 2.12.0 for CPU. The first and third are what users get today.

**Update, ticket #15.** What the work showed:
- `torchcodec` is not in the table but gone. No Windows version fits torch 2.5.1. Khazad does not use it, and where the
  libraries of FFmpeg are missing it stops transcription. Without it, transcription works.
- `kernels` is fixed as well. The 3.x installer first takes the newest packages for OmniVoice. Its newer `kernels` stayed
  behind, and then Kokoro could not start. `pip check` does not see this.
- `triton` is in the table, because on Linux each torch wants its own version.
- The 3.x installer still puts the newest torch on top. We cannot change that from here. Kokoro speaks with it (2.16).
- Python must be older than 3.13, because Kokoro 0.9.4 does not support newer versions.

**Q35. Three installers or one?**
One list of install steps in Python, used by the `.exe`, `install.bat` and `install.sh`. They only differ in how they
ask questions. Each step says whether it failed, and required steps stop the install.

**Update, ticket #16.** What the work showed:
- The `.exe` runs `installer/steps.py` of the version that it downloaded, not a copy inside itself. So an old `.exe` also
  installs a later version in the right way.
- For every driver from 570 the old `.exe` suggested CUDA 12.8. Torch for 12.8 no longer supports the GTX 10 series, the card
  of GitHub #37. Now 12.8 is only suggested for the RTX 50 series, and 12.6 for other cards with driver 560 or newer.
- An update keeps the earlier graphics choice. It used to take the suggestion again, also for a player who chose the CPU.
  Only a choice that does not work on the card is replaced, such as CUDA 12.8 on a GTX 1070.
- A first installation refuses a folder with other files. It replaced folders with the same names, such as `docs`.
- Git is no longer required, because nothing uses it.
- The command `khazad` is now installed as a link to the folder (`pip install -e`). It used to be a copy that got old.

**Q36. How do we know an install works?**
`main.py --check` tests Tesseract, the database, templates and packages, and makes one spoken sentence. Installers run
it at the end and only then say "complete". Users can paste its output in an issue.

**Q37. Defender (#48)?**
Check downloads against a known checksum where the source publishes one, and publish a checksum with the release.
Ticket #16: uv has a fixed version and checksum. GitHub publishes none for the zip of the source code.
Signing is Luke's decision.

## Round 7: safety and order

**Q38. How are user files written?**
To a temporary file first, then swapped. A broken file is kept as a copy with a warning, not treated as empty.

**Q39. How is this tested without a game?**
Tests drive the app from a trigger to a fake speaker, with real screenshots and a fake voice. They run in a temporary
home folder, so a developer's own settings stay untouched.

**Q40. In which order?**
Tests first, then the move, then safe files, then recognition, triggers, voices and speech, then install, then cleanup.
Each ticket leaves a working app.

**Q41. Version number, licence, signing, git history?**
For Luke. Until then nothing changes there.

## Frontier

Empty. Not included on purpose: AppImage (#30), lower voices for Kokoro (#45, voices have no pitch setting), automatic
follow-up quests (Q23), and replacing Tesseract or the voice engines.
