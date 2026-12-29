import gen, json, random, time, sys
rng = random.Random(11)
two, three, close = [], [], []
t = time.time()
for n, a in enumerate(gen.FAMILIAR):
    c = gen.concrete(a)
    p = gen.make(a, 2, rng);  p and two.append(dict(p, solid=c))
    p = gen.make(a, 3, rng);  p and three.append(dict(p, solid=c))
    p = gen.make_close(a);    p and close.append(dict(p, solid=c))
    if n % 200 == 0: print(n, len(two), len(three), len(close), round(time.time() - t), flush=True)
json.dump({"two": two, "three": three, "close": close}, open('pool.json', 'w'))
print('done', len(two), len(three), len(close))
