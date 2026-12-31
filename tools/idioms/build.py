import json, re, random
I = json.load(open('idioms_clean.json'))
cands = dict(l.split('|', 1) for l in open('cands.txt').read().splitlines())
picks = sorted({x for f in ['picks1.txt','picks2.txt','picks3.txt','picks4.txt'] for x in open(f).read().split()}, key=int)
STOP = set("a an the of to in on at by for with from up down out over off into onto as and or but is are was were be been it its your you yourself my his her their our this that these those not no nor so than then too very all any some every each one ones who what which when where how there here if".split())
def norm(w):
    w = re.sub(r"\bone's\b", "your", w); w = re.sub(r"\boneself\b", "yourself", w)
    w = re.sub(r"\bone\b(?= (?:is|has|was|can|will|should))", "you", w)
    w = w.replace("you is", "you are").replace("you was", "you were").replace("you has", "you have")
    return w
orig = {}
for i in I:
    orig.setdefault(norm(i['idiom']), i)
def fix(t):   # wording fixes after norm (the candidate list was made before these)
    return t.replace("you is", "you are").replace("you was", "you were").replace("you has", "you have")
out, skipped = [], []
for k in picks:
    text = fix(cands[k]); src = orig.get(cands[k]) or orig.get(text)
    if not src: skipped.append(text); continue
    words = text.split()
    if ',' in text and len(words) >= 4:              # proverb-like: hide what comes after the last comma
        head, tail = text.rsplit(',', 1)
        if 1 <= len(tail.split()) <= 4:
            out.append(dict(text=text, prefix=head + ',', hidden=tail.strip(), suffix=''))
        else: skipped.append(text); continue
    else:
        content = [j for j, w in enumerate(words) if re.sub(r"[^a-z']", "", w.lower()) not in STOP]
        if not content or content[-1] == 0: skipped.append(text); continue
        j = content[-1]; start = j
        if len(words) >= 7 and j - 1 in content and j - 1 > 1: start = j - 1     # longer sayings: hide two words
        prefix, hidden, suffix = ' '.join(words[:start]), ' '.join(words[start:j + 1]), ' '.join(words[j + 1:])
        if len(prefix.split()) < 1: skipped.append(text); continue
        out[-0:] = out[-0:]
        out.append(dict(text=text, prefix=prefix, hidden=hidden, suffix=suffix))
    s = src['senses'][0]
    out[-1].update(meaning=s['gloss'].rstrip('.'), example=s.get('example'), region=src['region'])
print(len(out), 'puzzles;', len(skipped), 'skipped e.g.', skipped[:6])
rng = random.Random(5)
for p in rng.sample(out, 14):
    print(f"  {p['prefix']} [{p['hidden']}] {p['suffix']}   — {p['meaning'][:60]}")
json.dump(out, open('puzzles_raw.json', 'w'))
