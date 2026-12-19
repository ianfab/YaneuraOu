import sys, re
for f in sys.argv[1:]:
    print(f'\n#### {f}\n')
    print('| node | depth | tested | no beta-move | oracle=first (TT) | good cap | bad cap | good quiet | bad quiet | changed % of beta-nodes | earlier nodes / changed node | oracle subtree / earlier |')
    print('|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|')
    for l in open(f):
        if not l.startswith('STAT'): continue
        d = dict(kv.split('=') for kv in l.split()[1:])
        c = {k: int(v) for k, v in d.items() if k not in ('cut', 'depth')}
        n = sum(c[k] for k in ['nobeta','same-first','tt','goodcap','badcap','goodquiet','badquiet'])
        if not n: continue
        ch = c['goodcap']+c['badcap']+c['goodquiet']+c['badquiet']
        beta = n - c['nobeta']
        p = lambda k: 100*c[k]/n
        print(f"| {'cut' if d['cut']=='1' else 'non-cut'} | {d['depth']} | {n} | {p('nobeta'):.1f}% | {p('same-first')+p('tt'):.1f}% ({p('tt'):.1f}%) | {p('goodcap'):.1f}% | {p('badcap'):.1f}% | {p('goodquiet'):.1f}% | {p('badquiet'):.1f}% | {100*ch/max(beta,1):.1f}% | {c['gainNodes']/max(ch,1):.0f} | {c['oracleNodes']/max(c['gainNodes'],1):.2f} |")
