# PCB library zero, placement angles and carrier tape

[IEC 61188-7:2017][iec] defines CAD zero, permits Levels A and B and [prefers B for new libraries][rules]. It [separates CAD zero from delivery orientation][tables], and [Eurocircuits][euro], [MacroFab][mac] and [JLCPCB][jlc] use different references. **Choose Level B for these 12 parts** because it matches eight of your observations, but expect four corrections in the [JLC export](#applying-the-12-observations).

*Public-source review, 16 December 2026.* **S** means I read the standard or format specification, including identified public reproductions. **P** means publisher metadata or contents only. **V** means a vendor's own guidance, drawings or manual. **T** means a third-party account of a rule. **D** marks draft text. **I** marks my inference or recommendation. **U** marks the supplied preview observations, which have no public link. A question mark means unverified. CCW means counterclockwise, CW clockwise. All corners refer to the top view of the package.

## What the standards control

| Document and status | Zero and pin 1 | Positive rotation | Evidence |
|---|---|---|---|
| IEC 61188-7, Ed. 2, 2017. Current. Ed. 1 (2009) revised. | §§4.1–4.4 define the library reference. A puts 1 upper or upper left, B left or lower left for multi-lead parts. §4.5 requires the level in the header of a file using these conventions. §4.6 prefers B and separates delivery. | CCW for the unmirrored example in Fig. 1. Mirrors are drawn separately. | **S/P** [IEC][iec], [§§4.1–4.6, Fig. 1][rules], [Tables 8–9][tables] |
| IPC-7351B, June 2010. Last revision listed, no longer maintained. | §16, Fig. 16-1, pp. 86–92, show one set, generally A-like. The revision letter B does not denote orientation Level B. | §16 uses 90° CCW in a reel example. No generic CSV sign rule established. | **S/P** [Public transcription][ipc], [IPC contents][ipccontents], [revision table][status] |
| IPC-7352, original 2023. Listed separately. | §7, p. 30 is about zero orientation. I could verify the heading only. | ? | **P** [IPC contents][newipc2], [cover][newipc], [revision table][status] |
| IEC 61188-6-1, Ed. 1, 2021. Current. | §1 covers soldering surfaces and hole configurations. | No separate zero or sign verified. | **S/P** [§1][s1], [IEC][cat1] |
| IEC 61188-6-2, Ed. 1, 2021. Current. | §1 covers common surface-mount lands. | Same limit. | **S/P** [§1][s2], [IEC][cat2] |
| IEC 61188-6-3, Ed. 1, 2024. Current. | §1 covers leaded parts and through-hole mounting. | Same limit. | **S/P** [§1][s3], [IEC][cat3] |
| IEC 61188-6-4, Ed. 1, 2019. Current. | §1 covers SMD dimensional drawings for land design. | Same limit. | **S/P** [§1][s4], [IEC][cat4] |
| ANSI/EIA 481-F, 2021. Latest approved edition I found. Replaced E (2015). | Packaging. I could not verify F's clause number, quadrant exceptions or decision chart. A revision proposal is recorded in December 2026. | Feed direction describes tape motion. | **P/T** [ANSI approval][eia], [proposal][eia2], [catalogue][eia3]. **V** [NXP applying F, Fig. 9][nxp4] |
| IEC 60286-3, Ed. 7, 2022. Current, replaces Ed. 6 (2019). | §§6.1–6.3 and Fig. 20 cover tape polarity and orientation. I could read the contents only for §6. The EIA quadrant numbering remains unverified here. | No CAD sign verified. | **P** [IEC][tape], [contents][tape2] |
| IPC-2581C, November 2020. Latest published revision listed. | June 2020 draft §8.2.3.6 lets a package identify pinOne and pinOneOrientation relative to its centroid. Multiple corners, sides and OTHER are available. The final contents identify Table 8-43. | Draft §3.3.2 uses CCW from board top, including bottom parts. §3.3.3 treats mirroring separately. | **P/D** [IPC status][status], [final contents][xtoc], [draft][xform], [March 2026 v4 ballot plans][xnew] |
| Siemens ODB++Design 8.1 Update 4, August 2024. Latest listed. | PKG p. 112 defines package, CMP p. 152 refers to it, TOP gives pin data. The .polarity_marker attribute on p. 239 identifies pin 1. No fixed corner in these records. | CMP rot is CW in degrees. Mirror is a separate field. | **S/P** [Siemens specification][odb], [release list][odbc] |
| IPC-D-356B, October 2002. No longer maintained. | §1 concerns bare substrate test data. §4.7 and §8.8 are the orientation and standard-shape rotation headings. A feature angle cannot specify a whole package pose. | **T** Solidigm describes feature R as CCW, DownStream gives whole degrees. I could not verify B's sign directly. | **S/P/I** [IPC scope and contents][d], [status][status]. **T** [DownStream][dt], [Solidigm indexed text][d2] |

**P/I — status matters.** The [publisher][status] defines “No Longer Maintained” as no revision currently expected, which can change. It uses a separate designation for withdrawal. The [7352 preview][newipc] is dated May 2023 and oddly names 7352 from June 2010 as predecessor. The register lists 7352 as original July 2023 and 7351B as June 2010. I would describe 7352 as the newer guideline and leave formal supersession of 7351B unconfirmed. I found no published 7351C in that register.

**S/V — why the terminology varies.** [Eurocircuits][euro] uses IPC and IEC as shorthand for A and B. [IEC 61188-7:2009 §§3.3–3.4][oldiec] already contained both. The [2017 edition][iec] added the preference for B. The [2010 IPC figure][ipc] does not present these two alternatives.

## Family reference at zero

**S** except for cells marked **I**. Every row uses [IPC-7351B §16 Fig. 16-1][ipc] and [IEC 61188-7:2017 Tables 8 and 9][tables], supplemented by [IEC Tables 1–3][rules]. UL is upper left and LL lower left. For ordinary perimeter numbering UL counts down the left edge and LL counts right along the bottom. A1 is a grid coordinate. The tape and exchange documents above do not furnish an additional verified CAD family table.

| Family | IPC-7351B | IEC A | IEC B | Detail |
|---|---|---|---|---|
| 2-pin chip R, C, L | 1 left | 1 left | 1 left | Horizontal. Use positive left for polarized capacitors (IPC). |
| Molded or MELF diode | Cathode 1 left | 1 left | 1 left | IEC §4.2 requires an appropriate pin assignment. The explicit cathode assignment here comes from IPC. |
| Two-pad LED | No LED-specific rule verified | 1 left if assigned | Same | **I** Use cathode left, anode right for a generic LED. [AISLER][ais] and [Würth example][led]. |
| SOT-23-3 | UL | UL | LL | IEC B has the lone lead above. |
| SOT-23-5 | UL | UL | LL | B has the row of three below. |
| SOT-23-6 | UL **I** | UL **I** | LL **I** | Extension of SOT family. |
| SOT-223 | UL | UL | LL | B has tab above. |
| SOT-89 | UL **I** | UL | LL | Explicit in IEC summary item 6. |
| TO-252 / DPAK | UL | UL | LL | B has tab above. Check actual tab net. |
| SOIC / SOP | UL | UL | LL | A has pad rows left and right. B has them above and below. |
| SSOP / TSSOP / MSOP | UL | UL | LL | MSOP by family **I**. IPC SSOP by family **I**. |
| QFN | UL | UL | Left or LL | IEC Table 9 item 16. Use LL for a corner start. |
| DFN with multiple leads | UL **I** | UL **I** | LL **I** | Apply the two-row convention. Use 1 left on a two-pad device. |
| LQFP / TQFP | UL | UL | LL | Ordinary corner-start QFP family. A center-start BQFP uses top center in A and left center in B. |
| BGA | A1 UL | A1 UL | A1 LL | Rotate the grid with the package. |

**I** Keep the manufacturer's physical pin identifiers and symbol-to-pad mapping intact. A two-terminal LED specified with anode 1 must not be silently renumbered. If you preserve 1 left in that case, anode goes left. Document the polarity explicitly. [IEC §4.2][rules] and [AISLER's pad interpretation][ais] explain why this matters.

