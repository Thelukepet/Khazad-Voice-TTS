"""Fills in the player's name, race and class in quest text from the database."""

import difflib
import re
from typing import Dict, List, Optional, Tuple

from rapidfuzz import fuzz

# > Variables that carry player identity - kept in stored text as markers
# so they can be replaced at match time with the actual values read by OCR.
ALL_IDENTITY_VARS = ("${PLAYER}", "${PLAYER_NAME}", "${RACE}", "${CLASS}")

# > Last-resort replacements when neither OCR extraction nor the
# configured character identity provides a value.
_VAR_FALLBACKS = {
    "${PLAYER}": "Traveler",
    "${PLAYER_NAME}": "Traveler",
    "${RACE}": "adventurer",
    "${CLASS}": "adventurer",
}

# > Marker inside a DB token, e.g. ``${PLAYER},`` or ``friend ${CLASS}!``
_VAR_TOKEN_RE = re.compile(r"\$\{(?:PLAYER_NAME|PLAYER|RACE|CLASS)\}")

# > Alignment tuning: context words used to locate a variable in the OCR
# text, the maximum plausible length of an extracted value, and the
# fuzzy-score floor below which an anchor is considered not found.
_ANCHOR_TOKENS = 3
_MAX_VALUE_TOKENS = 4
_ANCHOR_SCORE_CUTOFF = 60.0

# > Punctuation trimmed from extracted values (straight and curly quotes)
_VALUE_STRIP = ".,!?;:'\"\u201c\u201d\u2018\u2019"


def _norm_token(token: str) -> str:
    """Lowercase a word and strip punctuation for fuzzy comparison."""
    return re.sub(r"[^a-z0-9]", "", token.lower())


def _find_anchor(
    ocr_norm: List[str], anchor: List[str], start: int, limit: Optional[int] = None
) -> Optional[int]:
    """Find the best fuzzy position of an anchor word sequence in OCR text.

    Searches OCR token windows beginning at index ``start`` (and, when
    ``limit`` is given, starting no later than ``limit``) and returns
    the index of the best match, or ``None`` when no window reaches the
    score cutoff. Early-exits on a perfect match.
    """
    n = len(anchor)
    hi = len(ocr_norm) - n + 1
    if limit is not None:
        hi = min(hi, limit + 1)
    if n == 0 or start >= hi:
        return None
    anchor_str = " ".join(anchor)
    best_pos: Optional[int] = None
    best_score = 0.0
    for pos in range(start, hi):
        score = fuzz.ratio(anchor_str, " ".join(ocr_norm[pos : pos + n]))
        if score > best_score:
            best_pos, best_score = pos, score
        if score >= 100.0:
            break
    return best_pos if best_score >= _ANCHOR_SCORE_CUTOFF else None


def _find_anchor_positions(
    ocr_norm: List[str], anchor: List[str], start: int
) -> List[Tuple[int, float]]:
    """All positions (with score) where the anchor matches above cutoff."""
    positions: List[Tuple[int, float]] = []
    n = len(anchor)
    if n == 0 or start + n > len(ocr_norm):
        return positions
    anchor_str = " ".join(anchor)
    for pos in range(start, len(ocr_norm) - n + 1):
        score = fuzz.ratio(anchor_str, " ".join(ocr_norm[pos : pos + n]))
        if score >= _ANCHOR_SCORE_CUTOFF:
            positions.append((pos, score))
    return positions


def _best_window_score(
    ocr_norm: List[str], anchor: List[str], start: int, limit: int
) -> float:
    """Best fuzzy score for the anchor against windows starting in [start, limit]."""
    n = len(anchor)
    hi = min(len(ocr_norm) - n + 1, limit + 1)
    if n == 0 or start >= hi:
        return 0.0
    anchor_str = " ".join(anchor)
    return max(
        fuzz.ratio(anchor_str, " ".join(ocr_norm[pos : pos + n]))
        for pos in range(start, hi)
    )


