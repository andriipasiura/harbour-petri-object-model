import sys
from harbour import build

SHOW = ['Черга', 'Вільний_1', 'Зайнятий_1', 'Робота_1', 'Ємність_1', 'Кран_1',
        'Вільний_2', 'Зайнятий_2', 'Робота_2', 'Ємність_2', 'Кран_2']


def main(seed=140, tmod=1.4, out=sys.stdout):
    lines = []

    def log(now, event, t):
        k = f" K={t.values['K']}" if event == 'вхід' and 'K' in t.values else ''
        lines.append((now, event, t.name + k))

    model, gen, berths, queue = build(delta=0.1, seed=seed, protocol=log)
    places = {p.name: p for p in model.places}
    marks = []
    model.protocol = lambda now, ev, t: (log(now, ev, t), marks.append([places[n].mark for n in SHOW]))
    model.go(tmod)
    print('t, діб;подія;перехід;' + ';'.join(SHOW), file=out)
    for (now, ev, name), m in zip(lines, marks):
        print(f'{now:.3f};{ev};{name};' + ';'.join(map(str, m)), file=out)


if __name__ == '__main__':
    with open('results/protocol.csv', 'w', encoding='utf-8') as f:
        main(out=f)
    print(open('results/protocol.csv', encoding='utf-8').read())
