"""Builds candidates.txt: real, uncommon English words the game may draw.
No dictionary service is queried here. Definitions are looked up one word at a time during play.
Run:  pip install english-words wordfreq  then  python tools/make_candidates.py
"""
from english_words import get_english_words_set
from wordfreq import zipf_frequency as z

lex = {w for w in get_english_words_set(['web2'], lower=False) if w.isalpha() and w.islower()}

INFLECT = (("s",""),("es",""),("ed",""),("ed","e"),("ing",""),("ing","e"),("er",""),("est",""))
DERIV = ("ly","ily","less","ness","ful","ish","like","ity","ability","ibility","ist","ism","ize","ise",
         "ization","isation","able","ible","er","or","ment","ship","hood","wise","ward","wards","dom","ess")
PREFIX = ("un","re","non","over","under","out","mis","pre","dis","anti","sub","super","inter","semi","self")
SCIENCE = ("ium","ase","ose","ide","ane","ene","yne","ine","yl","oid","itis","osis","emia","ectomy",
           "phyte","ogen","xanthin","phyll","amine","sulf","chlor","phosph","nitr","carb")

def base_in_lex(w, suf, rep=""):
    b = w[:-len(suf)] + rep
    return len(b) > 3 and b in lex

def guessable(w):
    if any(w.endswith(s) and base_in_lex(w, s, r) for s, r in INFLECT): return True
    if any(w.endswith(s) and (base_in_lex(w, s) or base_in_lex(w, s, "e") or base_in_lex(w, s, "y")) for s in DERIV): return True
    if any(w.startswith(p) and w[len(p):] in lex and len(w) - len(p) > 3 for p in PREFIX): return True
    # compounds like deerskin, taphouse
    if any(w[:i] in lex and w[i:] in lex for i in range(3, len(w) - 2)): return True
    return False

def science(w):
    return any(w.endswith(s) or (len(s) > 4 and s in w) for s in SCIENCE) or any(t in w for t in ("sulf","chlor","phosph"))

cands = sorted(w for w in lex
               if 5 <= len(w) <= 14 and 1.0 <= z(w, "en") <= 2.3 and not guessable(w) and not science(w))
open("candidates.txt", "w").write("\n".join(cands) + "\n")
print(len(cands), "candidates")
