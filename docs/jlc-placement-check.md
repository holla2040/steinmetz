# Checking part orientation in JLCPCB's placement preview

How to see which way round JLCPCB will fit each part, before ordering. Done on 2026-12-16 with the board `steinmetz-jlc-diode-test`.
**Nothing is bought:** the check ends on the Component Placements page, two steps before payment.

## When to do it

- **On every assembly order,** for diodes, LEDs, ICs and anything else with a polarity.
- **On a small test board,** when a footprint is new or redrawn, or a part number is used for the first time. JLC can have one part turned in
  its own library, so a good result covers that footprint *and that part number*, not the whole family.

## 1. Test board (new footprints only)

- Place each part twice, at **0° and 90°**. The second one shows that the angle counts the right way. One at 0° alone can't.
- Give each part its `LCSC` attribute. JLC's preview draws the part that number stands for.
- The silkscreen needs the marks to compare with: `+` at the anode, a bar at the cathode, a pin 1 mark on ICs.
- It needs an outline. Tracks and holes are not needed for the preview.
- Save it in the hub project `tmp`. The gerbers come from the saved file.

## 2. Make the three files

| File | How |
|---|---|
| `bom.csv`, `cpl.csv` | `hendley pcba` with the board as the active tab. They go to `~/tmp/hendley_output` |
| Gerber zip | `steinmetz export cam --out DIR --cam-job FILE.cam`, then zip the files in `GerberFiles` and `DrillFiles`, without folders |

- For a script export, the job file must be in Fusion's newer format. `jlcpcb_2_layer_v72.cam` is too old ("illegal number"). Fusion's own `example_2_layer.cam` worked.
- **Read `cpl.csv` before uploading.** Each rotation should be the board's angle, plus hendley's correction if that footprint has one. For a new
  footprint, expect no correction.
- Gerbers and `cpl.csv` must use the same origin, or the parts appear beside their pads.

## 3. Upload

1. `jlcpcb.com`, signed in, then **Order Now**.
2. **Add gerber file:** the zip. Check the size and layer count it detects.
3. Turn on **PCB Assembly**, pick the side, and leave the other options alone. Press **Next**.
4. **PCB** tab: the board with its silkscreen. Press **Next**.
5. **Bill of Materials** tab: add `bom.csv` and `cpl.csv`, then **Process BOM & CPL**.
6. Check that every line matched the LCSC number you meant. Press **Next**.
7. **Component Placements** tab. This is the check. **Stop here.**

JLC saves the upload as a quote in the account. That's not an order, and the cart stays empty.

## 4. Read the preview

JLC draws the part, and puts its own **pink marks** on it: `+` at the anode and a bar at the cathode. Compare three things on every part:

| Compare | Right when |
|---|---|
| JLC's pink `+` and the white `+` on the board | at the same end |
| The band on the body and the white bar on the board | at the same end |
| The part and its pads | leads on the pads, not beside or across them |

For ICs, compare the dot or notch on the body with the board's pin 1 mark. Zoom in on 0603 and smaller: the white `+` is easier to see than the part.

| What you see | What it means |
|---|---|
| Right at 0° and at 90° | The footprint needs no correction |
| Opposite ends, at both angles | Footprint and JLC differ by 180° |
| Crosswise to the pads | They differ by 90° or 270° |
| Right at 0°, wrong at 90° | The angle is counted the wrong way, or the part is on the other side |
| Beside its pads, right way round | An origin problem, not a rotation |

## 5. If a part is turned

- **A footprint from the library, used on real boards:** turn it in the preview until it's right, then record the angle in hendley's
  `data/cpl-rotations.json`, counterclockwise. The app's Placement panel does the same. Run `hendley pcba` again and repeat the check.
- **A new footprint:** fix the footprint. It should match JLC at 0° with no correction. For two-pin diodes and LEDs that is the cathode on the left.
- **A redrawn footprint gets a new name.** A correction applies only to the footprint it names, so older boards keep theirs.

JLC says the preview is for reference only. After ordering, the final placement appears under **DFM Analysis** in the order history, 4 to 6 hours later.
Look at it again there.

## Having Claude do it

Ask for it in those words: upload, go as far as Component Placements, and stop. What worked:

- Claude in Chrome, in a browser already signed in to JLCPCB. Claude doesn't type the password.
- **The upload buttons open a file window Claude can't see.** The page has hidden file inputs next to them: one for the gerbers, and one each for the BOM
  and the CPL. Upload to those directly.
- Wait about 10 seconds after the gerber upload and after *Process BOM & CPL*. The page doesn't show that it's still busy.
- Take the screenshot on Component Placements, then zoom in on each part. A whole-page screenshot is too coarse for 0603.
- **Buttons to leave alone:** *Save to cart*, *Next* on Component Placements, and everything on *Quote & Order*. Buying needs a clear yes with the total.

## Results so far

| Footprint | Part | Angles | Result | Date |
|---|---|---|---|---|
| `D-SMA-DO214AC` | SS34, C2837271 | 0°, 90° | Right, no correction | 2026-12-16 |
| `LED-0603-CHIP` | XL-1608SURC-06, C965799 | 0°, 90° | Right, no correction | 2026-12-16 |

Add a row for each new footprint or part number checked.
