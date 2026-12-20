# The Fusion Electronics HTTP bridge

Steinmetz talks to a live Autodesk Fusion Electronics design over **plain HTTP
(JSON-RPC)** — no MCP client library, no plugin. Fusion publishes a local HTTP
endpoint; you `POST` JSON-RPC to it and call two tools:

- `fusion_mcp_electronics_read` — read the design's object model.
- `fusion_mcp_execute` — run Python inside Fusion (the write path).

`src/bridge.py` (`FusionBridge`) implements everything below; this doc is the
reference for *why* it does what it does. Every rule here was learned the hard
way — skip one and you get a confusing error.

## One-time setup

Run Steinmetz natively on the machine running Fusion (Windows or macOS).

1. Fusion running, an **Electronics document open** (schematic or board).
2. **Preferences ▸ General ▸ API ▸ "Fusion MCP Server"** enabled. (This Autodesk
   toggle is the only thing here called "MCP" — it just publishes the HTTP
   endpoint on `127.0.0.1:27182`.)

That's all: `bridge.default_host` finds Fusion on loopback. If it can't, it
says so (Fusion not running, no Electronics document, or the preference off).
Health check: `curl http://127.0.0.1:27182/mcp` (`curl.exe` in Windows
PowerShell) should return `{"error":"Not Found"}`. If Fusion silently moved to another port (it does when
27182 is taken), set `STEINMETZ_FUSION_PORT`.

## Running under WSL2 (legacy)

Steinmetz was developed under WSL2; the last WSL-only version is the
`wsl-final` git tag. WSL still works as a fallback, with Fusion on the Windows
host. Fusion-side scratch files go to `C:\tmp`, which WSL reads at
`/mnt/c/tmp` (`bridge.local_path` does the mapping). The extra network step
depends on the WSL networking mode (`wslinfo --networking-mode`):

- **mirrored** — nothing to do. WSL shares the Windows loopback, so
  `127.0.0.1:27182` just works, and no portproxy rule should exist for the
  port (a leftover `0.0.0.0` rule steals the bind from Fusion — see the
  warning below).
- **NAT** — you can't reach the Windows loopback, so forward Fusion's port
  to the **WSL gateway IP** (the Windows host as seen from WSL):

  ```powershell
  # GWIP = `ip route | grep default | awk '{print $3}'` from WSL, e.g. 172.17.64.1
  netsh interface portproxy add v4tov4 listenaddress=GWIP listenport=27182 ^
        connectaddress=127.0.0.1 connectport=27182
  ```

  ⚠️ **Bind the gateway IP, never `0.0.0.0`.** A `0.0.0.0:27182` listener
  covers loopback too, so it steals the bind from Fusion's own server (which
  silently moves to a random port) and forwards to itself — connections hang
  or "close unexpectedly." This bit for real on 2026-08-25 after a switch to
  mirrored mode left a stale `0.0.0.0` rule behind. Health check (on
  Windows): `curl http://127.0.0.1:27182/mcp` should return
  `{"error":"Not Found"}` when healthy.

### When the connection misbehaves under WSL

Don't re-derive the diagnosis — run
`~/claude-code-fusion-mcp-check/check.sh`
(clone: `git@github.com:holla2040/claude-code-fusion-mcp-check.git`). It checks
the link layer by layer (WSL→host route, Windows listener on 27182, portproxy,
loop detection) and prints the exact fix for the broken layer. The failure modes
are counterintuitive — e.g. the add-in silently rebinds to a random port when
27182 is taken — and are already encoded there. Follow what it prints; don't
apply ad-hoc netsh/proxy workarounds from this repo.

## The handshake (each rule bites if skipped)

1. **Hit a host that reaches Fusion.** Natively and in mirrored-mode WSL:
   `127.0.0.1`. NAT-mode WSL: the gateway IP (loopback is unreachable).
   `bridge.default_host` probes loopback first; only on Linux (WSL) does it fall
   back to the gateway — elsewhere it raises a clear "Fusion isn't answering"
   error.
