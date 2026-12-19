import sys, json, math
rs = [json.loads(l) for f in sys.argv[1:] for l in open(f)]
p = [0]*5
for r in rs: p[int(r['scoreA']*2)] += 1
n = sum(p); s = [x/2 for x in range(5)]
m = sum(pi*si for pi, si in zip(p, s))/n
v = sum(pi*(si-m)**2 for pi, si in zip(p, s))/n
se = math.sqrt(v/n)
elo = lambda x: -400*math.log10(1/min(max(x/2,1e-6),1-1e-6)-1)
print(f'pairs={n} games={2*n} Ptnml={p} score={m/2:.4f} Elo={elo(m):+.1f} [{elo(m-1.96*se):+.1f},{elo(m+1.96*se):+.1f}]')
