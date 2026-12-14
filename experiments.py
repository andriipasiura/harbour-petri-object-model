import csv
import json
import math
import sys
from multiprocessing import Pool

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from scipy import stats

from harbour import Harbour

RES = 'results'
BETA = 0.95
DELTA = 0.02
T_WARM = 600.0
T_RUN = 2000.0
BAND = 0.05
N_PILOT = 10
LEVELS = [0.6, 0.7, 0.8, 1.0, 1.25, 1.5, 2.0, 2.5]
KEYS = ['tmean', 'u_berth', 'u_crane']
PROD = 1.25
IMPROVE_LEVELS = [0.8, 0.7, 0.6]


def run_window(args):
    mean_arr, seed, keep, prod = (*args, False, 1.0)[:4]
    h = Harbour(mean_arr=mean_arr, seed=seed, a=0.5 / prod, b=1.5 / prod)
    model, berths, st = h.model, h.berths, h.ships
    model.go(T_WARM)
    st.times.clear()
    for p in model.places:
        p.mean = 0.0
    model.go(T_WARM + T_RUN)
    t = st.times
    mean = lambda name: sum(b.p[name].mean for b in berths) / T_RUN
    res = dict(mean_arr=mean_arr, seed=seed, n=len(t), tmin=min(t), tmax=max(t),
               tmean=sum(t) / len(t), u_berth=mean('Зайнятий') / 2,
               u_crane=1 - mean('Кран') / 2)
    if keep:
        res['times'] = list(t)
    return res


def trajectory(args):
    mean_arr, seed, tend, step = args
    h = Harbour(mean_arr=mean_arr, seed=seed)
    model, berths, st = h.model, h.berths, h.ships
    out, t = [], 0.0
    while t < tend - 1e-9:
        t += step
        model.go(t)
        tm = sum(st.times) / len(st.times) if st.times else math.nan
        uc = 1 - sum(b.p['Кран'].mean for b in berths) / (2 * t)
        out.append((t, tm, uc))
    return out


def ci(x):
    x = np.asarray(x, float)
    n, m, s = len(x), x.mean(), x.std(ddof=1)
    t = stats.t.ppf((1 + BETA) / 2, n - 1)
    return m, s, t * s / math.sqrt(n)


def required_runs(s, eps, n0):
    t = stats.t.ppf((1 + BETA) / 2, n0 - 1)
    n = math.ceil((t * s / eps) ** 2)
    while True:
        t = stats.t.ppf((1 + BETA) / 2, max(n, 2) - 1)
        if t * s / math.sqrt(max(n, 2)) <= eps:
            return max(n, 2)
        n += 1


def save_csv(name, rows):
    with open(f'{RES}/{name}', 'w', newline='', encoding='utf-8') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def warmup():
    tend, step, n_trial = 2000.0, 5.0, 50
    fig, axes = plt.subplots(2, 2, figsize=(11, 7.5))
    summary = {}
    for row, mean_arr in enumerate([1.25, 0.6]):
        with Pool() as p:
            tr = p.map(trajectory, [(mean_arr, s, tend, step) for s in range(1, n_trial + 1)])
        t = np.array([r[0] for r in tr[0]])
        tm = np.array([[r[1] for r in run_] for run_ in tr])
        uc = np.array([[r[2] for r in run_] for run_ in tr])
        res = {}
        for col, (data, key, label) in enumerate(
                [(tm, 'tmean', 'Середній час перебування, діб'),
                 (uc, 'u_crane', 'Завантаження кранів')]):
            avg = np.nanmean(data, axis=0)
            ref = float(avg[-1])
            dev = np.abs(avg - ref) / ref
            bad = np.where(dev > BAND)[0]
            t_st = float(t[bad[-1] + 1]) if len(bad) else float(t[0])
            res[key] = dict(ref=ref, t_stable=t_st,
                            avg_at={str(int(x)): round(float(avg[t == x][0]), 4)
                                    for x in (10, 50, 100, 200, 500, 1000, 2000)})
            ax = axes[row, col]
            for k in range(5):
                ax.plot(t, data[k], lw=0.8, alpha=0.6, color='0.55',
                        label='Пробні прогони (5 з 50)' if k == 0 else None)
            ax.plot(t, avg, lw=2, color='C0', label=f'Середнє за {n_trial} прогонів')
            ax.axhline(ref, color='C3', ls='--', lw=1.2,
                       label=f'Стале значення {ref:.3f}')
            ax.axhspan(ref * (1 - BAND), ref * (1 + BAND), color='C3', alpha=0.12,
                       label=f'Межі ±{BAND:.0%}')
            ax.axvline(T_WARM, color='k', ls=':', lw=1.2, label=f'Відкинуто {T_WARM:.0f} діб')
            ax.set_xscale('log')
            ax.set_xlim(step, tend)
            lo, hi = np.nanpercentile(data[:5], [1, 99])
            ax.set_ylim(min(lo, ref * 0.8), max(hi, ref * 1.2))
            ax.set_xlabel('Модельний час, діб')
            ax.set_ylabel(label)
            ax.set_title(f'Середній інтервал надходження {mean_arr} доби')
            ax.grid(alpha=0.3)
            ax.legend(fontsize=7, loc='lower right')
        summary[str(mean_arr)] = res
    fig.tight_layout()
    fig.savefig(f'{RES}/fig4_1_warmup.png', dpi=200)
    json.dump(summary, open(f'{RES}/warmup.json', 'w'), indent=1)
    print(json.dumps(summary, indent=1))