2. **Send a loopback `Host` header** (`Host: 127.0.0.1:27182`). Fusion's MCP
   server validates the Host header (DNS-rebinding protection) and returns
   `403 {"error": "Invalid Host header"}` for anything but localhost — which is
   exactly what you send by default when hitting the WSL gateway IP. `bridge.py`
   sends it on every request.
3. **`initialize` once**, and capture **`MCP-Session-Id` from the *response
   header***. Resend it on every later request. Omit it → `Missing MCP-Session-Id
   header`.
4. **Send `notifications/initialized` before any `tools/call`.** Otherwise →
   `Session not initialized`.
5. Send `Accept: application/json, text/event-stream` on every request.
6. A tool's rows come back as a **JSON string** in `result.content[0].text` →
   parse that → `{ "items": [...], "pagination": {...} }`.

## Reading the design

`fusion_mcp_electronics_read(entity_type, object?)` where `object` is
`{ fields[], filters[{property,op,value}], pagination{limit,offset} }`.

With a **board** open, the full EAGLE object model is visible — far more than the
schematic `Part`/`Attribute`. The pieces that matter for placement/geometry:

| entity | key fields |
|--------|-----------|
| `electronics.Element` | `name`, `value`, `x`, `y`, `angle`, `mirror`, `package_object_id` — the board placement |
| `electronics.Smd` / `Pad` | `x`, `y` in **global board coords**, `angle`, `layer`, `contact_object_id`, `signal` |
| `electronics.Signal` | `name` (board net) |
| `electronics.ContactRef` | `element_object_id` + `contact_object_id` + `signal_object_id` — the connectivity graph |
| `electronics.Package` | bbox `x1,y1,x2,y2`; useful for diagnostics, but often includes text/artwork and is not a placement keepout |
| `electronics.Layer` | layer names/numbers; `ComponentExcludeTop`/`ComponentExcludeBottom` are the placement keepout layers |
| `electronics.Contact` | package-local pad/contact coordinates |
| `electronics.Wire` / `Rectangle` / `Circle` | package or board geometry; **layer 20** carries the board outline, component-exclude layers carry placement keepouts |

Join `ContactRef.contact_object_id == Smd.contact_object_id` to get, per
connected pad: element + signal + global position. For placement legality, read
the `Layer` table to resolve `ComponentExcludeTop` / `ComponentExcludeBottom`,
then read package-local geometry (`Wire`, `Rectangle`, `Circle`) on those layers;
that is the footprint author's intended component placement keepout. Full schema
for any class: `resources/read resource://mcp.electronics_schema_<class>` (or
`FusionBridge.read_schema("element")`).

⚠️ **Reads cap at 100 rows by default** (`pagination.hasMore`); max `limit` is
1000. A naive single read silently truncates `Smd`/`ContactRef` → missing
connectivity. `FusionBridge.electronics_read` auto-paginates, so use it.

Coordinates are returned in the document's active unit, reported as
`coordinate_unit` in each response (e.g. `mm`); filter values for
`document_grid_unit` fields must use that same unit.

## The write path — driving the EAGLE command line

The Electronics **object** API was read-only in the production build tested
here (2026-06-30); Fusion Insider 2707.0.73 adds setters and a batch command
API — see "The command API (Insider builds)" below. Without those, the writable
channel is the **EAGLE command interpreter**, reached by running Python in Fusion via
`fusion_mcp_execute` and wrapping each command in **`Electron.run "…"`**:

```python
import adsk.core
def run(_context):
    app = adsk.core.Application.get()
    app.executeTextCommand('Electron.run "MOVE R7 (44.52 19.42);"')
```

- A **bare** `executeTextCommand("script …")` / `"GRID"` / `"MOVE …"` hits
  Fusion's *core* channel and fails (`There is no command …`). `Electron.run`
  dispatches into the *electronics* interpreter.
- `fusion_mcp_execute` args: `{featureType:"script", object:{script:"<python>"}}`;
  the script **must define `def run(_context):`**. Its `print()` output returns
  in `{"message", "success"}` (note: the read tool returns `{"items"}` instead).
