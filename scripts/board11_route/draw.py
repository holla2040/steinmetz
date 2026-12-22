"""Draw the checked plan net by net. Every call is guarded by the document identity and read back exactly."""
import json, sys, time
from collections import Counter
from pathlib import Path
sys.path[:0] = ['src', '.']
from bridge import FusionBridge
SP = Path(sys.argv[1]); R = SP / 'route'
ident = json.loads((R / 'ident.json').read_text()); plan = json.loads((R / 'plan_final.json').read_text())
br = FusionBridge(timeout=120).connect()
now = br.document_identity(); assert now == ident, (now, ident)
IU = 320000
def say(t):
    if not (SP / 'live').is_dir(): return
    with open(SP / 'live/progress.txt', 'a') as f: f.write(time.strftime('%H:%M:%S ') + t + '\n')
nets = {}
for s in plan['segs']: nets.setdefault(s[0], ([], []))[0].append(s)
for v in plan['vias']: nets.setdefault(v[0], ([], []))[1].append(v)
def chains(segs):
    out = []
    for _, _, lay, x0, y0, x1, y1, w in segs:
        if out and out[-1][0] == lay and out[-1][1] == w and out[-1][2][-1] == [x0, y0]: out[-1][2].append([x1, y1])
        else: out.append([lay, w, [[x0, y0], [x1, y1]]])
    return out
key = lambda lay, w, x0, y0, x1, y1: (lay, w, *sorted([(x0, y0), (x1, y1)]))
READ = '''
def _back(b, s):
    return dict(w=[[w.layer, w.width, w.startPoint.x, w.startPoint.y, w.endPoint.x, w.endPoint.y] for w in _items(s.wires) if w.isValid],
                v=[[v.x, v.y, v.drill, v.diameter, v.startLayer, v.endLayer] for v in _items(s.vias)], aw=b.airWires.count, net_aw=s.airWires.count)
'''
def compare(net, got):
    segs, vias = nets.get(net, ([], []))
    a = Counter(key(s[2], s[7], *s[3:7]) for s in segs); b = Counter(key(*w) for w in got['w'])
    c = Counter((v[2], v[3], 96000, 208320, 1, 304) for v in vias); d = Counter(tuple(v) for v in got['v'])
    return list((a - b).items())[:4], list((b - a).items())[:4], list((c - d).items())[:4], list((d - c).items())[:4]
def draw(net):
    segs, vias = nets[net]
    body = READ + '''
def run(_context):
    b = _board(); s = b.signals.itemByName(NET)
    if [w for w in _items(s.wires) if w.isValid] or s.vias.count: raise RuntimeError('signal %s already has copper' % NET)
    pt = _E.EcadPoint2D.create
    for x, y in VIAS: s.vias.addByCenterDrill(pt(x, y), 96000, 208320)
    for lay, w, pts in CHAINS: s.routing.routePath([pt(x, y) for x, y in pts], lay, w)
    adsk.doEvents()
    _emit(_back(b, s))
'''
    body = body.replace('NET', repr(net)).replace('VIAS', repr([[v[2], v[3]] for v in vias])).replace('CHAINS', repr(chains(segs)))
    return br.run_json(body, ident)
if __name__ == '__main__':
    todo = sys.argv[2:]
    if todo == ['all']:
        first = ['USB_DM', 'USB_DP', 'DM', 'DP', 'OSC_IN', 'OSC_OUT', 'V5', 'AVDD', 'V12', 'V3V3', 'GND', 'OUT1', 'OUT2', 'OUT3', 'OUT4']
        todo = [n for n in first if n in nets] + sorted(n for n in nets if n not in first)
        done = set(br.run_json('def run(_context):\n    _emit([s.name for s in _items(_board().signals) if s.vias.count or [w for w in _items(s.wires) if w.isValid]])\n', ident))
        todo = [n for n in todo if n not in done]
    t0 = time.time(); last = 0
    for k, net in enumerate(todo, 1):
        got = draw(net); diff = compare(net, got)
        ok = not any(diff) and not got['net_aw']
        print(f"{net:9s} wires {len(got['w']):3d} vias {len(got['v']):3d} open on net {got['net_aw']} board airwires {got['aw']} {'ok' if ok else 'MISMATCH ' + json.dumps(diff)}", flush=True)
        if any(diff): say(f'Stopped: {net} did not land as planned'); sys.exit(1)
        if time.time() - last > 8 or k == len(todo): last = time.time(); say(f"Drawing in Fusion: {net} done, {got['aw']} connections left")
    print(f'{len(todo)} nets in {time.time() - t0:.0f}s')
