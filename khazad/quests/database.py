"""Finds NPCs by name, and quests by title and text."""

import csv
import os
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple

from rapidfuzz import fuzz, process

from khazad.quests.building import add_npcs, add_quests, open_database
from khazad.quests.player_names import (
    ALL_IDENTITY_VARS,
    extract_var_values,
    replace_player_vars,
)
from khazad.settings.config import ConfigManager
from khazad.settings.logs import setup_logger

log = setup_logger("DATABASE")


class NPCDatabaseSQLite:
    """
    SQLite-backed NPC database with exact and fuzzy name matching.

    Loads NPC data from CSV into a local SQLite database on first run, then uses indexed lookups.

    Parameters
    ----------
    db_path : str, optional
        Path to the source CSV file. The database will be created alongside
        it with a ``.db`` extension. If ``None``, reads the path from config.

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
            db_path = _cfg.get_str("Paths", "npc_data_path")

        # Connect to database / init database if not exists
        self.conn = open_database(db_path)

        # Player identity fallbacks from config, used when OCR extraction
        # fails. Empty strings mean "not configured" and are ignored, so
        # replacement falls through to the generic defaults.
        _cfg = ConfigManager()
        _name = _cfg.get_str("PlayerIdentity", "character_name").strip()
        self._identity_fallbacks = {
            "${PLAYER}": _name,
            "${PLAYER_NAME}": _name,
            "${RACE}": _cfg.get_str("PlayerIdentity", "character_race").strip(),
            "${CLASS}": _cfg.get_str("PlayerIdentity", "character_class").strip(),
        }

        # Fill NPC table if empty
        cursor = self.conn.execute("SELECT COUNT(*) FROM npcs")
        count = cursor.fetchone()[0]
        if count == 0:
            add_npcs(self.conn, db_path)

        # Cache all npc names for fuzzy matching
        cursor = self.conn.execute("SELECT name_lower FROM npcs")
        self.all_names = sorted(set(row[0] for row in cursor.fetchall()))

        # Manual NPC additions / corrections (highest-priority lookups)
        self._csv_path = db_path
        self._manual_npcs = {}
        self._load_manual_additions()

        # Fill quest tables if empty
        cursor = self.conn.execute("SELECT COUNT(*) FROM quests")
        quest_count = cursor.fetchone()[0]
        if quest_count == 0:
            _cfg = ConfigManager()
            quests_xml = _cfg.get_str("Paths", "quests_xml_path")
            labels_xml = _cfg.get_str("Paths", "quest_labels_xml_path")
            if os.path.exists(quests_xml) and os.path.exists(labels_xml):
                add_quests(self.conn, quests_xml, labels_xml)
            else:
                log.warning(
                    f"Quest XML files not found. Checked: {quests_xml}, {labels_xml}"
                )

        # --- Load quest data into memory for fast lookups ---

        # title_lower → (quest_id, canonical_title)
        cursor = self.conn.execute("SELECT quest_id, title, title_lower FROM quests")
        self._quest_by_title: Dict[str, tuple] = {}
        self._quest_by_norm: Dict[str, tuple] = {}  # normalized title → result
        for quest_id, title, title_lower in cursor.fetchall():
            entry = (quest_id, title)
            self._quest_by_title[title_lower] = entry
            # Index every quest under its normalized title, not just the
            # ones where normalization changed something: the fuzzy layer
            # searches only this index, so punctuation-free titles must be
            # present here too or OCR noise on them can never be corrected.
            self._quest_by_norm[self._normalize(title_lower)] = entry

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

        # Pre-compute lowercase comparison text for each segment
        # (avoids repeated .lower() calls during matching)
        self._seg_cmp_text: Dict[str, List[str]] = {}
        for quest_id, segments in self._segments_by_quest.items():
            cmp_list = []
            for text_type, npc_name, text_content in segments:
                cmp = text_content.lower()
                for var in ALL_IDENTITY_VARS:
                    cmp = cmp.replace(var, "")
                cmp_list.append(cmp)
            self._seg_cmp_text[quest_id] = cmp_list

        log.info(
            f"Database ready: {len(self.all_names)} NPCs, "
            f"{len(self._quest_by_title)} quests, "
            f"{seg_count} segments loaded in-memory"
        )

    def _load_manual_additions(self) -> None:
        """Load manually-corrected NPCs from data/npc_manual.csv.

        These override any fuzzy/failing lookups: NPCs missing from the
        LOTRO Companion dataset (e.g. starter-instance characters) or
        with wrong race data can be corrected here. Format:

            Name,Gender,Race

        Race must be one of: dwarf, elf, hobbit, man.
        """
        manual_path = Path(getattr(self, "_csv_path", "")).parent / "npc_manual.csv"
        if not manual_path.exists():
            return
        count = 0
        with open(manual_path, newline="", encoding="utf-8") as f:
            for row in csv.reader(f):
                if not row or row[0].strip().startswith("#"):
                    continue
                if len(row) < 3:
                    continue
                nm, gender, race = row[0].strip(), row[1].strip(), row[2].strip()
                nm_lower = nm.lower()
                self._manual_npcs[nm_lower] = (gender.capitalize(), race.capitalize())
                count += 1
        # Also register in the in-memory name list so fuzzy finds them
        if count:
            log.info(f"Loaded {count} manual NPC additions from npc_manual.csv")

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

    def _resolve_quest_id(self, ocr_title: str):
        """Find a quest by OCR title. Returns (quest_id, canonical_title) or (None, None)."""
        if not ocr_title:
            return None, None

        raw = ocr_title.lower().strip()

        # Layer 1: exact match
        if raw in self._quest_by_title:
            return self._quest_by_title[raw]

        # Layer 2: normalised match (strips quotes, semicolons, etc.)
        norm = self._normalize(raw)
        if norm in self._quest_by_norm:
            return self._quest_by_norm[norm]

        # Also try normalised as a plain key (handles case where DB title
        # has no punctuation but OCR added some)
        if norm in self._quest_by_title:
            return self._quest_by_title[norm]

        # Layer 3: RapidFuzz across all normalized titles
        # We drop the old word-overlap pre-filter because RapidFuzz is fast enough
        # to check all quests instantly, and it handles split/mutated words perfectly.
        match = process.extractOne(
            norm, self._quest_by_norm.keys(), scorer=fuzz.ratio, score_cutoff=60.0
        )

        if match:
            best_norm_tl, score, _ = match
            result = self._quest_by_norm.get(best_norm_tl)
            if result:
                log.info(
                    f"Quest title match: '{ocr_title}' -> '{result[1]}' "
                    f"(score={score:.1f}%)"
                )
                return result

        return None, None

    def resolve_quest_id_best(self, candidates: List[str]):
        """Resolve the best-matching quest from several OCR title candidates.

        Different threshold passes read dim/bright title bars differently;
        each candidate is resolved against the database and ranked by the
        fuzzy score it achieved, so the most plausible reading wins.

        Parameters
        ----------
        candidates : list[str]
            OCR readings of the quest title (e.g. from
            ``run_title_ocr_candidates``).

        Returns
        -------
        tuple
            (quest_id, canonical_title) or (None, None).
        """
        best = (None, None, -1.0)
        for cand in candidates:
            if not cand:
                continue
            quest_id, title = self._resolve_quest_id(cand)
            if not quest_id:
                continue
            score = fuzz.ratio(
                self._normalize(cand.lower()), self._normalize(title.lower())
            )
            if score > best[2]:
                best = (quest_id, title, score)
        return best[0], best[1]

    def match_quest_text(self, ocr_title: str, ocr_body: str) -> Optional[Dict]:
        """Fuzzy-match OCR body text against in-memory DB to find pristine text.

        Resolves the quest by title via dict lookup, then compares the OCR
        body against every text segment using :class:`difflib.SequenceMatcher`.
        Segment comparison text is pre-computed at init time.

        Parameters
        ----------
        ocr_title : str
            The quest title as read by OCR.
        ocr_body : str
            The quest body text as read by OCR.

        Returns
        -------
        dict | None
            ``{text, npc_name, text_type, is_dialogue, player_name, score}``
            or ``None`` when no quest or no segment matches.
        """
        if not ocr_body:
            return None

        quest_id, canonical_title = self._resolve_quest_id(ocr_title)
        if not quest_id:
            return None

        segments = self._segments_by_quest.get(quest_id)
        if not segments:
            return None

        cmp_texts = self._seg_cmp_text[quest_id]

        # Fuzzy match: find the DB segment that best matches the OCR body
        ocr_clean = ocr_body.lower().strip()
        best_score = 0.0
        best_idx = -1

        for i, cmp in enumerate(cmp_texts):
            score = fuzz.ratio(ocr_clean, cmp) / 100.0
            if score > best_score:
                best_score = score
                best_idx = i

        if best_score < 0.5 or best_idx < 0:
            if best_score >= 0.4:
                # Near-miss: worth seeing in logs to tune the threshold
                log.info(
                    f"Quest DB: near-miss for '{canonical_title}' "
                    f"(best={best_score:.1%}, below 0.5 floor)"
                )
            else:
                log.info(
                    f"Quest DB: no segment matched '{canonical_title}' "
                    f"(best={best_score:.1%})"
                )
            return None

        text_type, npc_name, db_text = segments[best_idx]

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
            "text": clean_text,
            "npc_name": npc_name,
            "text_type": text_type,
            "is_dialogue": is_dialogue,
            "player_name": player_name,
            "score": best_score,
        }
