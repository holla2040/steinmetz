# Zero-degree orientation in PCB footprint libraries

Dec 16, 2026 · @Craig Hollabaugh

## The answer in three sentences

There is no single industry zero: the one current standard written for this, [IEC 61188-7:2017](https://webstore.iec.ch/en/publication/27498), allows two conventions and requires the data file to say which one was used (std). Both put pin 1 on the left for two-pin parts; for multi-pin parts Level A puts pin 1 upper left and Level B lower left, and the 2017 edition names Level B as preferred for new libraries (std). In practice many libraries still use the older IPC-7351 upper-left habit, tape orientation is set separately by each part maker, and assemblers check or correct angles instead of trusting them (3rd, inf).

Marks used below: **(std)** read in the standard, its official table of contents or a publisher or reseller preview. **(3rd)** stated by a vendor, assembler or other third party. **(lead)** forum or blog, used only as a lead. **(inf)** my inference. Every source was read through a page-fetch tool, so wording is paraphrased unless it is in quotation marks.

## Standards

Two documents define a CAD zero: the IPC-7351 line and IEC 61188-7. The tape standards and the data formats do not.

| Standard | Edition, date | Status | Zero rule | Rotation direction | Clause and link |
| --- | --- | --- | --- | --- | --- |
| IPC-SM-782 | Original 3/1987; Rev A 8/1993; Amendment 2 4/1999 | Superseded by IPC-7351 (std) | Pin 1 lower left, per PCB Libraries (3rd). Not read. | Not read | [IPC revision table](https://www.electronics.org/ipc-document-revision-table); [PCB Libraries guideline](https://www.pcblibraries.com/downloads/Footprint%20Expert%20Guideline.pdf) |
| IPC-7351 | Original, Feb 2005 | Superseded by Rev A, then B (std) | Clause 16 “Zero Component Orientations” and Figure 16-1 exist (std). Body paywalled. | Not read | Clause 16, [official contents](https://www.electronics.org/TOC/IPC-7351.pdf) |
| IPC-7351A | Rev A, Feb 2007 | Superseded by Rev B (std) | Pin 1 upper left, later called Level A (3rd). Body paywalled. | Not read | [PCB Libraries post](https://www.pcblibraries.com/forum/printer_friendly_posts.asp?TID=3374) |
| IPC-7351B | Rev B, June 2010 | Listed “No Longer Maintained” (std) | Clause 16, Figure 16-1 “Zero Component Rotations for Common Package Outlines” (std). Pin 1 upper left for multi-pin parts (3rd). Body paywalled. | Counterclockwise, per Eurocircuits (3rd) | Clause 16, [official contents](https://www.electronics.org/TOC/IPC-7351B.pdf); [status](https://www.electronics.org/ipc-document-revision-table) |
| IPC-7351C | Draft only | Not published under this number (lead) | Draft added pin 1 lower left beside upper left (lead) | Not read | [PCB Libraries forum](https://www.pcblibraries.com/forum/draft-ipc7351c_topic2052.html) |
| IPC-7352 | Cover dated May 2023; revision table says original 7/2023 | Latest IPC land pattern guideline. Its cover says it supersedes “IPC-7352 - June 2010” (std). | Clause 7 “Zero Component Orientations”, one page, no subclauses (std). Body paywalled, so the level it uses is unconfirmed. | Not read | Clause 7, [official contents](https://www.electronics.org/TOC/IPC-7352-TOC.pdf) |
| IEC 61188-7 | Edition 1.0, May 2009 | Withdrawn (std) | Already had Level A and Level B summary tables (std) | Not read | Clause 3, [ANSI preview](https://webstore.ansi.org/preview-pages/IEC/preview_iec61188-7%7Bed1.0%7Den.pdf); [status](https://webstore.iec.ch/publication/4793) |
| IEC 61188-7 | Edition 2.0, April 2017; adopted unchanged as EN 61188-7:2017 | Current; stability date 2029 (std) | Pin 1 on the left. Level A: upper or upper left. Level B: left or lower left, preferred for new libraries. File header must state the level (std). | Clause 4.6 example turns the part counterclockwise; top view (std) | Clauses 4.1 to 4.6, 5, 6, 7. [IEC](https://webstore.iec.ch/en/publication/27498); [preview](https://webstore.ansi.org/preview-pages/IEC/preview_iec61188-7%7Bed2.0%7Den.pdf); [sample](https://cdn.standards.iteh.ai/samples/22959/5138d756b2b74de0ae178c6cd2ca3b89/IEC-61188-7-2017.pdf); [EN text](https://normy.normoff.gov.sk/norma/125894/nahlad) |
| EIA-481 | Rev F, Aug 2021 (E 2015, D 2008, C 2003) | Current (3rd) | Sets how a part lies in the tape pocket. It is not a CAD zero. Body paywalled. | Not applicable | [DIN Media listing](https://www.dinmedia.de/en/standard/eia-481-f/346304094); [history](https://standards.globalspec.com/std/14462438/eia-481-f) |
| IEC 60286-3 | Edition 7.0, Nov 2022 | Current; replaced edition 6.0 of 2019 (std) | Clause 6 covers polarity and orientation in the tape. Body paywalled. | Not applicable | Clause 6, [IEC](https://webstore.iec.ch/publication/66556); [contents](https://standards.iteh.ai/catalog/standards/iec/5ea62c84-e0fe-480b-b972-a67cb87ce5e1/iec-60286-3-2022) |
| IPC-2581 | Rev C, 11/2020 | Latest revision listed (std) | None. It records where pin one sits in the library package. | Counterclockwise seen from the top, also for bottom parts (std, June 2020 draft) | Clauses 3.3.2, 3.3.3, 8.2.3.6, 8.2.3.7. [Draft text](http://www.artwork.com/ipc2581/IPC-2581C.pdf); [status](https://www.electronics.org/ipc-document-revision-table) |
| ODB++ Design | 8.1 Update 4, Aug 2024 | Latest release found (std) | None. Angle is relative to the package in the job. | Clockwise (std) | CMP record, [Siemens specification](https://odbplusplus.com/wp-content/uploads/sites/2/2024/08/odb_spec_user.pdf) |

Sources disagree on two dates. PCB Libraries says IPC first published the upper-left zero in IPC-7351A in 2007 ([2024 post](https://www.pcblibraries.com/forum/printer_friendly_posts.asp?TID=3374)), yet the Feb 2005 [contents page](https://www.electronics.org/TOC/IPC-7351.pdf) already lists clause 16. PCB Libraries’ [guideline](https://www.pcblibraries.com/downloads/Footprint%20Expert%20Guideline.pdf) (Nov 2026) dates IEC 61188-7 to 2007; IEC dates edition 1.0 to [May 2009](https://webstore.ansi.org/preview-pages/IEC/preview_iec61188-7%7Bed1.0%7Den.pdf).

### Why there are two levels

- Level A is the IPC-7351 picture: multi-pin parts drawn with pin 1 upper left (std for IEC clause 4.3; 3rd for IPC).
- Level B is the same part turned so pin 1 is lower left. PCB Libraries says it restores the IPC-SM-782 picture of 1987 to 2005 (3rd).
- The split came from IPC moving pin 1 to upper left in IPC-7351, and IEC keeping both when it wrote its own standard, per [PCB Libraries](https://www.pcblibraries.com/forum/printer_friendly_posts.asp?TID=3374) (3rd). I found no IPC or IEC account of the reason.
- The 2017 foreword says “level B has been indicated as preferred level for new libraries” ([IEC abstract](https://webstore.ansi.org/standards/iec/iec61188eden2017)) (std).
- Clause 4.1 lets a library use any orientation, as long as it is declared without ambiguity or corrected at handoff ([sample](https://cdn.standards.iteh.ai/samples/22959/5138d756b2b74de0ae178c6cd2ca3b89/IEC-61188-7-2017.pdf)) (std).

### How the angle is defined

- **View.** IEC 61188-7 clause 4.2 draws parts and land patterns in top view (std).
- **Direction.** Clause 4.6 gives one example, a part turned 90° counterclockwise from zero. The preview pages show no general direction rule (std). [Eurocircuits](https://www.eurocircuits.com/technical-guidelines/pcb-assembly-guidelines/defining-pin-1-zero-point-rotation/) reads both IPC and IEC as counterclockwise (3rd).
- **Reference point.** Surface-mount origin is the centroid of the courtyard polygon (5.2). Through-hole origin is a terminal or the centroid; if a terminal, the centre of the leftmost one (5.3) ([reseller page](https://standards.iteh.ai/catalog/standards/iec/7caf901c-d7d6-4df4-997a-205d80b40876/iec-61188-7-2017)) (std).
- **Bottom side, IEC.** Clause 6 says a part on the secondary side is taken as a mirror image (std). The preview shows no rule for the reported angle.
- **Bottom side, IPC-2581.** The angle stays counterclockwise as seen from the top, and mirror is set true. Order is origin, rotation, mirror, scale (std, draft).
- **Bottom side, ODB++.** Rotation is clockwise, then mirroring along the x axis. The CMP record has a mirror flag, N or M (std).
- **Bottom side, centroid files.** No standard governs them (inf). [Screaming Circuits](https://emsnow.com/?p=8395) wants counterclockwise on top and clockwise on bottom, both seen from the top (3rd). [JLCPCB](https://jlcpcb.com/help/article/pick-place-file-for-pcb-assembly) states counterclockwise positive and a Layer column, nothing more (3rd).

### Tape and reel

- **EIA-481.** NXP’s summary of Rev D: marking faces the cover tape, the long axis lies across the feed direction, and the pin 1 edge faces the round sprocket holes. If that cannot be met, pin 1 goes in quadrant 1. SOT parts are a known exception ([AN4613](https://www.nxp.com/docs/en/application-note/AN4613.pdf)) (3rd).
- **Quadrants.** TI draws quadrant 1 at upper left with the sprocket holes on top, and credits the sequential rules to EIA-783 ([SZZA021C](https://www.ti.com/lit/an/szza021c/szza021c.pdf)) (3rd).
- **IEC 60286-3:2022.** Clause 6 and Figure 20 cover polarity and orientation in the tape. The body is not in the preview (std).
- **Link to the footprint zero.** None is formal. IEC 61188-7 clause 4.6 defines zero against the CAD library, not the reel or tray, and puts packaging orientation outside its scope (std). IEC 60286-3:2022 does not list IEC 61188-7 as a normative reference (std).
- **Reading.** The two are independent by design. The bridge is a per-part angle offset kept by the assembler or the machine program (inf).
- **One coincidence.** For an SOIC in quadrant 1, the tape picture with holes on top equals Level A. Seen with holes on the left it equals Level B (inf).

### Data exchange formats

- **IPC-2581.** Each component has a location and a transform with rotation and mirror. Each package has pinOne and a required pinOneOrientation, with values such as LOWER\_LEFT, LEFT, UPPER\_LEFT, UPPER\_CENTER and OTHER (std, draft). It reports the library’s zero; it does not set one (inf).
- **ODB++.** The CMP record carries “Rotation of the component, in degrees, clockwise” and a mirror flag, against a package stored in the same job. The parts I read give no zero rule (std).
- **Centroid files.** I found no governing standard (inf). Each assembler sets the columns: designator, centroid X and Y, layer, rotation at [JLCPCB](https://jlcpcb.com/help/article/pick-place-file-for-pcb-assembly) (3rd). The angle only has meaning with the library’s zero, which is why IEC clause 4.5 makes the header state the level (std).

## Zero orientation by package family

Two-pin parts are the same in both levels; every multi-pin family differs by a quarter turn. All positions are in top view.

| Package family | Level A (IPC-7351 line, IEC Table 8) | Level B (IEC Table 9) | Tape pocket, as vendors report EIA-481 | Exceptions and notes |
| --- | --- | --- | --- | --- |
| Chip resistor, capacitor, inductor | Pin 1 left | Pin 1 left | Polarization on left | No difference between levels. An unpolarized chip has no real pin 1, so only the horizontal axis matters (inf). |
| Polarized capacitors: molded tantalum, aluminium electrolytic | Pin 1 left | Pin 1 left | Polarization on left | Pin 1 is the positive terminal (3rd). |
| Diodes: molded, MELF | Pin 1 left | Pin 1 left | Polarization on left | Pin 1 is the cathode (3rd). |
| LEDs | Not listed by name | Not listed by name | Not found | Treat as a diode: cathode is pin 1, on the left (inf). |
| SOT-23 3-pin, SOT-23-5, SOT-143 | Upper left | Lower left | TI: quadrant 3 on standard reels, quadrant 2 on some options | The IEC row ends in “etc.”. SOT is a named exception to the EIA rules (3rd). |
| SOT-23-6 | Upper left (3rd) | Lower left (3rd) | Quadrant 3 (3rd) | Named in PCB Libraries’ list, not in the IEC row. |
| SOT-89, SOT-223 | Upper left | Lower left | Quadrant 3 (3rd) |  |
| TO-252, TO-263 (DPAK) | Upper left | Lower left | Quadrant 2 (3rd) |  |
| SOIC, SOP | Upper left | Lower left | Quadrant 1 |  |
| SSOP, TSSOP, MSOP | Upper left | Lower left | TI: quadrant 1. PCB Libraries: TSSOP quadrant 2. | Sources disagree on the tape. MSOP is not named in the IEC row; it falls under gull-wing SOP (inf). |
| SOJ, ceramic flat pack | Upper left | Lower left | Quadrant 1 (3rd) |  |
| QFP: PQFP, SQFP, CQFP | Upper left | Lower left | TI 64-pin TQFP: quadrant 2. PCB Libraries: square 2, rectangular 1. |  |
| QFN | Upper left | Left or lower left | TI 56-pin: quadrant 2. PCB Libraries: square 2, rectangular 1. | The preview does not show when “left” applies in Level B. |
| DFN, SON | Upper left (3rd) | Lower left (3rd) | Quadrant 3 (3rd) | Not named in the IEC rows. |
| BGA, pin A1 | Upper left | Lower left | Quadrant 1 |  |
| Pin 1 at the middle of a side: PLCC, LCC, bumper QFP | Top centre | Left centre | Between quadrants 1 and 2 | KiCad also turns pin 1 to the top side. |
| Resistor arrays | Upper left | Lower left | Not found |  |
| Connectors | Surface mount: upper left | Surface mount: lower left | Not found | PCB Libraries lists connectors as pin 1 left under every standard (3rd). KiCad draws them horizontal, pin 1 left (3rd). Through-hole origin: IEC clause 5.3. |
| One-terminal parts | IEC clause 7, not in the preview | IEC clause 7, not in the preview | Not applicable |  |

Where each column comes from:

- **Level A and B.** Tables 8 and 9 of IEC 61188-7:2017, as shown on the [reseller page](https://standards.iteh.ai/catalog/standards/iec/7caf901c-d7d6-4df4-997a-205d80b40876/iec-61188-7-2017) (std). Level A matches the [IPC and PCB Libraries white paper](https://octavosystems.com/wp-content/uploads/2020/04/Component-Zero-Orientations-for-CAD-Libraries.pdf), which is undated (3rd). IPC-7351B Figure 16-1 itself is paywalled.
- **Pin 1 meaning.** Positive terminal and cathode come from the same white paper (3rd).
- **Tape.** Quadrant numbers are TI’s, with sprocket holes on top and quadrant 1 upper left ([SZZA021C](https://www.ti.com/lit/an/szza021c/szza021c.pdf), 2005) (3rd). Rows marked (3rd) only, and “polarization on left”, come from section 22 of the [PCB Libraries guideline](https://www.pcblibraries.com/downloads/Footprint%20Expert%20Guideline.pdf), describing EIA-481-D (3rd).
- **Quadrant mapping.** PCB Libraries names positions, not numbers: lower left, upper left, lower right. These equal TI’s quadrants 1, 2, 3 if the tape is drawn with holes on the left (inf).

Exceptions to the general rule:

- **More than two pins only.** Clause 4.2 says only rotation changes between levels, and only for parts with more than two pins (std).
- **Centre pin 1.** Top centre in Level A, left centre in Level B (std).
- **QFN in Level B.** “Left or lower left” (std).
- **Named terminals.** Where a datasheet names terminals by function, such as collector, the library assigns pin one (4.2) (std).
- **Odd numbering.** A part numbered clockwise from another corner still takes its zero from where pin 1 sits, per a [PCB Libraries forum reply](https://www.pcblibraries.com/forum/printer_friendly_posts.asp?TID=1515) (lead).
- **Tape is not uniform.** TI lists SOT-23 in quadrant 2 or 3 depending on the reel option, so one package can have two tape orientations (3rd).

## Common practice

Libraries mostly keep Level A, one library tool and one assembler state Level B, and most assemblers state no zero and verify against the board instead.

| Who | Kind, region | Zero convention | Angle sense | Checks or corrects | Source |
| --- | --- | --- | --- | --- | --- |
| KiCad official library | CAD library, open source | Pin 1 top left; two-pin and in-line parts pin 1 left; centre pin 1 to the top. Cites IPC-7351. Same picture as Level A. | Not in the rule | Not applicable | [KLC F4.2](https://klc.kicad.org/footprint/f4/f4.2.html), v3.0.64 |
| PCB Libraries Footprint Expert | Library tool, US | Level B by default; can output either | Counterclockwise | Not applicable | [Guideline](https://www.pcblibraries.com/downloads/Footprint%20Expert%20Guideline.pdf), Nov 2026 |
| SnapMagic | Library vendor, US | Follows IPC-7351B for footprints; the page states no zero | Not stated | Not applicable | [Standards page](https://www.snapeda.com/standards/) |
| Ultra Librarian | Library vendor, US | IPC-7351B where possible; the page states no zero | Not stated | Not applicable | [Standards page](https://ultralibrarian.com/about/standards) |
| LibrePCB | CAD library, open source | Where IPC-7351 gives no pad name, numbers start top left | Counterclockwise numbering | Not applicable | [Conventions](https://librepcb.org/docs/library-conventions/packages/) |
| Altium Designer | CAD tool | Tool sets no zero (inf). Reference point may be pin 1, the centre or user-set. | Counterclockwise from 3 o’clock | Not applicable | [Documentation](https://www.altium.com/documentation/altium-designer/placing-components-pcb) |
| Siemens Valor Process Preparation | Process software | Not a library convention | Not stated | Lists “rotation neutralization” as a feature | [Siemens overview](https://www.plm.automation.siemens.com/media/global/ko/valor-process-preparation-overview_tcm72-68922.pdf) |
| OpenPnP | Machine software, open source | Takes the library zero as given | Not stated | Each feeder stores a “Rotation in Tape” against the EIA-481 tape view | [Wiki](https://github.com/openpnp/openpnp/wiki/ReferencePushPullFeeder) |
| JLCPCB | Assembler, China | Own zero, meant to match the tape | Counterclockwise | Engineers review and fix rotation and polarity from the silkscreen | [FAQ](https://jlcpcb.com/help/article/pcb-assembly-faqs-part-2), Sep 2026 |
| PCBWay | Assembler, China | None stated; asks for polarity and pin 1 marks on silkscreen | Not stated | Contacts the customer when in doubt | [Ordering guide](https://www.pcbway.com/smt_ordering_guide.html) |
| Seeed Fusion | Assembler, China | None stated; asks for an assembly drawing showing pin 1 | Not stated | Engineers confirm against the drawing | [Guide](https://www.seeedstudio.com/blog/2026/08/10/seeed-fusion-how-to-prepare-assembly-drawings-and-pick-and-place-files-for-seeed-fusion-pcba/), Aug 2026 |
| PCBasic | Assembler, China | None stated | Not stated | Review rechecks direction and polarity | [File guide](https://www.pcbasic.com/pcba_capabilities/smt_ordering_files_and_documents.html) |
| Eurocircuits | Assembler, Europe | IEC 61188-7, pin 1 lower left | Counterclockwise | Checker flags pin 1 mismatches against the pads | [Guideline](https://www.eurocircuits.com/technical-guidelines/pcb-assembly-guidelines/defining-pin-1-zero-point-rotation/), Jun 2026; [CPL editor](https://www.eurocircuits.com/pcba-visualizer-user-guide-cpl-editor/) |
| Bittele | Assembler, Canada | Accepts Level A or B | Not stated | Works out the level by comparing the centroid file with Gerbers or drawings | [Article](https://www.7pcb.com/blog/zero-orientation) |
| Screaming Circuits | Assembler, US | None stated; part origin at its centre | Counterclockwise on top, clockwise on bottom, seen from the top | Not stated | [Article](https://emsnow.com/?p=8395), Nov 2018 |
| Sierra Circuits | Assembler, US | Describes the IPC-7351 upper-left zero | Counterclockwise | Not stated | [Article](https://www.protoexpress.com/blog/features-of-ipc-7351-standards-to-design-pcb-component-footprint/) |

### Where practice departs from the standards

- **Level.** IEC has preferred Level B since 2017 (std). The KiCad library uses the Level A picture, and Bittele says most library footprints do (3rd).
- **Declaring the level.** IEC clause 4.5 requires it in the file header (std). None of the assembler file formats I read has a field for it (inf).
- **Tape as zero.** JLCPCB says “Zero orientation for PCB library should match the component orientation in the packaging” (3rd). IEC clause 4.6 defines zero against the library, not the reel (std).
- **Tape varies.** [KiBot’s notes](https://kibot.readthedocs.io/en/latest/notes_position.html) keep a per-footprint offset table for JLCPCB and note that some makers ship one part in several tape orientations (lead).
- **Angle sense.** The IEC example and IPC-2581 are counterclockwise; ODB++ is clockwise (std). Bottom-side rules differ between assemblers (3rd).
- **Standard named, zero not.** Library vendors that cite IPC-7351B mean pad geometry. Their pages do not state a zero (inf).
- **Angle as a hint.** Assemblers in China, Europe and Canada check angles against silkscreen, pads or drawings (3rd).

### Direction of travel

- **IEC.** Moved from two equal levels in 2009 to Level B preferred in 2017 (std).
- **IPC.** Stopped maintaining IPC-7351B and issued IPC-7352 in 2023 with a one-page zero clause (std). Its content is unconfirmed.
- **Libraries.** PCB Libraries defaults to Level B (3rd). KiCad revised rule F4.2 in January 2026 and kept top left ([history](https://klc.kicad.org/history)) (3rd).
- **Assembly side.** Automatic checks and rotation neutralization are replacing trust in the angle (3rd). IPC-2581 carries the pin-one position with the data (std, draft).
- **Reading.** The industry is converging on declaring and checking the zero, not on one zero (inf).

## Recommended convention for a new library

Use IEC 61188-7:2017 Level B for every footprint, and state it in every placement file.

1. Draw every footprint in top view (clause 4.2).
2. Put the origin at the centroid of the courtyard for surface-mount parts (5.2). Use the centroid for through-hole parts too, which 5.3 allows.
3. Make pin 1 the marked terminal: positive for polarized capacitors, cathode for diodes and LEDs.
4. Draw two-pin and in-line parts horizontal, pin 1 on the left.
5. Draw multi-pin parts with pin 1 lower left. Where pin 1 is at the middle of a side, put it left centre.
6. Report angles as positive counterclockwise, seen from the top, for both sides. Flag bottom parts with a side column.
7. Write a header line in each centroid file: zero orientation IEC 61188-7:2017 Level B, rotation counterclockwise from the top (4.5).
8. Keep a pin 1 or polarity mark on the silkscreen and the assembly layer.
9. Keep any assembler-specific angle offsets in an export table, never in the footprints.

### Reasons

- **Standing.** IEC 61188-7 is the one current standard written for this, and its 2017 edition prefers Level B for new libraries (std).
- **The alternative is ageing.** IPC-7351B, the Level A source, is no longer maintained. IPC-7352’s rule is unconfirmed (std).
- **Small blast radius.** Two-pin parts are identical in every source read, so the choice only turns multi-pin parts (std).
- **Portable.** A declared level can be converted by any assembler. Assemblers that state no zero check the board anyway (3rd).
- **Tape cannot be the zero.** It varies by maker and by reel option (3rd).

### Exceptions and cautions

- **Mostly imported footprints.** If most parts will come from a Level A source, a mixed library is worse than either level. Turn imports to Level B, or run the whole library at Level A and declare that. Clauses 4.1 and 4.5 allow both (std, inf).
- **QFN.** IEC says “left or lower left”. Use lower left for a corner pin 1 and left centre for a mid-side pin 1 (inf).
- **Named or oddly numbered terminals.** Assign pin one from the datasheet mark (4.2), then place that pin lower left (inf).
- **Pin 1 not at a corner.** Put it in the lower-left quadrant (inf). KiCad’s rule does the same for its top-left quadrant (3rd).
- **Assemblers with their own zero.** JLCPCB is one. Apply a per-part offset at export (inf).
- **Bottom side.** Say in the header how bottom angles are measured, because assemblers differ (3rd).
- **Preferred handoff.** Where the assembler accepts it, send IPC-2581 or ODB++ with the centroid file. Both carry the package and its pins (std).

## Not confirmed

The clause text of both IPC documents and of the tape standards is paywalled, so their rules rest on contents pages and third parties.

| Open point | Why it is open | Document that settles it |
| --- | --- | --- |
| IPC-7351B clause 16 wording, Figure 16-1, rotation direction, origin rule | Only the [contents page](https://www.electronics.org/TOC/IPC-7351B.pdf) is public | IPC-7351B, June 2010, pp. 86 to 87 |
| Which level IPC-7352 uses, or whether it names both | Only the [contents page](https://www.electronics.org/TOC/IPC-7352-TOC.pdf) is public | IPC-7352, May 2023, clause 7, p. 30 |
| IEC 61188-7 Figure 1, the drawings in Tables 1 to 7, clauses 6 and 7 in full, a general rotation-direction rule, the QFN “left” case | Previews stop at page 8 or 11; Tables 8 and 9 were read on a [reseller page](https://standards.iteh.ai/catalog/standards/iec/7caf901c-d7d6-4df4-997a-205d80b40876/iec-61188-7-2017) | IEC 61188-7:2017 full text |
| Content of Corrigendum 1 to IEC 61188-7:2017 | Listed by [AFNOR](https://www.boutique.afnor.org/en-gb/standard/iec-6118872017/printed-boards-and-printed-board-assemblies-design-and-use-part-7-electroni/xs129866/250074), not shown | The corrigendum |
| EIA-481-F orientation clause and quadrant figure; whether EIA-783 holds the sequential rules | Paywalled; vendor summaries describe Rev D and older | EIA-481-F; EIA-783 |
| IEC 60286-3:2022 clause 6 text | Not in the preview | IEC 60286-3:2022, clause 6 and Figure 20 |
| Final IPC-2581 Rev C wording on rotation and pinOneOrientation | I read a [June 2020 draft](http://www.artwork.com/ipc2581/IPC-2581C.pdf) | IPC-2581C as released, Nov 2020 |
| Whether ODB++ states a package zero in its PKG and PIN records | Those records were outside the parts read | [ODB++ specification](https://odbplusplus.com/wp-content/uploads/sites/2/2024/08/odb_spec_user.pdf), PKG record, p. 112 |
| LED, SOT-23-6, MSOP, DFN and SON rows | Not named in the IEC summary rows | IEC 61188-7:2017, Tables 1 to 5 |
| Connectors: upper or lower left (IEC summary) against left (PCB Libraries) | Sources conflict | IEC 61188-7:2017, Table 7 and Figure 2 |
| First publication of the IPC zero: 2005 or 2007. First IEC edition: 2009 or 2007. | Sources conflict | IPC-7351 (2005) clause 16; IEC 61188-7:2009 |
| Why IPC moved pin 1, and why IEC kept two levels | Only PCB Libraries’ account was found | IEC TC 91 document 91/1382/CDV and committee records |
| Library conventions of Cadence, Siemens Xpedition and PADS, Autodesk Fusion, EasyEDA | Not checked | Each vendor’s library guide |
| Machine software from ASMPT, Fuji, Yamaha, Juki, Panasonic, Mycronic | Not checked | Each vendor’s programming manual |
| Assemblers in Japan, Korea and India | Not checked | Each assembler’s file specification |
| JLCPCB’s zero for a given part | Stated only as matching the tape | Its per-part footprint preview |
