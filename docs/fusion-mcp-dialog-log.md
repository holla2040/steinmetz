# Fusion MCP: log of dialogs and blocked states that needed a human

A running record of every time work driven through Fusion's MCP server stopped
until a person clicked or pressed a key in Fusion. It covers all three projects
that use the bridge (steinmetz, hendley, ThomsonLint). The purpose is evidence
for the Fusion Insider group: how often it happens, on which build, after which
command, and what cleared it.

The original report, with six incidents from 2026-08-25, is
[`fusion-mcp-blocking-dialog-bug-report.md`](fusion-mcp-blocking-dialog-bug-report.md).
This file continues from there.

## What counts

Log it when any of these happens:

- `fusion_mcp_execute` is refused with "Cannot perform 'script' while a command
  dialog is open", whether or not a dialog is visible.
- A visible dialog or prompt appears that the script cannot answer (confirm,
  overwrite, merge, error modal).
- The bridge stops answering, or reads come back empty, until someone acts in
  Fusion or the MCP server is toggled.

Also log sessions where it did not happen, as one summary row, so the rate can
be worked out.

## How to add an entry

Add one row per incident, newest last. Record what was observed, not a guess at
the cause. If a field is unknown, write "unknown".

| Field | What to write |
|---|---|
| Date/time | Local time of the incident |
| Fusion build | `app.version` as reported over the bridge |
| Project / tool | Which repo and script |
| Write path | `executeCommands` (command API) or `Electron.run` (legacy), or "read only" |
| Editor | Schematic, board or library tab |
| Last command(s) | The exact command or batch sent just before the block |
| Symptom | The exact error text, or what stopped responding |
| Visible? | Whether anything was visible in Fusion, and its text if so |
| Cleared by | Esc, a button click, toggling the MCP server, restarting Fusion |
| Time lost | Roughly how long work was stopped |

## Incidents

