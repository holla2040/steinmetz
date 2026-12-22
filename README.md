<img src="img/CharlesProteusSteinmetzOlder.png" width="200" align="right" alt="Charles Proteus Steinmetz" />

# Steinmetz

**Automation tools for Autodesk Fusion Electronics, driven over Fusion's local
HTTP bridge.**

Steinmetz reads a *live* Fusion Electronics design and scripts changes back into
it — no plugin to install, no MCP client, just JSON-RPC over HTTP and the EAGLE
command line that hides underneath Fusion Electronics. Read the board, compute
something useful, write it back, verify. That whole loop is functional today;
everything else is a tool built on top of it.

![Atlas-48, a 70 × 60 mm test board with a 48-pin processor, two relays and pin headers on all four edges](img/atlas48-board.jpg)

*Atlas-48, the project's test board: 89 parts on 70 × 60 mm, placed and routed over the
bridge. Exported from Fusion and rendered in Blender.*

## The name

**Charles Proteus Steinmetz** (1865–1923) was the "Wizard of Schenectady" — the
hunchbacked, cigar-chained, four-foot mathematician who fled Prussia as a hunted
socialist, was nearly turned away at Ellis Island, and went on to become the
indispensable genius of General Electric. He gave electrical engineering the
**law of magnetic hysteresis** and the **symbolic (phasor) method** that turned
intractable AC calculus into algebra — the math every EE still learns. Later he
forged artificial lightning in his lab to learn how to tame it.

The story that names this project: a giant generator failed, nobody could fix
it, so GE called Steinmetz. He looked, listened, ran the numbers, and chalked an
**✕** on the casing — *replace the windings there.* It worked. His bill was
$10,000, and when they asked him to itemize it:

> Making chalk mark on generator&nbsp;&nbsp;—&nbsp;&nbsp;**\$1**
> Knowing where to make the mark&nbsp;&nbsp;—&nbsp;&nbsp;**\$9,999**

That is the whole ethos here. The value isn't the action — it's *knowing where
to make the mark.* These tools read the design, find the spot, and make the
change.

## What it does

The fundamental piece is the **bridge**: a verified, plain-HTTP path into a
running Fusion Electronics session, in both directions.

- **Read** the live design — elements and their placement, pad geometry, nets,
  the connectivity graph, package outlines, the board edge. (With a board open,
  the entire EAGLE object model is readable.)
- **Write** it back — Fusion's object API was read-only in the builds this was
  first built on, but the EAGLE command interpreter is reachable over the same
  endpoint via `Electron.run`, so `MOVE` / `ROTATE` / `VALUE` /
  `CHANGE PACKAGE` / `ATTRIBUTE` / `script …` all run headlessly. Fusion
  Insider 2707.0.73 adds setters and a batch command API
  (`EcadDrawing.executeCommands`); Steinmetz uses that when present.

> **The write path is a workaround.** As of **2026-06-30** the Autodesk Fusion
> Electronics API was **read-only** in the production build tested here.
> Driving the EAGLE command line (`.scr` / `Electron.run`) is how Steinmetz
> writes there — a deliberate stopgap. **Fusion Insider 2707.0.73** (tested
> 2026-10-30) adds setters on most `adsk.electron` objects and
> `executeCommands`, which runs the same EAGLE commands with a status per
> command; `src/bridge.py` uses it when present and falls back to
> `Electron.run` otherwise, with no change to the tools built on top. See
> [`docs/fusion-bridge.md`](docs/fusion-bridge.md) → "The command API (Insider
> builds)".

On top of that base, tools get added — placement, swaps, checks, exports. The
first proof of concept is a minimal-airwire **parts placer** that reads a live
board, places the selected parts at short-airwire positions against the frozen
parts, respects package `ComponentExcludeTop`/`ComponentExcludeBottom` placement
regions, and writes the moves back over this bridge — collapsing a fan of long
airwires into short ones, end to end.

The intended placement workflow is anchor-first: manually put the IC or other
reference part where it belongs, leave that anchor **unselected**, then
GROUP-select only the surrounding parts you want Steinmetz to place toward it.
The placer moves exactly the selected parts and treats every unselected part,
including the IC, as frozen context. By default, selected parts that are only on power or
plane nets are listed as not optimized; `--include-nets VCC VSS` makes the
placer count such nets.

[Compare placement strategies](docs/placement-strategies.md) for pin proximity,
routing congestion and pad escape. Preview with `steinmetz place --dry-run`.
For a bypass capacitor, `steinmetz place --dry-run --strategy affinity --only C1 --pair C1=U1`
targets the supply and return pads shared with a fixed U1.

