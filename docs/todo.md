# To do

Open work on the `holla` library. Tick an item when it's done, and say which library version has it.

## Symbols

- [x] **Short pins on every part:** done in versions 864 (the parts changed in this cleanup) and 865 (the rest). It's now a rule for every part changed or added.
  - Left long, because the pin line is part of the drawing: `SENSOR-CURRENT-AMETES-CS`, `CONN-ACPLUG`, `CONN-DB09M-DUAL`, `CONN-DB09FM-DUAL`.
  - The 26 symbols that no part uses got short pins too, in version 907.

## Packages

- [x] **First four SOT footprints** (done, version 837): `SOT-23-3`, `SOT-23-5`, `SOT-23-6`, `SOT-223`. Pin 1 at the lower left with a dot, name below, value above, 3D models, checked at JLC.
- [x] **The larger ones** (done, version 845): `DPAK-TO252`, `D2PAK-TO263-3`, `D2PAK-TO263-5`, `SOT-89`, and `SOT223` merged into `SOT-223`. Same layout, checked at JLC. Replaced footprints are named `OLD-DO-NOT-USE-*`.
- [x] **`D2PAK-TO263-3`:** 3D model moved 3.5775 mm onto its pads. Done in version 847. Moving a footprint's origin doesn't move its model.
- [x] **`D2PAK-TO263-3`:** two lead drawings moved from the bottom silkscreen to the top. Done in version 846.
- [x] **DPAK at JLC:** hendley now shifts the three tested parts 1.0 mm toward the leads, and the preview shows them centred.
- [x] **The small ones** (done, version 857): `TSOT-23-6`, `SC-70-3`, `SC-70-5`, `SC-70-6`, `SOT-553`; `SOT23-6` merged into `SOT-23-6`, `SOT95P280X100-5N` into `SOT-23-5`. Same layout, 3D models, previewed at JLC.
- [x] **`SC-70-6` and `SOT-553` pads:** now the makers' land patterns, 0.40 x 1.05 mm (ST) and 0.30 x 0.67 mm (TI). Done in version 858; `SC-70-6` corrected to ST's current drawing in version 862.
- [x] **`SOT-23-5` merge, AT24MAC402:** fits, checked against Atmel's own datasheet (8807E).
- [x] **`SOT-23-5` merge, ADR36x:** fits. Analog Devices' datasheet (Rev. D, via RS): 5-lead TSOT UJ-5 (MO-193-AB), 2.90 x 1.60 mm body, 0.95 mm pitch; pins 1 NC, 2 GND, 3 VIN, 4 VOUT, 5 TRIM, as in the library. Checked 2026-12-17, no change.
- [x] **`SOT-23-6` pads:** now TI's DBV0006A example board layout, 0.6 x 1.1 mm, rows 2.6 mm apart (MT3608's datasheet asks for 2.60 mm too). The outer pad edges, origin, pin 1 dot and text did not move; the pads only got shorter under the body. Version 908.
- [x] **Update the description field** of the packages changed on 2026-12-16. The 22 `IC-` footprints and the diodes and LEDs already had them; the rest done in versions 905 and 906 (the SOTs, SC-70s, `SOT-553`, `TSOT-23-6`, DPAK, D2PAK, resistors, capacitors and `FUSE-1206`).
  - `R-0201` to `R-2512`, `C-0201` to `C-1210`, `FUSE-1206`
  - `D-0603`, `D-1005`, `D-DO-15`, `D-DO-35`, `D-DO-41`, `D-LL-34`, `D-SMA-DO214AC`, `D-SMB-DO214AA`, `D-SMC-DO214AB`, `D-SMINI2`, `D-SMP-DO220AA`, `D-SOD-123`, `D-SOD-323`,
    `D-SOD-523`, `D-VMN2`
  - `LED-0603-CHIP`, `LED-0805-CHIP`, `LED-3MM-THRU`
  - `IC-SOIC-8`, `IC-SOIC-16`, `IC-SSOP-28`, `IC-TSSOP-28`, `IC-MSOP-8`, `IC-MSOP-10`, `IC-SOIC-14`, `IC-TSSOP-8`,
    `IC-SOIC-20W`, `IC-SOIC-24W`, `IC-SOIC-28W`, `IC-TSSOP-38`, `IC-SMD-4`, `IC-LQFP-64-10X10`, `IC-TQFP-64-10X10`, `IC-TQFP-100-12X12`,
    `IC-SOIC-8-EP`, `IC-TSSOP-16-EP`, `IC-TSSOP-20-EP`, `IC-SSOP-24-EP`, `IC-DFN-10-3X3`, `IC-VSSOP-8`
  - `SOT-23-3`, `SOT-23-5`, `SOT-223`, `SOT-89`, `DPAK-TO252`, `D2PAK-TO263-3`, `D2PAK-TO263-5`
  - `TSOT-23-6`, `SC-70-5`, `SC-70-6`, `SOT-553`
