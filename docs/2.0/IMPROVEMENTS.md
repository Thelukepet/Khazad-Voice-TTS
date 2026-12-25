# Improvements in 2.0

What was wrong in version 3.1, what changed, and the proof. The pictures of the flow are in [FLOW-new.md](FLOW-new.md).
The check pages (`checks/*.html`) show old and new next to each other. Download one and open it in a browser.

**Read this first:** everything here ran on Linux, without a graphics card, speakers or the game. What still needs your
machine is in [NOT-VERIFIED.md](NOT-VERIFIED.md). [PARITY.md](PARITY.md) shows that no feature is lost, and
[MIGRATION.md](MIGRATION.md) what happens at an update. Codes such as B1 are faults in [AUDIT.md](AUDIT.md).

## The main numbers

| | 3.1 | 2.0 |
|---|---|---|
| Quests that can be found | 14,238 | 14,974 |
| Quest window found on ultrawide, border added to 38 screenshots | 0 | 38 |
| Echoes screenshots with junk or an objective in the speech | 12 of 14 | 0 of 14 |
| NPCs with the narrator voice, GPU | 2,216 | 121, on purpose |
| Processor use while waiting, of one core | 99.97% | 0.05% |
| Download | 369 MB | 124 MB |
| Tests | 151 | 874 |

## Installing and starting

