# What should go next to a pin?

Keep the default airwire placer for a first layout. Add **affinity** when you
know which device a passive serves. Try **escape** when nearby pads block
routes. Use **congestion** to explore alternative paths for crowded buses.
To watch parts move, try [simulated annealing on the Feather](annealing.md).
There are also [ten additional EAGLE test boards](eagle-tests.md).

![Four placements of the same six-channel board](img/placement-strategies.svg)

The upper panels have identical signal length. The pin-aware layout puts
C1 beside U1 and cuts the sum of their supply and return pad distances
from 22.33 to 2.01 mm. Neither of those nets participates in the default
signal objective.

## Preview on a Fusion board

Use the active board and the existing GROUP selection or give an explicit
list. In these examples U1 stays fixed. Substitute your own references.

```sh
steinmetz place --dry-run
steinmetz place --dry-run --strategy affinity --only C1 C2 --pair C1=U1 --pair C2=U1
steinmetz place --dry-run --strategy congestion --only R1 R2 R3 R4
steinmetz place --dry-run --strategy escape --only R1 R2 R3 R4
steinmetz place --dry-run --strategy escape --only C1 R1 R2 --pair C1=U1
```

Dry runs read the design, report positions and skip Fusion DRC and placement
commands. Removing `--dry-run` uses the existing write and verification path.
Check the document, geometry, actual airwires and DRC before saving.
Use an unrouted copy for experiments. See the live Fusion check below.

## What changes

