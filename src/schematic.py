"""Schematic edits through the object API: place parts, connect pins, check.

The Insider 2707.1.23 API places parts (``Instances.add``) and connects pins by
reference (``Nets.addByPins``) without the command-line quirks documented in
``docs/fusion-bridge.md`` (``ADD`` parsing a name as a rotation, ``NETROUTE``'s
merge prompt). Measured on that build: 13-25 ms a part, 12-60 ms a net, no
dialog, and every refused input raises with a message that names the cause and
changes nothing.

Every function here follows read -> compute -> write -> verify inside one
``execute`` call and returns plain data:

* :func:`find_refs` - library references for ``(library, component, device)``.
* :func:`add_parts` - place parts; verified by reading the parts back.
* :func:`add_net_class` - create or update a net class.
* :func:`connect` - one net per pin list; verified by reading each pin's net.
* :func:`open_pins` / :func:`erc` - what is still unconnected / the ERC list.

Rules that the measurements impose:

* The **schematic tab must be active**; pass ``expect_doc`` so a write cannot
  land in another open design.
* Positions are millimetres here and converted to internal units (320,000 per
  mm) in Fusion. ``Nets.addByPins`` routes on a 0.1 inch grid, so place parts
  on multiples of 2.54 mm.
* Angles are 0/90/180/270 only. Names are stored upper-case.
* Calls are not transactional: a failure leaves the earlier parts/nets in
  place. Each result lists what was done and what failed.
* ``adsk.doEvents()`` runs every 25 writes; without it each write gets slower.
"""
from __future__ import annotations

from bridge import FusionBridge

_WRITE_BATCH = 25      # doEvents cadence (see docs/fusion-bridge.md)


def find_refs(bridge: FusionBridge,
              wanted: list[tuple[str, str, str]]) -> dict[tuple[str, str, str], str | None]:
    """Library reference for each ``(library, component, device)``; None if absent.

    Uses ``LibraryManager.executeQuery`` on ``components_v1`` (1-8 ms each).
    An active library wins when several libraries share the name.
    """
    body = "\n".join([
        "def run(_context):",
        "    lm = _E.LibraryManager.get()",
        "    out = []",
        f"    for lib, comp, dev in {[list(w) for w in wanted]!r}:",
        "        q = (\"SELECT ref FROM components_v1 WHERE library='%s' AND component='%s' \"",
        "             \"AND device='%s' ORDER BY library_is_active DESC\"",
        "             % tuple(s.replace(\"'\", \"''\") for s in (lib, comp, dev)))",
        "        r = lm.executeQuery(q, 5)",
        "        out.append(r.stringValue(0, 0) if r.rowCount else None)",
        "    _emit(out)",
    ])
    refs = bridge.run_json(body)
    return {tuple(w): r for w, r in zip(wanted, refs)}


def add_parts(bridge: FusionBridge, parts: list[dict], sheet: int = 0,
              expect_doc: str | None = None) -> dict:
    """Place parts on a sheet with ``Instances.add``.

    Each part: ``{"name", "ref", "x", "y"}`` (mm) plus optional ``"value"``
    and ``"angle"``. Returns ``{"doc", "added": [names], "failed": [{"name",
    "error"}], "parts": {name: value}}`` where ``parts`` is the read-back of
    every part now on the schematic.
    """
    body = "\n".join([
        "def run(_context):",
        "    sch = _schematic()",
        f"    sheet = sch.sheets.item({int(sheet)})",
        "    added, failed = [], []",
        f"    for k, p in enumerate({parts!r}):",
        "        try:",
        "            inp = sheet.instances.createInput(p['ref'], _pt(p['x'], p['y']))",
        "            inp.name = p['name']",
        "            inp.angle = int(p.get('angle') or 0)",
        "            if p.get('value'):",
        "                inp.value = p['value']",
        "            added.append(sheet.instances.add(inp).name)",
        "        except Exception as ex:",
        "            failed.append({'name': p.get('name'), 'error': str(ex)})",
        f"        if k % {_WRITE_BATCH} == {_WRITE_BATCH - 1}:",
        "            adsk.doEvents()",
        "    parts = {q.name: q.value for q in _items(sch.parts)}",
        "    _emit({'doc': _doc(), 'added': added, 'failed': failed, 'parts': parts})",
    ])
    return bridge.run_json(body, expect_doc)


def add_net_class(bridge: FusionBridge, name: str, width: float, drill: float,
                  clearance: float, expect_doc: str | None = None) -> dict:
    """Create net class ``name`` (mm values), or update it if it exists.

    ``name='default'`` updates class 0. A drill below the board's minimum
    (0.35 mm in the default rules) makes every via of the class a DRC error.
    """
    body = "\n".join([
        "def run(_context):",
        "    sch = _schematic()",
        f"    name, w, d, c = {name!r}, _iu({width!r}), _iu({drill!r}), _iu({clearance!r})",
        "    cls = sch.classes.item(0) if name == 'default' else sch.classes.itemByName(name)",
        "    created = cls is None",
        "    if created:",
        "        cls = sch.classes.add(name, w, d, c)",
        "    else:",
        "        cls.width = w; cls.drill = d; cls.clearance = c",
        "    _emit({'doc': _doc(), 'name': cls.name, 'number': cls.number, 'created': created,",
        "           'width': _mm(cls.width), 'drill': _mm(cls.drill),",
        "           'clearance': _mm(cls.clearance)})",
    ])
    return bridge.run_json(body, expect_doc)


