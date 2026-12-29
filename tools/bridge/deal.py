import json, random, sys
P = json.load(open('pool.json')); rng = random.Random(3)
used = set()
for k in P:
    rng.shuffle(P[k])
    solid = [p for p in P[k] if p['solid']]; other = [p for p in P[k] if not p['solid']]
    mix = []
    while solid or other:
        if solid: mix.append(solid.pop())
        if solid and len(solid) > len(other): mix.append(solid.pop())
        if other: mix.append(other.pop())
    P[k] = mix
def take(kind, solid_only=False):
    for i, p in enumerate(P[kind]):
        if p['best'] in used or (solid_only and not p['solid']): continue
        used.add(p['best']); P[kind].pop(i)
        return {k: v for k, v in p.items() if k != 'solid'}
    if solid_only: return take(kind)
    raise SystemExit('ran out of ' + kind)
days = []
for d in range(366):
    day = [take('two', True), take('two', True), take('two'), take('three', True), take('close', True)]
    first3 = day[:3]; rng.shuffle(first3); days.append(first3 + day[3:])
json.dump(days, open('puzzles.json', 'w'))
print(len(days), 'days')
r = random.Random(int(sys.argv[1]) if len(sys.argv) > 1 else 21)
for d in r.sample(range(366), 6):
    print('--- day', d)
    for p in days[d]: print('   ', ' + '.join(p['clues']), '->', p['best'], '|', ', '.join(p['top'][1:4]))
