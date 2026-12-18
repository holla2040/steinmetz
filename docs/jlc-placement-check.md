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
  `data/cpl-rotations/jlcpcb.json`, counterclockwise. The app's Placement panel does the same. Run `hendley pcba` again and repeat the check.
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

### ICs and transistors

Board `steinmetz-jlc-ic-test`, 2026-12-16, every part at 0° and 90°, uploaded with the **board's own angles** (hendley's corrections taken out).
For ICs, JLC's pink mark is a dot beside pin 1. "Correction" is what hendley must add, counterclockwise. 0° and 90° agreed on every part.

| Footprint | Part | Pin 1 on our footprint | Pin 1 at JLC | Correction | In hendley |
|---|---|---|---|---|---|
| `SOT23-5` | ME6211C33M5G, C82942 | bottom left, counting right | same | 0 | not needed |
| `SO08` | LM358DR2G, C7950 | bottom left, counting right | same | 0 | not needed |
| `IC-SO16` | MAX3232CSE+T, C7258 | bottom left, counting right | same | 0 | not needed |
| `QFN50P500X500X80-33N` | ESP32-C3, C2838500 | top left, counting down | same | 0 | not needed |
| `SOT95P280X145-6N` | MT3608, C84817 | top left, counting down | bottom left, counting right | 270 | yes |
| `20-TSSOP` | STM8S003F3P6TR, C52717 | top left, counting down | bottom left, counting right | 270 | yes |
| `VSSOP-10` | ADS1115IDGSR, C37593 | top left, counting down | bottom left, counting right | **270** | **missing** |
| `LQFP48` | STM32F103C8T6, C8734 | top left, counting down | bottom left, counting right | **270** | **missing** |
| `QFP80P900X900X120-32N` | ATMEGA328P-AU, C14877 | top left, counting down | bottom left, counting right | **270** | **missing** |
| `SOT23-3` | MMBT3904, C20526 | bottom left, counting right | bottom right, counting up | **270** | **missing** |
| `SOT-223` | AMS1117-3.3, C6186 | bottom left, counting right | bottom right, counting up | **270** | **missing** |
| `TSSOP28` | PCA9685PW, C2678753 | bottom left, counting right | top left, counting down | **90** | **missing** |

- The corrections were worked out from the pin 1 positions. The two that hendley already had came out the same. The six missing ones have
  not been uploaded again with the correction added.
- Not tested: `8-POWERVDFN`, `SP3010-04UTG` (both already in hendley), SOT89, TO252, `MSOP8`, `SOT95P280X145-5N`, `SO16`, `SOIC127P600X175-8N` and the other QFNs.

**Decided afterwards: draw ICs to the standard, and keep JLC's differences in hendley.**

- **`holla` ICs get pin 1 at the upper left, counting down** (IPC-7351B, IEC 61188-7 level A). Fusion's own libraries, SnapEDA and Siemens' guide do the same. The research is in
  the `component-zero-orientation-*` files here.
- **JLC has no single rule to draw to.** It holds the 20-pin and the 28-pin TSSOP a quarter turn apart, and this QFN differently from the QFPs.
- **One part's result may not hold for another part in the same footprint.** Only one part per footprint was tested, so check each new part number. hendley can
  hold a correction for one C-number on one footprint, and it has a separate table for each assembler.
- **Redrawn so far:** `SO08` became `IC-SOIC-8` and `IC-SO16` became `IC-SOIC-16`. Both need 270 at JLC, and hendley adds it.
  Confirmed in the preview on 2026-12-16, board `steinmetz-jlc-soic-test`, at 0° and 90°: LM358DR2G (C7950) and MAX3232CSE+T (C7258).
  What moved is in [library-migration.md](library-migration.md).
- **`IC-SSOP-28` and `IC-TSSOP-28`,** board `steinmetz-jlc-28-test`, 2026-12-16, at 0° and 90°, uploaded with the board's own angles:

