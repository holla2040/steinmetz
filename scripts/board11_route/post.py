"""Turn a router result into exact Fusion geometry (integer units) and check it independently of the router."""
import json, math, os, sys, time
from collections import defaultdict
from pathlib import Path
import geom, prep
IU = geom.IU; G = 16000                      # grid step in units
VD, VH = .651, .30; EPS = 1e-6
SP = prep.SP; pads = prep.pads; names = prep.names; classes = prep.classes
for p in pads: p['id'] = p['ref'] + '.' + p['pad']
u = lambda mm: int(round(mm * IU))

def read(path):
    """[(name, net, [ [ [(x,y,layer,class)...] ... ] ], [via...])]"""
    L = open(path).read().split('\n'); k = 0; out = []
    while k < len(L) and L[k]:
        _, name, nid, cls, np = L[k].split(); k += 1; paths = []
        for _ in range(int(np)):
            v = list(map(int, L[k].split())); k += 1
            paths.append([tuple(v[1 + 4 * i:5 + 4 * i]) for i in range(v[0])])
        v = list(map(int, L[k].split())); k += 1
        out.append((name, names[int(nid) - 1], int(cls), paths, [(v[1 + 2 * i], v[2 + 2 * i]) for i in range(v[0])]))
    return out

def build(objs):
    """Straight runs split at every corner, width change and junction; pad ends moved onto the exact centers."""
    segs, vias = [], []
    for name, net, cls, paths, vs in objs:
        mine = [p for p in pads if p['net'] == net]
        if '@' in name: mine = [p for p in mine if p['id'] == name.split('@')[1]]
        center = {(round(p['x'] / G), round(p['y'] / G)): p for p in mine}
        stops = defaultdict(int)               # nodes where any path starts or ends
        for q in paths:
            for e in (q[0], q[-1]): stops[e[:3]] += 1
        viaset = {(x, y) for x, y in vs}
        for q in paths:
            keep = [0]
            for i in range(1, len(q) - 1):
                a, b, c = q[i - 1], q[i], q[i + 1]
                turn = (b[0] - a[0], b[1] - a[1], b[2] - a[2]) != (c[0] - b[0], c[1] - b[1], c[2] - b[2])
                widen = a[3] == 2 and b[3] != 2; narrow = b[3] != 2 and c[3] == 2   # 2 is the neck class
                if turn or b[:3] in stops or widen or narrow or b[:2] in viaset: keep.append(i)
            keep.append(len(q) - 1)
            for i, j in zip(keep, keep[1:]):
                a, b = q[i], q[j]
                if a[:2] == b[:2]: continue
                # a run is as wide as its narrowest node, so a neck never bulges into a neighbour
                w = min(prep.CW[n[3]] for n in q[i:j + 1])
                segs.append([net, name, 1 if a[2] == 0 else 304, a[0] * G, a[1] * G, b[0] * G, b[1] * G, u(w)])
        for v in viaset: vias.append([net, name, v[0] * G, v[1] * G])
        # exact pad centers: at most 0.035 mm from the grid, always inside the pad
        for (gx, gy), p in center.items():
            if (gx * G, gy * G) == (p['x'], p['y']): continue
            ends = [s for s in segs if s[1] == name and ((s[3], s[4]) == (gx * G, gy * G) or (s[5], s[6]) == (gx * G, gy * G)) and (p['thru'] or s[2] == 1)]
            assert ends, (name, p['id'])
            for s in ends:
                k = 3 if (s[3], s[4]) == (gx * G, gy * G) else 5
                ox, oy = s[8 - k], s[9 - k]
                same_line = (ox == p['x'] and s[k] == p['x']) or (oy == p['y'] and s[k + 1] == p['y'])
                if same_line: s[k], s[k + 1] = p['x'], p['y']
                else: segs.append([net, name, s[2], s[k], s[k + 1], p['x'], p['y'], s[7]])
    for net, chains in prep.USB.items():
        for c in chains:
            for a, b in zip(c, c[1:]):
                if math.dist(a, b) > 1e-9: segs.append([net, net, 1, u(a[0]), u(a[1]), u(b[0]), u(b[1]), u(.25)])
    # split at every end of the same net that lies on a run, then drop doubled copper (the widest stays)
    pts = defaultdict(set)
    for q in segs: pts[q[0], q[2]] |= {(q[3], q[4]), (q[5], q[6])}
    for v in vias: pts[v[0], 1].add((v[2], v[3])); pts[v[0], 304].add((v[2], v[3]))
    parts = {}
    for net, name, lay, x0, y0, x1, y1, w in segs:
        if (x0, y0) == (x1, y1): continue
        dx, dy = x1 - x0, y1 - y0; l2 = dx * dx + dy * dy
        on = [(((x - x0) * dx + (y - y0) * dy), (x, y)) for x, y in pts[net, lay] if (x - x0) * dy == (y - y0) * dx and 0 < (x - x0) * dx + (y - y0) * dy < l2]
        line = [(x0, y0)] + [p for _, p in sorted(on)] + [(x1, y1)]
        for p, q in zip(line, line[1:]):
            k = (net, lay, *sorted([p, q]))
            if k not in parts or parts[k][7] < w: parts[k] = [net, name, lay, *p, *q, w]
    clean = list(parts.values())
    return clean, vias

