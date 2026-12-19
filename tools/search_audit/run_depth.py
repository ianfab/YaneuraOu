import sys, json, os
sys.path.insert(0, '/home/user/work/tools')
from usi import Engine, parse_info
# usage: run_depth.py exe posfile depth out.jsonl [ENV=VAL ...]
exe, pf, depth, out = sys.argv[1:5]
env = dict(a.split('=', 1) for a in sys.argv[5:])
e = Engine(exe, env=env)
with open(out, 'w') as f:
    for i, pos in enumerate(open(pf)):
        pos = pos.strip()
        if not pos: continue
        e.newgame()
        ls = e.go(pos, f'depth {depth}')
        info = parse_info(ls)
        d = info.get(1, {})
        f.write(json.dumps({'i': i, 'nodes': d.get('nodes'), 'score': d.get('score'), 'best': ls[-1].split()[1]}) + '\n'); f.flush()
e.quit()