def pilot():
    out = {}
    for mean_arr in (1.25, 0.6):
        with Pool() as p:
            rows = p.map(run_window, [(mean_arr, 1000 + r) for r in range(N_PILOT)])
        res = {}
        for k in KEYS:
            m, s, h = ci([r[k] for r in rows])
            eps = DELTA * m
            res[k] = dict(mean=m, s=s, eps=eps, t=stats.t.ppf((1 + BETA) / 2, N_PILOT - 1),
                          n_req=required_runs(s, eps, N_PILOT))
        out[str(mean_arr)] = res
    n = max(v['n_req'] for r in out.values() for v in r.values())
    out['n_pilot'] = n
    out['refine'] = []
    while True:
        rows = series(0.6, n)
        m, s, h = ci([r['tmean'] for r in rows])
        req = required_runs(s, DELTA * m, n)
        out['refine'].append(dict(n=n, mean=m, s=s, half=h, n_req=req))
        print(out['refine'][-1], flush=True)
        if req <= n:
            break
        n = req
    out['n_runs'] = n
    json.dump(out, open(f'{RES}/runs.json', 'w'), indent=1)
    print(json.dumps(out, indent=1))
    return n


def series(mean_arr, n):
    with Pool() as p:
        return p.map(run_window, [(mean_arr, 1000 + r) for r in range(n)])


def summarize(rows):
    res = {'n_runs': len(rows), 'ships': float(np.mean([r['n'] for r in rows])),
           'tmin_all': min(r['tmin'] for r in rows), 'tmax_all': max(r['tmax'] for r in rows)}
    for k in ['tmin', 'tmax'] + KEYS:
        m, s, h = ci([r[k] for r in rows])
        res[k] = dict(mean=m, s=s, half=h)
    return res


def estimate():
    n = json.load(open(f'{RES}/runs.json'))['n_runs']
    with Pool() as p:
        rows = p.map(run_window, [(1.25, 1000 + r, True, 1.0) for r in range(n)])
    times = np.concatenate([r.pop('times') for r in rows])
    save_csv('runs_base.csv', rows)
    res = summarize(rows)
    res['ship'] = histogram(times)
    json.dump(res, open(f'{RES}/estimate.json', 'w'), indent=1)
    print(json.dumps(res, indent=1))


def histogram(x, bins=20):
    edges = np.quantile(x, np.linspace(0, 1, bins + 1))
    edges[0], edges[-1] = -np.inf, np.inf
    obs = np.histogram(x, edges)[0]
    tests = {}
    for name, dist in [('gamma', stats.gamma), ('lognorm', stats.lognorm)]:
        par = dist.fit(x, floc=0)
        exp = len(x) * np.diff(dist.cdf(edges, *par))
        chi2 = float(np.sum((obs - exp) ** 2 / exp))
        df = bins - 1 - 2
        tests[name] = dict(params=[float(v) for v in par], chi2=chi2, df=df,
                           crit=float(stats.chi2.ppf(BETA, df)))
    res = dict(n=int(len(x)), mean=float(x.mean()), std=float(x.std(ddof=1)),
               cv=float(x.std(ddof=1) / x.mean()), skew=float(stats.skew(x)),
               median=float(np.median(x)), q95=float(np.quantile(x, 0.95)),
               share_above_bs=float(np.mean(x > 0.75)), tests=tests)
    fig, ax = plt.subplots(figsize=(8, 5))
    h = 0.1
    ax.hist(x, bins=np.arange(0.25, x.max() + h, h), color='C0', edgecolor='white',
            label=f'Моделювання, {len(x)} кораблів')
    ax.axvline(x.mean(), color='C3', ls='--',
               label=f'Середнє {x.mean():.3f}, СКВ {x.std(ddof=1):.3f}')
    ax.set_xlim(0, np.quantile(x, 0.999))
    ax.set_xlabel('Час обслуговування корабля в гавані, діб')
    ax.set_ylabel('Частота, кораблів')
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(f'{RES}/fig4_2_hist.png', dpi=200)
    return res


def fit(x, y, cols):
    X = np.column_stack(cols)
    b, *_ = np.linalg.lstsq(X, y, rcond=None)
    yhat = X @ b
    r2 = 1 - np.sum((y - yhat) ** 2) / np.sum((y - y.mean()) ** 2)
    return b, r2, yhat


