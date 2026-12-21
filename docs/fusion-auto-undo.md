# Fusion Electronics undo warning after AUTO on an imported board

Local draft for Autodesk Insider, 20 December 2026. Windows, Fusion Insider 2707.1.38.

## How to reproduce

1. Start at Home with no open documents. Import the unrouted MAX31865 EAGLE board into a new unsaved document with the Electronics import API. Use a disposable copy.
2. Run `RATSNEST;`, check DRC, and read the live board. This copy has no signal wires or vias, 41 airwires and no active DRC errors.
3. Send `AUTO;` through `EcadDrawing.executeCommands` with stop on error enabled and rollback disabled. Wait for the job report.
4. Observe the modal warning and whether another API call can complete. After dismissing the warning, export a backup, run `RATSNEST;` and DRC again, and export a second EAGLE board.

## Observations

The command reported success (status 0, no messages). Fusion Electronics displayed an unexpected condition warning with a possible corruption advisory. It identified `R:\Electron\EAGLE\src\undo.cpp`, line 968, condition `IsRecording()`. The dialog blocked further API work until dismissed. The same warning appeared again before the scratch document could close.

The router reported 100% on an 8 mil grid and two layers after 46 seconds. After recalculation the board had five GND airwires, 61 active acute-angle errors, 209.833 mm of signal traces and six vias. The remaining GND connections may reflect polygon refill. Their relationship to the undo warning is unknown. We have no confirmation of file corruption.

Expected behavior is a completed command that leaves the editor responsive, with any problems returned to the caller. Please check undo handling when the autorouter completes through the command API.

Local evidence is under `output/routing-offboard/max31865-input.*`. The input board, router report, raw and recalculated exports, and before/after measurements are separate files. Review and remove local paths and document identifiers before sharing any logs.

## Workaround tested

A fresh import of the same MAX31865 file routed via `Application.executeTextCommand('Electron.run "AUTO;"')` without the undo dialog. Recalculating via `Electron.run "RATSNEST;"` also completed. The trace length, six vias, five GND airwires and 61 errors matched the pilot. This makes the discrepancy between the final percentage and live GND connectivity reproducible independently of the warning. The specific cause of the dialog is unconfirmed.
