# Atlas-48 · Four-layer routing benchmark

Open **Atlas-48** in the **Atlas-48** project in Fusion Electronics. The integrated cloud document (fdsn, version 3) and Atlas48Parts component library were created directly through Fusion. The [KiCad 10 project](kicad/atlas48.kicad_pro) is local. Keep its adjacent libraries and rule file together.

## Reopened native designs

| Verification | Fusion Electronics | KiCad 10 |
|---|---:|---:|
| Components / nets / terminals | 85 / 69 / 277 | 85 / 69 / 277 |
| Track centerlines (mm) | 2113.988 | 2103.494 |
| Vias | 104 | 104 |
| Open connections | 0 | 0 |
| Active PCB DRC violations | 0 | 0 |

Fusion uses the four-layer preset with internal copper on Route2 and Route63. Its native routing requires exact contact centers. The layout includes short power pad connections, revised RESET and V5 paths, 0.651 mm vias with 0.30 mm drills and a 0.175 mm minimum outer annular ring. Fusion's POWER class minimum was reduced to 0.28 mm for narrow IC launches. Main power tracks retain their wider geometry. This model does not establish current capacity. The KiCad measurements below refer to its own board.

The [live Fusion audit](fusion-audit.json) was taken after closing and reopening the saved design. With the Atlas-48 PCB active in Fusion and Steinmetz installed, run `python -m scripts.atlas48_route.audit_fusion` from the repository root. This reads both products, compares schematic connections, design attributes, board terminals and placement, and runs PCB DRC.

## Results

| Layout | Via penalty | Tracks (mm) | Vias | Opens | KiCad DRC violations | Bypass distance (mm) |
|---|---:|---:|---:|---:|---:|---:|
| Original positions | 830 | 2254.538 | 117 | 0 | 0 | 72.806 |
| Original positions | 1030 | 2323.452 | 110 | 0 | 0 | 72.806 |
| Selected placement | 1030 | 2103.494 | 104 | 0 | 0 | 53.226 |

With matched search costs, the selected design saves 219.958 mm of track and six vias. All runs used the four-layer stack, identical widths, route seed 1 and bend penalty 32. Tracks are the total drawn centerline lengths, excluding barrels, pads and plane paths. Bypass distance sums the straight-line distances from 12 capacitor supply pads to the pins specified by BYPASS_FOR. It fell 26.9%. The USB path reservation also changed, so these improvements measure the combined placement and routing strategy.

All 85 components, 69 nets and 277 terminal assignments are retained. The search moved 68 parts and held all 17 connectors and four mounting holes fixed. Placement seed 23 starts from functional groups, protects the clock and ADC neighborhoods and searches progressively smaller moves using pin spanning trees, extra weight on switched outputs and a bypass distance penalty. The router works on a 0.125 mm grid, prioritizes clocks and wide nets and reroutes competing signals with increasing penalties. Multiple trials traded off length and vias. This is a selected solution with no claim of global optimality.

## Layer plan

| Layer | Copper order | Use |
|---|---|---|
| F.Cu | 1 | Top signals, local power and USB |
| In1.Cu | 2 | Continuous GND pour |
| In2.Cu | 3 | Separate 12 V and 3.3 V pours |
| B.Cu | 4 | Bottom signals and local power |

5 V and filtered AVDD use outer tracks. Through vias have 0.65 mm copper diameter and 0.30 mm drill. The output widths for OUT1 through OUT4 are 0.45, 0.45, 0.60 and 0.80 mm. All four outputs and both USB data paths have zero vias. USB D− and D+ lengths excluding the pull-up spur and resistor bodies are about 60.18 and 60.17 mm. The data lines stay on top over GND. Length agreement alone does not establish differential impedance or USB compliance.

KiCad 10 reported zero DRC violations, unconnected items, schematic parity issues and ERC violations. Checks included a zone refill and a separate check of the saved fills. The analog exclusion rule is enforced in KiCad. The Fusion design preserves the analog placement. Its DRC does not certify analog interference performance.

**Regression fixture only. Do not fabricate.** The generic functional footprints and passive schematic pins limit what ERC and DRC can prove. Widths are benchmark assumptions. Thermal rise, return paths across the split power layer, current capacity, EMC, isolation and component ratings still require engineering review.

## Reproduce from the Steinmetz root

Use Python with project dependencies, a C++17 compiler and KiCad 10. On Windows run the compiler line inside Ubuntu WSL from the same directory. The Python driver can call the resulting executable through WSL. Use --solver and --kicad for alternate executable paths. Choose fresh output folders.

```sh
g++ -std=c++17 -O3 -Wall scripts/atlas48_route/route.cpp -o /tmp/atlas48-route
python scripts/atlas48_route/four.py --output output/selected
python scripts/atlas48_route/four.py --control --output output/control
python scripts/atlas48_route/four.py --control --via-cost 830 --output output/control830
python -m pytest -q tests/test_atlas48.py tests/test_atlas48_route.py
```

The solver is specific to this fixture's dimensions, keepouts, pin geometry and rails. The reproduction commands generate a new KiCad project. They do not edit the saved Fusion cloud document. Apply engineering revisions to both native projects and repeat their checks before replacing reference results.