- `Electron.run` returns `''` — **no echo**. Verify out-of-band: re-read the
  affected entity, or `Electron.run "EXPORT PARTLIST C:\\tmp\\x.txt"` then read it.
- ⚠️ **Terminate every command with `;`.** A bare `MOVE Rn (x y)` leaves the MOVE
  tool **active**, and the next `fusion_mcp_execute` is rejected with `Cannot
  perform 'script' while a command dialog is open`. There is no bridge API to
  send Esc — the user must press Esc in Fusion. `run_eagle*` always appends `;`.
- **Paths are Fusion-host paths** (`C:\tmp\…` on Windows, `/tmp/…` on macOS),
  written with forward slashes inside single quotes in EAGLE commands; a `.scr` stops at its first failing
  command; changes are **unsaved** until the user saves in Fusion.

Commands that work this way include `MOVE`, `ROTATE`, `VALUE`, `CHANGE PACKAGE`,
`ATTRIBUTE`, `EXPORT`, and `script <file>`.

### The command API (Insider builds)

Fusion Insider 2707.0.73 adds a preview API that replaces `Electron.run` for
batches: `Board` / `Schematic` / `Library` (all `adsk.electron.EcadDrawing`)
have `createCommandInput()` and `executeCommands(input)`.

```python
import adsk.core, adsk.electron
def run(_context):
    drawing = adsk.electron.EcadDrawing.cast(adsk.core.Application.get().activeProduct)
    ci = drawing.createCommandInput()
    ci.stopOnError = False          # True: later commands come back NotExecuted
    ci.rollbackOnError = False      # True: a failure discards the whole batch
    ci.add("GRID MM;")
    ci.add("MOVE R13 (11mm -7.8575mm);")
    r = drawing.executeCommands(ci)
    for x in r.commandResults:
        print(x.command, x.status, [m.text for m in x.messages])
```

- **Per-command results.** `status` is `EcadCommandStatuses`: 0 succeeded,
  1 succeeded with warning, 2 failed, 3 not executed. Messages carry the
  interpreter's text (`Unknown command: …`, the live-DRC refusal, net-merge
  notices). The batch result also has `success` and `rolledBack`.
- **Same syntax as `.scr`**; a trailing `;` is accepted. Coordinates take unit
  suffixes (`mm`, `mil`). Relative forms (`(R x y)`, `(>x y)`, `(+x y)`) are
  treated as **absolute** — compute absolute targets.
- **Still true:** board `MOVE`s fail with 'Switch to "Ignore Violator"' while
  live DRC is on; commands that want more input (`BUS`, `POLYGON`, some `NET`
  forms) can open a dialog and latch the execute channel exactly like
  `Electron.run` does. The refusal comes back as status 2 with the message
  `Action has violated DRC parameters. Switch to "Ignore Violator" in the
  navigation toolbar and try again.`
  - **Ignore Violators resets on every Fusion restart** — it is off again after
    each launch, so expect the refusal on the first placement of a session.
  - **Turn it on from a script** (through `execute`):

    ```python
    import adsk.core
    def run(_context):
        ui = adsk.core.Application.get().userInterface
        ui.commandDefinitions.itemById("IgnoreViolatorsCommand").execute()
    ```

    Executing it once switched the mode on (a following `MOVE` succeeded).
    **Whether executing it again toggles it off is not verified**, so don't run
    it blind more than once per session — confirm with a test `MOVE` instead.
    Related ids: `ViolationModeCommand`, `PushViolatorsCommand`,
    `WalkaroundViolatorsCommand`.
  - `place.py` prints every refused command and, on this message, a hint to
    turn Ignore Violators on.
  - **Fusion 2707.1.23 (2026-12-02): Push Violators does not refuse, it deflects.**
    After a restart the mode was Push Violators. A MOVE that passes through a
    neighbour is deflected and still returns status 0, so parts land 0.2-0.3 mm
    off target in x or y. The mode is readable: `ViolationModeCommand`'s
    `controlDefinition.listItems` (Ignore / Walkaround / Push, `isSelected`).
    Executing a mode's command definition takes effect after the script
    returns (poll from a later call). `FusionBridge.violation_mode()` /
    `set_violation_mode()` do this, and `place.py` switches to Ignore for its
    moves and restores the user's mode afterwards.
  - **Script output leak (2707.1.23).** The MCP server wraps `sys.stdout` in a
    `_NsSanitizedWriter` per call and never unwraps it. The chain grows by one
    per call (382 deep after an evening); once the old wrappers pass their
    `_MAX_BYTES`, every script returns `success: true` with an empty message.
    `FusionBridge.execute` prepends `_STDOUT_FIX`, which points each call's
    wrapper at Fusion's own `CatchOut` so the chain stays one deep (and repairs
    an already-broken session without a restart).
