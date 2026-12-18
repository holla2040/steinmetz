#!/usr/bin/env python3
"""Run lib_api_repro.py inside Fusion through the bridge, one test at a time.

    python scripts/insider_repro/run_repro.py --lib NAME --file-id URN reset
    python scripts/insider_repro/run_repro.py --lib NAME deviceset CONN-ZIERICK1286
    python scripts/insider_repro/run_repro.py --lib NAME device D-ZENER -SMB
    python scripts/insider_repro/run_repro.py --lib NAME package3d C-0201
    python scripts/insider_repro/run_repro.py --lib NAME rect SOT-223 0
    python scripts/insider_repro/run_repro.py --lib NAME pins 0

`reset` closes the library tab WITHOUT saving and reopens the saved version from the hub, so
every test starts from the same library. Use it only on a copy made for testing. The Fusion-side
script is the same file Autodesk can run from Utilities > Scripts and Add-Ins.
"""
import argparse
import json
import os
import re
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1] / "src"))
from bridge import FusionBridge  # noqa: E402

SCRIPT = HERE / "lib_api_repro.py"


def configured(lib, test, target):
    src = SCRIPT.read_text(encoding="utf-8")
    for key, val in (("LIB_NAME", lib), ("TEST", test), ("TARGET", target)):
        src, n = re.subn(r"^%s = .*$" % key, "%s = %r" % (key, val), src, count=1, flags=re.M)
        if n != 1:
            raise SystemExit("could not set " + key)
    return src  # the bridge calls run() itself


def reset(b, lib, file_id):
    if not file_id.startswith("urn:adsk.wipprod:dm.lineage:"):
        raise SystemExit("--file-id must be the test copy's lineage URN")
    return b.execute('''import adsk.core
def run(_context=None):
    app = adsk.core.Application.get()
    for d in list(app.documents):
        if d.name == %r and d.objectType.endswith('LibraryDocument'):
            if d.dataFile.id != %r: raise RuntimeError("the tab %r is not the test copy")
            d.close(False)
    f = app.data.findFileById(%r)
    d = app.documents.open(f, True)
    print('reopened', d.name, 'version', d.dataFile.versionNumber, 'modified', d.isModified)
''' % (lib, file_id, lib, file_id))["message"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--lib", required=True, help="the test copy's tab name; never the working library")
    ap.add_argument("--file-id", default="", help="the test copy's lineage URN (for reset)")
    ap.add_argument("--timeout", type=float, default=170)
    ap.add_argument("test")
    ap.add_argument("args", nargs=argparse.REMAINDER)
    a = ap.parse_args()
    b = FusionBridge(timeout=a.timeout).connect()
    if a.test == "reset":
        print(reset(b, a.lib, a.file_id).strip())
        return
    if a.test == "deviceset" or a.test == "package3d":
        target = a.args[0]
    elif a.test == "device":
        target = [a.args[0], a.args[1]]
    elif a.test == "rect":
        target = [a.args[0], int(a.args[1])]
    elif a.test == "pins":
        target = int(a.args[0]) if a.args else 0
    else:
        raise SystemExit("unknown test")
    t = time.time()
    print(b.execute(configured(a.lib, a.test, target))["message"].strip())
    print("bridge round trip %.1f s" % (time.time() - t))


if __name__ == "__main__":
    main()
