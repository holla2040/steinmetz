"""Read-only: identity and baseline of the open unrouted board, compared with the export."""
import json, sys
from pathlib import Path
sys.path[:0] = ['src', '.']
from bridge import FusionBridge
import geom
SP = Path(sys.argv[1]); (SP / 'route').mkdir(exist_ok=True)
br = FusionBridge(timeout=120).connect()
ident = br.document_identity(); print(ident['name'], 'revision', ident['revision'], ident['type'])
assert ident['name'] == 'Atlas-48 Board 11 Seed 2040'
r = br.run_json('''def run(_context):
    b = _board()
    out = dict(modified=_app.activeDocument.isModified, airwires=b.airWires.count, vias=b.vias.count)
    out['elements'] = {e.name: [e.x, e.y, e.angle, bool(e.locked), bool(e.mirror), e.package.name, e.value] for e in _items(b.elements)}
    out['aw'] = [[a.signal.name, a.startPoint.x, a.startPoint.y, a.endPoint.x, a.endPoint.y, a.startContact.name if a.startContact else None, a.endContact.name if a.endContact else None] for a in _items(b.airWires)]
    out['nets'] = {s.name: sorted(c.name for c in _items(s.contactRefs)) for s in _items(b.signals)}
    out['classes'] = {s.name: [s.netClass.name, _mm(s.netClass.width), _mm(s.netClass.clearance), _mm(s.netClass.drill)] for s in _items(b.signals) if s.netClass}
    out['pours'] = sorted([s.name, p.layer, p.isolate, p.width, p.rank, bool(p.fillVisible), [[w.startPoint.x, w.startPoint.y] for w in _items(p.wires)]] for s in _items(b.signals) for p in _items(s.polyPours))
    out['texts'] = b.texts.count
    out['errors'] = [[e.errorType, e.state, e.description, e.layer, _mm(e.x), _mm(e.y)] for e in _items(b.errors) if e.errorType != 4]
    out['tracks'] = sum(1 for s in _items(b.signals) for w in _items(s.wires) if w.isValid)
    _emit(out)
''', ident)
(SP / 'route/ident.json').write_text(json.dumps(ident)); (SP / 'route/baseline.json').write_text(json.dumps(r))
print('modified', r['modified'], 'mode', br.violation_mode(), 'parts', len(r['elements']), 'nets', len(r['nets']), 'contacts', sum(map(len, r['nets'].values())), 'airwires', r['airwires'], 'tracks', r['tracks'], 'vias', r['vias'], 'errors', r['errors'])
pads, classes, _ = geom.load(SP / 'route-start.brd')
pos = {p['ref'] + '.' + p['pad']: (p['x'], p['y'], p['net']) for p in pads}
print('net mismatches export vs live:', [(n, c) for n, cs in r['nets'].items() for c in cs if pos.get(c, (0, 0, None))[2] != n][:5], '| pads', len(pos))
d = [max(abs(pos[c][0] - x), abs(pos[c][1] - y)) for a in r['aw'] for c, x, y in ((a[5], a[1], a[2]), (a[6], a[3], a[4])) if c]
print('airwire ends checked', len(d), 'largest center difference:', max(d))
print('off the 0.05 grid:', sorted({p['ref'] for p in pads if p['x'] % 16000 or p['y'] % 16000}))