| Footprint | Part | Pin 1 at JLC | Correction |
|---|---|---|---|
| `IC-TSSOP-28` | PCA9685PW, C2678753 | top left, counting down | 0 |
| `IC-TSSOP-28` | SC16IS752IPW, C57156 | bottom left, counting right | **270** |
| `IC-SSOP-28` | FT232RL, C8690 | bottom left, counting right | 270 |
| `IC-SSOP-28` | MCP23017-E/SS, C506653 | bottom left, counting right | 270 |
| `IC-SSOP-28` | PCM2900CDBR, C180425 | bottom left, counting right | 270 |

  **Two parts in the same footprint need different corrections.** So JLC's angle does belong to the part number, and a footprint's correction is only a first guess for a new part.
  The 270s are worked out from this preview, not uploaded again.

**MSOP, SOIC-14 and TSSOP-8,** board `steinmetz-jlc-m4-test`, 2026-12-16, same method. JLC's pin 1 was at the bottom left on every part it placed:

| Footprint | Part | Correction |
|---|---|---|
| `IC-MSOP-8` | TMP75AIDGKR, C105258 | 270 |
| `IC-MSOP-8` | INA225AIDGKR, C485974 | 270 |
| `IC-MSOP-8` | DS1339AU+T, C3304599 | not seen: out of stock |
| `IC-MSOP-8` | DS1339U-33+T&R, C98455 | 270 |
| `IC-MSOP-10` | ADS1015IDGSR, C193969 | 270 |
| `IC-SOIC-14` | LM324DR, C7943 | 270 |
| `IC-SOIC-14` | MAX13433EESD+T, C140862 | not seen: out of stock |
| `IC-SOIC-14` | MAX13433EIM/TR (HGSEMI), C7432173 | 270 |
| `IC-TSSOP-8` | CAT25256YI-GT3, C233782 | 270 |

**Confirmed:** uploaded a second time with 270 added, and all seven placed parts were right at 0° and 90°.

JLC leaves a part that is out of stock off the preview, so it can't be checked until it's back. C98455 and C7432173 were tested in place of the two that were missing.
Their result says nothing certain about the originals, and they differ electrically: check the datasheets before using one as a replacement.

**The last 15 redrawn ICs,** board `steinmetz-jlc-f15-test`, 2026-12-16. Uploaded twice, the second time with the corrections in: all right at 0° and 90°.

| Correction | Footprint and part |
|---|---|
| 270 | `IC-SOIC-20W` SN74LS245DWR C129580, `IC-SOIC-24W` A3967SLBTR-T C24908, `IC-SOIC-28W` MCP23017-E/SO C47023, `IC-TSSOP-38` ADS8688IDBTR C527390, `IC-SMD-4` LTV-817S C109227, `IC-TQFP-100-12X12` PIC32MX795F512L C2832751, `IC-SOIC-8` ACS712ELCTR-20A-T C10681, `IC-SOIC-8-EP` LM22674MRX-ADJ C132193, `IC-TSSOP-16-EP` LM46002PWPR C79086, `IC-TSSOP-20-EP` LTC3106EFE C684032, `IC-SSOP-24-EP` VNQ5160KTR-E C2680353, `IC-DFN-10-3X3` LTC4079IDD C687269 |
| 0 | `IC-LQFP-64-10X10` FT4232HL C56742, `IC-TQFP-64-10X10` ADS130E08IPAG C1520699 |
| **180** | `IC-VSSOP-8` PCA9306DCUR C33196 |

- **The PCA9306 sits neatly on its pads while half a turn out.** Square QFPs fit at any quarter turn, and JLC holds them differently: the two 64-pin parts need 0, the 100-pin part
  and the STM32F103 need 270. On all of these only the pin 1 mark shows a mistake.
- **Not seen,** because JLC had none: A3982 (C459277), MAX11060 (C1542940), VNQ5050AK-E (C1556767) and LTC4079EDD (C580833). C24908, C527390, C2680353 and C687269 stood in for them.
- The preview can't show thermal pads.

**The four SOT footprints,** board `steinmetz-jlc-sot4-test`, 2026-12-16, pin 1 at the lower left. Uploaded with hendley's corrections in: all right at 0° and 90°.

| Footprint | Part | Correction |
|---|---|---|
| `SOT-23-3` | MMBT3904, C20526 | 270 |
| `SOT-23-5` | ME6211C33M5G, C82942 | 0 |
| `SOT-23-6` | MT3608, C84817 | 0 |
| `SOT-223` | AMS1117-3.3, C6186 | 270 |

A `SOT-23-6` part fits its pads half a turn out too, so check its pin 1 mark.

