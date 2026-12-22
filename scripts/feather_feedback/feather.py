"""Prepare the Feather rev B benchmark for a two-layer maze search."""
import math
import xml.etree.ElementTree as ET


def obstacles(board):
    nets = {s.get('name'): s for s in board.findall('signals/signal') if len(s.findall('contactref')) > 1}
    owners = {(c.get('element'), c.get('pad')): n for n, s in nets.items() for c in s.findall('contactref')}
    packages = {(lib.get('name'), pkg.get('name')): pkg for lib in board.findall('libraries/library')
                for pkg in lib.findall('packages/package')}
    for el in board.findall('elements/element'):
        x0, y0 = float(el.get('x')), float(el.get('y'))
        pkg = packages[el.get('library'), el.get('package')]
        angle = int(el.get('rot', 'R0').split('R')[1])
        c, s = round(math.cos(math.radians(angle))), round(math.sin(math.radians(angle)))
        if el.get('package') == 'FIDUCIAL_1MM':
            yield '-', 1, x0, y0, 0, 0, 1
        for pad in pkg:
            if pad.tag not in ('pad', 'smd', 'hole'):
                continue
            if 'M' in el.get('rot', '') or angle % 90:
                raise ValueError("Only unmirrored right-angle pad footprints are supported")
            u, v = float(pad.get('x')), float(pad.get('y'))
            x, y = x0 + c*u - s*v, y0 + s*u + c*v
            net = owners.get((el.get('name'), pad.get('name')), '-')
            if el.get('name') == 'L' and net == 'GND':
                net = '-'  # check connection to the top pour in Fusion
            rot = (angle + int(pad.get('rot', 'R0')[1:])) % 360
            if pad.tag == 'smd':
                a, b = float(pad.get('dx'))/2, float(pad.get('dy'))/2
                if rot % 180:
                    a, b = b, a
                yield net, 1, x, y, a, b, 0
            elif pad.tag == 'hole':
                yield '-', 3, x, y, 0, 0, float(pad.get('drill'))/2 + .051
            else:
                r = float(pad.get('diameter'))/2
                if el.get('package') == 'MOUNTINGHOLE_2.5_PLATED':
                    r = 2.016
                if pad.get('shape') == 'offset':
                    x += r * round(math.cos(math.radians(rot)))
                    y += r * round(math.sin(math.radians(rot)))
                    yield net, 3, x, y, r if rot % 180 == 0 else 0, r if rot % 180 else 0, r
                    yield '-', 3, x, y + (1.05 if y > 10 else -1.05), 0, 0, .73
                elif pad.get('shape') == 'square':
                    yield '-', 3, x, y, r, r, 0  # slotted mounts connect through the GND pours
                else:
                    yield net, 3, x, y, 0, 0, r
    for hole in board.findall('plain/hole'):
        yield '-', 3, float(hole.get('x')), float(hole.get('y')), 0, 0, float(hole.get('drill'))/2 + .051
    for rect in board.findall('plain/rectangle'):
        if rect.get('layer') == '41':
            x, y, u, v = (float(rect.get(k)) for k in ('x1', 'y1', 'x2', 'y2'))
            yield '-', 1, (x+u)/2, (y+v)/2, abs(x-u)/2, abs(y-v)/2, -.19


def apply_paths(tree, lines):
    """Convert grid paths to EAGLE signal wires and plated through vias."""
    signals = {s.get('name'): s for s in tree.findall('./drawing/board/signals/signal')}
    if any(s.find('wire') is not None or s.find('via') is not None for s in signals.values()):
        raise ValueError("Expected an unrouted board")
    for line in lines:
        name, *coords = line.split()
        if len(coords) % 3 or not coords:
            raise ValueError(line)
        points = list(zip(coords[::3], coords[1::3], coords[2::3]))
        for (x1, y1, layer), (x2, y2, dest) in zip(points, points[1:]):
            if layer != dest:
                if (x1, y1) != (x2, y2) or {layer, dest} != {'1', '16'}:
                    raise ValueError(line)
                ET.SubElement(signals[name], 'via', x=x1, y=y1, extent='1-16',
                              drill='0.3937', diameter='0.8001')
            else:
                ET.SubElement(signals[name], 'wire', x1=x1, y1=y1, x2=x2, y2=y2,
                              width='0.2032', layer=layer)
    return tree


def snapped_paths(tree, lines):
    """Split T junctions and link raster endpoints to exact pin coordinates."""
    board = tree.find('./drawing/board')
    terminals = {}
    pitch = 0.102
    for name, mask, x, y, a, b, r in obstacles(board):
        if name == '-':
            continue
        pos = (round(x/pitch), round(y/pitch))
        # USB support pads are elongated away from the drill.
        if mask == 3 and b and not a and r:
            y += r if y < 10 else -r
        for bit, layer in ((1, 1), (2, 16)):
            if mask & bit:
                terminals[(name, *pos, layer)] = (x, y)
    grid = {}
    for line in lines:
        name, *coords = line.split()
        pts = [(round(float(x)/pitch), round(float(y)/pitch), int(l))
               for x, y, l in zip(coords[::3], coords[1::3], coords[2::3])]
        grid.setdefault(name, []).append(pts)

    def fmt(v):
        return f'{v:.8f}'.rstrip('0').rstrip('.')

    for name, paths in grid.items():
        nodes = {v for path in paths for v in path}
        def edge(x, y, layer, u, v, dest):
            return f'{name} {fmt(x)} {fmt(y)} {layer} {fmt(u)} {fmt(v)} {dest}'
        for path in paths:
            for (x, y, z), (u, v, w) in zip(path, path[1:]):
                count = max(abs(u-x), abs(v-y))
                if not count:
                    yield edge(x*pitch, y*pitch, z, u*pitch, v*pitch, w)
                    continue
                dx, dy = (u-x)//count, (v-y)//count
                i, j = x, y
                for t in range(1, count+1):
                    a, b = x+t*dx, y+t*dy
                    if (a, b, z) in nodes:
                        yield edge(i*pitch, j*pitch, z, a*pitch, b*pitch, w)
                        i, j = a, b
        for i, j, z in sorted(nodes):
            pin = terminals.get((name, i, j, z))
            if pin:
                x, y = i*pitch, j*pitch
                u, v = pin
                d = min(abs(u-x), abs(v-y))
                a, b = x+math.copysign(d, u-x), y+math.copysign(d, v-y)
                if d > .000001:
                    yield edge(x, y, z, a, b, z)
                if math.hypot(a-u, b-v) > .000001:
                    yield edge(a, b, z, u, v, z)
