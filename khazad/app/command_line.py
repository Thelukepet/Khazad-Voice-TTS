"""The arguments and the menu.

Modules that need other packages are imported where they are used. So ``--check`` can start when a package is missing.
"""

# > Standard Library
import argparse
import os
import sys
from typing import NoReturn

# > Local Dependencies
from khazad.app import self_check, wizard
from khazad.settings.config import ConfigManager
from khazad.settings.logs import set_log_level
from khazad.triggers import plugin


def _keep_models_in_user_folder() -> None:
    """Force AI models to download into the user data directory."""
    models = ConfigManager.USER_DATA_DIR / "models"
    os.environ["HF_HOME"] = str(models / "huggingface")
    os.environ["TORCH_HOME"] = str(models / "torch")


def _prepare_settings() -> None:
    """Apply the settings that must be known before the first step runs."""
    from khazad.settings.migration import take_over_files_of_version_3

    cfg = ConfigManager()
    set_log_level(cfg.get_str("LogSettings", "log_level", fallback="INFO"))
    take_over_files_of_version_3()


def _run_calibration(mode: str):
    """Launch the calibration script for the given mode.

    Retail and Echoes are calibrated from a screenshot (Voice Lab or
    the setup wizard); only static mode has a calibration script.
    """
    from khazad.screen.static_calibration import main as calibrate_main

    calibrate_main()


def _run_voice_lab():
    """Launch the Voice Lab configuration suite."""
    from khazad.lab.ui import create_ui
    from khazad.voices.library import user_voices_dir

    # Gradio only plays recordings from folders that are named here
    voices = [ConfigManager().get_path("ref_audio_dir"), user_voices_dir()]
    demo = create_ui()
    demo.launch(inbrowser=True, allowed_paths=[str(folder) for folder in voices])


def _run_install_plugin():
    """Install the getNPCName plugin in the folder of the game."""
    try:
        folder = plugin.install()
    except OSError as error:
        print(f"ERROR: the plugin could not be installed: {error}")
        return
    print(f"Plugin installed to {folder}")
    print("Restart the game, or type /plugins refresh in the chat when it was not installed before.")


def _run_check(device: str | None = None, play: bool = True) -> NoReturn:
    """Check every part, and end the program with 0 only when all required parts work."""
    sys.exit(0 if self_check.run(device, play) else 1)


def _start_engine(mode: str, device: str, voice_mix: bool = False) -> None:
    """Start the narrator, ensuring the character identity is known.

    Every entry point that runs the TTS (launcher scripts, menu choices,
    --mode runs) goes through here. The identity replaces the
    ${PLAYER}/${RACE}/${CLASS} placeholders in database quest text; if
    it has never been configured, the user is asked now - this is what
    replaces the generic 'Traveler' fallback with the real name.
    """
    from khazad.app.modes import start_mode

    wizard.ensure_player_identity()
    start_mode(mode, device, voice_mix=voice_mix)


def print_header():
    """Print the startup banner."""
    print(r"""
    ========================================
       LOTRO NARRATOR - AI VOICE OVER
    ========================================
    """)


def get_args():
    """Parse and return CLI arguments."""
    parser = argparse.ArgumentParser(
        description="Khazad Voice TTS – AI Narrator for LOTRO"
    )
    parser.add_argument(
        "--mode", choices=["retail", "static", "echoes"], help="Game mode to start in"
    )
    parser.add_argument(
        "--device", choices=["gpu", "cpu"], help="Audio engine to start in"
    )
    parser.add_argument(
        "--calibrate",
        choices=["static"],
        help="Run static-mode calibration (other modes calibrate from a screenshot)",
    )
    parser.add_argument(
        "--voice-lab",
        action="store_true",
        help="Launch the Voice Lab configuration suite",
    )
    parser.add_argument(
        "--voice-mix",
        action="store_true",
        help="[Experimental] Use separate voices for NPC dialogue (quoted) and narrator text",
    )
    parser.add_argument(
        "--install-retail-plugin",
        action="store_true",
        help="Install the getNPCName LOTRO plugin",
    )
    parser.add_argument(
        "--setup",
        action="store_true",
        help="Run the first-time setup wizard again",
    )
    parser.add_argument(
        "--check",
        action="store_true",
        help="Check every part and speak one sentence. Paste the result in an issue when something is wrong",
    )
    parser.add_argument(
        "--no-sound",
        action="store_true",
        help="With --check: make the sentence, but do not play it",
    )
    return parser.parse_args()


