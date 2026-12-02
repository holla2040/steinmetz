"""Manufacturing and PDF exports of the active board (never saves).

    steinmetz export status                        # saved? which outputs are possible
    steinmetz export pdf --out C:\\out              # board + schematic PDF
    steinmetz export cam --out C:\\out --cam-job C:\\jobs\\house_2_layer.cam
    steinmetz export cam --out C:\\out --cam-job ... --allow-stale

Uses ``Board.exportManager`` (measured on Fusion Insider 2707.1.23).

**CAM output comes from the saved file, not from what is on screen.**
``executeCamExport`` runs the job on the board as stored; unsaved changes are
missing from the Gerbers and Fusion gives no warning. Steinmetz never saves a
design, and whether an export tool should save is an open decision, so:

* if the board has unsaved changes, ``cam`` **refuses** and says so;
* ``--allow-stale`` exports the last saved version anyway and labels the
  result as stale;
* nothing here calls ``save``.

Other measured facts:

* The CAM job is the ``.cam`` file whose path you pass (``--cam-job``); there
  is no default job. Stock jobs ship inside the Fusion install under
  ``Applications\\Electron\\LibEagle\\examples\\cam\\examples``.
* Files land in ``<out>\\<hub>\\<project>\\CAMOutputs\\{GerberFiles,DrillFiles,
  Assembly}``, not directly in ``--out``. An empty ``ODBFiles`` folder is also
  created. The output folder must exist; this tool creates it.
* The BOM is written only when the board's schematic is found.
* PDFs are written from the live document. A board PDF contains the layers
  currently displayed. The schematic PDF needs the schematic tab open (it need
  not be active).
"""
from __future__ import annotations

import argparse
import json
import os
import sys

from bridge import FusionBridge, FusionError


def status(bridge: FusionBridge, expect_doc: str | None = None) -> dict:
    """``{"doc", "modified", "schematic": bool, "saved_once": bool}`` for the board."""
    body = "\n".join([
        "def run(_context):",
        "    b = _board()",
        "    sch = b.linkedSchematic",
        "    _emit({'doc': _doc(), 'modified': bool(_app.activeDocument.isModified),",
        "           'schematic': sch is not None, 'saved_once': b.parentDesign is not None})",
    ])
    return bridge.run_json(body, expect_doc)


def export_pdf(bridge: FusionBridge, out_dir: str, name: str = "",
               scale: float = 1.0, landscape: bool = True,
               expect_doc: str | None = None) -> dict:
    """Write ``<name>_brd.pdf`` and, when the schematic is reachable,
    ``<name>_sch.pdf`` into ``out_dir``. Returns ``{"doc", "files": [...],
    "skipped": [...]}``. ``scale`` applies to the board (0.001-1000)."""
    os.makedirs(out_dir, exist_ok=True)
    body = "\n".join([
        "import os",
        "def run(_context):",
        "    b = _board()",
        f"    out, name = {out_dir!r}, {name!r} or _app.activeDocument.name",
        "    files, skipped = [], []",
        "    em = b.exportManager",
        "    path = os.path.join(out, name + '_brd.pdf')",
        "    o = em.createPdfExportOptions(path)",
        f"    o.isLandscape = {bool(landscape)!r}",
        f"    o.scaleFactor = {float(scale)!r}",
        "    if em.execute(o) and os.path.exists(path):",
        "        files.append({'path': path, 'bytes': os.path.getsize(path)})",
        "    else:",
        "        skipped.append('board PDF: export returned false')",
        "    sch = b.linkedSchematic",
        "    if sch is None:",
        "        skipped.append('schematic PDF: no linked schematic (never-saved design?)')",
        "    else:",
        "        path = os.path.join(out, name + '_sch.pdf')",
        "        sm = sch.exportManager",
        "        o = sm.createPdfExportOptions(path)",
        f"        o.isLandscape = {bool(landscape)!r}",
        "        if sm.execute(o) and os.path.exists(path):",
        "            files.append({'path': path, 'bytes': os.path.getsize(path)})",
        "        else:",
        "            skipped.append('schematic PDF: export returned false')",
        "    _emit({'doc': _doc(), 'files': files, 'skipped': skipped})",
    ])
    return bridge.run_json(body, expect_doc)


