# Steinmetz: Nov2026 overnight run on Fusion Electronics API 2707.1.23

Date: 2026-12-01, Fusion `2707.1.23` (Insider), native Windows. Branch `Nov2026`, not pushed.

**Status in one paragraph.** The baseline passed, the plan's read-side and new-capability code is written with 79 offline tests, and a first live session measured placement and the routing/rollback primitives on a scratch board. Fusion crashed at 21:56 during another project's script, and since 21:58 it has been blocked by a modal dialog ("Open recovery document instead?", for `temp 3D.f3d`) and answers no call. Nothing could be run in Fusion after the first session, so **most of the new tools have not been run live** (section 2 says exactly which). A last check at 23:01 still timed out. The dialog needs an answer from Craig.

## 1. What was built

| Commit | What |
|---|---|
| `53c5d7c` | `docs/fusion-bridge.md`: removed the stale `Junction.x` setter claim (read-only from 2707.1.23; `Junctions.addByPosition` replaces it). |
| `dd27d61` | `bridge.py`: `run_json` (object-API scripts with a shared prelude, unit helpers, a document-name guard, result taken from the last marker), `active_document`, `api_features`. First tests (`tests/`, stdlib `unittest`, fake bridge that compiles every generated Fusion-side script). |
| `d88c83d` | `schematic.py`: `find_refs`, `add_parts` (`Instances.add`), `add_net_class`, `connect` (`Nets.addByPins`, default or merge policy), `open_pins`, `erc`. `scripts/make_scratch_design.py` builds and saves a scratch design in `tmp`. |
| `1a800f2` | `boardapi.py`: `read_live` (Fusion's airwires, pours per net, routed length, lock/mirror/populate, copper layer numbers), `run_drc`, `read_pad_geometry`. `board.read_board` takes its fallback keepout boxes from real pad geometry (`Package.smds`/`pads`), with the old estimate as fallback. |
| `861f2da` | `drc.py` / `steinmetz drc`: `Board.runDrc()` with no rules file, errors attributed to the nearest part, before/after comparison. |
| `9ec8331` | `place.py`: plane nets from `Signal.polyPours` (replacing the guess in `is_power` when the board has pours), hidden-airwire nets ignored, locked parts frozen up front, Fusion's airwire totals printed next to the MST model, DRC before and after the write with the new errors near moved parts. `--doc` guard, `--no-drc`. The write is still `ROTATE`/`MOVE` through `executeCommands`. `airwires.py` / `steinmetz airwires`: MST model vs Fusion per net. |
| `f1430e7` | `route.py` / `steinmetz route`: draw each short same-layer airwire with `routeAirWires`, `runDrc`, keep it only if DRC reports nothing new, otherwise remove it with a point `RIPUP` per wire and try the next bend style. Rollbacks are confirmed against every signal's routed length; an unconfirmed rollback stops the run. `--ripup NET...` unroutes whole nets and refills pours. |
| `3ed6104` | `report.py` / `steinmetz report`: airwires, routing completion, routed copper, vias, DRC errors by kind and nearest part. `scripts/layout_pipeline.py`: place → straight stubs → bend styles with a report snapshot between steps. |
| `c16854b` | `libsearch.py` / `steinmetz libsearch` (read-only `LibraryManager.search` / SQL). `export.py` / `steinmetz export status|pdf|cam`: never saves; a CAM export of a board with unsaved changes is refused unless `--allow-stale`. |
| `36875b6` | The six new tasks registered in `steinmetz_cli.py` and `pyproject.toml`. |
| `ecf6cae` | `route.route_rounds`: re-read and re-plan between rounds, because routing one connection changes the net's remaining airwires. |
| `9e424c6`, and the commit that carries this report | Docs: "The object API on Insider 2707.1.23" in `docs/fusion-bridge.md`, dialog-log entries, README table, DRC step in `docs/tighten-placement.md`. |
| `4ecdb20` | Tests for the Fusion airwire and DRC lines `place.py` prints. |
| `8115d0f` | `route.plan_paths` / `steinmetz route --paths FILE`: explicit paths with layer changes, drawn with `SignalRouting.route(RouteInput)`, same DRC check and rollback (vias by `Via.deleteMe`). |

Commit trailers name the model that did the work (`Claude Fable 5.2`), as this session's harness requires; `NOV2026-RUN.md` asks for `Claude Opus 5.5`. The session link is the one the run file gives.

`CLAUDE.md` was **not** edited (an agent may not change it). It is now out of date in two places: "There is no automated test suite" (there is: `python -m unittest discover -s tests -t .`), and the architecture list lacks the new modules (the README table has them).

## 2. What was verified live, and how

One Fusion session, 21:47–21:52, about 45 `fusion_mcp_execute` calls, no dialog, a script accepted after every step. Scratch design **`steinmetz-nov2026-a`** in project `tmp` (13 parts, 8 nets, 40 × 25 mm, 2 layers), built by `make_scratch_design.py`.

### 2.1 Verified

| What | How | Result |
|---|---|---|
| New design → schematic → board → save, unattended | `scripts/make_scratch_design.py --title steinmetz-nov2026-a` | 11.8 s total: design tab 0.48 s, schematic tab 2.05 s, 13 parts + 2 classes + 8 nets 1.02 s (0 failed, 0 pin mismatches, 0 open pins), board tab 3.17 s, elements 1.06 s later, outline + layout + `saveAs` 3.74 s. 26 airwires. |
| `schematic.py` (`find_refs`, `add_parts`, `add_net_class`, `connect`) | Used by the build above; `connect` reads every pin's net back | All 13 parts and 8 nets as requested |
| `bridge.run_json`, `active_document`, document guard | Used by every call above | Worked |
| Baseline: the six existing tasks on 2707.1.23 | Each run on the scratch board, then a script call | `read` 0.29 s exit 0; `run-command` exit 0 (`WINDOW FIT;` status 0); `selection` exit 1 with "Nothing in the group" (correct: nothing was grouped); `screenshot` exit 0; `validate --only R1 R2 C4` ALL PASS in 2.5 s; `place` with nothing selected exit 0. Channel open after each. **No breakage; no fix was needed.** |
| `place --only "C*" "R*" D1` (the placer as it was **before** this run's changes) | Wrote 3 `ROTATE` + 7 `MOVE` through `executeCommands`, re-read | Model airwire 118.1 → 48.4 mm (−59 %), crossings 9 → 2, 7 parts moved, 3 rotated, 7/7 landed within 0.05 mm, pad-position check passed, 2.3 s. Live DRC refused none of the moves. `C2` and `C3` did not move: they touch only `GND` and `3V3`, which the placer ignores. |
| Fusion's airwires after that placement | `Board.airWires` in a script | 26 airwires, all with both ends connecting on layer 1; shortest: `LED_A` 1.27 mm, `DISCH` 1.65, `THR` 1.85, `CV` 1.99, `OUT` 2.04 |
| `routeAirWires`, straight | `LED_A R3.2–D1.A` (1.27 mm) and `THR C4.1–R2.1` (1.85 mm) | One wire each at the class width 0.25 mm; airwires 26 → 25; the error list held airwire entries only (no DRC error) |
| `routeAirWires`, horizontal-then-vertical, through an IC | `THR U2.2–C4.1` (4.3 mm) | Two wires; **2 live "Overlap" errors** on layer 1 at (23.9, 11.365) and (23.9, 10.095), present before `runDrc()` was called. The route crossed two other pads of `U2`: Fusion drew it without objection. |
| Rollback by point `RIPUP` | `RIPUP (23.4875mm 12.6350mm);` then `RIPUP (23.9000mm 10.5175mm);` | Each removed exactly one wire; both overlap errors gone; error count back to the 25 airwires |
| `Wire.deleteMe()` | On a routed wire | Refused: `RuntimeError: 3 : The wire belongs to a signal of a board that is linked to a schematic and cannot be deleted; change the connection in the schematic instead.` |
| `UNDO;` after a DRC run | route, `runDrc()`, `UNDO;` | The wire stayed and `Board.checked` went back to `False`: **`runDrc()` is itself an undo step**, so counting `UNDO;`s is not a safe rollback |
| `RIPUP <net>;` | `RIPUP THR;`, `RIPUP LED_A;` | Status 0, signals unrouted |

Three new facts for the probe file:

1. **`runDrc()` adds an undo step** (the probe had not checked this).
2. **`RIPUP (x y);` removes exactly the wire under the point**, which gives a per-wire rollback where `Wire.deleteMe()` is refused.
3. **After a `RIPUP`, `Signal.wires` still lists one deleted wire**: `count` is 1, `isValid` is `False`, and reading `layer` raises `RuntimeError: 3 : This wire was deleted.` It moved from `THR` to `CV` when `CV` was ripped up next. `Signal.totalLength` is correct (0). Bug-report candidate.

### 2.2 Written and unit-tested, but not run in Fusion

Everything below was written after the first session and could not be run once Fusion was blocked. The Fusion-side scripts compile and use member names checked against the docstring dump, and the logic is covered by the offline tests, but **none of it has touched Fusion**:

- `boardapi.read_live`, `run_drc`, `read_pad_geometry`; the pad-geometry path in `read_board` (including whether `Package.smds` coordinates are package-local, which the code assumes)
- `steinmetz drc`, `airwires`, `report`, `route` (as tools; their primitives are in 2.1), `route --paths`, `route --ripup`, `libsearch`, `export`
- the new output of `place.py` (pours, locked parts, Fusion airwire lines, DRC lines)
- `scripts/layout_pipeline.py`, `schematic.erc`, `schematic.open_pins`, `bridge.api_features`

**So there is no measured placement → route → DRC table yet.** The numbers that exist are the placement result and the hand-run routing probes in 2.1.

## 3. Tests

`python -m unittest discover -s tests -t .` (stdlib only; `pytest` is not installed in the venv and was not added): **79 tests, all pass**, 0.05 s, no Fusion needed.

- `test_bridge`: `run_json` marker handling, the document guard, the prelude's unit helpers run against a stub `adsk`.
- `test_place`: `is_power` with and without pour data; hidden nets; locked parts frozen; the Fusion airwire and DRC lines `place.py` prints.
- `test_drc`, `test_airwires`, `test_report`, `test_board`: attribution, before/after error comparison, MST vs airwires, report numbers, pad boxes, API-read fallback.
- `test_route`: planning; the **real Fusion-side routing script** run against an in-memory fake of the routing API (`tests/fake_fusion.py`): kept routes, rollback and pour refill, next bend style after a rollback, pre-existing and approved errors, refused routes, an unconfirmed rollback stopping the run, stale and duplicated plan entries, paths with vias, re-planning rounds.
- `test_schematic`, `test_export_libsearch`, `test_cli`: generated scripts, the CAM refusal on unsaved changes, "nothing ever saves", every CLI task packaged.

The existing live check `steinmetz validate` passed (ALL PASS) before the pad-geometry change. It has not been re-run since, and that change alters the fallback keepout boxes, so **re-run `steinmetz validate` before relying on placement legality.**

## 4. Failures and blocks

| Time | Call | Symptom |
|---|---|---|
| 21:56 | (ThomsonLint's diagnostic script, not steinmetz) | Fusion crashed. ThomsonLint restarted it at 21:57. |
| 21:58 | (ThomsonLint) `app.documents.open(<tmp/temp project>)` to restore the tabs | Fusion raised the modal **"Open recovery document instead?"** for `temp 3D.f3d` ("If you do not open the recovery document, it will be deleted"). Details in `C:\Users\holla\fusion\FUSION-BLOCKED.md`. |
| 22:02:22 | steinmetz: `app.documents.open(<DataFile 'steinmetz-nov2026-a' .fprj>, True)` through `fusion_mcp_execute` (the lock was free; I did not know about the dialog) | Never returned: `requests.exceptions.ReadTimeout: HTTPConnectionPool(host='127.0.0.1', port=27182): Read timed out. (read timeout=180)` |
| 22:05:40 | `fusion_mcp_read {queryType: activeCommand}`, then a one-line `fusion_mcp_execute` | Both `ReadTimeout` at 25 s |
| 22:06 | Listing the windows of `Fusion360.exe` (pid 28524, `Responding: True`) | The "Open recovery document instead?" window, plus a "Fusion Error Report" window from `cer_dialog.exe` |
| 23:01:13 | One check under the lock: `active_document()` with a 15 s timeout | `ReadTimeout`. The "Fusion Error Report" window was still open; I did not list Fusion's other windows again. Lock released at 23:01:28. |

The dialog was already open when my 22:02 call went in, so that call did not cause the block; it queued behind it. Whether it runs when the dialog is answered is unknown: **`steinmetz-nov2026-a` may open by itself at that point** (it is a saved scratch design in `tmp`; close it without saving).

What I did: logged it (`docs/fusion-mcp-dialog-log.md`), released the lock at 22:07, did not answer either dialog, did not kill or restart Fusion, and did no further live work.

**To clear it, Craig answers the dialog.** The answer decides whether the recovery file of `temp 3D.f3d` is kept or deleted, which is why no agent answered it.

The scratch design was modified through the bridge and closed with `close(False)` at 21:52, before the crash. It may have recovery data of its own, so the same prompt can appear when it is opened; build a fresh design instead (`scripts/make_scratch_design.py`, 12 s).

No other failure. No test fails.

## 5. Plan items not done

| Item | Why |
|---|---|
| Live run of everything in 2.2; the placement → route → DRC table | Fusion blocked from 21:58 |
| E1/E2 (targeted verify, single in-Fusion snapshot) | Not justified: `read_board` takes 0.16–0.3 s. The plan made these conditional on timing. |
| E3 (setters for the placer's write) | Left on `executeCommands` as the plan and the task say. The probe adds a reason: setters bypass live DRC and cost three undo steps a part. |
| A6 (non-rectangular outline, cutouts) | Not a 1.23 item; not started |
| F6 (hide ignored nets' airwires for screenshots, lock after placing, 3D check) | Optional in the plan; the 3D check is unsafe on this build (`get3dPcbDesign(False)` crashes the handler without a 3D PCB) |
| Routing with layer changes chosen by the tool | Only given paths (`--paths`) change layers. Choosing via positions is a router's job; see section 7. |
| Part swaps (`CHANGE PACKAGE` / `REPLACE`) | Depends on the inventory decision below |
| Updating `CLAUDE.md` | Not mine to edit; see section 1 |

## 6. Decisions waiting on Craig

**D1. Should `steinmetz export cam` be allowed to save the board?** Fusion exports the saved file and does not warn about unsaved changes.

- Built now, as the non-decision: never saves; refuses when there are unsaved changes; `--allow-stale` exports the last saved version and labels it.
- Design if saving is wanted: a `--save` flag (off by default) that calls `Document.save('<comment>')` on the board document, which saves design, schematic and board together (2 s, no dialog, measured by the probe), only after `steinmetz drc` reports no new active errors, then exports and checks `isModified == False`. Add a `--save-comment`. Refuse `--save` unless `--doc` names the document.
- **Recommendation: keep "never save" as the default and add the explicit `--save` flag.** A save from a tool is a version in the hub; it should be a visible choice on the command line, not a side effect.

**D2. Inventory checks and swap candidates: steinmetz or hendley?** `LibraryManager` can say whether each part's library still has it, whether an update is available and whether the package has a 3D model, and list same-package alternatives.

- Built now: only the generic, read-only `steinmetz libsearch`.
- Design: a `parts_audit(bridge)` that walks `Schematic.parts` (device set, device, `Part.attributes`), queries `components_v1` / `libraries_v1` (`update_available`) / `packages_v1` (`has_3d_model`) per part, and returns rows; the swap itself stays a `CHANGE PACKAGE` / `REPLACE` command.
- **Recommendation: hendley owns the audit** (it already resolves parts, LCSC/MPN and the AVL, and the library index has no `LCSC` attribute, so the check needs hendley's data anyway). Steinmetz keeps the geometric half: given a swap hendley has decided on, apply the package change and re-place/re-check the part. If hendley wants the library queries, `libsearch.search` / `query` can be imported or copied.

**D3. DRC after placement: warn or block?** `place.py` now runs DRC after writing and prints the new errors. It does not roll back or exit non-zero.
- **Recommendation: keep it a warning by default, add `--strict`** that exits 1 when the placement introduced errors, for use in loops. Rolling back a placement is possible (`executeCommands` with the inverse moves) but should not be automatic.

**D4. `runDrc(rulesFile)` on real designs.** Not used anywhere; `drc.py` has no option for it because the file replaces the board's rules. **Recommendation: leave it out** until there is a house `.dru` and a wish to enforce it.

**D5. Should steinmetz own schematic edits?** `schematic.py` exists because the scratch-design builder needs it and the task asked for it. It is a library module with no CLI task. **Recommendation: keep it as a library for now**; decide on a task once the next design shows what an agent actually asks for.

**D6. Write-back to real designs.** `route` and `place` accept `--doc NAME` but do not require it. **Recommendation: make `--doc` mandatory for `route`** (it draws copper), keep it optional for `place`.

## 7. How ready is the API for agentic placement and routing?

**Placement: ready.** Measured tonight: reads in 0.3 s, a 9-part placement computed and written in 2.3 s, verified by pad position, no dialog. Fusion's airwires are live and equal the placer's MST on an unrouted board (probe), so the placer's objective is the right one. `runDrc()` gives a legality check in tens of milliseconds. The gaps are the old ones: selection still needs the ULP, Ignore Violators has no API, and DRC errors carry no part names (handled by position).

**Routing: the API draws, it does not route.** Every `route…` call accepts a path through other nets' pads. Tonight's direct evidence: one of three hand-run routes went through two IC pads and was accepted. What makes it usable is that the check and the undo are cheap and exact: live errors appear immediately, `runDrc()` takes about 0.03 s, and a point `RIPUP` removes one wire. `steinmetz route` is built on exactly that loop. How far it gets on a real board (what share of connections straight and bend-style routes complete) is **not measured**; the probe's own DRC-clean board needed 15 hand-planned routes with 14 vias for 8 nets, which says that simple same-layer routes alone will not finish a board.

**Schematic capture: ready** (13 parts and 8 nets in 1.0 s, correct by read-back, no prompt).

**Unattended operation: fragile.** One crash plus one recovery prompt stopped three agents for the night. The bridge cannot answer a Fusion dialog, and this one decides whether a recovery file is deleted.

### What steinmetz should do next for the upcoming design

1. **Once the dialog is answered, run the live batch.** `scripts/make_scratch_design.py --title steinmetz-<x>` then `scripts/layout_pipeline.py --doc steinmetz-<x> --only "C*" "R*" D1 --json out.json` gives the placement → stubs → bends → DRC table in about a minute. Then `steinmetz validate`, `airwires`, `drc`, `report`, `export`, `libsearch` once each. Fix what the first live run of 2.2 shows.
2. **Use the placer as the agent's placement step** with anchors placed first (connectors, ICs), then `place --only` for the passives, then `steinmetz drc` and `report` as the acceptance check. Passives that touch only plane nets are not moved (seen with `C2`/`C3`): give decoupling capacitors a rule (nearest supply pin of their IC) before relying on this.
3. **Let the agent plan routes and use `route --paths` as its hands.** The agent supplies points and layer changes per net; the tool draws, checks with DRC, keeps or removes, and returns the error positions. Run `steinmetz route` first to take the short stubs off the table.
4. **Decide D1–D6**, D6 first if routing is going to touch a real design.
5. **After a Fusion crash, expect the recovery prompt on the next `documents.open`** and have a person present for the restart; agents should build scratch designs fresh instead of reopening documents from the crashed session.
6. Report to Autodesk: the stale wire in `Signal.wires` after `RIPUP`; `runDrc()` consuming an undo step; the recovery prompt blocking the MCP server; plus the probe's list.

## Live checks, 2026-12-02 (after the dialog was cleared)

Run from the main session, scratch design `steinmetz-live-b` in `tmp` (closed afterwards without saving the pipeline's changes).

- `scripts/make_scratch_design.py --title steinmetz-live-b`: PASS, 13 parts, 8 nets, 26 airwires, saved, 11.7 s.
- `scripts/layout_pipeline.py --only "C*" "R*" D1`: first run crashed decoding the placer's cp1252 output (`·`). Fixed in `72f919b` (`PYTHONIOENCODING=utf-8`). Re-run measured:
  - **Placement:** 6 parts moved and 4 rotated, but only **3/6 verified within 0.05 mm**; pad positions disagree with the board for **C4, C5, R1** ("rotate/move transform may not match Fusion"). Not yet investigated. Fusion's signal-net airwire length went 48.5 → 49.1 mm, while the model predicted 47.8 mm.
  - **Routing:** the stubs round kept 7 of 13, with 6 DRC rollbacks. Routing completion reached 54.5 % of signal nets and 26.9 % of all nets, with 18.5 mm of copper and 0 DRC errors.
  - **Bends:** 0 of 1 kept, then **STOPPED**. The rollback of GND (C1.2–U1.1) didn't restore the routed lengths: both `RIPUP` commands returned status 0, but one wire (0.2 mm) stayed. Point-`RIPUP` rollback isn't reliable for bend routes.
- `steinmetz airwires`: works. 3V3 is the one unrouted net where Fusion and the MST model differ (52.07 vs 50.32 mm).
- `steinmetz validate --only "C*" "R*" D1`: **3 failures** (`fits` R0/R90, `fits_rows` on 70024). The same 3 failures occur on `main` on the same board, so they predate this branch.
- Not run: `drc`, `report`, `libsearch` and `export` as standalone tasks. The pipeline already exercised DRC.

Tests: 79 pass (`python -m unittest discover -s tests -t .`).

### Fixed after the live checks (2026-12-02)

- **Placement landing off target: fixed (`8f23585`).** Cause: after the restart Fusion was in **Push Violators** mode. A MOVE through a neighbour is deflected there and still reports status 0. Replaying the failing batch reproduced C4/C5/R1 at exactly the same wrong positions; in Ignore mode all parts land. `place.py` now reads the mode, switches to Ignore for its moves and restores the user's mode. On a fresh board in Push mode: 7/7 landed, pad check passed, mode restored to Push.
- **Bend rollback leaving a wire: fixed (`e84fbc1`).** Cause: a point `RIPUP` over a pad picks the pad, reports status 0 and removes nothing. The bend route's 0.2 mm jog had its midpoint on C1's pad. Rollback now rips each wire at its midpoint, then its quarter points and ends, until `Wire.isValid` is false. Pipeline on a fresh board: 63 rollbacks, none failed, bends kept 6, routing **26.9 % → 53.8 % of all nets** (63.6 % of signal nets), 0 DRC errors.
- **Found while debugging: Fusion's script output leak (`8f23585`).** The MCP server wraps `sys.stdout` once per call and never unwraps it. The chain grows by one per call, and after enough output every script returns an empty message (this is what blocked the agents last night). `execute()` now keeps the chain one deep; verified live.
- Not reproduced: the earlier `Fusion and the model differ` airwire note. After the placement fix, Fusion's airwire length matched the model exactly (43.2 mm) on one run.
