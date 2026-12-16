# fusion-library-part: test record

Running record of the live tests of the `fusion-library-part` skill. Newest stage last. It
records what was observed; guesses are marked as guesses. Dialog counts also go in
[`fusion-mcp-dialog-log.md`](fusion-mcp-dialog-log.md).

Build for everything below: 2707.1.23, native Windows.

## Findings

- `SET CONFIRM YES;` at the start of a batch works in the library editor: creating with `EDIT` and
  deleting with `REMOVE` both went through without blocking (stage 1). The question still comes
  back as a message with status 1. A net rename onto a supply net has not been tested.
- `GRID MM;` after `EDIT`: pads, symbol pins and outlines read back at the intended mm size
  (stages 1 to 3). The other order was not tried.
- Design, schematic and library documents all opened from a script through their command
  definitions, in about 0.6 to 2.5 s (stages 1 to 3). `SwitchPcbDocCmd`, from a schematic inside a
  design, made the board in about 3 s (stages 2 and 3).
- No 3D package API: `Packages3d` has no `add` or `createInput`. Done instead by driving Fusion's
  window (below).
- The object API did these without a prompt: create a package, symbol and device set,
  connect pins to pads (one pin to two pads included), add attributes, save the library,
  place the part, connect nets.
- A newly saved library was already in the library index at the first query (stages 2 and
  3). A *changed* library has not been tested.
- No-connect marks (`unconnectMarks.addByPins`) worked on 24 pins in one call, and ERC
  accepted them (stage 3).
- Stages 2 and 3 each ran from new library to routed board with no prompt that blocked a
  script and no timeout.
- MCP `document` / `recent` listed only the active hub's documents: 3 entries on one hub,
  0 after switching to another, though that hub had a design closed the same morning.
- Fusion stopped responding and its MCP port closed just after one script that switched
  `data.activeHub` and then listed every file in one project (25 files). The script itself
  had returned normally. The cause is not known: either step could be it, and it was not
  repeated. How it recovered was not recorded.

## Tests

### Before stage 1, 2026-12-15

Closed a design and switched hub to reach the `tmp` project. Fusion then hung, as above,
at about 17:18. The user had everything open again before stage 1.

### Stage 1: preflight, 2026-12-15. Passed

All 11 API features the skill needs are present. In an unsaved throwaway library:

| Test | Batch | Result |
|---|---|---|
| A | `SET CONFIRM YES; EDIT 'SZA.pac'; GRID MM; LAYER 1; SMD ...` | 0.7 s, pad read back 0.80 x 0.26 mm |
| B | `SET CONFIRM YES; EDIT 'SZB.pac';` | 0.1 s, created; status 1, "Create new footprint 'SZB'?" |
| C | `SET CONFIRM YES; EDIT 'SZA.pac'; REMOVE 'SZB.pac';` | 0.2 s, removed; status 1, "Remove Footprint SZB.pac?" |

The user confirmed clicking nothing during this stage, so no prompt needed a person.

### Stage 2: TLV1117LV33DCYR, SOT-223, 2026-12-15. Passed first time

Datasheet: TI SBVS160C, package drawing DCY0004A. Library
`steinmetz-lib-TLV1117LV33DCYR`, test design `steinmetz-test-TLV1117LV33DCYR-r1`, both in
the `tmp` project.

- Pins GND = 1, OUT = 2 and 4 (tab), IN = 3: read back from the library and from the part
  placed in the test design.
- ERC: 0 errors, 1 warning (the test header has no value). DRC: 0 errors. 0 airwires.
- No call hung or timed out.
- Pads against TI's example: leads 2.18 x 0.91 mm (TI 2.15 x 0.95), tab 2.18 x 3.17 mm
  (TI 2.15 x 3.25), row spacing 5.82 mm (TI 5.80).

Gaps in the skill, both now covered by a rule that has not been run yet:

