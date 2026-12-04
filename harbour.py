from collections import deque
from petri import PetriP, PetriT, ArcIn, ArcOut, PetriNet, PetriObjModel


def generator(queue, mean_arr):
    permit = PetriP('Дозвіл', 1)
    arr = PetriT('Прибуття', delay=lambda r: r.expovariate(1 / mean_arr))
    arr.ins = [ArcIn(permit)]
    arr.outs = [ArcOut(permit), ArcOut(queue)]
    return PetriNet('Генератор', [permit, queue], [arr])


def berth(i, queue, kmin, kmax, delta):
    p = {n: PetriP(f'{n}_{i}', m) for n, m in
         [('Вільний', 1), ('Зайнятий', 0), ('Робота', 0), ('Кран', 1), ('Ємність', kmax)]}
    t = {'enter': PetriT(f'Швартування_{i}', 0.0, priority=3, prob=0.5,
                         params={'K': lambda r: r.randint(kmin, kmax)}),
         'unload': PetriT(f'Розвантаження_{i}', delta, priority=2),
         'help': PetriT(f'Допомога_{i}', delta, priority=1),
         'leave': PetriT(f'Відхід_{i}', 0.0, priority=4)}
    t['enter'].ins = [ArcIn(queue), ArcIn(p['Вільний']), ArcIn(p['Ємність'], 'K')]
    t['enter'].outs = [ArcOut(p['Зайнятий']), ArcOut(p['Робота'], 'K')]
    t['unload'].ins = [ArcIn(p['Робота']), ArcIn(p['Кран'])]
    t['unload'].outs = [ArcOut(p['Кран']), ArcOut(p['Ємність'])]
    t['leave'].ins = [ArcIn(p['Зайнятий']), ArcIn(p['Ємність'], kmax, inf=True)]
    t['leave'].outs = [ArcOut(p['Вільний'])]
    net = PetriNet(f'Причал {i}', [queue] + list(p.values()), list(t.values()))
    net.p, net.t = p, t
    return net


def link(b, other):
    help_ = b.t['help']
    help_.ins = [ArcIn(other.p['Робота']), ArcIn(b.p['Кран']), ArcIn(b.p['Вільний'], inf=True)]
    help_.outs = [ArcOut(b.p['Кран']), ArcOut(other.p['Ємність'])]
    b.places += [other.p['Робота'], other.p['Ємність']]


def build(mean_arr=1.25, a=0.5, b=1.5, delta=0.01, seed=1, protocol=None):
    kmin, kmax = round(a / delta), round(b / delta)
    queue = PetriP('Черга', 0)
    gen = generator(queue, mean_arr)
    b1, b2 = berth(1, queue, kmin, kmax, delta), berth(2, queue, kmin, kmax, delta)
    link(b1, b2)
    link(b2, b1)
    return PetriObjModel([gen, b1, b2], seed=seed, protocol=protocol), gen, (b1, b2), queue


class ShipTimes:

    def __init__(self, gen, berths):
        self.arrivals, self.moored, self.times = deque(), {}, []
        gen.transitions[0].on_out.append(self.arrivals.append)
        for i, b in enumerate(berths, 1):
            b.t['enter'].on_in.append(lambda now, i=i: self.moored.__setitem__(i, self.arrivals.popleft()))
            b.t['leave'].on_in.append(lambda now, i=i: self.times.append(now - self.moored[i]))


def run(tmod=20000.0, **kw):
    model, gen, berths, queue = build(**kw)
    st = ShipTimes(gen, berths)
    model.go(tmod)
    T, times = tmod, st.times
    mean = lambda name: sum(b.p[name].mean for b in berths) / T
    return dict(n=len(times), tmin=min(times), tmax=max(times), tmean=sum(times) / len(times),
                u_berth=mean('Зайнятий') / 2, u_crane=1 - mean('Кран') / 2)


if __name__ == '__main__':
    r = run()
    text = (f"Час моделювання 20000 діб, seed 1\n"
            f"Обслуговано кораблів: {r['n']}\n"
            f"Час перебування в гавані, діб: мінімальний {r['tmin']:.3f}, "
            f"максимальний {r['tmax']:.3f}, середній {r['tmean']:.3f}\n"
            f"Завантаження якірних стоянок: {r['u_berth']:.3f}\n"
            f"Завантаження кранів: {r['u_crane']:.3f}\n")
    print(text, end='')
    with open('results/base.txt', 'w', encoding='utf-8') as f:
        f.write(text)
