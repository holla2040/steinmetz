# Feather routing feedback in Fusion

**91 of 91 connections, 37 of 37 multi-contact nets, 58 vias, 781.34 mm of
two-layer trace and zero new DRC violations.** The 30 existing board outline
clearance errors remain. This is a routing experiment, unsuitable for fabrication.

I started with the [escape placement](placement-strategies.md#fusion-autorouting)
of Limor Fried / Adafruit Industries' Feather 32u4 Basic Rev B. I kept the
original board outline, pours, 8 mil trace and clearance rules, 15.5 mil drill
minimum and all net assignments. Fusion Insider 2707.1.38 on Windows checked
the boards. The exported result has the same contact references on all 80
signals as the input. Only the 37 signals with multiple contacts need routing.

## Checked trials

The first two rows use Fusion's built-in `AUTO;`. Starting with 08, a custom
two-layer router plans the traces and vias outside Fusion. Fusion then imports
the copper, refills the ground pours, runs DRC and measures the board. The
feedback loop combines automated path searches with manual decisions about
placement, obstacles and local trace edits. IDs also cover offline candidates,
so there are gaps between Fusion checks.

| ID | Change | Connected | Airwires | Open nets | Trace mm | Vias | Active DRC | New DRC |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| 00 | Escape baseline | 70.33% | 27 | 16 | 465.19 | 27 | 115 | 85 |
| 01 | Move Y1 and turn it 180° | 71.43% | 26 | 15 | 483.48 | 26 | 116 | 86 |
| 08 | First grid paths | 49.45% | 46 | 27 | 823.61 | 59 | 68 | 38 |
| 10 | Snap endpoints and split branches | 100% | 0 | 0 | 830.77 | 59 | 48 | 18 |
| 25 | Leave ground to the pours | 85.71% | 13 | 1 | 698.07 | 53 | 32 | 2 |
| 26 | Route ground except three pour contacts | 100% | 0 | 0 | 781.38 | 58 | 31 | 1 |
| 27 | Alternate placement | 100% | 0 | 0 | 779.85 | 62 | 30 | 0 |
| 28 | Move C7 down on 26 | 100% | 0 | 0 | 781.23 | 58 | 32 | 2 |
| 29 | Offset the 3.3 V trace | 100% | 0 | 0 | 781.23 | 58 | 32 | 2 |
| 30 | Add a bend and move C7 left | 100% | 0 | 0 | 781.59 | 58 | 32 | 2 |
| 31 | Check revised endpoints, one stub | 100% | 0 | 0 | 781.34 | 58 | 33 | 3 |
| **32** | **Align C7 with the revised endpoints** | **100%** | **0** | **0** | **781.34** | **58** | **30** | **0** |
| 33 | Reimport Fusion's export of 32 | 100% | 0 | 0 | 781.34 | 58 | 30 | 0 |

The percentage is `100 × (91 − remaining airwires) / 91`, using the sum of
contacts minus one per multi-contact net. This measures outstanding work
after refill. For example, the native baseline job report credited 26
predefined connections and reported 82.4%. Its checked board still had 27
airwires. Partially connected trees can also contain isolated wire fragments,
so interpret the percentage alongside the airwire and open-net counts.

Trace length sums planar wire centerlines on layers 1 and 16. It excludes
vertical travel and polygons. I checked live Fusion lengths and via counts
against board XML. Active DRC excludes airwires. New DRC compares the active
error multiset against the original unrouted escape board. After the first
AUTO job, Fusion displayed an internal undo recording warning. I re-read
the scratch board and verified its export. The separate replay of 32 used
fresh documents and reproduced the final metrics.

## What changed

- **Placement.** Trial 32 moves C7, C9, R2, R3, R4, R5, R6, R8, R9 and Y1.
  R7, the MCU, connectors, headers and all other parts keep their escape
  positions. Moving C9 opened an exit from MCU pin 26. Flipping Y1 put the
  resonator pads in pin order. The native trial alone gained one connection.
- **Search.** A multi-source A* search joins successive contacts to the
  existing tree on a 0.102 mm grid. It charges for length, turns, layer
  changes and competition for space. Repeated conflicts raise the cost
  locally. Once conflicts clear, a final pass tries cheaper paths with the
  neighbouring copper fixed. A conflict-free grid is only a candidate.
- **Feedback.** Trial 08 left many tiny gaps in Fusion. Exact terminal
  coordinates and explicit branch junctions resolved those gaps. Trial 10
  exposed component overlaps and USB cutout violations. Trial 25 showed
  how much ground the pours alone missed. Routing most of ground explicitly
  while letting the pours connect the LED cathode and two slotted USB
  supports cleared the crossing near VBUS. The final hand-tuned repair
  moves C7 to (20.275, 17.5) mm and bends the nearby 3.3 V trace.
- **Selection.** Require zero opens and zero new DRC first. Trial 32 saves
  four vias versus 27 at a cost of 1.49 mm. The total length of an incomplete
  board is a poor ranking criterion. The early checks also show why reaching
  100% alone is insufficient.

## Replay

This is a fixture-specific experiment. The planner assumes the Feather
outline, packages, stack and original clearances. The placements and final
C7 edit are recorded decisions. The program reruns the negotiated routing
search. It does not infer those placement decisions on arbitrary PCBs.

From the Windows checkout with the project installed, use the local unrouted
escape copy at `output/routing-feedback/escape-00.brd`. Start Fusion at Home,
with its bridge running and no documents open. The following commands use
GCC 13.3 in Ubuntu WSL and the project Python environment on Windows.

```powershell
wsl.exe --exec g++ -std=c++17 -O3 scripts/feather_feedback/maze.cpp -o output/routing-feedback/maze
.\.venv\Scripts\python.exe scripts/feather_feedback/feedback.py output/routing-feedback/escape-00.brd output/routing-feedback/new-trial.brd --solver output/routing-feedback/maze --wsl --fusion
```

Use a fresh output name for each trial. The solver writes a per-round log.
With `--fusion` the script measures both boards, closes only its own checked
scratch copies and writes a JSON comparison. Omit that flag to plan offline.
Use `--alternate` for 27 or `--raw` for 26. Different standard library shuffle
implementations may produce different paths. The repair refuses a mismatch.
The local board files, measurement records and interactive replay stay in
the ignored output folder. The board itself is not distributed in this repo.

Before considering hardware, resolve the inherited outline violations and
review component bodies, decoupling, USB pair routing, power widths, ground
return paths and timing. The search does not enforce these electrical or
mechanical requirements.
