# Does shorter estimated wiring improve Fusion routing?

**The originals routed better overall.** They left 44 nets open versus 54 and needed 209 vias versus 268. Five original placements left fewer nets open, four pairs tied, and only Motor Shield V2 improved on that measure after annealing. The original PCA9685 was the sole run with no open nets and no DRC errors.

The modeled 18.9% airwire reduction translated to 9.7% less routed copper overall. Even on the 282 nets both placements completed, the annealed layouts used 10.6% less copper, at the cost of 59 additional vias. The increase in errors came from acute angles (648 → 852). Other active errors fell from 155 to 142.

**Implication for placement.** Keep several legal candidates per board and include the original as a fallback. Rank them first on connectivity and critical nets, then check new DRC errors, vias and length. For example, the optimized METRO saved ten vias but left both USB data lines open. The Motor Shield closed one more net overall, yet its remaining airwire length nearly doubled.

## Results

Each cell compares the original placement on the left with the best off-board annealing run on the right. Seed identifies the selected placement from the [recorded trials](anneal-boards.md). Both layouts started unrouted.

| Board | Seed | Trace mm | Vias | Open nets | Airwires | DRC errors |
|---|---:|---:|---:|---:|---:|---:|
| PCA9685 Servo Driver | 2040 | 1,115.4 → 940.4 | 24 → 40 | 0 → 4 | 0 → 6 | 0 → 0 |
| METRO 328 | 2040 | 1,504.1 → 1,329.0 | 46 → 36 | 4 → 6 | 23 → 20 | 221 → 243 |
| BNO055 IMU | 77 | 346.3 → 363.9 | 23 → 23 | 2 → 3 | 13 → 16 | 73 → 70 |
| Feather RP2040 | 2040 | 533.1 → 649.2 | 28 → 39 | 25 → 25 | 39 → 50 | 11 → 5 |
| PowerBoost 500C | 77 | 272.8 → 335.1 | 9 → 15 | 2 → 3 | 2 → 5 | 120 → 135 |
| Motor Shield V2 | 42 | 1,360.6 → 1,224.3 | 36 → 42 | 6 → 5 | 14 → 13 | 185 → 198 |
| MAX31865 RTD | 123 | 209.8 → 149.0 | 6 → 6 | 1 → 4 | 5 → 7 | 61 → 74 |
| Qwiic Joystick | 77 | 351.5 → 266.7 | 5 → 5 | 1 → 1 | 4 → 2 | 4 → 33 |
| Qwiic OpenLog | 21 | 327.8 → 280.8 | 9 → 11 | 1 → 1 | 9 → 8 | 35 → 73 |
| GPS-RTK2 | 7 | 849.8 → 663.0 | 23 → 51 | 2 → 2 | 14 → 11 | 93 → 163 |
| **Total** |  | 6,871.3 → 6,201.6 | 209 → 268 | 44 → 54 | 123 → 138 | 803 → 994 |

Trace length includes copper on unfinished signals. A board can look shorter simply because it has more connections left to make. An open net has at least one remaining airwire. Several airwires on the same net count as one open net. Net counts are summed by board.

## Comparing the same connections

This table restricts copper and vias to multi-contact nets that finished on **both** layouts. The last column measures the straight-line gaps across **all** unfinished connections. It does not predict the length of the traces needed to finish them.

| Board | Grid (mil) | Shared nets | Shared mm | Shared vias | Airwire mm |
|---|---:|---:|---:|---:|---:|
| PCA9685 Servo Driver | 8 | 42 | 873.1 → 768.4 | 20 → 35 | 0.0 → 33.9 |
| METRO 328 | 4 | 46 | 1,334.9 → 1,139.8 | 40 → 36 | 156.8 → 138.6 |
| BNO055 IMU | 4 | 13 | 324.5 → 306.5 | 21 → 20 | 47.0 → 37.6 |
| Feather RP2040 | 3.75 | 21 | 339.0 → 410.5 | 13 → 25 | 300.9 → 281.4 |
| PowerBoost 500C | 12.5 → 8 | 14 | 146.0 → 156.8 | 8 → 11 | 6.1 → 18.5 |
| Motor Shield V2 | 9 | 52 | 1,101.5 → 1,081.9 | 31 → 33 | 44.2 → 81.0 |
| MAX31865 RTD | 8 | 15 | 175.7 → 143.2 | 4 → 6 | 21.4 → 38.4 |
| Qwiic Joystick | 25 → 12.5 | 10 | 351.5 → 266.7 | 5 → 5 | 27.7 → 10.4 |
| Qwiic OpenLog | 12.5 → 3 | 19 | 327.8 → 280.8 | 9 → 11 | 38.2 → 23.3 |
| GPS-RTK2 | 2 | 50 | 838.7 → 639.6 | 23 → 51 | 39.8 → 31.1 |
| **Total** |  | 282 | 5,812.7 → 5,194.1 | 174 → 233 | 682.0 → 694.3 |

