import sys, json, random
base = {json.loads(l)['i']: json.loads(l)['nodes'] for l in open(sys.argv[1])}
for f in sys.argv[2:]:
    v = {json.loads(l)['i']: json.loads(l)['nodes'] for l in open(f)}
    ks = sorted(k for k in v if k in base)
    if not ks: continue
    B = [base[k] for k in ks]; V = [v[k] for k in ks]
    r = sum(V)/sum(B)-1
    rng = random.Random(1); bs = []
    for _ in range(2000):
        idx = [rng.randrange(len(ks)) for _ in ks]
        bs.append(sum(V[i] for i in idx)/sum(B[i] for i in idx)-1)
    bs.sort()
    print(f'{f}: n={len(ks)} nodes {100*r:+.1f}% [{100*bs[50]:+.1f},{100*bs[1949]:+.1f}]  (base total {sum(B)})')
