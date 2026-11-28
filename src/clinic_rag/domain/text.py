"""Spanish text normalization, tokenization and stemming.

The same analyzer is used for indexing and querying (S12): NFKC, lowercase,
word tokenization, Spanish stopword removal, Snowball stemming and accent
folding. Keeping it in the pure domain layer makes it property-testable without
I/O and guarantees the index and the query cannot drift.
"""

from __future__ import annotations

import re
import unicodedata

import snowballstemmer

_INVISIBLE = re.compile("[\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]")
_WORD = re.compile(r"[^\W_]+")
_BULLET = re.compile(r"^\s*(?:[-*\u2022]|\d+[.)])\s+")
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+")
_NEWLINE_BREAK = re.compile(r"\n+")
_WORD_BEFORE_DOT = re.compile(r"([^\W_]+)\.$")
_CITATION_ONLY = re.compile(r"^(?:\[\d{1,2}(?:\s*,\s*\d{1,2})*\][\s.!?]*)+$")

#: Abbreviations that keep their period inside a sentence (T25). Compared
#: case-insensitively; ``p``/``ej`` cover the two-dot form ``p. ej.``.
ABBREVIATIONS: frozenset[str] = frozenset(
    {
        "dr",
        "dra",
        "sr",
        "sra",
        "srta",
        "lcdo",
        "lcda",
        "ing",
        "odont",
        "esp",
        "av",
        "ud",
        "uds",
        "etc",
        "p",
        "ej",
        "no",
        "nro",
        "tel",
    }
)

_ORDINAL_MARKS = frozenset({"º", "ª", "°"})
_DECIMAL_LOOKBACK = 2


STOPWORDS: frozenset[str] = frozenset(
    """
    a al algo algunas algunos ante antes como con contra cual cuál cuales cuáles
    cuando cuándo cuanto cuánto cuanta cuánta cuantos cuántos cuantas cuántas de
    del desde donde dónde durante e el ella ellas ello ellos en entre era eran es
    esa esas ese eso esos esta está están estar estas este esto estos fue fueron
    ha han hasta hay la las le les lo los me mi mis mucho muy más mí ni no nos
    nosotros o os otra otras otro otros para pero poco por porque qué que quien
    quién quienes se ser si sí sin sobre son su sus también tan tanto te tiene
    tienen todo todos tu tus tú un una uno unos unas y ya yo puede pueden puedo
    hacer hago hacen quiero quisiera favor hola gracias buenas buenos días tardes
    noches
    """.split()  # noqa: SIM905 - one word per line reads better than a 130-item literal
)

_STEMMER = snowballstemmer.stemmer("spanish")


def normalize(text: str) -> str:
    """Apply NFKC and remove zero-width, bidi and BOM characters."""
    return _INVISIBLE.sub("", unicodedata.normalize("NFKC", text))


def fold(text: str) -> str:
    """Return lowercase text with combining accents removed."""
    decomposed = unicodedata.normalize("NFKD", text)
    return "".join(char for char in decomposed if not unicodedata.combining(char)).lower()


_FOLDED_STOPWORDS: frozenset[str] = frozenset(fold(word) for word in STOPWORDS)


def tokenize(text: str) -> list[str]:
    """Split normalized text into lowercase word tokens, dropping stopwords.

    A token is dropped when it matches a stopword before folding *or* after
    folding. The second check makes the analyzer idempotent for accented
    variants such as "sé" (folded to the stopword "se").
    """
    tokens = _WORD.findall(normalize(text).lower())
    return [
        token
        for token in tokens
        if not (len(token) == 1 and token.isalpha())
        and token not in STOPWORDS
        and fold(token) not in _FOLDED_STOPWORDS
    ]


def analyze(text: str, *, stem: bool = True) -> list[str]:
    """Return the analyzed token list used by both the index and the queries."""
    result: list[str] = []
    for token in tokenize(text):
        stemmed = _STEMMER.stemWord(token) if stem and token.isalpha() else token
        result.append(fold(stemmed))
    return result


def content_tokens(text: str) -> list[str]:
    """Return folded, non-stemmed content words (used for lightweight overlap)."""
    return [fold(token) for token in tokenize(text)]


def _keeps_sentence_together(line: str, boundary: int) -> bool:
    """Return True when the period before ``boundary`` does not end a sentence.

    ``boundary`` is the index of the whitespace that follows the punctuation.
    Spanish abbreviations (``Dra.``), single capital initials (``V. Mendoza``),
    decimals (``1. 5``) and ordinals (``3. º``) keep the text together.
    """
    if line[boundary - 1] != ".":
        return False
    remainder = line[boundary:].lstrip()
    if (
        boundary >= _DECIMAL_LOOKBACK
        and line[boundary - 2].isdigit()
        and (remainder[:1].isdigit() or remainder[:1] in _ORDINAL_MARKS)
    ):
        return True
    match = _WORD_BEFORE_DOT.search(line[:boundary])
    token = match.group(1) if match is not None else ""
    if len(token) == 1 and token.isupper():
        return True
    lower = token.lower()
    if lower == "no":
        # "No." is an abbreviation only before a number ("No. 12"); as a
        # one-word answer it closes the sentence ("No. Solo de lunes…").
        return remainder[:1].isdigit()
    if lower == "etc":
        # "etc." stays inside a list that continues in lowercase but is
        # sentence-final before a capitalised word ("etc. Gracias.").
        return not remainder[:1].isupper()
    return lower in ABBREVIATIONS


def _split_line(line: str) -> list[str]:
    """Split one logical line at sentence-ending punctuation."""
    parts: list[str] = []
    start = 0
    for match in _SENTENCE_BREAK.finditer(line):
        boundary = match.start()
        if _keeps_sentence_together(line, boundary):
            continue
        parts.append(line[start:boundary])
        start = boundary
    parts.append(line[start:])
    return parts


def sentences(text: str) -> list[str]:
    """Split a text into sentences, stripping bullet markers (D16).

    Newlines always break sentences; within a line, periods only break when
    they are not part of a known Spanish abbreviation, a single capital
    initial, a decimal or an ordinal (T25).
    """
    stripped = text.strip()
    if not stripped:
        return []
    parts: list[str] = []
    for line in _NEWLINE_BREAK.split(stripped):
        parts.extend(_split_line(line))
    result: list[str] = []
    for part in parts:
        clean = _BULLET.sub("", part).strip()
        if not clean:
            continue
        if result and _CITATION_ONLY.match(clean):
            result[-1] = f"{result[-1]} {clean}"
            continue
        result.append(clean)
    return result
