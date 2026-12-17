# PCBWay limits for ERC, DRC and assembly

What a board needs to pass a meaningful ERC/DRC for PCBWay fabrication (PCB) and assembly (PCBA).
Rigid FR-4 only. All lengths in mm, converted from mil where PCBWay gives mil.

- **Created:** 2026-12-16, in the layout of [`jlcpcb-limits.md`](jlcpcb-limits.md). No value here comes from JLCPCB.
- **Checked:** 2026-12-16, from the live pcbway.com pages and PCBWay's own rule files ([sources](#sources)). PCBWay changes these; recheck
  if this is more than six months old, or before an order close to a limit.
- **Not checked:** no independent review yet, and the `.dru` lines have not been loaded in Fusion.
- **Fusion parameter names and defaults:** as recorded in `jlcpcb-limits.md`, from `default.dru` in Fusion 2707.1.23.
- **Labels:** *PCBWay* = stated by PCBWay. *Derived* = worked out from PCBWay figures. *Ours* = our choice, no PCBWay figure.
  *Practice* = general DFM advice, not a PCBWay limit.

**PCBWay's pages often disagree with each other.** Some are years old. Where they differ, this document uses the value that satisfies the
most pages and says so in a note. Ask PCBWay before relying on anything looser.

## 1. Pick the profile first

The limits depend on these, so settle them before running DRC:

| Choice | Changes |
|---|---|
| Normal process, or down to the floor | Track/space, rings, hole size, copper to edge. Tighter than normal may cost more or be queried |
| Outer copper: 1, 2, 3 oz or more | Track/space, rings, mask bridge |
| Layers | Inner hole to copper, thinnest board. PCBWay gives **no** different outer track/space for 2 and 4+ layers on its capability page |
| Mask colour: green, or other | Mask expansion and bridge |
| Board edge: routed or V-cut | Copper to edge, holes to edge |
| Assembly or not | Board size, rails, fiducials, spacing |

PCBWay grades its capabilities as normal process, medium difficulty, high difficulty ("non-standard review") and unable to make. Below, **normal** means its
normal process, and **floor** is the smallest value found that it does not send to non-standard review.

## 2. DRC: values to set in Fusion

For **1 oz** outer copper, any layer count. Clearances are between different nets, except `mdSmdSmd`, `mdSmdPad` and `mdSmdVia`, which Fusion
applies within one net.

