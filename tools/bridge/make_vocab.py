"""Build data/wordvec: ~25k everyday English words with 100-d GloVe vectors (float16), plus base forms."""
import gzip, re, json, sys
import numpy as np
import nltk; nltk.data.path.insert(0, '/tmp/wv/nltk')
from nltk.corpus import wordnet as wn
from wordfreq import zipf_frequency

STOP = set("""a an the and or but if of to in on at by for with from up down out over under again further then once
here there when where why how all any both each few more most other some such no nor not only own same so than too very
can will just don should now is are was were be been being have has had having do does did doing i me my myself we our
ours you your he him his she her it its they them their what which who whom this that these those am would could shall
may might must also about into through during before after above below between own off yes yeah okay ok mr mrs ms dr
etc ie eg vs via per one two three four five six seven eight nine ten said says say get got let us""".split())
# words never offered as answers or accepted as clues (kept short; the game is for families)
BLOCK = set(open('/home/claude/bridge-build/block.txt').read().split())

def common(word):
    """True if WordNet knows the word as an ordinary (lowercase) word, not only a name."""
    for base in {word, wn.morphy(word) or word}:
        for s in wn.synsets(base):
            for l in s.lemmas():
                if l.name() == base:
                    return True
    return False

words, vecs, base = [], [], {}
with gzip.open('/tmp/wv/glove100.gz', 'rt', encoding='utf8') as f:
    f.readline()
    for i, line in enumerate(f):
        if i >= 60000: break
        w, *nums = line.rstrip().split(' ')
        if not re.fullmatch(r'[a-z]{3,15}', w) or w in STOP or w in BLOCK: continue
        if zipf_frequency(w, 'en') < 2.5 or not common(w): continue
        words.append(w); vecs.append(np.array(nums, dtype=np.float32))
        b = wn.morphy(w) or w
        if b != w: base[w] = b
V = np.stack(vecs); V /= np.linalg.norm(V, axis=1, keepdims=True)
np.savez_compressed(sys.argv[1], words=np.array(words), vecs=V.astype(np.float16))
json.dump(base, open(sys.argv[2], 'w'))
print(len(words), 'words;', len(base), 'inflected forms')