- TI gives no maximum foot length, so the IPC inner pad edge can't be calculated. It was
  taken from TI's land pattern.
- TI's stencil example splits the tab's paste into four openings. The part was built with
  the default paste on the tab and has not been changed.

### Stage 3: PY32F030K18T6, LQFP-32 7x7, 2026-12-15. Passed first time

Datasheet: Puya PY32F030 V2.5 (English), checked against V2.8 (Chinese), both from the
part's page on puyasemi.com. Library `steinmetz-lib-PY32F030K18T6`, test design
`steinmetz-test-PY32F030K18T6-r1`, both in the `tmp` project.

- 32 pins, 32 pads: names, directions, positions, sizes and mapping read back from the
  library; pin-to-pad mapping read again in the test schematic, pad geometry on the board.
- Pads 1.55 x 0.53 mm, centred 4.18 mm from the middle, 0.27 mm apart. IPC-7351B nominal,
  F = P = 0.05 mm. Puya gives no land pattern to compare with.
- Test board: both VCC and both VSS pins, plus one signal from each side (PA1, PA6, PA11,
  PB5). The other 24 pins have no-connect marks.
- ERC: 0 errors, 0 warnings. DRC: 0 errors. 0 airwires. One via, outside the part.
- The library took 17 s to build and save. No call hung or timed out.
- Names changed from the datasheet: VCC and VSS became `VCC@1`, `VCC@2`, `VSS@1`, `VSS@2`;
  `PF0-OSC_IN-(PF0)` and `PF1-OSC_OUT-(PF1)` lost the part in brackets; `PA13(SWDIO)` and
  `PA14(SWCLK)` became `PA13-SWDIO` and `PA14-SWCLK`.

Datasheet trap: LCSC's copy is Rev 1.3 from 2022. It shows pin 1 as NC and its LQFP-32
package drawing is missing. Both current Puya editions show pin 1 as VCC, and the part was
built that way. The skill has no rule about checking for a newer revision.

Not exercised: the two rules added after stage 2. This drawing gives both foot-length
limits, and the package has no exposed pad or split paste.

### 3D package for the PY32F030K18T6 by UI automation, 2026-12-15. Worked

Windows UI Automation from PowerShell, nothing installed. Package `LQFP32-7X7-P080`, saved in
`tmp`, linked to the device; library saved.

- Route: right-click the footprint, Create New 3D Model, Save dialog, Package Generator, QFP,
  fill 17 values, Add, Finish, save.
- Started from an existing footprint, the generator makes only the model. It did **not** write a
  second footprint; our pads and mapping were unchanged.
- The MCP `activeCommand` read returned every value while the dialog was open, so all 17 were
  checked before Add.
- Measured through the API: body 7.2 x 7.2 mm, top at 1.6 mm, underside at 0.05 mm, lead span
  9.2 mm, 32 leads 0.45 mm wide, one centred on each pad. These are the datasheet maximums, which
  is what the generator draws, and the minimum standoff.

Where it stopped or went wrong:

- The `ElectronicsPackageGenerator` add-in was off, so the button was missing. The user started it.
- The first try failed safely when the window was resized and the menu closed.
- **The version-description dialog blocks the API.** After Finish and Save, Fusion asks for a
  version description. A plain read (`active_document`) sent while it was open timed out after
  30 s. Clicking Ok in the window cleared it, and reads worked again. The skill's script now
  answers both save dialogs and waits before any API call (`savewait`). Only its no-dialog path
  had been run at this stage; see stage 4.
- The Save dialog defaulted to a different project from the library's.
- The generator tiles and toolbar icons have no names in UI Automation, so they were clicked by
  position from a screenshot.

Saved package reopened from the library (version 2) and measured again:

