"""Router input for the 70 x 60 mm board 11 placement. USB is laid by hand as fixed copper."""
import json, math, sys
from pathlib import Path
import geom
SP = Path(sys.argv[1]); IU = geom.IU
pads, classes, b = geom.load(SP / 'route-start.brd')
names = sorted(classes); nid = {n: i + 1 for i, n in enumerate(names)}
IN_ANALOG = {f'AIN{i}' for i in range(1, 5)} | {f'AIN{i}_F' for i in range(1, 5)} | {f'ADC{i}' for i in range(1, 5)} | {'GND', 'AVDD'}
NOVIA = {'DM', 'DP', 'USB_DM', 'USB_DP', 'OSC_IN', 'OSC_OUT', 'OUT1', 'OUT2', 'OUT3', 'OUT4'}
CLS = {'V5': 3, 'AVDD': 3, 'V3V3': 3, 'GND': 3, 'OUT1': 3, 'OUT2': 3, 'V12': 4, 'OUT3': 4, 'OUT4': 5}
CW = [.20, .25, .28, .45, .60, .80]
cls = lambda n: CLS.get(n, 1 if classes[n] == 2 else 0)
P = {p['ref'] + '.' + p['pad']: (p['x'] / IU, p['y'] / IU) for p in pads}
dm0, dp0, dm1, dp1 = P['U1.32'], P['U1.33'], P['R4.2'], P['R5.2']
USB = {'USB_DM': [[dm0, (53.45, dm0[1]), (54.30, dm0[1] + .85), (54.30, 42.0), (54.30 + dm1[1] - 42.0, dm1[1]), dm1]],
       'USB_DP': [[dp0, (53.25, dp0[1]), (53.80, dp0[1] + .55), (53.80, 42.2), (53.80 + dp1[1] - 42.2, dp1[1]), dp1], [dp1, P['R6.2']]],
       'DM': [[P['J4.2'], P['R4.1']]], 'DP': [[P['J4.3'], P['R5.1']]]}
polys = {s.get('name'): [(float(v.get('x')), float(v.get('y'))) for v in s.find('polygon')] for s in b.findall('signals/signal') if s.find('polygon') is not None}
if __name__ == '__main__':
    pl = ['GND', 'V3V3', 'V12']; out = []
    for p in pads: out.append(f"pad {nid[p['net']]} {p['x']/IU:.6f} {p['y']/IU:.6f} {p['w']/IU} {p['h']/IU} {p['thru']} {p['thru']}")
    for h in b.findall('plain/hole'): out.append(f"hole {h.get('x')} {h.get('y')} {float(h.get('drill'))/2}")
    out += ['noroute 7 44 24 49', 'analog 1 28.8 21 43.9']
    for n in pl: out.append(f'poly {len(polys[n])} ' + ' '.join(f'{x} {y}' for x, y in polys[n]))
    for n, chains in USB.items():
        for c in chains:
            for (x0, y0), (x1, y1) in zip(c, c[1:]): out.append(f'fixed {nid[n]} {x0:.6f} {y0:.6f} {x1:.6f} {y1:.6f} 0.125 1')
    for i, p in enumerate(pads):
        if not p['thru'] and min(p['w'], p['h']) < .3 * IU and cls(p['net']) == 3: out.append(f"neck {i} {int(p['w'] > p['h'])}")
    prio = lambda n: (0 if n.startswith('OSC') else 2 if n.startswith('OUT') else 3 if n in ('V5', 'AVDD') else 4, n)
    for n in sorted((n for n in names if n not in pl and n not in USB), key=prio):
        pins = [i for i, p in enumerate(pads) if p['net'] == n]
        out.append(f"obj {n} {nid[n]} {cls(n)} {int(n in NOVIA)} {int(n in IN_ANALOG)} 0 -1 {len(pins)} " + ' '.join(map(str, pins)))
    for i, p in enumerate(pads):
        if p['net'] in pl and not p['thru']: out.append(f"obj {p['net']}@{p['ref']}.{p['pad']} {nid[p['net']]} {cls(p['net'])} 0 {int(p['net'] in IN_ANALOG)} 1 {pl.index(p['net'])} 1 {i}")
    (SP / 'route').mkdir(exist_ok=True)
    (SP / 'route/in.txt').write_text('\n'.join(out) + '\n')
    ln = lambda q: sum(math.dist(a, c) for a, c in zip(q, q[1:]))
    print(sum(l.startswith('obj') for l in out), 'objects; USB_DM', round(ln(USB['USB_DM'][0]), 2), 'USB_DP', round(ln(USB['USB_DP'][0]), 2), 'plus spur', round(ln(USB['USB_DP'][1]), 2), '| DM', round(ln(USB['DM'][0]), 2), 'DP', round(ln(USB['DP'][0]), 2))