def pt_seg(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay; l = dx * dx + dy * dy
    t = 0 if l == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / l))
    return math.hypot(px - ax - t * dx, py - ay - t * dy)
def cross(a, b, c, d):
    o = lambda p, q, r: (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
    return o(a, b, c) * o(a, b, d) < 0 and o(c, d, a) * o(c, d, b) < 0
def seg_seg(a, b, c, d):
    if cross(a, b, c, d): return 0.
    return min(pt_seg(*a, *c, *d), pt_seg(*b, *c, *d), pt_seg(*c, *a, *b), pt_seg(*d, *a, *b))
def seg_rect(a, b, r):
    x0, y0, x1, y1 = r
    if any(x0 <= p[0] <= x1 and y0 <= p[1] <= y1 for p in (a, b)): return 0.
    q = [(x0, y0), (x1, y0), (x1, y1), (x0, y1)]
    return min(seg_seg(a, b, q[i], q[(i + 1) % 4]) for i in range(4))

def check(segs, vias, gap=.16):
    bad = []; mm = lambda v: v / IU
    shapes = []                                # (net, layers, bbox, kind, data, label)
    for net, name, lay, x0, y0, x1, y1, w in segs:
        a, b, r = (mm(x0), mm(y0)), (mm(x1), mm(y1)), mm(w) / 2
        shapes.append((net, {lay}, (min(a[0], b[0]) - r, min(a[1], b[1]) - r, max(a[0], b[0]) + r, max(a[1], b[1]) + r), 'seg', (a, b, r), name))
    for net, name, x, y in vias:
        c = (mm(x), mm(y)); r = VD / 2
        shapes.append((net, {1, 304}, (c[0] - r, c[1] - r, c[0] + r, c[1] + r), 'seg', (c, c, r), 'via ' + name))
    for p in pads:
        x, y, w, h = mm(p['x']), mm(p['y']), mm(p['w']) / 2, mm(p['h']) / 2
        if p['thru']: shapes.append((p['net'], {1, 304}, (x - w, y - w, x + w, y + w), 'seg', ((x, y), (x, y), w), p['id']))
        else: shapes.append((p['net'], {1}, (x - w, y - h, x + w, y + h), 'rect', (x - w, y - h, x + w, y + h), p['id']))
    cell = defaultdict(list)
    for i, s in enumerate(shapes):
        for cx in range(int((s[2][0] - 1) // 2), int((s[2][2] + 1) // 2) + 1):
            for cy in range(int((s[2][1] - 1) // 2), int((s[2][3] + 1) // 2) + 1): cell[cx, cy].append(i)
    worst = 9; done = set()
    for ids in cell.values():
        for m, i in enumerate(ids):
            for j in ids[m + 1:]:
                if (i, j) in done: continue
                done.add((i, j)); s, t = shapes[i], shapes[j]
                if s[0] == t[0] or not (s[1] & t[1]) or (s[3] == 'rect' and t[3] == 'rect'): continue
                if s[3] == 'rect': s, t = t, s
                d = seg_rect(s[4][0], s[4][1], t[4]) - s[4][2] if t[3] == 'rect' else seg_seg(s[4][0], s[4][1], t[4][0], t[4][1]) - s[4][2] - t[4][2]
                worst = min(worst, d)
                if d < gap - EPS: bad.append((round(d, 4), 'gap', s[0], s[5], t[0], t[5], tuple(round(v, 2) for v in s[4][0])))
    # board edge, corner holes, keepouts
    holes = [(float(h.get('x')), float(h.get('y')), float(h.get('drill')) / 2) for h in prep.b.findall('plain/hole')]
    edge = 9
    for s in shapes[:len(segs) + len(vias)]:
        x0, y0, x1, y1 = s[2]; a, b, r = s[4]
        d = min([x0, y0, 70 - x1, 60 - y1] + [pt_seg(h[0], h[1], *a, *b) - r - h[2] for h in holes]); edge = min(edge, d)
        if d < 1.02 - EPS: bad.append((round(d, 4), 'edge or hole', s[0], s[5], tuple(round(v, 2) for v in a)))
        if seg_rect(a, b, (7, 44, 24, 49)) - r < .1: bad.append((0, 'no-route block', s[0], s[5], a))
        if s[0] not in prep.IN_ANALOG and seg_rect(a, b, (1, 28.8, 21, 43.9)) - r <= 0: bad.append((0, 'analog area', s[0], s[5], a))
    # drills, vias against surface pads, vias inside their own plane
    dr = [(mm(x), mm(y), VH / 2, 'via ' + n) for _, n, x, y in vias] + [(mm(p['x']), mm(p['y']), mm(p['drill']) / 2, p['id']) for p in pads if p['thru']]
    for i, a in enumerate(dr):
        for b in dr[i + 1:]:
            d = math.hypot(a[0] - b[0], a[1] - b[1]) - a[2] - b[2]
            if d < .16 - EPS: bad.append((round(d, 4), 'drill gap', a[3], b[3]))
    # inside the board a via ring is 0.7064 mm (8 mil ring rule) and a 1 mm drill pad 1.508 mm
    inner = [(mm(x), mm(y), .3532, net, 'via ' + n) for net, n, x, y in vias] + [(mm(p['x']), mm(p['y']), mm(p['drill']) * .754, p['net'], p['id']) for p in pads if p['thru']]
    for i, q in enumerate(inner):
        for t in inner[i + 1:]:
            d = math.hypot(q[0] - t[0], q[1] - t[1]) - q[2] - t[2]
            if q[3] != t[3] and d < gap - EPS: bad.append((round(d, 4), 'inner ring gap', q[4], t[4]))
    for net, name, x, y in vias:
        c = (mm(x), mm(y))
        for p in pads:
            if not p['thru']:
                q = (mm(p['x'] - p['w'] / 2), mm(p['y'] - p['h'] / 2), mm(p['x'] + p['w'] / 2), mm(p['y'] + p['h'] / 2))
                d = seg_rect(c, c, q) - VD / 2
                if d < .1524 - EPS: bad.append((round(d, 4), 'via near surface pad', net, name, p['id']))
        if net in ('V3V3', 'V12', 'GND'):
            q = prep.polys[net]; ins = False; ed = 9
            for (ax, ay), (bx, by) in zip(q, q[1:] + q[:1]):
                if (ay > c[1]) != (by > c[1]) and c[0] < (bx - ax) * (c[1] - ay) / (by - ay) + ax: ins = not ins
                ed = min(ed, pt_seg(*c, ax, ay, bx, by))
            if not ins or ed < VD / 2: bad.append((round(ed, 3), 'via off its plane', net, name, c))
    # nets that may not use vias, layers, widths, necks
    for net, name, x, y in vias:
        if net in prep.NOVIA: bad.append((0, 'via on a no-via net', net, (mm(x), mm(y))))
    fine = [p for p in pads if min(p['w'], p['h']) < .3 * IU]; necks = defaultdict(float)
    for net, name, lay, x0, y0, x1, y1, w in segs:
        want = prep.CW[prep.cls(net)]
        if net in prep.USB and lay != 1: bad.append((0, 'USB off the top layer', net))
        if abs(mm(w) - want) > 1e-6:
            far = max(min(math.hypot(mm(x - p['x']), mm(y - p['y'])) for p in fine if p['net'] == net) for x, y in ((x0, y0), (x1, y1)))
            necks[net] += math.hypot(mm(x1 - x0), mm(y1 - y0))
            if mm(w) < .28 or far > 2.6: bad.append((round(far, 2), 'width', net, name, mm(w)))
    # connectivity from exact coordinates only
    par = {}
    def find(a):
        par.setdefault(a, a)
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    join = lambda a, b: par.__setitem__(find(a), find(b)); deg = defaultdict(int)
    for net, name, lay, x0, y0, x1, y1, w in segs:
        join((net, lay, x0, y0), (net, lay, x1, y1)); deg[net, lay, x0, y0] += 1; deg[net, lay, x1, y1] += 1
    for net, name, x, y in vias:
        join((net, 1, x, y), (net, 304, x, y)); deg[net, 1, x, y] += 9; deg[net, 304, x, y] += 9
        if net in ('GND', 'V3V3', 'V12'): join((net, 1, x, y), (net, 'plane'))
    for p in pads:
        k = (p['net'], 1, p['x'], p['y']); find(k); deg[k] += 9
        if p['thru']:
            join(k, (p['net'], 304, p['x'], p['y'])); deg[p['net'], 304, p['x'], p['y']] += 9
            if p['net'] in ('GND', 'V3V3', 'V12'): join(k, (p['net'], 'plane'))
    for net in names:
        roots = {find((net, 1, p['x'], p['y'])) for p in pads if p['net'] == net}
        if len(roots) != 1: bad.append((len(roots), 'net not joined', net))
    for k, v in deg.items():
        if v < 2: bad.append((0, 'loose end', k[0], k[1], (mm(k[2]), mm(k[3]))))
    length = sum(math.hypot(mm(s[5] - s[3]), mm(s[6] - s[4])) for s in segs)
    return bad, dict(length=round(length, 2), vias=len(vias), wires=len(segs), smallest_gap=round(worst, 4), smallest_edge=round(edge, 4), necks={k: round(v, 2) for k, v in necks.items()})

def publish(segs, vias):
    f = SP / 'live/plan.json'
    if not f.exists(): return
    d = json.loads(f.read_text())
    d['tracks'] = [[round(v / IU, 4) for v in s[3:7]] + [s[2], round(s[7] / IU, 3)] for s in segs]; d['vias'] = [[round(v[2] / IU, 4), round(v[3] / IU, 4)] for v in vias]
    t = f.with_suffix('.tmp'); t.write_text(json.dumps(d)); os.replace(t, f)

if __name__ == '__main__':
    best = None
    for f in sys.argv[2:]:
        segs, vias = build(read(f)); bad, m = check(segs, vias)
        print(Path(f).name, 'problems', len(bad), m)
        for q in sorted(bad, key=str)[:8]: print('    ', q)
        if not bad and (best is None or (m['vias'], m['length']) < best[0]): best = ((m['vias'], m['length']), segs, vias, f, m)
    if best:
        json.dump(dict(source=best[3], metrics=best[4], segs=best[1], vias=best[2]), open(SP / 'route/plan_final.json', 'w')); publish(best[1], best[2]); print('kept', best[3], best[4])