### Versions that work together (A2, A3)
- **Problem:** the installers took the newest packages of that day. Sometimes those did not work together, and Khazad did not start (GitHub #42, probably #47).
- **Changed:** every package has a tested version. The English language model of Kokoro is in the list, so Khazad no longer closes because it is missing.
- **Evidence:** new environments speak a sentence with Kokoro, with three versions of torch and with the commands of the 3.x installer. [PR #31](../../../../../pulls/31), page `checks/ticket-15`.

### One installer that tells the truth (A4, A7)
- **Problem:** three installers did the same work in different ways, and said "complete" after a package had failed.
- **Changed:** one list of steps. It stops when a needed step fails, and only says "complete" after Khazad made a sentence. A Python that does not work is refused before the large download.
- **Evidence:** a real installation on Linux, also without internet and with a wrong Python. 11 deliberate faults were all noticed by the tests. [PR #32](../../../../../pulls/32), page `checks/ticket-16`.

### A check that says what is wrong
- **Problem:** when something failed, players could only guess, and you got issues without information.
- **Changed:** `Windows/check.bat`, `Linux/check.sh` or menu choice 10 tests every part and says how to repair it. The text can be pasted in an issue: the character name is left out.
- **Evidence:** real reports of a good and of broken installations. [PR #30](../../../../../pulls/30), page `checks/ticket-14`.

### A smaller download (E8, E10)
- **Problem:** players downloaded 237 MB of test screenshots. A Linux window closed at once after an error.
- **Changed:** the zip leaves out what only developers need. The start files share their code, and the window stays open.
- **Evidence:** Khazad started from the small zip. [PR #33](../../../../../pulls/33), page `checks/ticket-17`.

## Your own files

### Saving is safe (D4, D6, B8, B10)
- **Problem:** a crash while saving could break your settings. Kokoro voices were saved in the file of OmniVoice, so NPCs got another voice after each start and OmniVoice lost its voices. One page of Voice Lab undid changes of another.
- **Changed:** a new file is written first and then swapped. Each engine has its own voice memory. Voice Lab saves only what you changed.
- **Evidence:** the real 3.x code updated to 2.0 keeps Gimli's voice in both engines. [PR #20](../../../../../pulls/20), page `checks/ticket-4`.

### Updates never touch your files (D1, D2, D3)
- **Problem:** Update deleted your calibration, and never brought new voices or database fixes.
- **Changed:** everything of yours is in the user folder. The first start copies it from 3.x and deletes nothing.
- **Evidence:** real 3.0.1 and 3.1.0 installs, updated with their own update code. Own voice, calibration and corrections arrive. [PR #21](../../../../../pulls/21), page `checks/ticket-5`.

## Finding the quest window

### Any screen and interface size (C1, C2, C9)
- **Problem:** the size was guessed from the screen width. Ultrawide and unscaled 4K were never found (GitHub #46, #1, #15).
- **Changed:** Khazad tries sizes and remembers what worked. The sensitivity setting also works in Echoes.
- **Evidence:** all 38 screenshots found in five screen shapes. Two other interface sizes were tried on 13 of them, and also found. The larger screens were made from normal screenshots. [PR #25](../../../../../pulls/25), page `checks/ticket-9`.

## Reading the text

### One path for everything (E3, A8)
- **Problem:** the way from screenshot to text was written four times, and the copies differed. Voice Lab did not show the spoken text for 11 of 38 screenshots.
- **Changed:** one reader for the narrator, Voice Lab and the evaluation. A failed screenshot no longer stops Echoes.
- **Evidence:** Voice Lab shows the spoken text for 38 of 38. [PR #22](../../../../../pulls/22), page `checks/ticket-6`.

### The right quest (B1, B2, B13)
- **Problem:** 571 titles are shared by 1,307 quests, and only the last quest of each title was known (GitHub #41). Echoes read retail text that was not on the screen.
- **Changed:** the text is compared with all quests of that title. Echoes only uses database text that fits for 85%.
- **Evidence:** right text for 7,238 of 7,256 texts with a shared title, with 3% of the letters misread on purpose. It was 4,648. [PR #23](../../../../../pulls/23), page `checks/ticket-7`.

### Clean speech (B3, B4, B5, B6, A9)
- **Problem:** junk such as `1h ia,` and `<rgb=#FFFF00>` was spoken. Corrections broke good words: `'Tis` became `'Iis`, and ore became orc (GitHub #21).
- **Changed:** junk, codes and the Echoes objective are removed, and only words that are really misread are corrected. An optional gender setting chooses between words such as brother and sister.
- **Evidence:** 0 database texts with codes or open choices are left. [PR #24](../../../../../pulls/24), page `checks/ticket-8`.

## Starting and stopping

### A quiet watcher (C5, C6, C7)
- **Problem:** waiting for a click used a whole processor core, and slowed down reading. Chat lines and clicking away also started a reading (GitHub #12, #6).
- **Changed:** Khazad looks five times per second. The game plugin marks its lines, and is updated by itself.
- **Evidence:** measured on Linux. The plugin ran in a real Lua 5.1, with an imitated game. [PR #26](../../../../../pulls/26), page `checks/ticket-10`.

### Your own keys (C3, C4, C8)
- **Problem:** the key you chose was saved but never used (GitHub #46). After trying static mode, Retail kept using the box. A window that opened after 3 seconds was missed (GitHub #31).
- **Changed:** you choose the read key and stop key, and can turn automatic reading off. The mode you start always counts. Khazad looks for 10 seconds.
- **Evidence:** old and new program in the same situations. [PR #27](../../../../../pulls/27), page `checks/ticket-11`.

## Voices and speech

### A fitting voice for every people (B7, B11, B12)
- **Problem:** with OmniVoice, 35% of the NPCs had the narrator voice, such as `Men` and `Race of Man`. Aragorn sounded like an elf woman.
- **Changed:** one table of peoples for both engines, and 15 well-known names corrected. NPCs that already had an own voice keep it.
- **Evidence:** the choice was made for all 6,373 NPCs. [PR #28](../../../../../pulls/28), page `checks/ticket-12`.

### Speech never hangs (A1, A5, A6)
- **Problem:** one error made Khazad wait forever, or stay silent without a message (GitHub #44, #47).
- **Changed:** you see which sentence failed and why, and the next one is spoken. Kokoro takes over when OmniVoice cannot start.
- **Evidence:** real Kokoro with errors, silence and a hang put in on purpose. [PR #29](../../../../../pulls/29), page `checks/ticket-13`.

## For who works on the code

- **Tests that protect (D5):** the tests run the real program, from a click to the spoken text, and never touch your own settings. [PR #18](../../../../../pulls/18)
- **A folder per step (E1, E4, E5, E6):** `src/utils.py` held nine subjects in 1,166 lines. The code is now in `khazad/`, with a folder for each step of the flow. Results on all screenshots stayed the same. [PR #19](../../../../../pulls/19)
- **A guide:** [CONTRIBUTING.md](../../CONTRIBUTING.md) says where each step lives and how to test it.

## What you will notice

These changes are on purpose:

- With CPU voices, animals and monsters now have the narrator voice.
- Some NPCs that had the narrator voice get their own voice, once.
- Echoes speaks the words on your screen more often, instead of database text.
- After the stop key you can read again at once. Only a click on the same NPC still waits 2 seconds.
- An unusual interface size costs some seconds, only the first time.

## What is left

- A speaker that the database does not know gets the voice of the most similar name (B14). See [decisions-for-luke.md](decisions-for-luke.md), number 7.
- A follow-up quest in the same window needs the read key.
- The rules for Echoes were made with 14 screenshots from one area.
- The Windows Defender warning (GitHub #48) was not examined.
