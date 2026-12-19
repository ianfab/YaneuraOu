# usage: match.py openings.txt start npairs nodes out.jsonl exeA envA(k=v,..|-) exeB envB
import sys, json, cshogi
sys.path.insert(0, '/home/user/work/tools')
from usi import Engine, parse_info
ofile, start, npairs, nodes, out, exeA, envA, exeB, envB = sys.argv[1:10]
start, npairs, nodes = int(start), int(npairs), int(nodes)
pe = lambda s: {} if s == '-' else dict(a.split('=', 1) for a in s.split(','))
A = Engine(exeA, env=pe(envA)); B = Engine(exeB, env=pe(envB))
ops = [l.split()[2:18] for l in open(ofile) if l.strip()]
def play(opening, black, white):
    b = cshogi.Board(); moves = list(opening)
    for m in moves: b.push_usi(m)
    black.newgame(); white.newgame()
    eng = {cshogi.BLACK: black, cshogi.WHITE: white}
    hist = []  # scores from black's view
    while True:
        if b.is_game_over(): return 'w' if b.turn == cshogi.WHITE else 'b'  # side to move is mated
        d = b.is_draw(16)
        if d == cshogi.REPETITION_DRAW: return 'd'
        if d == cshogi.REPETITION_WIN: return 'b' if b.turn == cshogi.BLACK else 'w'
        if d == cshogi.REPETITION_LOSE: return 'w' if b.turn == cshogi.BLACK else 'b'
        if b.move_number > 320: return 'd'
        e = eng[b.turn]
        ls = e.go('startpos moves ' + ' '.join(moves), f'nodes {nodes}')
        bm = ls[-1].split()[1]
        sc = parse_info(ls).get(1, {}).get('score')
        if sc is not None:
            hist.append(sc if b.turn == cshogi.BLACK else -sc)
            if len(hist) >= 6 and all(x >= 2000 for x in hist[-6:]): return 'b'
            if len(hist) >= 6 and all(x <= -2000 for x in hist[-6:]): return 'w'
        if bm == 'resign': return 'w' if b.turn == cshogi.BLACK else 'b'
        if bm == 'win': return 'b' if b.turn == cshogi.BLACK else 'w'
        mv = b.move_from_usi(bm)
        if not b.is_legal(mv): return 'w' if b.turn == cshogi.BLACK else 'b'
        b.push(mv); moves.append(bm)
with open(out, 'a') as f:
    for k in range(start, start + npairs):
        op = ops[k % len(ops)]
        r1 = play(op, A, B)   # A black
        r2 = play(op, B, A)   # A white
        sA = (1 if r1 == 'b' else .5 if r1 == 'd' else 0) + (1 if r2 == 'w' else .5 if r2 == 'd' else 0)
        f.write(json.dumps({'pair': k, 'r1': r1, 'r2': r2, 'scoreA': sA}) + '\n'); f.flush()
A.quit(); B.quit()
