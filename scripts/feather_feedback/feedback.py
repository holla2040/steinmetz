"""Replay the Feather placement and routing experiment on local scratch copies.

Use --fusion to refill, measure, and compare the new board with the unrouted
input. This branch of the experiment never calls AUTO or saves a cloud file.
"""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET

from feather import apply_paths, obstacles, snapped_paths


# Recorded feedback decisions. The first profile routes C7 farther from U2.
MOVES = {
    'Y1': (31, 10.7, 270), 'C9': (24.6, 18.2, 0), 'C7': (20.35, 17.65, 0),
    'R4': (17.8, 5.1, 0), 'R5': (17.8, 3.5, 0), 'R8': (14.2, 4.05, 270),
    'R2': (9, 8.9, 0), 'R9': (13.4, 15.6, 90), 'R3': (35, 18, 180), 'R6': (38, 18, 270),
}
ALTERNATE = dict(MOVES, C7=(18.95, 16.3, 90), R4=(17.7, 5.3, 0), R5=(17.7, 3.6, 0),
                 R2=(10.96, 9.58, 0), R9=(14.3, 15.9, 90))


def place(tree, moves):
    board = tree.find('./drawing/board')
    parts = {e.get('name'): e for e in board.findall('./elements/element')}
    if (len(parts) != 34 or parts['IC1'].get('package') != 'TQFN44_7MM'
            or parts['Y1'].get('package') != 'RESONATOR-SMD'
            or board.find('signals/signal/wire') is not None
            or board.find('signals/signal/via') is not None):
        raise ValueError('Expected an unrouted Feather rev B board')
    for name, (x, y, angle) in moves.items():
        if parts[name].get('locked') == 'yes':
            raise ValueError(f'{name} is locked')
        parts[name].attrib.update(x=str(x), y=str(y), rot=f'R{angle}')
    return board


def repair_c7(tree):
    """Replay the local clearance fix from trial 32 only on its exact trace pattern."""
    board = tree.find('./drawing/board')
    cap = board.find("elements/element[@name='C7']")
    if (cap.get('x'), cap.get('y'), cap.get('rot')) != ('20.35', '17.65', 'R0'):
        raise ValueError("Unexpected C7 placement")
    # Paths are listed from the fixed trace end to the edit, in millimetres.
    changes = [
        ('+3V3', [(19.482, 16.116), (19.482, 17.646), (19.486, 17.65), (19.5, 17.65)],
         [(19.482, 16.116), (19.482, 17.5), (19.425, 17.5)]),
        ('GND', [(21.216, 17.646), (21.212, 17.65), (21.2, 17.65)],
         [(21.216, 17.5), (21.125, 17.5)]),
        ('GND', [(21.216, 17.646), (21.216, 17.238)],
         [(21.216, 17.646), (21.216, 17.5), (21.216, 17.238)]),
        ('+3V3', [(22.338, 16.83), (21.42, 16.83), (20.502, 15.912)],
         [(22.338, 16.83), (21.937, 16.83), (21.767, 16.66), (21.25, 16.66), (20.502, 15.912)]),
    ]
    edits = []
    for name, old, new in changes:
        signal = board.find(f"signals/signal[@name='{name}']")
        wires = {tuple(float(w.get(k)) for k in ('x1', 'y1', 'x2', 'y2')): w
                 for w in signal.findall("wire[@layer='1']")}
        try:
            remove = [wires[a+b] for a, b in zip(old, old[1:])]
        except KeyError as exc:
            raise ValueError("Different route near C7. Use --alternate or --raw.") from exc
        edits.append((signal, remove, new))
    cap.attrib.update(x='20.275', y='17.5')
    for signal, remove, new in edits:
        for wire in remove:
            signal.remove(wire)
        for (x, y), (u, v) in zip(new, new[1:]):
            ET.SubElement(signal, 'wire', x1=str(x), y1=str(y), x2=str(u), y2=str(v),
                          width='0.2032', layer='1')


def plan(source, dest, solver, alternate=False, raw=False):
    tree = ET.parse(source)
    board = place(tree, ALTERNATE if alternate else MOVES)
    limits = ['300', '761', '185'] if alternate else ['260', '2040', '260']
    pads = ''.join(' '.join(map(str, pad))+'\n' for pad in obstacles(board))
    with dest.with_suffix('.log').open('x') as log:
        result = subprocess.run(solver + limits, input=pads, text=True, check=True,
                                stdout=subprocess.PIPE, stderr=log)
    apply_paths(tree, snapped_paths(tree, result.stdout.splitlines()))
    if not raw and not alternate:
        repair_c7(tree)
    with dest.open('xb') as f:
        tree.write(f, encoding='utf-8', xml_declaration=True)

