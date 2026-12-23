"""Finds NPCs by name, and quests by title and text."""

import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from rapidfuzz import fuzz, process

from khazad.quests.building import open_database
from khazad.quests.corrections import read_corrections, user_corrections_file
from khazad.quests.player_names import (
    ALL_IDENTITY_VARS,
    extract_var_values,
    replace_player_vars,
)
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger

log = setup_logger("DATABASE")

# How well a text must fit the OCR text, from 0 to 1. On the retail screenshots the right text scores
# at least 0.93 and a wrong one at most 0.43. On the Echoes screenshots a wrong one scores at most 0.52.
MINIMUM_SCORE = 0.6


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

        # Normalized title → all quests with it, as (quest_id, title). Many quests share a title,
        # and OCR loses the punctuation in which others differ.
        cursor = self.conn.execute("SELECT quest_id, title, title_lower FROM quests")
        self._quests_by_title: Dict[str, List[Tuple[str, str]]] = {}
        for quest_id, title, title_lower in cursor.fetchall():
            self._quests_by_title.setdefault(self._normalize(title_lower), []).append((quest_id, title))

        # quest_id → list of (text_type, npc_name, text_content, order_index)
        cursor = self.conn.execute(
            "SELECT quest_id, text_type, npc_name, text_content, order_index "
            "FROM quest_text ORDER BY quest_id, order_index"
        )
        self._segments_by_quest: Dict[str, List[tuple]] = {}
        seg_count = 0
        for (
            quest_id,
            text_type,
            npc_name,
            text_content,
            order_index,
        ) in cursor.fetchall():
            self._segments_by_quest.setdefault(quest_id, []).append(
                (text_type, npc_name, text_content)
            )
            seg_count += 1

        # The text of each segment as it is compared: in lowercase, without the marks for the
        # player's name, race and class
        self._seg_cmp_text: Dict[str, List[str]] = {}
        for quest_id, segments in self._segments_by_quest.items():
            cmp_list = []
            for text_type, npc_name, text_content in segments:
                for var in ALL_IDENTITY_VARS:
                    text_content = text_content.replace(var, "")
                cmp_list.append(text_content.lower())
            self._seg_cmp_text[quest_id] = cmp_list

        log.info(
            f"Database ready: {len(self.all_names)} NPCs, "
            f"{len(self._segments_by_quest)} quests, "
            f"{seg_count} segments loaded in-memory"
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

    def _find_title(self, ocr_title: str) -> Optional[str]:
        """The normalized title in the database that looks most like the OCR title."""
        norm = self._normalize(ocr_title.lower())
        if not norm or norm in self._quests_by_title:
            return norm or None

        match = process.extractOne(
            norm, self._quests_by_title.keys(), scorer=fuzz.ratio, score_cutoff=60.0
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
            found = self._find_title(candidate)
            if found is None:
                continue
            score = fuzz.ratio(self._normalize(candidate.lower()), found)
            if score > best_score:
                best, best_score = found, score
        return self._quests_by_title[best][0][1] if best else None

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
        norm_title = self._find_title(title) if ocr_body else None
        if norm_title is None:
            return None

        ocr_clean = ocr_body.lower().strip()
        best_score = 0.0
        best: List[tuple] = []  # (quest_id, title, segment) of every text with the best score
        for quest_id, quest_title in self._quests_by_title[norm_title]:
            for cmp, segment in zip(
                self._seg_cmp_text.get(quest_id, []), self._segments_by_quest.get(quest_id, [])
            ):
                score = fuzz.ratio(ocr_clean, cmp) / 100.0
                if score > best_score:
                    best_score, best = score, []
                if score == best_score:
                    best.append((quest_id, quest_title, segment))

        if not best or best_score < MINIMUM_SCORE:
            log.info(f"Quest DB: no text fits '{title}' (best={best_score:.1%}, needed {MINIMUM_SCORE:.0%})")
            return None

        (quest_id, canonical_title, segment), speaker = self._choose_speaker(best, npc_name)
        text_type, _, db_text = segment

        # Extract identity values (name/race/class) from OCR and
        # resolve variables, falling back to configured character identity
        var_values = extract_var_values(ocr_body, db_text)
        clean_text = replace_player_vars(db_text, var_values, self._identity_fallbacks)
        player_name = (
            var_values.get("${PLAYER}")
            or self._identity_fallbacks.get("${PLAYER}")
            or "Traveler"
        )

        is_dialogue = text_type in ("bestower", "dialog")

        log.info(
            f"Quest DB match: '{canonical_title}' "
            f"[{text_type}] score={best_score:.1%} "
            f"player={player_name} vars={var_values or '-'}"
        )

        return {
            "quest_id": quest_id,
            "title": canonical_title,
            "text": clean_text,
            "npc_name": speaker,
            "text_type": text_type,
            "is_dialogue": is_dialogue,
            "player_name": player_name,
            "score": best_score,
        }

    @staticmethod
    def _choose_speaker(matches: List[tuple], clicked: Optional[str]) -> Tuple[tuple, Optional[str]]:
        """Choose between texts that fit equally well. Returns the match and the name of who speaks."""
        named = [match for match in matches if match[2][1]]
        if not named:
            return matches[0], None
        if clicked and len({match[2][1] for match in named}) > 1:
            def likeness(match):
                return fuzz.ratio(clicked.lower(), match[2][1].lower())

            closest = max(named, key=likeness)
            # Not exact: OCR reads the nameplate "Dori" as "Dor"
            if likeness(closest) < 70:
                return named[0], None
            return closest, closest[2][1]
        return named[0], named[0][2][1]
