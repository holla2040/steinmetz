"""Search Fusion's library index for components (read-only).

    steinmetz libsearch NE555                      # free text
    steinmetz libsearch --value 10k --package "*0603*"
    steinmetz libsearch LED --in-design            # only libraries this design uses
    steinmetz libsearch --sql "SELECT library, component, device FROM components_v1 WHERE component LIKE 'R-%'"

Uses ``LibraryManager.search`` / ``executeQuery`` (measured on Fusion Insider
2707.1.23: 16-230 ms a search, 1-70 ms a query, 443 libraries indexed). Each
hit prints its ``ref``, which is what ``schematic.add_parts`` places.

Things the measurements showed:

* A ``--value`` search also returns every **generic** component (capacitors,
  LEDs, ...), whose value is set when placed; the result then carries the
  warning ``valueNotMatched``. Add text or ``--package`` to narrow it.
* With no text and no filter the whole index matches (9,776 hits); this tool
  refuses that.
* ``--in-design`` needs a design that has been saved once: before the first
  save ``parentDesign`` is None, which the API silently treats as "no
  restriction". This tool refuses instead.
* ``--sql`` accepts one SELECT over ``libraries_v1``, ``components_v1``,
  ``attributes_v1``, ``packages_v1`` and ``design_libraries_v1``; anything
  else is refused by Fusion. ``attributes_v1`` holds the library's attributes
  (``MPN``, ...); attributes set on placed parts (``LCSC``) are not in it.

Nothing here writes to a design or a library. Checking a design's parts
against the library (inventory checks, swap candidates) is not built: where
that belongs is an open decision (see NOV2026-REPORT.md).
"""
from __future__ import annotations

import argparse
import json
import sys

from bridge import FusionBridge


def search(bridge: FusionBridge, text: str = "", value: str = "", package: str = "",
           in_design: bool = False, active_only: bool = False, limit: int = 20,
           offset: int = 0) -> dict:
    """One page of ``LibraryManager.search`` hits.

    Returns ``{"total", "warnings": [codes], "sql", "hits": [{"score",
    "component", "device", "technology", "package", "library", "generic",
    "description", "ref"}]}``. Raises ``ValueError`` with nothing to search for.
    """
    if not (text or value or package):
        raise ValueError("give search text, a value or a package pattern "
                         "(an empty search matches the whole index)")
    if not 1 <= limit <= 500:
        raise ValueError("limit must be 1..500")
    body = "\n".join([
        "def run(_context):",
        "    lm = _E.LibraryManager.get()",
        f"    si = lm.createSearchInput({text!r})",
        f"    value, package = {value!r}, {package!r}",
        "    if value:",
        "        si.value = value",
        "    if package:",
        "        si.packageName = package",
        f"    si.activeOnly = {bool(active_only)!r}",
        f"    si.limit = {int(limit)}",
        f"    si.offset = {int(offset)}",
        f"    if {bool(in_design)!r}:",
        "        drawing = _E.Schematic.cast(_app.activeProduct) or _E.Board.cast(_app.activeProduct)",
        "        design = drawing.parentDesign if drawing else None",
        "        if design is None:",
        "            raise RuntimeError('in-design search needs an active schematic or board '",
        "                               'of a design that has been saved at least once')",
        "        si.inDesign = design",
        "    r = lm.search(si)",
        "    hits = []",
        "    for h in _items(r):",
        "        c, d = h.component, h.device",
        "        hits.append({'score': round(h.score, 3), 'component': c.name,",
        "                     'device': d.name, 'technology': d.technology,",
        "                     'package': h.package.name if h.package else None,",
        "                     'library': c.library.name, 'generic': bool(c.isGeneric),",
        "                     'description': (c.description or '')[:120], 'ref': d.reference})",
        "    _emit({'total': r.totalCount, 'sql': r.sql,",
        "           'warnings': [r.warning(i) for i in range(r.warningCount)], 'hits': hits})",
    ])
    return bridge.run_json(body)


def query(bridge: FusionBridge, sql: str, max_rows: int = 200) -> dict:
    """``LibraryManager.executeQuery``: ``{"columns", "rows", "truncated"}``."""
    body = "\n".join([
        "def run(_context):",
        f"    r = _E.LibraryManager.get().executeQuery({sql!r}, {int(max_rows)})",
        "    cols = [r.columnName(i) for i in range(r.columnCount)]",
        "    rows = [[r.stringValue(i, c) for c in range(r.columnCount)]",
        "            for i in range(r.rowCount)]",
        "    _emit({'columns': cols, 'rows': rows, 'truncated': bool(r.truncated)})",
    ])
    return bridge.run_json(body)


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("text", nargs="*", help="free search text")
    ap.add_argument("--value", default="", help="a quantity such as 10k or 100nF")
    ap.add_argument("--package", default="", metavar="PATTERN", help="package name pattern")
    ap.add_argument("--in-design", action="store_true",
                    help="only libraries the active design already uses")
    ap.add_argument("--active-only", action="store_true",
                    help="only libraries enabled in the library list")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--sql", default="", help="run one SELECT over the library views instead")
    ap.add_argument("--json", default=None, metavar="PATH")
    args = ap.parse_args()
    bridge = FusionBridge().connect()
    if args.sql:
        res = query(bridge, args.sql, max(1, args.limit if args.limit != 20 else 200))
        print("\t".join(res["columns"]))
        for row in res["rows"]:
            print("\t".join("" if v is None else str(v) for v in row))
        print(f"{len(res['rows'])} row(s)" + (" (truncated)" if res["truncated"] else ""))
    else:
        try:
            res = search(bridge, " ".join(args.text), args.value, args.package,
                         args.in_design, args.active_only, args.limit)
        except ValueError as exc:
            ap.error(str(exc))
        print(f"{len(res['hits'])} of {res['total']} hit(s)"
              + (f"; warnings: {', '.join(res['warnings'])}" if res["warnings"] else ""))
        for h in res["hits"]:
            dev = h["component"] + (h["device"] or "")
            print(f"  {h['score']:6.2f}  {dev:<28} {h['package'] or '-':<18} "
                  f"{h['library']:<18} {'generic' if h['generic'] else '':<8} {h['ref']}")
        if "valueNotMatched" in res["warnings"]:
            print("  Generic parts match any value; set the value when placing them.")
    if args.json:
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(res, f, indent=1)
    return 0


if __name__ == "__main__":
    sys.exit(main())