| | Saved model | Datasheet |
|---|---|---|
| Body length and width (D1, E1) | 7.20 x 7.20 mm | 6.80 to 7.20 |
| Overall height (A) | 1.60 mm | 1.60 max |
| Standoff (A1) | 0.05 mm | 0.05 to 0.15 |
| Body thickness (A2) | **1.55 mm** | 1.35 to 1.45: 0.10 mm over the max |
| Lead span (D, E) | 9.20 x 9.20 mm | 8.80 to 9.20 |
| Lead width (b) | 0.45 mm, all 32 | 0.30 to 0.45 |
| Foot length (L) | 0.60 mm including the bend, 0.40 flat | 0.45 to 0.75 |
| Lead thickness (c) | 0.20 mm | 0.10 to 0.20 |
| Pitch (e) | 0.80 mm, all sides | 0.80 |
| Lead centre to pad centre | 0 offset, all 32 | - |

A2 is off because the generator has no field for it: it fills the space from A1 min to A max.

Checked on a board, 2026-12-15, in a new test design, `steinmetz-test-PY32F030K18T6-r2` (the first
one keeps its old copy of the part, without the model):

- The placed U1 reports the 3D package `LQFP32-7X7-P080`, and its 32 pads match the spec.
- ERC: 0 errors, 0 warnings. DRC: 0 errors. 0 airwires.
- `Switch3dPcbDocCmd`, run from the board tab, opened the 3D board. U1's model is there, 9.24 x 9.24 x
  1.63 mm by its bounding box, and in the image it sits on its pads with pin 1 at the marked corner.
- Fusion showed one "Components" warning, not opened. The four single-pin headers appear as flat
  placeholders.
- The 3D board is a new, unsaved document, and opening it marked the design and board as modified.

`Package3d.urn` read empty after the save; what that means is not known.

### Stage 4: PY32F031K18U6TR, QFN-32 5x5 with exposed pad, 2026-12-15. Conditional test pass, production HOLD

Datasheet: Puya PY32F031 V1.0 (English; dimensions checked against the Chinese V1.0), from
puyasemi.com. Ordering code: K1 = 32 pins pinout 1, 8 = 64 KB, U = QFN, 6 = -40 to +85 C, TR = reel.
Library `steinmetz-lib-PY32F031K18U6TR`, test design `steinmetz-test-PY32F031K18U6TR-r1`, 3D package
`QFN32-5X5-P050`, all in the `tmp` project.

- 33 pins and 33 pads: read back from the library, and again from the test schematic and board.
- **Assumption:** pad 33 is on VSS (`VSS@EP`). The datasheet draws the exposed pad without a number
  or a net, and the application note and reference manual don't mention it either.
- Lead pads 0.82 x 0.24 mm, centred 2.44 mm out, IPC-7351B nominal, F = P = 0.05 mm. Exposed pad 3.5 x
  3.5 mm. Smallest pad gap 0.226 mm, at the corners. Puya gives no land pattern.
- Solder paste rule, first use: the pad's own paste is off and there are four 1.3 x 1.3 mm openings, 55 %
  coverage, read back. Puya gives no stencil example, so this is the skill's 50 to 80 % default.
- ERC: 0 errors, 0 warnings. DRC without thermal vias: 0 errors. 0 airwires.
- Two routes were refused and redrawn: one clipped a neighbouring pad, one gave a "Wire Stub" error
  until the ground link ended at the exposed pad's centre. Neither was the footprint's fault.

**Thermal vias.** Five, 0.35 mm drill, in the gaps between the paste openings:

| Design rules on the test board | DRC |
|---|---|
| Default | 5 errors, one "Overlap" at each thermal via |
| The same rules reloaded from a file (control) | the same 5 errors |
| Only `mdSmdVia` changed, 6 mil to 0 | 0 errors |

The rules were exported from the board, one value was changed, and the file was loaded with
`runDrc(file)`. An export afterwards showed only that value changed. Check with the board maker before
using 0 on a real board. The test board has no ground plane under the vias.

