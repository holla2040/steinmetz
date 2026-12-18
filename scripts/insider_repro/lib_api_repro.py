"""Fusion script: reproduce Electronics library API problems on a COPY of a library.

Runs inside Fusion (Utilities > Scripts and Add-Ins > + > this file, then Run), or through
steinmetz's bridge (`scripts/insider_repro/run_repro.py`). Standard library only.

Set LIB_NAME to the open library tab, TEST to one test, and TARGET for that test. Every test:
  1. takes a snapshot of the whole library (device sets and their versions, footprints and their
     pads and rectangles, symbols, 3D models),
  2. makes ONE API call,
  3. takes the snapshot again and writes before, after, the call, its return value and what
     changed beyond what was expected, to OUT_DIR/<time>-<TEST>.json.
Nothing is saved. Close the library without saving afterwards, or after each test.

Tests:
  deviceset  DeviceSet.deleteMe()          TARGET = device set name
  device     Device.deleteMe()             TARGET = [device set name, version name]
  package3d  Package3d.deleteMe()          TARGET = 3D model name
  rect       Rectangle.deleteMe()          TARGET = [footprint name, rectangle index]
  pins       Device.contactsOfPin() over many devices, timed; TARGET = number of device sets
             (0 = all). Progress goes to OUT_DIR/<time>-pins-progress.txt after every device,
             so if Fusion stops answering the file shows where.
"""
import adsk.core
import adsk.electron
import json
import os
import time
import traceback

LIB_NAME = 'steinmetz-repro-holla'
TEST = 'deviceset'
TARGET = 'CONN-ZIERICK1286'
OUT_DIR = os.path.join(os.path.expanduser('~'), 'fusion_lib_repro')


def _items(c):
    return [c.item(i) for i in range(c.count)]


def _lib(app):
    d = app.activeDocument
    if d.name != LIB_NAME or not d.objectType.endswith('LibraryDocument'):
        raise RuntimeError('make the library %r the active tab (active: %r)' % (LIB_NAME, d.name))
    return adsk.electron.Library.cast(app.activeProduct)


def snapshot(lib):
    ds = {}
    for s in _items(lib.deviceSets):
        v = {}
        for d in _items(s.devices):
            try:
                v[d.name] = [d.package.name if d.package else None, sorted(m.name for m in _items(d.packages3d))]
            except Exception as e:
                v[d.name] = ['ERROR ' + str(e)[:80], []]
        ds[s.name] = v
    fp = {}
    for p in _items(lib.packages):
        fp[p.name] = {
            'smds': sorted([s.name, s.x, s.y, s.dx, s.dy] for s in _items(p.smds)),
            'pads': sorted([s.name, s.x, s.y] for s in _items(p.pads)),
            'rects': sorted([int(getattr(r.layer, 'number', r.layer)), r.x1, r.y1, r.x2, r.y2] for r in _items(p.rectangles)),
            'wires': len(_items(p.wires)), 'texts': len(_items(p.texts))}
    return {'devicesets': ds, 'footprints': fp,
            'symbols': sorted(y.name for y in _items(lib.symbols)),
            'models3d': sorted(m.name for m in _items(lib.packages3d))}


def diff(a, b):
    out = {}
    for k in ('devicesets', 'footprints'):
        ka, kb = a[k], b[k]
        gone = sorted(set(ka) - set(kb)); new = sorted(set(kb) - set(ka))
        changed = sorted(n for n in set(ka) & set(kb) if ka[n] != kb[n])
        out[k] = {'removed': gone, 'added': new,
                  'changed': {n: {'before': ka[n], 'after': kb[n]} for n in changed}}
    for k in ('symbols', 'models3d'):
        out[k] = {'removed': sorted(set(a[k]) - set(b[k])), 'added': sorted(set(b[k]) - set(a[k]))}
    return out


def expected(before, test, target):
    """What the call should change, in the same shape as diff()."""
    e = {'devicesets': {'removed': [], 'added': [], 'changed': {}},
         'footprints': {'removed': [], 'added': [], 'changed': {}},
         'symbols': {'removed': [], 'added': []}, 'models3d': {'removed': [], 'added': []}}
    if test == 'deviceset':
        e['devicesets']['removed'] = [target]
    elif test == 'device':
        s, v = target
        after = dict(before['devicesets'][s]); after.pop(v)
        e['devicesets']['changed'] = {s: {'before': before['devicesets'][s], 'after': after}}
    elif test == 'package3d':
        e['models3d']['removed'] = [target]
        for s, vs in before['devicesets'].items():
            if any(target in m for _, m in vs.values()):
                after = {n: [p, [x for x in m if x != target]] for n, (p, m) in vs.items()}
                e['devicesets']['changed'][s] = {'before': vs, 'after': after}
    elif test == 'rect':
        p, i = target
        fb = before['footprints'][p]
        rects = list(fb['rects']); rects.remove(RECT_BEFORE[0])
        e['footprints']['changed'] = {p: {'before': fb, 'after': dict(fb, rects=rects)}}
    return e