[Steinmetz's normal placement](PLACE.md) provides a common starting point.
It minimizes estimated signal length using a minimum spanning tree (MST),
with crossing, orientation and optional spacing costs. Each new strategy
retains these costs and adds its own term during a second search. This
separates what we reward from how we search for it.

- **Affinity** adds four times the sum of distances from each shared pad on
  the movable part to the nearest same-net pin on its named anchor. The pair
  provides explicit local intent even for ignored, hidden or poured nets.
  The global signal list stays unchanged. The search can jump directly to
  neighborhoods around anchor pins and the closest package edge for buried
  pins. Each movable part can have one anchor. Check that the parts share
  the intended supply as well as ground. A single common net suffices.
  Multiple capacitors can target the same pin. This estimates proximity.
  Loop inductance also depends on the actual return path, vias and stackup.
  See [Analog Devices on decoupling and return paths](https://www.analog.com/en/resources/analog-dialogue/articles/2022/09/02/02/40/what-are-the-basic-guidelines-for-layout-design-of-mixed-signal-pcbs.html).
- **Congestion** divides the board into 2 mm squares. Each signal airwire
  contributes its length in each square divided by 2 mm, sampled at intervals
  of at most 1 mm. The sum of squared tile loads adds one mm of cost per
  unit. Crowded parallel nets can incur a cost even if they never cross.
  The tile origin matters. This estimates demand without measuring available
  tracks. [OpenROAD's routability-driven placement](https://openroad.readthedocs.io/en/latest/main/openroad/gpl/README.html)
  is a related example of feeding congestion information into placement.
- **Escape** adds 6 mm for each signal edge where both simple paths hit pad
  copper. It tries a straight section followed by a 45° diagonal and the
  reverse order. Each path needs clearance plus half a nominal 0.15 mm
  trace width. Moving a part can also block routes between two fixed parts,
  so the score includes those paths. The estimator projects all copper pad
  boxes onto one layer, exempts boxes containing an endpoint and treats
  other boxes as obstacles even on the same net. Rotated rectangles are
  bounded conservatively. Existing traces, vias, pours, copper keepouts and
  mutual trace conflicts are outside this estimate.

The weights in [strategies.py](../src/strategies.py) are initial heuristics.
Pairing also works with congestion or escape. These refinements reuse
Steinmetz's geometry checks and candidate scoring. Each sweep tries
`--rotate` steps and a local `--nudge` window sampled at `--pos-step`.
The extra search also uses `--quench-passes` as its sweep limit and stops
when no candidate improves its cost. The implementation checks the seed
and result for frozen parts, mirrored rotations, displacement, snapping,
component spacing and the rectangular board margin. An illegal seed stops
the refinement. It cannot repair every infeasible board or guarantee a
global optimum.

## Does it help routing?

The [offline comparison](../scripts/compare_placement.py) runs a separate
four-direction A* grid search after placement. The placer never sees the
grid results. Every entry below averages ten routing orders on one layout
per case. Larger numbers mean more MST edges connected. Every layout passed
the placement geometry checks.

| Strategy | Six channels / 12 | Reversed bus / 16 | Feather / 48 |
|---|---:|---:|---:|
| Airwire | 12.0 | 10.3 | 26.7 |
| Affinity | 12.0 | 10.3 | 25.5 |
| Congestion | 12.0 | 10.2 | 25.9 |
| Escape | 12.0 | 9.9 | 27.2 |
| Escape with pairs | 12.0 | 9.9 | 25.3 |

The reversed bus shows the danger of picking a winner from a single run.
Congestion beat airwire in the first three orders, then lost that advantage
across ten. On the Feather, escape won five orders, tied two and lost three.
Its average gain of half an edge is weak evidence. The larger effect was
routing order itself, with the airwire layout ranging from 19 to 32 successes.

### Feather detail

| Strategy | Signal mm | Crossings | Pair mm | Tile pressure | Blocked / 48 |
|---|---:|---:|---:|---:|---:|
| Airwire | 418.79 | 54 | 10.24 | 433.59 | 31 |
| Affinity | 418.79 | 54 | 7.44 | 433.59 | 32 |
| Congestion | 422.24 | 53 | 10.24 | 421.34 | 30 |
| Escape | 418.48 | 55 | 10.24 | 444.21 | 27 |
| Escape with pairs | 418.69 | 57 | 7.53 | 434.16 | 26 |

The combination cleared the most simple paths but had the lowest grid mean.
A pad-clear path can still compete with another trace. The [Fusion routing
comparison](#fusion-autorouting) below checks how the four individual
strategies performed on two layers with vias.

## Live Fusion check

Fusion Insider 2707.1.23 on Windows ran four separate placements of the
Feather rev B board. For each run I removed the original signal wires and
vias from a local EAGLE copy, deduplicated contact references, retained
pours and imported a fresh unsaved document. I ran `RATSNEST;` to initialize
Fusion's airwires after import. Each run used `--only "R*" C7 C9 Y1`, with
`--pair C7=U2 --pair C9=IC1` for affinity. The board supplied 0.2032 mm
clearance and a 0.0635 mm main grid. Placement used one tenth of that grid.
These results differ from the offline grid experiment in both geometry
and measurement.

| Mode | Fusion signal mm | Fusion all nets mm | Model signal mm | Estimated blocked paths |
|---|---:|---:|---:|---:|
| Original | 432.91 | 516.80 | 431.6 | — |
| Airwire | 420.44 | 513.18 | 418.9 | 32/48 |
| Affinity | 420.44 | 513.18 | 418.9 | 32/48 |
| Congestion | 422.53 | 505.85 | 420.5 | 32/48 |
| Escape | 421.84 | 514.12 | 420.3 | 31/48 |

The signal column excludes +3V3, VBAT and GND. Fusion's readings were
taken after DRC because the check refreshed the incremental airwires.
The model and Fusion still differed slightly, including on VBUS.
These lengths describe unrouted connections. They cannot establish final
trace length or routing completion.

All four runs verified 11/11 part origins within 0.05 mm, passed the
pad-position check and left the 23 other elements unchanged. The paired
parts already had a combined distance of 7.75 mm after the airwire stage.
Affinity found no better legal move. Selected parts excluded from signal
scoring can still shift during legalization.

Each run went from 34 active errors to 30, with zero new errors. The
remaining errors were board outline clearance violations. The test board
is unsuitable for fabrication. An earlier run had added an overlap near
R7 because the USB connector mounting pad was offset. The reader now
accounts for the board's long and offset pad elongation rules, converts
inch coordinates to mm and excludes package cutouts from the board bounds.
When the elongation rules are unavailable, the model assumes 100% extension.

### Fusion autorouting

I rebuilt the four placements above from their saved coordinates on fresh
unrouted Feather copies. I verified all 34 elements before and after routing,
including rotation and side. Each copy started with zero signal wires and
vias, the original pours and design rules, and 30 active board outline
clearance errors.

Each trial used Fusion Insider's `AUTO;` once on all signals. The input
requested a 5 mil grid. All four job reports recorded **8 mil**, two layers,
TopRouter, Route and four optimization passes. I ran `RATSNEST;` again and
checked DRC before reading the results. The table counts only the 37 nets
with at least two contacts. An open net has at least one remaining airwire.

| Mode | Trace mm | Vias | Open nets | Airwires | Airwire mm | Active DRC | New DRC |
|---|---:|---:|---:|---:|---:|---:|---:|
| Airwire | 488.02 | 28 | 16 | 27 | 193.09 | 115 | 85 |
| Affinity | 488.02 | 28 | 16 | 27 | 193.09 | 115 | 85 |
| Congestion | 434.86 | 23 | 17 | 29 | 206.50 | 110 | 80 |
| Escape | 465.19 | 27 | 16 | 27 | 208.45 | 115 | 85 |

Trace length sums the centerlines of signal wires on layers 1 and 16,
excluding polygons and vertical via travel. I cross-checked the Fusion
wire lengths and via counts against the exported EAGLE boards. DRC totals
exclude airwires, which have their own column. All new violations were
acute angles. The same 30 outline errors remained on each copy.

**Escape narrowly leads if we rank by open nets, then airwires, new DRC,
vias and trace length.** Airwire and affinity had identical placement,
wire and via geometry. Congestion saved five vias against airwire but
left A0 and A2 open while closing A1.

Only Y1 changed between airwire and escape. It moved about 1 mm and rotated
180°. Escape closed `3` and `N$11` while leaving `2` and `11` open. Those
two swaps account for 21.66 mm of the apparent 22.83 mm trace saving.
Airwire had 15.36 mm less remaining straight-line airwire length. The
eventual cost of finishing either layout is unknown.

For a direct comparison, these are the **same 17 nets** fully connected in
all four runs. Congestion had the longest traces on that subset.

| Mode | Trace mm on shared nets | Vias on shared nets |
|---|---:|---:|
| Airwire | 223.06 | 14 |
| Affinity | 223.06 | 14 |
| Congestion | 238.00 | 13 |
| Escape | 222.30 | 14 |

**Check ground after refilling the pours.** The router reported 82.4%
of connections finished for airwire, affinity and escape, and 81.3% for
congestion. It credited 26 or 27 predefined connections out of 91. After
routing and refill, GND alone had 11 or 12 open connections, up from
one or two before routing. The table uses the final checked board.
Thirteen nets remained open in every trial, including GND, +3V3, VBUS
and USB D−. None of these test boards is ready for fabrication.

This is a single trial per mode on one board with three unique placements.
The [routing feedback experiment](routing-feedback.md) starts from escape
and records the changes needed to close the remaining connections in Fusion.

## Reproduce

From the checkout with the project installed, run the two synthetic cases and
tests with no Fusion session.

```sh
python scripts/compare_placement.py --shuffles 7
python -m unittest discover -s tests -t .
```

For the third case, download [Adafruit's Feather 32u4 Basic rev B board](https://github.com/adafruit/Adafruit-Feather-32u4-Basic-Proto-PCB/blob/42d06b39d8afeb23881364d3a9fabe1cc80b6dd5/Adafruit%20Feather%2032u4%20Basic%20rev%20B.brd)
by Limor Fried / Adafruit Industries. The benchmark reads a local copy.
The board is not redistributed here.

```sh
python scripts/compare_placement.py --shuffles 7 --feather "Adafruit Feather 32u4 Basic rev B.brd"
```

- Both synthetic boards have fixed U1, J1 and J2, one movable series resistor
  per channel and C1 paired to U1. The second reverses eight channels.
- The Feather experiment moves 11 parts (`R*`, C7, C9, Y1) with 19 fixed.
  C7=U2 and C9=IC1 are experimental assignments. The reader is specific to
  this fixture. It takes pad geometry and net connectivity, approximates
  packages by padded copper envelopes, omits artwork and uses a rectangular
  50.8 × 22.86 mm boundary. It discards original routing. These scores do
  not evaluate Adafruit's finished layout.
- All runs use 90° steps, 0.05 mm placement grid, 0.1 mm clearance, 1 mm
  edge margin and six sweeps per stage. Pair distances are measured for all
  strategies and optimized only in the two paired runs.
- The grid uses one layer, 0.15 mm pitch and nominal width, pad obstacles,
  and a one-cell buffer around occupied tracks. Order is input, shortest
  first, longest first, then seven shuffles with seed 2040. There are no
  vias or retries. Tests share a netlist, placement and pad model. The ten
  orders measure sensitivity on the same board. Real manufacturability
  and electrical performance require separate checks.
