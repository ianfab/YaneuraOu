import subprocess, os
class Engine:
    def __init__(self, path, opts=None, env=None, cwd='/home/user/work'):
        e = dict(os.environ); e.update(env or {})
        self.p = subprocess.Popen([path], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, cwd=cwd, env=e, bufsize=1)
        base = {'EvalDir': 'eval', 'Threads': '1', 'USI_Hash': '16', 'BookFile': 'no_book', 'FV_SCALE': '24',
                'NetworkDelay': '0', 'NetworkDelay2': '0', 'MinimumThinkingTime': '0', 'USI_Ponder': 'false'}
        base.update(opts or {})
        self.send('usi'); self.wait('usiok')
        for k, v in base.items(): self.send(f'setoption name {k} value {v}')
        self.send('isready'); self.wait('readyok')
    def send(self, s): self.p.stdin.write(s + '\n'); self.p.stdin.flush()
    def wait(self, tok):
        lines = []
        while True:
            l = self.p.stdout.readline()
            if not l: raise RuntimeError('engine died')
            l = l.strip(); lines.append(l)
            if l.startswith(tok): return lines
    def newgame(self):
        self.send('usinewgame'); self.send('isready'); self.wait('readyok')
    def go(self, pos, cmd):
        self.send('position ' + pos); self.send('go ' + cmd)
        return self.wait('bestmove')
    def quit(self):
        try: self.send('quit'); self.p.wait(5)
        except Exception: self.p.kill()
def parse_info(lines):
    """last info line with score: (score_cp or mate, nodes, depth, multipv dict)"""
    res = {}
    for l in lines:
        if l.startswith('info') and ' score ' in l and ' pv ' in l:
            t = l.split()
            d = {}
            i = 1
            while i < len(t):
                k = t[i]
                if k == 'pv': d['pv'] = t[i+1:]; break
                if k == 'score':
                    typ = t[i+1]; v = int(t[i+2]); d['score'] = v if typ == 'cp' else (32000 if v > 0 or t[i+2]=='+' else -32000); i += 3
                    if i < len(t) and t[i] in ('lowerbound', 'upperbound'): d['bound'] = t[i]; i += 1
                    continue
                if k in ('depth', 'seldepth', 'multipv', 'nodes', 'nps', 'time', 'hashfull'):
                    d[k] = int(t[i+1]); i += 2; continue
                i += 1
            res[d.get('multipv', 1)] = d
    return res