- [x] **3D models for the last 14 IC footprints** (done, version 834): `IC-SOIC-20W`, `IC-SOIC-24W`, `IC-SOIC-28W`, `IC-TSSOP-38`, `IC-SMD-4`, `IC-LQFP-64-10X10`, `IC-TQFP-64-10X10`,
  `IC-TQFP-100-12X12`, `IC-SOIC-8-EP`, `IC-TSSOP-16-EP`, `IC-TSSOP-20-EP`, `IC-SSOP-24-EP`, `IC-DFN-10-3X3`, `IC-VSSOP-8`

## Check

- [x] **`COMM-MAX13433E`:** all pins match Analog Devices' (Maxim's) datasheet. Checked by Codex on 2026-12-17.
- [x] **`VREG-XL6019-BOOST`:** part number and maker were the LM2596's. Now XL6019E1, XLSEMI, in version 846.
- [x] **`VREG-XL6019-BOOST`:** its Newark and Farnell numbers were the LM2596's. Now empty, in version 861.
- [x] **Tab pads with no pin:** `TRANSISTOR_NPN` in `SOT-89` and `SOT-223` (pad 4, now C), `VREG-LM2596` (pad 6, now GND). Done in version 846.
- [x] **`VREG` in `SOT-223`:** pad 2 had no pin. Now VOUT, along with the tab. Done in version 859.
- [x] **`VREG` pinouts:** `SOT-223` is wired ground, output, input (1117 types); all the others input, ground, output (78xx types). The device's description says so since version 860.
- [x] **`SOT-89` tab pad:** 3.3 mm long, was 2.0, to cover the metal under the part. Done in version 846.
- [x] **`SOT-89` solder paste:** two openings on the tab pad, 64 % of the metal, after NXP's drawing. Done in version 861.
- [x] **`OPAMP`, pins 1, 5 and 8:** what they do depends on the op amp, so they are now named `P1`, `P5` and `P8`, on those pads in both versions. The description lists 16 op amps. Done in versions 863 to 869.
- [x] **`ADC-ADS130F08`:** renamed `ADC-ADS130E08`, the part its symbol and pins match. Done in version 870.
- [x] **`CPU-PIC32MX795F512L`, pin 86:** was named `VREG`, but is `VDD` in the datasheet. Now `VDD6`. Done in version 870.
- [x] **`CODEC-PCM2900`, pin 17:** was `VCCP1L`, now `VCCP1I`. Done in version 870.
- [x] **`IO-SC16IS752`:** pins 9, 10, 11, 13 and 14 are now named for both SPI and I2C. With SPI, pin 14 (`SDA`) must be tied to VSS. Done in version 863.
- [x] **Pin names misspelled:** `ADC-MCP3304` `DGND`, `DAC-MCP4725` `A0`, `ADC-MAX11060` `CASCOUT`, `IC-AMP-LM486X` `VO1`. Headings of `IC-AMP-LM486X` (LM4862) and `IO-PCA9306`. Done in version 870.
- [x] **`VREG-XL6019-BOOST`:** pin 2 was `!ON!/OFF`, but the chip is on when it's high. Now `EN`, and the description is the XL6019's. Done in version 862.
- [x] **`VREG-ENABLE`, pin 4:** is now `FB/NR/NC`, because it differs between the regulators it stands for. Done in version 862.
- [x] **`LED` `-3MM-THRU`:** had the order numbers of a surface-mount RGB LED. Now empty. Done in version 862.
- [x] **`SENSOR-CURRENT-ACS712`:** had no 3D model. Done in version 862.
- [x] **Silkscreen on the pads** of `SOT-89` and `SOT-223`, and the value text of `FUSE-1206`. Done in version 862.
- [x] **`C-POLARIZED`:** 0402 to 1210 have their own footprints, `C-POL-0402` to `C-POL-1210`, with a + by pad 1. The cans `C-E-3` to `C-E-10` got a + too. Done in version 871.
- [x] **`C-POLARIZED` 3D models:** all 18 sizes have one, 16 of them new. Done in versions 873 to 888.
- [x] **`C-TANT-7343-31`:** merged into `C-POLARIZED` as `-7343-31`, with a + on the board, KEMET's pads and a 3D model. Done in versions 889 to 891.
- [x] **Origin not in the middle of the pads:** `D2PAK-TO263-5` (0.44 mm) and `SOT-89` (0.05 mm). Moved, 3D models too. Done in versions 893 to 895.
- [x] **JLCPCB position of `D2PAK-TO263-5`:** measured in the preview on 2026-12-17. hendley shifts the LM2596S (C347421) 1.1 mm and the XL6019 (C73018) 1.0 mm toward the leads; checked again with that in. See [jlc-placement-check.md](jlc-placement-check.md).
- [x] **JLCPCB position of `SOT-89`:** the 2SD882 (C842818) sat about 0.32 mm toward the tab. hendley shifts it 0.35 mm toward the leads; checked again with that in, 2026-12-17.
- [x] **3D model colours and marks**, 2026-12-17, checked on the test board `steinmetz-model-check`:
  - `CONN-DB09F -RH` (model `CONN-DB-09F-RH`, Amphenol LD09S33E4GV00LF): pink faces now black plastic, the shell, flange and jack posts steel. Versions 896, 900 and 901.
  - `CONN-DB09M -RH` (model `CONN-DB-09M-RH`, Amphenol LD09P33E4GV00LF): was one flat grey; now a steel shroud, flange and posts, gold pins and a black housing. Version 899.
  - `INDUCTOR -7.3X6.6` (model `L-SMD-7.3X6.6`): the "Marking" letters on top removed. Version 898; version 897 updated the model to the hub's newest copy first.
  - `C -1210` (model `C-1210`): it was a polarized capacitor's model with a bar at one end; the bar is removed. Version 902.
  - These four models were linked to separate files in the hub. An edit only stays with the model after the link is broken, and Fusion refuses to save a model whose library copy is older than the hub's (Update to Latest first).
- [x] **`C-1206` 3D model:** the "muRata" logo on top removed. Version 903.
- [x] **Old text on the large FET packages:** `8-POWERVDFN`, both `NEXPERIA_CCPAK1212` footprints and `INF-PG-HSOF-8-1-1-V` now have the standard name and value text. Version 904.
- [x] **Skill notes:** never delete footprint rectangles; how to change an existing 3D model (hub links, Update to Latest, face colours). 2026-12-17.
- [ ] **`tmp` project:** the board file `steinmetz-jlc-ic-test` refuses to delete through the API (`InternalValidationError`); delete it by hand.
- [x] **`holla-library-showcase`:** updated from library version 907 and saved, 2026-12-17. `UPDATE 'holla';` in the schematic and board, then `PullPCB3DCmd` in the 3D board; the part-number markings stayed.
- [x] **`IO-PCA9306`:** its pads were short for its VSSOP-8, 0.25 x 0.5 mm; TI advises 0.30 x 0.85 mm. Done in version 820.
- [x] **`BATTCHARGER-LTC4079`:** its signal pads were short, 0.45 mm; the datasheet advises 0.70 mm. Done in version 820.
