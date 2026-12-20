# Watch the Feather placement search

[Watch all ten full-board runs and compare Fusion results](anneal-boards.md).

With the project installed, run these commands from the checkout.

```sh
python scripts/fetch_eagle.py --feather
python scripts/anneal_feather.py output/eagle-tests/feather-32u4-unrouted.brd --serve --port 8167
```

Open [the local viewer](http://127.0.0.1:8167/). It starts with a replay.
Click IC1 or another part to follow its trail. Use Space to pause or resume,
the arrow keys to step between samples, and **View result** to compare both layouts.
The default seed is 123. Change **Seed** and press **Run annealing** to stream
another search. The browser replays the result at a slower speed. The server
binds to loopback and computes new runs in memory.

The command writes a standalone replay (`output/feather-offboard/index.html`), a
JSON history and a separate `feather-123.brd`. Rerun with `--seed N` to export
another seed. Omit `--serve` for offline use. The source is
[Adafruit Feather 32u4 Basic rev B](https://github.com/adafruit/Adafruit-Feather-32u4-Basic-Proto-PCB/blob/42d06b39d8afeb23881364d3a9fabe1cc80b6dd5/Adafruit%20Feather%2032u4%20Basic%20rev%20B.brd).
The preparation script keeps the original file, removes signal wires and vias
in a copy, deduplicates repeated contact references and preserves both pours.

## What moves

All 21 electrical parts can move and rotate in 90° steps, including the MCU,
charger, regulator, resonator and LEDs. The export locks X3 (USB), X1 (battery),
JP1 and JP3 (headers), SW1 (reset), U$31 and U$32 (mounting holes), U$34 and
U$35 (fiducials). Two drilled holes and four artwork elements stay put.
The demo uses a 0.05 mm grid, 0.21 mm separation, 0.60 mm edge margin, three
top copper restrictions and extra clearance around holes and fiducials.

The default demo starts from a seeded random arrangement outside the board.
It places the movable parts one at a time before cooling. At completion the
viewer shows the unmodified source placement on the left and the checked
result on the right. Select a part to highlight it in both views.
The off-board run with seed 123 measured 434.53 mm versus 498.49 mm in the
original model. The earlier Fusion measurements below apply only to runs
started from the original placement. Use `--from-original` to reproduce those.

Early proposals include jumps, swaps and rotations. The search sometimes
accepts a worse score to get past local minima. As temperature drops, the
typical move shrinks and the cost of overlapping parts rises. Only nets
touched by a proposal need new minimum spanning trees. GND has a pour and is
excluded from the Feather wire score. The search adds twice the shared-pad
distances for seven experimental pairs, including ground pins.

```text
C7=U2  C9=IC1  C8=IC1  C14=IC1  Y1=IC1  C6=X3  C3=U3
```

The viewer interpolates poses between real samples every 100 trials, with
more playback time for early exploration. The counters show sampled scores.
The original layout preserves its source coordinates. Percent changes use the original
unsnapped input. A local repair looks for nearby free sites if conflicts remain.
Only the best checked placement by combined score can be exported. If none
passes, the run fails. The preview uses simplified bodies and rectangular
geometry. Fusion DRC and routing still matter.

## Feather results for original starts

Six runs of 40,000 trials each reached zero modeled overlap. The input measured
498.49 mm in the wire model. Seed 123 had the best combined score and accepted
5,326 moves. Two seeds made the wire estimate worse.

| Seed | Airwire model (mm) | Paired pads (mm) |
| ---: | ---: | ---: |
| 123 | 422.41 | 26.24 |
| 77 | 442.08 | 28.31 |
| 7 | 443.48 | 29.48 |
| 2040 | 496.36 | 83.96 |
| 42 | 520.73 | 36.62 |
| 21 | 535.53 | 85.42 |

Fusion imported the two unrouted boards independently. After RATSNEST and DRC,
all 34 positions and orientations matched the export, as did the nine locks.

| Fusion measurement | Original | Seed 123 |
| --- | ---: | ---: |
| Non-ground airwire length (mm) | 499.90 | 423.00 |
| All airwire length (mm) | 516.80 | 449.28 |
| Airwires including GND | 64 | 70 |
| GND airwires | 1 | 7 |
| Component exclude errors | 4 | 0 |
| Board outline errors | 30 | 30 |

Total airwire length fell 13.1%. All six additional airwires were ground
connections. Check ground continuity and routing before adopting this layout.
Both copies have zero routed wires and vias.

## Use the solver on a Fusion selection

```sh
steinmetz place --strategy anneal --seed 123 --steps 40000 --dry-run
steinmetz place --strategy anneal --only C1 U1 --pair C1=U1 --refine-only --dry-run
```

Use an unrouted copy. Selection, locks, grid, rotation, net filters and
displacement limits come from the normal placer. The demo's extra keepouts,
lock list and pairs are specific to that fixture. Both ends of a pair may move.
Selected parts without scored nets can move to avoid conflicts. The annealer
uses its own wire, pair and overlap objective. Crossing and halo weights and the
other strategies' quench controls do not apply. With `--refine-only` the default
movement limit is 5 mm. Without `--dry-run`, only the checked final poses go
through the usual Fusion write path.

See also the [ten additional EAGLE designs and placement results](eagle-tests.md).
