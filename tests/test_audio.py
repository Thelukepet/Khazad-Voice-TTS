"""The tests replace audio hardware, including while modules are imported."""

import subprocess
import sys

from tests.driver import PROJECT_ROOT


def test_pytest_collection_does_not_initialize_real_audio():
    blocker = """
import sys

class NoAudio:
    def find_spec(self, name, path=None, target=None):
        if name == "sounddevice":
            raise OSError("no audio server")
        return None

sys.meta_path.insert(0, NoAudio())
"""
    code = (
        blocker
        + "\nimport pytest\n"
        + "raise SystemExit(pytest.main(['--collect-only', '-q', 'tests/test_engine.py']))\n"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], cwd=PROJECT_ROOT, capture_output=True, text=True
    )

    assert result.returncode == 0, result.stdout + result.stderr
