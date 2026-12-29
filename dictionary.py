"""Merriam-Webster lookups, one word at a time, as the game needs them.

Merriam-Webster's free API terms allow non-commercial use, up to 1,000 lookups a day, and do not
allow automated or bulk querying. So the game only looks a word up when a round needs it (or the
dasher taps "Look up"), and never stores the results beyond that game.
"""
import json
import os
import random
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

_POOL = ThreadPoolExecutor(max_workers=4)

API_KEY = os.environ.get("MW_API_KEY", "").strip()
URL = "https://www.dictionaryapi.com/api/v3/references/collegiate/json/{}?key={}"
CREDIT = "Merriam-Webster's Collegiate® Dictionary"

POS = {"noun": "n.", "verb": "v.", "adjective": "adj.", "adverb": "adv.", "interjection": "interj.",
       "preposition": "prep.", "conjunction": "conj."}

_here = os.path.dirname(os.path.abspath(__file__))
try:
    with open(os.path.join(_here, "candidates.txt")) as f:
        CANDIDATES = [w.strip() for w in f if w.strip()]
except OSError:
    CANDIDATES = []


# For testing without the internet: MW_FAKE_FILE points to a JSON file of {word: response}
_FAKE = None
if os.environ.get("MW_FAKE_FILE"):
    with open(os.environ["MW_FAKE_FILE"]) as f:
        _FAKE = json.load(f)
    API_KEY = API_KEY or "fake"
    CANDIDATES = list(_FAKE)


def enabled():
    return bool(API_KEY)


def _tidy(text):
    t = " ".join((text or "").split()).rstrip(". ;:").strip()
    if t and t[0].isupper() and not t.split(" ", 1)[0].isupper():
        t = t[0].lower() + t[1:]
    return t


def _fetch(word, timeout=6):
    if _FAKE is not None:
        return _FAKE.get(word, ["suggestion", "another"])
    url = URL.format(urllib.parse.quote(word.strip().lower()), API_KEY)
    req = urllib.request.Request(url, headers={"User-Agent": "FictionaryParty/1.0 (family game)"})
    # hard deadline: a slow or unreachable Merriam-Webster must never hang the game
    fut = _POOL.submit(_get, req, timeout)
    return fut.result(timeout=timeout + 2)


def _get(req, timeout):
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def senses(word, data=None):
    """All usable short definitions for exactly this word: [{"w","pos","d"}, ...] (max 4).
    Returns [] if the word isn't in the dictionary, is offensive, or is a name or abbreviation."""
    word = (word or "").strip().lower()
    if not word:
        return []
    if data is None:
        if not enabled():
            return []
        try:
            data = _fetch(word)
        except Exception:
            return []
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        return []  # not found: Merriam-Webster sends a list of spelling suggestions instead
    out = []
    for entry in data:
        if not isinstance(entry, dict):
            continue
        meta = entry.get("meta") or {}
        headword = str(meta.get("id", "")).split(":")[0]
        if headword != word or meta.get("offensive"):
            continue
        pos = POS.get(entry.get("fl", ""))
        if not pos:  # skips abbreviations, symbols, names, trademarks
            continue
        for d in entry.get("shortdef") or []:
            d = _tidy(d)
            if 8 <= len(d) <= 150 and word not in d.lower():
                out.append({"w": word, "pos": pos, "d": d})
    seen, uniq = set(), []
    for s in out:
        if s["d"] not in seen:
            seen.add(s["d"])
            uniq.append(s)
    return uniq[:4]


def random_word(used=(), tries=4):
    """A random obscure word with its primary definition, or None. Uses at most `tries` lookups."""
    if not enabled() or not CANDIDATES:
        return None
    for _ in range(tries):
        w = random.choice(CANDIDATES)
        if w in used:
            continue
        s = senses(w)
        if s:
            return dict(s[0], src="mw")
    return None
