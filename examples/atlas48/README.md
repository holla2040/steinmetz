# Atlas-48 · Revision 1

See the [optimized four-layer layout and routing comparison](four-layer/README.md) for the routed companion projects. The files here remain the original placement controls.

Atlas-48 is a paired placement and routing benchmark. The [EAGLE schematic](eagle/atlas48.sch) and [board](eagle/atlas48.brd) use embedded libraries. Open the [KiCad project](kicad/atlas48.kicad_pro) with its adjacent local libraries and rules. Both projects are generated directly, with no conversion between them.

**This is an unrouted regression fixture. Do not fabricate it.** The symbols use passive pins for connectivity tests. The generic regulators, connectors, relay, MOSFETs and other footprints are functional models. The load values are test inputs. No component ratings, USB compliance, analog accuracy, thermal behavior or isolation distances have been qualified.

## What to measure

- Both boards start with 85 components, 69 nets and 277 connected terminals. Expect 208 missing connections in KiCad before routing. All 48 processor terminals have a partner. The pin assignments follow the [STM32F103x8 LQFP48 pinout](https://www.st.com/resource/en/datasheet/stm32f103c8.pdf#page=26). Some alternate functions require firmware configuration.
- The 130 × 108 mm two-layer board has four mounting holes and 17 fixed connectors. Retain the no-placement and no-routing rectangle from (7,59) to (24,64) mm. All coordinates here are measured from the top left, with Y increasing downward. EAGLE uses the opposite Y direction.
- U2 and U3 model the 12 V to 5 V to 3.3 V chain. The ferrite bead feeds AVDD. Treat the three U1 digital supply pins as sharing 120 mA equally for this test only. Expect 40 mA each, plus a separate 10 mA analog load. The sum applies to the common feed. Do not count the same current again on the return or infer regulator input current without conversion data.
- K1 and K2 consume 80 and 120 mA. External loads on J16 and J17 draw 500 mA and 1 A. Expect 1.7 A on their shared supply with all four on, excluding the regulator branch. Q1 through Q4 conduct these currents in their drain-source paths. Their gate resistors and flyback diodes provide separate placement targets.
- U5 models the [ADS1115 16-bit converter](https://www.ti.com/lit/ds/symlink/ads1115.pdf). Four RC filters feed both U5 and U1 analog inputs to stress placement. Keep C24 near U5 VDD. The converter sits at the edge of the input area so its I²C and ready signals can exit toward the processor. The USB data lines, dual SPI ports, RS-485 and relay drive paths provide competing routing demand.
- The analog input rectangle spans (9,37) to (44,57) mm. Only ANALOG-class traces and GND should cross it. KiCad enforces this for tracks and vias with a named area and custom rule. EAGLE marks the area on tDocu and assigns the same net classes. Its drawing is a guide, not automatic enforcement. There is no ground split. Keep the analog filter parts inside this rectangle and digital parts outside when evaluating placements. No galvanic isolation is claimed.

## Metadata and maintenance

The electrical attributes live on component instances in both schematics. Load groups have CURRENT_<group>_A, SUPPLY_<group> and RETURN_<group> fields. SHARE_CORE specifies equal splitting. BYPASS_FOR names the target reference and terminal. MAX_DRAIN_A constrains an existing path and does not add load. These are fixture conventions for future optimizer and lint support. Net classes use nominal test widths, independent of the current attributes.

Always revise both editions together. Edit [the generator](../../scripts/atlas48.py), bump REV for a design revision, then run from the Steinmetz root with project dependencies installed.

```sh
python scripts/atlas48.py
python -m pytest tests/test_atlas48.py -q
```

Generation replaces both design pairs and the KiCad libraries. Save experimental edits in separate working copies. The regression tests detect stale outputs, check pin-to-pad mapping and inspect instance attributes. With KiCad 10 available they also run ERC, export the actual schematic netlist, import the EAGLE PCB independently, run native board DRC with schematic parity, and inject one clock trace and one analog trace in a temporary copy. Only the clock should trigger the analog-area rule. Run the native tests for every revision. Opening the EAGLE schematic in Fusion remains a separate compatibility check.