- **Setters.** Most objects are now writable directly: `Element.x/y/angle/
  locked`, `Part.value`, `Instance.angle`, `Net.name`, `Bus.name` (base name
  must not end in a digit), `Grid.distance`, `Layer.color`
  (ARGB hex string, e.g. `'0xccff00ff'`) / `visible`, `Text.value`,
  `Circle.radius` (not on circles locked inside a placed package), `PolyPour.
  isolate/width/rank`, and library `Package`/`Symbol`/`Pin`/`Contact` fields.
  (`Junction.x`/`y` were settable on 2707.0.73 and are read-only from
  2707.1.23; add a junction with `Junctions.addByPosition` instead.)
- **In the bridge:** `has_command_api()` probes once; `execute_commands()` is
  the raw batch; `run_eagle_batch()` uses it when present (`stop_on_error=False`,
  so semantics match `Electron.run`) and returns the results under
  `"commands"`; `check=True` raises on any failed command.
  `STEINMETZ_LEGACY_WRITE=1` forces `Electron.run`.
- **Preview API** ("may change in future releases"). Production builds without
  it keep working through the `Electron.run` fallback.

### The object API on Insider 2707.1.23

2707.1.23 adds object-API calls for the things steinmetz used to do through
command strings or could not do at all: airwires, DRC, routing, pours, part
and net creation, exports, library search. This section is what the
steinmetz code relies on. Everything is a **preview API** ("may change in
future releases"); `FusionBridge.api_features([...])` probes for a member
before a tool depends on it.

**How steinmetz calls it.** `FusionBridge.run_json(body, expect_doc=None)` runs
a script with a shared prelude (`bridge.API_PRELUDE`) and returns the object
the script passes to `_emit(...)`:

```python
from bridge import FusionBridge
b = FusionBridge()
n = b.run_json("def run(_context):\n    _emit(_board().airWires.count)\n",
               expect_doc="my-board")       # refuses if another design is active
```

- **Units.** Every object-model getter, setter and point argument is an
  integer in internal units, **320,000 per mm** (`bridge.IU_PER_MM`). Inputs
  must be `int`; a float raises `TypeError`, and so does `Units.u2mm(float)`.
  The prelude's `_mm(u)`, `_iu(mm)` and `_pt(x_mm, y_mm)` convert. The MCP read
  tool returns the document unit, which can be inches on an imported board.
  The board reader converts coordinate fields to mm using the response's
  `coordinate_unit` before combining the two sources.
- **Wrong-design trap.** With a design (`.fprj`) tab active and several designs
  open, the read tool silently returns another design's rows. Reads and
  commands still follow the active tab. `expect_doc` makes a script check the
  active document's name before it touches anything; every steinmetz tool that
  writes takes `--doc NAME` for it.
- **Shared namespace.** Scripts run in one persistent `__main__`; a script
  with no `run()` re-runs the previous one. Prelude names start with `_`.
- **Output.** Over 1 MiB the output is replaced, not cut. After a
  script-handler crash the crashed script's stdout arrives at the start of the
  next response, so `run_json` takes the *last* result marker.
- **Bulk writes** slow down inside one script (15 ms to 62 ms a write over 300
  writes) unless `adsk.doEvents()` runs every ~25 writes.
- **`Board.get3dPcbDesign(False)`** on a board with no 3D PCB returns an object
  that kills the script handler when touched. Steinmetz never calls it.

**What is where in steinmetz**

| Need | API | Module |
|---|---|---|
| Fusion's airwires, pours per net, routed length, lock/mirror state | `Board.airWires`, `Signal.polyPours`, `Signal.totalLength`, `Element.locked` | `boardapi.read_live` |
| Legality check | `Board.runDrc()` | `boardapi.run_drc`, `drc.py` |
| Exact pad geometry | `Element.package` → `Package.smds` / `pads` | `boardapi.read_pad_geometry`, `board.apply_pad_geometry` |
| Route an airwire | `SignalRouting.routeAirWires` | `route.py` |
| Place parts, connect pins | `Instances.add`, `Nets.addByPins` | `schematic.py` |
| Library search | `LibraryManager.search` / `executeQuery` | `libsearch.py` |
| PDF / CAM export | `Board.exportManager` | `export.py` |

**Airwires.** Current after every move, route and pour; no `RATSNEST`. On an
unrouted board their total equals the Euclidean MST over each net's pads, which
is what the placer optimizes (`steinmetz airwires` checks this per net). An
airwire's end is a contact (`C1.1`) or, after partial routing, a point on a
wire, via or pour (contact `None`). Airwire objects go stale after any route
of their signal: look them up again by end points.

**Pours.** `Signal.polyPours` lists a net's pours with their layers. Pours are
un-filled on a freshly opened document and after any `RIPUP`; `RATSNEST` does
not refill them, `pour.fillVisible = True` does. An un-filled pour's net shows
its airwires again.

**DRC.** `Board.runDrc()` takes 0.02-0.24 s, opens no dialog, leaves the
modified flag alone and keeps approvals.

- Never pass a rules file from a tool: `runDrc(file)` *replaces* the board's
  design rules.
- `Error.errorType` is 1 warning, 2 error, 4 airwire - one above the
  `ErrorTypes` enum (`boardapi.ERR_*`).
- DRC errors have position and layer but **no net or part names**; `drc.py`
  attributes each to the nearest part.
- `runDrc()` **is an undo step**: after a route and a `runDrc()`, one `UNDO;`
  left the wire in place and only reset `Board.checked`. Do not count `UNDO;`s
  to roll back work that had a DRC run in between.
- Airwire and most copper errors are live (present without a run); a run adds
  the checks live DRC skips, such as wire stubs.

**Routing is drawing.** `routeAirWires`, `routeContacts`, `routePath` and
`route(RouteInput)` draw the path you give and avoid nothing: a straight route
through another net's pad is accepted. Only DRC says whether it is legal.

- Calls are not idempotent: repeating `routeContacts` / `routePath` stacks
  duplicate wires. `routeAirWires` refuses a stale airwire, which is why
  `route.py` uses it.
- Width 0 means the net class width and fails if that is 0 as well.
- Bottom copper is the layer *named* `Bottom`: **304** on boards made by this
  build (inner layers 2, 3, ... 303), 16 on older boards. Layer 16 is
  `Route16` here and is not copper. Read the layer table.
- **Unrouting.** `Wire.deleteMe()` is refused on a board linked to a schematic
  (`Via.deleteMe()` works). Use `RIPUP`:
  - `RIPUP (x y);` with a point on a wire (`RIPUP (23.9mm 10.5175mm);`) removes
    exactly that wire. This is `route.py`'s rollback: one per wire, at its
    midpoint.
  - `RIPUP NET1 NET2;` unroutes whole signals (`steinmetz route --ripup`).
  - Steinmetz never sends a bare `RIPUP;`.
- **After a `RIPUP`, `Signal.wires` can still list one deleted wire**
  (`isValid` false; touching its `layer` raises "This wire was deleted"). It
  moves to whichever signal was ripped up last. Count valid wires only, or use
  `Signal.totalLength`, which is correct.
- `Signal.totalLength` is wire length plus the board thickness (1.535 mm) per
  via; no airwires, no pours.
- `Element.x` / `y` / `angle` setters bypass live DRC and cost three undo steps
  a part; `MOVE` through `executeCommands` is one batch with a status per
  command. `place.py` stays on `executeCommands`.

**New documents** have no API: run the command definitions
`NewElectronDesignDocumentCommand`, `NewElectronSchDocumentCommand` and
`SwitchPcbDocCmd` with `commandDefinitions.itemById(id).execute()`. Each returns
before it has run, so poll `app.activeDocument`; the board tab is active about
a second before its elements exist, so poll `elements.count` too.
`scripts/make_scratch_design.py` does all of this. `linkedSchematic`,
`parentDesign` and in-design library searches need the design saved once.

**Schematic edits.** `Instances.add` and `Nets.addByPins` replace `ADD` and
`NETROUTE` for new work (`schematic.py`):

- `InstanceInput.name` is a property, so a name is never parsed as a rotation.
- `Nets.addByPins` exists only on a **sheet's** nets, takes `InstancePin`
  objects, never opens the merge prompt and reports merges as data
  (`mergedNetNames`). With the default policy a join of two differently named
  nets fails with a message naming both; `MergeNetMergePolicy` with a name
  merges silently.
- It routes on a 0.1 inch grid: place parts on multiples of 2.54 mm. The
  wiring is electrically right and visually poor.
- ERC has no method; `ERC;` through `executeCommands` fills `Schematic.errors`.
- A part added to the schematic appears on the board at once.

**Exports.** `executeCamExport` runs the `.cam` job whose path you pass, on the
board **as saved**: unsaved changes are missing and nothing warns. Output goes
to `<folder>\<hub>\<project>\CAMOutputs\...`. `export.py` refuses a board with
unsaved changes unless told `--allow-stale`, and never saves.

**A recovery prompt can block the whole server.** After a Fusion crash,
`documents.open` on a document that has recovery data raises a modal "Open
recovery document instead?" dialog. The `execute` call that opened it never
returns, and every later call (reads included) times out until someone answers
the dialog in Fusion (seen 2026-12-01).
The bridge cannot answer it, and the answer decides whether the recovery file
is deleted, so it is a person's call. After a crash, have a person restart
Fusion; do not reopen documents from a script.

### Schematic auto-routing — `NETROUTE` (Insider builds)

Recent Insider builds add `NETROUTE`, a schematic **auto-router by pin
reference** — no more computing wire coordinates to connect pins. Run it from
the schematic command line or through `Electron.run` like any other command.

```
NETROUTE N <num_pins> <ref1> <pin_name1> <ref2> <pin_name2> ... ;   (by pin name)
NETROUTE P <num_pins> <ref1> <pin_num1>  <ref2> <pin_num2>  ... ;   (by pin number)
```

Examples:

```
NETROUTE N 5 U1 GND U2 GND U3 GND U4 GND U5 GND;   # five GND pins, U1–U5
NETROUTE P 3 X1 2 X2 2 X3 2;                        # pin 2 of X1–X3
```

- Connecting a pin to a pin that is already on a named net joins the new pin to
  that net — so "attach D1's cathode to PANEL+" is just
  `NETROUTE N 2 D1 C Q9 D;` when Q9's drain is on PANEL+.
- **Put `SET CONFIRM YES;` in the *same* `Electron.run` string as the
  NETROUTE** — `Electron.run "SET CONFIRM YES;NETROUTE N 2 D1 C Q9 D;"`. A
  separate `SET CONFIRM YES;` call does **not** suppress the *"Merge net
  segment 'N$nn' into net '<NAME>'?"* modal (each NETROUTE then queues one,
  and a human must click Yes on each). The same-string form came from
  Autodesk support and was A/B-verified on 2026-08-26: on the identical
  merge, in the same session, the bare NETROUTE prompted and the same-string
  form ran silent with the merge applied. Both the separate-call gap and the
  hidden-dialog block below are under investigation at Autodesk.
