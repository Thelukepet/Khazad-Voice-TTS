"""The game plugin: what it writes, and how it gets into the game folder and stays up to date."""

import re
from pathlib import Path

import pytest

from khazad.settings.config import ConfigManager
from khazad.settings.folders import ASSETS
from khazad.triggers import plugin
from khazad.triggers.script_log import MARK

SHIPPED = ASSETS / "plugins" / "Dt192"
OLD_PLUGIN = "<Plugin><Information><Name>getNPCName</Name><Version>0.1</Version></Information></Plugin>"


# --- What the plugin writes ---


@pytest.fixture
def game():
    """The plugin in a real Lua 5.1, with a small stand-in for the game. ``target(name)`` clicks something."""
    lua51 = pytest.importorskip("lupa.lua51", reason="needs: uv run --with pytest --with lupa pytest")
    lua = lua51.LuaRuntime()
    lua.execute("""
        written, current, player = {}, nil, {}
        function player:GetTarget() return current end
        function import(name) end
        Turbine = {
            Gameplay = { LocalPlayer = { GetInstance = function() return player end } },
            Engine = { ScriptLog = function(line) table.insert(written, line) end },
        }
        function target(name) current = { GetName = function() return name end }; player:TargetChanged() end
        function no_target() current = nil; player:TargetChanged() end
    """)
    lua.execute((SHIPPED / "getNPCName" / "Main.lua").read_text(encoding="utf-8"))
    return lua.globals()


def test_the_plugin_writes_a_marked_name_for_each_target(game):
    game.target("Dori")
    game.target("Nori")
    assert list(game.written.values()) == [f"{MARK} Dori", f"{MARK} Nori"]


def test_the_plugin_writes_nothing_when_the_target_is_lost(game):
    game.no_target()
    game.target("Dori")
    game.no_target()
    assert list(game.written.values()) == [f"{MARK} Dori"]


def test_the_plugin_uses_the_mark_that_the_program_looks_for():
    assert f'"{MARK} "' in (SHIPPED / "getNPCName" / "Main.lua").read_text(encoding="utf-8")


# --- Where it goes ---


@pytest.fixture
def game_folder(tmp_path):
    """The folder of the game, somewhere else than ``~/Documents``."""
    folder = tmp_path / "D" / "Documents" / "The Lord of the Rings Online"
    folder.mkdir(parents=True)
    ConfigManager().change("DefaultRetailMode", {"plugin_script_log_path": folder / "Script.log"})
    return folder


def install_old(game_folder, plugins="plugins", text=OLD_PLUGIN):
    folder = game_folder / plugins / "Dt192"
    (folder / "getNPCName").mkdir(parents=True)
    (folder / "getNPCName.plugin").write_text(text)
    (folder / "getNPCName" / "Main.lua").write_text("old code")
    return folder


def is_shipped(folder):
    return all(
        (folder / name).read_bytes() == (SHIPPED / name).read_bytes()
        for name in ("getNPCName.plugin", "getNPCName/Main.lua")
    )


def test_installs_beside_the_script_log(game_folder):
    assert plugin.install() == game_folder / "plugins" / "Dt192"
    assert is_shipped(game_folder / "plugins" / "Dt192")


def test_uses_the_plugin_folder_that_the_game_made(game_folder):
    (game_folder / "Plugins").mkdir()
    assert is_shipped(plugin.install())
    assert [p.name for p in game_folder.iterdir()] == ["Plugins"]


def test_a_documents_folder_that_moved_is_followed(tmp_path, monkeypatch):
    moved = tmp_path / "New" / "The Lord of the Rings Online"
    moved.mkdir(parents=True)
    ConfigManager().change("DefaultRetailMode", {"plugin_script_log_path": tmp_path / "gone" / "Script.log"})
    monkeypatch.setattr(ConfigManager, "_detect_script_log_path", lambda self: str(moved / "Script.log"))
    assert ConfigManager().script_log_path == moved / "Script.log"
    assert plugin.install() == moved / "plugins" / "Dt192"