**The larger transistor and regulator footprints,** 2026-12-16. Boards `steinmetz-jlc-power-test` (no corrections) and `steinmetz-jlc-power-test-2` (corrections in): all face the right way at 0° and 90°.

| Footprint | Part | Correction | Off toward the tab |
|---|---|---|---|
| `DPAK-TO252` | AOD4184A, C99124 | 90 | 1.0 mm |
| `DPAK-TO252` | AOD403, C28969 | 90 | 1.0 mm |
| `DPAK-TO252` | L78M05CDT-TR, C55509 | 0 | 1.0 mm |
| `D2PAK-TO263-3` | L7805CD2T-TR, C15077 | 90 | 1.2 mm |
| `D2PAK-TO263-5` | LM2596S-5.0, C347421 | 270 | 0.7 mm; 1.1 mm after 893 |
| `D2PAK-TO263-5` | XL6019E1, C73018 | 90 | 0.5 mm; 1.0 mm after 893 |
| `SOT-89` | 2SD882, C842818 | 270 | 0.4 mm; 0.35 mm after 893 |
| `SOT-223` | BCP56-16-TP, C668878 | 270 | 0 |

- **`D2PAK-TO263-5` and `SOT-89` were measured before their origins moved (893).** `D2PAK-TO263-5` was checked again on 2026-12-17, board `steinmetz-jlc-d2pak-test`, at 0° and 90°:
  the LM2596S sat 1.1 mm toward the tab (Craig nudged it onto its pads in the preview: leads 0.6 mm inside the pad ends, body within 0.2 mm of our origin), and the XL6019 about 1.0 mm by its tab and body.
  JLC draws the XL6019 1.1 mm shorter, so its leads would say 2.1 mm; Craig chose 1.0 mm. hendley now shifts C347421 1.1 mm and C73018 1.0 mm toward the leads.
  Uploaded again with that in: all four sit on their pads.
- **`SOT-89` after 893:** the 2SD882 sat about 0.32 mm toward the tab (lead tips 0.74 mm inside the pad ends, tab 0.10 mm inside its pad). hendley now shifts C842818 0.35 mm toward the leads.
  Third upload, 2026-12-17: tab 0.22 mm and lead tips 0.46 mm inside their pads, at 0° and 90°.
- **Why hendley and not the footprint:** our footprint has its origin in the middle of the pads, and the part fits it. JLC places these parts by its own point, about 1.3 mm toward the tab from the body centre, and the amount differs by part number. Moving the footprint was tried and undone.
- **Parts in one footprint need different corrections,** even 180° apart.
- **The three DPAKs were 1.0 mm out,** with the leads just touching their pads or up to 0.2 mm short. Our footprint is centred on its pads, so the difference is in where JLC centres the part. hendley now shifts these
  part numbers 1.0 mm toward the leads. Uploaded a third time with that in: centred, every lead 0.8 to 1.05 mm onto its 1.6 mm pad. hendley doesn't shift parts on the bottom side.
  The preview can't prove the real placement: check DFM Analysis after ordering.
- **A footprint's origin must be in the middle of its pads.** `D2PAK` had it on the tab, and the part came out 4.9 mm off.

**The small SOTs,** board `steinmetz-jlc-sot7-test`, 2026-12-17. Uploaded without and then with the corrections: all right at 0° and 90°, centred on their pads.

| Footprint | Part | Correction |
|---|---|---|
| `SC-70-3` | BSS84W-7-F, C110490 | 270 |
| `SC-70-5` | SN74LVC1G08DCKR, C7832 | 270 |
| `SC-70-6` | USBUF01W6, C123726 | 270 |
| `TSOT-23-6` | LM2734YMKX/NOPB, C2071157 | 0 |
| `SOT-553` | TPD2E001DRLR, C150526 | 270 |
| `SOT-23-6` | MCP4725A0T-E/CH, C144198 | 0 |
| `SOT-23-5` | AT24MAC402-STUM-T, C2061068 | 270 |

- **JLC draws no pink mark on the USBUF01W6.** The grey dot on the body was used, and it agrees with ST's datasheet. A half turn would swap ground and 3.3 V: check DFM Analysis after ordering.
- **`SOT-23-5` now has two angles:** 0 for the ME6211, 270 for the AT24MAC402.

Add a row for each new footprint or part number checked.
