import gzip, json, re, collections
from wordfreq import zipf_frequency as zf
rows = [json.loads(l) for l in gzip.open('english-idioms.jsonl.gz', 'rt')]
BAD_TAGS = {'vulgar', 'offensive', 'derogatory', 'obsolete', 'archaic', 'rare'}
UK = {'UK', 'British', 'Ireland', 'Australia', 'New-Zealand', 'Scotland'}
BAD_WORDS = re.compile(r"\b(fuck|shit|piss|cunt|cock|dick|arse|ass|bitch|bastard|tit|tits|balls|nigg|fag|queer|whore|slut|wank|bollock|crap|damn|hell|sex|penis|pussy|screw|blow job|boner|horny|jerk off|nazi|kill|die|dead|death|gun|shoot|bullet)\w*", re.I)
seen, out = {}, []
for r in rows:
    w = r['idiom'].strip()
    if r['pos'] == 'name' or not re.fullmatch(r"[A-Za-z' ,\-!?.]+", w) or len(w) > 50:
        continue
    senses = []
    for s in r['senses']:
        g = s['gloss'].strip()
        if g.lower().startswith(('alternative form', 'alternative spelling', 'misspelling', 'synonym of', 'eye dialect', 'abbreviation')):
            continue
        if set(s['tags']) & BAD_TAGS or BAD_WORDS.search(g) or len(g) < 6:
            continue
        senses.append(s)
    if not senses or BAD_WORDS.search(w):
        continue
    tags = {t for s in senses for t in s['tags']} | {c for s in senses for c in s['cats']}
    region = 'US' if ('US' in tags or 'American English' in tags) and not (tags & UK or 'British English' in tags) else \
             'UK' if (tags & UK or 'British English' in tags) and not ('US' in tags or 'American English' in tags) else \
             'both' if ('US' in tags or 'American English' in tags) else 'shared'
    key = w.lower()
    if key in seen:
        seen[key]['senses'] += senses
        continue
    words = re.findall(r"[a-z]+", key.replace("one's", "").replace("someone", "").replace("something", ""))
    rarest = min((zf(x, 'en') for x in words if len(x) > 2), default=5)
    item = {'idiom': w, 'pos': r['pos'], 'region': region, 'senses': senses, 'rarest': round(rarest, 2),
            'slang': bool(tags & {'slang', 'informal', 'colloquial'}), 'dated': 'dated' in tags}
    seen[key] = item; out.append(item)
json.dump(out, open('idioms_clean.json', 'w'))
c = collections.Counter(i['region'] for i in out)
print(len(out), 'clean idioms;', dict(c), '| dated', sum(i['dated'] for i in out), '| proverbs', sum(i['pos'] == 'proverb' for i in out))
