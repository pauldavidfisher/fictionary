"""Merriam-Webster Collegiate Thesaurus: synonyms, related words and antonyms, plus weighted matching.

The Thesaurus is a separate Merriam-Webster product with its own key (MW_THESAURUS_KEY). Like the
dictionary, it is looked up one word at a time when a game needs it, never in bulk.

Weighting for an answer to "give a synonym of WORD (in this sense)":
    3  synonym listed for this sense
    2  related word for this sense, or a synonym listed for another sense of the word
    1  related word listed for another sense
    0  not in the thesaurus (antonyms are flagged so the game can say "That's an opposite!")
"""
import difflib
import json
import os
import re
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

_POOL = ThreadPoolExecutor(max_workers=4)

API_KEY = os.environ.get("MW_THESAURUS_KEY", "").strip()
URL = "https://www.dictionaryapi.com/api/v3/references/thesaurus/json/{}?key={}"
CREDIT = "Merriam-Webster's Collegiate® Thesaurus"
POS = {"noun": "n.", "verb": "v.", "adjective": "adj.", "adverb": "adv."}
TIER_LABEL = {3: "Synonym", 2: "Close", 1: "Related", 0: "Not listed"}

# For testing without the internet: MW_THES_FAKE_FILE points to a JSON file of {word: response}
_FAKE = None
if os.environ.get("MW_THES_FAKE_FILE"):
    with open(os.environ["MW_THES_FAKE_FILE"]) as f:
        _FAKE = json.load(f)
    API_KEY = API_KEY or "fake"


def enabled():
    return bool(API_KEY)


def _fetch(word, timeout=6):
    if _FAKE is not None:
        return _FAKE.get(word, ["suggestion"])
    url = URL.format(urllib.parse.quote(word.strip().lower()), API_KEY)
    req = urllib.request.Request(url, headers={"User-Agent": "FictionaryParty/1.0 (family game)"})
    # hard deadline: a slow or unreachable Merriam-Webster must never hang the game
    fut = _POOL.submit(_get, req, timeout)
    return fut.result(timeout=timeout + 2)


def _get(req, timeout):
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read().decode("utf-8"))


def _words(groups):
    out = []
    for group in groups or []:
        for item in group or []:
            wd = (item or {}).get("wd", "").strip()
            if wd and wd not in out:
                out.append(wd)
    return out


def _clean_def(dt):
    for part in dt or []:
        if part and part[0] == "text":
            t = re.sub(r"\{[^}]*\}", "", part[1])
            return " ".join(t.split()).strip(" ;:,.")
    return ""


def lookup(word, data=None):
    """{"w","pos","senses":[{"d","syn","rel","near","ant"}]} for exactly this word, or None."""
    word = (word or "").strip().lower()
    if not word:
        return None
    try:
        data = _fetch(word) if data is None else data
    except Exception:
        return None
    if not isinstance(data, list) or not data or not isinstance(data[0], dict):
        return None            # not found (MW returns a list of spelling suggestions)
    result = None
    for entry in data:
        meta = entry.get("meta") or {}
        if meta.get("offensive") or meta.get("id", "").split(":")[0].lower() != word:
            continue
        pos = POS.get(entry.get("fl", ""))
        if not pos:
            continue
        if result is None:
            result = {"w": word, "pos": pos, "senses": []}
        for block in entry.get("def") or []:
            for seq in block.get("sseq") or []:
                for item in seq:
                    if not item or item[0] != "sense":
                        continue
                    s = item[1]
                    result["senses"].append({
                        "d": _clean_def(s.get("dt")), "pos": pos,
                        "syn": _words(s.get("syn_list")), "rel": _words(s.get("rel_list")),
                        "near": _words(s.get("near_list")), "ant": _words(s.get("ant_list")),
                    })
    if result and not result["senses"]:
        return None
    return result


def pick_sense(info, min_syns=5):
    """The sense with the most synonyms (main part of speech first). None if too thin to play."""
    if not info:
        return None
    best = max(range(len(info["senses"])),
               key=lambda i: (info["senses"][i]["pos"] == info["pos"], len(info["senses"][i]["syn"])))
    return best if len(info["senses"][best]["syn"]) >= min_syns else None


# ---- matching ----------------------------------------------------------------

def norm(text):
    t = (text or "").lower().replace("’", "'").replace("-", " ")
    t = re.sub(r"[^a-z' ]", "", t)
    t = " ".join(t.split())
    for lead in ("to ", "a ", "an ", "the "):
        if t.startswith(lead) and len(t) > len(lead) + 2:
            t = t[len(lead):]
    return t


def _variants(a):
    """Simple word-ending variants so 'arbitrators', 'judged', 'refereeing' still match."""
    out = [a]
    def add(x):
        if len(x) >= 3 and x not in out:
            out.append(x)
    if a.endswith("ies"): add(a[:-3] + "y")
    if a.endswith("es"): add(a[:-2])
    if a.endswith("s") and not a.endswith("ss"): add(a[:-1])
    if a.endswith("ied"): add(a[:-3] + "y")
    if a.endswith("ed"): add(a[:-2]); add(a[:-1])
    if a.endswith("ing"): add(a[:-3]); add(a[:-3] + "e")
    if a.endswith("er"): add(a[:-2]); add(a[:-1])
    if a.endswith("ly"): add(a[:-2])
    # doubled consonant before ending: "stopped" -> "stop"
    for v in list(out):
        if len(v) > 4 and v[-1] == v[-2] and v[-1] not in "aeiouls":
            add(v[:-1])
    return out


def build_index(info, sense_i):
    """normalized answer -> (tier, display word, kind)."""
    idx = {}
    def put(words, tier, kind):
        for w in words:
            k = norm(w)
            if k and (k not in idx or idx[k][0] < tier):
                idx[k] = (tier, w, kind)
    target = info["senses"][sense_i]
    for i, s in enumerate(info["senses"]):
        if i != sense_i:
            put(s["rel"], 1, "rel")
            put(s["syn"], 2, "syn")
    put(target["rel"], 2, "rel")
    put(target["syn"], 3, "syn")
    ants = {}
    for s in info["senses"]:
        for w in s["ant"] + s["near"]:
            k = norm(w)
            if k and k not in idx:
                ants[k] = w
    return idx, ants


def score_answer(text, word, idx, ants):
    """{"text","tier","match","kind"} where kind is syn/rel/ant/self/none."""
    a = norm(text)
    res = {"text": " ".join((text or "").split())[:40], "tier": 0, "match": None, "kind": "none"}
    if not a:
        return None
    if a == norm(word) or norm(word) in _variants(a):
        res["kind"] = "self"
        return res
    for v in _variants(a):
        if v in idx:
            tier, disp, kind = idx[v]
            res.update(tier=tier, match=disp, kind=kind)
            return res
        if v in ants:
            res.update(match=ants[v], kind="ant")
            return res
    if len(a) >= 5:                                   # forgive a small typo
        close = difflib.get_close_matches(a, list(idx), n=1, cutoff=0.86)
        if close:
            tier, disp, kind = idx[close[0]]
            res.update(tier=tier, match=disp, kind=kind)
    return res
