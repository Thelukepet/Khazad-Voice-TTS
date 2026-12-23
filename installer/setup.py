"""
Khazad Voice TTS — the windows of the Windows installer.

This file only shows windows and asks questions. bootstrap.py gets uv, Python and Khazad itself, and then
steps.py installs the rest. Compiles to a standalone .exe via PyInstaller (see build_installer.py).

Usage:
    python setup.py              # Run as script (needs tkinter)
    pyinstaller build_installer.py   # Compile to .exe
"""

import re
import subprocess
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, ttk
from typing import Callable, Optional

import bootstrap
import graphics
from steps import NOT_READY, READY

# ─── Constants ────────────────────────────────────────────────────────────────

APP_NAME = "Khazad Voice TTS"
DEFAULT_INSTALL_DIR = r"C:\Khazad-Voice-TTS"

# Colors
BG_DARK = "#1a1a2e"
BG_PANEL = "#16213e"
BG_ENTRY = "#0f0f23"
FG_CYAN = "#00d4ff"
FG_YELLOW = "#e4c518"
FG_GREEN = "#00ff88"
FG_RED = "#ff4444"
FG_WHITE = "#e0e0e0"
FG_DIM = "#888888"
ACCENT = "#0f3460"
BTN_CYAN = "#00b8d4"
BTN_HOVER = "#00e5ff"


