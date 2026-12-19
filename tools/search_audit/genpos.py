import sys, random
sys.path.insert(0, '/home/user/work/tools')
from usi import Engine, parse_info
seed, n, out = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
rng = random.Random(seed)
e = Engine('/home/user/work/yo_base')
f = open(out, 'w')
got = 0
while got < n:
    e.newgame()
    moves = []
    target = rng.randint(24, 110)
    ok = True
    for ply in range(target):
        pos = 'startpos moves ' + ' '.join(moves) if moves else 'startpos'
        if ply < 14:
            e.send('setoption name MultiPV value 4')
            ls = e.go(pos, 'nodes 4000')
            info = parse_info(ls)
            best = info.get(1, {}).get('score', 0)
            cands = [d['pv'][0] for k, d in info.items() if 'pv' in d and best - d.get('score', -99999) <= 120]
            mv = rng.choice(cands) if cands else ls[-1].split()[1]
            e.send('setoption name MultiPV value 1')
        else:
            ls = e.go(pos, 'nodes 4000')
            mv = ls[-1].split()[1]
        if mv in ('resign', 'win', 'none'): ok = False; break
        moves.append(mv)
    if not ok: continue
    pos = 'startpos moves ' + ' '.join(moves)
    info = parse_info(e.go(pos, 'nodes 20000'))
    sc = info.get(1, {}).get('score', 99999)
    if abs(sc) > 800: continue
    f.write(pos + '\n'); f.flush(); got += 1
e.quit()
