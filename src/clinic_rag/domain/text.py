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
_SENTENCE_BREAK = re.compile(r"(?<=[.!?])\s+|\n+")
_CITATION_ONLY = re.compile(r"^(?:\[\d{1,2}(?:\s*,\s*\d{1,2})*\][\s.!?]*)+$")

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


def sentences(text: str) -> list[str]:
    """Split a text into sentences, stripping bullet markers (D16)."""
    stripped = text.strip()
    if not stripped:
        return []
    parts = _SENTENCE_BREAK.split(stripped)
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
