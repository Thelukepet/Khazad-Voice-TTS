"""Builds the database file from the source lists. The shipped database is filled already."""

import csv
import re
import sqlite3
import xml.etree.ElementTree as ET
from contextlib import closing
from pathlib import Path
from typing import Dict
from urllib.parse import quote

from khazad.settings.folders import ASSETS
from khazad.settings.logs import setup_logger

log = setup_logger("DATABASE")

# > Variables that are progress counters – stripped during ingest because
# they are never part of the narrated dialogue.
_COUNTER_VARS = {
    "${NUMBER}",
    "${TOTAL}",
    "${CURRENT}",
    "${MAX}",
    "${VALUE}",
    "${NOS}",
    "${NAME}",
}


# Colour, bold, underline and tab. One text in the game data has a colour without the word rgb.
_MARKUP = re.compile(r"</?(?:rgb|b|u)\b[^>]*>|<#[0-9A-Fa-f]+>|\\t")


def remove_markup(text: str) -> str:
    """Remove the codes for colour, letter style and tabs. The words between them stay."""
    return _MARKUP.sub("", text) if "<" in text or "\\" in text else text


def _clean_xml_text(text: str) -> str:
    """Clean resolved text from the XML database.

    Strips RGB markup tags, replaces ``\\q`` quote markers,
    removes counter variables, and normalises whitespace.
    Player-identity variables (``${PLAYER}``, ``${RACE}``, etc.)
    are **preserved** so they can be replaced at match time with
    the actual values from OCR.
    """
    if not text:
        return ""

    text = remove_markup(text).replace("\\q", '"')

    for var in _COUNTER_VARS:
        text = text.replace(var, "")

    text = re.sub(r"\s+", " ", text).strip()
    return text


def open_database(npc_csv_path: str, quests_xml: Path, labels_xml: Path) -> sqlite3.Connection:
    """Open the database next to the CSV file for reading only.

    Without contents it is built first. Not in the package: shipped files are never changed. To make a new database to
    ship, choose another folder with ``npc_data_path`` in config.ini.
    """
    log.info("Connecting to local database...")
    path = Path(npc_csv_path).with_suffix(".db").absolute()
    if not _is_filled(path):
        if ASSETS in path.parents:
            raise FileNotFoundError(f"The shipped database is missing or empty: {path}. Install the program again.")
        _build(path, npc_csv_path, quests_xml, labels_xml)
    return _open_read_only(path)


def _open_read_only(path: Path) -> sqlite3.Connection:
    place = quote(path.as_posix(), safe="/:")
    # Three slashes, also before C:/ on Windows
    return sqlite3.connect(f"file:///{place.removeprefix('/')}?mode=ro", uri=True, check_same_thread=False)


def _is_filled(path: Path) -> bool:
    if not path.exists():
        return False
    with closing(_open_read_only(path)) as conn:
        try:
            return all(conn.execute(f"SELECT 1 FROM {table} LIMIT 1").fetchone() for table in ("npcs", "quests"))
        except sqlite3.OperationalError:  # A table is missing
            return False


def _build(path: Path, npc_csv_path: str, quests_xml: Path, labels_xml: Path) -> None:
    with closing(sqlite3.connect(path)) as conn:
        _create_tables(conn)
        add_npcs(conn, npc_csv_path)
        if quests_xml.exists() and labels_xml.exists():
            add_quests(conn, str(quests_xml), str(labels_xml))
        else:
            log.warning(f"Quest XML files not found. Checked: {quests_xml}, {labels_xml}")


