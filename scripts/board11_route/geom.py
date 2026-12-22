"""Exact pad geometry of the exported board, in integer Fusion units (320000 per mm)."""
import json, math, re, sys, xml.etree.ElementTree as ET
from collections import defaultdict
IU = 320000
def iu(s): return int(round(float(s) * IU))
def load(path):
    b = ET.parse(path).find('drawing/board')
    pk = {}
    for lib in b.findall('libraries/library'):
        for p in lib.findall('packages/package'):
            pads = []
            for s in p.findall('smd'):
                pads.append(dict(name=s.get('name'), x=iu(s.get('x')), y=iu(s.get('y')), dx=iu(s.get('dx')), dy=iu(s.get('dy')),
                                 rot=s.get('rot', 'R0'), layer=int(s.get('layer')), thru=0, round=float(s.get('roundness', 0))))
            for s in p.findall('pad'):
                pads.append(dict(name=s.get('name'), x=iu(s.get('x')), y=iu(s.get('y')), dia=iu(s.get('diameter', 0)), drill=iu(s.get('drill')),
                                 rot=s.get('rot', 'R0'), shape=s.get('shape', 'round'), thru=1))
            pk[(lib.get('name'), p.get('name'))] = pads
    netof = {}
    classes = {}
    for s in b.findall('signals/signal'):
        classes[s.get('name')] = int(s.get('class') or 0)
        for c in s.findall('contactref'):
            netof[c.get('element'), c.get('pad')] = s.get('name')
    pads = []
    for e in b.findall('elements/element'):
        r = e.get('rot', 'R0'); assert 'M' not in r and 'S' not in r, r
        a = int(round(float(r[1:]))) % 360
        c, s = {0: (1, 0), 90: (0, 1), 180: (-1, 0), 270: (0, -1)}[a]
        ex, ey = iu(e.get('x')), iu(e.get('y'))
        for p in pk[(e.get('library'), e.get('package'))]:
            x, y = ex + c * p['x'] - s * p['y'], ey + s * p['x'] + c * p['y']
            pr = int(round(float(p['rot'].lstrip('MSR') or 0))) % 180
            if p['thru']:
                w = h = p['dia']
            else:
                w, h = p['dx'], p['dy']
                if (a + pr) % 180 == 90: w, h = h, w
                assert (a + pr) % 90 == 0
            pads.append(dict(ref=e.get('name'), pad=p['name'], pkg=e.get('package'), net=netof.get((e.get('name'), p['name'])), x=x, y=y, w=w, h=h,
                             thru=p['thru'], drill=p.get('drill', 0), shape=p.get('shape'), rnd=p.get('round', 0)))
    return pads, classes, b
if __name__ == '__main__':
    pads, classes, b = load(sys.argv[1])
    print(len(pads), 'pads', sum(p['net'] is None for p in pads), 'without a net', len(classes), 'nets')
    from collections import Counter
    print(Counter((p['pkg'], p['thru'], p['w'] / IU, p['h'] / IU, p['drill'] / IU, p['shape'], p['rnd']) for p in pads))
    for n in ('GND', 'V3V3', 'V12'):
        q = [p for p in pads if p['net'] == n]
        print(n, 'smd', sum(not p['thru'] for p in q), 'thru', sum(p['thru'] for p in q))
    for r in ('U1', 'U5', 'U4', 'Y1', 'C7', 'R4', 'R5', 'R6', 'J4', 'Q4', 'D5', 'J17', 'K1', 'K2'):
        print(r, [(p['pad'], p['net'], p['x'] / IU, p['y'] / IU) for p in pads if p['ref'] == r])
