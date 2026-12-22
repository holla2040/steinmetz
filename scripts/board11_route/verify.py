"""Refill, DRC, and compare every live object with the plan, the baseline and the starting export."""
import json, sys, xml.etree.ElementTree as ET
from collections import Counter
from pathlib import Path
sys.path[:0] = ['src', '.']
from bridge import FusionBridge
SP = Path(sys.argv[1]); R = SP / 'route'
ident = json.loads((R / 'ident.json').read_text()); base = json.loads((R / 'baseline.json').read_text()); plan = json.loads((R / 'plan_final.json').read_text())
br = FusionBridge(timeout=180).connect(); assert br.document_identity() == ident
out = SP / 'route-done.brd'
r = br.run_json('''def run(_context):
    b = _board()
    for s in _items(b.signals):
        for p in _items(s.polyPours): p.fillVisible = False; p.fillVisible = True
    _app.executeTextCommand('Electron.run "RATSNEST;"'); adsk.doEvents()
    ok = b.runDrc() is not None
    out = dict(drc_ran=ok, checked=bool(b.checked), modified=_app.activeDocument.isModified, version=_app.activeDocument.dataFile.versionNumber, airwires=b.airWires.count)
    out['errors'] = [[e.errorType, e.state, e.description, e.layer, _mm(e.x), _mm(e.y)] for e in _items(b.errors)]
    out['elements'] = {e.name: [e.x, e.y, e.angle, bool(e.locked), bool(e.mirror), e.package.name, e.value] for e in _items(b.elements)}
    out['nets'] = {s.name: sorted(c.name for c in _items(s.contactRefs)) for s in _items(b.signals)}
    out['classes'] = {s.name: [s.netClass.name, _mm(s.netClass.width), _mm(s.netClass.clearance), _mm(s.netClass.drill)] for s in _items(b.signals) if s.netClass}
    out['pours'] = sorted([s.name, p.layer, p.isolate, p.width, p.rank, bool(p.fillVisible), [[w.startPoint.x, w.startPoint.y] for w in _items(p.wires)]] for s in _items(b.signals) for p in _items(s.polyPours))
    out['texts'] = b.texts.count
    out['w'] = [[s.name, w.layer, w.width, w.startPoint.x, w.startPoint.y, w.endPoint.x, w.endPoint.y, w.curve] for s in _items(b.signals) for w in _items(s.wires) if w.isValid]
    out['v'] = [[s.name, v.x, v.y, v.drill, v.diameter, v.startLayer, v.endLayer] for s in _items(b.signals) for v in _items(s.vias)]
    em = b.exportManager; out['exported'] = em.execute(em.createEagleBrdExportOptions(%r))
    _emit(out)
''' % str(out), ident)
(R / 'after.json').write_text(json.dumps(r))
errs = [e for e in r['errors'] if e[0] != 4]
print('DRC ran', r['drc_ran'], 'checked', r['checked'], '| airwires', r['airwires'], '| active findings', len([e for e in errs if e[1] != 2]), 'approved', len([e for e in errs if e[1] == 2]))
for e in errs[:20]: print('   ', e)
key = lambda n, l, w, x0, y0, x1, y1: (n, l, w, *sorted([(x0, y0), (x1, y1)]))
a = Counter(key(s[0], s[2], s[7], *s[3:7]) for s in plan['segs']); b = Counter(key(*w[:7]) for w in r['w'])
c = Counter((v[0], v[2], v[3], 96000, 208320, 1, 304) for v in plan['vias']); d = Counter(tuple(v) for v in r['v'])
print('wires plan/live', sum(a.values()), sum(b.values()), 'missing', len(a - b), 'extra', len(b - a), 'curved', sum(bool(w[7]) for w in r['w']), '| vias plan/live', sum(c.values()), sum(d.values()), 'missing', len(c - d), 'extra', len(d - c))
for k in ('elements', 'nets', 'classes', 'texts'): print(k, 'same as before:', r[k] == base[k])
print('planes same as before:', r['pours'] == base['pours'], [p[:6] for p in r['pours']] if r['pours'] != base['pours'] else '')
print('version', r['version'], 'modified', r['modified'])
A, B = (ET.parse(p).find('drawing/board') for p in (SP / 'route-start.brd', out))
def strip(e):
    for x in e.iter(): x.attrib.pop('uuid', None)
    return sorted(ET.tostring(x).strip() for x in e)
for sec in ('designrules', 'plain', 'classes', 'elements'):
    print('export section', sec, 'same:', strip(A.find(sec)) == strip(B.find(sec)))
IU = 320000; ln = lambda q: sum(((w[5] - w[3]) ** 2 + (w[6] - w[4]) ** 2) ** .5 / IU for w in r['w'] if q(w))
print('track length', round(ln(lambda w: True), 1), 'top', round(ln(lambda w: w[1] == 1), 1), 'bottom', round(ln(lambda w: w[1] == 304), 1), 'layers', sorted({w[1] for w in r['w']}))
print({n: round(ln(lambda w: w[0] == n), 2) for n in ('USB_DM', 'USB_DP', 'DM', 'DP', 'OSC_IN', 'OSC_OUT')})