def connect(bridge: FusionBridge, nets: list[dict], sheet: int = 0,
            merge: bool = False, expect_doc: str | None = None) -> dict:
    """Connect pins with ``Nets.addByPins``, one call per net.

    Each net: ``{"name", "pins": ["U1.VIN", "C1.1", ...]}`` plus optional
    ``"class"`` (a net class name). A pin is ``<instance>.<pin name>``; a pin
    name that is not found is retried as a pad number.

    ``merge=False`` (the default policy) refuses to join two differently named
    nets and says which; ``merge=True`` merges them under ``name``. No prompt
    appears either way (measured).

    Returns ``{"doc", "nets": [{"name", "created", "merged", "wires"}],
    "failed": [{"name", "error"}], "mismatch": [...], "open_pins": [...]}``.
    ``mismatch`` lists pins whose net, read back afterwards, is not the
    requested one; ``open_pins`` lists every pin of the sheet still on no net.
    """
    body = "\n".join([
        "def _pin(sheet, s):",
        "    inst_name, _, pin_name = s.partition('.')",
        "    inst = sheet.instances.itemByName(inst_name)",
        "    if inst is None:",
        "        raise RuntimeError('no instance %r on this sheet' % inst_name)",
        "    pin = inst.pins.itemByName(pin_name) or inst.pins.itemByNumber(pin_name)",
        "    if pin is None:",
        "        raise RuntimeError('instance %s has no pin %r' % (inst_name, pin_name))",
        "    return pin",
        "def run(_context):",
        "    sch = _schematic()",
        f"    sheet = sch.sheets.item({int(sheet)})",
        f"    policy = _E.NetMergePolicies.{'MergeNetMergePolicy' if merge else 'FailOnConflictNetMergePolicy'}",
        "    done, failed, mismatch = [], [], []",
        f"    nets = {nets!r}",
        "    for k, n in enumerate(nets):",
        "        try:",
        "            cls = sch.classes.itemByName(n['class']) if n.get('class') else None",
        "            if n.get('class') and cls is None:",
        "                raise RuntimeError('no net class %r' % n['class'])",
        "            r = sheet.nets.addByPins([_pin(sheet, s) for s in n['pins']],",
        "                                     n['name'], cls, policy)",
        "            done.append({'name': r.net.name, 'created': bool(r.createdNet),",
        "                         'merged': list(r.mergedNetNames), 'wires': r.wires.count})",
        "        except Exception as ex:",
        "            failed.append({'name': n.get('name'), 'error': str(ex)})",
        f"        if k % {_WRITE_BATCH} == {_WRITE_BATCH - 1}:",
        "            adsk.doEvents()",
        "    bad = set(f['name'] for f in failed)",
        "    for n in nets:",
        "        if n.get('name') in bad:",
        "            continue",
        "        for s in n['pins']:",
        "            net = _pin(sheet, s).net",
        "            if net is None or net.name.upper() != n['name'].upper():",
        "                mismatch.append({'pin': s, 'want': n['name'],",
        "                                 'got': net.name if net else None})",
        "    opens = [i.name + '.' + p.name for i in _items(sheet.instances)",
        "             for p in _items(i.pins) if p.net is None and not p.isUnconnectMarked]",
        "    _emit({'doc': _doc(), 'nets': done, 'failed': failed, 'mismatch': mismatch,",
        "           'open_pins': opens})",
    ])
    return bridge.run_json(body, expect_doc)


def open_pins(bridge: FusionBridge, expect_doc: str | None = None) -> list[str]:
    """``INSTANCE.PIN`` for every pin on no net and without a no-connect mark."""
    body = "\n".join([
        "def run(_context):",
        "    sch = _schematic()",
        "    out = []",
        "    for sh in _items(sch.sheets):",
        "        out += [i.name + '.' + p.name for i in _items(sh.instances)",
        "                for p in _items(i.pins) if p.net is None and not p.isUnconnectMarked]",
        "    _emit(out)",
    ])
    return bridge.run_json(body, expect_doc)


def erc(bridge: FusionBridge, expect_doc: str | None = None) -> dict:
    """Run ``ERC;`` and return ``Schematic.errors``.

    There is no ``runErc`` method; the command runs silently through
    ``executeCommands`` and fills the list. ERC errors carry part, pin and net
    in ``s1``-``s3`` (DRC errors do not). ``type`` is 1 warning, 2 error
    (the values ``Error.errorType`` returns, which are one above the
    ``ErrorTypes`` enum).
    """
    body = "\n".join([
        "def run(_context):",
        "    sch = _schematic()",
        "    res = _commands(sch, ['ERC;'])",
        "    errs = [{'type': e.errorType, 'state': e.state, 'code': e.code,",
        "             'description': e.description, 'part': e.s1, 'pin': e.s2, 'net': e.s3}",
        "            for e in _items(sch.errors)]",
        "    _emit({'doc': _doc(), 'command': res, 'checked': bool(sch.checked), 'errors': errs})",
    ])
    return bridge.run_json(body, expect_doc)