**3D package** by UI automation: QFN generator, 14 values checked before Add, nothing blocked.
Measured again after reopening the saved package:

| | Saved model | Datasheet |
|---|---|---|
| Body (D, E) | 5.10 x 5.10 mm | 4.90 to 5.10 |
| Overall height (A) | 0.80 mm | 0.70 to 0.80 |
| Standoff (A1) | 0.05 mm | 0 to 0.05 |
| Terminal width (b) | 0.30 mm, all 32 | 0.18 to 0.30 |
| Terminal length (L) | 0.40 mm | 0.35 to 0.45 |
| Pitch (e) | 0.50 mm, all sides | 0.50 |
| Exposed pad (D2, E2) | 3.50 x 3.50 mm | 3.40 to 3.60 |
| Terminal centre to pad centre | 0 tangential, 0.0895 mm inward radially on all 32 (corrected from assembled model) | Lands extend outward for toe allowance |
| Terminal thickness c | 0.150 mm | 0.200 mm REF |
| Exposed-pad corner chamfer h | absent | 0.30 to 0.40 mm |

The model uses the maximum terminal width, so it is 0.03 mm wider than the pad on each side. The
generator has no standoff field; it always draws 0.05 mm.

`savewait` answered both save dialogs for the first time, in 7 s, with no API timeout.

### Stage 4 independent review and correction, 2026-12-15

**Production HOLD.** Puya does not establish an electrical connection for the centre pad
in the sources checked. Pad 33 is a CAD convention. The original VSS connection is
provisional. Confirm with Puya before use. Neither ERC nor DRC establishes that net.

