"""Change parts already in a Fusion library, checking the whole library after every step.

Run from the repo root, with the library open. No mouse needed. Only `save` saves.

    python .claude/skills/fusion-library-part/library_edit.py --lib LIB check
    python ... --lib LIB move NEW_FOOTPRINT "DEVICE|-VERSION" ...     device versions to another footprint
    python ... --lib LIB rename-footprint OLD NEW
    python ... --lib LIB rename-version "DEVICE|-OLD|-NEW"
    python ... --lib LIB delete-footprints NAME ...                   unused ones; skips those with a 3D model
    python ... --lib LIB delete-device NAME
    python ... --lib LIB save "what changed"

Why it deletes with commands: `deleteMe()` on a device, a version or a 3D model can return True and remove
a footprint instead (seen 4 times on 2707.1.23). If a step leaves anything but the planned change, the script
stops and says what differs. Nothing is saved then: close without saving to go back.
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.join(os.getcwd(), "src"))
from bridge import FusionBridge, FusionError  # noqa: E402

LIB = '''
def _lib():
    d = _app.activeDocument
    if d.name != %r or not d.objectType.endswith('LibraryDocument'):
        raise RuntimeError('the active tab is ' + d.name)
    return _E.Library.cast(_app.activeProduct)
'''
STATE = '''
def run(_context):
    lib = _lib(); o = {}
    for s in _items(lib.deviceSets):
        x = {}
        for d in _items(s.devices):
            try: x[d.name] = [d.package.name if d.package else None, sorted(m.name for m in _items(d.packages3d))]
            except Exception: x[d.name] = ['BROKEN', []]
        o[s.name] = x
    _emit({'devices': o, 'symbols': sorted(y.name for y in _items(lib.symbols)),
           'footprints': sorted(p.name for p in _items(lib.packages)), 'modified': bool(_app.activeDocument.isModified)})
'''
VERSIONS = '''
def run(_context):
    s = _lib().deviceSets.itemByName(%r)
    if not s or s.name != %r: raise RuntimeError('no such device')
    gates = _items(s.gates); o = {}
    for d in _items(s.devices):
        o[d.name] = {'footprint': d.package.name if d.package else None,
            'pins': [[g.name, p.name, [c.name for c in _items(d.contactsOfPin(g, p.name))]]
                     for g in gates for p in _items(g.symbol.pins)] if d.package else [],
            'technologies': [[t.name, [[a.name, a.value] for a in _items(t.attributes)]] for t in _items(d.technologies)]}
    _emit(o)
'''


class Library:
    def __init__(self, name):
        self.name, self.b = name, FusionBridge(timeout=90).connect()
        self.b.run_json("def run(_context):\n    for d in _app.documents:\n        if d.name == %r and "
                        "d.objectType.endswith('LibraryDocument'): d.activate()\n    _emit(True)\n" % name)
        time.sleep(1.5)
        self.doc = self.b.document_identity()
        self.state()

    def run(self, body):
        return self.b.run_json(LIB % self.name + body)

    def state(self):
        return self.run(STATE)

    def commands(self, *cmds):
        return self.b.execute_commands(list(cmds), stop_on_error=True, expect_doc=self.doc)["results"]

    def confirmed(self, cmd):
        """Run a command that asks a question, answered yes. Returns its result; 2 and up is an error."""
        r = self.commands("SET CONFIRM YES;", cmd)[-1]
        self.commands("SET CONFIRM OFF;")
        return r

    def expect(self, want, what):
        got = self.state()
        for k in ("devices", "footprints", "symbols"):
            if got[k] != want[k]:
                a, c = want[k], got[k]
                diff = [n for n in set(a) | set(c) if a.get(n) != c.get(n)] if k == "devices" else sorted(set(a) ^ set(c))
                sys.exit("STOP after %s: %s differ: %s. Nothing is saved." % (what, k, diff))


def move(lib, new, jobs):
    for job in jobs:
        dev, ver = job.split("|")
        a, v = lib.state(), lib.run(VERSIONS % (dev, dev))
        if new not in a["footprints"] or ver not in v:
            sys.exit("no footprint %s or no version %s%s" % (new, dev, ver))
        old = v[ver]
        if len(old["technologies"]) != 1 or old["technologies"][0][0]:
            sys.exit("%s%s has several technologies: not supported" % (dev, ver))
        lib.run('''
def run(_context):
    lib = _lib(); s = lib.deviceSets.itemByName(%r); s.devices.itemByName(%r).name = %r
    n = s.devices.add(lib.packages.itemByName(%r), %r); g = {x.name: x for x in _items(s.gates)}
    for gate, pin, pads in %r: n.connect(g[gate], pin, pads)
    for k, val in %r: n.technologies.item(0).attributes.add(k, val)
    _emit(True)
''' % (dev, ver, ver + "-OLD", new, ver, old["pins"], old["technologies"][0][1]))
        got = lib.run(VERSIONS % (dev, dev))[ver]
        if got != dict(old, footprint=new):
            sys.exit("STOP: %s%s came out different, the old one is kept as %s-OLD: %s" % (dev, ver, ver, got))
        lib.commands("EDIT '%s.dev';" % dev)
        time.sleep(1)
        r = lib.confirmed("PACKAGE -%s-OLD;" % ver)      # a minus, then the name, WITHOUT quotes
        if r["status"] > 1:
            sys.exit("STOP: the old version was not deleted: %s" % r["messages"])
        a["devices"][dev][ver] = [new, lib.state()["devices"][dev][ver][1]]
        lib.expect(a, "moving %s%s" % (dev, ver))
        print("%s%s: %s -> %s, pins and attributes the same" % (dev, ver, old["footprint"], new))


def rename(lib, kind, what, new):
    a = lib.state()
    if kind == "footprint":
        if what not in a["footprints"] or new.upper() in (n.upper() for n in a["footprints"]):
            sys.exit("%s is missing or %s exists" % (what, new))
        lib.run("def run(_context):\n    _lib().packages.itemByName(%r).name = %r\n    _emit(True)\n" % (what, new))
        a["footprints"] = sorted(new if n == what else n for n in a["footprints"])
        for s in a["devices"].values():
            for v in s.values():
                v[0] = new if v[0] == what else v[0]
    else:
        dev, ver = what.split("|")
        if ver not in a["devices"].get(dev, {}) or new in a["devices"][dev]:
            sys.exit("%s%s is missing or %s%s exists" % (dev, ver, dev, new))
        lib.run("def run(_context):\n    _lib().deviceSets.itemByName(%r).devices.itemByName(%r).name = %r\n    _emit(True)\n"
                % (dev, ver, new))
        a["devices"][dev][new] = a["devices"][dev].pop(ver)
    lib.expect(a, "the rename")
    print("%s -> %s" % (what, new))


def delete_footprints(lib, names):
    a = lib.state()
    used = {v[0] for s in a["devices"].values() for v in s.values()}
    bad = [n for n in names if n not in a["footprints"] or n in used]
    if bad:
        sys.exit("missing or used by a device: %s" % bad)
    for n in names:
        r = lib.confirmed("REMOVE '%s.pac';" % n)
        if r["status"] > 1:
            print("kept %s: %s" % (n, " ".join(" ".join(r["messages"]).split())))
        else:
            a["footprints"].remove(n)
            print("deleted %s" % n)
        lib.expect(a, "deleting " + n)


def delete_device(lib, name):
    a = lib.state()
    if name not in a["devices"]:
        sys.exit("no device %s" % name)
    r = lib.confirmed("REMOVE '%s.dev';" % name)
    if r["status"] > 1:
        sys.exit("not deleted: %s" % r["messages"])
    del a["devices"][name]
    lib.expect(a, "deleting " + name)
    print("deleted %s" % name)


def save(lib, message):
    v0 = lib.doc["revision"]
    lib.run("def run(_context):\n    _lib(); _emit(bool(_app.activeDocument.save(%r)))\n" % message)
    for _ in range(30):
        time.sleep(2)
        v = lib.b.document_identity()["revision"]
        if v != v0:
            break
    print("version %s -> %s, unsaved changes: %s" % (v0, v, lib.state()["modified"]))
    return 0 if v != v0 else 1


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lib", required=True, help="the library's document name")
    ap.add_argument("action", choices=["check", "move", "rename-footprint", "rename-version", "delete-footprints",
                                       "delete-device", "save"])
    ap.add_argument("args", nargs="*")
    a = ap.parse_args()
    need = {"check": 0, "move": 2, "rename-footprint": 2, "rename-version": 1, "delete-footprints": 1, "delete-device": 1,
            "save": 1}[a.action]
    if len(a.args) < need:
        ap.error("%s needs more arguments" % a.action)
    lib = Library(a.lib)
    if a.action == "check":
        s = lib.state()
        broken = [n + v for n, x in s["devices"].items() for v, p in x.items() if p[0] == "BROKEN"]
        print("version %s, unsaved changes: %s, %d devices, %d footprints, %d symbols, broken: %s" % (
            lib.doc["revision"], s["modified"], len(s["devices"]), len(s["footprints"]), len(s["symbols"]), broken or "none"))
        return 1 if broken else 0
    if a.action == "move":
        move(lib, a.args[0], a.args[1:])
    elif a.action.startswith("rename"):
        if a.action == "rename-version":
            dev, old, new = a.args[0].split("|")
            rename(lib, "version", dev + "|" + old, new)
        else:
            rename(lib, "footprint", *a.args[:2])
    elif a.action == "delete-footprints":
        delete_footprints(lib, a.args)
    elif a.action == "delete-device":
        delete_device(lib, a.args[0])
    else:
        return save(lib, a.args[0])
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except FusionError as ex:
        sys.exit("Fusion: %s" % str(ex).strip().splitlines()[-1])
