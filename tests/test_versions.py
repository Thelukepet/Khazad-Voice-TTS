"""The versions that an installation uses. See installer/versions.py."""

import importlib.util
import re
import subprocess
import sys

import pytest

from tests.driver import PROJECT_ROOT

tomllib = pytest.importorskip("tomllib")  # Python 3.11 and newer

INSTALLER = PROJECT_ROOT / "installer"
HOW_TO_RENEW = "run: python installer/versions.py --lock"


def _load(name):
    spec = importlib.util.spec_from_file_location(f"installer_{name}", INSTALLER / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


versions = _load("versions")


def _read_toml(name):
    return tomllib.loads((PROJECT_ROOT / name).read_text(encoding="utf-8"))


def _direct_packages():
    """Name and version (or link) of the packages in pyproject.toml."""
    packages = {}
    for line in _read_toml("pyproject.toml")["project"]["dependencies"]:
        name, version = re.fullmatch(r"([\w-]+)(?: @ |==)(\S+)", line).groups()
        packages[name] = version
    return packages


def _locked_packages():
    return {(p["name"], p["version"]): p for p in _read_toml("uv.lock")["package"]}


def _requirements():
    """Name and version of the packages in requirements.txt. A link counts as the version in its file name."""
    found = set()
    for line in versions.REQUIREMENTS.read_text(encoding="utf-8").splitlines():
        if line and not line.startswith("#"):
            name, version = re.match(r"([\w.-]+)(?:\[.*\])?(?:==| @ .*/[^/-]+-)([\w.]+)", line).groups()
            found.add((name, version))
    return found


def test_direct_packages_have_an_exact_version():
    for line in _read_toml("pyproject.toml")["project"]["dependencies"]:
        assert re.fullmatch(r"[\w-]+==[\d.]+|[\w-]+ @ https://\S+\.whl", line), line


def test_whisper_and_the_language_model_are_in_the_list():
    assert {"openai-whisper", "en-core-web-sm"} <= _direct_packages().keys()


def test_version_3_installers_replace_the_kernels_package_that_breaks_transformers():
    """They install the newest OmniVoice packages first. `kernels` 0.19 stays behind, and then Kokoro cannot start."""
    assert _direct_packages()["kernels"].startswith("0.12.")  # What transformers 5.8.1 allows


def test_the_repair_command_installs_the_same_language_model():
    kokoro = (PROJECT_ROOT / "khazad" / "speech" / "kokoro.py").read_text(encoding="utf-8")
    link = "".join(re.search(r'LANGUAGE_MODEL_FILE = \(\s*"(.*)"\s*"(.*)"', kokoro).groups())

    assert _direct_packages()["en-core-web-sm"] == link


def test_the_lock_file_belongs_to_the_direct_packages():
    project = next(p for (name, _), p in _locked_packages().items() if name == "khazad-voice-tts")
    locked = {
        p["name"]: p.get("url") or p["specifier"].removeprefix("==")
        for p in project["metadata"]["requires-dist"]
        if "extra ==" not in p.get("marker", "")
    }

    assert locked == _direct_packages(), HOW_TO_RENEW


def test_the_list_for_installers_is_the_lock_file():
    """Follow the packages in uv.lock from Khazad down. Without uv, so that this test runs everywhere."""
    packages = _locked_packages()
    by_name = {}
    for name, version in packages:
        by_name.setdefault(name, []).append(version)

    needed, to_do = set(), [(p, ()) for p in packages if p[0] == "khazad-voice-tts"]
    seen = set()
    while to_do:
        key, extras = to_do.pop()
        if (key, extras) in seen:
            continue
        seen.add((key, extras))
        needed.add(key)
        package = packages[key]
        needs = list(package.get("dependencies", []))
        for extra in extras:
            needs += package["optional-dependencies"][extra]
        for need in needs:
            if need["name"] not in versions.TORCH_PACKAGES:
                for version in [need["version"]] if "version" in need else by_name[need["name"]]:
                    to_do.append(((need["name"], version), tuple(need.get("extra", ()))))

    assert _requirements() == {p for p in needed if p[0] != "khazad-voice-tts"}, HOW_TO_RENEW


def test_packages_that_depend_on_the_graphics_card_are_only_in_the_table():
    names = {name for name, _ in _requirements()}

    assert names.isdisjoint(versions.TORCH_PACKAGES)
    assert "torchcodec" not in names  # Stops transcription on a computer without the libraries of FFmpeg


def test_every_choice_in_the_menu_has_a_torch():
    pytest.importorskip("tkinter")

    assert versions.TORCH.keys() == _load("setup").TORCH_LABELS.keys()


def test_torch_comes_from_the_download_page_of_the_choice():
    assert versions.torch_arguments(1, platform="win32") == [
        "torch==2.5.1+cu121", "torchaudio==2.5.1+cu121", "--index-url", "https://download.pytorch.org/whl/cu121",
    ]
    assert "triton==3.6.0" in versions.torch_arguments(3, platform="linux")


@pytest.mark.parametrize("choice", versions.TORCH)
def test_installers_can_ask_for_the_torch_of_a_choice(choice):
    answer = subprocess.run(
        [sys.executable, str(INSTALLER / "versions.py"), "--torch", str(choice)],
        check=True, capture_output=True, text=True,
    ).stdout

    assert answer.split() == versions.torch_arguments(choice)


def test_the_windows_program_installs_torch_and_then_the_list(monkeypatch):
    pytest.importorskip("tkinter")
    setup = _load("setup")
    if not hasattr(subprocess, "CREATE_NO_WINDOW"):  # Only on Windows
        monkeypatch.setattr(subprocess, "CREATE_NO_WINDOW", 0, raising=False)
    commands = []
    monkeypatch.setattr(setup.InstallerApp, "_log", lambda *args: None)
    monkeypatch.setattr(setup.InstallerApp, "_run_cmd", lambda self, command, **options: commands.append(command))

    installer = setup.InstallerApp.__new__(setup.InstallerApp)
    installer._install_packages(PROJECT_ROOT, sys.executable, "uv", 2)

    install = ["uv", "pip", "install", "--python", sys.executable]
    assert commands == [
        [*install, *versions.torch_arguments(2)],
        [*install, "-r", str(versions.REQUIREMENTS)],
    ]


@pytest.mark.parametrize("script", ["Linux/install.sh", "Windows/install.bat"])
def test_the_install_scripts_name_no_versions_themselves(script):
    text = (PROJECT_ROOT / script).read_text(encoding="utf-8").replace("\\", "/")

    assert "installer/versions.py --torch" in text
    assert "pip install -r installer/requirements.txt" in text
    assert "download.pytorch.org" not in text
