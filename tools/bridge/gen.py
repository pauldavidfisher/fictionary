import numpy as np, json, math, random, sys, re
from wordfreq import zipf_frequency as zf
import nltk; nltk.data.path.insert(0, '/tmp/wv/nltk')
from nltk.corpus import wordnet as wn
d = np.load('nb.npz'); W = [str(w) for w in d['words']]; V = d['vecs'].astype(np.float32); IDX = {w: i for i, w in enumerate(W)}
LEX = json.load(open('lex.json')); FORMS = LEX['forms']; PROPER = set(LEX['proper']); N = len(W); LOGN = math.log(N)
base = lambda w: FORMS.get(w, [w])[0]
BLOCK = set(open('block.txt').read().split()) | set('threesome foursome'.split())
TOUCHY = [wn.synset(x) for x in ['weapon.n.01', 'clergyman.n.01', 'religion.n.01', 'religious_person.n.01', 'ideology.n.01',
          'doctrine.n.01', 'political_orientation.n.01', 'drug.n.01', 'disease.n.01', 'illness.n.01', 'sexual_activity.n.01',
          'death.n.01', 'killing.n.02', 'military_action.n.01', 'crime.n.01', 'criminal.n.01', 'politician.n.01']]
def touchy(w):
    for syn in wn.synsets(w)[:3]:
        for path in syn.hypernym_paths():
            if any(t in path for t in TOUCHY): return True
    return False
BLOCK |= {w for w in W if touchy(w)}
print(len(BLOCK), 'blocked words')
def stem(w):
    w = base(w)
    for suf in ("ies", "es", "s", "ing", "ed", "er", "ly"):
        if w.endswith(suf) and len(w) - len(suf) >= 3:
            return w[:-len(suf)]
    return w
def related(a, b):
    if stem(a) == stem(b): return True
    if ({a} | set(FORMS.get(a, []))) & ({b} | set(FORMS.get(b, []))): return True
    a, b = base(a), base(b)
    return a == b or (len(a) > 3 and len(b) > 3 and (a.startswith(b[:max(4, len(b)-2)]) or b.startswith(a[:max(4, len(a)-2)])))
_cl = {}
def closeness(c):
    if len(_cl) > 3000: _cl.clear()
    if c not in _cl:
        sims = V @ V[IDX[c]]; order = np.argsort(-sims); r = np.empty(N, int); r[order] = np.arange(N)
        _cl[c] = 1 - np.log1p(r) / LOGN
    return _cl[c]
OKMASK = None
def ranked(clues, k=10):
    S = np.min(np.stack([closeness(c) for c in clues]), axis=0)
    out, seen = [], set()
    cand = np.argpartition(-S, 200)[:200]
    for i in cand[np.argsort(-S[cand])]:
        w = W[i]
        if any(related(w, c) for c in clues) or w in FORMS or w in PROPER or w in BLOCK or w in seen: continue
        seen.add(w); out.append((w, float(S[i])))
        if len(out) == k: break
    return out
def is_noun(w): return any(s.pos() == 'n' for s in wn.synsets(w))
SOLID = {'noun.artifact', 'noun.animal', 'noun.food', 'noun.plant', 'noun.body', 'noun.object',
         'noun.substance', 'noun.location', 'noun.person', 'noun.phenomenon', 'noun.event', 'noun.act'}
def concrete(w):
    syns = wn.synsets(w)
    return bool(syns) and syns[0].pos() == 'n' and syns[0].lexname() in SOLID and w in syns[0].lemma_names()
FAMILIAR = [w for w in W if not (w.endswith('s') and w[:-1] in IDX) and w not in FORMS and w not in PROPER and w not in BLOCK and zf(w, 'en') >= 4.0 and is_noun(w) and len(w) >= 3]
def content(w):
    return any(s.pos() in 'nvas' and w in s.lemma_names() for s in wn.synsets(w)) and not re.fullmatch(r'[ivxlcdm]+', w)
CLUEOK = set(w for w in W if content(w) and zf(w, 'en') <= 6.0 and not (w.endswith('s') and w[:-1] in IDX) and w not in FORMS and w not in PROPER and w not in BLOCK and zf(w, 'en') >= 4.0 and len(w) >= 3)
def neighbors(a, n=60):
    sims = V @ V[IDX[a]]
    out = []
    cand = np.argpartition(-sims, 400)[:400]
    for i in cand[np.argsort(-sims[cand])][1:]:
        w = W[i]
        if w in CLUEOK and not related(w, a): out.append(w)
        if len(out) == n: break
    return out
def make(a, k, rng):
    nb = neighbors(a, 25)
    if len(nb) < k + 2: return None
    for _ in range(25):
        cl = rng.sample(nb, k)
        if any(float(V[IDX[x]] @ V[IDX[y]]) > 0.32 for i, x in enumerate(cl) for y in cl[i+1:]): continue
        if any(related(x, y) for i, x in enumerate(cl) for y in cl[i+1:]): continue
        top = ranked(cl, 6)
        if top[0][0] == a and top[0][1] >= 0.55 and top[0][1] - top[1][1] >= 0.005:
            return {"clues": cl, "best": a, "top": [w for w, _ in top]}
    return None
def make_close(c):
    top = ranked([c], 6)
    if top[0][1] >= 0.88 and zf(top[0][0], 'en') >= 3.8 and c in CLUEOK:
        return {"clues": [c], "best": top[0][0], "top": [w for w, _ in top]}
def year(days, seed=7):
    rng = random.Random(seed); used = set(); out = []
    pool = FAMILIAR[:]
    solid = [w for w in FAMILIAR if concrete(w)]
    print(len(solid), 'concrete answers')
    def fresh(k):
        while True:
            a = rng.choice(solid if rng.random() < 0.75 else pool)
            if a in used: continue
            p = make(a, k, rng) if k > 1 else make_close(a)
            if p and p['best'] not in used and not (set(p['clues']) & used):
                used.add(p['best']); used.update(p['clues']) if k == 1 else None
                return p
    for dday in range(days):
        out.append([fresh(2), fresh(2), fresh(2), fresh(3), fresh(1)])
        if dday % 30 == 0: print('day', dday, flush=True)
    return out

if __name__ == '__main__' and sys.argv[1:2] == ['year']:
    json.dump(year(int(sys.argv[2])), open('puzzles.json', 'w'))
elif __name__ == '__main__':
    rng = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 1)
    print(len(FAMILIAR), 'familiar answers')
    for k in (2, 2, 2, 2, 2, 2, 3, 3, 3):
        p = None
        while not p: p = make(rng.choice(FAMILIAR), k, rng)
        print(k, ' + '.join(p['clues']), '->', p['best'], '| also', p['top'][1:5])
    n = 0
    while n < 4:
        p = make_close(rng.choice(FAMILIAR))
        if p: n += 1; print('1', p['clues'][0], '->', p['best'], p['top'][1:4])