- **The merge modal only fires on a true merge.** Routing a *virgin* pin to a
  pin on a named net attaches it directly — no anonymous segment exists, so
  no prompt, with or without `SET CONFIRM`. The prompt appears only when an
  existing segment (e.g. two previously-wired virgin pins on an auto-named
  `N$nn`) must merge into another net. Don't "verify" confirm behavior with
  2-pin virgin→named routes — they can't prompt, and the silence proves
  nothing.
- **A merge can report failure although it worked** (2707.1.13, through
  `executeCommands`). Merging `N$1` into GND returned status 2 with "Can't
  place junction on junction!", yet both pins read back on GND. Check the
  nets, not the status.
- ⚠️ Even with the same-string workaround, NETROUTE (like MOVE/WIRE/ADD/
  DELETE) leaves the execute channel gated afterward — `Cannot perform
  'script' while a command dialog is open` — until someone clears it in
  Fusion. Two distinct mechanisms (both verified 2026-08-26):
  1. **A real error dialog rendered minimized** — look for a tiny **red X in
     the bottom-right corner of the canvas**; clicking it opens the actual
     error window, and clicking through it releases the gate.
  2. **An armed-tool state after an error-free command** — nothing visible at
     all; a click into the canvas plus **Esc** clears it.
  Batch writes into one script and verify every write out-of-band via
  `electronics_read` (`PinRef`/`Element`) — success messages alone prove
  nothing about what landed.
