"""Remove one net that draw.py drew, and nothing else."""
import json, sys
sys.path[:0] = ['src', '.']
from bridge import FusionBridge
SP, net = sys.argv[1], sys.argv[2]
ident = json.load(open(SP + '/route/ident.json')); br = FusionBridge(timeout=120).connect()
print(br.run_json('''def run(_context):
    b = _board(); n = %r
    tot = lambda: {s.name: (sum(w.length for w in _items(s.wires) if w.isValid), s.vias.count) for s in _items(b.signals)}
    before = tot(); r = _commands(b, ['RIPUP ' + n + ';']); after = tot()
    for s in _items(b.signals):
        for p in _items(s.polyPours):
            if not p.fillVisible: p.fillVisible = True
    _emit(dict(command=r, changed=[k for k in before if before[k] != after[k]], left=after[n], airwires=b.airWires.count))
''' % net, ident))
