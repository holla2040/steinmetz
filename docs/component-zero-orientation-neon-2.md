### **1\. The Answer in Three Sentences**

Two main international standards define zero-degree component orientation for PCB footprint libraries: **IEC 61188-7:2017**, which recommends **Level B** (Pin 1 in the **lower-left** corner) for new libraries, and the legacy **IPC-7351** family, which popularized **Level A** (Pin 1 in the **upper-left** corner). Both standards are independent of tape-and-reel packaging standards (**EIA-481** and **IEC 60286-3**), which orient parts in carrier pockets for mechanical feeding rather than CAD library consistency. Because CAD tools, library vendors, and assemblers do not follow a single universal zero, the most important rule in practice is to pick one standard (typically **IEC 61188-7 Level B** or **IPC-7351 Level A**), apply it consistently across your entire library, set the origin to the geometric body center, and provide clear Pin 1 markings on assembly drawings.

### **2\. Table of Standards**

*(Note: Full texts of IPC, IEC, and EIA standards are paywalled. Claims below are marked as **read in the standard** where verified in official publisher previews/tables of contents, **quoted by a third party** where sourced from vendor app notes/guides, or **inference**.)*

| Standard | Edition & Year | Status | Zero-Orientation Rule | Rotation Direction & View | Source / Link |
| :---- | :---- | :---- | :---- | :---- | :---- |
| **IPC-SM-782** | Rev A (1987–2005) | Replaced by IPC-7351 *(quoted by a third party)* | Pin 1 in **lower-left** corner (equivalent to Level B) *(quoted by a third party)* | Counterclockwise (CCW), top view *(quoted by a third party)* | [PCB Libraries](https://www.pcblibraries.com/forum/zero-component-orientation_topic3694.html) |
| **IPC-7351 / 7351A / 7351B** | 7351 (2005), 7351A (2007), 7351B (June 2010\) | **No Longer Maintained**; 7351C was never released and was replaced by IPC-7352 *(quoted by a third party)* | **Level A**: Pin 1 on **left** (2-pin) or **upper-left** (multi-pin); **top-center** for center-pin-1 packages *(quoted by a third party; Clause "Zero Component Orientations" appears on p. 65 of 2005 TOC, full text paywalled)* | Counterclockwise (CCW), top view *(quoted by a third party)* | [IPC-7351 TOC](https://www.electronics.org/TOC/IPC-7351.pdf), [IPC-7351B AppNote](https://scancad.net/wp-content/uploads/2019/02/zero-orientation-cad-libaray.pdf) |
| **IPC-7352** | May 2023 | **Current** generic land pattern guideline *(quoted by a third party)* | Full text paywalled; third-party toolmakers (PCB Libraries) pair IPC-7352 land pattern math with IEC 61188-7 Level B zero orientation *(quoted by a third party / inference)* | Counterclockwise (CCW), top view *(quoted by a third party)* | [Aivon PCB Guide](https://www.aivon.com/blog/pcb-design/ipc-7351-vs-ipc-7352-pcb-land-pattern-design-guide/) |
| **IEC 61188-7** | Ed. 1.0 (2009); **Ed. 2.0 (2017)** | **Current** international standard *(read in the standard preview)* | Defines **Level A** (Pin 1 upper-left) and **Level B** (Pin 1 lower-left). Clause 4.1 & Introduction state: *"level B should be used as the preferred orientation"* for new libraries *(read in the standard preview; Tables 1–7 paywalled)* | Top view (Clause 4.2); CCW rotation *(read in preview / quoted by a third party)* | [IEC 61188-7:2017 Preview](https://cdn.standards.iteh.ai/samples/22959/72e624a1b6b2487e9759fa0a309144d1/IEC-61188-7-2017.pdf) |
| **ANSI/EIA-481** | Rev C (2003), Rev D/E/F (later revisions) | **Current** (latest revision paywalled) | **Tape-and-reel only** (Clause 4.14): defines Quadrant 1–4 pocket orientation based on sprocket holes and feed direction; varies by package family *(read in Rev C / quoted by a third party)* | Top view of carrier tape, sprocket holes at top *(read in Rev C / vendor doc)* | [EIA-481-C PDF](https://community.nxp.com/pwmxy87654/attachments/pwmxy87654/kinetis/37830/1/EIA-481-2003.pdf), [onsemi BRD8011](https://www.onsemi.com/pub/collateral/brd8011-d.pdf) |
| **IEC 60286-3** | **Ed. 7.0 (Nov 2022\)** (Ed. 6.0 2019 withdrawn; AMD1 forecast 2027\) | **Current** *(read in IEC webstore & preview)* | **Tape-and-reel only** (Clause 6: *"Polarity and orientation requirements of components in the tape"* — paywalled) *(read in TOC preview)* | Top view of carrier tape *(inference from scope)* | [IEC 60286-3:2022 Preview](https://cdn.standards.iteh.ai/samples/104070/736b04a4e9d04b69a925094774e3c1f3/IEC-60286-3-2022.pdf) |

#### **Why the Standards Split (Level A vs. Level B)**

* **The 2005 Split:** For 18 years (1987–2005), **IPC-SM-782** placed Pin 1 in the **lower-left** corner *(quoted by a third party)*. In 2005, **IPC-7351** changed this to **upper-left** (later labeled **Level A**) *(quoted by a third party)*.  
* **The IEC Compromise:** When **IEC 61188-7** was published (2009, updated 2017), it documented both **Level A** (legacy IPC-7351) and **Level B** (legacy IPC-SM-782 / lower-left), explicitly recommending **Level B** for new CAD libraries *(read in the standard preview)*. Proponents of Level B cite horizontal screen/paper aspect ratios and continuity with IPC-SM-782 *(quoted by a third party, forum)*.

### **3\. Table of Package Families**

*(Note: IPC-7351B orientations below are **quoted by a third party** from ScanCAD's IPC-7351B AppNote 10831 and Sierra Circuits. IEC 61188-7:2017 Level B general rules are **read in the preview** and **quoted by a third party**, as Tables 1–7 are paywalled. EIA-481-D quadrant mappings are **quoted by a third party**.)*

| Package Family | IPC-7351B (Level A) | IEC 61188-7:2017 (Level B) | EIA-481-D (Tape & Reel) | Notes & Exceptions |
| :---- | :---- | :---- | :---- | :---- |
| **Chip Resistors, Capacitors, Inductors** | Pin 1 on **Left** (horizontal) | Pin 1 on **Left** (horizontal) *(read in Clause 4.2: "pin one as being on the left-hand side")* | Long axis perpendicular or parallel depending on tape width *(inference from EIA-481-C)* | Pin 1 is always the **Positive** pin if polarized. |
| **Polarized Capacitors (Tantalum, Aluminum Electrolytic)** | Pin 1 (**Positive / Anode**) on **Left** | Pin 1 (**Positive / Anode**) on **Left** *(read in Clause 4.2)* | Varies by manufacturer/case size *(quoted by a third party)* | Opposite of diodes (where Pin 1 is Cathode). |
| **Diodes & LEDs (Molded, MELF, Chip)** | Pin 1 (**Cathode**) on **Left** | Pin 1 (**Cathode**) on **Left** *(read in Clause 4.2)* | Varies by manufacturer *(quoted by a third party)* | **Exception:** LEDs and diodes frequently vary in datasheets; some CAD libraries put Anode on Pin 1, so silkscreen polarity marks are critical *(quoted by a third party, forum)*. |
| **SOT-23 (3, 5, 6 pin)** | Pin 1 in **Upper-Left** | Pin 1 in **Lower-Left** *(quoted by a third party)* | **Quadrant 3** (Lower-Right) for miniature SOTs | **Exception:** Tape orientation varies by 180° between manufacturers even for the same SOT-23-6 package *(quoted by a third party, forum)*. |
| **SOT-89, SOT-223, TO-252 (DPAK)** | Pin 1 in **Upper-Left** | Pin 1 in **Lower-Left** *(quoted by a third party)* | **Quadrant 2** (Upper-Left) for TO-252/TO-263; **Quadrant 3** for SOT-89/SOT-223 *(quoted by a third party)* | EIA-481-C Clause 4.14(g) explicitly overrides older rules for SOT-89 and SOT-223 *(read in EIA-481-C)*. |
| **SOIC, SOP, SSOP, TSSOP, MSOP** | Pin 1 in **Upper-Left** | Pin 1 in **Lower-Left** *(quoted by a third party)* | **Quadrant 1** (Lower-Left) for SOIC/SOP/SSOP; **Quadrant 2** (Upper-Left) for TSSOP | Long axis is vertical in Level A (pins left/right) and horizontal in Level B (pins top/bottom) *(inference from pin-1 corner \+ CCW numbering)*. |
| **QFN / DFN (Square & Rectangular)** | Pin 1 in **Upper-Left** | Pin 1 in **Lower-Left** *(quoted by a third party)* | **Quadrant 1** (Lower-Left) for rectangular QFN; **Quadrant 2** (Upper-Left) for square QFN | IPC-7351B lists separate vertical/horizontal rectangular QFN rules, both with Pin 1 Upper-Left. |
| **QFP (Square & Rectangular)** | Pin 1 in **Upper-Left** | Pin 1 in **Lower-Left** *(quoted by a third party)* | Varies by tray/tape *(inference)* | Same as QFN unless Pin 1 is in the center of a side. |
| **BGA (Square & Rectangular)** | Pin **A1** in **Upper-Left** | Pin **A1** in **Lower-Left** *(quoted by a third party)* | **Quadrant 1** (Lower-Left) | Drawn in **top view** (looking through the package) per IEC 61188-7 Clause 4.2 *(read in preview)*. |
| **Parts with Pin 1 in Middle of a Side (PLCC, LCC, Bumper QFP)** | Pin 1 at **Top-Center** | Pin 1 at **Left-Center** *(quoted by a third party)* | Varies by tape/tube | **Exception:** One forum source (2026) claims IEC 61188-7 uses "lower center", while PCB Libraries (2026) states "Left Center (Quadrants 1–2)". Paywalled IEC table needed to confirm. |
| **Connectors** | Pin 1 in **Upper-Left** or **Left** *(inference from general rule; not listed in AppNote 10831 excerpt)* | Pin 1 on **Left** / **Lower-Left** *(read in Clause 4.2 general rule)* | Custom per datasheet *(inference)* | **Exception:** Connectors often have asymmetric bodies; the pick-and-place origin must be the **geometric body center** (or pick-cap center), not Pin 1\. |

### **4\. Common Practice, Rotation, Data Formats, and Where Practice Departs from Standards**

#### **Rotation Direction, Reference Point, and Bottom-Side Parts**

* **Direction & View:** Both standards and virtually all CAD tools define rotation as **counterclockwise (CCW)** from 0° to 360° when viewed from the **top** of the board *(quoted by a third party)*.  
* **Reference Point (Origin):** Pick-and-place machines require the **geometric center of the component body** (centroid) as the pick origin *(quoted by a third party)*. IEC 61188-7 Clause 4.2 notes that the land pattern origin *"may be different from the origin point of the placement"* *(read in preview)*. Leaving the footprint origin on Pin 1—a legacy habit for through-hole parts and older KiCad guidelines—causes nozzle pick misses on asymmetric parts *(quoted by a third party)*.  
* **Bottom-Side Components:** There is **no universal CAD standard** for how bottom-side rotation and mirroring are exported in plain CSV centroid files *(quoted by a third party, forum)*. Some CAD tools mirror over the X-axis and add CCW rotation as seen from the top; others mirror over the Y-axis or negate X coordinates *(quoted by a third party)*.

#### **Tape-and-Reel vs. Footprint Zero**

* **Independent by Design:** **EIA-481** and **IEC 60286-3** are packaging standards for mechanical feeding, not CAD footprint standards *(read in EIA-481-C / IEC 60286-3 TOC)*. Even within EIA-481-D, different package families place Pin 1 in Quadrant 1, Quadrant 2, or Quadrant 3 *(quoted by a third party)*, and different manufacturers tape the exact same package rotated 180° from each other *(quoted by a third party)*.

#### **Data Exchange Formats (IPC-2581, ODB++, Centroid/CPL)**

* **Centroid / CPL (CSV) Files:** Carry only X, Y, Rotation, Side relative to **your CAD library's own zero** *(quoted by a third party)*. They do not define what 0° looks like, so assemblers treat the rotation column as a reference only.  
* **ODB++ and IPC-2581:** Carry the full package geometry, pad locations, Pin 1 marker, centroid, and mirror flag (x, y, rot, mirror) *(quoted by a third party)*. Because the CAM software can see the actual Pin 1 pad and body outline, it can automatically reconcile your library's zero against the feeder's tape orientation *(quoted by a third party)*.

#### **Who Follows What in Practice**

* **Library Vendors & EDA Tools:**  
  * **PCB Libraries (Footprint Expert):** Defaults to **IEC 61188-7 Level B** (Pin 1 lower-left) *(quoted by a third party)*.  
  * **Octopart / Altium:** Recommends **IPC-7351B Level A** (Pin 1 upper-left) when not otherwise specified, though Level B is permitted *(quoted by a third party)*.  
  * **KiCad:** Historically used Pin 1 as the anchor for through-hole footprints and mixed conventions across community parts, though modern SMD footprints generally align with IPC-7351A/B (Pin 1 upper-left / left) *(quoted by a third party, forum)*.  
* **Assemblers (Regional & Turnkey):**  
  * **JLCPCB (China / EasyEDA ecosystem):** Explicitly departs from IPC/IEC. Their official FAQ states: *"Zero orientation for PCB library should match the component orientation in the packaging(tape/reel)"* *(quoted by a third party, JLCPCB 2026\)*. Because this varies by part number, users either adjust rotations in JLCPCB's web previewer or rely on JLCPCB engineers to correct them against silkscreen markings.  
  * **Contract Manufacturers (North America / Europe / Global):** Expect inconsistent customer libraries and routinely verify and correct every BOM line item during CAM/machine setup (using Valor, Essemtec, Universal, etc.) *(quoted by a third party, forum)*.

### **5\. Recommended Convention for a New Library**

Adopt **IEC 61188-7:2017 Level B** (or **IPC-7351B Level A** if you heavily import Altium/Octopart footprints) and enforce these four rules strictly:

> 1. **Pick One Standard and Never Mix:** **IEC 61188-7 Level B** (Pin 1 **lower-left**, 2-pin Pin 1 **left**, horizontal body) is the current international recommendation for new libraries. However, **IPC-7351B Level A** (Pin 1 **upper-left**, 2-pin Pin 1 **left**) remains widely used in North American EDA ecosystems. Consistency matters far more to assemblers than whether you choose A or B.  
> 2. **Never Match Tape-and-Reel in Your CAD Library:** Tape orientation changes between vendors and reel sizes. Keep your CAD library independent of packaging.  
> 3. **Set Origin to Geometric Body Center:** Always place (0,0) at the geometric center of the component body (pick surface), not Pin 1, so pick-and-place centroids are accurate out of the box.  
> 4. **Export Intelligent Data \+ Clear Assembly Drawings:** Export **ODB++** or **IPC-2581** whenever your assembler accepts them, and always include an unambiguous **Pin 1 / Cathode / Positive** mark on both the silkscreen and fabrication/assembly drawing.

**Exceptions to Document in Your Library:**

* **Polarized Capacitors vs. Diodes:** Pin 1 \= **Positive (Anode)** for capacitors; Pin 1 \= **Cathode** for diodes/LEDs.  
* **Bottom-Side Exports:** Verify your CAD tool's bottom-side mirroring setting once against your assembler's CAM overlay before production.

### **6\. What Could Not Be Confirmed (Paywalled)**

> 1. **Exact Package Tables in IEC 61188-7:2017 (Tables 1–7):** The public preview confirms Clause 4.1, Clause 4.2, and the preference for Level B, but the package-by-package tables (including whether center-pin-1 packages like PLCC use **left-center** or **lower-center** in Level B, where two third-party sources disagree) are paywalled. **Document to settle it:** Full text of *IEC 61188-7:2017*.  
> 2. **Zero-Orientation Clause in IPC-7352 (2023):** Third-party summaries confirm IPC-7352 replaced IPC-7351B, but whether IPC-7352 explicitly mandates Level B, Level A, or defers entirely to IEC 61188-7 could not be verified without the paywalled PDF. **Document to settle it:** Full text of *IPC-7352 (May 2023\)*.  
> 3. **Exact Clause 6 Polarity/Orientation Rules in IEC 60286-3:2022:** The table of contents confirms Clause 6 covers polarity and orientation in tape, but the specific quadrant figures are paywalled. **Document to settle it:** Full text of *IEC 60286-3:2022* and *ANSI/EIA-481-F*.