## The tape test

**S** [IEC §§4.2 and 4.6][rules] make the land pattern independent of delivery angle. A supplier may describe the delivered pose relative to CAD. The 90° CCW example takes an upper-left reference to lower left. A part already defined at lower left needs zero rotation to reach that same pose. [IPC-7351B §16][ipc] gives the same example. Neither makes the feeder the library origin.

**S, older edition** [EIA-481-E §4.14 and Figs. 1–3][old] use the round holes above and user unreeling to the right in the pocket view. Q1 and Q2 are upper left and upper right. Q3 and Q4 are lower left and lower right. Termination 1 is the preferred identifying feature, with alternatives such as a notch or chamfer. The reference to IPC-7351 identifies the terminal. It supplies no CAD rotation transform. Follow the illustrated packages first and use the decision chart for unlisted devices. Shape including leads, edge lead counts and identifying feature position matter. For instance, Fig. 2 distinguishes ordinary SOIC (Q1), square QFP/QFN (Q2), and SOT-23 (Q3). These are **E** examples. I would not assume F retained each entry. [NXP AN2265, Fig. 9][nxp4] explicitly illustrates F with square and rectangular array packages in different orientations.

**I** Rotating this drawing 90° CCW places the holes on the left and feed upwards. Q1 becomes LL, Q2 becomes UL, Q3 becomes lower right and Q4 becomes upper right. [JLCPCB's SOT][j1] and [SOIC figures][j2] show the holes at the left, also visible in its [Chinese guidance][j3]. The upward feed follows geometrically. The [FAQ][jlc] recommends matching packaging but does not promise this transform for every part.

| Manufacturer document **V** | Tape with holes above | Prediction **I** | Your preview **U** |
|---|---|---|---|
| [TI ADS1115IDGSR][ti2] | Q1 | LL | LL, agrees |
| [TI LM358DR][ti] | Q1 | LL | LL, agrees |
| [onsemi SOT-23-3, Fig. 15 T1, and SOT-223, Fig. 35 T1][on] | Single lead or tab toward holes, 1 at lower left for normal numbering | Lower right | Both agree at package level. No identification of the actual MMBT3904 or AMS1117 supplier. |
| [NXP PCA9685PW,118][nxp3] with [SOT361-1 packing code 118, 2013][nxp] | Q1 | LL | UL, disagrees |
| [Espressif ESP32-C3 chip packing, Fig. 5, PDF p. 7][esp] | Q2, dot at upper right | UL | UL, agrees with the current drawing. This differs from your tape result. |
| [ST TN1206, April 2015, Table 1 and Fig. 4][st] for STM32 LQFP48 | Q2 | UL | LL, disagrees |

**I** These compare documented examples with the supplied positions. There were no exact C-numbers, reel labels, packing suffixes or original preview images to verify. Even a quadrant match alone can miss a wrong first edge. [JLCPCB][jlc] cautions that its preview dot is an orientation mark and can differ from pin 1.

**V/I — what a manufacturer can vary.** Observed variation can reflect a package rule, another ordering option, legacy practice or a declared deviation. Evidence of different shipments does not establish permission under F.

- [IDT, 29 June 2015][idt] kept older Q1 for some square QFP/QFN devices, explicitly called this an exception to E's Q2 and offered /W or # for Q2.
- NXP lists [SOT361-1 code 118 in Q1, 2013][nxp] and [code 128 in Q4, 2019][nxp2]. This shows package-level alternatives without establishing both options for PCA9685PW.
- [onsemi BRD8011 Fig. 15][on] shows SOT-23 T1 with the lone lead toward the holes at 3,000/reel, T2 opposite at 3,000 and T3 toward at 8,000 or 10,000. Fig. 14 uses different quantities for SOT-23-5. [ST TN1515-600B ordering information][st2] uses -TR for tape and reel instead of tube. These suffixes require the part's own ordering table.

## What assemblers publish

**V** describes what the linked provider publishes. **?** means I found no applicable public rule there. Absence of a rule or a review promise leaves the internal procedure unknown.

| Assembler | Zero and angle | Review or action |
|---|---|---|
| JLCPCB | [FAQ, 9 Sep 2026][jlc] recommends packaging orientation. [CPL specification][jlc2] says CCW. [Chinese guide, 2019, updated 2024][cn] gives the same advice. | Engineers check and fix orientation and polarity using silk. The FAQ says silk takes priority by default in a conflict. I found no statement that each C-number inherits its preview zero from EasyEDA or LCSC. |
| PCBWay | [Centroid guide, 26 Feb 2024][pw] uses 0–360° from above on both sides. Sign and family zero ? | [Order guide][pw2] asks for pin 1 and polarity on silk or a drawing. LED marks normally indicate negative. Ambiguities can prompt confirmation. |
| Eurocircuits | [Guidelines][euro] explicitly choose IEC B, lower left, CCW. | Assembly Checker detects pin-1 mismatch. |
| AISLER | [Company-hosted Design Rules, 2023][ais] locate 1/A1 for ≥3 pads. For two pads they use designator, CAD tool and pad names. D/LED cathode defaults to 1, C or K, with 2 for the Target3001! tool. | [Platform guidance][ais2] requires checking the rendering. This is pad-based interpretation. No blanket CPL angle promise found. |
| MacroFab | [XYRS API][mac] uses a locating pin at or nearest upper left and CW degrees. | A-like for corner pins (I). Scope is this import format. |
| Screaming Circuits | [FAQ][sc] and [company article, supporting lead][sc2] describe placement verification and centroid data for Gerbers or intelligent design files. Corner and sign ? | Provide visible marks or supporting documentation. |
| Seeed Fusion | [Manufacturing guide][see2] uses rotation and side with a separate orientation drawing. Corner and sign ? | [Service guide][see] describes review for polarity and orientation. |

## Placement machines

**V** These are model-specific machine manuals on third-party hosts. I used only publicly visible material. **I** Supply orientation and board pose are commonly separate inputs, sometimes linked by the machine's angle calculation. No cross-brand pin-1 quadrant follows from these examples.

| System | Verified reference |
|---|---|
| [Yamaha SMT programming manual, p. 2-7, R][ya] | With pickup angle 0°, mounting rotation starts at the loaded pose, positive CCW seen from above. The manual gives other cases for ±90° pickup. |
| [Fuji NXT QD004-05, ch. 4 p. 72 and ch. 8][fj] | The SOIC example has lead rows above and below at direction 0, with upward supply. Approved vendor data can accommodate different supply directions in one job. No unique pin-1 corner is visible in that figure. |
| [Panasonic NPM-DGS, §6.5, p. 6-105 and following][pa] | Supply angle, package rotation and CAD placement conversion are distinct. A package rotation does not automatically change placement. Fixed feeder corner ? |
| [Siemens SIPLACE SX1/SX2, June 2009, §5.13.3 Fig. 5.13-1][asm] | Package coordinate system and pickup/nozzle angle are paired. Tape examples show SOT-23 90° and SO-IC 0°. These numbers are pickup examples. Current ASM software defaults ? |
| [Juki KE-2070/2080 manual II pp. 2-44–46, Table 2.3.2][ju] and [RS-1 §5.1.5][rs] | The KE machine defines the board posture by component type and sets supply angle for actual presentation. Front/rear feeding is compensated. RS-1 troubleshooting distinguishes both fields. |

## CAD and a practical release rule

| CAD library | Published evidence **V**, interpretation **I** |
|---|---|
| [KiCad KLC F4.2][ki] | Upper left, A-like. Two-terminal and single-row parts use 1 left. Center-start packages use top center. Preserve this for KLC contributions. |
| [Altium Designer][al] | The IPC wizard claims 7351B compliance, supporting an A-like expectation. I found no universal managed or imported library guarantee. |
| [Autodesk EAGLE manual p. 35][ea] and [Fusion package generator][fu] | EAGLE describes a 7351B land-pattern target. No common orientation guarantee for all Fusion, EAGLE and supplier libraries. [JLC's EAGLE exporter][jlce] also handles rotations. |
| [EasyEDA Standard][ee] and [Pro][eep] | Zero is the footprint as drawn. Both ask designers to check the specification. Neither establishes a guaranteed mapping to a JLC C-number. |

**I — choose IEC B for new private library parts.** Use a documented body centroid where appropriate, mark pin 1 or K, and preserve a consistent local origin. [IEC §§4.1–4.6][rules] distinguish origin from orientation and make the level declaration mandatory when using that file convention. If a fixed CSV schema cannot carry it, retain the declaration in the source data and assembly notes, and translate the CSV for the receiver. A side note alone is not the IEC header.

### Applying the 12 observations

**U/I** The data below are your top-view observations compared with [IEC Tables 8–9][tables]. The last column is what to **add** to a B angle in a top-view CCW [JLC export][jlc2] for these specific preview entries.

| Reported zero | Parts | A matches | B matches | Add to B |
|---|---|---:|---:|---:|
| Lower left, rightward | ME6211, MT3608, LM358, MAX3232, ADS1115, STM8S003, STM32F103, ATmega328P | 0 | 8 | 0° |
| Lower right, upward | MMBT3904, AMS1117 | 0 | 0 | −90° |
| Upper left, downward | PCA9685PW, ESP32-C3 | 2 | 0 | +90° |
| **Total of 12** | **Two match neither** | **2** | **8** | **4 corrections under B, 10 under A** |

**I** For the same top view, let δ be the CCW turn from the receiver's zero to your library zero. Export (board angle + δ) modulo 360 for CCW. For CW negate the sum before wrapping. A B-library SOIC at 0° goes to 90° for an A-zero CCW receiver or 270° in [MacroFab XYRS][mac]. Neither sign change alone nor one global offset fixes a mixed library.

**I** Store the verified offset by assembler, import format, footprint revision and ordering code, including the C-number where applicable. Validate both board sides using an asymmetric footprint at 0° and 90°. Confirm actual numbered pads against the assembly drawing after export and recheck changed parts. Do not apply feeder compensation a second time. [JLC review][jlc], [PCBWay view convention][pw] and [Juki supply settings][ju] support those checks. The data favor B here and at [Eurocircuits][euro]. No matched seven-assembler dataset establishes a global winner.

### What would settle the remaining questions

- **P** The full [IPC-7352 §7][newipc2] and a publisher clarification would settle the newer rule and confusing cover. Full [EIA-481-F][eia3] and [IEC 60286-3 §6][tape2] would settle exceptions and any common quadrant terminology.
- **P/D** The released [IPC-2581C §3.3.2 and Table 8-43][xtoc] and [IPC-D-356B §8.8][d] would verify the respective draft and secondary readings.
- **I** Definitive per-part answers require the actual ordering suffix, reel drawing and assembler's import mapping. The [JLC FAQ][jlc] describes advice and review. Only a published mapping or controlled comparison against the exact C-numbers could confirm their library relationship. Brand-wide feeder defaults require the machine and software edition's component-data manual.

[iec]: https://webstore.iec.ch/en/publication/27498
[rules]: https://cdn.standards.iteh.ai/samples/22959/72e624a1b6b2487e9759fa0a309144d1/IEC-61188-7-2017.pdf
[tables]: https://theiteh.com/catalog/standards/iec/7caf901c-d7d6-4df4-997a-205d80b40876/iec-61188-7-2017
[status]: https://www.electronics.org/ipc-document-revision-table
[ipc]: https://studylib.net/doc/27656506/ipc-7351b---generic-requirements-for-surface-mount-design...
[ipccontents]: https://www.electronics.org/TOC/IPC-7351B.pdf
[newipc]: https://www.electronics.org/TOC/IPC-7352-TOC.pdf
[newipc2]: https://www.ipc.org/TOC/IPC-7352-TOC.pdf
[s1]: https://cdn.standards.iteh.ai/samples/101807/e4e3055def8b44059d93fa4de53e8fe6/IEC-61188-6-1-2021.pdf
[s2]: https://standards.theiteh.com/catalog/standards/clc/bea5d800-36b0-4bfa-a550-5aa94252b189/en-iec-61188-6-2-2021
[s3]: https://cdn.standards.iteh.ai/samples/104916/9f97775a0fa14bec95111321ad033057/IEC-61188-6-3-2024.pdf
[s4]: https://www.vde-verlag.de/iec-normen/preview-pdf/info_iec61188-6-4%7Bed1.0%7Db.pdf
[cat1]: https://webstore.iec.ch/en/publication/62445
[cat2]: https://webstore.iec.ch/en/publication/65521
[cat3]: https://webstore.iec.ch/en/publication/68140
[cat4]: https://webstore.iec.ch/en/publication/34014
[eia]: https://share.ansi.org/Shared%20Documents/Standards%20Action/2021-PDFs/SAV5233.pdf
[eia2]: https://share.ansi.org/Shared%20Documents/Standards%20Action/2026-PDFs/SAV5749.pdf
[eia3]: https://standards.globalspec.com/std/14462438/eia-481-f
[old]: https://www.wdw666.com/upload/202309/%E8%BD%BD%E5%B8%A6%E6%8B%89%E5%8A%9B%E9%80%9F%E5%BA%A6%E5%9B%BD%E9%99%85%E6%A0%87%E5%87%86%E5%BB%BA%E8%AE%AE%EF%BC%88EIA-481-E%E8%8B%B1%E6%96%87%E7%89%88.pdf
[idt]: https://www.renesas.com/en/document/gde/eia-481-e-taping-surface-mount-components-automated-handling
[tape]: https://webstore.iec.ch/en/publication/66556
[tape2]: https://assets.vde-verlag.de/iec-normen/preview-pdf/info_iec60286-3%7Bed7.0%7Db.pdf
[xform]: https://www.artwork.com/ipc2581/IPC-2581C.pdf
[xtoc]: https://www.ipc.org/TOC/IPC-2581C-toc.pdf
[xnew]: https://www.ipc2581.com/ipc-2581-activities-at-ipc-apex/
[odb]: https://odbplusplus.com/wp-content/uploads/sites/2/2024/08/odb_spec_user.pdf
[odbc]: https://odbplusplus.com/design/resources/documentation/
[d]: https://www.ipc.org/TOC/IPC-D-356B.pdf
[dt]: https://www.downstreamtech.com/downloads/IPCD356_Simplified.pdf
[d2]: https://www.yumpu.com/en/document/view/6218442/ipc-d-356-ntd-netlist-format-solidigm
[jlc]: https://jlcpcb.com/help/article/pcb-assembly-faqs-part-2
[jlc2]: https://jlcpcb.com/help/article/pick-place-file-for-pcb-assembly
[cn]: https://www.jlc.com/portal/server_guide_4074.html
[pw]: https://www.pcbway.com/helpcenter/design_instruction/How_to_create_a_Centroid_File_from_Eagle__Altium_Sprint_Layout_and_ORCAD_.html
[pw2]: https://www.pcbway.com/smt_ordering_guide.html
[euro]: https://www.eurocircuits.com/technical-guidelines/pcb-assembly-guidelines/defining-pin-1-zero-point-rotation/
[ais]: https://community.aisler.net/t/component-orientation-and-polarity-rules-for-assembly/45
[mac]: https://apidocs.macrofab.com/reference/post_api-v3-pcb-pcb-id-pcb-version-import
[sc]: https://www.screamingcircuits.com/faq
[sc2]: https://www.screamingcircuits.com/blog/pcb-design-file-requirements-for-assembly-what-you-need-to-submit-for-a-successful-build
[see]: https://wiki.seeedstudio.com/Service_for_Fusion_PCB/
[see2]: https://wiki.seeedstudio.com/service_for_fusion_manufacturing_documents/
[on]: https://www.onsemi.com/pub/collateral/brd8011-d.pdf
[nxp]: https://www.nxp.com/docs/en/packing/SOT361-1_118.pdf
[nxp2]: https://www.nxp.com/docs/en/packing/SOT361-1_128.pdf
[nxp3]: https://www.nxp.com/webapp/chemical-content/PCA9685PW_cm_118.html
[nxp4]: https://www.nxp.com/docs/en/application-note/AN2265.pdf
[esp]: https://docs.espressif.com/projects/esp-packaging/en/latest/esp32c3/esp-packaging-en-master-esp32c3.pdf
[st]: https://www.st.com/resource/en/technical_note/dm00156963-tape-and-reel-shipping-media-for-stm8-and-stm32-microcontrollers-in-qfp-packages-stmicroelectronics.pdf
[st2]: https://www.st.com/resource/en/datasheet/tn1515-600b.pdf
[ti]: https://www.ti.com/packaging/docs/carriermaterial/downloadCarrierReport?OPN=LM358DR
[ti2]: https://www.ti.com/packaging/docs/carriermaterial/downloadCarrierReport?OPN=ADS1115IDGSR
[ki]: https://klc.kicad.org/footprint/f4/f4.2/
[al]: https://www.altium.com/documentation/altium-designer/components-libraries/creating-pcb-footprint?help-data=PCB.PCBLib.3D+Body
[fu]: https://help.autodesk.com/cloudhelp/ENU/Fusion-ECAD/files/ECD-GENERATE-3D-PKG-TSK.htm
[ea]: https://forums.autodesk.com/autodesk/attachments/autodesk/fusion-electronics-forum-en/8948/1/manual_en.pdf
[ee]: https://docs.easyeda.com/en/PCBLib/PCBLib-Create/
[eep]: https://prodocs.easyeda.com/en/footprint/file-new-footprint/
[ya]: https://www.scribd.com/document/726882811/EPP2158620-SMT-Programming-E
[fj]: https://islandsmt.com/wp-content/uploads/2017/04/Fuji-Scalable-Placement-Platform-NXT-Programming-Manual1.pdf
[pa]: https://www.scribd.com/document/1027740539/NPM-W2-DGS-PROGRAMING-2-3
[asm]: https://www.scribd.com/document/1042898679/00196457-01-BA-SX-EN
[ju]: https://www.scribd.com/document/692172780/KE-2070-2080-80R-Operation-Manual2-Rev08-E
[rs]: https://www.scribd.com/document/856076283/RS-1-ForOperator-E
[oldiec]: https://cdn.standards.iteh.ai/samples/13850/ebba78f7767f4f63a917074e0683d6ca/IEC-61188-7-2009.pdf
[led]: https://www.we-online.com/components/products/datasheet/150060SS55040.pdf
[ais2]: https://community.aisler.net/t/rendering-guarantee-for-amazing-assembly/2427
[jlce]: https://jlcpcb.com/help/article/how-to-generate-bom-and-cpl-from-eagle-cad-automatically
[j1]: https://d33v4339jhl8k0.cloudfront.net/docs/assets/59f1de7804286313cffbb22c/images/601cdcd2fb34b55df443d9f7/file-9xkA8lAeVg.png
[j2]: https://d33v4339jhl8k0.cloudfront.net/docs/assets/59f1de7804286313cffbb22c/images/601cdcfeac2f834ec5385af5/file-7VKzrA8szB.png
[j3]: https://www.jlc.com/uploadfiles/image/20180813/1534152186582026237.png