- ⚠️ **Quote element names in `ADD`.** An unquoted name token that looks like
  a rotation is parsed as one: `ADD R-1206@holla R99 R0 (220 40)` reads `R99`
  as *rotation 99°* → a "Non orthogonal orientations can only be used in a
  board or footprint!" error (minimized, see above), the name is discarded,
  and the part is auto-numbered (`R9`). Quoted works:
  `ADD R-1206@holla 'R99' R0 (220 40)`. Beware the silent coincidence: if the
  requested name happens to be the next free number, the part *appears*
  correctly named and the bug goes unnoticed.
- Pin *names* can be numeric strings (`1`, `2` on connectors/jumpers), so
  option `N` covers those too.

### Switching document tabs (schematic ↔ board)

Every `fusion_mcp_electronics_read` (and the reads behind `bridge.py`) queries
the **active document tab** only. An Electronics design keeps several tabs open
at once (`EcadDesignDocument`, `SchematicDocument`, `BoardDocument`, plus the 3D
`FusionDocument`), and reading schematic entities (Instance, Net, PinRef, Part)
with the board tab active — or board entities (Element, Signal, Smd) with the
schematic active — returns **empty items, not an error**. Activate the right
tab first with an `execute` script:

```python
import adsk.core
def run(_context):
    app = adsk.core.Application.get()
    for i in range(app.documents.count):
        d = app.documents.item(i)
        if 'SchematicDocument' in str(d.objectType):  # or 'BoardDocument'
            d.activate()
            break
```

