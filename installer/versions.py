"""The versions that an installation uses. Needs only Python itself.

Where the versions are:
- `pyproject.toml`: the packages that Khazad uses itself.
- `installer/requirements.txt`: the same packages plus everything that those need. Made from `uv.lock`, never by hand.
- `TORCH` below: torch and what belongs to it, because that depends on the graphics card.

Usage:
    python installer/versions.py --torch 2    # What to give to `pip install` for menu choice 2
    python installer/versions.py --lock       # After a change in pyproject.toml: renew uv.lock and requirements.txt. Needs uv
"""

import argparse
import subprocess
import sys
from pathlib import Path
from typing import NamedTuple

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REQUIREMENTS = PROJECT_ROOT / "installer" / "requirements.txt"


class TorchBuild(NamedTuple):
    folder: str  # On download.pytorch.org. Also the last part of the version number
    torch: str
    torchaudio: str
    triton: str  # Only for Linux. Each torch wants exactly one version


# The keys are the choices in the menu of the installers. Every version exists for Windows and Linux with Python 3.12.
# There is no torchaudio 2.12: version 2.11 also works with newer versions of torch
TORCH = {
    1: TorchBuild("cu121", torch="2.5.1", torchaudio="2.5.1", triton="3.1.0"),  # The last one for CUDA 12.1
    2: TorchBuild("cu126", torch="2.12.0", torchaudio="2.11.0", triton="3.7.0"),
    3: TorchBuild("cu128", torch="2.11.0", torchaudio="2.11.0", triton="3.6.0"),  # The last one for CUDA 12.8
    4: TorchBuild("cpu", torch="2.12.0", torchaudio="2.11.0", triton="3.7.0"),
}

# Not in requirements.txt, because TORCH has them
TORCH_PACKAGES = ("torch", "torchaudio", "triton")

HEADER = """\
# Every package that Khazad needs, with the version that was tested. Made from uv.lock: do not change it by hand.
# To renew it: python installer/versions.py --lock
# torch, torchaudio and triton are missing on purpose, and so is what only torch needs (such as sympy).
# Install torch first, with the versions in installer/versions.py.
"""


def torch_arguments(choice: int, platform: str = sys.platform) -> list[str]:
    """What to give to `pip install` for a choice in the menu."""
    build = TORCH[choice]
    packages = [f"torch=={build.torch}+{build.folder}", f"torchaudio=={build.torchaudio}+{build.folder}"]
    if platform == "linux":
        packages.append(f"triton=={build.triton}")
    return [*packages, "--index-url", f"https://download.pytorch.org/whl/{build.folder}"]


def locked_requirements() -> str:
    """The text for requirements.txt that belongs to the current `uv.lock`."""
    command = ["uv", "export", "--quiet", "--frozen", "--no-dev", "--no-emit-project"]
    command += ["--no-hashes", "--no-annotate", "--no-header"]
    for package in TORCH_PACKAGES:
        command += ["--prune", package]
    result = subprocess.run(command, cwd=PROJECT_ROOT, check=True, capture_output=True, encoding="utf-8")
    return HEADER + result.stdout


def main() -> None:
    parser = argparse.ArgumentParser(description="The versions that an installation uses.")
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--torch", type=int, choices=TORCH, help="show what to install for this menu choice")
    action.add_argument("--lock", action="store_true", help="renew uv.lock and requirements.txt")
    options = parser.parse_args()

    if options.lock:
        subprocess.run(["uv", "lock"], cwd=PROJECT_ROOT, check=True)
        REQUIREMENTS.write_text(locked_requirements(), encoding="utf-8", newline="\n")
    else:
        print(*torch_arguments(options.torch))


if __name__ == "__main__":
    main()
