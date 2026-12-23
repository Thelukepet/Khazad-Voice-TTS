"""Finds NPCs by name, and quests by title and text."""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from rapidfuzz import fuzz, process

from khazad.quests.building import open_database, remove_markup
from khazad.quests.corrections import read_corrections, user_corrections_file
from khazad.quests.player_names import (
    ALL_IDENTITY_VARS,
    extract_var_values,
    replace_player_vars,
)
from khazad.quests.word_choices import Player, all_versions, fill_choices_from_screen
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger

log = setup_logger("DATABASE")

# How well a text must fit the OCR text, from 0 to 1. On the retail screenshots the right text scores
# at least 0.93 and a wrong one at most 0.43. On the Echoes screenshots a wrong one scores at most 0.52.
MINIMUM_SCORE = 0.6

# The game has a few texts where the name of the NPC was never filled in
_NAME_MISSING = "I NEED A NAME"


@dataclass(frozen=True)
class Passage:
    """One text of a quest, and who says it."""

    quest_id: str
    title: str
    text_type: str
    npc_name: Optional[str]
    text: str
    # In lowercase, without the marks for the player's name, race and class. More than one when the text has
    # choices, such as ${PLAYER:sister[f]|brother}.
    compare_texts: Tuple[str, ...]


class NPCDatabaseSQLite:
    """
    SQLite-backed NPC database with exact and fuzzy name matching.

    The database is opened for reading only.

    Parameters
    ----------
    db_path : str, optional
        Path to the source CSV file, with the database next to it as ``.db``.
        If ``None``, the shipped one is used, or the one chosen in config.ini.

    Attributes
    ----------
    conn : sqlite3.Connection
        The active SQLite connection.
    all_names : list[str]
        Sorted list of lowercase NPC names, cached for fuzzy matching.
    title_count : int
        How many different quest titles there are.
    """

    def __init__(self, db_path: Optional[str] = None):
        if db_path is None:
            _cfg = ConfigManager()
            db_path = str(_cfg.get_path("npc_data_path"))

        # Player identity fallbacks from config, used when OCR extraction
        # fails. Empty strings mean "not configured" and are ignored, so
        # replacement falls through to the generic defaults.
        _cfg = ConfigManager()
        self.conn = open_database(
            db_path, _cfg.get_path("quests_xml_path"), _cfg.get_path("quest_labels_xml_path")
        )
        _name = _cfg.get_str("PlayerIdentity", "character_name").strip()
        self._identity_fallbacks = {
            "${PLAYER}": _name,
            "${PLAYER_NAME}": _name,
            "${RACE}": _cfg.get_str("PlayerIdentity", "character_race").strip(),
            "${CLASS}": _cfg.get_str("PlayerIdentity", "character_class").strip(),
        }

        # Cache all npc names for fuzzy matching
        cursor = self.conn.execute("SELECT name_lower FROM npcs")
        self.all_names = sorted(set(row[0] for row in cursor.fetchall()))

        # Manual NPC additions / corrections (highest-priority lookups)
        self._manual_npcs = {}
        self._load_manual_additions(Path(db_path).with_name("npc_manual.csv"))

        # --- Load quest data into memory for fast lookups ---

        # Normalized title → the passages of all quests with it. Many quests share a title, and OCR
        # loses the punctuation in which others differ.
        self._passages_by_title: Dict[str, List[Passage]] = {}
        # Normalized title → the title as the game writes it
        self._titles: Dict[str, str] = {}
        quests = {}
        for quest_id, title, title_lower in self.conn.execute(
            "SELECT quest_id, title, title_lower FROM quests"
        ):
            key = self._normalize(title_lower)
            quests[quest_id] = (key, title)
            self._titles.setdefault(key, title)

        passage_count = 0
        for quest_id, text_type, npc_name, text in self.conn.execute(
            "SELECT quest_id, text_type, npc_name, text_content "
            "FROM quest_text ORDER BY quest_id, order_index"
        ):
            if quest_id not in quests:
                continue
            key, title = quests[quest_id]
            text = remove_markup(text)
            compare_texts = tuple(self._without_identity(version).lower() for version in all_versions(text))
            self._passages_by_title.setdefault(key, []).append(
                Passage(
                    quest_id, title, text_type, None if npc_name == _NAME_MISSING else npc_name, text, compare_texts
                )
            )
            passage_count += 1

        self.title_count = len(self._titles)
        log.info(
            f"Database ready: {len(self.all_names)} NPCs, "
            f"{len(quests)} quests, "
            f"{passage_count} passages loaded in-memory"
        )

    def _load_manual_additions(self, shipped: Path) -> None:
        """Load the NPC corrections: the shipped ones, and then the user's own, which go first.

        They add NPCs that the database does not have, such as characters in the starter areas, and correct wrong races.
        """
        for path in (shipped, user_corrections_file()):
            corrections = read_corrections(path)
            self._manual_npcs.update({key: (gender, race) for key, (_, gender, race) in corrections.items()})
            if corrections:
                log.info(f"Loaded {len(corrections)} NPC corrections from {path}")

    def lookup(self, name: str) -> Tuple[Optional[str], Optional[str], str]:
        """
        Find an NPC by name using exact then fuzzy matching.

        Parameters
        ----------
        name : str
            The name to look up (e.g., from OCR).

        Returns
        -------
        tuple[str | None, str | None, str]
            Returns ``(Gender, Race, RealName)``. Gender and Race will be
            ``None`` if no match is found. RealName returns the corrected
            name if matched, or the original input if not.
        """
        if not name:
            return None, None, name

        # 0. Manual additions (highest priority)
        manual = getattr(self, "_manual_npcs", {}).get(name.lower().strip())
        if manual:
            gender, race = manual
            return gender, race, name.strip()

        # 1. Exact match
        cursor = self.conn.execute(
            "SELECT gender, race, name FROM npcs WHERE name_lower = ?",
            (name.lower().strip(),),
        )
        row = cursor.fetchone()

        if row:
            return row[0], row[1], row[2]

        query = name.lower().strip()

        # Token-aware fuzzy matching. Plain fuzz.ratio lets a shared title
        # word ("Foreman Otur" -> "Foreman Rosethorn", 75.9) override the
        # actually-identifying tokens. Score = 0.5*ratio + 0.5*token_set_ratio,
        # and the candidate's surname token must fuzzily match the query's
        # surname token when both have one.
        query_tokens = query.split()
        query_surname = query_tokens[-1] if len(query_tokens) > 1 else None

        candidates = process.extract(
            query,
            self.all_names,
            scorer=fuzz.ratio,
            score_cutoff=60.0,
            limit=20,
        )
        best = None
        for cand_name, cand_score, _ in candidates:
            cand_tokens = cand_name.split()
            cand_surname = cand_tokens[-1] if len(cand_tokens) > 1 else None
            if query_surname and cand_surname:
                surname_score = fuzz.ratio(query_surname, cand_surname)
                if surname_score < 70.0:
                    # Surnames don't correspond - different NPC
                    continue
            combined = 0.5 * cand_score + 0.5 * fuzz.token_set_ratio(query, cand_name)
            if best is None or combined > best[1]:
                best = (cand_name, combined)

        if best:
            best_match = best[0]
            cursor = self.conn.execute(
                "SELECT gender, race, name FROM npcs WHERE name_lower = ?",
                (best_match,),
            )
            row = cursor.fetchone()
            if row:
                log.info(f"Fuzzy match: '{name}' -> '{row[2]}' ({best[1]:.0f})")
                return row[0], row[1], row[2]

        return None, None, name

    _NON_ALPHA = re.compile(r"[^a-z0-9 ]")
    _MULTI_SPACE = re.compile(r"  +")

    @classmethod
    def _normalize(cls, title: str) -> str:
        """Strip punctuation and collapse whitespace."""
        return cls._MULTI_SPACE.sub(" ", cls._NON_ALPHA.sub("", title)).strip()

    def _closest_title_key(self, ocr_title: str) -> Optional[str]:
        """The normalized title in the database that looks most like the OCR title."""
        norm = self._normalize(ocr_title.lower())
        if not norm or norm in self._titles:
            return norm or None

        match = process.extractOne(
            norm, self._titles.keys(), scorer=fuzz.ratio, score_cutoff=60.0
        )
        if match is None:
            return None
        log.info(f"Quest title match: '{ocr_title}' -> '{match[0]}' (score={match[1]:.1f}%)")
        return match[0]

    def find_title(self, candidates: List[str]) -> Optional[str]:
        """Find the quest title that fits one of several OCR readings best.

        The colour passes read dim and bright title bars differently, so each reading is looked up
        and the one closest to a title in the database wins.
        """
        best, best_score = None, -1.0
        for candidate in candidates:
            found = self._closest_title_key(candidate)
            if found is None:
                continue
            score = fuzz.ratio(self._normalize(candidate.lower()), found)
            if score > best_score:
                best, best_score = found, score
        return self._titles[best] if best else None

    def match_quest_text(
        self, title: str, ocr_body: str, npc_name: Optional[str] = None
    ) -> Optional[Dict]:
        """Find the database text that is on the screen.

        The OCR text is compared with every text of every quest with this title.

        Parameters
        ----------
        title : str
            The quest title, as OCR read it or from :meth:`find_title`.
        ocr_body : str
            The quest text as OCR read it.
        npc_name : str, optional
            The NPC that was clicked. Decides between texts that fit equally well.

        Returns
        -------
        dict | None
            ``{quest_id, title, text, npc_name, text_type, is_dialogue, player_name, score}``.
            ``npc_name`` is ``None`` when the database cannot tell who speaks.
            ``None`` when no text fits for at least ``MINIMUM_SCORE``.
        """
        title_key = self._closest_title_key(title) if ocr_body else None
        if title_key is None:
            return None

        ocr_clean = ocr_body.lower().strip()
        best_score = 0.0
        best: List[Passage] = []  # Every passage with the best score
        for passage in self._passages_by_title.get(title_key, []):
            score = max(fuzz.ratio(ocr_clean, text) for text in passage.compare_texts) / 100.0
            if score > best_score:
                best_score, best = score, []
            if score == best_score:
                best.append(passage)

        if not best or best_score < MINIMUM_SCORE:
            log.info(f"Quest DB: no text fits '{title}' (best={best_score:.1%}, needed {MINIMUM_SCORE:.0%})")
            return None

        passage, speaker = self._choose_speaker(best, npc_name)

        # Extract identity values (name/race/class) from OCR and
        # resolve variables, falling back to configured character identity
        text = fill_choices_from_screen(passage.text, ocr_body, self._player())
        var_values = extract_var_values(ocr_body, text)
        clean_text = replace_player_vars(text, var_values, self._identity_fallbacks)
        player_name = (
            var_values.get("${PLAYER}")
            or self._identity_fallbacks.get("${PLAYER}")
            or "Traveler"
        )

        is_dialogue = passage.text_type in ("bestower", "dialog")

        log.info(
            f"Quest DB match: '{passage.title}' "
            f"[{passage.text_type}] score={best_score:.1%} "
            f"player={player_name} vars={var_values or '-'}"
        )

        return {
            "quest_id": passage.quest_id,
            "title": passage.title,
            "text": clean_text,
            "npc_name": speaker,
            "text_type": passage.text_type,
            "is_dialogue": is_dialogue,
            "player_name": player_name,
            "score": best_score,
        }

    @staticmethod
    def _without_identity(text: str) -> str:
        for var in ALL_IDENTITY_VARS:
            text = text.replace(var, "")
        return text

    @staticmethod
    def _player() -> Player:
        """The player in the settings. Read each time, because Voice Lab can change it."""
        settings = ConfigManager()
        return Player.from_settings(
            *(settings.get_str("PlayerIdentity", f"character_{key}").strip() for key in ("gender", "race", "class"))
        )

    @staticmethod
    def _choose_speaker(
        passages: List[Passage], clicked: Optional[str]
    ) -> Tuple[Passage, Optional[str]]:
        """Choose between passages that fit equally well. Returns one, and the name of who speaks."""
        named = [passage for passage in passages if passage.npc_name]
        if not named:
            return passages[0], None
        if not clicked or len({passage.npc_name for passage in named}) == 1:
            return named[0], named[0].npc_name

        def likeness(passage: Passage) -> float:
            return fuzz.ratio(clicked.lower(), passage.npc_name.lower())

        closest = max(named, key=likeness)
        # Not exact: OCR reads the nameplate "Dori" as "Dor"
        if likeness(closest) < 70:
            return named[0], None
        return closest, closest.npc_name
