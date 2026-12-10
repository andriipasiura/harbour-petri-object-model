import csv
from harbour import Harbour

TMOD, SEED = 20000.0, 1
BASE = dict(mean_arr=1.25, a=0.5, b=1.5, speedup=2.0)
CASES = [{}] + [{'mean_arr': v} for v in (0.6, 1.0, 2.0, 100.0)] \
    + [{'a': v} for v in (0.25, 1.0)] + [{'b': v} for v in (1.0, 2.5)] \
    + [{'a': 1.0, 'b': 1.0}] + [{'speedup': v} for v in (1.5, 1.0)]


def manual():
    h = Harbour(a=1.0, b=1.0)
    delays = iter([0.1, 0.2])
    h.gen.transitions[0].delay = lambda r: next(delays, 1e9)
    ends = []
    for b in h.berths:
        b.t['leave'].on_in.append(lambda now: ends.append(round(now, 6)))
    h.model.go(5.0)
    return ends, [round(x, 6) for x in h.ships.times]


def table():
    rows = []
    for n, case in enumerate(CASES, 1):
        p = {**BASE, **case}
        r = Harbour(seed=SEED, **p).run(TMOD)
        u_exp = (p['a'] + p['b']) / (4 * p['mean_arr']) if p['speedup'] == 2 else ''
        rows.append([n, p['mean_arr'], p['a'], p['b'], p['speedup'], r['n'],
                     round(r['tmin'], 3), round(p['a'] / p['speedup'], 3),
                     round(r['tmax'], 3), round(r['tmean'], 3), round(r['u_berth'], 3),
                     round(r['u_crane'], 3), u_exp if u_exp == '' else round(u_exp, 3)])
        print(*rows[-1], sep='\t', flush=True)
    head = ['№', 'інтервал', 'a', 'b', 's', 'N', 'Tmin', 'Tmin очік.', 'Tmax', 'Tсер',
            'Uст', 'Uкр', 'Uкр очік.']
    with open('results/verification.csv', 'w', newline='', encoding='utf-8') as f:
        csv.writer(f).writerows([head] + rows)


if __name__ == '__main__':
    ends, times = manual()
    print('Ручна перевірка: моменти відходу', ends, 'час перебування', times)
    table()
