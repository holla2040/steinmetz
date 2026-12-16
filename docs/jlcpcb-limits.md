# JLCPCB limits for ERC, DRC and assembly

What a board needs to pass a meaningful ERC/DRC for JLCPCB fabrication (PCB) and assembly (PCBA).
Rigid FR-4 only. All lengths in mm.

- **Checked:** 2026-12-16, on the live jlcpcb.com pages in Chrome ([sources](#sources)). JLCPCB changes these; recheck
  if this is more than six months old, or before an order close to a limit.
- **Fusion parameter names and defaults:** from `default.dru` in Fusion 2707.1.23.
- **Labels:** *JLC* = stated by JLCPCB. *Derived* = worked out from JLC figures. *Ours* = our choice, no JLC figure.
  *Practice* = general DFM advice from ThomsonLint, not a JLC limit.

## 1. Pick the profile first

The limits depend on these, so settle them before running DRC:

| Choice | Changes |
|---|---|
| Layers: 1-2, or 4 and more | Track/space, annular ring, mask expansion |
| Outer copper: 1 oz or 2 oz | Track/space, annular ring, mask bridge |
| Mask colour: black/white, or other | Mask bridge |
| Board edge: routed or V-cut | Copper to edge |
| Assembly: Economic or Standard | Smallest part, pitch, sides, rails, fiducials |

## 2. DRC: values to set in Fusion

For **1 oz** copper. "Set" is never looser than JLC's limit.

| Parameter | Checks | Fusion default | JLC limit | Set, 2-layer | Set, 4+ layers | Basis |
|---|---|---|---|---|---|---|
| `msWidth` | Track width | 0.152 | 0.10 (2-layer), 0.09 (multilayer) | 0.10 | 0.09 | JLC |
| `mdWireWire` | Track to track | 0.152 | 0.10 / 0.09 | 0.10 | 0.09 | JLC |
| `mdWirePad` | Track to pad | 0.152 | 0.10 (0.09 only locally at BGA pads) | 0.10 | 0.10 | JLC |
| `mdWireVia` | Track to via copper | 0.152 | Via *hole* to track 0.20 | 0.10 | 0.10 | Derived: needs a via ring of 0.10 or more |
| `mdSmdSmd` | SMD pad to SMD pad | 0.152 | 0.15, different nets | 0.15 | 0.15 | JLC |
| `mdSmdPad`, `mdPadPad` | Pad to pad | 0.152 | None stated | 0.15 | 0.15 | Ours, same as SMD |
| `mdSmdVia`, `mdPadVia`, `mdViaVia` | Vias to pads and vias | 0.152 | None stated for copper | 0.15 | 0.15 | Ours. See [vias in pads](#vias-in-pads) |
| `mdDrill` | Hole to hole | **0.152** | Via holes 0.20, pad holes 0.45 | 0.45 | 0.45 | JLC. See note 1 |
| `mdCopperDimension` | Copper to board edge | 1.016 | 0.20 routed, 0.40 V-cut | 0.20 or 0.40 | 0.20 or 0.40 | JLC |
| `msDrill` | Smallest hole | 0.35 | 0.15; 0.20 preferred | 0.20 | 0.20 | JLC. See note 2 |
| `rlMinPadTop/Inner/Bottom` | Through-hole pad ring | 0.254 | 2-layer 0.18, recommended 0.25; multilayer 0.15, recommended 0.20 | 0.25 | 0.20 | JLC recommended |
| `rlMinViaOuter/Inner` | Via ring | 0.203 | Via diameter at least hole + 0.10, + 0.15 preferred (ring 0.05 / 0.075) | 0.125 | 0.125 | Derived, see note 2 |
| `mlMinStopFrame`, `mlMaxStopFrame` | Mask expansion per side | **0.102** | 0.05 (2-layer), 1:1 (multilayer) | 0.05 | 0 | JLC. See note 3 |
| `mlMinCreamFrame`, `mlMaxCreamFrame` | Paste shrink per side | 0 | None stated | 0 | 0 | Ours |

**Fusion's defaults fail JLC in two places:** `mdDrill` is below the hole spacing limit, and the mask expansion is twice
what JLC uses, which removes the mask between fine-pitch pads in the Gerbers. A clean DRC on the default rules is
therefore not a JLC pass.

1. `mdDrill` is one value for every hole. 0.45 covers both cases. If it flags only via-to-via pairs, 0.20 is JLC's limit for
   those; check every pair that includes a pad hole by hand before lowering it.
2. Extra cost: any 0.10 or 0.15 hole, and a 0.20 or 0.25 hole with a via diameter under 0.45. A 0.20 hole with a 0.45 via
   (ring 0.125) is the smallest without it. 0.10 holes also need a board of 1 mm or less and ENIG or OSP.
   **2-layer boards ordered through JLC's API** cannot select a minimum hole size (API error 2707, "2-layer PCB does not support
   personalized min hole size/diameter"), although the capabilities page lists 0.15 for 2 layers. Below 0.30 on 2 layers, check the quote on
   the website first.
3. JLC's two pages differ. The capabilities page says the opening can be 1:1 since June 2025 and names no layer count. The solder mask
   article (updated 2026-11-18) gives 0.05 per side for 1-2 layers and 1:1 for multilayer. 0.05 suits both on 2 layers.

### Other copper weights

| Outer copper | Track / space | Through-hole pad ring | Pad spacing for a mask bridge |
|---|---|---|---|
| 2 oz, 2-layer | 0.16 / 0.16 | 0.254 | 0.20 |
| 2 oz, multilayer | 0.15 / 0.15 | 0.254 | 0.20 |
| 2.5 oz, 2-layer | 0.20 / 0.20 | not stated | not stated |
| 3.5 oz, 2-layer | 0.25 / 0.25 | not stated | not stated |
| 4.5 oz, 2-layer | 0.30 / 0.30 | not stated | not stated |

Raise `msWidth`, every copper clearance and the rings to match.

### As `.dru` lines

For 2-layer, 1 oz, routed edges. For 4+ layers change the lines marked `[4+]` as shown. Not yet run on a board.

```
msWidth = 0.1mm              [4+] 0.09mm
mdWireWire = 0.1mm           [4+] 0.09mm
mdWirePad = 0.1mm
mdWireVia = 0.1mm
mdPadPad = 0.15mm
mdPadVia = 0.15mm
mdViaVia = 0.15mm
mdSmdPad = 0.15mm
mdSmdVia = 0.15mm
mdSmdSmd = 0.15mm
mdCopperDimension = 0.2mm    0.4mm for V-cut
mdDrill = 0.45mm
msDrill = 0.2mm
rlMinPadTop = 0.25mm         [4+] 0.2mm
rlMinPadInner = 0.25mm       [4+] 0.2mm
rlMinPadBottom = 0.25mm      [4+] 0.2mm
rlMinViaOuter = 0.125mm
rlMinViaInner = 0.125mm
mlMinStopFrame = 0.05mm      [4+] 0mm
mlMaxStopFrame = 0.05mm      [4+] 0mm
```

The notes to the right are not part of the file. `Board.runDrc(file)` **replaces all** of a board's rules, so never load only
these lines: export the board's own rules, change these values, load the result, then export again and compare.

## 3. Checks Fusion's DRC does not make

Nothing in the rule file covers these. Check them on the footprint, the board or the exported Gerbers.

| Check | Limit | Basis |
|---|---|---|
| Mask bridge: pad to pad gap, 1 oz | 0.10; 0.13 for black and white. Below it JLC removes the bridge | JLC |
| Mask opening to neighbouring track | 0.09 | JLC |
| Smallest SMD pad | 0.25 x 0.25 | JLC |
| BGA pad | 0.20; 0.20 to 0.25 needs ENIG | JLC |
| Through-hole (pad) hole edge to track | 0.28, recommended 0.35 | JLC |
| Non-plated hole edge to track | 0.20 | JLC |
| Inner layers: via hole / pad hole to copper | 0.20 / 0.30 | JLC |
| Non-plated hole, smallest | 0.50 | JLC |
| Plated slot width | 0.50 (2-layer), 0.35 (multilayer); length at least twice the width | JLC |
| Non-plated slot width | 1.0 | JLC |
| Silkscreen line width | 0.15 | JLC |
| Silkscreen text height | 1.0, width to height 1:6 | JLC |
| Silkscreen to pad | 0.15 | JLC |
| Hatched pour width and gap; same-net track gap | 0.25 | JLC |
| Silkscreen to mask opening | 0.15 | Practice |
| Silkscreen to hole | 0.20 | Practice |
| Copper slivers and thin pour necks | Remove under 0.15 | Practice |
| Acid traps | No track or pad angles under 90° | Practice |
| Copper balance | Similar copper area on opposite layers, to limit warping | Practice |

Tolerances: track width ±20 %, plated hole +0.13 / -0.08, hole position ±0.075, routed edge ±0.2, V-cut ±0.4.

### Vias in pads

- **Tented** (the usual choice): hole ideally 0.40 or less, never over 0.50.
- **Plugged with mask ink:** hole up to 0.50, at least 0.35 from any other mask opening, and no opening on either side. Not
  possible in a pad.
- **Vias in a pad** (thermal vias under a QFN, for example): use epoxy-filled and capped or copper-paste-filled and capped.
  Holes 0.15 to 0.50 (the capabilities page says up to 0.55). Default on 6 layers and up; on fewer, order it and say which vias.
- **Thermal vias on 2 layers without filling:** JLC's QFN article accepts them with the bottom side tented. An open, untented
  via drains solder from the joint.
- **Thermal via pattern:** 0.30 holes, 1.0 to 1.2 apart (JLC). 8 to 12 per cm² (Practice).
- Lower `mdSmdVia` to 0 **only** when the vias in pads will be filled and capped, or are 2-layer thermal vias tented underneath. It applies to the whole board, so check all other
  vias near pads by hand. Otherwise leave it, and keep open vias out of pads.
- **Untented with HASL:** at least 0.20 from other bare copper.

## 4. Assembly (PCBA)

| | Economic | Standard |
|---|---|---|
| Sides | One | One or two |
| Layers | 2, 4, 6 | 1 to 32 |
| Thickness | 0.8 to 1.6 | No limit |
| Single board size | 10 x 10 to 470 x 500 | 70 x 70 to 460 x 500 |
| Panel size | 10 x 10 to 250 x 250 | 70 x 70 to 250 x 250 |
| Quantity | 2 to 50 | 2 to 80000 |
| Smallest package | 0402 | 01005 |
| IC pin pitch | 0.40 | 0.35 |
| BGA pitch | 0.50 | 0.30 |
| Edge rails and fiducials | Not needed | Needed |
| Castellated holes, gold fingers, edge plating | No | Yes |
| Reflow | 255 ±5 °C | 240 ±5 °C |
| Paste inspection (SPI) | No | Yes |

Economic also limits colour, thickness and finish combinations; see the table on JLC's page.

**Spacing between parts.** JLC's recommended minimum, from the outermost lead or body edge of one part to the next:

| | 0201 | 0402 | 0603 | 0805 | 1206 | QFN | QFP | SOP/SOIC | SOT | BGA |
|---|---|---|---|---|---|---|---|---|---|---|
| **0201** | 0.15 | 0.15 | 0.18 | 0.18 | 0.25 | 1.0 | 0.5 | 0.4 | 0.2 | 1.0 |
| **0402** | | 0.15 | 0.18 | 0.18 | 0.25 | 1.0 | 0.5 | 0.4 | 0.2 | 1.0 |
| **0603** | | | 0.18 | 0.18 | 0.25 | 1.0 | 0.5 | 0.4 | 0.2 | 1.0 |
| **0805** | | | | 0.18 | 0.25 | 1.0 | 0.5 | 0.4 | 0.2 | 1.0 |
| **1206** | | | | | 0.35 | 1.0 | 0.5 | 0.4 | 0.2 | 1.0 |
| **QFN** | | | | | | 1.0 | 1.0 | 1.0 | 1.0 | 1.5 |
| **QFP** | | | | | | | 1.25 | 1.25 | 1.0 | 1.5 |
| **SOP/SOIC** | | | | | | | | 0.5 | 0.4 | 1.0 |
| **SOT** | | | | | | | | | 0.4 | 1.0 |
| **BGA** | | | | | | | | | | 2.0 |

Courtyards do not enforce this: a 0.25 courtyard on each part still lets a QFN sit too close to a resistor. Check QFN, QFP and BGA
neighbours by hand.

- **Parts to board edge:** 0.5 at least, 1.0 to 3.0 better (JLC). Practice: 2.5 from a plain edge, 3 for connectors, 5 from a V-cut or tab
  edge.
- **Ceramic capacitors (MLCC):** 6 from mouse bites, because breaking the panel can crack them (Practice). Place parts near an edge parallel to it.
- **Edge rails:** 5 wide or more. JLC ships the boards with rails on unless you order removal.
- **Fiducials:** three or four, not symmetrical (Practice), 1.0 copper, 2.0 mask opening. JLC gives 3.85 from the panel edge to the centre, and 3.35 clear of the
  board edge.
- **Panels:** 2 between routed boards; tooling holes 2.
- **Stencil:** aperture over 0.08. Standard foils 0.10, 0.12, 0.15, 0.18, 0.20. JLC picks the thickness unless told otherwise, and does not
  state which one it uses for assembly. Paste under a QFN exposed pad: several openings 0.20 to 0.30 apart, 50 to 75 % of the pad. Aperture area ratio at
  least 0.66 (usual IPC-7525 guide, not a JLC figure).

### Order files

- **Rotation:** some library footprints sit at a different zero angle from JLC's. hendley keeps the corrections in
  `data/cpl-rotations.json` and applies them in `hendley pcba`. Corrections found so far:

| Footprint | Part | Add (counterclockwise) |
|---|---|---|
| `D-SOD123` | any | 180° |
| `DO-214AC(SMA)` | any | 180° |
| `D-SOD323` | C19077439 | 180° |
| `SP3010-04UTG` | C970025 | 270° |
| `20-TSSOP` | C52717 | 270° |
| `SOT95P280X145-6N` | C84817 | 270° |
| `8-POWERVDFN` | C315567 | 270° |

  hendley's file is the master copy; this table is from 2026-12-16. Check every new footprint in JLC's order preview.
- **Parts not fitted:** set the `DNP` attribute, or turn off the element's populate flag. hendley then leaves them out of both files.
- **0.4 mm boards:** ENIG only (API error 2099).
- **Confirm production file** is an order option. Use it when the mask, via filling or V-cuts matter.

## 5. ERC

ERC checks the circuit, so there are **no JLCPCB limits in it**. The one link is the net classes, which carry fabrication values into
the board. An ERC is meaningful when:

1. **Net classes** have non-zero values at or above section 2: width, drill 0.20 or more, clearance 0.10 or more. Size power nets
   for current; the limits here are only what can be made.
2. **Pin directions** are right in every symbol: supply and ground pins Pwr, outputs Out, unconnected pins NC. With everything set to
   Pas or I/O, ERC cannot find a conflict.
3. **Every pin** is on a net or has a deliberate no-connect mark.
4. **Exposed pads** are on the net the manufacturer states. An unknown one stays open and on hold.
5. **The schematic and board agree** (same parts, values and nets).
6. **Parts for assembly** have a manufacturer part number, or a JLCPCB/LCSC number, and a value.

## 6. When it counts as a pass

- ERC: 0 errors, and every warning read and explained.
- DRC on the section 2 values, not Fusion's defaults: 0 errors, 0 airwires, nothing approved to get there.
- Section 3 checked on the Gerbers of the saved board.
- Section 4 checked for the chosen assembly service.
- JLCPCB's own DFM check run on the final files.

## Cross-check with the sibling repos

Compared 2026-12-16 with [ThomsonLint](https://github.com/holla2040/ThomsonLint) (`docs/AI_Hardware_Design_Review_KnowledgeBase.md`,
appendix G, and `ontology/ontology.json`) and hendley (`docs/api-reference.md`, transcribed from JLC's API documents, and
`data/cpl-rotations.json`). ThomsonLint's figures are for any fabricator. Where they differ, **JLC's value applies**.

| Item | ThomsonLint | JLCPCB | Result |
|---|---|---|---|
| Silkscreen text height; silkscreen to pad | 1.0; 0.15 | 1.0; 0.15 | Agree |
| Mask bridge | 0.10 green, 0.13 other colours | 0.10, 0.13 only for black and white | Agree, ThomsonLint stricter |
| Panel rails | 5 to 10 | 5 or more | Agree |
| Smallest mechanical via hole | 0.15 | 0.15 | Agree |
| Track / space, 1 oz | 0.15 standard | 0.10 / 0.09 | ThomsonLint stricter, good where there is room |
| Via ring | 0.25 | 0.05, 0.075 preferred | ThomsonLint stricter |
| Copper to edge; to V-cut | 0.25; 1.0 | 0.20; 0.40 | ThomsonLint stricter |
| Track / space, 1 oz, lowest | **0.075 to 0.10** | 0.10 (2-layer), 0.09 (multilayer) | **ThomsonLint too small**, except HDI and BGA fan-out |
| Track / space, 2 oz | **0.125** | 0.16 (2-layer), 0.15 (multilayer) | **ThomsonLint too small** |
| Track / space, heavy copper | **0.23 at 3 oz, 0.25 at 4 oz** | 0.25 at 3.5 oz, 0.30 at 4.5 oz | **ThomsonLint too small** for JLC's next weight up |
| Silkscreen line | **0.10** (strokes 0.15) | 0.15 | **ThomsonLint too thin** |
| Mask expansion per side | 2 to 4 mil larger than the pad, unclear if per side | 0.05 or 1:1 | Use JLC |
| Fiducials | **2** (`DFT_FID_001`) or 3; 3 from the edge | 3 or 4; 3.35 from the edge | **Use JLC** |
| Vias costing extra | Under 0.25 or 0.30, depending on the rule | Under 0.20, or 0.20 / 0.25 with a via under 0.45 | Use JLC |
| Thermal vias, unfilled | Normally acceptable | Tent the bottom, or fill and cap | **Use JLC** |
| Thermal via spacing | 0.8 to 1.2 | 1.0 to 1.2 | Use JLC |

## Sources

Opened 2026-12-16:

- [Rigid PCB capabilities](https://jlcpcb.com/capabilities/pcb-capabilities): sections 2 and 3
- [PCB assembly capabilities](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)
- [Minimum spacing for SMD components](https://jlcpcb.com/help/article/minimum-spacing-for-smd-components), updated September 2026
- [Via covering](https://jlcpcb.com/help/article/pcb-via-covering), updated 2026-11-10
- [Solder mask design](https://jlcpcb.com/blog/basic-design-of-solder-mask), updated 2026-11-18
- [Edge rails and fiducials](https://jlcpcb.com/help/article/how-to-add-edge-rails-fiducials-for-pcb-assembly-order), updated September 2026
- [Stencil capabilities](https://jlcpcb.com/capabilities/pcb-stencil-manufacturing)
- [Board outline guide](https://jlcpcb.com/blog/pcb-board-outline), updated 2026-11-25: parts to board edge
- [QFN package guide](https://jlcpcb.com/blog/the-ultimate-guide-to-qfn-package): exposed pad paste (read outside Chrome)