def measure(bridge, path):
    """Open just one scratch copy. Refuse to close anything else."""
    import boardapi
    import drc
    ident = bridge.run_json("""def run(_context):
    if _app.documents.count:
        raise RuntimeError('Start with Fusion Home and no open documents')
    im = _app.importManager
    doc = im.importToNewDocument(im.createElectronicsImportOptions(%r))
    if doc and not doc.isSaved and _app.documents.count == 1:
        _emit(_identity())
""" % str(path.resolve()))
    if ident['file'] or not ident['creation']:
        raise RuntimeError('Expected an unsaved scratch document')
    result = bridge.execute_commands(['RATSNEST;'], expect_doc=ident)
    if not result['success']:
        raise RuntimeError(result['results'])
    check = drc.check(bridge, expect_doc=ident)
    live = boardapi.read_live(bridge, ident)
    copper = bridge.run_json("""def run(_context):
    _emit(_mm(sum(w.length for s in _items(_board().signals)
                  for w in _items(s.wires) if w.isValid and w.layer in (1,16))))
""", ident)
    xml = ET.parse(path)
    signals = xml.findall('./drawing/board/signals/signal')
    for e in xml.findall('./drawing/board/elements/element'):
        part = live['elements'][e.get('name')]
        rot = e.get('rot', 'R0')
        if (any(abs(part[k]-float(e.get(k))) > .001 for k in ('x', 'y'))
                or abs(part['angle']-float(rot.split('R')[-1])) > .001
                or part['mirror'] != ('M' in rot)):
            raise ValueError('Import changed placement')
    expected = {s.get('name'): len(s.findall('contactref')) for s in signals}
    if expected != {n: v['contacts'] for n, v in live['signals'].items()}:
        raise ValueError('Import changed net contact counts')
    length = sum(math.hypot(float(w.get('x1'))-float(w.get('x2')),
                            float(w.get('y1'))-float(w.get('y2')))
                 for s in signals for w in s.findall('wire') if w.get('layer') in {'1', '16'})
    vias = sum(v['vias'] for v in live['signals'].values())
    if abs(length-copper) > .01 or vias != sum(len(s.findall('via')) for s in signals):
        raise ValueError('Live copper differs from the planned board')
    if not check['checked'] or check['airwires'] != len(live['airwires']):
        raise ValueError('Could not verify connectivity')
    if not bridge.run_json("""def run(_context):
    doc = _app.activeDocument
    if doc.isSaved or _app.documents.count != 1:
        raise RuntimeError('Unexpected document')
    _emit(doc.close(False))
""", ident):
        raise RuntimeError('Could not close scratch document')
    return dict(trace_mm=copper, vias=vias, airwires=len(live['airwires']),
                open_nets=dict(Counter(a['signal'] for a in live['airwires'])),
                active=check['active'])


def verify(source, dest):
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src'))
    from bridge import FusionBridge
    import drc
    bridge = FusionBridge().connect()
    bridge.timeout = 300
    before = measure(bridge, source)
    after = measure(bridge, dest)
    new = drc.new_errors(before['active'], after['active'])
    with dest.with_suffix('.json').open('x') as f:
        json.dump(dict(before=before, after=after, new=new), f, indent=2)
    print(f"{after['airwires']} airwires, {len(new)} new DRC, "
          f"{after['trace_mm']:.2f} mm, {after['vias']} vias")
    if new or after['airwires']:
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('escape', type=Path)
    parser.add_argument('output', type=Path)
    parser.add_argument('--solver', required=True, help='Path to compiled maze executable')
    parser.add_argument('--wsl', action='store_true', help='Run the solver in WSL from Windows')
    parser.add_argument('--alternate', action='store_true', help='Replay the 62-via candidate')
    parser.add_argument('--raw', action='store_true', help='Skip the local C7 repair')
    parser.add_argument('--fusion', action='store_true', help='Check both copies in Fusion')
    args = parser.parse_args()
    if args.output.suffix.lower() != '.brd' or args.output.exists():
        parser.error('Choose a new .brd output file')
    solver = (['wsl.exe', '--exec'] if args.wsl else []) + [args.solver]
    plan(args.escape, args.output, solver, args.alternate, args.raw)
    if args.fusion:
        verify(args.escape, args.output)


if __name__ == '__main__':
    main()