def factor():
    n = json.load(open(f'{RES}/runs.json'))['n_runs']
    table, allrows = [], []
    for mean_arr in LEVELS:
        rows = series(mean_arr, n)
        allrows += rows
        s = summarize(rows)
        table.append(dict(mean_arr=mean_arr, lam=1 / mean_arr, ships=s['ships'],
                          tmean=s['tmean']['mean'], tmean_h=s['tmean']['half'],
                          tmax=s['tmax']['mean'], tmax_h=s['tmax']['half'],
                          u_berth=s['u_berth']['mean'], u_berth_h=s['u_berth']['half'],
                          u_crane=s['u_crane']['mean'], u_crane_h=s['u_crane']['half']))
        print({k: round(v, 4) for k, v in table[-1].items()}, flush=True)
    save_csv('runs_factor.csv', allrows)
    save_csv('factor.csv', table)
    regress()


def regress():
    with open(f'{RES}/factor.csv', encoding='utf-8') as f:
        table = [{k: float(v) for k, v in r.items()} for r in csv.DictReader(f)]
    lam = np.array([r['lam'] for r in table])
    rho = lam / 2
    one = np.ones_like(lam)
    models = {'u_crane': ('u_crane', [one, lam]),
              'u_berth': ('u_berth', [one, lam, lam ** 2]),
              'tmean_poly2': ('tmean', [one, lam, lam ** 2]),
              'tmean': ('tmean', [one, 1 / (1 - rho)])}
    reg = {}
    for name, (key, cols) in models.items():
        y = np.array([r[key] for r in table])
        b, r2, yhat = fit(lam, y, cols)
        reg[name] = dict(b=b.tolist(), r2=r2, max_dev=float(np.max(np.abs(yhat - y) / y)))
    json.dump(reg, open(f'{RES}/regression.json', 'w'), indent=1)
    print(json.dumps(reg, indent=1))

    xs = np.linspace(lam.min(), lam.max(), 200)
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.errorbar(lam, [r['tmean'] for r in table], yerr=[r['tmean_h'] for r in table],
                fmt='o', capsize=4, color='C0', label='Моделювання (95 % ДІ)')
    a0, a1 = reg['tmean']['b']
    ax.plot(xs, a0 + a1 / (1 - xs / 2), color='C3',
            label=f'Регресія: T = {a0:.3f} + {a1:.3f}/(1 − λ/2), R² = {reg["tmean"]["r2"]:.4f}')
    ax.set_xlabel('Інтенсивність надходження λ, кораблів/добу')
    ax.set_ylabel('Середній час перебування, діб')
    ax.grid(alpha=0.3)
    ax.legend()
    fig.tight_layout()
    fig.savefig(f'{RES}/fig4_3_tmean.png', dpi=200)

    fig, ax = plt.subplots(figsize=(8, 5))
    ax.errorbar(lam, [r['u_crane'] for r in table], yerr=[r['u_crane_h'] for r in table],
                fmt='o', capsize=4, color='C0', label='Завантаження кранів (моделювання)')
    ax.errorbar(lam, [r['u_berth'] for r in table], yerr=[r['u_berth_h'] for r in table],
                fmt='s', capsize=4, color='C2', label='Завантаження стоянок (моделювання)')
    b0, b1 = reg['u_crane']['b']
    ax.plot(xs, b0 + b1 * xs, color='C0', lw=1.2,
            label=f'Uкр = {b0:.4f} + {b1:.4f}·λ, R² = {reg["u_crane"]["r2"]:.4f}')
    c0, c1, c2 = reg['u_berth']['b']
    ax.plot(xs, c0 + c1 * xs + c2 * xs ** 2, color='C2', lw=1.2,
            label=f'Uст = {c0:.4f} + {c1:.4f}·λ + {c2:.4f}·λ², '
                  f'R² = {reg["u_berth"]["r2"]:.4f}')
    ax.set_xlabel('Інтенсивність надходження λ, кораблів/добу')
    ax.set_ylabel('Завантаження (частка часу)')
    ax.set_ylim(0, 1)
    ax.grid(alpha=0.3)
    ax.legend(fontsize=9)
    fig.tight_layout()
    fig.savefig(f'{RES}/fig4_4_util.png', dpi=200)


def improve():
    n = json.load(open(f'{RES}/runs.json'))['n_runs']
    table = []
    for mean_arr in IMPROVE_LEVELS:
        for prod in (1.0, PROD):
            with Pool() as p:
                s = summarize(p.map(run_window, [(mean_arr, 1000 + r, False, prod) for r in range(n)]))
            w_st = 2 * s['u_berth']['mean'] * mean_arr
            w_q = s['tmean']['mean'] - w_st
            table.append(dict(mean_arr=mean_arr, prod=prod, tmean=s['tmean']['mean'],
                              tmean_h=s['tmean']['half'], u_berth=s['u_berth']['mean'],
                              u_crane=s['u_crane']['mean'], w_st=w_st, w_q=w_q, k_q=w_q / w_st))
            print({k: round(float(v), 4) for k, v in table[-1].items()}, flush=True)
    save_csv('improve.csv', table)


if __name__ == '__main__':
    {'warmup': warmup, 'runs': pilot, 'estimate': estimate, 'factor': factor,
     'regress': regress, 'improve': improve}[sys.argv[1]]()