def extract_var_values(ocr_text: str, db_text: str) -> Dict[str, str]:
    """Extract identity-variable values by aligning OCR text with DB text.

    The game renders ``${PLAYER}``, ``${RACE}`` and ``${CLASS}`` on
    screen, so the OCR text contains the actual values. For every
    variable occurrence in the DB text, the surrounding words serve as
    anchors to locate the corresponding span in the OCR text; fuzzy
    anchor matching keeps this working through OCR noise.

    Returns
    -------
    dict[str, str]
        Maps variable names to extracted values; only variables whose
        value could be located are included.
    """
    values: Dict[str, str] = {}
    db_tokens = db_text.split()
    ocr_raw = ocr_text.split()
    if not db_tokens or not ocr_raw:
        return values
    ocr_norm = [_norm_token(t) for t in ocr_raw]

    for k, db_tok in enumerate(db_tokens):
        m = _VAR_TOKEN_RE.search(db_tok)
        if not m:
            continue
        var = m.group(0)
        if var in values:
            continue  # first successful extraction wins

        # Two variables back to back ("as a ${CLASS}, ${PLAYER}.") have no
        # local anchor between their rendered values - skip here and let
        # the global-alignment fallback below pair them positionally.
        prev_is_var = k > 0 and bool(_VAR_TOKEN_RE.search(db_tokens[k - 1]))
        next_is_var = (
            k + 1 < len(db_tokens) and bool(_VAR_TOKEN_RE.search(db_tokens[k + 1]))
        )
        if prev_is_var or next_is_var:
            continue

        # Context anchors: nearest non-variable words around the marker
        prefix: List[str] = []
        i = k - 1
        while i >= 0 and len(prefix) < _ANCHOR_TOKENS:
            if _VAR_TOKEN_RE.search(db_tokens[i]):
                break
            prefix.insert(0, _norm_token(db_tokens[i]))
            i -= 1
        suffix: List[str] = []
        i = k + 1
        while i < len(db_tokens) and len(suffix) < _ANCHOR_TOKENS:
            if _VAR_TOKEN_RE.search(db_tokens[i]):
                break
            suffix.append(_norm_token(db_tokens[i]))
            i += 1

        # Left anchor locates where the value starts. The anchor phrase
        # may occur several times in the text (e.g. "near the lake... near
        # the lake, ${PLAYER}!"), so every candidate is scored by how well
        # its prefix matches AND its suffix follows within the bounded
        # value span; the best combined score wins (ties: rightmost).
        start = 0
        if prefix:
            candidates = _find_anchor_positions(ocr_norm, prefix, 0)
            if not candidates:
                continue  # without the left anchor the span is a guess
            best: Optional[Tuple[float, int]] = None
            for cand_pos, cand_score in candidates:
                s = cand_pos + len(prefix)
                if suffix:
                    suffix_score = _best_window_score(
                        ocr_norm, suffix, s, s + _MAX_VALUE_TOKENS
                    )
                    if suffix_score < _ANCHOR_SCORE_CUTOFF:
                        continue
                    combined = cand_score + suffix_score
                else:
                    combined = cand_score
                if best is None or combined >= best[0]:
                    best = (combined, cand_pos)
            if best is None:
                continue
            start = best[1] + len(prefix)

        # Right anchor locates where the value ends
        if suffix:
            pos = _find_anchor(ocr_norm, suffix, start)
            end = (
                pos
                if pos is not None
                else min(start + _MAX_VALUE_TOKENS, len(ocr_raw))
            )
        else:
            end = min(start + _MAX_VALUE_TOKENS, len(ocr_raw))

        # No left anchor: keep only the words directly before the right one
        if not prefix and end - start > _MAX_VALUE_TOKENS:
            start = end - _MAX_VALUE_TOKENS

        if end <= start:
            # The value may have merged with the following word through
            # an ellipsis (e.g. "Luke...I" read as one token); recover it
            # from the head of the boundary token.
            if end == start and start < len(ocr_raw):
                tok = ocr_raw[start]
                if "..." in tok or "…" in tok:
                    head = re.split(r"\.\.\.+|…", tok)[0]
                    head = head.strip(_VALUE_STRIP)
                    if head:
                        values[var] = head
            continue
        value = " ".join(ocr_raw[start:end])
        value = re.split(r"\.\.\.+|…", value)[0].strip(_VALUE_STRIP)
        if not value:
            continue
        values[var] = value

    # Fallback for variables the anchor pass could not locate, e.g. two
    # variables back to back ("as a ${CLASS}, ${PLAYER}."): align the full
    # token sequences and pair values positionally inside replacement
    # blocks whose token counts match on both sides.
    if any(v in db_text and v not in values for v in ALL_IDENTITY_VARS):
        db_norm = [_norm_token(t) for t in db_tokens]
        # Only trust the global alignment when the OCR text is plausibly
        # the same text; the caller fuzzy-matches the segment first, but
        # keep a floor here so unrelated text cannot yield values.
        if fuzz.ratio(" ".join(db_norm), " ".join(ocr_norm)) < 50.0:
            return values
        sm = difflib.SequenceMatcher(None, db_norm, ocr_norm, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag != "replace":
                continue
            block = db_tokens[i1:i2]
            if not any(_VAR_TOKEN_RE.search(t) for t in block):
                continue
            ocr_block = ocr_raw[j1:j2]
            if len(block) != len(ocr_block):
                continue
            for db_tok, ocr_tok in zip(block, ocr_block):
                m = _VAR_TOKEN_RE.search(db_tok)
                if not m or m.group(0) in values:
                    continue
                value = ocr_tok.strip(_VALUE_STRIP)
                if value:
                    values[m.group(0)] = value

    # ${PLAYER_NAME} always carries the same value as ${PLAYER}
    if "${PLAYER}" in values:
        values.setdefault("${PLAYER_NAME}", values["${PLAYER}"])
    return values


def replace_player_vars(
    text: str,
    values: Dict[str, str],
    fallbacks: Optional[Dict[str, str]] = None,
) -> str:
    """Replace identity placeholders in matched DB text.

    Parameters
    ----------
    text : str
        DB text that may contain ``${PLAYER}``, ``${RACE}``, etc.
    values : dict[str, str]
        Values extracted from the OCR text, keyed by variable name.
    fallbacks : dict[str, str], optional
        Configured character identity, used when OCR extraction failed.

    Returns
    -------
    str
        Text with all identity variables resolved.
    """
    fallbacks = fallbacks or {}
    for var in ALL_IDENTITY_VARS:
        replacement = values.get(var) or fallbacks.get(var) or _VAR_FALLBACKS[var]
        text = text.replace(var, replacement)
    # A mark that the program does not know. Leave it out, so that the code is not spoken
    return re.sub(r"\s*\$\{[^}]*\}?", "", text)
