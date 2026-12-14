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
    def __init__(self, name, delay=0.0, priority=0, prob=1.0):
        self.name, self.delay, self.priority, self.prob = name, delay, priority, prob
        self.ins, self.outs = [], []
        self.buffer = []
        self.links = []
        self.owner = None
        self.on_in, self.on_out = [], []

    @property
    def tout(self):
        return self.buffer[0] if self.buffer else INF

    def condition(self):
        return all(a.p.mark >= a.k for a in self.ins)

    def act_in(self, now, rng):
        for a in self.ins:
            if not a.inf:
                a.p.mark -= a.k
        d = self.delay(rng) if callable(self.delay) else self.delay
        self.buffer.append(now + d)
        self.buffer.sort()
        for f in self.on_in:
            f(now)

    def act_out(self, now):
        self.buffer.pop(0)
        for a in self.outs:
            a.p.mark += a.k
        for target, k in self.links:
            target.rescale(now, k)
        for f in self.on_out:
            f(now)

    def rescale(self, now, k):
        if self.buffer:
            self.buffer = [now + (t - now) * k for t in self.buffer]
            if self.owner:
                self.owner.find_event_min()


class PetriNet:
    def __init__(self, name, places, transitions):
        self.name, self.places, self.transitions = name, places, transitions


class PetriSim:
    def __init__(self, net, priority=0):
        self.net, self.name, self.priority = net, net.name, priority
        self.time_min, self.event_min = INF, None
        self.protocol = None
        for t in net.transitions:
            t.owner = self

    def find_event_min(self):
        self.event_min = min(self.net.transitions, key=lambda t: t.tout)
        self.time_min = self.event_min.tout

    def active(self):
        return [t for t in self.net.transitions if t.prob > 0 and t.condition()]

    def resolve_conflict(self, active, rng):
        top = max(t.priority for t in active)
        cand = [t for t in active if t.priority == top]
        if len(cand) == 1:
            return cand[0]
        r, acc = rng.random() * sum(t.prob for t in cand), 0.0
        for t in cand:
            acc += t.prob
            if r < acc:
                return t
        return cand[-1]

    def input(self, now, rng):
        active = self.active()
        while active:
            t = self.resolve_conflict(active, rng)
            t.act_in(now, rng)
            if self.protocol:
                self.protocol(now, 'вхід', self, t)
            active = self.active()
        self.find_event_min()

    def output(self, now):
        for t in self.net.transitions:
            while t.tout == now:
                t.act_out(now)
                if self.protocol:
                    self.protocol(now, 'вихід', self, t)
        self.find_event_min()


class PetriObjModel:
    def __init__(self, objs, seed=1, protocol=None):
        self.objs = objs
        self.rng = random.Random(seed)
        self.places = list({id(p): p for o in objs for p in o.net.places}.values())
        self.time = 0.0
        for o in objs:
            o.protocol = protocol

    def order(self):
        objs = self.objs[:]
        self.rng.shuffle(objs)
        return sorted(objs, key=lambda o: -o.priority)

    def choose(self, conflict):
        top = max(o.priority for o in conflict)
        cand = [o for o in conflict if o.priority == top]
        return cand[0] if len(cand) == 1 else self.rng.choice(cand)

    def input(self):
        for o in self.order():
            o.input(self.time, self.rng)

    def go(self, tmod):
        self.input()
        while True:
            tmin = min(o.time_min for o in self.objs)
            tnext = min(tmin, tmod)
            for p in self.places:
                p.stat(tnext - self.time)
            self.time = tnext
            if tmin > tmod:
                return
            obj = self.choose([o for o in self.objs if o.time_min == tmin])
            obj.output(self.time)
            self.input()