[Watch the Feather placement search](docs/annealing.md) to see simulated
annealing move and rotate 21 parts around fixed mechanical features.
Try `steinmetz place --strategy anneal --dry-run` on a selection, or
[fetch ten more EAGLE test boards](docs/eagle-tests.md).

## The path

```mermaid
flowchart LR
    subgraph host["Windows or macOS"]
        subgraph py["Steinmetz (Python)"]
            bridge["FusionBridge<br/>src/bridge.py"]
            scr["src/scr.py<br/>(.scr writer)"]
        end
        subgraph fusion["Autodesk Fusion · MCP Server enabled"]
            mcp["Fusion HTTP endpoint<br/>127.0.0.1:27182/mcp"]
            eagle["Electronics command<br/>interpreter (EAGLE)"]
            design[("Live design")]
        end
    end

    bridge -- "JSON-RPC POST" --> mcp
    mcp -- "electronics_read → items" --> bridge
    scr -. "writes .scr" .-> bridge
    bridge -- "execute → Electron.run" --> mcp
    mcp --> eagle
    eagle -- "MOVE / CHANGE / VALUE / script" --> design
    design -. "read back to verify" .-> mcp
```

The working loop every tool follows:

```mermaid
flowchart LR
    read["Read<br/>(elements, pads, nets)"] --> compute["Compute<br/>(the tool)"]
    compute --> write["Write back<br/>(EAGLE commands / .scr)"]
    write --> verify["Verify<br/>(re-read)"]
    verify -.-> read
```

## Core pieces

