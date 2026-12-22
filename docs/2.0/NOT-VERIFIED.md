# Not verified in this environment

The work machine has no Windows, no GPU, no speakers and no game. This list grows with each ticket. Each entry says what
to do and what you should see.

## Baseline claims that need your machine

1. **One-click install with CPU voices (issues #44 and #47).** Proven on Linux with the same `uv` steps, not on Windows.
   - Install v3.1.0 in a fresh folder, choose CPU Only, start Retail with engine 1.
   - Expected: the window closes after `No module named pip`, or shows an error from `torch.jit`.
2. **Display scaling at 125% or 150%.** `get_screen_resolution` multiplies by the DPI factor. If Python already reports
   real pixels, the result is too large.
   - Set scaling to 150%, start Retail, and read the `Physical resolution` log line.
   - Expected if the bug is real: a number larger than your monitor.
3. **Ultrawide, and 4K without UI scaling.** Tested only by padding your 2560x1440 screenshots.
   - Take one real 3440x1440 or 4K screenshot with a quest open and run the Voice Lab Screenshot Tester.
4. **OmniVoice with `Race of Man`, `Men` and similar NPCs.** The code sends them to the narrator voice.
   - In GPU mode talk to such an NPC and read the `Cloning [...]` log line.
5. **The v3.1.0 `.exe` and Windows Defender (issue #48).** The file was not downloaded or scanned.
