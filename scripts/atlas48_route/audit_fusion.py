"""Audit the active, saved Atlas-48 integrated PCB via the Fusion MCP bridge."""

import json
import textwrap

import drc
from bridge import FusionBridge
from scripts.atlas48_route import four as f

a = f.a

CHECK = """b=_board()
doc=_app.activeDocument
assert doc.name=='Atlas-48' and doc.dataFile.parentProject.name=='Atlas-48'
s=next(p for p in _items(doc.products) if _E.Schematic.cast(p))
v,pos,board_nets=INPUT
sh=s.sheets.item(0)
bad=[]
attributes=0
for r,(nets,attrs) in v.items():
    i=sh.instances.itemByName(r)
    for pin,n in nets:
        p=i.pins.itemByName(pin)
        if p.net.name!=n:bad.append([r,pin,n,p.net.name])
    actual={x.name:x.value for x in _items(i.part.attributes)}
    attributes+=len(attrs)
    if not all(actual.get(k)==val for k,val in attrs.items()):bad.append([r,actual])
for e in _items(b.elements):
    x,y=pos[e.name]
    if (_mm(e.x),_mm(e.y))!=(x,108-y):bad.append(e.name)
for s in _items(b.signals):
    actual={r.name for r in _items(s.contactRefs)}
    if actual!=set(board_nets[s.name]):bad.append(s.name)

_emit(dict(project=doc.dataFile.parentProject.name,design=doc.dataFile.name,version=doc.dataFile.versionNumber,format=doc.dataFile.fileExtension,modified=doc.isModified,parts=sh.instances.count,schematic_nets=sh.nets.count,pin_refs=sum(n.pinRefs.count for n in _items(sh.nets)),attributes_checked=attributes,board_components=b.elements.count,locked=sum(e.locked for e in _items(b.elements)),signals=b.signals.count,tracks_mm=round(sum(_mm(w.length) for sig in _items(b.signals) for w in _items(sig.wires)),3),vias=b.vias.count,signal_layers=sorted(set(w.layer for sig in _items(b.signals) for w in _items(sig.wires))),planes=sorted((sig.name,p.layer) for sig in _items(b.signals) for p in _items(sig.polyPours)),airwires=b.airWires.count,mismatches=bad))"""


def main():
    design = (
        {r: (list(zip(a.MODELS[p[0]], p[4])), p[-1]) for r, p in a.PARTS.items()},
        *(f.placement(23), {n: [r + "." + str(i) for r, i in pins] for n, pins in a.NETS.items()}),
    )
    bridge = FusionBridge(timeout=90).connect()
    code = "def run(_context):\n" + textwrap.indent(CHECK.replace("INPUT", repr(design)), "    ")
    result = bridge.run_json(code)
    check = drc.check(bridge)
    result["checked"] = check["checked"]
    result["active_drc"] = check["active"]
    print(json.dumps(result, indent=2))
    expected = {
        "parts": 85,
        "schematic_nets": 69,
        "pin_refs": 277,
        "board_components": 85,
        "locked": 17,
        "signals": 69,
        "signal_layers": [1, 304],
        "planes": [["GND", 2], ["V12", 303], ["V3V3", 303]],
        "airwires": 0,
        "mismatches": [],
        "checked": True,
        "active_drc": [],
    }
    if any(result[k] != val for k, val in expected.items()) or not result["vias"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