| File | Purpose |
|------|---------|
| `src/bridge.py` | `FusionBridge` — the HTTP handshake, `electronics_read` (auto-paginating), `execute`, and `run_eagle` / `run_eagle_batch` / `run_scr` for the EAGLE write path. |
| `src/scr.py` | Generate `.scr` scripts from EAGLE commands, with the safety rules baked in (terminate every command with `;`, reject injection). |
| `src/board.py` | Read a live board into a structured model — elements, connected pads, nets, packages, component-exclude geometry, outline. The shared "what's on the board" layer. |
| `src/selection.py` | Read the user's live selection over the bridge — GROUP-select parts in Fusion and a ULP (`ingroup()`) captures their refs. The "what's selected" layer. |
| `src/place.py` | **Tool:** minimal-airwire placement of the **selected** parts (everything else frozen) — chooses position and rotation jointly, snaps origins to a live Fusion-derived grid, legalizes against component-exclude regions, writes `ROTATE`/`MOVE`s back, verifies. Methodology + before/after: [docs/PLACE.md](docs/PLACE.md). |
| `src/placevec.py` | The placer's numpy engine — the optimization loops, batched (seconds instead of minutes; even `--rotate 1` is tractable). The scalar methods on `Placer` remain the readable spec. How and why: [docs/PLACE-VECTOR.md](docs/PLACE-VECTOR.md). |
| `src/boardapi.py` | What only the object API has (Insider 2707.1.23): Fusion's own airwires, pours per net, routed length, lock state, `Board.runDrc()`, exact pad geometry. Millimetres out; read-only apart from running DRC. |
| `src/drc.py` | **Tool:** `steinmetz drc` — run Fusion's DRC (never with a rules file) and attribute each error to the nearest part. The legality check `place.py` runs after it writes. |
| `src/airwires.py` | **Tool:** `steinmetz airwires` — Fusion's airwires next to the placer's MST model, per net (read-only). |
| `src/route.py` | **Tool:** `steinmetz route` — draw short same-layer airwires with `routeAirWires`, DRC-check each one, take it out again with `RIPUP` if DRC objects. A draw-and-check loop, not a router. |
| `src/report.py` | **Tool:** `steinmetz report` — measured layout quality: airwires, routing completion, routed copper, DRC errors by kind and part. |
| `src/schematic.py` | Schematic edits through the object API: place parts (`Instances.add`), net classes, connect pins by reference (`Nets.addByPins`), open pins, ERC. |
| `src/libsearch.py` | **Tool:** `steinmetz libsearch` — search Fusion's library index (`LibraryManager.search` / SQL views), read-only. |
| `src/export.py` | **Tool:** `steinmetz export status|pdf|cam` — board/schematic PDFs and CAM jobs. Never saves; refuses a CAM export of a board with unsaved changes unless `--allow-stale`. |
| `src/migrate.py` | **Tool:** `steinmetz migrate [--apply]` — move a copy of a design to the library's new part names and footprints, then check every pad and pin. Shows the plan unless `--apply`; never saves. The names come from a map of the `holla` library (`--map` for another). Tried on one copied design so far; parts with more than one symbol are not supported. See [`docs/library-migration.md`](docs/library-migration.md). |
| `src/screenshot.py` | Snapshot the board to a PNG (`WINDOW FIT` + EAGLE `EXPORT IMAGE`) for visual verification; Fusion writes it to its scratch dir (`C:\tmp` on Windows, `/tmp` on macOS, `STEINMETZ_FUSION_TMP` overrides). |
| `src/steinmetz_cli.py` | The `steinmetz` command (`steinmetz read`, `place`, `screenshot`, …) — the Makefile's tasks, cross-platform. |
| `scripts/evaluate_place.py` | Read-only placement evaluator for live-board experiments; computes the candidate and overlap report without writing `MOVE`/`ROTATE` commands. |
| `scripts/make_scratch_design.py` | Build and save a scratch design (schematic, board, naive layout) in a hub project for placement/routing tests. Titles must contain `steinmetz`. |
| `scripts/layout_pipeline.py` | Run place → route on a scratch board with a `report` snapshot between steps; prints them side by side. |
| `tests/` | Offline unit tests (`python -m unittest discover -s tests -t .`): no Fusion needed. A fake bridge compiles every generated Fusion-side script; the routing script's keep/roll-back logic runs against an in-memory fake of the routing API. |
| `scripts/validate_placevec.py` | Read-only spec check (`make validate`): asserts the numpy engine agrees with `Placer`'s scalar methods on randomized states of the live board. |
| `docs/fusion-bridge.md` | The verified handshake + write-path recipe and the gotchas behind every rule. |
| `docs/board-submission.md` | Checklist for sending a board out: design checks, output files, upload. |
| `docs/jlc-placement-check.md` | How to check which way round, and where, JLCPCB will fit each part, in its placement preview, and the results so far. JLC's differences in angle and position are kept per part number in hendley, not drawn into the footprints. |
| `docs/library-migration.md`, `docs/library-migration.json` | What changed in the `holla` library (names, pads, diode direction, origins) and how to move an older design over. |
| `docs/jlcpcb-limits.md`, `docs/pcbway-limits.md` | Board maker limits as ERC, DRC and assembly values for Fusion. The PCBWay page has had no independent check, and its `.dru` lines have not been loaded in Fusion. |
| `docs/component-zero-orientation-*` | Research on which way a footprint should face at 0 degrees: the standards, and what board houses and libraries do. |
| `docs/todo.md`, `docs/autodesk-insider.md` | Open work on the `holla` library, and gaps in the Fusion API to report to Autodesk. |
| `.claude/skills/fusion-library-part/` | Claude Code skill for making and changing library parts. See [Library parts](#library-parts). |
| `examples/` | `read_design.py` (read + summarize), `run_command.py` (prove the write path). |

```python
from bridge import FusionBridge

b = FusionBridge().connect()                       # finds Fusion + handshake, automatic

# read — auto-paginated, never silently truncated
parts = b.electronics_read("electronics.Element", fields=["name", "x", "y", "angle"])

# write — each command terminated with ';', set the unit first
b.run_eagle_batch(["MOVE R7 (44.52 19.42)"], grid="MM")
```

Placement grid snapping uses Fusion's live main grid from a temporary ULP
generated by `src/place.py` at `steinmetz_grid_main.ulp` in Fusion's scratch
dir (`C:\tmp` on Windows, `/tmp` on macOS). The ULP prints
`B.grid.distance` and `B.grid.unitdist` to
`steinmetz_grid_main.txt` there; the placer reads that file back through the
bridge, converts the value to millimeters, and does this on every placement run.
By default, `src/place.py` snaps origins to one tenth of that live main grid,
`--grid` snaps to the full main grid, and `--nogrid` disables snapping. We use
`grid / 10` as the default fine grid because Fusion's Electronics API does not
expose alternate-grid distance/unit settings, and the Fusion ULP runtime
available through the bridge has not provided a reliable alternate-grid value
either.

## Library parts

[`fusion-library-part`](.claude/skills/fusion-library-part/SKILL.md) is a Claude
Code skill. Open this repo in Claude Code and ask for a part, or type
`/fusion-library-part`.

- **New part:** give it a part number and a datasheet. It makes the symbol,
  footprint, device and 3D package, then a test schematic and board with ERC and
  DRC.
- **Existing parts:** it changes name and value text, footprints, device versions
  and 3D models in a library you already have.

The 3D package step needs Windows: the API can't create or move one, so the skill
drives Fusion's window with the mouse. It brings Fusion to the front itself and says
when it takes the mouse and when it is done; keep off the mouse in between. Your own
settings (test project, 3D model folder, board maker limits) go in a file outside the
repo; copy [`local.example.md`](.claude/skills/fusion-library-part/local.example.md).

The library you take parts from must be open in Fusion. If it isn't, placing a part
fails with "The library of the component is not available on this computer".

The tools for existing parts are in the skill's folder and also run by themselves,
from the repo root with the library open in Fusion:

| Tool | Purpose |
|------|---------|
| `library_edit.py` | Check the library, move device versions to another footprint, rename, delete, save. Compares the whole library after every step. |
| `footprint_text.py` | Set the size, font and position of name and value text. `--dry-run` shows the plan. |
| `two_pad_footprint.py` | Draw diode and LED footprints in one layout, cathode on the left, from a JSON file of sizes. |
| `package_model.py` | Draw a 3D model from datasheet sizes in Fusion's open package editor. |
| `model_ui.sh`, `fusion-ui.ps1` | Work Fusion's dialogs for a new 3D model, and search the Content Manager (click, wait 1 s, type; never Ctrl+A). Windows; Git Bash and PowerShell 7. |

```
python .claude/skills/fusion-library-part/library_edit.py --lib LIB check
python .claude/skills/fusion-library-part/footprint_text.py --lib LIB R-0603 --dry-run
```

Of these, only `library_edit.py save` and the 3D model dialogs save anything.

## Quick start

Steinmetz runs natively on the same machine as Fusion — Windows or macOS — with
Python 3.10+. No port-forward, no WSL.

1. In Fusion, enable **Preferences ▸ General ▸ API ▸ "Fusion MCP Server"** and
   open an Electronics document. Fusion then listens on `127.0.0.1:27182`.
2. From this repo (the commands are the same on every platform; only the venv
   path differs — `.venv\Scripts\` on Windows, `.venv/bin/` on macOS):

   ```
   python -m venv .venv
   .venv\Scripts\activate             # macOS: source .venv/bin/activate
   pip install -e .                   # installs `requests`, `numpy` and the `steinmetz` command
   steinmetz read                     # connect + summarize the open design
   steinmetz run-command              # prove the write path (harmless WINDOW FIT)
   steinmetz --help                   # all tasks: selection, place, screenshot, validate
   ```

   Arguments after the task go to the tool (`steinmetz place --only U1
   --rotate 45`). The scripts also run directly (`python src/place.py …`,
   `python examples/read_design.py`) — they put `src/` on the path themselves.
   The `Makefile` remains as a set of aliases for Unix shells.

The last WSL-only version is tagged `wsl-final`.

### Running under WSL2 (legacy)

WSL still works as a fallback: with Fusion on Windows, run the same commands
inside WSL. Mirrored networking needs nothing extra; NAT networking needs a
`netsh` port-forward to the WSL gateway IP (mind the `0.0.0.0` gotcha). Fusion
writes scratch files to `C:\tmp`, which WSL reads at `/mnt/c/tmp`. Details in
[`docs/fusion-bridge.md`](docs/fusion-bridge.md) → "Running under WSL2 (legacy)".

`steinmetz` is the project/repo name; the source is plain modules under `src/`.

## Status

The bridge — read, execute, and the EAGLE `.scr`/command write path — is working
and verified against a live design, and the first real tool (`src/place.py`,
minimal-airwire placement) runs on top of it end to end — a 23-part placement
optimizes in ~2 s on the numpy engine (was ~3.5 min scalar). Next up: swaps,
inventory checks, exports.

The `holla` library (an EAGLE library about 20 years old) has been cleaned up with the
library-part skill on Fusion Insider 2707.1.23. It is at version 908: 413 devices and
610 footprints, with no broken parts. ICs have pin 1 at the upper left, SOTs and
DPAKs at the lower left, diodes their cathode on the left, and footprint origins sit in
the middle of the pads. 244 device versions have a 3D model, up from 163. The
redrawn footprints have been checked in JLCPCB's placement preview with test boards
([results](docs/jlc-placement-check.md)); the open items are in
[`docs/todo.md`](docs/todo.md).

![Every part on this board is from the holla library](img/holla-library-showcase.jpg)

*Every part on this board is from the `holla` library: 244 parts on one 290 × 171 mm board.
Rendered in Fusion, then restaged with AI, which garbled some of the small part
markings.*

## Acknowledgments

[**KiCadRoutingTools**](https://github.com/drandyhaas/KiCadRoutingTools) by
[`drandyhaas`](https://github.com/drandyhaas) was used as a reference to get this
project started.
