import csv
from harbour import run

TMOD, SEED = 20000.0, 1
BASE = dict(mean_arr=1.25, a=0.5, b=1.5, delta=0.01)
CASES = [{}] + [{'mean_arr': v} for v in (0.6, 0.8, 1.0, 2.0, 5.0, 100.0)] \
    + [{'a': v} for v in (0.25, 0.75, 1.0)] + [{'b': v} for v in (1.0, 2.0, 2.5)] \
    + [{'a': 1.0, 'b': 1.0}] + [{'delta': v} for v in (0.005, 0.02)]

rows = []
for n, case in enumerate(CASES, 1):
    p = {**BASE, **case}
    r = run(tmod=TMOD, seed=SEED, **p)
    u_exp = (p['a'] + p['b']) / 2 / (2 * p['mean_arr'])
    rows.append([n, p['mean_arr'], p['a'], p['b'], p['delta'], r['n'], round(r['tmin'], 3),
                 round(r['tmax'], 3), round(r['tmean'], 3), round(r['u_berth'], 3),
                 round(r['u_crane'], 3), round(u_exp, 3)])
    print(*rows[-1], sep='\t', flush=True)

head = ['№', 'інтервал', 'a', 'b', 'Δ', 'N', 'Tmin', 'Tmax', 'Tсер', 'Uст', 'Uкр', 'Uкр очік.']
with open('results/verification.csv', 'w', newline='', encoding='utf-8') as f:
    csv.writer(f).writerows([head] + rows)
