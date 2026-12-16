# PY32F031K18U6TR handoff — 2026-12-15

**Production HOLD.** Library v6 passed the r2 electrical and routing tests.
Two decisions remain open. Resolve the exposed-pad connection and obtain the
board maker's solder-mask limits. The exported mask merges at all four corners.

## Current baseline

- Branch `Nov2026`. Commit `c51ebb0` contains the independent review and automation
  safeguards. Commit `748a6ec` supersedes the v4 handoff with the v6/r2 results.
  Fusion cloud documents have their own versions.
- Fusion hub `holla2040`, project `tmp`, reviewed build 2707.1.23. Recheck the live
  document IDs, versions and modified flags before making changes.
- Library `steinmetz-lib-PY32F031K18U6TR`, device set `PY32F031K18U6TR`,
  symbol `PY32F031K1XU`, footprint and model `QFN32-5X5-P050`.
- Start with **Stage 4 final revision** in the [test record](docs/fusion-library-part-test-record.md).
  The preceding independent review contains the source hash, K1 pin list, IPC
  calculation, r1 artwork measurements and 3D model limitations.

## What changed

| Revision | Evidence |
|---|---|
| Library v3 / r1 | Historical baseline. Pad 33 provisionally grounded, five EP vias, no heat-spreading plane. Five default DRC overlaps cleared only with board-wide `mdSmdVia=0mil`. Preserve this experiment. |
| Library v4 | Added a warning and separated the pin 1 silk dot from the corner by 0.15 mm. The original r1 design retained v3. |
| Library v6 / r2 | Pad 33 is now a separate passive `EP` pin. The test schematic marks it unconnected. No EP signal or EP vias. The v4 dot remains. |

The final record reports that `steinmetz-test-PY32F031K18U6TR-r2` used v6.
All 33 pin/pad assignments matched the working specification. ERC had zero errors
and warnings, default-rule DRC had zero errors and there were zero airwires.
The 3D board showed all 32 terminals over their lands with pin 1 correctly oriented.
The stock two-layer CAM job still showed merged mask openings despite clean DRC.

## Next steps

1. **Resolve the EP net.** [Puya's product page](https://www.puyasemi.com/en/py32f031/2696.html)
   links the English V1.0 datasheet. Pages 27 and 77 draw the pad without a
   number or net. Reference manual V0.6 and AN1038 V1.6 searches were inconclusive.
   Pad 33 is a CAD convention. The r2 no-connect mark records a test choice.
   Obtain Puya's guidance for K1 QFN32 5 × 5, drawing QRPD-0042, or document
   the end user's explicit decision separately. Ask before contacting a supplier.
2. **Resolve the mask.** Ask for minimum web, registration and silk clearance.
   The 4 mil expansion leaves 0.0568 mm same-row webs and 0.0432 mm overlap
   on each axis at the corners. A 0.040 mm expansion would leave a 0.1131 mm
   diagonal corner web, subject to fabricator approval. Check the whole board
   before altering a global rule. Verify the stencil process for the four
   1.30 mm square EP apertures (55.18% coverage). If thermal vias return,
   review finished drills, fill/cap, tenting, wicking and plane connectivity.
3. **Verify any revision.** Preserve r1 and r2. Use the next free test number
   after a library change. Check U1's actual library revision, mapping, EP net,
   3D orientation, ERC, default DRC and airwires. Export from a saved, unmodified
   board into a fresh directory. Inspect actual copper, mask, silk, paste and drills.
   Record the CAM job, supplier limits and measured results in the test record.

## Automation notes

- Read the [skill](.claude/skills/fusion-library-part/SKILL.md) and
  [bridge notes](docs/fusion-bridge.md) before live work. Verify a
  `b.document_identity()` snapshot and pass it as `expect_doc`. Legacy strings
  still match substrings. Recheck identity after saves. Avoid scripted document
  opening, broad hub scans and API calls during modal save dialogs.
- [UI helper](.claude/skills/fusion-library-part/fusion-ui.ps1) changes need
  a disposable end-to-end generator/save test. The r2 board used an existing
  model. Adding a part to an existing personal library also remains untested.
- Model centre displacement was 0.0895 mm inward and zero tangentially.
  Toe extension explains the offset. The model uses 0.150 mm terminal thickness
  versus 0.200 mm REF and omits the exposed-pad chamfer.
- At `c51ebb0`, 82 offline tests passed. Rerun from the repository root with
  `.venv/Scripts/python -B -m unittest discover -s tests` and `git diff --check`.
