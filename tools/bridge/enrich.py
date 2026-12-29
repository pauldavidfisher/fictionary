"""Add base forms (all parts of speech) and a 'name-like' flag to the numberbatch vocab."""
import numpy as np, json
import nltk; nltk.data.path.insert(0, '/tmp/wv/nltk')
from nltk.corpus import wordnet as wn
d = np.load('nb.npz'); W = [str(w) for w in d['words']]
forms, proper = {}, set()
for w in W:
    bases = {b for p in 'nvar' for b in [wn.morphy(w, p)] if b}
    bases.discard(w)
    if bases: forms[w] = sorted(bases)
    me = {w} | bases
    syns = wn.synsets(w)
    lower = sum(1 for s in syns if any(l in me for l in s.lemma_names()))
    cap = sum(1 for s in syns if any(l.lower() in me and l[0].isupper() for l in s.lemma_names()))
    if cap > lower or (syns and syns[0].lemma_names()[0].lower() in me and syns[0].lemma_names()[0][0].isupper()):
        proper.add(w)
from nltk.corpus import names
from wordfreq import zipf_frequency as zf
first_names = {n.lower() for n in names.words()}
for w in W:
    if w in first_names and zf(w, 'en') < 5.0: proper.add(w)
# name-like by company: words whose nearest neighbours are mostly names
V = d['vecs'].astype(np.float32); idx = {w: i for i, w in enumerate(W)}
for w in W:
    if w in proper: continue
    nb = np.argsort(-(V @ V[idx[w]]))[1:9]
    if sum(W[i] in proper for i in nb) >= 5: proper.add(w)
json.dump({"forms": forms, "proper": sorted(proper)}, open('lex.json', 'w'))
print(len(forms), 'with base forms;', len(proper), 'name-like')
print([w for w in ['rick','randy','japan','brazil','amazon','coming','days','queen','turkey','china','jack','apple','bill'] if w in proper])
print(forms.get('coming'), forms.get('days'), forms.get('allies'))
