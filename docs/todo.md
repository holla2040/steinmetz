# To do

Open work on the `holla` library. Tick an item when it's done, and say which library version has it.

## Symbols

- [ ] **Short pins on every part we change.** Open the symbol and set the pin length to *short*, for the parts below and for every part changed from now on.
  Changing the length moves the point where a wire connects, so a schematic that uses the part needs its wires checked after a library update.
  - **SOIC-8:** `SO08`, `AMP-OPAMP-DUAL`, `OPAMP`, `AMP-LT1167`, `IC-AMP-LM486X`, `ADC-INA219`, `DCDC-ADM660`, `IC-DRIVER-RS485`, `MEMORY-EEPROM`, `MEMORY-SERIALFLASH`,
    `POWER-MIC2026`, `RTC-DS1337S`, `RTC-MCP7940N`, `SENSOR-CURRENT-ACS712`, `SENSOR-CURRENT-CSA-1V`, `SENSOR-TC-MAX31855`, `SENSOR-TEMP-LM75`, `VREG-MIC4681`
  - **SOIC-16:** `SO16`, `ADC-MCP3304`, `IC-DRIVER-MAX3232`, `IO-HC4051`, `IO-TPL7407L`
  - **SSOP-28:** `CODEC-PCM2900`, `IC-DRIVER-FT232R`, `IO-MCP23017`
  - **TSSOP-28:** `IO-PCA9685`, `IO-SC16IS752`
  - **MSOP-8:** `AMP-INA225`, `RTC-DS1339A`, `SENSOR-TEMP-TMP75`
  - **MSOP-10:** `ADC-ADS1015`
  - **SOIC-14:** `SO14`, `COMM-MAX13433E`
  - **TSSOP-8:** `MEMORY-SERIALFLASH`, listed under SOIC-8 (same symbol)
  - **SOIC-20W:** `74*245`
  - **SOIC-24W:** `MOTOR-A3982`
  - **SOIC-28W:** `IO-MCP23017`, listed under SSOP-28 (same symbol)
  - **TSSOP-38:** `ADC-MAX11060`
  - **SMD-4:** `OPTO-LTV817`
  - **LQFP-64:** `COMM-FT4232H`
  - **TQFP-64:** `ADC-ADS130F08`
  - **TQFP-100:** `CPU-PIC32MX795F512L`
  - **SOIC-8-EP:** `VREG-LM22674`
  - **TSSOP-16-EP:** `VREG-LM46002`
  - **TSSOP-20-EP:** `BATTCHARGER-LTC3106`
  - **SSOP-24-EP:** `POWER-VNQ5050AK-E`
  - **DFN-10-3X3:** `BATTCHARGER-LTC4079`
  - **VSSOP-8:** `IO-PCA9306`
  - **SOT-23-3:** `FET-NCH`, `FET-PCH`, `FET-NCH-DEPLETION`, `VREG-SOT23-3`, `ZENER-3TERM-PIN1-2`, `ZENER-3TERM-PIN1-3`, `TRANSISTOR_NPN`, `TRANSISTOR_PNP`, `VREF`, `ESD-GSOTXXC`,
    `PROTECTION-DUAL-AZ23CXXX`, `SENSOR-TEMP-MCP970X`, `SENSOR-HALLEFFECT-DRV5053`
  - **SOT-23-5:** `VREG-ENABLE`, `DCDC-TPS61040`, `VREG-MCP73831`
  - **SOT-23-6:** `VREG-MT3608`
  - **SOT-223:** `VREG`, `TRANSISTOR_NPN`
  - **SOT-89:** `TRANSISTOR_NPN`
  - **Small SOTs:** `DAC-MCP4725`, `VREG-SOT6`, `IC-EEPROM-AT24MAC402-STUM-T`, `VREG-ADR36X`, `VREG-LM2734Y`, `GATE-AND-SINGLE`, `PROTECTION-USBUF`, `ESD-TPD2E001`
  - **DPAK:** `FET-NCH`, `FET-PCH`, `FET-NCH-DEPLETION`, `FET-FDD4141`, `VREG`
  - **D2PAK:** `VREG`, `VREG-LM2596`, `VREG-XL6019-BOOST`
  - **Diodes and LEDs:** every device in the tables of [library-migration.md](library-migration.md)