@pytest.mark.parametrize("old_log", [False, True])
def test_a_game_folder_left_in_the_home_documents_is_not_used(tmp_path, monkeypatch, old_log):
    real = tmp_path / "OneDrive" / "The Lord of the Rings Online"
    real.mkdir(parents=True)
    wrong = Path.home() / "Documents" / "The Lord of the Rings Online"
    (wrong / "plugins" / "Dt192").mkdir(parents=True, exist_ok=True)
    if old_log:
        (wrong / "Script.log").write_text("Dori\n")
    ConfigManager().change("DefaultRetailMode", {"plugin_script_log_path": wrong / "Script.log"})
    monkeypatch.setattr(ConfigManager, "_detect_script_log_path", lambda self: str(real / "Script.log"))
    assert ConfigManager().script_log_path == real / "Script.log"


def test_a_chosen_script_log_wins_when_its_folder_is_there(game_folder, tmp_path, monkeypatch):
    other = tmp_path / "other" / "Script.log"
    other.parent.mkdir()
    other.write_text("")
    monkeypatch.setattr(ConfigManager, "_detect_script_log_path", lambda self: str(other))
    assert ConfigManager().script_log_path == game_folder / "Script.log"


def test_a_chosen_script_log_is_kept_when_no_game_folder_is_found(tmp_path, monkeypatch):
    chosen = tmp_path / "not connected" / "Script.log"
    ConfigManager().change("DefaultRetailMode", {"plugin_script_log_path": chosen})
    monkeypatch.setattr(ConfigManager, "_detect_script_log_path", lambda self: str(tmp_path / "none" / "Script.log"))
    assert ConfigManager().script_log_path == chosen


# --- Staying up to date ---


def test_an_older_plugin_is_updated_and_other_files_stay(game_folder, capsys):
    folder = install_old(game_folder)
    others = [folder / "Other.plugin", folder / "getNPCName" / "notes.txt", game_folder / "plugins" / "Bags.plugin"]
    for other in others:
        other.write_text("mine")

    plugin.update()

    assert is_shipped(folder)
    assert [other.read_text() for other in others] == ["mine"] * 3
    assert "Restart the game" in capsys.readouterr().out


@pytest.mark.parametrize(
    "text",
    [
        OLD_PLUGIN.replace("0.1", "99.0"),
        OLD_PLUGIN.replace("0.1", re.search("<Version>(.+)</V", (SHIPPED / "getNPCName.plugin").read_text())[1]),
        "something else",
    ],
    ids=["newer", "same version", "unknown"],
)
def test_a_plugin_that_is_not_older_is_left_alone(game_folder, text):
    folder = install_old(game_folder, text=text)
    plugin.update()
    assert (folder / "getNPCName" / "Main.lua").read_text() == "old code"


def test_a_plugin_that_was_never_installed_is_not_installed_at_start(game_folder):
    plugin.update()
    assert list(game_folder.iterdir()) == []


def test_the_program_starts_when_the_installed_plugin_is_unreadable(game_folder, monkeypatch, caplog):
    folder = install_old(game_folder)
    monkeypatch.setattr("locale.getpreferredencoding", lambda do_setlocale: "utf-8")
    (folder / "getNPCName.plugin").write_bytes(b"\xff\xfe\x00\xd8")
    plugin.update()
    assert "could not be updated" in caplog.text


def test_the_program_starts_when_the_plugin_cannot_be_updated(game_folder, monkeypatch, caplog):
    install_old(game_folder)

    def refuse(path, content):
        raise PermissionError("no access")

    monkeypatch.setattr(plugin, "save_file", refuse)
    plugin.update()
    assert "no access" in caplog.text


@pytest.mark.parametrize("mode, updated", [("retail", True), ("static", True), ("echoes", False)])
def test_starting_a_mode_that_uses_the_plugin_updates_it(app, mode, updated):
    folder = install_old(app.script_log.parent)
    app.start("--mode", mode)
    assert is_shipped(folder) == updated
