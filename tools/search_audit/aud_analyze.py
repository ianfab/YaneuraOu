import sys, csv, math
from collections import defaultdict
MOVE = {'lmp','cfut','csee','hist','qfut','qsee'}
HALFPAWN = int(sys.argv[2]) if len(sys.argv) > 2 else 45
rows = []
for r in csv.reader(open(sys.argv[1])):
    t = r[0]; d = list(map(int, r[1:]))
    dirn, depth, cut, ply, v, a, b, cost, aux, tthit, mc, ab = d
    if ab: continue
    if t in MOVE:
        fp = v > a; big = v >= b
    elif dirn == 1:
        fp = v < b; big = v < b - HALFPAWN
    else:
        fp = v > a; big = v > a + HALFPAWN
    rows.append(dict(t=t, fp=fp, big=big, cost=cost, cut=cut, depth=depth, tthit=tthit))
def ci(k, n):
    if n == 0: return (0, 0)
    p = k/n; z = 1.96; den = 1+z*z/n; c = (p+z*z/(2*n))/den; h = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return (100*(c-h), 100*(c+h))
order = ['tt','razor','rfp','nmp','pcut','pcsmall','mcut','lmp','cfut','csee','hist','qfut','qsee']
def table(rs, title):
    g = defaultdict(list)
    for r in rs: g[r['t']].append(r)
    print(f'\n### {title}\n')
    print('| technique | n | FP % [95% CI] | big % | saved nodes/fire | nodes/FP |')
    print('|---|---:|---|---:|---:|---:|')
    for t in order:
        x = g.get(t, [])
        n = len(x)
        if not n: continue
        k = sum(r['fp'] for r in x); bg = sum(r['big'] for r in x); c = sum(r['cost'] for r in x)/n
        lo, hi = ci(k, n)
        print(f'| {t} | {n} | {100*k/n:.1f} [{lo:.1f},{hi:.1f}] | {100*bg/n:.1f} | {c:.1f} | {c*n/max(k,1):.0f} |')
table(rows, 'all fired decisions')
print('\n### context splits (FP %)\n')
print('| technique | cutNode | allNode | ttHit | no ttHit | depth<=3 | depth>=4 |')
print('|---|---|---|---|---|---|---|')
for t in order:
    x = [r for r in rows if r['t'] == t]
    if not x: continue
    def f(pred):
        y = [r for r in x if pred(r)]
        return f"{100*sum(r['fp'] for r in y)/len(y):.1f} (n={len(y)})" if y else '-'
    print(f"| {t} | {f(lambda r:r['cut'])} | {f(lambda r:not r['cut'])} | {f(lambda r:r['tthit'])} | {f(lambda r:not r['tthit'])} | {f(lambda r:r['depth']<=3)} | {f(lambda r:r['depth']>=4)} |")
