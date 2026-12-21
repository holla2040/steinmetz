"""View a seeded anneal of the Feather 32u4 rev B fixture. No Fusion writes."""
from __future__ import annotations

import argparse
import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit, parse_qs
import xml.etree.ElementTree as ET

if __package__:
    from .compare_placement import Placer, feather
else:
    from compare_placement import Placer, feather
import anneal
from board import ContactBox

LOCKS = {'X3', 'X1', 'SW1', 'JP1', 'JP3', 'U$31', 'U$32', 'U$34', 'U$35'}
PAIRS = ['C7=U2', 'C9=IC1', 'C8=IC1', 'C14=IC1', 'Y1=IC1', 'C6=X3', 'C3=U3']
STEPS = 40000


def design(source):
    tree = ET.parse(source)
    board = tree.find('./drawing/board')
    if board.findall('signals/signal/wire') or board.findall('signals/signal/via'):
        raise ValueError('Use an unrouted Feather rev B copy')
    b, _, _ = feather(source)
    refs = b.by_name()
    if (len(refs) != 30 or not LOCKS.issubset(refs) or b.outline != (0, 0, 50.8, 22.86)
            or any(e.mirror for e in b.elements.values())):
        raise ValueError('Expected the Feather 32u4 Basic rev B fixture')
    locks = LOCKS | {e.get('name') for e in board.findall('elements/element')
                     if e.get('locked') == 'yes'}
    for name, r in [('U$31', 2.06), ('U$32', 2.06), ('U$34', 1.04), ('U$35', 1.04)]:
        b.exclude_boxes[refs[name].object_id] = [ContactBox(-r, -r, r, r)]
    holes = [(float(h.get('x')), float(h.get('y'))) for h in board.findall('plain/hole')]
    keep = [(x-2.07, y-2.07, x+2.07, y+2.07) for x, y in holes]
    restrict = [tuple(float(r.get(k)) for k in ('x1', 'y1', 'x2', 'y2'))
                for r in board.findall("plain/rectangle[@layer='41']")]
    keep.extend(restrict)
    p = Placer(b, [], .21, .60, only=['*'], grid_step=.05, poured={'GND'},
               include_nets=['+3V3', 'VBAT'], locked=locks)
    parts = []
    ids = list(b.elements)
    for i, e in b.elements.items():
        parts.append(dict(name=e.name, package=p._fp_name(i), locked=i in p.anchors,
                          bbox=b.placement_bbox(i), angle=e.angle, x=e.x, y=e.y,
                          pads=[[a.x1, a.y1, a.x2, a.y2] for a in b.contact_boxes[i]]))
    nets = []
    for sid, pins in p.net_pads.items():
        if sid not in p.ignore and len(pins) > 1:
            nets.append([[ids.index(q.element_id), round(q.x-p.orig[q.element_id][0], 6),
                          round(q.y-p.orig[q.element_id][1], 6)] for q in pins])
    return p, keep, dict(parts=parts, holes=holes, restrict=restrict, nets=nets,
                         steps=STEPS, original=p.airwire(p.orig))


def solve(p, keep, seed, publish, *, offboard=True):
    def capture(frame):
        positions = [[*frame.centers[i], frame.rotations.get(i, 0)] for i in p.orig]
        publish(dict(step=frame.step, temp=round(frame.temperature, 5),
                     wire=round(frame.wire, 3), near=round(frame.proximity, 3),
                     overlap=round(frame.overlap, 5), phase=frame.phase,
                     accepted=frame.accepted, poses=positions))
    return anneal.anneal(p, targets=anneal.pairs(p, PAIRS), steps=STEPS,
                         seed=seed, observe=capture, keepouts=keep, offboard=offboard)


def export_board(source, path, p, centers, rotation):
    tree = ET.parse(source)
    root = tree.find('./drawing/board')
    for element in root.findall('elements/element'):
        if element.get('name') in LOCKS:
            element.set('locked', 'yes')
    for i in p.movable:
        part = p.b.elements[i]
        e = root.find(f"elements/element[@name='{part.name}']")
        x, y = centers[i]
        e.attrib.update(x=str(x), y=str(y), rot=f'R{(part.angle+rotation[i])%360:g}')
    tree.write(path, encoding='utf-8', xml_declaration=True)


def serve(page, port, stream, *, host='127.0.0.1'):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            route = urlsplit(self.path)
            if route.path == '/':
                self.send_response(200)
                self.send_header('Content-Type', 'text/html; charset=utf-8')
                self.send_header('Content-Length', str(len(page)))
                self.end_headers()
                self.wfile.write(page)
                return
            if route.path != '/run':
                self.send_error(404)
                return
            try:
                seed = int(parse_qs(route.query)['seed'][0])
                if not 0 <= seed <= 999999:
                    raise ValueError()
            except (ValueError, KeyError):
                self.send_error(400)
                return
            self.send_response(200)
            self.send_header('Content-Type', 'application/x-ndjson')
            self.send_header('Cache-Control', 'no-store')
            self.end_headers()

            def send(obj):
                self.wfile.write((json.dumps(obj, separators=(',', ':'))+'\n').encode())
                self.wfile.flush()

            try:
                stream(parse_qs(route.query).get('board', [''])[0], seed, send)
            except ValueError as exc:
                send({'error': str(exc)})
            except (ConnectionError, OSError):
                pass

    with ThreadingHTTPServer((host, port), Handler) as server:
        print(f'http://{host}:{server.server_port}/', flush=True)
        server.serve_forever()


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('source', type=Path)
    ap.add_argument('--output', type=Path, default=Path('output/feather-offboard'))
    ap.add_argument('--from-original', action='store_true', help='start from initial component positions')
    ap.add_argument('--seed', type=int, default=123)
    ap.add_argument('--serve', action='store_true')
    ap.add_argument('--port', type=int, default=0)
    args = ap.parse_args()
    if not 0 <= args.seed <= 999999:
        ap.error('Use a seed between 0 and 999999')
    p, keep, info = design(args.source)
    args.output.mkdir(exist_ok=True, parents=True)
    frames = []
    centers, rot = solve(p, keep, args.seed, frames.append, offboard=not args.from_original)
    file = args.output/f'feather-{args.seed}.brd'
    if file.resolve() == args.source.resolve():
        ap.error('Output would replace the input')
    export_board(args.source, file, p, centers, rot)
    print(file, 'input', round(info['original'], 3), 'final', frames[-1]['wire'],
          'accepted', frames[-1]['accepted'], 'changed',
          sum(centers[i] != p.orig[i] or bool(rot[i]) for i in p.movable))
    packed = json.dumps(dict(**info, seed=args.seed, frames=frames),
                        separators=(',', ':')).replace('<', '\\u003c')
    (args.output/f'feather-{args.seed}.json').write_text(packed, encoding='utf-8')
    template = Path(__file__).with_name('anneal_view.html').read_text(encoding='utf-8')
    page = template.replace('/*PLACEMENT_DATA*/', packed).encode()
    (args.output/'index.html').write_bytes(page)
    if args.serve:
        serve(page, args.port, lambda _, seed, send: solve(p, keep, seed, send, offboard=not args.from_original))


if __name__ == '__main__':
    main()