def export_cam(bridge: FusionBridge, out_dir: str, cam_job: str,
               allow_stale: bool = False, expect_doc: str | None = None) -> dict:
    """Run a CAM job on the **saved** board. Never saves.

    Raises :class:`FusionError` when the board has unsaved changes unless
    ``allow_stale``; the result then has ``"stale": True``. Returns ``{"doc",
    "stale", "files": [{"path", "bytes"}]}``.
    """
    if not os.path.isfile(cam_job):
        raise FusionError(f"CAM job file not found: {cam_job}")
    st = status(bridge, expect_doc)
    if st["modified"] and not allow_stale:
        raise FusionError(
            f"'{st['doc']['name']}' has unsaved changes. A CAM export reads the saved "
            "file, so the outputs would not match the board on screen. Save in Fusion "
            "and run again, or pass --allow-stale to export the last saved version.")
    os.makedirs(out_dir, exist_ok=True)
    body = "\n".join([
        "import os",
        "def run(_context):",
        "    b = _board()",
        "    em = b.exportManager",
        f"    o = em.createCamExportOptions({cam_job!r})",
        f"    o.outputFolder = {out_dir!r}",
        "    files = [{'path': f, 'bytes': os.path.getsize(f) if os.path.exists(f) else None}",
        "             for f in em.executeCamExport(o)]",
        "    _emit({'doc': _doc(), 'stale': bool(_app.activeDocument.isModified),",
        "           'files': files})",
    ])
    return bridge.run_json(body, expect_doc)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("what", choices=["status", "pdf", "cam"])
    ap.add_argument("--out", default=None, metavar="DIR", help="output folder (pdf, cam)")
    ap.add_argument("--cam-job", default=None, metavar="FILE", help="the .cam job to run")
    ap.add_argument("--allow-stale", action="store_true",
                    help="cam: export the last saved version although there are "
                         "unsaved changes")
    ap.add_argument("--scale", type=float, default=1.0, help="pdf: board scale factor")
    ap.add_argument("--doc", default=None, metavar="NAME",
                    help="refuse unless the active document's name contains NAME")
    ap.add_argument("--json", default=None, metavar="PATH")
    args = ap.parse_args()
    bridge = FusionBridge(timeout=180).connect()
    try:
        if args.what == "status":
            res = status(bridge, args.doc)
            print(f"Document:   {res['doc']['name']}")
            print(f"Unsaved changes: {'yes' if res['modified'] else 'no'}"
                  + ("  (a CAM export would not include them)" if res["modified"] else ""))
            print(f"Schematic reachable: {'yes' if res['schematic'] else 'no'}"
                  + ("" if res["schematic"] else "  (no BOM, no schematic PDF)"))
        else:
            if not args.out:
                ap.error("--out is required")
            if args.what == "pdf":
                res = export_pdf(bridge, args.out, scale=args.scale, expect_doc=args.doc)
            else:
                if not args.cam_job:
                    ap.error("--cam-job is required (there is no default CAM job)")
                res = export_cam(bridge, args.out, args.cam_job, args.allow_stale, args.doc)
                if res["stale"]:
                    print("STALE: the board has unsaved changes; these files are the "
                          "last saved version.")
            print(f"Document: {res['doc']['name']}")
            for f in res["files"]:
                print(f"  {f['bytes']!s:>9}  {f['path']}")
            for s in res.get("skipped", []):
                print(f"  skipped   {s}")
    except FusionError as exc:
        print(f"steinmetz export: {exc}", file=sys.stderr)
        return 1
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
