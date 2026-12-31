#!/usr/bin/env python3
"""Keep only English idioms from Kaikki's Wiktionary data, reading it as it streams in.

Usage (in Terminal, from the folder this file is in):
    curl -L https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl | python3 idioms_filter.py

It writes english-idioms.jsonl.gz next to this script: one line per idiom with its meanings and
labels such as US, UK, British, informal, dated. Nothing else is kept. Data: Wiktionary, CC BY-SA.
"""
import gzip
import json
import os
import sys

IDIOM_CATS = {"English idioms", "English proverbs", "English similes", "English catchphrases"}
KEEP_TAGS = {"US", "UK", "British", "American", "Australia", "Canada", "Ireland", "Scotland", "New-Zealand",
             "informal", "colloquial", "slang", "dated", "archaic", "obsolete", "rare", "humorous",
             "idiomatic", "figuratively", "vulgar", "derogatory", "offensive", "euphemistic", "proverb"}


def cat_names(obj):
    out = set()
    for c in obj.get("categories", []) or []:
        out.add(c.get("name", "") if isinstance(c, dict) else str(c))
    return out


def main():
    out_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "english-idioms.jsonl.gz")
    kept = seen = 0
    with gzip.open(out_path, "wt", encoding="utf-8") as out:
        for line in sys.stdin:
            seen += 1
            if seen % 200000 == 0:
                print(f"  read {seen:,} entries, kept {kept:,} idioms…", file=sys.stderr, flush=True)
            if '"English' not in line and '"idiomatic"' not in line and '"proverb"' not in line:
                continue                       # quick skip before parsing
            try:
                e = json.loads(line)
            except ValueError:
                continue
            if e.get("lang_code") != "en" or " " not in e.get("word", "").strip():
                continue
            top_cats = cat_names(e)
            senses, marked = [], []
            for s in e.get("senses", []) or []:
                tags = set(s.get("tags", []) or []) | set(s.get("raw_tags", []) or [])
                cats = cat_names(s) | top_cats
                own = "idiomatic" in tags or bool(cat_names(s) & IDIOM_CATS)
                idiom = own or bool(top_cats & IDIOM_CATS) or e.get("pos") == "proverb"
                gl = s.get("glosses") or s.get("raw_glosses") or []
                if not idiom or not gl:
                    continue
                if own:
                    marked.append(len(senses))
                ex = next((x.get("text") for x in s.get("examples", []) or [] if x.get("text")), None)
                senses.append({"gloss": gl[-1], "tags": sorted(tags & KEEP_TAGS),
                               "cats": sorted(c for c in cats if "English" in c and ("idiom" in c or "proverb" in c
                                              or "American" in c or "British" in c)),
                               "example": ex})
            if marked:                         # some meanings are marked idiomatic: keep just those
                senses = [senses[i] for i in marked]
            if senses:
                out.write(json.dumps({"idiom": e["word"], "pos": e.get("pos"), "senses": senses},
                                     ensure_ascii=False) + "\n")
                kept += 1
    print(f"Done: read {seen:,} entries, kept {kept:,} idioms -> {out_path}", file=sys.stderr)


if __name__ == "__main__":
    main()