Sources from [Puya's K18U6 page](https://www.puyasemi.com/en/py32f031/2696.html) included
[English V1.0](https://www.puyasemi.com/download_path/%E6%95%B0%E6%8D%AE%E6%89%8B%E5%86%8C/MCU/PY32F031_Datasheet_V1.0.pdf),
dated 2026-02-09, SHA-256
`d623e7b60f75d6a8170a9b01dd0be6902fcee528c510fac51a058e6cc4963d7a`.
See pp. 27, 29-47, 77 and 81. Searches of reference manual V0.6 and AN1038 V1.6
also found no EP assignment.

Library v3, r1 design v4, schematic v2, board v4 and assembled 3D PCB v1 were inspected.
All 32 K1 assignments agree with Figure 3-6 and Table 3-2. In increasing pad order:

| Pads | Library pin names |
|---|---|
| 1-8 | VCC, PF0-OSC_IN, PF1-OSC_OUT, PF2-NRST, PF3, PA0, PA1, PA2 |
| 9-16 | PA3, PA4, PA5, PA6, PA7, PB0, PB1, VSS@1 |
| 17-24 | PB2, PA8, PA9, PA10, PA11, PA12, PA13-SWDIO, PA14-SWCLK |
| 25-32 | PA15, PB3, PB4, PB5, PB6, PB7, PF7-BOOT0, PB8 |
| 33 | VSS@EP (unverified) |

Pins 1, 16 and provisional 33 are Pwr. The other 30 are IO. PF2/reset selection depends
on option bytes. PA13/14 default to SWD and PF7 to boot input. See pp. 45-47 for
peripheral multiplexing, which the symbol does not encode. The placed device used v3,
with 26 no-connect marks and PA1, PA6, PA11 and PB5 routed. Existing check collections
were empty and the board had no airwires. No historical rule experiment was rerun.

Independent IPC-7351B Table 3-15 calculation in mm used span 4.90-5.10,
terminal length 0.35-0.45, width 0.18-0.30, toe/heel/side 0.30/0/-0.04,
F = P = 0.05. RMS inner tolerance 0.244949, adjusted inner maximum 4.322474.
Outer/inner spans 5.712132/4.067524 give 0.822304 x 0.239284 at radius 2.444914.
After separate 0.01 mm rounding, actual spans are 5.70/4.06, row spacing 4.88.
Copper gaps are 0.260 same row, 0.2263 corner and 0.280 to EP.

**Actual r1 artwork.** Exported board and stock `example_2_layer.cam` in scratch
on 2707.1.23. These measurements apply to that job and the original board only.

- Board XML confirms `mdSmdVia=0mil`. The 6 mil baseline and unchanged reload counts
  above are historical. Zero is a board-wide exception.
- Top mask Gerber D12/D13 openings are 1.0232 x 0.4432 mm (rotated on two sides).
  D14 is 3.7032 mm square. Expansion is 4 mil (0.1016 mm) per edge. Remaining webs
  are 0.0568 mm along rows and 0.0768 mm to the EP. **All four corner pairs merge**
  by 0.0432 mm on each axis (0.1600 minus twice 0.1016). The nearest silk stroke
  has only 0.0684 mm to the opening. Confirm limits and regenerate the artwork.
  For example 0.040 mm expansion would leave a 0.1131 mm diagonal corner web,
  subject to registration capability. No rule change was made.
- Top paste Gerber has 32 lead flashes at 0.82 x 0.24 mm and four 1.30 mm squares
  at (±0.95, ±0.95), 55.18% EP coverage, 0.60 mm central web and 0.15 mm setback.
- Drill T2 has six 0.350 mm holes. Five at centre and ±0.95 mm on each axis
  are inside the EP opening. The closest drill-to-paste gap is 0.125 mm.
  The sixth is a routing via. Bottom copper D12 is 0.7564 mm diameter
  (0.2032 mm nominal radial ring). The bottom mask Gerber has no via apertures.
  Verify actual tenting, fill/cap, finished holes and solder wicking with the supplier.
  There is no connected heat-spreading plane.

**Library v4 only.** Saved a HOLD warning in the device headline and separated the
pin 1 silk dot from the corner. The dot moved from (-2.87, 2.35) to (-2.95, 2.35)
and changed from 0.40 to 0.28 mm outside diameter. Nominal gap increased from
0.01 to 0.15 mm. Verified cloud version completion, mapping, pad geometry and model link.
The original r1 board still uses v3. No wiring, mask rules or 3D solids were changed.
A fresh v4 placement, CAM and rule checks remain pending EP confirmation.

### Stage 4 final revision, 2026-12-15. Tested, HOLD for production

The exposed pad is no longer wired to ground. Library v6 gives pad 33 its own pin, `EP` (Pas), on no
net, and the device headline says the manufacturer does not specify it. A read before and after
showed that only that pin and the description changed.

New test design `steinmetz-test-PY32F031K18U6TR-r2`, made from library v6:

- The placed U1 has the `EP` pin and the v4 silk dot. All 33 pins and pads match the spec.
- ERC: 0 errors, 0 warnings. DRC under the default rules: 0 errors. 0 airwires. `EP` has a no-connect
  mark, is on no board signal, and has no vias.
- 3D board: all 32 terminals are over their pads, pin 1 at the marked corner.
- Gerbers from the stock `example_2_layer.cam`: 33 mask openings. The four corner pairs merge by
  0.0432 mm on each axis, and the webs between pads are 0.0568 mm, the same as on r1. DRC does not
  flag either. Paste has 32 lead openings and four 1.30 mm squares on the exposed pad.

Still needed before production, neither of which can be settled here:

1. The exposed pad's net, from Puya, or the end user's decision.
2. The board maker's minimum mask web and registration. A smaller mask expansion than the default
   4 mil is needed to keep mask at the corners.

## Still to test

- A net rename onto a supply net with `SET CONFIRM YES;`.
- The rule for a missing terminal length limit.

## To do in the skill

- Let the user name an existing library, and add the part to it (asked for on 2026-12-15:
  most packages go in a personal library). The skill has instructions for a named library
  that is open in the active tab, but every test so far made a new library, so that path
  has never been run.