PowerBoost, Joystick and OpenLog used different grids within each pair. The job reports give the actual grids. The input for both versions used the same router settings, with the default pass requesting 5 mil. Fusion chose its own winning job. The [CSV](routing-offboard.csv) records pass names, layer counts, grids, percentages and open signal names. Differences in the selected jobs limit how much we can attribute to placement alone.

## Design rules

The main table counts active errors after routing, excluding approved findings, warnings and airwires. The board-specific rules and existing issues differ. The table below separates errors before routing from those first seen afterward, matching by the project's DRC error keys. An existing error can disappear.

| Board | Before routing | New errors | Warnings after routing |
|---|---:|---:|---:|
| PCA9685 Servo Driver | 0 → 0 | 0 → 0 | 0 → 0 |
| METRO 328 | 84 → 84 | 137 → 159 | 0 → 0 |
| BNO055 IMU | 2 → 0 | 71 → 70 | 0 → 1 |
| Feather RP2040 | 11 → 5 | 0 → 0 | 0 → 0 |
| PowerBoost 500C | 26 → 27 | 94 → 108 | 0 → 0 |
| Motor Shield V2 | 5 → 0 | 180 → 198 | 0 → 1 |
| MAX31865 RTD | 0 → 0 | 61 → 74 | 0 → 0 |
| Qwiic Joystick | 4 → 4 | 0 → 29 | 0 → 0 |
| Qwiic OpenLog | 4 → 4 | 31 → 69 | 2 → 2 |
| GPS-RTK2 | 17 → 17 | 76 → 146 | 0 → 0 |
| **Total** | 153 → 141 | 650 → 853 | 2 → 4 |

| Active error after routing | Original | Optimized |
|---|---:|---:|
| Acute Angle | 648 | 852 |
| Board Outline Clearance | 118 | 118 |
| Overlap | 17 | 17 |
| Component Exclude Clearance | 8 | 0 |
| Copper - Restrict Clearance | 5 | 0 |
| Copper Width - Net Class: 2 gnd | 2 | 2 |
| Copper Width - Net Class: 3 usbvcc | 2 | 2 |
| Copper Clearance | 2 | 2 |
| Copper Width - Net Class: 1 power | 1 | 1 |

## Procedure and limits

- Windows, Fusion Insider 2707.1.38. Each trial imported a disposable EAGLE copy from the off-board gallery. The original placement kept the designer's part coordinates. Both copies retained the same contacts, polygons and rules. The experiment removed existing signal wires and vias. It does not compare against the designer's finished routing.
- Check position, angle, side and lock flags against each input, recalculate polygons with `RATSNEST;` and run DRC. Run `AUTO;` once through `Electron.run`, export the raw result, then recalculate and run DRC again. Use the live connectivity after that check, even when the router reports 100%. No manual repairs or rerolls.
- Verify placements are unchanged and count each signal's vias and trace centerlines against the exported board, including inner copper layers and arcs. Exclude vertical via travel and polygon area. The workflow closes only its own unsaved scratch document after measurement.
- A [separate MAX31865 pilot](fusion-auto-undo.md) encountered an undo warning through the preview command API. The comparison excludes the pilot. No changes to production designs or cloud files were required.
- GPS-RTK2 kept its four-layer stack and its ground pours on layers 2 and 15. Fusion warned about potential via conflicts with those disabled routing layers. Both trials continued with the existing two outer routing layers. The first launch on the original returned without starting a job. After checking that there were still no signal wires or vias, we relaunched it. All new DRC findings on both GPS trials were acute angles.
- One completed autoroute per layout measures this workflow. It does not establish the best possible route, electrical performance or readiness for fabrication.

## Reproduce

The original measurements are under `output/routing-offboard/electron/`. Each trial has a router report, before and after JSON, a raw export and a recalculated `.routed.brd`. With the project installed, the first command validates those local files offline. To run a fresh batch, generate the [off-board exports](anneal-boards.md#run-locally), open Fusion at Home with no documents and connect the bridge. Use a separate output directory for each experiment.

```sh
python scripts/route_boards.py
python scripts/route_boards.py --fusion --output output/new-routing-trials
```

The GPS layer prompt requires a response in Fusion. For this benchmark we chose Yes on both scratch copies. Use `--boards max31865 joystick` to run just those two pairs. If a run stops, investigate its scratch document before resuming. The script skips complete trials with matching inputs and refuses to overwrite partial trials.
