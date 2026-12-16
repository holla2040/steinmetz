# Moving old designs to the new `holla` library

The library's names, pads and diode orientation changed on 2026-12-16. This is what changed, what it does to a design made before
then, and how to move one over. The same map is in [`library-migration.json`](library-migration.json), for a tool to read.

- **Old library:** version 762 or earlier. **Read up to:** version 797.
- **Done** means it is in the library. **Planned** means agreed, not done yet: don't migrate with those rows until they are.
- **Tried on one copy of a real design so far,** and only the library update. See [what the update does](#what-fusions-library-update-does).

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

Angles are counterclockwise. They were worked out from the old footprints' pad positions. A tool must not trust this table alone: **compare where
pads `A` and `C` are on the board before and after.** `D-0603` keeps its name, so only the pad sizes tell old from new.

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
| `LED` | `LED` | `-0603` → `-0603-CHIP`, `-0805` → `-0805-CHIP` (795) |

- **The two bold ones had the wrong label.** `DIODE-SMB` always had the smaller SMP footprint, and `ZENER-DO-214AC(SMB)` the SMA one. Check which part was
  really bought before migrating either.
- **`ZENER` changes symbol.** The old one stands up with the cathode at the top; `D-ZENER` lies flat with the cathode on the right. Add 90° to the symbol and its pins
  land exactly where they were (tested).
- `DIODE`, `DIODE-SCHOTTKY` and `DIODE-ZENER` keep their drawings. Only names change.
- **The symbol name `D` changed owner** (787). It was the symbol of `DIODE-SS36`, now `D-SS36`. `D` is now the plain diode, formerly `DIODE`.

## Changed without a new name

- **R and C pads, 0402 to 2512 (version 777).** Smaller, with wider gaps. Every old pad centre is inside the new pad, the closest by 0.09 mm (`C-0402`), so a track that
  ended on a centre should stay connected. One that ended near a pad's edge may not.
- **They are shared.** The 0805 inductor uses `R-0805`, `TESTPOINT` 0603 uses `R-0603`, and `C-POLARIZED` uses the `C` footprints.
- **Courtyards and text** changed too. Names already moved by hand on a board (smashed) probably keep their old size and place.
- **`C-1210` lost its dot (778).** If a polarized part sits there, it now has no mark.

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

1. **Make a copy** [the safe way](#copying-a-design) and work on that. Open its schematic and board.
2. **Record the board:** every part's name, device, footprint, position, angle and side, the net and board position of every pad, and the DRC errors.
3. **List what will change,** from the map. Stop on any part that is on neither list and no longer in the library.
4. **Change the parts,** first with the library update, then `REPLACE` for renamed ones. One kind of part at a time, not all at once.
5. **Turn the diodes and LEDs** by the angle in the table.
6. **Check against the record.** For every part: same position and side, every pad on the same net, and pads `A` and `C` on the same side of the part as before.
   Any difference that isn't a planned one means stop.
7. **DRC and airwires.** Compare with step 2 and look at every new one. ERC on the schematic.
8. **Look at it:** each `+` at the anode, names readable, 3D view.
9. **Placement file:** run `hendley pcba`. Migrated diodes have new footprint names, so hendley no longer turns them. Check every polarized part in JLCPCB's preview.

## What Steinmetz needs: `steinmetz migrate`

Not built yet. It would follow the usual loop: read, work out, write, read back.

- `steinmetz migrate --dry-run` reads the open design, applies the map and prints steps 2 and 3. It changes nothing.
- `steinmetz migrate` does steps 4 to 7 on an open copy, and stops at the first part whose pads don't end up on the right nets. It never saves.
- It works out each diode's angle from the old and new pad positions, and uses the table only as a cross-check.
- It ignores `planned` rows, and refuses to run if the library is older than a row it needs.

`REPLACE` and `ROTATE` work from a script, so all of it can be built.

## Keeping this up to date

Every library change that renames, removes, turns or resizes something gets a row here and in the `.json`, with the library version, **in the same sitting**. New diode
footprints get a new name where hendley has a correction for the old one (`data/cpl-rotations.json`), so that old boards keep it.