| Date/time | Fusion build | Project / tool | Write path | Editor | Last command(s) | Symptom | Visible? | Cleared by | Time lost |
|---|---|---|---|---|---|---|---|---|---|
| 2026-11-24, first run after a Windows restart | 2707.1.13 | steinmetz `steinmetz validate --only R9 R13` had just finished (ALL PASS); the block was found by the next script call | `executeCommands` for the earlier steps; `validate` itself is read only | Board (`temp brd`) | In order, each preceded by a script that activates `temp brd`: `steinmetz read`, `run-command` (`WINDOW FIT;`), `screenshot` twice (`WINDOW FIT;`, `EXPORT IMAGE 'C:/tmp/steinmetz_view.png' 150;`), `validate --only R9 R13`. All five exited 0. | Every following `fusion_mcp_execute` refused: "Cannot perform 'script' while a command dialog is open. Close the active dialog and retry." `electronics_read` kept working (ThomsonLint's board export still succeeded). hendley's `EDIT .S1;` and ThomsonLint's schematic and image exports were refused. | Yes: the owner reported an "Unroute" dialog open in Fusion. The owner did nothing in Fusion to open it; it appeared on its own. Which bridge call opened it is not yet isolated. | The owner closed the dialog by hand | A few minutes; three tools' runs failed and had to be repeated |
| 2026-12-01 21:58 (found by steinmetz at 22:02) | 2707.1.23 | ThomsonLint restored the tabs after a crash; steinmetz then called into the blocked server | object API through `fusion_mcp_execute` | None active: Fusion had crashed at 21:56 during a ThomsonLint diagnostic script and was restarted at 21:57 | 21:58, ThomsonLint: `app.documents.open(<tmp/temp project>)`. 22:02, steinmetz: `app.documents.open(<DataFile 'steinmetz-nov2026-a' .fprj in project tmp>, True)`. | The steinmetz call never returned: `requests` read timeout after 180 s. After that `fusion_mcp_read {queryType: activeCommand}` and `fusion_mcp_execute` timed out at 25 s, and again at 23:01 (15 s). `Fusion360.exe` reported `Responding: True`. | Yes: a modal window "Open recovery document instead?" for `temp 3D.f3d` ("If you do not open the recovery document, it will be deleted"), found by listing the process's windows. A separate "Fusion Error Report" window (`cer_dialog.exe`) from the crash was also open. | Not cleared by any agent: the answer decides whether a recovery file is deleted. Still open at 23:01. | All Fusion work of all three projects stopped from 21:58 |
| 2026-12-15, evening | 2707.1.23 | steinmetz, `fusion-library-part` skill, 3D package by UI automation | read only: `active_document` | 3D package editor | In the window: Finish, then Save on "Unsaved changes". Then the API read. | The read timed out after 30 s. | Yes: a small dialog, "Description:", with Cancel and Ok | Clicking Ok, by UI automation | under 2 min |

## Sessions with no incident

| Date | Fusion build | Project | Write path | What ran | Blocks |
|---|---|---|---|---|---|
| 2026-11-24 | 2707.1.13 | steinmetz, native Windows | `executeCommands` | About seven execute batches on the board tab of a scratch design: two `place.py` runs (`MOVE`, `ROTATE`), one test `MOVE`, three `WINDOW FIT`, two `EXPORT IMAGE` (the second over an existing file). Three of the commands were refused by live DRC with a status and message, which is a normal result, not a block. | 0 |
| 2026-11-24 | 2707.1.13 | steinmetz, native Windows | `executeCommands`, plus two ULP `RUN`s through `Electron.run` | 29 execute calls with the board tab of a scratch design active: 9 guard scripts, 5 `WINDOW FIT`, 4 `EXPORT IMAGE` (three over an existing file), `RUN` of the selection ULP and of the grid ULP, the rest probes and reads. No `MOVE` or `ROTATE`. | 0 |
| 2026-11-24 | 2707.1.13 | ThomsonLint, native Windows | exporter's own (not counted per call) | `fusion_bridge.py ping`, then `fusion_export.py` `sch`, `brd` and `images` on a scratch design: schematic and board reads with tab switches, one schematic image and six board layer images (`EXPORT IMAGE`, layer `DISPLAY` changes). | 0 |
| 2026-11-24 | 2707.1.13 | hendley, native Windows | read only, plus the board-context switch | `hendley pcba --no-verify` on a scratch design: 33 parts read from the schematic, switch to the board, 33 placements read. A script call straight afterwards was accepted. | 0 |
| 2026-11-24, after the incident above | 2707.1.13 | steinmetz, ThomsonLint, hendley, native Windows | `executeCommands` and read only | Attempt to reproduce: the same steinmetz steps one at a time (`validate`, `read`, `run-command`, `screenshot`, `validate`) with a script probe after each, then ThomsonLint `sch`, `brd`, `images` and hendley `pcba --no-verify`. The probe reported `ui.activeCommand` as empty at first and `Electron::Group` after `WINDOW FIT;`, and the channel stayed open throughout. | 0 (the Unroute dialog did not come back) |
| 2026-11-24 15:22 | 2707.1.13 | steinmetz bridge, native Windows, schematic write test | `executeCommands` | Schematic tab of a scratch design, six batches with a script probe after each: `ADD R-0603@holla 'R90' R0 (243.84 190.50);`, a second `ADD` ('R91'), `VALUE` x2, `NETROUTE N 2 R90 1 R91 1;` (two unconnected pins), `NETROUTE N 2 R90 2 R1 2;` (pin to named net 5V0), `SET CONFIRM YES; NETROUTE N 2 R91 1 R2 1;` (a true merge of `N$1` into GND). Every readback matched. `ui.activeCommand` was empty after every batch. | 0 |
| 2026-11-24 15:22 | 2707.1.13 | same test, parts R92/R93 | `Electron.run` (legacy, forced) | The same six batches. Every readback matched, including the merge of `N$4` into GND with no prompt. | 0 |
| 2026-11-24 | 2707.1.13 | hendley app Refresh (`/api/intake`), native Windows | read only, plus view changes and `EXPORT IMAGE` | One full Refresh of a scratch design: schematic read, a sheet image, the switch to the board, a board image and per-part crops, 37 placements read. It took 27 s and completed. | 0 |
| 2026-12-01 21:47-21:52 | 2707.1.23 | steinmetz, native Windows, Nov2026 overnight run | object API and `executeCommands`, plus one ULP `RUN` through `Electron.run` | About 45 execute calls. Created a design, schematic and board with the three command definitions (`NewElectronDesignDocumentCommand`, `NewElectronSchDocumentCommand`, `SwitchPcbDocCmd`); `Instances.add` x13, `Classes.add`, `Nets.addByPins` x8; outline, element setters, `saveAs` into project `tmp`. Then on the board tab: `steinmetz read`, `run-command`, `selection` (ULP `RUN`), `screenshot` x2, `validate`, `place` (nothing selected), `place --only` (3 `ROTATE` + 7 `MOVE`, all accepted), `routeAirWires` x5, `runDrc` x2, `UNDO;`, `RIPUP (x y);` x5, `RIPUP <name>;` x2, `RATSNEST;`, `close(False)` x3, `activate`. A script was accepted after every step. | 0 |
| 2026-12-15 | 2707.1.23 | steinmetz, native Windows, `fusion-library-part` skill preflight | object API and `executeCommands`, library editor | In an unsaved throwaway library made with `NewElectronLbrDocumentCommand`: `packages.add('SZA', '')`, then three batches. A: `SET CONFIRM YES; EDIT 'SZA.pac'; GRID MM; LAYER 1; SMD 0.80mm 0.26mm -0 R0 '1' (-2.45mm 1.75mm);` (0.7 s, pad read back 0.80 x 0.26 mm on layer 1). B: `SET CONFIRM YES; EDIT 'SZB.pac';` (0.1 s, created; status 1, "Create new footprint 'SZB'?"). C: `SET CONFIRM YES; EDIT 'SZA.pac'; REMOVE 'SZB.pac';` (0.2 s, removed; status 1, "Remove Footprint SZB.pac?"). Closed with `close(False)`. | 0 |

## Notes for the Insider report

- **The August blocks did not recur on 2707.1.13 for the same commands.** In
  the 2026-08-25 session nearly every schematic or board write batch left the
  channel refused until Esc. On 2026-11-24, twelve schematic write batches
  (`ADD`, `VALUE`, `NETROUTE`, on both write paths) and the board `MOVE` /
  `ROTATE` batches left it open every time. This is one short session on one
  scratch design, not proof of a fix.
- **A merge reports failure although it worked.** Through `executeCommands`,
  `NETROUTE N 2 R91 1 R2 1;` (merging `N$1` into GND, after `SET CONFIRM YES;`
  in the same batch) returned status 2 with the message "Can't place junction
  on junction!", yet the readback showed both pins on GND. A caller that
  trusts the status would treat a successful merge as failed.

- The 2026-11-24 Unroute dialog appeared during the first run after a Windows
  restart and a fresh Fusion start, with no unroute command sent and nobody
  touching Fusion. Repeating the same steps minutes later did not bring it
  back, so the trigger is not known.

- The 2026-08-25 incidents were all on the `Electron.run` path. The 2026-11-24
  session used `executeCommands` and saw no block, but it was short and
  board-only. That is too little to say the problem is fixed on the command
  API; schematic commands (`ADD`, `NETROUTE`, `VALUE`) have not been re-run.

- **2026-12-01: a crash-recovery prompt blocks the whole server.** Opening a
  document over the bridge after a crash raised "Open recovery document
  instead?" and the MCP server stopped answering everything, reads included.
  Request for Autodesk: an option on `documents.open` to decline or defer
  recovery, or have the server fail the call instead of waiting on a modal
  dialog.
