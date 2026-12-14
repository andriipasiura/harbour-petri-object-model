import sys
from petri import INF
from harbour import Harbour

SHOW = ['Черга', 'Вільний_1', 'Зайнятий_1', 'Кран_1', 'Допомагає_1',
        'Вільний_2', 'Зайнятий_2', 'Кран_2', 'Допомагає_2']


def main(seed=209, tmod=2.5, out=sys.stdout):
    print('t, діб;подія;об’єкт;перехід;' + ';'.join(SHOW) + ';tвих_1;tвих_2', file=out)
    places, unload = {}, []

    def log(now, event, obj, t):
        marks = ';'.join(str(places[n].mark) for n in SHOW)
        ends = ';'.join('–' if u.tout == INF else f'{u.tout:.3f}' for u in unload)
        print(f'{now:.3f};{event};{obj.name};{t.name};{marks};{ends}', file=out)

    h = Harbour(seed=seed, protocol=log)
    places.update({p.name: p for p in h.model.places})
    unload += [b.t['unload'] for b in h.berths]
    h.model.go(tmod)


if __name__ == '__main__':
    with open('results/protocol.csv', 'w', encoding='utf-8') as f:
        main(out=f)
    print(open('results/protocol.csv', encoding='utf-8').read())
