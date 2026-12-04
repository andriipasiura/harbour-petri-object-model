import math
import random

INF = math.inf


class PetriP:

    def __init__(self, name, mark=0):
        self.name = name
        self.mark = mark
        self.mean = 0.0

    def stat(self, dt):
        self.mean += self.mark * dt


class ArcIn:

    def __init__(self, p, k=1, inf=False):
        self.p, self.k, self.inf = p, k, inf


class ArcOut:

    def __init__(self, p, k=1):
        self.p, self.k = p, k


class PetriT:

    def __init__(self, name, delay=0.0, priority=0, prob=1.0, params=None):
        self.name, self.delay, self.priority, self.prob = name, delay, priority, prob
        self.params = params or {}
        self.ins, self.outs = [], []
        self.tout = INF
        self.values = {}
        self.on_in, self.on_out = [], []
        self._next = None

    def k(self, arc, values):
        return values[arc.k] if isinstance(arc.k, str) else arc.k

    def sample(self, rng):
        if self._next is None:
            self._next = {n: f(rng) for n, f in self.params.items()}
        return self._next

    def condition(self, rng):
        values = self.sample(rng)
        return all(a.p.mark >= self.k(a, values) for a in self.ins)

    def act_in(self, now, rng):
        assert self.tout == INF, f'{self.name}: повторний запуск активного переходу'
        self.values, self._next = self.sample(rng), None
        for a in self.ins:
            if not a.inf:
                a.p.mark -= self.k(a, self.values)
        d = self.delay(rng) if callable(self.delay) else self.delay
        self.tout = now + d
        for f in self.on_in:
            f(now)

    def act_out(self, now):
        for a in self.outs:
            a.p.mark += self.k(a, self.values)
        self.tout = INF
        for f in self.on_out:
            f(now)


class PetriNet:
    def __init__(self, name, places, transitions):
        self.name, self.places, self.transitions = name, places, transitions


class PetriObjModel:
    def __init__(self, nets, seed=1, protocol=None):
        self.nets = nets
        self.rng = random.Random(seed)
        self.places = list({id(p): p for n in nets for p in n.places}.values())
        self.trans = [t for n in nets for t in n.transitions]
        self.time = 0.0
        self.protocol = protocol

    def resolve_conflict(self, enabled):
        top = max(t.priority for t in enabled)
        cand = [t for t in enabled if t.priority == top]
        if len(cand) == 1:
            return cand[0]
        r, acc = self.rng.random() * sum(t.prob for t in cand), 0.0
        for t in cand:
            acc += t.prob
            if r < acc:
                return t
        return cand[-1]

    def input(self):
        while True:
            enabled = [t for t in self.trans if t.tout == INF and t.condition(self.rng)]
            if not enabled:
                return
            t = self.resolve_conflict(enabled)
            t.act_in(self.time, self.rng)
            if self.protocol:
                self.protocol(self.time, 'вхід', t)

    def output(self):
        for t in self.trans:
            if t.tout == self.time:
                t.act_out(self.time)
                if self.protocol:
                    self.protocol(self.time, 'вихід', t)

    def go(self, tmod):
        self.input()
        while True:
            tmin = min(t.tout for t in self.trans)
            tnext = min(tmin, tmod)
            for p in self.places:
                p.stat(tnext - self.time)
            self.time = tnext
            if tmin > tmod:
                return
            self.output()
            self.input()