class InstallerApp:
    """Multi-step wizard for installing Khazad Voice TTS."""

    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(f"{APP_NAME} — Setup")
        self.root.geometry("740x660")
        self.root.resizable(False, False)
        self.root.configure(bg=BG_DARK)

        # Center on screen
        self.root.update_idletasks()
        x = (self.root.winfo_screenwidth() - 740) // 2
        y = (self.root.winfo_screenheight() - 660) // 2
        self.root.geometry(f"+{x}+{y}")

        # ── State ──
        self.install_dir = tk.StringVar(value=DEFAULT_INSTALL_DIR)
        self.gpu_choice = tk.IntVar(value=0)
        self.current_step = 0
        self._is_update = False
        self._runner = bootstrap.Runner(self._log)
        self._output: list = []  # What the last installation or check printed

        # Suggest the build that fits the graphics card
        self.card = graphics.find_card()
        self.gpu_choice.set(graphics.suggest(self.card))

        # Set window icon (logo.ico is created at build time from logo.jpg)
        if getattr(sys, "frozen", False):
            icon_dir = Path(sys._MEIPASS)
        else:
            icon_dir = Path(__file__).resolve().parent
        icon_path = icon_dir / "logo.ico"
        if icon_path.exists():
            try:
                self.root.iconbitmap(str(icon_path))
            except Exception:
                pass

        # Build UI
        self._build_ui()
        self._show_welcome()

    # ─── UI Construction ───────────────────────────────────────────────────

    def _build_ui(self):
        """Build the static chrome: header, content frame, footer."""
        # Header bar
        header = tk.Frame(self.root, bg=BG_PANEL, height=60)
        header.pack(fill=tk.X)
        header.pack_propagate(False)

        tk.Label(
            header,
            text=f"{APP_NAME}",
            font=("Segoe UI", 18, "bold"),
            fg=FG_CYAN,
            bg=BG_PANEL,
        ).pack(side=tk.LEFT, padx=20, pady=10)

        tk.Label(
            header,
            text="Setup Wizard",
            font=("Segoe UI", 12),
            fg=FG_DIM,
            bg=BG_PANEL,
        ).pack(side=tk.LEFT, padx=5, pady=14)

        # Content area (steps are drawn here)
        self.content = tk.Frame(self.root, bg=BG_DARK)
        self.content.pack(fill=tk.BOTH, expand=True, padx=20, pady=10)

        # Footer with nav buttons
        footer = tk.Frame(self.root, bg=BG_PANEL, height=50)
        footer.pack(fill=tk.X, side=tk.BOTTOM)
        footer.pack_propagate(False)

        self.btn_back = tk.Button(
            footer,
            text="Back",
            command=self._on_back,
            bg=ACCENT,
            fg=FG_WHITE,
            activebackground=BG_DARK,
            activeforeground=FG_WHITE,
            font=("Segoe UI", 10),
            width=12,
            cursor="hand2",
            relief=tk.FLAT,
            bd=0,
        )

        self.btn_next = tk.Button(
            footer,
            text="Next",
            command=self._on_next,
            bg=BTN_CYAN,
            fg=BG_DARK,
            activebackground=BTN_HOVER,
            activeforeground=BG_DARK,
            font=("Segoe UI", 10, "bold"),
            width=12,
            cursor="hand2",
            relief=tk.FLAT,
            bd=0,
        )
        self.btn_next.pack(side=tk.RIGHT, padx=10, pady=8)

        self.step_label = tk.Label(
            footer,
            text="Step 1 of 4",
            font=("Segoe UI", 9),
            fg=FG_DIM,
            bg=BG_PANEL,
        )
        self.step_label.pack(side=tk.RIGHT, padx=20)

    def _clear_content(self):
        """Remove all widgets from the content area."""
        for w in self.content.winfo_children():
            w.destroy()

    def _show_back(self, show: bool = True):
        if show:
            self.btn_back.pack(side=tk.LEFT, padx=10, pady=8)
        else:
            self.btn_back.pack_forget()

    # ─── Step 1 — Welcome ─────────────────────────────────────────────────

    def _show_welcome(self):
        self.current_step = 0
        self._clear_content()
        self._show_back(False)

        f = self.content

        # Check for existing installation
        existing_path = Path(self.install_dir.get())
        has_existing = bootstrap.is_installed(existing_path)

        if has_existing:
            # ── Update screen ──
            self.step_label.config(text="Update")
            self.btn_next.config(state=tk.DISABLED)

            tk.Label(
                f,
                text="Existing Installation Found",
                font=("Segoe UI", 22, "bold"),
                fg=FG_CYAN,
                bg=BG_DARK,
            ).pack(pady=(30, 8))

            tk.Label(
                f,
                text="Khazad Voice TTS is already installed at:",
                font=("Segoe UI", 10),
                fg=FG_WHITE,
                bg=BG_DARK,
            ).pack(pady=(0, 5))

            tk.Label(
                f,
                text=str(existing_path),
                font=("Consolas", 10),
                fg=FG_CYAN,
                bg=BG_DARK,
            ).pack(pady=(0, 20))

            tk.Label(
                f,
                text=(
                    "Would you like to update to the latest version\n"
                    "or perform a full reinstall?"
                ),
                font=("Segoe UI", 10),
                fg=FG_DIM,
                bg=BG_DARK,
                justify=tk.CENTER,
            ).pack(pady=(0, 25))

            btn_frame = tk.Frame(f, bg=BG_DARK)
            btn_frame.pack(pady=5)

            btn_style = dict(
                font=("Segoe UI", 11),
                cursor="hand2",
                relief=tk.FLAT,
                bd=0,
                pady=6,
                padx=12,
            )

            tk.Button(
                btn_frame,
                text="Update",
                bg=FG_GREEN,
                fg=BG_DARK,
                activebackground="#00cc66",
                command=self._start_update,
                **btn_style,
            ).pack(side=tk.LEFT, padx=15)

            tk.Button(
                btn_frame,
                text="Full Reinstall",
                bg=ACCENT,
                fg=FG_WHITE,
                activebackground=BG_DARK,
                command=self._show_location,
                **btn_style,
            ).pack(side=tk.LEFT, padx=15)

            tk.Label(
                f,
                text=(
                    "Update: gets the newest version, and keeps what is already right (fast).\n"
                    "Full Reinstall: also makes the Python environment again.\n"
                    "Your settings, calibration and voices stay in both cases."
                ),
                font=("Segoe UI", 9),
                fg=FG_DIM,
                bg=BG_DARK,
                justify=tk.CENTER,
            ).pack(pady=(15, 0))

        else:
            # ── Fresh install welcome ──
            self.step_label.config(text="Step 1 of 4")
            self.btn_next.config(text="Next", state=tk.NORMAL, bg=BTN_CYAN)

            tk.Label(
                f,
                text="Welcome to Khazad Voice TTS",
                font=("Segoe UI", 22, "bold"),
                fg=FG_CYAN,
                bg=BG_DARK,
            ).pack(pady=(25, 5))

            tk.Label(
                f,
                text="Thank you for downloading the installer!",
                font=("Segoe UI", 11),
                fg=FG_WHITE,
                bg=BG_DARK,
            ).pack(pady=(0, 5))

            desc = (
                "This wizard will set up everything you need — no manual\n"
                "configuration required. Python, dependencies, and models\n"
                "will be installed automatically using uv.\n\n"
                "Developed by Luke (@thelukepet on GitHub)."
            )
            tk.Label(
                f,
                text=desc,
                font=("Segoe UI", 10),
                fg=FG_DIM,
                bg=BG_DARK,
                justify=tk.CENTER,
            ).pack(pady=(5, 15))

            # GPU detection box (only shown when an NVIDIA GPU is found)
            if self.card:
                det_frame = tk.Frame(f, bg=BG_PANEL, padx=15, pady=10)
                det_frame.pack(pady=(10, 0), ipadx=10, ipady=5)

                tk.Label(
                    det_frame,
                    text=f"  NVIDIA GPU detected:  {self.card.name}",
                    font=("Segoe UI", 10),
                    fg=FG_GREEN,
                    bg=BG_PANEL,
                ).pack(anchor=tk.W)
                if self.card.driver:
                    tk.Label(
                        det_frame,
                        text=f"  Driver version:       {self.card.driver}",
                        font=("Segoe UI", 10),
                        fg=FG_GREEN,
                        bg=BG_PANEL,
                    ).pack(anchor=tk.W)
                tk.Label(
                    det_frame,
                    text="GPU-accelerated TTS (OmniVoice voice cloning) will be available.",
                    font=("Segoe UI", 9),
                    fg=FG_DIM,
                    bg=BG_PANEL,
                ).pack(anchor=tk.W)

    # ─── Step 2 — Install Location ────────────────────────────────────────

    def _show_location(self):
        self.current_step = 1
        self._clear_content()
        self._show_back(True)
        self.step_label.config(text="Step 2 of 4")
        self.btn_next.config(text="Next", state=tk.NORMAL, bg=BTN_CYAN)

        f = self.content

        tk.Label(
            f,
            text="Installation Directory",
            font=("Segoe UI", 16, "bold"),
            fg=FG_CYAN,
            bg=BG_DARK,
        ).pack(pady=(20, 8))

        tk.Label(
            f,
            text="Select a parent folder. A 'Khazad-Voice-TTS' subfolder will be created.",
            font=("Segoe UI", 10),
            fg=FG_WHITE,
            bg=BG_DARK,
        ).pack(pady=(0, 20))

        # Directory entry + browse
        dir_frame = tk.Frame(f, bg=BG_DARK)
        dir_frame.pack(fill=tk.X, padx=50)

        entry = tk.Entry(
            dir_frame,
            textvariable=self.install_dir,
            font=("Consolas", 10),
            bg=BG_ENTRY,
            fg=FG_WHITE,
            insertbackground=FG_WHITE,
            relief=tk.FLAT,
            bd=4,
        )
        entry.pack(side=tk.LEFT, fill=tk.X, expand=True, ipady=4)

        tk.Button(
            dir_frame,
            text="Browse...",
            command=self._browse_dir,
            bg=ACCENT,
            fg=FG_WHITE,
            activebackground=BG_DARK,
            font=("Segoe UI", 9),
            cursor="hand2",
            relief=tk.FLAT,
            bd=0,
        ).pack(side=tk.RIGHT, padx=(10, 0), ipady=3, ipadx=8)

        self.location_problem = tk.Label(
            f, text="", font=("Segoe UI", 9), fg=FG_RED, bg=BG_DARK, wraplength=600, justify=tk.LEFT
        )
        self.location_problem.pack(padx=50, pady=(8, 0), anchor=tk.W)

        # Disk space estimates
        note = (
            "Estimated disk space required (Install + AI Models):\n"
            "  CPU (Kokoro)   ~3.0 GB\n"
            "  GPU CUDA 12.1  ~8.0 GB\n"
            "  GPU CUDA 12.6  ~8.0 GB\n"
            "  GPU CUDA 12.8  ~8.0 GB"
        )
        tk.Label(
            f,
            text=note,
            font=("Consolas", 9),
            fg=FG_DIM,
            bg=BG_DARK,
            justify=tk.LEFT,
        ).pack(pady=(25, 0), padx=50, anchor=tk.W)

    def _browse_dir(self):
        path = filedialog.askdirectory(initialdir=self.install_dir.get())
        if path:
            # Always append project folder name so files don't scatter
            install_path = Path(path) / "Khazad-Voice-TTS"
            self.install_dir.set(str(install_path))

    # ─── Step 3 — GPU Selection ───────────────────────────────────────────

    def _show_gpu_select(self):
        self.current_step = 2
        self._clear_content()
        self._show_back(True)
        self.step_label.config(text="Step 3 of 4")
        self.btn_next.config(text="Install", state=tk.NORMAL, bg=FG_GREEN)

        f = self.content

        tk.Label(
            f,
            text="Select GPU Driver Version",
            font=("Segoe UI", 16, "bold"),
            fg=FG_CYAN,
            bg=BG_DARK,
        ).pack(pady=(20, 8))

        tk.Label(
            f,
            text="Choose the PyTorch / CUDA build for your system.",
            font=("Segoe UI", 10),
            fg=FG_WHITE,
            bg=BG_DARK,
        ).pack(pady=(0, 15))

        options_frame = tk.Frame(f, bg=BG_DARK)
        options_frame.pack(padx=50, fill=tk.X)

        for val, (title, desc) in graphics.CHOICES.items():
            row = tk.Frame(options_frame, bg=BG_DARK)
            row.pack(fill=tk.X, pady=6)

            rb = tk.Radiobutton(
                row,
                variable=self.gpu_choice,
                value=val,
                bg=BG_DARK,
                fg=FG_WHITE,
                selectcolor=BG_PANEL,
                activebackground=BG_DARK,
                activeforeground=FG_CYAN,
                font=("Segoe UI", 11, "bold"),
                cursor="hand2",
                highlightthickness=0,
                bd=0,
            )
            rb.pack(side=tk.LEFT)

            text_frame = tk.Frame(row, bg=BG_DARK)
            text_frame.pack(side=tk.LEFT, padx=(8, 0))

            tk.Label(
                text_frame,
                text=title,
                font=("Segoe UI", 10, "bold"),
                fg=FG_WHITE,
                bg=BG_DARK,
            ).pack(anchor=tk.W)
            tk.Label(
                text_frame,
                text=desc,
                font=("Segoe UI", 9),
                fg=FG_DIM,
                bg=BG_DARK,
                justify=tk.LEFT,
            ).pack(anchor=tk.W)

    # ─── Step 4 — Installation Progress ───────────────────────────────────

    def _start_install(self):
        folder, choice = self._folder(), self.gpu_choice.get()
        fresh = bootstrap.is_installed(folder)  # Full Reinstall
        self._is_update = False
        self._show_progress(
            "Installing...", lambda runner: bootstrap.install(folder, runner, choice, fresh, self._find_icon())
        )

    def _start_update(self):
        folder = self._folder()
        self._is_update = True
        # Without a choice, so that the earlier choice for the graphics card stays
        self._show_progress("Updating...", lambda runner: bootstrap.install(folder, runner, icon=self._find_icon()))

    def _start_check(self):
        folder = self._folder()
        self._show_progress("Checking...", lambda runner: bootstrap.check_again(folder, runner))

    def _folder(self) -> Path:
        return Path(self.install_dir.get().strip())

    def _show_progress(self, title: str, work: Callable[[bootstrap.Runner], int]):
        """Show the log, and do the work in the background."""
        self.current_step = 3
        self._clear_content()
        self._show_back(False)
        self.step_label.config(text=title)
        self.btn_next.config(text="Cancel", state=tk.NORMAL, bg=FG_RED)

        f = self.content

        tk.Label(
            f,
            text=title,
            font=("Segoe UI", 16, "bold"),
            fg=FG_CYAN,
            bg=BG_DARK,
        ).pack(pady=(10, 4))

        self.status_label = tk.Label(
            f,
            text="Preparing...",
            font=("Segoe UI", 10),
            fg=FG_YELLOW,
            bg=BG_DARK,
        )
        self.status_label.pack(pady=(0, 8))

        # Progress bar
        style = ttk.Style()
        style.theme_use("default")
        style.configure(
            "Khazad.Horizontal.TProgressbar",
            troughcolor=BG_ENTRY,
            background=FG_CYAN,
            thickness=18,
        )
        self.progress = ttk.Progressbar(
            f,
            style="Khazad.Horizontal.TProgressbar",
            mode="determinate",
            length=640,
        )
        self.progress.pack(padx=40, pady=(0, 8))

        # Log output area
        log_frame = tk.Frame(f, bg="#0a0a14")
        log_frame.pack(fill=tk.BOTH, expand=True, padx=40, pady=(0, 10))

        self.log_text = tk.Text(
            log_frame,
            font=("Consolas", 8),
            bg="#0a0a14",
            fg="#aaaaaa",
            wrap=tk.WORD,
            height=14,
            state=tk.DISABLED,
            borderwidth=0,
            highlightthickness=0,
            insertbackground=FG_WHITE,
        )
        scrollbar = ttk.Scrollbar(log_frame, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=(0, 4))

        # Tags for colored text
        self.log_text.tag_configure("ok", foreground=FG_GREEN)
        self.log_text.tag_configure("warn", foreground=FG_YELLOW)
        self.log_text.tag_configure("err", foreground=FG_RED)
        self.log_text.tag_configure("step", foreground=FG_CYAN)
        self.log_text.tag_configure("dim", foreground="#666666")

        self._output = []
        self._runner = bootstrap.Runner(self._log)
        threading.Thread(target=self._work, args=(work, self._runner), daemon=True).start()

    def _work(self, work: Callable[[bootstrap.Runner], int], runner: bootstrap.Runner):
        """Runs in the background."""
        message = ""
        try:
            result = work(runner)
        except bootstrap.Cancelled:
            result, message = None, "The installation was cancelled. Run it again to finish it."
        except Exception as error:  # Whatever happens, the player must see it
            result, message = None, str(error) or type(error).__name__
        self.root.after(0, lambda: self._show_complete(result, message))

    # ─── Step 5 — Complete ────────────────────────────────────────────────

    def _show_complete(self, result: Optional[int], message: str = ""):
        """The last screen. ``result`` is the exit code of steps.py, or None when that did not run."""
        success = result == READY
        self.current_step = 4
        self._clear_content()
        self._show_back(False)

        f = self.content

        if success:
            self.step_label.config(text="Complete!")
            self.btn_next.config(text="Finish", state=tk.NORMAL, bg=BTN_CYAN)

            tk.Label(
                f,
                text="Update Complete!"
                if self._is_update
                else "Installation Complete!",
                font=("Segoe UI", 22, "bold"),
                fg=FG_GREEN,
                bg=BG_DARK,
            ).pack(pady=(18, 6))

            tk.Label(
                f,
                text="Khazad Voice TTS is ready to use.",
                font=("Segoe UI", 11),
                fg=FG_WHITE,
                bg=BG_DARK,
            ).pack(pady=(0, 3))

            # Calibration section (fresh installs only)
            if not self._is_update:
                cal_frame = tk.Frame(f, bg=BG_PANEL, padx=15, pady=10)
                cal_frame.pack(fill=tk.X, padx=30, pady=(3, 6), ipadx=5, ipady=3)

                tk.Label(
                    cal_frame,
                    text="⚡ REQUIRED: Calibrate before your first use",
                    font=("Segoe UI", 10, "bold"),
                    fg=FG_YELLOW,
                    bg=BG_PANEL,
                ).pack(anchor=tk.W)
                tk.Label(
                    cal_frame,
                    text=(
                        "Calibration teaches the app exactly where the quest window is on your screen.\n"
                        "The app also works uncalibrated on a built-in default layout - "
                        "calibrate for exact detection on your resolution and UI skin."
                    ),
                    font=("Segoe UI", 9),
                    fg=FG_DIM,
                    bg=BG_PANEL,
                    justify=tk.LEFT,
                ).pack(anchor=tk.W, pady=(2, 6))

                # Step-by-step instruction box
                instr_frame = tk.Frame(cal_frame, bg=BG_ENTRY, padx=10, pady=8)
                instr_frame.pack(fill=tk.X, pady=(0, 6))

                tk.Label(
                    instr_frame,
                    text=(
                        "①  Launch LOTRO (or Echoes of Angmar) and log in to the game.\n\n"
                        "②  Walk up to any NPC and talk to them so a quest window appears.\n\n"
                        "   Make sure the quest window is fully visible on your primary monitor.\n\n"
                        "③  Take a screenshot, press the 'Voice Lab' button below, go to\n\n"
                        "   the Screenshot Tester tab, upload the screenshot and press\n\n"
                        "   'Calibrate from this screenshot'.\n\n"
                        "   If calibration keeps failing on your UI skin, use Static Mode instead."
                    ),
                    font=("Segoe UI", 9),
                    fg=FG_CYAN,
                    bg=BG_ENTRY,
                    justify=tk.LEFT,
                ).pack(anchor=tk.W)

                cal_btn_frame = tk.Frame(cal_frame, bg=BG_PANEL)
                cal_btn_frame.pack(anchor=tk.W, pady=(2, 4))

                cal_btn_style = dict(
                    font=("Segoe UI", 9),
                    bg=ACCENT,
                    fg=FG_WHITE,
                    activebackground=BG_DARK,
                    activeforeground=FG_WHITE,
                    cursor="hand2",
                    relief=tk.FLAT,
                    bd=0,
                    pady=3,
                    padx=8,
                )

                tk.Button(
                    cal_btn_frame,
                    text="Calibrate Static (Fallback)",
                    command=lambda: self._launch_app("calibrate_static"),
                    **cal_btn_style,
                ).pack(side=tk.LEFT, padx=(0, 8))

                # Show install path for future re-calibration
                install_path = Path(self.install_dir.get())
                tk.Label(
                    cal_frame,
                    text=(
                        f"Need to re-calibrate later? Use the Voice Lab screenshot\n"
                        f"calibration, or the static-mode .bat files inside:\n"
                        f"{install_path}\\Windows\\"
                    ),
                    font=("Segoe UI", 8),
                    fg=FG_DIM,
                    bg=BG_PANEL,
                    justify=tk.LEFT,
                ).pack(anchor=tk.W, pady=(2, 0))

            # Launch buttons
            btn_frame = tk.Frame(f, bg=BG_DARK)
            btn_frame.pack(pady=3)

            launch_btn_style = dict(
                font=("Segoe UI", 10),
                bg=ACCENT,
                fg=FG_WHITE,
                activebackground=BG_DARK,
                activeforeground=FG_WHITE,
                cursor="hand2",
                relief=tk.FLAT,
                bd=0,
                pady=4,
                padx=6,
            )

            tk.Button(
                btn_frame,
                text="Launch Retail Mode",
                command=lambda: self._launch_app("retail"),
                **launch_btn_style,
            ).pack(side=tk.LEFT, padx=8)

            tk.Button(
                btn_frame,
                text="Launch Echoes of Angmar",
                command=lambda: self._launch_app("echoes"),
                **launch_btn_style,
            ).pack(side=tk.LEFT, padx=8)

            tk.Button(
                btn_frame,
                text="Voice Lab",
                command=lambda: self._launch_app("lab"),
                **launch_btn_style,
            ).pack(side=tk.LEFT, padx=8)

            # Footer note
            install_path = Path(self.install_dir.get())
            tk.Label(
                f,
                text=(
                    f"Installed to: {install_path}\n"
                    "Desktop shortcuts created.\n"
                    "Visit github.com/thelukepet/Khazad-Voice-TTS for help."
                ),
                font=("Consolas", 8),
                fg=FG_DIM,
                bg=BG_DARK,
                justify=tk.CENTER,
            ).pack(pady=(6, 0))
        else:
            self._show_problem(result == NOT_READY, message)

    def _show_problem(self, installed: bool, message: str):
        """Say what is wrong, with the end of the log. When only the check failed, it can be done again."""
        title = "Installed, But Not Ready Yet" if installed else "Installation Failed"
        if installed:
            message = "Something does not work yet. Do what the text says after ->, and then check again."
        self.step_label.config(text=title)
        self.btn_next.config(text="Close", state=tk.NORMAL, bg=FG_RED)

        f = self.content
        tk.Label(
            f, text=title, font=("Segoe UI", 20, "bold"), fg=FG_YELLOW if installed else FG_RED, bg=BG_DARK
        ).pack(pady=(10, 6))
        tk.Label(
            f,
            text=message or "The last lines say what went wrong.",
            font=("Segoe UI", 10),
            fg=FG_WHITE,
            bg=BG_DARK,
            justify=tk.CENTER,
            wraplength=650,
        ).pack(pady=(0, 8))
        if installed:
            tk.Button(
                f,
                text="Check Again",
                command=self._start_check,
                font=("Segoe UI", 10),
                bg=ACCENT,
                fg=FG_WHITE,
                activebackground=BG_DARK,
                activeforeground=FG_WHITE,
                cursor="hand2",
                relief=tk.FLAT,
                padx=8,
                pady=4,
            ).pack(pady=(0, 8))
        # The player can copy this text into an issue
        log = tk.Text(f, font=("Consolas", 8), bg="#0a0a14", fg="#aaaaaa", wrap=tk.WORD, borderwidth=0)
        log.insert(tk.END, "\n".join(self._output[-80:]))
        log.config(state=tk.DISABLED)
        log.see(tk.END)
        log.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 10))

    # ─── Navigation ───────────────────────────────────────────────────────

    def _on_next(self):
        if self.current_step == 0:
            self._show_location()
        elif self.current_step == 1:
            self._check_location()
        elif self.current_step == 2:
            self._start_install()
        elif self.current_step == 3:
            # Cancel button during installation
            self.btn_next.config(text="Cancelling...", state=tk.DISABLED)
            threading.Thread(target=self._runner.cancel, daemon=True).start()
        elif self.current_step == 4:
            self.root.destroy()

    def _check_location(self):
        """Go on when Khazad can be installed in this folder. Otherwise say why not."""
        try:
            bootstrap.check_folder(self._folder())
        except (bootstrap.InstallError, OSError) as error:
            self.location_problem.config(text=str(error))
        else:
            self._show_gpu_select()

    def _on_back(self):
        if self.current_step == 1:
            self._show_welcome()
        elif self.current_step == 2:
            self._show_location()

    # ─── Thread-Safe UI Helpers ───────────────────────────────────────────

    def _log(self, line: str):
        """Show a line of output. Can be called from the background."""
        self._output.append(line)
        self.root.after(0, lambda: self._append(line))

    def _append(self, line: str):
        if self.current_step != 3:  # The log is gone when the last screen is there
            return
        step = re.match(r"\[(\d+)/(\d+)\] (.*)", line)
        tag = "step" if step else "dim"
        if line.startswith(("[ERROR]", "FAIL")):
            tag = "err"
        elif line.startswith(("[NOTE]", "NOTE")):
            tag = "warn"
        elif line.startswith("OK "):
            tag = "ok"
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, line + "\n", tag)
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)
        if step:
            number, count, name = step.groups()
            self.status_label.config(text=f"Step {number} of {count}: {name}")
            self.progress["value"] = 100 * int(number) / (int(count) + 1)

    @staticmethod
    def _find_icon() -> Optional[Path]:
        """logo.ico, which is made when the .exe is built."""
        icon = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent)) / "logo.ico"
        return icon if icon.exists() else None

    # ─── App Launcher ─────────────────────────────────────────────────────

    def _launch_app(self, mode: str):
        """Launch the installed application in a new process."""
        install_path = Path(self.install_dir.get())
        python_exe = str(install_path / "venv" / "Scripts" / "python.exe")

        if mode == "lab":
            script = str(install_path / "main.py")
            subprocess.Popen(
                [python_exe, script, "--voice-lab"],
                cwd=str(install_path),
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
        elif mode.startswith("calibrate_"):
            cal_mode = mode.replace("calibrate_", "")
            script = str(install_path / "main.py")
            subprocess.Popen(
                [python_exe, script, "--calibrate", cal_mode],
                cwd=str(install_path),
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )
        else:
            script = str(install_path / "main.py")
            subprocess.Popen(
                [python_exe, script, "--mode", mode],
                cwd=str(install_path),
                creationflags=getattr(subprocess, "CREATE_NEW_CONSOLE", 0),
            )


# ─── Entry Point ──────────────────────────────────────────────────────────────


def main():
    root = tk.Tk()
    app = InstallerApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()