## Packages

- [x] **First four SOT footprints** (done, version 837): `SOT-23-3`, `SOT-23-5`, `SOT-23-6`, `SOT-223`. Pin 1 at the lower left with a dot, name below, value above, 3D models, checked at JLC.
- [x] **The larger ones** (done, version 845): `DPAK-TO252`, `D2PAK-TO263-3`, `D2PAK-TO263-5`, `SOT-89`, and `SOT223` merged into `SOT-223`. Same layout, checked at JLC. Replaced footprints are named `OLD-DO-NOT-USE-*`.
- [x] **`D2PAK-TO263-3`:** 3D model moved 3.5775 mm onto its pads. Done in version 847. Moving a footprint's origin doesn't move its model.
- [x] **`D2PAK-TO263-3`:** two lead drawings moved from the bottom silkscreen to the top. Done in version 846.
- [x] **DPAK at JLC:** hendley now shifts the three tested parts 1.0 mm toward the leads, and the preview shows them centred.
- [x] **The small ones** (done, version 857): `TSOT-23-6`, `SC-70-3`, `SC-70-5`, `SC-70-6`, `SOT-553`; `SOT23-6` merged into `SOT-23-6`, `SOT95P280X100-5N` into `SOT-23-5`. Same layout, 3D models, previewed at JLC.
- [x] **`SC-70-6` and `SOT-553` pads:** now the makers' land patterns, 0.35 x 1.00 mm (ST) and 0.30 x 0.67 mm (TI). Done in version 858.
- [x] **`SOT-23-5` merge, AT24MAC402:** fits, checked against Atmel's own datasheet (8807E).
- [ ] **`SOT-23-5` merge, ADR36x:** check the package and pins against Analog Devices' own datasheet. Their site timed out.
- [ ] **`SOT-23-6` pads:** the rows are 2.34 mm apart; the MT3608 datasheet suggests 2.60 mm. Kept as they were.
- [ ] **Update the description field** of the packages changed on 2026-12-16. The 22 `IC-` footprints got new descriptions when they were drawn; check the rest.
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

- [ ] **`COMM-MAX13433E`:** check the pins against Maxim's own datasheet.
- [x] **`VREG-XL6019-BOOST`:** part number and maker were the LM2596's. Now XL6019E1, XLSEMI, in version 846.
- [x] **`VREG-XL6019-BOOST`:** its Newark and Farnell numbers were the LM2596's. Now empty, in version 861.
- [x] **Tab pads with no pin:** `TRANSISTOR_NPN` in `SOT-89` and `SOT-223` (pad 4, now C), `VREG-LM2596` (pad 6, now GND). Done in version 846.
- [x] **`VREG` in `SOT-223`:** pad 2 had no pin. Now VOUT, along with the tab. Done in version 859.
- [x] **`VREG` pinouts:** `SOT-223` is wired ground, output, input (1117 types); all the others input, ground, output (78xx types). The device's description says so since version 860.
- [x] **`SOT-89` tab pad:** 3.3 mm long, was 2.0, to cover the metal under the part. Done in version 846.
- [x] **`SOT-89` solder paste:** two openings on the tab pad, 64 % of the metal, after NXP's drawing. Done in version 861.
- [ ] **`OPAMP`, pins `ON5` and `NC8`:** pads 5 and 8 are swapped between its SOIC-8 and DIL versions.
- [ ] **`ADC-ADS130F08`:** check the part number. No datasheet was found under that name; its pins were checked against the ADS130E08.
- [ ] **`CPU-PIC32MX795F512L`, pin 86:** named `VREG`, but `VDD` in the datasheet.
- [ ] **`CODEC-PCM2900`, pin 17:** named `VCCP1L`, but `VCCP1I` in TI's datasheet.
- [ ] **`IO-SC16IS752`, pin 14:** named `VSS14`, but it is `SDA` in I2C mode.
- [x] **`IO-PCA9306`:** its pads were short for its VSSOP-8, 0.25 x 0.5 mm; TI advises 0.30 x 0.85 mm. Done in version 820.
- [x] **`BATTCHARGER-LTC4079`:** its signal pads were short, 0.45 mm; the datasheet advises 0.70 mm. Done in version 820.