| Parameter | Checks | Fusion default | PCBWay limit | Set, normal | Set, floor | Basis |
|---|---|---|---|---|---|---|
| `msWidth` | Track width | 0.152 | 0.127 normal, 0.10 minimum | 0.127 | 0.10 | PCBWay. See note 1 |
| `mdWireWire` | Track to track | 0.152 | 0.152 normal, 0.127 medium, 0.10 minimum | 0.152 | 0.10 | PCBWay. See note 1 |
| `mdWirePad` | Track to pad | 0.152 | 0.12 normal, 0.10 minimum; plated *hole* to track 0.35 | 0.152 | 0.15 | Derived: with the pad rings below, the hole is 0.35 or more away |
| `mdWireVia` | Track to via copper | 0.152 | Via to copper 0.20, 0.18 minimum | 0.152 | 0.10 | Derived. See note 2 |
| `mdPadPad` | Pad to pad, SMD pads included | 0.152 | 0.12 normal, 0.10 minimum | 0.152 | 0.127 | PCBWay; the floor is from its KiCad rules. A mask bridge needs more: section 3 |
| `mdPadVia`, `mdViaVia` | Vias to pads and vias | 0.152 | Via ring to SMD pad 0.075 to 0.10 | 0.152 | 0.127 | Ours |
| `mdSmdSmd`, `mdSmdPad` | SMD pad to pad, same net | 0.152 | None stated | 0.152 | 0.152 | Ours |
| `mdSmdVia` | SMD pad to via, same net | 0.152 | 0.075 to 0.10 | 0.152 | 0.10 | PCBWay for the floor. See [vias in pads](#vias-in-pads) |
| `mdDrill` | Hole to hole | **0.152** | Different nets: plated holes 0.45, vias 0.30 | 0.45 | 0.45 | PCBWay. See note 3 |
| `mdCopperDimension` | Copper to board edge, and to non-plated holes | 1.016 | Routed: 0.20 to 0.30. V-cut: 0.35 to 0.40. Non-plated holes: 0.20 | 0.30, or 0.40 V-cut | 0.20, or 0.40 V-cut | PCBWay. See note 4 |
| `msDrill` | Smallest hole | 0.35 | 0.15; 0.20 normal | 0.30 | 0.20 | PCBWay. See note 5 |
| `rlMinPadTop/Inner/Bottom` | Through-hole pad ring | 0.254 | 0.254 normal, 0.203 medium; cannot make less | 0.254 | 0.203 | PCBWay |
| `rlMinViaOuter/Inner` | Via ring | 0.203 | 0.127 normal and 0.10 medium in one table, 0.15 in another | 0.152 | 0.102 | PCBWay. See note 6 |
| `mlMinStopFrame`, `mlMaxStopFrame` | Mask expansion per side | **0.102** | Green 0.05 or more, at most 0.076. Other colours 0.075 | 0.05 green, 0.075 other | same | PCBWay. See note 7 |
| `mlMinCreamFrame`, `mlMaxCreamFrame` | Paste shrink per side | 0 | None stated | 0 | 0 | Ours. PCBWay's Eagle files also use 0 |

**A clean DRC on Fusion's default rules is not a PCBWay pass.** `mdDrill` is below PCBWay's hole spacing, and the mask expansion is above its
stated maximum, which can remove the mask between fine-pitch pads.

1. The capability table gives 5/6 mil (width/space) as normal, 5/5 as medium and under 4/4 as non-standard. The standard table gives 0.10 as the
   minimum for both. PCBWay "strongly suggests" 0.15 or more for both to save cost, so use 0.152 tracks where there is room. Inner layers at 1 oz are 4/5 mil
   normal, 4/4 medium, so the outer value covers them. One page says 3 mil; it is not supported by the capability table at 1 oz.
2. PCBWay does not say if "via to copper" starts at the hole or the ring. Read from the hole, the normal settings give 0.30 and the floor
   settings 0.20. Read from the ring, only 0.20 would pass. PCBWay's KiCad file checks from the hole, at 0.254, which the normal settings meet and the floor does not.
3. `mdDrill` is one value for every hole, so 0.45 covers both. If it flags only via-to-via pairs, 0.30 is the limit for those on different
   nets; check every pair that includes a pad hole by hand before lowering it. Same net: plated holes 0.30, vias 0.15, non-plated holes 0.20. These are from articles
   updated 2025-06-25. The capability table is close (0.406 component holes, 0.28 vias), PCBWay's KiCad file says 0.50, and its Eagle files use 0.254.
4. Routed edge: 0.30 on the tolerance page and in the Eagle files up to 6 layers, 0.25 normal in the capability table, 0.20 the least before PCBWay cuts
   or moves the copper. V-cut: 0.40 in the panel article and KiCad file, 0.35 on the tolerance page. A third page says "0-0.5"; ignore it.
5. The capabilities page charges extra below 0.20; the tolerance page charges extra below 0.30. The quote form has separate choices for 0.15, 0.20, 0.25 and
   0.30 and up, so check the price there. A 0.20 hole needs a board of 1.6 or less, and 0.25 a board of 2.0 or less.
6. 0.15 is the standard table's minimum ring. The advanced table on the same page allows 0.127 as normal and 0.10 as medium.
7. The 0.05 and 0.076 maximum are for green, from the capability table. The 0.075 for other colours is from an article updated August 2020. A 0.025
   expansion is for BGA areas only.

### Other copper weights

Outer layers, normal process first, then medium difficulty:

| Outer copper | Track / space | Via ring | Through-hole pad ring | Green mask bridge |
|---|---|---|---|---|
| 2 oz | 0.178 / 0.203, then 0.152 / 0.178 | 0.178, then 0.152 | 0.305, then 0.254 | 0.127, then 0.102 |
| 3 oz | 0.254 / 0.305, then 0.203 / 0.254 | 0.203, then 0.152 | 0.356, then 0.305 | 0.127, then 0.102 |
| 4 oz | **Ask.** Only the tolerance page covers it: 0.25 / 0.25 | 0.18 | 0.23 | 0.127, then 0.102 |
| 5 oz and more | Not stated | Not stated | Not stated | 0.127, then 0.102 |

The tolerance page's 4 oz figures are smaller than the capability table's 3 oz ones, so don't design to them without asking.

Inner layers, normal: 2 oz 0.152 / 0.203, 3 oz 0.203 / 0.279. **Inner copper is 1 oz by default.**

Raise `msWidth`, every copper clearance and the rings to match.

### As `.dru` lines

For 1 oz, green mask, routed edges, normal process. For the floor, change the lines marked `[floor]` as shown. **Not loaded in Fusion yet.**

```
msWidth = 0.127mm            [floor] 0.1mm
mdWireWire = 6mil            [floor] 0.1mm
mdWirePad = 6mil             [floor] 0.15mm
mdWireVia = 6mil             [floor] 0.1mm
mdPadPad = 6mil              [floor] 0.127mm
mdPadVia = 6mil              [floor] 0.127mm
mdViaVia = 6mil              [floor] 0.127mm
mdSmdPad = 6mil
mdSmdVia = 6mil              [floor] 0.1mm
mdSmdSmd = 6mil
mdCopperDimension = 0.3mm    [floor] 0.2mm    0.4mm for V-cut
mdDrill = 0.45mm
msDrill = 0.3mm              [floor] 0.2mm
rlMinPadTop = 10mil          [floor] 8mil
rlMinPadInner = 10mil        [floor] 8mil
rlMinPadBottom = 10mil       [floor] 8mil
rlMinViaOuter = 6mil         [floor] 4mil
rlMinViaInner = 6mil         [floor] 4mil
mlMinStopFrame = 0.05mm      0.075mm for other colours
mlMaxStopFrame = 0.05mm      0.075mm for other colours
mlMinCreamFrame = 0mm
mlMaxCreamFrame = 0mm
```

The notes to the right are not part of the file. `Board.runDrc(file)` **replaces all** of a board's rules, so never load only
these lines: export the board's own rules, change these values, load the result, then export again and compare.

**PCBWay publishes Eagle `.dru` files**, for 2, 4, 6 and 8 layers with 0.10 or 0.152 tracks. Don't use them unchanged: they are from October 2023, PCBWay gives no
guarantee, and they are looser than its own pages. They set hole spacing to 0.254 (0.10 in one 8-layer file), the pad ring minimum to 0.152 in most, the via ring to 0.10,
and all three same-net SMD checks to 0.

## 3. Checks the rules above do not make

Check these on the footprint, the board or the exported Gerbers. Fusion's newer rule categories can test some of them; that has not been tried here.

| Check | Limit | Basis |
|---|---|---|
| Mask bridge: pad to pad gap, green, under 2 oz | **0.20**, for a 0.10 bridge. Medium difficulty: 0.178 to 0.20 | PCBWay |
| Mask bridge: pad to pad gap, other colours | **0.22**; below it PCBWay says it cannot make the bridge. With 0.075 expansion and its 0.114 normal bridge, 0.264 | PCBWay; 0.264 Derived |
| Mask bridge: pad to pad gap, 2 oz and up, green | 0.23 normal, 0.20 medium | Derived: the bridge plus twice 0.05 |
| Mask opening to neighbouring track | None stated. Standard boards have a mask offset of ±0.076 | PCBWay |
| SMD pad width ("SMT width") | 0.305 normal, 0.229 medium, under 0.178 cannot be made. See note 8 | PCBWay |
| BGA pad diameter | ENIG 0.28 normal, 0.203 medium. HASL 0.305 normal, 0.254 medium | PCBWay |
| Plated hole edge to track | 0.35 | PCBWay |
| Non-plated hole or slot edge to copper | 0.20 | PCBWay |
| Inner layers: hole to copper, 4 / 6 / 8 / 10 layers | 0.178 / 0.203 / 0.229 / 0.254 normal. 0.30 or more where possible; 0.38 if a side is over 600 | PCBWay |
| Any hole to board edge | 0.50 routed, 1.0 V-cut | PCBWay |
| Non-plated hole, smallest | 0.45. PCBWay's KiCad file says 0.50; use 0.50 | PCBWay |
| Plated slot width | 0.50; length at least twice the width. See note 9 | PCBWay |
| Non-plated slot width | 0.80; length at least twice the width. See note 9 | PCBWay |
| Castellated holes | 0.60 hole, 0.55 gap. Smaller, down to 0.40, is medium difficulty: ask | PCBWay |
| Silkscreen line width | 0.15 | PCBWay |
| Silkscreen text height | 0.80, width to height 1:5. Reversed text: 1.25 high, 0.25 wide | PCBWay |
| Silkscreen to mask opening | 0.15 | PCBWay |
| Hatched pour width / gap, 1 oz | 0.229 / 0.279 normal, 0.203 / 0.254 medium | PCBWay |
| Text in copper, 1 oz: line / height | 0.229 / 1.02 normal, 0.203 / 0.89 medium | PCBWay |
| Copper slivers and thin pour necks | Remove under 0.15 | Practice |
| Acid traps | No track or pad angles under 90° | Practice; PCBWay also advises against sharp and right angles |
| Copper balance | Similar copper area on opposite layers. PCBWay allows 0.75 % warp, but 1.2 % on asymmetric boards | Practice; warp PCBWay |

8. The table row says only "SMT width", read here as pad width. Many 0.5 pitch QFN and QFP footprints have pads of 0.25 to 0.30, which would be medium difficulty.
   Ask PCBWay if it affects the price.
9. An article updated 2025-06-25 allows less: plated slots 0.30 and non-plated 0.40 up to 5 long, and 0.65 and 0.80 when longer, because those are milled. So for
   a plated slot **longer than 5, use 0.65**. Plated rectangular slots are likely to come out with rounded ends.

Tolerances: track width ±20 %, plated hole ±0.08, non-plated hole ±0.05, hole position ±0.075, routed edge ±0.2, V-cut edge ±0.5, thickness ±10 % from 1.0 up
and ±0.1 below.

Thicknesses: 0.2, 0.4, 0.6, 0.8, 1.0, 1.2, 1.6, 2.0, 2.4, 2.6, 2.8, 3.0 and 3.2. Thinnest by normal process: 0.6 on 4 layers, 0.9 on 6, 1.2 on 8.

### Vias in pads

- **The Gerber decides.** For Gerber orders PCBWay makes the vias exactly as drawn and ignores the via option on the order form. Set tenting in the board, and
  check the mask layers.
- **Tented:** hole below 0.35. PCBWay advises leaving larger vias open, so that ink does not run into them.
- **Plugged with mask ink:** hole 0.20 to 0.40 normal, up to 0.70 at medium difficulty, board 0.4 to 2.4 thick. PCBWay wants the vias next to BGA pads
  tented and filled this way. Not for a via in a pad.
- **Vias in a pad** (thermal vias under a QFN, for example): resin-filled and capped. Order "Via in pad", or "All vias filled with resin and capped". PCBWay treats vias in
  BGA pads as this by default; for other parts, say which vias. No separate hole range is stated.
- **Thermal vias without filling:** no PCBWay statement found. An open, untented via drains solder from the joint (Practice), so ask first.
- **Thermal via pattern:** none stated.
- Lower `mdSmdVia` to 0 **only** when the vias in pads will be filled and capped. It applies to the whole board, so check all other vias near pads by hand.

## 4. Assembly (PCBA)

PCBWay has one assembly service, with no economic/standard split. Its pages disagree, so the "Use" column is the safe choice.

| | PCBWay says | Use |
|---|---|---|
| Sides | One or two | |
| Mounting | SMD, through-hole, or both | |
| Smallest package | 01005 | 01005 |
| IC pin pitch | 0.25 on the capability page, 0.30 on the quality page | 0.30 |
| BGA pitch | 0.30 on the capability page (rigid), 0.25 on older ones, 0.40 on the quality page | 0.40; ask below that |
| Board size | 10 x 10 to 250 x 500 on the capability page. Elsewhere, panel anything under 50 x 100 | Panel anything with a side under 50 |
| Panel size | 50 x 50 to 330 x 530. An older page says under 460 x 320 | Up to 460 x 320 |
| Thickness | 0.4 to 4.0 for bulk orders | |
| Quantity | 5 and up; 1 is possible with a set-up fee | |
| Standard | IPC-A-610 Class 2 | |
| Inspection | AOI, and X-ray for BGA and QFN | |

PCBWay assembles only boards that it made.

**Footprints:** PCBWay states no IPC-7351B density level.

**Spacing between parts.** PCBWay gives no table per package. Its October 2026 layout guide has these, as reference values and not limits:

| Between | Spacing |
|---|---|
| Parts of the same type | 0.3 |
| Parts of different types | 0.3 + 0.13 x the height difference |
| Parts placed or reworked by hand | 1.5 |
| BGA to board edge | 7 to 10 |

- **Edge rails:** needed if copper is within 3.5 of the board edge, a part is within 3 of it, the board is not a rectangle, or it is panelled. Put them on the two
  long sides, 5 wide. One page allows 3.
- **Part body to board edge:** no limit stated once there are rails. Practice: 3 for connectors, 5 from a V-cut or tab edge.
- **Ceramic capacitors (MLCC):** 6 from mouse bites, because breaking the panel can crack them (Practice). Place parts near an edge parallel to it.
- **Fiducials:** at least three in an L, not symmetrical, on every side that has parts. 1.0 copper. Keep a 2.0 circle clear of copper, mask and silkscreen; the panel page
  asks for only a 1.7 opening. The panel drawing puts the centre 5 from the panel's end and 2.5 from the rail's outer edge. The help article asks for 5 to
  the edge of the PCB, which a 5 wide rail cannot give: follow the drawing.
- **Tooling holes:** four, 2.0, non-plated, centres 2.5 from both panel edges.
- **Tab-routed panels:** 1.6 between boards; one page says 2.0. Mouse bites: 5 or 6 holes of 0.55 to 0.60 (least 0.45), edges 0.35 apart. Solid tabs at least 2 wide.
- **V-cut panels:** 0 or 3 between boards, straight lines right across the panel, boards over 75 x 75. Board 0.6 to 2.4 thick, at least 0.25 left in the cut.
- **Stencil:** laser-cut steel. No foil thickness, aperture or paste coverage figures found. Aperture area ratio at least 0.66 (usual IPC-7525 guide, not a
  PCBWay figure).

### Order files

- **Files:** Gerbers with copper, silkscreen and paste layers, a BOM and a centroid file. Give the centroid file separately for top and bottom.
- **BOM columns:** manufacturer part number, designator, quantity and footprint. The value must agree with the part number, because PCBWay buys by part number. State
  the colour of LEDs.
- **Designators:** the same in the BOM, the centroid file and on the silkscreen. No duplicates.
- **Polarity:** mark it on the silkscreen, or send an assembly drawing. Use `+`, `-` or `K`; PCBWay says one line or dot is ambiguous for diodes. A dot is fine for pin 1.
- **Rotation:** PCBWay publishes no zero-angle rules that were found. The corrections in hendley's `data/cpl-rotations/jlcpcb.json` are for JLCPCB: **don't apply them here**.
  Send an assembly drawing.

## 5. ERC

ERC checks the circuit, so there are **no PCBWay limits in it**. The one link is the net classes, which carry fabrication values into
the board. An ERC is meaningful when:

1. **Net classes** have non-zero values at or above section 2: width 0.127, drill 0.30, clearance 0.152 for the normal process. Size power nets
   for current; the limits here are only what can be made.
2. **Pin directions** are right in every symbol: supply and ground pins Pwr, outputs Out, unconnected pins NC. With everything set to
   Pas or I/O, ERC cannot find a conflict.
3. **Every pin** is on a net or has a deliberate no-connect mark.
4. **Exposed pads** are on the net the manufacturer states. An unknown one stays open and on hold.
5. **The schematic and board agree** (same parts, values and nets).
6. **Parts for assembly** have a manufacturer part number and a value.

## 6. When it counts as a pass

- ERC: 0 errors, and every warning read and explained.
- DRC on the section 2 values, not Fusion's defaults: 0 errors, 0 airwires, nothing approved to get there.
- Section 3 checked on the Gerbers of the saved board.
- Section 4 checked, if PCBWay assembles it.
- PCBWay's engineers review the files before production. Answer every question they raise before the board is made.

## Cross-check with ThomsonLint

ThomsonLint's figures are for any fabricator, and are taken here from the table in `jlcpcb-limits.md`. Where they differ, **PCBWay's value applies**.

| Item | ThomsonLint | PCBWay | Result |
|---|---|---|---|
| Track / space, 1 oz | 0.15 standard | 0.127 / 0.152 normal | Agree |
| Track / space, 1 oz, lowest | **0.075 to 0.10** | 0.10 | **ThomsonLint too small** |
| Track / space, 2 oz | **0.125** | 0.178 / 0.203 normal, 0.152 / 0.178 medium | **ThomsonLint too small** |
| Track / space, 3 oz | **0.23** | 0.254 / 0.305 normal, 0.203 / 0.254 medium | **ThomsonLint too small** |
| Via ring | 0.25 | 0.15 | ThomsonLint stricter |
| Smallest mechanical via hole | 0.15 | 0.15, but 0.20 for the normal process | Use PCBWay |
| Copper to edge; to V-cut | 0.25; 1.0 | 0.30; 0.40 | Use 0.30 routed. ThomsonLint stricter at a V-cut |
| Mask bridge | 0.10 green, 0.13 other colours | 0.10 green, 0.114 other colours | Agree on green; ThomsonLint stricter on others |
| Silkscreen line | **0.10** (strokes 0.15) | 0.15 | **ThomsonLint too thin** |
| Silkscreen text height | 1.0 | 0.80 | ThomsonLint stricter |
| Panel rails | 5 to 10 | 5 | Agree |
| Fiducials | **2** or 3 | 3 or more | **Use PCBWay** |

## Sources

Read 2026-12-16 as downloaded page text, not in a browser. Dates are the page's own; "undated" pages show none.

- [PCB capabilities](https://www.pcbway.com/capabilities.html), undated: the main source for sections 2 and 3, standard and advanced tables
- [Manufacturing tolerances](https://www.pcbway.com/pcb_prototype/PCB_Manufacturing_tolerances.html), undated: minimums by copper weight
- [PCBWay design rule files](https://github.com/pcbway/PCBWay-Design-Rules), last changed 2023-10-11, linked from [Custom design rules](https://www.pcbway.com/helpcenter/design_instruction/PCBWay_Custom_Design_Rules.html)
- [Track and spacing by copper weight](https://www.pcbway.com/helpcenter/ordering_parameter_instruction/What_is_the_Min_Track_Spacing_for_1oz__2oz__3oz__Copper_weight_.html), 2024-06-13; [copper weight](https://www.pcbway.com/helpcenter/ordering_parameter_instruction/What_is_the_PCB_Copper_Weight_.html), 2026-02-02
- Hole spacing: [different nets](https://www.pcbway.com/helpcenter/Engineering_Questions/limited_holes_spacing.html) and [same net, slots](https://www.pcbway.com/helpcenter/Engineering_Questions/The_spacing_from_one_hole_to_another_is_too_narrow.html), both 2025-06-25
- Holes: [to track](https://www.pcbway.com/helpcenter/Engineering_Questions/the_spacing_from_hole_to_trace.html), 2019-05-28; [to board edge](https://www.pcbway.com/helpcenter/Engineering_Questions/the_spacing_requirement_from_hole_to_the_edge_of_board.html), 2019-05-28; [smallest non-plated](https://www.pcbway.com/helpcenter/drill_hole_or_via_issues/min_non_plated_holes.html), 2024-03-12
- [Slot to copper](https://www.pcbway.com/helpcenter/Engineering_Questions/the_spacing_requirement_from_slot_to_copper_trace.html), 2024-03-12; [slot sizes](https://www.pcbway.com/helpcenter/drill_hole_or_via_issues/Slots_standard_size___Limited_to_Quick_turn_PCB.html), 2024-03-08; [rectangular slots](https://www.pcbway.com/helpcenter/drill_hole_or_via_issues/Remark_on_rectangle_slot.html), 2024-03-12
- Castellated holes: [requirement](https://www.pcbway.com/helpcenter/drill_hole_or_via_issues/Requirement_about_castellated_holes.html), 2024-03-08; [design](https://www.pcbway.com/helpcenter/design_instruction/How_to_design_the_half__castellated__holes_for_PCB_.html), 2025-08-22
- [Track to board edge](https://www.pcbway.com/helpcenter/board_outline_issues/The_distance_between_the_trace_and_board_outline_is_less_than_0_20mm.html), 2025-03-14
- [Solder mask article](https://www.pcbway.com/blog/Engineering_Technical/Solder_stop_mask.html), updated August 2020: bridges and expansion by colour
- Silkscreen: [size](https://www.pcbway.com/helpcenter/design_instruction/How_to_make_my_silkscreen_clear_and_beautiful_on_PCB__.html), 2024-02-26; [to openings](https://www.pcbway.com/helpcenter/Engineering_Questions/Spacing_between_silkscreen_and_openings.html), 2019-05-29
- Vias: [tenting size](https://www.pcbway.com/helpcenter/design_instruction/What_diameter_of_via_is_better_to_have_soldermask_covering__.html), 2024-02-26; [Gerber decides](https://www.pcbway.com/helpcenter/ordering_parameter_instruction/What_is_the_main_reference_to_process_vias_by_PCBWay_.html), 2024-02-29; [via in pad](https://www.pcbway.com/helpcenter/ordering_parameter_instruction/Via_in_Pad.html), 2024-08-26
- [Quote form](https://www.pcbway.com/orderonline.aspx): hole size and via options. Prices were not checked
- Assembly: [capabilities](https://www.pcbway.com/assembly-capabilities.html), [older capabilities](https://www.pcbway.com/pcb_prototype/PCB_assembly_Capabilities.html), [FAQ](https://www.pcbway.com/assembly-faq.html) and [quality control](https://www.pcbway.com/oem/quality-control/), undated; [ordering Q&A](https://www.pcbway.com/blog/PCB_Basic_Information/PCBWay_Q_A_003___Common_Questions_for_PCBA_Ordering_01.html), 2020-09-24
- [Component placement guide](https://www.pcbway.com/blog/PCB_Design_Layout/12_PCB_Layout_Guidelines_for_Better_Component_Placement_2801c08b.html), 2026-10-29; [BGA layout guide](https://www.pcbway.com/blog/PCB_Design_Layout/BGA_PCB_Layout_Guidelines_Placement_Fanout_and_Routing_b8eeabdd.html), 2026-01-20
- Panels: [requirements for assembly](https://www.pcbway.com/pcb_prototype/Panel_Requirements_for_Assembly.html), undated; [rails, fiducials, tooling holes](https://www.pcbway.com/helpcenter/design_instruction/PCB_Panelization__Breakaway_Rails__Fiducial_Marks__Tooling_Holes.html), 2024-05-17; [panel methods](https://www.pcbway.com/helpcenter/panel_issues/Instructions_and_methods_for_panel_PCB___FPC_flexible_PCB.html), 2024-03-08; [tab routes](https://www.pcbway.com/helpcenter/design_instruction/What_is_your_factory_s_standard_of_panel_by_tab_route_.html), 2024-02-26
- [Assembly file problems](https://www.pcbway.com/helpcenter/Assembly_files_problems/Top_13_suggestions_for_solving_PCB_Assembly_files_problems.html), 2020-05-14

Set aside: the [advanced capability page](https://www.pcbway.com/advanced-pcb-capabilities.html), whose roadmap stops at 2018 and whose smallest values apply to only part of a board, and the
[V-cut article](https://www.pcbway.com/helpcenter/design_instruction/What_is_your_requirements_of_V_cut_.html), which gives "0-0.5" for copper to the cut.
