from collections import deque
from petri import PetriP, PetriT, ArcIn, ArcOut, PetriNet, PetriSim, PetriObjModel


class ShipTimes:
    def __init__(self, gen, berths):
        self.arrivals, self.moored, self.times = deque(), {}, []
        gen.transitions[0].on_out.append(self.arrivals.append)
        for i, b in enumerate(berths, 1):
            b.t['enter'].on_in.append(lambda now, i=i: self.moor(i))
            b.t['leave'].on_in.append(lambda now, i=i: self.leave(i, now))

    def moor(self, i):
        self.moored[i] = self.arrivals.popleft()

    def leave(self, i, now):
        self.times.append(now - self.moored[i])


class Harbour:
    def __init__(self, mean_arr=1.25, a=0.5, b=1.5, speedup=2.0, seed=1, protocol=None):
        self.queue = PetriP('Черга', 0)
        self.gen = self.generator(mean_arr)
        self.berths = (self.berth(1, a, b), self.berth(2, a, b))
        self.link(self.berths[0], self.berths[1], speedup)
        self.link(self.berths[1], self.berths[0], speedup)
        self.objs = [PetriSim(self.gen, priority=0)] + [PetriSim(b, priority=1) for b in self.berths]
        self.model = PetriObjModel(self.objs, seed=seed, protocol=protocol)
        self.ships = ShipTimes(self.gen, self.berths)

    def generator(self, mean_arr):
        permit = PetriP('Дозвіл', 1)
        arr = PetriT('Прибуття', delay=lambda r: r.expovariate(1 / mean_arr))
        arr.ins = [ArcIn(permit)]
        arr.outs = [ArcOut(permit), ArcOut(self.queue)]
        return PetriNet('Генератор', [permit, self.queue], [arr])

    def berth(self, i, a, b):
        queue = self.queue
        p = {n: PetriP(f'{n}_{i}', m) for n, m in
             [('Вільний', 1), ('Причалено', 0), ('Зайнятий', 0), ('Розвантажено', 0),
              ('Кран', 1), ('Допомагає', 0)]}
        t = {'enter': PetriT(f'Швартування_{i}', 0.0, priority=3, prob=0.5),
             'unload': PetriT(f'Розвантаження_{i}', lambda r: r.uniform(a, b), priority=2),
             'leave': PetriT(f'Відхід_{i}', 0.0, priority=5),
             'help': PetriT(f'Допомога_{i}', 0.0, priority=1),
             'back': PetriT(f'Повернення_{i}', 0.0, priority=4),
             'free': PetriT(f'Звільнення_{i}', 0.0, priority=4)}
        t['enter'].ins = [ArcIn(queue), ArcIn(p['Вільний'])]
        t['enter'].outs = [ArcOut(p['Причалено']), ArcOut(p['Зайнятий'])]
        t['unload'].ins = [ArcIn(p['Причалено']), ArcIn(p['Кран'])]
        t['unload'].outs = [ArcOut(p['Кран']), ArcOut(p['Розвантажено'])]
        t['leave'].ins = [ArcIn(p['Розвантажено']), ArcIn(p['Зайнятий'])]
        t['leave'].outs = [ArcOut(p['Вільний'])]
        t['back'].ins = [ArcIn(p['Допомагає']), ArcIn(p['Причалено'], inf=True)]
        t['back'].outs = [ArcOut(p['Кран'])]
        net = PetriNet(f'Причал {i}', [queue] + list(p.values()), list(t.values()))
        net.p, net.t = p, t
        return net

    def link(self, b, other, speedup):
        b.t['help'].ins = [ArcIn(b.p['Кран']), ArcIn(b.p['Вільний'], inf=True),
                           ArcIn(other.p['Зайнятий'], inf=True)]
        b.t['help'].outs = [ArcOut(b.p['Допомагає'])]
        b.t['help'].links = [(other.t['unload'], 1 / speedup)]
        b.t['back'].links = [(other.t['unload'], speedup)]
        b.t['free'].ins = [ArcIn(b.p['Допомагає']), ArcIn(other.p['Вільний'], inf=True)]
        b.t['free'].outs = [ArcOut(b.p['Кран'])]
        b.places += [other.p['Зайнятий'], other.p['Вільний']]

    def run(self, tmod):
        self.model.go(tmod)
        times = self.ships.times
        mean = lambda name: sum(b.p[name].mean for b in self.berths) / tmod
        return dict(n=len(times), tmin=min(times), tmax=max(times),
                    tmean=sum(times) / len(times),
                    u_berth=mean('Зайнятий') / 2, u_crane=1 - mean('Кран') / 2)


if __name__ == '__main__':
    r = Harbour().run(20000.0)
    text = (f"Час моделювання 20000 діб, seed 1\n"
            f"Обслуговано кораблів: {r['n']}\n"
            f"Час перебування в гавані, діб: мінімальний {r['tmin']:.3f}, "
            f"максимальний {r['tmax']:.3f}, середній {r['tmean']:.3f}\n"
            f"Завантаження якірних стоянок: {r['u_berth']:.3f}\n"
            f"Завантаження кранів: {r['u_crane']:.3f}\n")
    print(text, end='')
    with open('results/base.txt', 'w', encoding='utf-8') as f:
        f.write(text)