def _select_device() -> str:
    """Ask which voice engine to use. Enter takes the last choice."""
    chosen = wizard.last_engine()
    last = chosen or "cpu"
    mark = " [Last choice]" if chosen else " [Default]"
    print("\n[SELECT AUDIO ENGINE]")
    print(f"1. CPU (Kokoro){mark if last == 'cpu' else ''}")
    print("   -> Fast, Reliable. Works on all PCs.")
    print(f"2. GPU (OmniVoice){mark if last == 'gpu' else ''}")
    print("   -> Higher Quality. REQUIRES NVIDIA GPU.")
    answer = input(f"\nEnter choice (1 or 2), or press Enter for {last.upper()}: ").strip()
    device = {"1": "cpu", "2": "gpu"}.get(answer, last)
    wizard.remember_engine(device)
    return device


def get_device_arg(args: argparse.Namespace) -> str:
    """Return the TTS backend choice from *args* or prompt the user."""
    if args.device:
        return args.device
    return _select_device()


def _interactive_menu():
    """Show an interactive menu when launched with no arguments."""
    print("What would you like to do?\n")
    print("  1. Start Retail Mode (Auto-detect quest window)")
    print("  2. Start Echoes of Angmar Mode")
    print("  3. Start Static Mode (Fixed quest window)")
    print("  4. Calibrate Static Mode")
    print("  5. Voice Lab & Configuration (incl. screenshot calibration)")
    print("  6. Install LOTRO Plugin")
    print("  7. Start Retail Mode + Voice Mix (Experimental)")
    print("  8. Start Echoes Mode + Voice Mix (Experimental)")
    print("  9. Start Static Mode + Voice Mix (Experimental)")
    print(" 10. Check Khazad (says what is wrong)")
    print()

    choice = input("Enter choice (1-10): ").strip()

    match choice:
        case "1":
            _start_engine("retail", _select_device())
        case "2":
            _start_engine("echoes", _select_device())
        case "3":
            _start_engine("static", _select_device())
        case "4":
            _run_calibration("static")
        case "5":
            _run_voice_lab()
        case "6":
            _run_install_plugin()
        case "7":
            _start_engine("retail", _select_device(), voice_mix=True)
        case "8":
            _start_engine("echoes", _select_device(), voice_mix=True)
        case "9":
            _start_engine("static", _select_device(), voice_mix=True)
        case "10":
            _run_check()
        case _:
            print(f"Invalid choice: {choice}")


def main():
    """Main entry point for Khazad-Voice TTS."""
    args = get_args()
    print_header()
    _keep_models_in_user_folder()
    if args.check:
        # Before the settings are prepared, because that can fail when something is wrong
        _run_check(args.device, play=not args.no_sound)
    _prepare_settings()

    # First-run wizard (also via --setup): only gates the bare
    # interactive launch. An explicit command (--mode, --voice-lab,
    # --calibrate, --install-retail-plugin) runs as-is - otherwise
    # the wizard hijacks e.g. the installer's Voice Lab button on a
    # fresh install and the lab never opens.
    explicit_cmd = (
        args.mode or args.voice_lab or args.calibrate or args.install_retail_plugin
    )
    if not explicit_cmd and wizard.maybe_run_wizard():
        return

    if args.calibrate:
        _run_calibration(args.calibrate)
        return

    if args.voice_lab:
        _run_voice_lab()
        return

    if args.install_retail_plugin:
        _run_install_plugin()
        return

    if args.mode:
        _start_engine(args.mode, get_device_arg(args), voice_mix=args.voice_mix)
    else:
        _interactive_menu()
