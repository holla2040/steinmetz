# Moving old designs to the new `holla` library

The library's names, pads and diode orientation changed on 2026-12-16. This is what changed, what it does to a design made before
then, and how to move one over. The same map is in [`library-migration.json`](library-migration.json), for a tool to read.

- **Old library:** version 762 or earlier. **Read up to:** version 908. Versions 896 to 907 changed only 3D models, text and descriptions. Version 908 shortened the `SOT-23-6` pads on the inside (rows 2.6 mm apart, outer edges unchanged): on an updated board, run DRC in case a track ended under the old inner pad edge. Details in [`todo.md`](todo.md).
- **Done** means it is in the library. **Planned** means agreed, not done yet: don't migrate with those rows until they are.
- **`steinmetz migrate` does the work.** See [the steps](#steps-for-one-design). Tried on one copy of a real design so far, comet.

## You may not need to migrate

A design keeps its own copy of every part, so an old board still opens, routes and exports as before. Migrate when you are going to
revise it. To reorder an unchanged board, leave it alone: hendley's rotation fixes still match its old footprint names.

**Never mix the two on one board without checking every diode.** Old and new ones face opposite ways at the same angle.

## The one that can hurt: diodes turn round

Old diode footprints mostly have the cathode on the right. New ones have it on the left, to match JLCPCB. If the footprint is swapped and
the angle is left alone, **anode and cathode trade places on the copper.** So each swapped diode must also be turned:

| Old footprint | New footprint | Old cathode side | Add to the angle | Status |
|---|---|---|---|---|
| `DO-214AC(SMA)` | `D-SMA-DO214AC` | right | 180° | Done, 783 |
| `DO-214AA(SMB)` | `D-SMB-DO214AA` | left | 0° | Done, 793 |
| `DO-214AB` | `D-SMC-DO214AB` | right | 180° | Done, 793 |
| `DO-220AA` | `D-SMP-DO220AA` | right | 180° | Done, 793 |
| `D-SOD123` | `D-SOD-123` | right | 180° | Done, 792 |
| `D-SOD323` | `D-SOD-323` | right | 180° | Done, 793 |
| `D-SOD523` | `D-SOD-523` | right | 180° | Done, 793 |
| `D-0603` | `D-0603` | left | 0° | Done, 793 |
| `LED-0603` | `LED-0603-CHIP` | top | 270° | Done, 794 |
| `LED0805` | `LED-0805-CHIP` | top | 270° | Done, 795 |
| `DO-41` | `D-DO-41` | right | 180° | Done, 793 |
| `D1005` | `D-1005` | right | 180° | Done, 799 |
| `LL-34` | `D-LL-34` | right | 180° | Done, 799 |
| `SMINI2-F5-B` | `D-SMINI2` | right | 180° | Done, 799 |
| `VMN2` | `D-VMN2` | right | 180° | Done, 799 |
| `DO-35` | `D-DO-35` | right | 180° | Done, 799 |
| `DO-15` | `D-DO-15` | right | 180° | Done, 799 |
| `LED3MM` | `LED-3MM-THRU` | right | 180° | Done, 799 |
| `DO-214ABOLD` | `D-SMC-DO214AB` | left | 0° | Done, 799 |

Angles are counterclockwise. They were worked out from the old footprints' pad positions. A tool must not trust this table alone: **compare where
pads `A` and `C` are on the board before and after.** `D-0603` keeps its name, so only the pad sizes tell old from new.

## ICs: pin 1 moves to the upper left

ICs are being redrawn one package at a time with pin 1 at the upper left, counting down, at 0°. Older ones had it at the lower left, so a swapped part must be turned.

| Old footprint | New footprint | Old pin 1 | Add to the angle | Status |
|---|---|---|---|---|
| `SO08` | `IC-SOIC-8` | lower left | 90° | Done, 804 |
| `SO-08`, `SOP08`, `SOIC8`, `IC-SO8` | `IC-SOIC-8` | lower left | 90° | Done, 806 |
| `IC-SO16` | `IC-SOIC-16` | lower left | 90° | Done, 808 |
| `SSOP28`, `SSOP28DB` | `IC-SSOP-28` | lower left | 90° | Done, 810 |
| `TSSOP28` | `IC-TSSOP-28` | lower left | 90° | Done, 810 |
| `MSOP8`, `MSOP8-3MMX3MM` | `IC-MSOP-8` | lower left | 90° | Done, 813 |
| `MSOP10_0.5` | `IC-MSOP-10` | lower left | 90° | Done, 813 |
| `SO14` | `IC-SOIC-14` | lower left | 90° | Done, 813 |
| `TSSOP8` | `IC-TSSOP-8` | lower left | 90° | Done, 813 |
| `SO20W` | `IC-SOIC-20W` | lower left | 90° | Done, 818 |
| `SO24W` | `IC-SOIC-24W` | lower left | 90° | Done, 818 |
| `SO28W` | `IC-SOIC-28W` | lower left | 90° | Done, 818 |
| `TSSOP38` | `IC-TSSOP-38` | lower left | 90° | Done, 818 |
| `LTV817` | `IC-SMD-4` | lower left | 90° | Done, 818 |
| `LQFP64-OLD` | `IC-LQFP-64-10X10` | lower left | 90° | Done, 818 |
| `SQFP-S-10X10-64` | `IC-TQFP-64-10X10` | lower left | 90° | Done, 818 |
| `TQFP100-12X12-PT` | `IC-TQFP-100-12X12` | lower left | 90° | Done, 818 |
| `SOIC08` | `IC-SOIC-8` | lower left | 90° | Done, 818 |
| `MRA08B` | `IC-SOIC-8-EP` | lower left | 90° | Done, 819 |
| `HTSSOP16` | `IC-TSSOP-16-EP` | lower left | 90° | Done, 819 |
| `TSSOP20-PAD` | `IC-TSSOP-20-EP` | lower left | 90° | Done, 819 |
| `POWERSSO-24` | `IC-SSOP-24-EP` | lower left | 90° | Done, 819 |
| `DFN10-3X3` | `IC-DFN-10-3X3` | lower left | 90° | Done, 819 |
| `PSOP-8` | `IC-VSSOP-8` | lower left | 90° | Done, 819 |
| `SOIC127P600X175-8N` | `IC-SOIC-8` | upper left | 0° | Done, 804 |

**Moved to `IC-SOIC-16`, version `-SOIC-16`:** `SO16`, `IO-HC4051`, `IO-TPL7407L` (no version name before), `ADC-MCP3304` (`SO16`) and `IC-DRIVER-MAX3232` (`-SO16`).

**Moved to `IC-SSOP-28`, version `-SSOP-28`:** `IO-MCP23017` (`SS`), `IC-DRIVER-FT232R` (`L`) and `CODEC-PCM2900` (no version name before).

**Moved to `IC-TSSOP-28`, version `-TSSOP-28`:** `IO-SC16IS752` (no version name before) and `IO-PCA9685` (`-TSSOP28`).

**Moved to `IC-MSOP-8`, version `-MSOP-8`:** `RTC-DS1339A`, `AMP-INA225` (no version name before) and `SENSOR-TEMP-TMP75` (`DGK`).

**Moved to `IC-MSOP-10`, version `-MSOP-10`:** `ADC-ADS1015` (`-MSOP10`).

**Moved to `IC-SOIC-14`, version `-SOIC-14`:** `SO14` and `COMM-MAX13433E` (no version name before).

**Moved to `IC-TSSOP-8`, version `-TSSOP-8`:** `MEMORY-SERIALFLASH` (`-8-TSSOP`).

**Moved in version 818**, one device per footprint:

| Device | Old version | New version, on the `IC-` footprint of that name |
|---|---|---|
| `74*245` | `DW` | `-SOIC-20W` |
| `MOTOR-A3982` | none | `-SOIC-24W` |
| `IO-MCP23017` | `SO` | `-SOIC-28W` |
| `ADC-MAX11060` | none | `-TSSOP-38` |
| `OPTO-LTV817` | none | `-SMD-4` |
| `COMM-FT4232H` | `L` | `-LQFP-64-10X10` |
| `ADC-ADS130F08`, now `ADC-ADS130E08` (870) | none | `-TQFP-64-10X10` |
| `CPU-PIC32MX795F512L` | `PT` | `-TQFP-100-12X12` |

**Moved in version 819**, one device per footprint:

| Device | Old version | New version, on the `IC-` footprint of that name |
|---|---|---|
| `VREG-LM22674` | none | `-SOIC-8-EP` |
| `VREG-LM46002` | none | `-TSSOP-16-EP` |
| `BATTCHARGER-LTC3106` | none | `-TSSOP-20-EP` |
| `POWER-VNQ5050AK-E` | none | `-SSOP-24-EP` |
| `BATTCHARGER-LTC4079` | none | `-DFN-10-3X3` |
| `IO-PCA9306` | none | `-VSSOP-8` |

`IC-TSSOP-16-EP` has TI's recommended signal pads (PWP0016G), because the lead heels hung off the pads of `HTSSOP16`. The pad centres moved 0.1 mm inward.
`IC-SOIC-8-EP` and `IC-SSOP-24-EP` keep their old pads. The other three got longer signal pads in version 820, so after the turn their pad centres are up to 0.12 mm (`TSSOP20-PAD`),
0.18 mm (`PSOP-8`) and 0.075 mm (`DFN10-3X3`) from the old ones. `steinmetz migrate` won't stop on any of the six for pad shift: its limit is 0.6 mm.

**Moved to `IC-SOIC-8`, version `-SOIC-8`:**

| Old version | Devices |
|---|---|
| none | `SO08`, `SENSOR-CURRENT-CSA-1V`, `DCDC-ADM660`, `SENSOR-TC-MAX31855`, `RTC-MCP7940N`, `VREG-MIC4681`, `POWER-MIC2026`, `SENSOR-CURRENT-ACS712` (818) |
| `-SO08` | `AMP-OPAMP-DUAL` (804), `OPAMP`, `SENSOR-TEMP-LM75`, `MEMORY-EEPROM` |
| `-SOIC8` | `IC-AMP-LM486X`, `ADC-INA219` |
| `-S8`, `-8-SOIC`, `-SO8` | `AMP-LT1167`, `MEMORY-SERIALFLASH`, `IC-DRIVER-RS485` |

`SENSOR-CURRENT-ACS712` moved from `SOIC08` to `IC-SOIC-8` in version 818. `IC-DRIVER-RELAY` still uses `SO16`, with pads set wider apart. `SO16` already has pin 1 upper left.

- The 90° is worked out from the pad positions, not yet tried on a board.
- **`steinmetz migrate` will stop on `SO28W` and `SOIC08`.** It allows a pad to move 0.6 mm. The origin of `SO28W` moved 0.635 mm to the centre of the pads, and the pads of
  `IC-SOIC-8` are 0.61 mm closer in than those of `SOIC08`. It stops after the swap, before the turn, so close without saving. Swap those two by hand.
- **`steinmetz migrate` can't do the dual op-amp:** it has two symbols. It stops and says so. `RTC-DS1337S` only gets the new footprint name.

## SOT: pin 1 at the lower left

SOT footprints have pin 1 at the **lower left** at 0°, counting right, with a dot beside it. The name is below the part and the value above. Done in version 835:

| Old footprint | New footprint | Old pin 1 | Add to the angle |
|---|---|---|---|
| `SOT23-3` | `SOT-23-3` | lower left | 0° |
| `SOT23-5` | `SOT-23-5` | lower left | 0° |
| `SOT95P280X145-6N` | `SOT-23-6` | **upper left** | **270°** |

`SOT-223` keeps its name and angle. Pad sizes didn't change on any of the four. The 270° is worked out from the pads, not yet tried on a board.

| New version | Old version | Devices |
|---|---|---|
| `-SOT-23-3` | `-SOT23` | `FET-NCH`, `FET-PCH`, `FET-NCH-DEPLETION` |
| `-SOT-23-3` | `-SOT23-3` | `VREG-SOT23-3`, `ZENER-3TERM-PIN1-2`, `ZENER-3TERM-PIN1-3` |
| `-SOT-23-3` | `SOT23-3` | `TRANSISTOR_NPN` |
| `-SOT-23-3` | none | `TRANSISTOR_PNP`, `VREF`, `ESD-GSOTXXC`, `PROTECTION-DUAL-AZ23CXXX`, `SENSOR-TEMP-MCP970X`, `SENSOR-HALLEFFECT-DRV5053` |
| `-SOT-23-5` | none | `VREG-ENABLE`, `DCDC-TPS61040`, `VREG-MCP73831` |
| `-SOT-23-6` | none | `VREG-MT3608` |

`VREG-SOT23-3` `-MCP1525` keeps its version name, which is a part number; it only gets the new footprint name.

**DPAK, D2PAK, SOT-89 and SOT-223, version 839.** Pin 1 was already at the lower left, so no turn. They got the same dot and text.

| Old footprint | New footprint | Old version → new version |
|---|---|---|
| `TO252` | `DPAK-TO252` | `FET-NCH`, `FET-PCH`, `FET-NCH-DEPLETION` `-TO252`, `FET-FDD4141` `TO252` → `-DPAK-TO252` |
| `DPAK` | `DPAK-TO252` | `VREG` `-DPAK` → `-DPAK-TO252` |
| `D2PAK` | `D2PAK-TO263-3` | `VREG` `-D2PAK` → `-D2PAK-TO263-3` |
| `TO263-5` | `D2PAK-TO263-5` | `VREG-LM2596` `S`, `VREG-XL6019-BOOST` `-TO263-5` → `-D2PAK-TO263-5` |
| `SOT89` | `SOT-89` | `TRANSISTOR_NPN` `SOT89` → `-SOT-89` |
| `SOT223` | `SOT-223` | `TRANSISTOR_NPN` none → `-SOT-223` |

- **`DPAK` and `DPAK-TO252` number their pads differently.** The tab was pad 2 and is now 3; the right lead was 3 and is now 2. `VREG`'s pins were re-matched, so each signal stays on the same lead.
- **`D2PAK-TO263-3` has a new origin (845),** 3.58 mm from the old one, in the middle of the pads. An updated part lands 3.58 mm out until it is moved back. `steinmetz migrate` allows 0.6 mm, so it
  should stop there. Not tried on a board.
- **Tabs connected (846):** pad 4 of `TRANSISTOR_NPN` in `SOT-89` and `SOT-223` is now on C, and pad 6 of `VREG-LM2596` on GND. Pad 2 of `VREG` in `SOT-223` is on VOUT with the tab (859). An updated board gets airwires there if the tab isn't on that net.
- **`SOT-89` has a longer tab pad (846),** 3.3 mm instead of 2.0, reaching to 0.2 mm from pad 2. Check the tracks under the part.
- **Replaced footprints are now called `OLD-DO-NOT-USE-<old name>`** in the library (840), the ICs' too. Old boards keep the old names.

**Small SOTs, version 848.** No turn for any of them.

| Old footprint | New footprint | Old version → new version |
|---|---|---|
| `SOT23-6` | `SOT-23-6` | `DAC-MCP4725` `SOT` → `-SOT-23-6`; `VREG-SOT6` `-TPS56X200` keeps its name |
| `SOT95P280X100-5N` | `SOT-23-5` | `IC-EEPROM-AT24MAC402-STUM-T` none, `VREG-ADR36X` `-TSOT5` → `-SOT-23-5` |
| `TSOT23-6` | `TSOT-23-6` | `VREG-LM2734Y` none → `-TSOT-23-6` |
| `SC70-5L` | `SC-70-5` | `GATE-AND-SINGLE` `-SOT70-5` → `-SC-70-5` |
| `SOT-323-6L` | `SC-70-6` | `PROTECTION-USBUF` none → `-SC-70-6` |
| `DRL_R-PDSO-N5` | `SOT-553` | `ESD-TPD2E001` none → `-SOT-553` |
| `SOT-323` | `SC-70-3` | `FET-PCH` `-SOT-323` → `-SC-70-3` |

**`SC-70-3` numbers its pads differently:** old 1 (top) is new 3, old 2 is new 1, old 3 is new 2. `FET-PCH` was re-matched, so gate, source and drain stay on the same leads.

**`SC-70-6` (862) and `SOT-553` (858) have new pads.** `SC-70-6`: 0.40 x 1.05 mm, rows 1.85 mm apart (were 0.50 x 1.00, 1.80). `SOT-553`: 0.30 x 0.67 mm, rows 1.48 mm apart (were 0.35 x 0.55, 1.35).
Pad centres moved by 0.025 and 0.065 mm.

## Name changes

**Footprints** (no turn needed)

| Old | New | Status |
|---|---|---|
| `R0402` | `R-0402` | Done, 763 |
| `1206` on a resistor | `R-1206` | Done, 763 |
| `1206` on `FUSE-PTC` | `FUSE-1206` | Done, 768 |
| `R1210` | `R-1210` | Done, 763 |
| `R2512` | `R-2512` | Done, 763 |

**Devices** (all done, 787; SMA, SMB, SMC and SMP versions got their DO names by 790)

| Old | New | Versions that change |
|---|---|---|
| `DIODE` | `D` | `-0603-SOD523` → `-SOD-523`, `-0805-SOD323` → `-SOD-323`, `-1206-SOD123` → `-SOD-123`, `-SMA` → `-SMA-DO214AC`, `-SMB` → **`-SMP-DO220AA`**, `-SMC` → `-SMC-DO214AB`, `-1N4148` → `-DO-35`, `-1N4148-SMD` → `-LL-34`, `-304010008` → `-DO-41`, `-RL201` → `-DO-15`, `-DZ2J150` → `-SMINI2` |
| `DIODE-SCHOTTKY` | `D-SCHOTTKY` | `-DO214AC` → `-SMA-DO214AC`, `-DO220AA` → `-SMP-DO220AA`, `-SOD323` → `-SOD-323`, `-SOD523` → `-SOD-523` |
| `DIODE-ZENER` | `D-ZENER` | `-SOD123` → `-SOD-123`, `-SOD323` → `-SOD-323`, `-SOD523` → `-SOD-523` |
| `ZENER` | `D-ZENER` | `-DO-214AC(SMB)` → **`-SMA-DO214AC`**, `-DO-214AA(SMB)` → `-SMB-DO214AA`, `-SOD123` → `-SOD-123`, `-SOD323` → `-SOD-323` |
| `PROTECTION-TVS` | `D-TVS` | `SOD323-W` → `-SOD-323-W`, `0603` → `-0603` |
| `DIODE-BRIDGE-RECTIFIER` | `D-BRIDGE` | none |
| `LED` | `LED` | `-0603` → `-0603-CHIP`, `-0805` → `-0805-CHIP`, `-3MM-0.1` → `-3MM-THRU` (799) |

- **The two bold ones had the wrong label.** `DIODE-SMB` always had the smaller SMP footprint, and `ZENER-DO-214AC(SMB)` the SMA one. Check which part was
  really bought before migrating either.
- **`ZENER` changes symbol.** The old one stands up with the cathode at the top; `D-ZENER` lies flat with the cathode on the right. Add 90° to the symbol and its pins
  land exactly where they were (tested).
- `DIODE`, `DIODE-SCHOTTKY` and `DIODE-ZENER` keep their drawings. Only names change.
- **The symbol name `D` changed owner** (787). It was the symbol of `DIODE-SS36`, now `D-SS36`. `D` is now the plain diode, formerly `DIODE`.

## Changed without a new name

- **R and C pads, 0402 to 2512 (version 777).** Smaller, with wider gaps. Every old pad centre is inside the new pad, the closest by 0.09 mm (`C-0402`), so a track that
  ended on a centre should stay connected. One that ended near a pad's edge may not.
- **They are shared.** The 0805 inductor uses `R-0805`, `TESTPOINT` 0603 uses `R-0603`. `C-POLARIZED` used the `C` footprints until 871.
- **`C-POLARIZED` 0402 to 1210 have their own footprints (871),** `C-POL-0402` to `C-POL-1210`, with a + by pad 1, on the left. The version names, pads and positions are the same, so nothing turns.
  The cans `C-E-3` to `C-E-10` got a + by their + pad, on the right, and the standard text. The through-hole sizes only got the standard text (872). Every size has a 3D model (888).
- **`C-TANT-7343-31` is now `C-POLARIZED` `-7343-31` (889),** footprint `7343-31` → `C-POL-7343-31`. **Add 180°:** the + pad was on the right and is now on the left. The pads are KEMET's, 2.43 x 2.37 mm
  (were 2.70 x 2.95), and every old pad centre is inside the new pad. The pad names `+` and `-` are the same. Not tried on a board.
- **Keepouts (layer 39, version 798):** 0.10 mm outside the pads or body on 0201 to 0805 chips, `D-0603`, `D-SOD-323` and `D-SOD-523`; 0.18 mm on 1206 and larger chips, `D-SOD-123`,
  SMA, SMB, SMC and SMP. Two neighbours need 0.2 mm or more. That suits JLCPCB for small parts but not next to chips, which need 0.4 to 1.0 mm: check those by eye.
- **Courtyards and text** changed too. Names already moved by hand on a board (smashed) probably keep their old size and place.
- **`IC-TSSOP-20-EP`, `IC-VSSOP-8` and `IC-DFN-10-3X3` got longer signal pads (820).** Every old pad centre is inside the new pad, so a track that ended on one stays connected.
  The pads reach further out, so check the clearances beside them after an update.
- **`C-1210` lost its dot (778).** If a polarized part sits there as a plain `C`, it has no mark: use `C-POLARIZED`.
- **`D2PAK-TO263-5` and `SOT-89` have their origin in the middle of the pads (893).** An updated `D2PAK-TO263-5` lands 0.437 mm toward its leads, and a `SOT-89` 0.05 mm toward its tab. Move them back, or check the tracks.
- **Pins are short (864, 865).** On 85 symbols the wire's connection point is 2.54 mm closer to the body, so check the wires of an updated schematic. What an update does with them hasn't been tried.
- **Pin names (862 to 870).** Same pads, new names:

| Device | Old pin name → new (pad) |
|---|---|
| `VREG-XL6019-BOOST` | `!ON!/OFF` → `EN` (2) |
| `VREG-ENABLE` | `FB` → `FB/NR/NC` (4) |
| `IO-SC16IS752` | `SPI#` → `I2C_SPI#` (9), `CS#` → `CS#_A0` (10), `SI` → `SI_A1` (11), `SCLK` → `SCLK_SCL` (13), `VSS14` → `SDA` (14) |
| `CPU-PIC32MX795F512L` | `VREG` → `VDD6` (86) |
| `ADC-MCP3304` | `DGDN` → `DGND` (9) |
| `DAC-MCP4725` | `AO` → `A0` (6) |
| `ADC-MAX11060` | `CASOUT` → `CASCOUT` (14) |
| `CODEC-PCM2900` | `VCCP1L` → `VCCP1I` (17) |
| `IC-AMP-LM486X` | `V01` → `VO1` (5) |

- **`OPAMP`: pins 1, 5 and 8 are `P1`, `P5` and `P8` (867).** In the DIL version the old names were `ON1` (1), `ON5` (5) and `NC8` (8). In the SOIC-8 version `ON5` was on pad 8 and `NC8` on pad 5,
  so anything wired to those two needs checking by pad number.

## What Fusion's library update does

Tested 2026-12-16 on a copy of comet (33 parts on the board), from its old parts to library version 788, with **Update design from library** on the schematic
and the board open. Fusion 2707.1.23.

- **It matches devices by name.** Renamed and deleted devices are treated the same: `DIODE`, `DIODE-SCHOTTKY`, `PROTECTION-TVS` and `ZENER` were "not found". All five parts that
  use them (`D1`, `D2`, `D3`, `D5`, `D6`) kept their old device and footprint. Nothing was removed, turned or disconnected.
- **The only notice is a small yellow triangle** at the bottom right. Click it to read which devices were missing. The old parts still report the new library version, so
  the version number does not show that a part was missed.
- **Parts with an unchanged name do update.** All `R-0603` and `C-0603` pads changed size and moved by up to 0.06 mm. Every pad kept its net, and no part moved.
- **It empties the copper pours.** That showed as 51 airwires. After refilling there were none. `RATSNEST` does not refill them; `pour.fillVisible = True` does.
- **Names moved by hand keep their old text.** The capacitor names stayed at ratio 14, not 21. Every name on comet had been moved by hand.
- **It filled in empty values.** Four test points went from no value to `TESTPOINTTHRU-1.0` or `TESTPOINTSLOT-1.3`.

So the update alone is not a migration: renamed parts need to be replaced one by one.

## Replacing a renamed part

Tested the same day on `D3` in the copy: `DIODE-SCHOTTKY-DO214AC` to `D-SCHOTTKY-SMA-DO214AC` (named `D-SCHOTTKY-SMA` during the test), through `FusionBridge.execute_commands`. No dialog appeared.

1. Schematic tab: `REPLACE D3 'D-SCHOTTKY-SMA-DO214AC@holla';`. The board follows. The value (`SS34`), symbol position and part position stay.
2. **The anode and cathode are now swapped on the copper, and airwires still read 0.** Only DRC shows it, as 12 *Overlap* errors. Never use the airwire count as the check.
3. Board tab: `ROTATE =R0 'D3';`, which is the old 180° plus the 180° from the table.
4. Refill the pours, then compare pads. `C` was back on `9V0` and `A` on `PS_SW`, both within 0.01 mm of where they were. The overlaps were gone.

DRC went from 5 to 14 *Component Exclude Clearance* items, because the new footprint has a courtyard and comet is packed tightly.

**A `ZENER` part also needs its symbol turned.** Tested on `D6`, `ZENER-DO-214AC(SMB)` to `D-ZENER-SMA-DO214AC` (named `D-ZENER-SMA` during the test):

1. Schematic tab: `REPLACE D6 'D-ZENER-SMA-DO214AC@holla';`. Both nets hold, and Fusion drags the wire ends to the new pins, so they run diagonally.
2. Show the part's sheet (`EDIT .s2;`), then `ROTATE =R90 'D6';`. Both pins land exactly where they were and the wires are straight again.
3. Board tab: `ROTATE =R300 'D6';` (the old 120° plus 180°). Both pads kept their nets, within 0.01 mm of where they were.

Names moved by hand turn with the part on the board, so check where they end up.

## Copying a design

**Copying the project file alone is a trap:** the copy still links to the original schematic and board, so edits would change the original. Copy the schematic and the board,
make a new electronics design, and add them with *Reference a Schematic document* and *Reference a PCB document*. The copied board still links to the original 3D board, so don't push to 3D from it.

## Steps for one design

1. **Make a copy** [the safe way](#copying-a-design). Open its design project, schematic and board. Close the original.
2. **See the plan:** `steinmetz migrate`, with the copy's schematic or board as the active tab. It changes nothing. Check the design name and folder it prints.
3. **Do it:** `steinmetz migrate --apply`. Comet took 20 seconds. It never saves.
4. **Look at it:** each `+` at the anode, names readable, 3D view. Names moved by hand keep their old place and size, so a new `+` may sit close to one.
5. **ERC** on the schematic. Look at every new DRC item.
6. **Save it yourself** if it's right. If not, close all three without saving and nothing has changed.
7. **Placement file:** run `hendley pcba`. Migrated diodes have new footprint names, so hendley no longer turns them. Check every polarized part in
   [JLCPCB's preview](jlc-placement-check.md).

## What `steinmetz migrate` does

`src/migrate.py`. Tested on the comet copy on 2026-12-16 with library version 797: 5 diodes replaced, 28 other parts updated, every pad and pin on its old net, pads
within 0.05 mm on the diodes, no airwires, same wires and vias.

- **Before:** refuses a design with unsaved changes, a part that is planned but not in the library yet, or a library older than the map needs.
- **Change:** library update, `REPLACE` for each renamed part, then the symbol and the footprint turned. The turn is worked out from the positions of pins and pads, and
  must agree with the table above. If not, it stops.
- **Tidy up:** hand-moved names and values back in place, values that the update filled in removed, pours refilled.
- **Check:** every part's device, value, attributes, position and side, every pin's and pad's net and position, wires, vias and airwires, against the start.
- **More *Component Exclude Clearance* items are normal:** comet went from 0 to 4 with library version 798, and to 20 with the larger keepouts of 797. The new footprints have keepouts and nothing moved, so they show parts that were already close.
- **Not supported:** parts with more than one symbol. It says so and changes nothing.
- It needs this source checkout, because the map is read from `docs/library-migration.json` (`--map` for another).

## Keeping this up to date

Every library change that renames, removes, turns or resizes something gets a row here and in the `.json`, with the library version, **in the same sitting**. New diode
footprints get a new name where hendley has a correction for the old one (`data/cpl-rotations/jlcpcb.json`), so that old boards keep it.
