# Board submission checklist

From the old EAGLE checklist, brought up to date 2026-12-16 for Fusion Electronics, steinmetz and hendley. Work down it once per release.
Limits are in [`jlcpcb-limits.md`](jlcpcb-limits.md) and [`pcbway-limits.md`](pcbway-limits.md). Those pages win if this one disagrees.

## 1. Check the design

- [ ] **Version and rev:** update them on sheet 1 of the schematic, on the board's silkscreen and in `readme.txt`. All three must match.
- [ ] **Old boards:** if the design was made before `holla` version 797, read [`library-migration.md`](library-migration.md) before updating the library.
      Never mix old and new diodes without checking each one.
- [ ] **ERC:** 0 errors, every warning read.
- [ ] **Copper pours filled.** A library update empties them.
- [ ] **DRC:** `steinmetz drc`, on the maker's rules, not Fusion's defaults. 0 errors and 0 airwires.
- [ ] **Connectors:** print the board layout at 1:1 and lay the real connectors on it. Check placement, pin 1 and which way each one faces.
- [ ] **Diodes and LEDs:** `+` at the anode, bar at the cathode. The redrawn footprints have both. Add a `+` by hand to any that don't.
- [ ] **ICs:** pin 1 marked, and visible with the part fitted.
- [ ] **Names:** every reference readable, on no pad, and next to its own part.
- [ ] **Look at the 3D view.**
- [ ] **Save.** Gerbers come from the saved file. Unsaved changes are left out without a warning.

## 2. Make the files

- [ ] **Gerbers and drill.** Either way works:
  - *By hand:* run the CAM preview, check every reference, then export the outputs.
  - *By script:* `steinmetz export cam --out DIR --cam-job FILE.cam`. It refuses a board with unsaved changes. The job file must be in Fusion's
    newer format: the old `jlcpcb_2_layer_v72.cam` fails with "illegal number". Fusion's own `example_2_layer.cam` works.
- [ ] **Open the Gerbers in a viewer.** Check the outline, both mask layers, the silkscreen and the holes.
- [ ] **BOM and placement file:** `hendley pcba`, with the board as the active tab. It writes `bom.csv` and `cpl.csv` to `~/tmp/hendley_output`, checks stock and
      applies the rotation corrections. It replaces the old steps: exporting the BOM, changing `;` to `,` and cutting the columns down.
  - The BOM has four columns: `Comment, Designator, Footprint, JLCPCB Part #`, for example `0.1u, "C1,C5", C-0603, C14663`.
  - Every fitted part needs an `LCSC` attribute. Set `DNP` on parts that stay off.
  - Read its warnings. Fix low stock before ordering.
- [ ] **PDFs:** `steinmetz export pdf --out DIR` writes the board and the schematic. Keep the schematic tab open.
- [ ] **`.sch` and `.brd`:** export both from Fusion.

## 3. Write `readme.txt`

Board name, version, rev and date, what is in the zip, layers, thickness, and where the fiducials are. Take the fiducial positions from the board
(the old `grep fid[1-2] *.brd` still works on the exported `.brd`). Two fiducials were enough before; JLC Standard assembly wants three or four, not symmetrical.

```
NAME  v0.0  YYMMDD
2 layers, 1.6 mm, WIDTH x HEIGHT mm

NAME-v0.0-YYMMDD-gerber.zip   Gerbers and drill
bom.csv                       bill of materials
cpl.csv                       placement, mm
NAME_sch.pdf, NAME_brd.pdf    drawings

Fiducials, mm from the board origin, top side
FID1  X  Y
FID2  X  Y
FID3  X  Y
```

## 4. Pack the release

- [ ] `NAME-v0.0-YYMMDD-gerber.zip`: Gerbers and drill only. This is the file for the board maker.
- [ ] `NAME-v0.0-YYMMDD-release.zip`: the gerber zip, `readme.txt`, `.sch`, `.brd`, the PDFs and both `.csv` files.
- [ ] Move both zips to `../releases`, and copy the `.sch`, `.brd` and PDFs there too.

## 5. Order at JLCPCB

- [ ] **Upload** the gerber zip, then `bom.csv` and `cpl.csv`.
- [ ] **Board options:** layers, thickness, finish and colour match the readme.
- [ ] **Panelization:** set it. Economic assembly needs no rails or fiducials. Standard needs both.
- [ ] **BOM match:** each line shows the part you meant.
- [ ] **Placement preview:** [`jlc-placement-check.md`](jlc-placement-check.md) shows how to read it.
- [ ] **Diodes and LEDs in the preview:** the cathode band opposite the `+`, on every one.
- [ ] **ICs in the preview:** pin 1 on the board's pin 1 mark.
- [ ] **A part is turned?** Turn it in the preview, then record it in hendley's `data/cpl-rotations/jlcpcb.json` so it's right next time. The file's
      first lines say how. Not for a footprint that is still changing.
- [ ] **JLC's own DFM check:** read every item.
- [ ] **Confirm production file:** choose it when mask, via filling or V-cuts matter.

## 6. After ordering

- [ ] Write the order number and date in the release folder.
- [ ] When the boards arrive, check diode and IC orientation on one board **before powering it.**

## Known traps

- **Old and new diode footprints get different treatment, on purpose.** hendley still turns the old ones (`D-SOD123`, `DO-214AC(SMA)`, `D-SOD323`) 180° and leaves the
  new ones alone. Don't delete the old corrections: older boards need them.
- **Two new footprints are confirmed in JLC's preview** (2026-12-16, board `steinmetz-jlc-diode-test`, at 0° and 90°, no corrections): `D-SMA-DO214AC` with SS34 C2837271 and
  `LED-0603-CHIP` with C965799. The others have the same layout but have not been previewed. JLC can have a single part turned, so check each new
  part number the first time.