def _create_tables(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS npcs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            name_lower TEXT NOT NULL,
            gender TEXT,
            race TEXT,
            url TEXT
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_name_lower ON npcs(name_lower)
    """)

    # Quest tables
    conn.execute("""
        CREATE TABLE IF NOT EXISTS quests (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quest_id TEXT NOT NULL,
            title TEXT NOT NULL,
            title_lower TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_quest_title_lower
            ON quests(title_lower)
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS quest_text (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            quest_id TEXT NOT NULL,
            text_type TEXT NOT NULL,
            npc_name TEXT,
            text_content TEXT NOT NULL,
            order_index INTEGER NOT NULL,
            objective_index INTEGER
        )
    """)

    conn.execute("""
        CREATE INDEX IF NOT EXISTS idx_qt_quest_id ON quest_text(quest_id)
    """)


def add_npcs(conn: sqlite3.Connection, csv_path: str) -> None:
    """
    Import NPC data from CSV into the SQLite database.

    Uses ``csv.DictReader`` to read the CSV and ``executemany`` for
    efficient bulk insertion. Only runs when the table is empty.

    Parameters
    ----------
    csv_path : str
        Path to the ``npc_data.csv`` file.
    """
    cursor = conn.execute("SELECT COUNT(*) FROM npcs")
    count = cursor.fetchone()[0]
    if count > 0:
        return

    rows = []
    with open(csv_path, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(
                (
                    row["Name"],
                    row["Name"].lower().strip(),
                    row["Gender"],
                    row["Race"],
                    row["URL"],
                )
            )

    with conn:
        conn.executemany(
            "INSERT INTO npcs (name, name_lower, gender, race, url) VALUES (?, ?, ?, ?, ?)",
            rows,
        )
    log.info(f"Imported {len(rows)} NPCs from CSV")


def add_quests(
    conn: sqlite3.Connection, quests_xml_path: str, labels_xml_path: str
) -> None:
    """Parse datamined XML files and populate the quest tables.

    Resolves all ``key:hash1:hash2`` references using the labels file,
    cleans markup, substitutes variables, and inserts into SQLite.

    Parameters
    ----------
    quests_xml_path : str
        Path to ``quests.xml`` containing quest structure.
    labels_xml_path : str
        Path to ``quest_dialogue.xml`` containing localised strings.
    """
    cursor = conn.execute("SELECT COUNT(*) FROM quests")
    if cursor.fetchone()[0] > 0:
        return

    log.info("Building quest database from XML...")

    # 1. Load label lookup dict from dialogue XML
    log.info(f"  Parsing labels: {labels_xml_path}")
    labels_root = ET.parse(labels_xml_path).getroot()
    labels: Dict[str, str] = {}
    for label_elem in labels_root.findall(".//label"):
        key = label_elem.get("key")
        value = label_elem.get("value", "")
        if key and value:
            labels[key] = value
    log.info(f"  Loaded {len(labels)} label entries")

    # 2. Parse quests.xml
    log.info(f"  Parsing quests: {quests_xml_path}")
    quests_root = ET.parse(quests_xml_path).getroot()

    quest_rows = []
    text_rows = []
    quest_count = 0

    for quest_elem in quests_root.findall("quest"):
        quest_id = quest_elem.get("id", "")
        title = quest_elem.get("name", "")
        if not quest_id or not title:
            continue

        title_lower = title.lower().strip()
        quest_rows.append((quest_id, title, title_lower))
        order = 0

        # --- Description (narration) ---
        desc_key = quest_elem.get("description", "")
        if desc_key in labels:
            cleaned = _clean_xml_text(labels[desc_key])
            if cleaned:
                text_rows.append(
                    (quest_id, "description", None, cleaned, order, None)
                )
                order += 1

        # --- Bestower dialogue ---
        for bestower in quest_elem.findall("bestower"):
            best_key = bestower.get("text", "")
            best_npc = bestower.get("npcName")
            if best_key in labels:
                cleaned = _clean_xml_text(labels[best_key])
                if cleaned:
                    text_rows.append(
                        (quest_id, "bestower", best_npc, cleaned, order, None)
                    )
                    order += 1

        # --- Objectives ---
        for obj_elem in quest_elem.findall(".//objective"):
            obj_idx_str = obj_elem.get("index")
            obj_idx = int(obj_idx_str) if obj_idx_str else None

            # Objective description (narration)
            obj_key = obj_elem.get("text", "")
            if obj_key in labels:
                cleaned = _clean_xml_text(labels[obj_key])
                if cleaned:
                    text_rows.append(
                        (
                            quest_id,
                            "objective",
                            None,
                            cleaned,
                            order,
                            obj_idx,
                        )
                    )
                    order += 1

            # Dialog lines within objective (NPC speech)
            for dialog in obj_elem.findall("dialog"):
                dlg_key = dialog.get("text", "")
                dlg_npc = dialog.get("npcName")
                if dlg_key in labels:
                    cleaned = _clean_xml_text(labels[dlg_key])
                    if cleaned:
                        text_rows.append(
                            (
                                quest_id,
                                "dialog",
                                dlg_npc,
                                cleaned,
                                order,
                                obj_idx,
                            )
                        )
                        order += 1

        quest_count += 1
        if quest_count % 5000 == 0:
            log.info(f"  Processed {quest_count} quests...")

    # 3. Bulk insert
    with conn:
        conn.executemany(
            "INSERT INTO quests (quest_id, title, title_lower) VALUES (?, ?, ?)",
            quest_rows,
        )
        conn.executemany(
            "INSERT INTO quest_text "
            "(quest_id, text_type, npc_name, text_content, order_index, objective_index) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            text_rows,
        )

    log.info(
        f"  Imported {len(quest_rows)} quests with {len(text_rows)} text entries"
    )
