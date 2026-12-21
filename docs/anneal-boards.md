# Placement trials on 11 boards

[Watch Atlas-48 start off board](http://127.0.0.1:8166/#atlas48) or
[anneal from the original layout](http://127.0.0.1:8164/#atlas48).
Atlas-48 is the last board in Play all. Its model comes directly from
`scripts/atlas48.py`. The 17 connectors remain fixed, the four mounting
holes and the orange keepout stay clear, and the blue region is reserved
for the eight analog filter parts. The search includes 12 bypass pairs.

Each start mode has six seeds and 40,000 trials per seed. Seed 2040 won
both sets. Estimated non-ground airwires went from 2440.30 mm to
2096.66 mm with off-board starts and 1984.76 mm with original starts.
These are fresh placement experiments. They do not change the saved
four-layer board or measure routed trace length. The historical comparisons
below cover the original ten designs.

## Gallery controls

[Watch the randomized runs](http://127.0.0.1:8166/) or open
`output/annealing-offboard/index.html` offline. Use **Play all** for a tour
or select a board and seed. Start returns to the off-board arrangement.
**View result** jumps to the original and optimized layouts at the same scale.
Click a part in either view to highlight it in both. **Enlarge optimized**
shows the result alone. The Back view keeps the same coordinates as the Front.

## Starting outside the board

The solver scatters unlocked components around the perimeter without overlapping
their rectangular envelopes. It shuffles insertion order and evaluates up to
16 random in-bounds poses per part against the current pin positions, collision
cost and any specified pair targets. The remaining off-board parts still count
toward wire length. The resulting arrangement starts 40,000 annealing trials.
The viewer interpolates the real insertion steps and subsequent samples.
The original panel uses the source file coordinates and rotations.

In the first off-board batch, 59 of 60 searches passed the placement model.
Feather RP2040 seed 42 retained 0.075 mm² of conflict. The best of six seeds
per design reduced the combined non-ground airwire estimate from 5602.88 to
4543.32 mm (18.9%). See the [Fusion routing comparison](routing-offboard.md) for all ten pairs.
The optimized layouts used less copper but left more nets open overall.

The earlier [original-start gallery](http://127.0.0.1:8164/) and
`output/annealing-comparison/` retain the prior measurements below.

## Fusion measurements for original starts

Each [source board](eagle-tests.md) was compared with its shortest modeled
placement using separate, unrouted copies. Fusion imported both, recalculated
airwires with RATSNEST and ran DRC. Element coordinates, rotations, faces and
locks matched the files. Measurements below are Fusion airwire lengths
excluding GND. They differ from model estimates because the optimizer uses
pad-centre minimum spanning trees and Fusion accounts for copper geometry.

| Board | Moved | Locked | Seed | Original mm | Placed mm | Reduction | DRC before → after |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| PCA9685 | 25 | 13 | 42 | 797.49 | 554.99 | 30.4% | 0 → 0 |
| METRO 328 | 47 | 13 | 123 | 1275.49 | 1021.09 | 19.9% | 84 → 86 |
| BNO055 | 16 | 10 | 123 | 213.69 | 163.35 | 23.6% | 2 → 0 |
| Feather RP2040 | 43 | 12 | 21 | 684.70 | 607.10 | 11.3% | 11 → 5 |
| PowerBoost 500C | 27 | 10 | 7 | 167.25 | 147.35 | 11.9% | 26 → 26 |
| Motor Shield V2 | 32 | 18 | 77 | 1098.43 | 925.91 | 15.7% | 5 → 0 |
| MAX31865 | 18 | 7 | 42 | 168.59 | 133.33 | 20.9% | 0 → 0 |
| Qwiic Joystick | 8 | 15 | 123 | 254.02 | 207.94 | 18.1% | 4 → 4 |
| Qwiic OpenLog | 15 | 12 | 7 | 221.67 | 184.56 | 16.7% | 4 → 4 |
| GPS-RTK2 | 49 | 17 | 21 | 707.34 | 566.49 | 19.9% | 17 → 17 |
| Total | 280 | 127 | | 5588.67 | 4512.11 | 19.3% | 153 → 142 |

**Use METRO seed 7 for further work.** Fusion measured 1021.10 mm and
84 errors, avoiding both new copper-clearance errors for 0.01 mm more length.
Its board is in `alternates-7/metro328-placed.brd`. The table retains
the shortest modeled result to apply the same selection rule to all ten.
OpenLog was rerun after including six copper strokes on the resonator that
extended beyond its pads. This removed the new clearance errors.

Including GND, the shortest placements reduced total Fusion airwire length
from 5749.73 to 4707.92 mm (18.1%) while increasing airwire count from
776 to 789. Neither metric establishes routability. Check decoupling,
silkscreen, ground return, antenna clearance, orientation of the IMU,
heat dissipation and access to indicators and test points before routing.

## Model and limits

The explicit lock lists in `scripts/anneal_boards.py` cover mating connectors,
switches, programming headers, the joystick, standoffs, holes and fiducials.
Artwork and board features stay in place. Single test pads, solder jumpers,
LEDs and the soldered GPS backup cell are movable. Parts retain their side.
Bottom parts translate without rotation. Other parts can rotate in 90° steps.

The solver uses a 0.05 mm grid, 0.12 mm box separation, 0.35 mm edge margin
and a rising overlap penalty. It models component faces separately, blocks
through contacts on both faces and splits the shield's Arduino footprint into
three header groups. It approximates outlines and component bodies with
rectangles and selected keepouts. The footprint model omits some copper
shapes and rounded corners. DRC counts include existing errors.

Each board used seeds 123, 77, 7, 2040, 42 and 21 for 40,000 proposals each.
59 of 60 produced checked results. Feather RP2040 seed 7 retained about
0.145 mm² of modeled conflict and has no export. The first sample reflects
grid snapping and board bounds. The original column uses unsnapped inputs.

## Run locally

From the Windows checkout with project dependencies installed, replay saved
trials or run a new batch into a separate output folder.

```sh
python scripts/anneal_boards.py --replay --serve --port 8166
python scripts/anneal_boards.py --output output/annealing-comparison --replay --serve --port 8164
python scripts/anneal_boards.py --output output/new-trials --workers 4 --serve --port 8165
```

Use `--from-original` for an original-start batch. A fresh batch fetches the pinned designs and validates their hashes. It saves
`trials.csv`, `comparison.csv`, recorded poses, a standalone HTML viewer and
unrouted input and placed EAGLE copies. Original files are unchanged. The
local server also streams new seed searches without writing them to disk.
Fusion measurements in `fusion.csv` and the gallery come from the separate
Fusion checks for this experiment. A fresh offline batch leaves those
columns blank until measurements are available.