`Electron.run` commands likewise land in whichever editor is active, so switch
tabs before firing schematic vs. board commands. Screenshots and ULP runs also
follow the active tab.

## Temporary ULP probes

Some Electronics state is only available through the embedded EAGLE runtime. The
same `Electron.run` path can run a temporary ULP that writes a result file on
the Fusion host, then the Fusion-side Python script reads that file back and
prints it into the bridge response.

The files live in the Fusion-side scratch dir, `bridge.fusion_scratch_dir()`:
`C:\tmp` on Windows (and under WSL), `/tmp` on macOS, overridable with
`STEINMETZ_FUSION_TMP` (no quote characters — the path is single-quoted in
EAGLE commands). Current users:

- `src/selection.py` writes a temporary selection ULP there, runs it,
  and reads `steinmetz_selection.txt`. The ULP uses `ingroup(E)`, so it
  sees GROUP-selected board elements, not Fusion's design-selection collection.
- `src/place.py` (when the API's `Board.grid` isn't available) writes
  `steinmetz_grid_main.ulp`, runs it, and reads
  `steinmetz_grid_main.txt`. The ULP prints `B.grid.distance` and
  `B.grid.unitdist`; the placer converts that live main-grid value to
  millimeters on every placement run.

---
*The handshake and write-path recipe were first reverse-engineered in the
sibling Hendley project (`docs/fusion-notes.md`); this is the cleaned-up,
generalized version that `bridge.py` implements.*