RECT_BEFORE = []


def run(context):
    app = adsk.core.Application.get()
    os.makedirs(OUT_DIR, exist_ok=True)
    stamp = time.strftime('%Y%m%d-%H%M%S')
    lib = _lib(app)
    log = {'test': TEST, 'target': TARGET, 'library': LIB_NAME, 'fusion': app.version,
           'document': app.activeDocument.dataFile.id if app.activeDocument.dataFile else None,
           'document_version': app.activeDocument.dataFile.versionNumber if app.activeDocument.dataFile else None,
           'modified_before': app.activeDocument.isModified}
    path = os.path.join(OUT_DIR, '%s-%s.json' % (stamp, TEST))
    try:
        if TEST == 'pins':
            prog = os.path.join(OUT_DIR, '%s-pins-progress.txt' % stamp)
            sets = _items(lib.deviceSets)
            if TARGET:
                sets = sets[:int(TARGET)]
            t0 = time.time(); n_dev = n_pin = 0
            with open(prog, 'w') as f:
                for s in sets:
                    gates = _items(s.gates)
                    for d in _items(s.devices):
                        if not d.package:
                            continue
                        t = time.time()
                        k = 0
                        for g in gates:
                            for p in _items(g.symbol.pins):
                                _items(d.contactsOfPin(g, p.name)); k += 1
                        n_dev += 1; n_pin += k
                        f.write('%.2f s  %s%s  %d pins in %.2f s\n' % (time.time() - t0, s.name, d.name, k, time.time() - t))
                        f.flush()
            log.update({'devices': n_dev, 'pins': n_pin, 'seconds': round(time.time() - t0, 2), 'progress_file': prog})
        else:
            before = snapshot(lib)
            if TEST == 'deviceset':
                obj = lib.deviceSets.itemByName(TARGET)
                call = 'lib.deviceSets.itemByName(%r).deleteMe()' % TARGET
                ident = obj.name
            elif TEST == 'device':
                obj = lib.deviceSets.itemByName(TARGET[0]).devices.itemByName(TARGET[1])
                call = 'lib.deviceSets.itemByName(%r).devices.itemByName(%r).deleteMe()' % tuple(TARGET)
                ident = [obj.parentDeviceSet.name, obj.name, obj.package.name if obj.package else None]
            elif TEST == 'package3d':
                ms = [m for m in _items(lib.packages3d) if m.name == TARGET]
                if len(ms) != 1:
                    raise RuntimeError('%d 3D models named %r' % (len(ms), TARGET))
                obj = ms[0]
                call = '[m for m in lib.packages3d if m.name == %r][0].deleteMe()' % TARGET
                ident = obj.name
            elif TEST == 'rect':
                obj = lib.packages.itemByName(TARGET[0]).rectangles.item(int(TARGET[1]))
                RECT_BEFORE[:] = [[int(getattr(obj.layer, 'number', obj.layer)), obj.x1, obj.y1, obj.x2, obj.y2]]
                call = 'lib.packages.itemByName(%r).rectangles.item(%d).deleteMe()' % (TARGET[0], int(TARGET[1]))
                ident = RECT_BEFORE[0]
            else:
                raise RuntimeError('unknown TEST ' + TEST)
            log['object'] = ident
            log['call'] = call
            result = obj.deleteMe()
            log['returned'] = repr(result)
            after = snapshot(_lib(app))
            got = diff(before, after)
            want = expected(before, TEST, TARGET)
            log['expected_change'] = want
            log['actual_change'] = got
            log['as_expected'] = (got == want)
            log['before'] = before
    except Exception:
        log['error'] = traceback.format_exc()
    log['modified_after'] = app.activeDocument.isModified
    with open(path, 'w') as f:
        json.dump(log, f, indent=1)
    summary = {k: log.get(k) for k in ('test', 'target', 'call', 'returned', 'as_expected', 'devices', 'pins', 'seconds', 'error')}
    if 'actual_change' in log and not log['as_expected']:
        summary['actual_change'] = log['actual_change']
    print(json.dumps(summary, indent=1))
    print('log: ' + path)
