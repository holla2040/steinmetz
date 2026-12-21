"""Generate the paired Atlas-48 placement fixtures. No CAD installation needed."""

import itertools
import json
import uuid
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "examples" / "atlas48"
LIB = "Atlas48"
REV = "1"
P = 1.27
G = "GND"
V = "V3V3"
NAMES = [
    "Processor",
    "Clock and reset",
    "Power conversion",
    "16-bit ADC and bypass",
    "USB and debug",
    "RS-485",
    "Analog front end",
    "Expansion and status",
    "Relay A",
    "Relay B",
    "Switched output C",
    "Switched output D",
]
PARTS = {}
NETS = defaultdict(list)
MODELS = {}


# Coordinates are top-down mm on PCB and 50 mil grid steps on schematic.
# A model stores ordered logical terminals and their corresponding physical pads.
def add(ref, model, value, xy, cell, pins, nets, **fields):
    pins, nets = pins.split(), nets.split()
    assert ref not in PARTS and len(pins) == len(nets) and len(set(pins)) == len(pins)
    assert MODELS.setdefault(model, pins) == pins
    PARTS[ref] = (model, value, xy, cell, nets, fields)
    for i, net in enumerate(nets, 1):
        NETS[net].append((ref, i))


def link(ref, value, xy, cell, a, b=G, **fields):
    model = {"R": "R0805", "C": "C0805", "Y": "XTAL", "D": "DIODE", "L": "BEAD"}[ref[0]]
    add(ref, model, value, xy, cell, "K A" if ref[0] == "D" else "1 2", a + " " + b, **fields)


def header(n, xy, cell, nets, value):
    count = len(nets.split())
    add(
        "J" + str(n),
        "HDR" + str(count),
        value,
        xy,
        cell,
        " ".join(str(i + 1) for i in range(count)),
        nets,
    )


def controls():
    add(
        "U1",
        "LQFP48",
        "STM32F103C8T6",
        (65, 44),
        (0, 0, 0),
        "VBAT PC13 PC14 PC15 PD0 PD1 NRST VSSA VDDA PA0 PA1 PA2 PA3 PA4 PA5 PA6 PA7 PB0 PB1 PB2 "
        "PB10 PB11 VSS2 VDD2 PB12 PB13 PB14 PB15 PA8 PA9 PA10 PA11 PA12 PA13 VSS3 VDD3 "
        "PA14 PA15 PB3 PB4 PB5 PB6 PB7 BOOT0 PB8 PB9 VSS1 VDD1",
        "V3V3 STATUS IN1 IN2 OSC_IN OSC_OUT RESET GND AVDD ADC1 ADC2 ADC3 ADC4 CS1 SCK1 MISO1 MOSI1 "
        "DRIVE1 DRIVE2 BOOT1 DRIVE3 DRIVE4 GND V3V3 CS2 SCK2 MISO2 MOSI2 DE TX RX USB_DM USB_DP SWDIO "
        "GND V3V3 SWCLK ADC_RDY AUX2 AUX3 AUX4 SCL SDA BOOT0 AUX5 AUX6 GND V3V3",
        CURRENT_CORE_A="0.120",
        SUPPLY_CORE="VDD1,VDD2,VDD3",
        RETURN_CORE="VSS1,VSS2,VSS3",
        SHARE_CORE="EQUAL",
        CURRENT_ANALOG_A="0.010",
        SUPPLY_ANALOG="VDDA",
        RETURN_ANALOG="VSSA",
    )
    link("Y1", "8MHz", (55, 43), (1, 0, 0), "OSC_IN", "OSC_OUT")
    for i, net in enumerate(["OSC_IN", "OSC_OUT"]):
        link("C" + str(1 + i), "18p", (55, 39 + 7 * i), (1, i, 14), net)
    link("R1", "10k", (57, 52), (1, 0, 28), V, "RESET")
    link("C3", "100n", (52, 53), (1, 1, 28), "RESET")
    link("R2", "10k", (65, 35), (1, 0, 42), "BOOT0")
    link("R3", "10k", (74, 51), (1, 1, 42), "BOOT1")
    header(1, (65, 6), (1, 0, 63), "V3V3 BOOT0 RESET GND", "BOOT / RESET")
    header(2, (13, 6), (2, 0, 0), "V12 GND", "12V IN")
    add(
        "U2",
        "REG3",
        "12V to 5V",
        (16, 22),
        (2, 0, 18),
        "IN GND OUT",
        "V12 GND V5",
        SOURCE="OUT",
        INPUT="IN",
        RETURN="GND",
    )
    add(
        "U3",
        "REG3",
        "5V to 3V3",
        (35, 22),
        (2, 1, 18),
        "IN GND OUT",
        "V5 GND V3V3",
        SOURCE="OUT",
        INPUT="IN",
        RETURN="GND",
    )
    for i, (net, x) in enumerate(zip(["V12", "V5", "V5", "V3V3"], [11, 21, 30, 40])):
        link(
            "C" + str(4 + i),
            "10u",
            (x, 28),
            (2, i % 2, 36 + 14 * (i // 2)),
            net,
            BYPASS_FOR=["U2.IN", "U2.OUT", "U3.IN", "U3.OUT"][i],
        )
    link("L1", "600R@100M", (57, 56), (2, 0, 66), V, "AVDD")
    for i, (pin, xy) in enumerate(
        zip(["VDD1", "VDD2", "VDD3", "VDDA", "VBAT"], [(61, 37), (69, 51), (69, 37), (61, 51), (57, 35)])
    ):
        link(
            "C" + str(i + 8),
            "100n",
            xy,
            (3, i % 2, 14 * (i // 2)),
            "AVDD" if i == 3 else V,
            BYPASS_FOR="U1." + pin,
        )
    link("C13", "1u", (61, 54), (3, 1, 28), "AVDD", BYPASS_FOR="U1.VDDA")
    link("C14", "4u7", (73, 37), (3, 0, 42), V)
    add(
        "U5",
        "VSSOP10",
        "ADS1115 16-bit",
        (48, 48),
        (3, 0, 65),
        "ADDR ALERT GND AIN0 AIN1 AIN2 AIN3 VDD SDA SCL",
        "GND ADC_RDY GND ADC1 ADC2 ADC3 ADC4 AVDD SDA SCL",
        REGION="AFE",
        BITS="16",
        SUPPLY_ANALOG="VDD",
        RETURN_ANALOG="GND",
    )
    link("C24", "100n", (52.8, 49), (3, 1, 57), "AVDD", BYPASS_FOR="U5.VDD")
    link("R26", "10k", (48, 41), (3, 1, 72), V, "ADC_RDY")
    header(3, (33, 6), (2, 1, 69), "V12 V5 V3V3 AVDD GND", "RAIL TEST")


def interfaces():
    header(4, (114, 6), (4, 0, 0), "VBUS DM DP GND", "USB DEVICE")
    link("R4", "22R", (78, 43), (4, 0, 20), "DM", "USB_DM")
    link("R5", "22R", (78, 40), (4, 1, 20), "DP", "USB_DP")
    link("R6", "1k5", (84, 40), (4, 0, 34), V, "USB_DP")
    # VBUS divider feeds a test connector.
    link("R7", "100k", (109, 15), (4, 0, 48), "VBUS", "SENSE")
    link("R8", "100k", (114, 15), (4, 1, 48), "SENSE")
    header(5, (87, 6), (4, 0, 68), "V3V3 SWDIO SWCLK RESET GND", "SWD")
    header(6, (103, 6), (4, 1, 68), "SENSE GND", "VBUS TEST")
    add(
        "U4",
        "SO8",
        "3V3 RS485",
        (102, 42),
        (5, 0, 4),
        "RO RE_N DE DI GND A B VCC",
        "RX DE DE TX GND A485 B485 V3V3",
        CURRENT_BUS_A="0.060",
        SUPPLY_BUS="VCC",
        RETURN_BUS="GND",
    )
    link("C15", "100n", (105, 37), (5, 1, 4), V, BYPASS_FOR="U4.VCC")
    link("R9", "120R", (110, 42), (5, 0, 26), "A485", "B485")
    link("R10", "10k", (95, 40), (5, 1, 26), "DE")
    header(7, (117, 42), (5, 0, 47), "A485 B485 GND", "RS485")
    header(8, (95, 75), (5, 1, 47), "TX RX DE GND", "UART TEST")
    header(9, (18, 48), (6, 0, 0), "AIN1 AIN2 AIN3 AIN4 GND", "0-3V INPUTS")
    for i in range(4):
        net = "ADC" + str(i + 1)
        link("R" + str(11 + i), "1k", (34, 42 + 4 * i), (6, 0, 21 + 14 * i), "AIN" + str(i + 1), net)
        link("C" + str(16 + i), "10n", (42, 42 + 4 * i), (6, 1, 21 + 14 * i), net)
    for i in range(2):
        header(
            10 + i,
            (39 + 37 * i, 61),
            (7, i, 4),
            "V3V3 CS{0} SCK{0} MISO{0} MOSI{0} GND".format(i + 1),
            "SPI" + str(i + 1),
        )
    header(12, (49, 6), (7, 0, 26), "V3V3 SCL SDA GND", "I2C")
    header(13, (104, 24), (7, 1, 30), "IN1 IN2 ADC_RDY AUX2 AUX3 AUX4 AUX5 AUX6 GND", "GPIO")
    link("R15", "4k7", (73, 30), (7, 0, 44), V, "SCL")
    link("R16", "4k7", (78, 30), (7, 1, 53), V, "SDA")
    link("R17", "1k", (46, 29), (7, 0, 68), V, "LED_A")
    link("D1", "RED LED", (39, 33), (7, 1, 68), "STATUS", "LED_A")


def drivers():
    for i, amps in enumerate(["0.080", "0.120", "0.500", "1.000"]):
        ch = str(i + 1)
        gate, drain = "GATE" + ch, "OUT" + ch
        panel, x = 8 + i, 19 + 30 * i
        link("R" + str(18 + i * 2), "100R", (x - 5, 71), (panel, 0, 0), "DRIVE" + ch, gate)
        link("R" + str(19 + i * 2), "100k", (x + 1, 71), (panel, 1, 0), gate)
        add(
            "Q" + ch,
            "SOT23",
            "NMOS",
            (x, 77),
            (panel, 0, 18),
            "G S D",
            gate + " GND " + drain,
            SWITCH_PATH="D>S",
            MAX_DRAIN_A=amps,
        )
        link("D" + str(i + 2), "FLYBACK", (x + 6, 79), (panel, 1, 18), "V12", drain)
        if i < 2:
            add(
                "K" + ch,
                "RELAY",
                "SPDT 12V",
                (x, 89),
                (panel, 0, 39),
                "A1 A2 COM NO NC",
                f"V12 {drain} COM{ch} NO{ch} NC{ch}",
                CURRENT_COIL_A=amps,
                SUPPLY_COIL="A1",
                RETURN_COIL="A2",
            )
            header(14 + i, (x, 102), (panel, 1, 39), f"COM{ch} NO{ch} NC{ch}", "CONTACTS")
        else:
            header(14 + i, (x, 102), (panel, 0, 42), "V12 " + drain, "INDUCTIVE LOAD")
            PARTS["J" + str(14 + i)][-1].update(CURRENT_LOAD_A=amps, SUPPLY_LOAD="1", RETURN_LOAD="2")
        link("C" + str(20 + i), "1u", (x - 6, 79), (panel, 0, 66), "V12")


controls()
interfaces()
drivers()


# x, y, copper width and height, drill (zero for surface mount)
def pads(m):
    if m == "LQFP48":
        for side in range(4):
            for j in range(12):
                t = round((j - 5.5) * 0.5, 3)
                x, y = [(-4.25, t), (-t, 4.25), (4.25, -t), (t, -4.25)][side]
                yield x, y, *((0.28, 1.5) if side % 2 else (1.5, 0.28)), 0
    elif m == "VSSOP10":
        for i in range(10):
            yield (-2.1 if i < 5 else 2.1), ((i if i < 5 else 9 - i) - 2) * 0.5, 1.2, 0.28, 0
    elif m == "SO8":
        for i in range(8):
            yield (-2.7 if i < 4 else 2.7), round(((i if i < 4 else 7 - i) - 1.5) * 1.27, 3), 1.6, 0.6, 0
    elif m == "SOT23":
        yield from [(-0.95, 1, 0.8, 1, 0), (0.95, 1, 0.8, 1, 0), (0, -1, 0.8, 1, 0)]
    elif m == "RELAY":
        for x, y in [(-6, -4), (6, -4), (0, 4), (6, 4), (-6, 4)]:
            yield x, y, 2.2, 2.2, 1.1
    elif m.startswith("HDR") or m == "REG3":
        count = len(MODELS[m])
        for i in range(count):
            yield round((i - (count - 1) / 2) * 2.54, 3), 0, 1.8, 1.8, 1
    else:
        for s in [-1, 1]:
            yield (1.75 if m in ("DIODE", "XTAL") else 1) * s, 0, 1, 1.3, 0


def bounds(m):
    ps = list(pads(m))
    return max(abs(x) + w / 2 for x, y, w, h, d in ps) + 0.3, max(
        abs(y) + h / 2 for x, y, w, h, d in ps
    ) + 0.3


def pos(cell):
    k, c, r = cell
    return 65 + 111 * (k % 4) + (0 if k == 0 else 26 * (2 * c - 1)), 27 + 96 * (k // 4) + r + (
        32 if k == 0 else 0
    )


def terminals(m):
    n = len(MODELS[m])
    half = (n + 1) // 2
    for i, name in enumerate(MODELS[m]):
        s = -1 if i < half else 1
        y = (i if i < half else n - 1 - i) * 4 - 2 * (half - 1)
        yield name, s, (19 if n > 12 else 10) * s, y // 2 if n > 12 else y


def netclass(n):
    if n in ("V12", "V5", "V3V3", "GND", "AVDD") or n.startswith("OUT"):
        return "POWER"
    if n in ("DP", "DM", "USB_DP", "USB_DM"):
        return "USB"
    if n.startswith(("AIN", "ADC")) and n != "ADC_RDY":
        return "ANALOG"
    return "default"


CLASSES = {"default": 0.2, "POWER": 0.45, "USB": 0.25, "ANALOG": 0.2}
HOLES = [(4, 4), (126, 4), (4, 104), (126, 104)]
# Keep all switching traces out of the area under an isolated fixture rail.
BLOCK = [(7, 59), (24, 59), (24, 64), (7, 64)]


def sub(parent, tag, **attrs):
    return ET.SubElement(
        parent,
        tag,
        {k.rstrip("_"): str(round(v, 5) if isinstance(v, float) else v) for k, v in attrs.items()},
    )


LINKS = {
    "R1": "C3",
    **{f"R{11 + i}": f"C{16 + i}" for i in range(4)},
    **{f"R{18 + 2 * i}": f"R{19 + 2 * i}" for i in range(4)},
}
ENDS = set(LINKS.values())


def height(m):
    return 29 if m == "LQFP48" else (len(MODELS[m]) + 1) // 2 * 2


def drawing(m):
    def path(*ps):
        return [(*a, *b) for a, b in itertools.pairwise(ps)]

    if m in ("R0805", "BEAD"):
        return [(-6, 0, -3, 0), (3, 0, 6, 0)] + path(
            (-3, 0), (-2.5, -1), (-1.5, 1), (-0.5, -1), (0.5, 1), (1.5, -1), (2.5, 1), (3, 0)
        )
    if m in ("C0805", "XTAL"):
        lines = [(-6, 0, -0.7, 0), (0.7, 0, 6, 0), (-0.7, -1.4, -0.7, 1.4), (0.7, -1.4, 0.7, 1.4)]
        if m == "XTAL":
            lines += path((-0.35, -1), (0.35, -1), (0.35, 1), (-0.35, 1), (-0.35, -1))
        return lines
    if m == "DIODE":
        return [(-6, 0, 6, 0), (-1, -1.4, -1, 1.4)] + path((-1, 0), (1, -1.4), (1, 1.4), (-1, 0))
    a = 15 if m == "LQFP48" else 6
    b = height(m)
    return path((-a, -b), (a, -b), (a, b), (-a, b), (-a, -b))


def eagle(pcb):
    root = ET.Element("eagle", version="9.6.2")
    d = sub(root, "drawing")
    sub(d, "settings")
    sub(
        d,
        "grid",
        distance="0.05",
        unitdist="inch",
        unit="inch",
        style="lines",
        multiple=1,
        display="no",
        altdistance=0.025,
        altunitdist="inch",
        altunit="inch",
    )
    layers = sub(d, "layers")
    for i, name in enumerate(
        [
            "Top",
            "Route2",
            "Route3",
            "Route4",
            "Route5",
            "Route6",
            "Route7",
            "Route8",
            "Route9",
            "Route10",
            "Route11",
            "Route12",
            "Route13",
            "Route14",
            "Route15",
            "Bottom",
            "Pads",
            "Vias",
            "Unrouted",
            "Dimension",
            "tPlace",
            "bPlace",
            "tOrigins",
            "bOrigins",
            "tNames",
            "bNames",
            "tValues",
            "bValues",
            "tStop",
            "bStop",
            "tCream",
            "bCream",
            "tFinish",
            "bFinish",
            "tGlue",
            "bGlue",
            "tTest",
            "bTest",
            "tKeepout",
            "bKeepout",
            "tRestrict",
            "bRestrict",
            "vRestrict",
            "Drills",
            "Holes",
            "Milling",
            "Measures",
            "Document",
            "Reference",
            "dxf",
            "tDocu",
            "bDocu",
        ],
        1,
    ):
        sub(
            layers,
            "layer",
            number=i,
            name=name,
            color=4 if i == 1 else 1 if i == 16 else 7,
            fill=1,
            visible="no" if 2 <= i <= 15 or i in (23, 24, 27, 28, 29, 30, 31, 32) else "yes",
            active="no" if 2 <= i <= 15 else "yes",
        )
    for i, name in enumerate(
        ["Nets", "Busses", "Pins", "Symbols", "Names", "Values", "Info", "Guide"], 91
    ):
        sub(layers, "layer", number=i, name=name, color=2 if i == 91 else 4 if i == 94 else 7, fill=1)
    design = sub(d, "board" if pcb else "schematic")

    def line(o, x, y, u, v, layer, width=0.1524):
        sub(o, "wire", x1=x, y1=y, x2=u, y2=v, width=width, layer=layer)

    def rect(o, x, y, u, v, layer, w=0.1524):
        for a, b, c, e in [(x, y, u, y), (u, y, u, v), (u, v, x, v), (x, v, x, y)]:
            line(o, a, b, c, e, layer, w)

    if pcb:
        plain = sub(design, "plain")
        rect(plain, 0, 0, 130, 108, 20, 0)
        for x, y in HOLES:
            sub(plain, "hole", x=x, y=108 - y, drill=3.2)
        rect(plain, 9, 51, 44, 71, 51)
        sub(plain, "text", x=9, y=71.5, size=1, layer=51).text = "AFE / NO DIGITAL CROSSINGS"
        for l in (39, 40, 41, 42, 43):
            sub(plain, "rectangle", x1=7, y1=44, x2=24, y2=49, layer=l)
    lib = sub(sub(design, "libraries"), "library", name=LIB)
    packages = sub(lib, "packages")
    for model in MODELS:
        pkg = sub(packages, "package", name=model)
        a, b = bounds(model)
        rect(pkg, -a, -b, a, b, 51)
        sub(pkg, "text", x=-a, y=b + 0.15, size=0.7, layer=25).text = ">NAME"
        for i, (x, y, w, h, drill) in enumerate(pads(model), 1):
            if drill:
                sub(
                    pkg,
                    "pad",
                    name=i,
                    x=x,
                    y=-y,
                    drill=drill,
                    diameter=w,
                    shape="square" if i == 1 else "round",
                )
            else:
                sub(pkg, "smd", name=i, x=x, y=-y, dx=w, dy=h, layer=1)
    if not pcb:
        symbols = sub(lib, "symbols")
        sets = sub(lib, "devicesets")
        for m, pins in MODELS.items():
            sym = sub(symbols, "symbol", name=m)
            a = (15 if len(pins) > 12 else 6) * P
            b = height(m) * P
            for x, y, u, v in drawing(m):
                line(sym, x * P, -y * P, u * P, -v * P, 94, 0.254)
            sub(sym, "text", x=-a, y=b + 0.5, size=1.4, layer=95).text = ">NAME"
            sub(sym, "text", x=-a, y=-b - 2, size=1.3, layer=96).text = ">VALUE"
            ds = sub(
                sets,
                "deviceset",
                name=m,
                uservalue="yes",
                prefix=next(r[0] for r, p in PARTS.items() if p[0] == m),
            )
            sub(sub(ds, "gates"), "gate", name="G$1", symbol=m, x=0, y=0)
            dev = sub(sub(ds, "devices"), "device", name="", package=m)
            cons = sub(dev, "connects")
            for i, (pin, s, x, y) in enumerate(terminals(m), 1):
                sub(
                    sym,
                    "pin",
                    name=pin,
                    x=x * P,
                    y=-y * P,
                    length="middle",
                    direction="pas",
                    rot="R180" if s > 0 else "R0",
                    visible="off" if len(pins) == 2 else "pin",
                )
                sub(cons, "connect", gate="G$1", pin=pin, pad=i)
            sub(sub(dev, "technologies"), "technology", name="")
    sub(design, "attributes")
    sub(design, "variantdefs")
    classes = sub(design, "classes")
    for i, (name, w) in enumerate(CLASSES.items()):
        sub(classes, "class", number=i, name=name, width=w, drill=0.3)
    if pcb:
        rules = sub(design, "designrules", name="Atlas48")
        for key, v in {
            "layerSetup": "(1*16)",
            "msWidth": "0.15mm",
            "msDrill": "0.3mm",
            "mdWireWire": "0.15mm",
        }.items():
            sub(rules, "param", name=key, value=v)
        sub(design, "autorouter")
        parts = sub(design, "elements")
        signals = sub(design, "signals")
    else:
        sub(design, "modules")
        parts = sub(design, "parts")
        sh = sub(sub(design, "sheets"), "sheet")
        plain = sub(sh, "plain")
        for k, name in enumerate(NAMES):
            x, y = pos((k, 0, 0))
            x = (x - (56 if k == 0 else 28)) * P
            y = (318 - 12 - 96 * (k // 4)) * P
            rect(plain, x, y - 94 * P, x + 108 * P, y, 97)
            sub(
                plain, "text", x=x + 3, y=y - 6, size=2.54, layer=97
            ).text = f"{k + 1:02}  {name.upper()}"
        sub(plain, "text", x=12, y=394, size=3, layer=97).text = (
            "ATLAS 48    /    CONTROL AND I-O    /    REV " + REV
        )
        inst = sub(sh, "instances")
        sub(sh, "busses")
        signals = sub(sh, "nets")
    for ref, (m, value, (x, y), cell, nets, attrs) in PARTS.items():
        if pcb:
            part = sub(
                parts,
                "element",
                name=ref,
                library=LIB,
                package=m,
                value=value,
                x=x,
                y=108 - y,
                locked="yes" if ref.startswith("J") else "no",
            )
        else:
            part = sub(parts, "part", name=ref, library=LIB, deviceset=m, device="", value=value)
            sx, sy = pos(cell)
            sub(inst, "instance", part=ref, gate="G$1", x=sx * P, y=(318 - sy) * P)
        for k, v in attrs.items():
            sub(part, "attribute", name=k, value=v, display="off")
    for n, refs in NETS.items():
        sig = sub(signals, "signal" if pcb else "net", name=n, class_=list(CLASSES).index(netclass(n)))
        for r, i in refs:
            if pcb:
                sub(sig, "contactref", element=r, pad=i)
            else:
                if r in ENDS and i == 1:
                    continue
                seg = sub(sig, "segment")
                m = PARTS[r][0]
                pin, s, dx, dy = list(terminals(m))[i - 1]
                sub(seg, "pinref", part=r, gate="G$1", pin=pin)
                x, y = pos(PARTS[r][3])
                x, y = (x + dx) * P, (318 - y - dy) * P
                if r in LINKS and i == 2:
                    t = LINKS[r]
                    sub(seg, "pinref", part=t, gate="G$1", pin=MODELS[PARTS[t][0]][0])
                    line(seg, x, y, x + 32 * P, y, 91)
                else:
                    line(seg, x, y, x + s * 4 * P, y, 91)
                sub(
                    seg,
                    "label",
                    x=x + s * 4 * P,
                    y=y,
                    size=1.27,
                    layer=95,
                    rot="R0" if s > 0 else "R180",
                )
    ET.indent(root)
    return (
        '<?xml version="1.0" encoding="utf-8"?>\n<!DOCTYPE eagle SYSTEM "eagle.dtd">\n'
        + ET.tostring(root, encoding="unicode")
        + "\n"
    )


def uid(key):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "steinmetz/atlas48/" + key))


def pt(x, y, scale=P):
    return f"{round(x * scale, 5):g} {round(y * scale, 5):g}"


def font(size=1.1, align="", hidden=False):
    return f"(effects (font (size {size} {size})) {align} {'hide' if hidden else ''})"


def prop(k, v, x=0, y=0, hidden=False):
    return f'(property "{k}" "{v}" (at {pt(x, y)} 0) {font(1.15, hidden=hidden)})'


def schematic():
    root = uid("root")
    out = [
        f'(kicad_sch (version 20231120) (generator "eeschema") (uuid {root}) (paper "A2")',
        f'(title_block (title "ATLAS 48   /   Placement regression") (rev "{REV}"))',
        "(lib_symbols",
    ]
    for m, pins in MODELS.items():
        a = 15 if len(pins) > 12 else 6
        b = height(m)
        out.extend(
            [
                f'(symbol "{LIB}:{m}" (pin_numbers hide) (pin_names (offset 0.6) {"hide" if len(pins) == 2 else ""}) (in_bom yes) (on_board yes)',
                prop("Reference", "U"),
                prop("Value", m),
                f'(symbol "{m}_0_1" '
                + (
                    " ".join(
                        f"(polyline (pts (xy {pt(x, -y)}) (xy {pt(u, -v)})) (stroke (width 0.25) (type default)) (fill (type none)))"
                        for x, y, u, v in drawing(m)
                    )
                    if len(pins) == 2
                    else f"(rectangle (start {pt(-a, b)}) (end {pt(a, -b)}) (stroke (width 0.25) (type default)) (fill (type background)))"
                )
                + ")",
                f'(symbol "{m}_1_1"',
            ]
        )
        for i, (name, s, x, y) in enumerate(terminals(m), 1):
            out.append(
                f"(pin passive line (at {pt(x, -y)} {180 if s > 0 else 0}) (length 5.08) "
                f'(name "{name}" {font(1)}) (number "{i}" {font(1)}))'
            )
        out.append("))")
    out.append(")")

    def text(key, value, x, y, size):
        out.append(
            f'(text "{value}" (exclude_from_sim no) (at {pt(x, y)} 0) '
            f"{font(size, '(justify left)')} (uuid {uid(key)}))"
        )

    text(
        "title",
        "ATLAS 48    /    MIXED-SIGNAL CONTROLLER      +      PLACEMENT REGRESSION      /      REV "
        + REV,
        12,
        306,
        2.4,
    )
    for k, name in enumerate(NAMES):
        x, y = 11 + 111 * (k % 4), 12 + 96 * (k // 4)
        out.append(
            f"(rectangle (start {pt(x, y)}) (end {pt(x + 108, y + 91)}) (stroke (width 0.25) "
            f"(type default) (color 66 100 135 1)) (fill (type none)) (uuid {uid(name)}))"
        )
        text("heading" + str(k), f"{k + 1:02}    {name.upper()}", x + 3, y + 4, 1.85)
    for ref, (m, val, xy, cell, nets, attrs) in PARTS.items():
        x, y = pos(cell)
        b = height(m)
        out.extend(
            [
                (
                    f'(symbol (lib_id "{LIB}:{m}") (at {pt(x, y)} 0) (unit 1) (in_bom yes) '
                    f"(on_board yes) (dnp no) (uuid {uid(ref)})"
                ),
                prop("Reference", ref, x, y - b - 1),
                prop("Value", val, x, y + b + 1),
                prop("Footprint", LIB + ":" + m, x, y, True),
            ]
        )
        for k, v in attrs.items():
            out.append(prop(k, v, x, y, True))
        for i in range(1, len(nets) + 1):
            out.append(f'(pin "{i}" (uuid {uid(ref + "." + str(i))}))')
        out.append(f'(instances (project "atlas48" (path "/{root}" (reference "{ref}") (unit 1)))))')
        for i, (_, s, dx, dy) in enumerate(terminals(m)):
            if ref in ENDS and i == 0:
                continue
            p = pt(x + dx, y + dy)
            q = pt(x + dx + 4 * s, y + dy)
            key = ref + "-" + str(i)
            if ref in LINKS and i == 1:
                out.append(
                    f"(wire (pts (xy {q}) (xy {pt(x + dx + 32, y + dy)})) (stroke (width 0) (type default)) (uuid {uid('join' + ref)}))"
                )
            out.append(
                f"(wire (pts (xy {p}) (xy {q})) (stroke (width 0) (type default)) (uuid {uid('w' + key)}))"
            )
            align = "right" if s < 0 else "left"
            out.append(
                f'(global_label "{nets[i]}" (shape passive) (at {q} {180 if s < 0 else 0}) '
                f"{font(1, '(justify ' + align + ')')} (uuid {uid('n' + key)}))"
            )
    out.append('(sheet_instances (path "/" (page "1"))))')
    return "\n".join(out) + "\n"


def board():
    out = [
        '(kicad_pcb (version 20240108) (generator "pcbnew") (general (thickness 1.6)) (paper "A4")',
        (
            '(layers (0 "F.Cu" signal) (31 "B.Cu" signal) (35 "F.Paste" user "F.Paste") '
            '(37 "F.SilkS" user "F.Silkscreen") (39 "F.Mask" user "F.Mask") '
            '(44 "Edge.Cuts" user) (49 "F.Fab" user) (36 "B.SilkS" user "B.Silkscreen") (38 "B.Mask" user "B.Mask"))'
        ),
        "(setup (pad_to_mask_clearance 0))",
    ]
    ids = {n: i for i, n in enumerate(NETS, 1)}
    for n, i in ids.items():
        out.append(f'(net {i} "{n}")')
    for ref, (m, val, (x, y), cell, nets, attrs) in PARTS.items():
        a, b = bounds(m)
        lock = "locked" if ref.startswith("J") else ""
        out.extend(
            [
                f'(footprint "{LIB}:{m}" {lock} (layer "F.Cu") (uuid {uid("pcb" + ref)}) (at {x} {y})',
                f'(property "Reference" "{ref}" (at 0 {-b - 0.75}) (layer "F.SilkS") {font(0.85)})',
                f'(property "Value" "{val}" (at 0 0) (layer "F.Fab") hide {font(1)})',
                f'(path "/{uid(ref)}")',
                f'(fp_rect (start {-a} {-b}) (end {a} {b}) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))',
            ]
        )
        for k, v in attrs.items():
            out.append(f'(property "{k}" "{v}" (at 0 0) (layer "F.Fab") hide {font(1)})')
        for i, (px, py, w, h, d) in enumerate(pads(m), 1):
            n = nets[i - 1]
            typ = "thru_hole " + ("rect" if i == 1 else "circle") if d else "smd rect"
            layers = (
                f'(drill {d}) (layers "*.Cu" "*.Mask")' if d else '(layers "F.Cu" "F.Paste" "F.Mask")'
            )
            out.append(
                f'(pad "{i}" {typ} (at {px} {py}) (size {w} {h}) {layers} (net {ids[n]} "{n}") '
                f"(uuid {uid('pad' + ref + '.' + str(i))}))"
            )
        out.append(")")
    for x, y in HOLES:
        out.append(
            f"(gr_circle (center {x} {y}) (end {x + 1.6} {y}) (stroke (width 0.05) (type default)) "
            f'(fill none) (layer "Edge.Cuts") (uuid {uid("hole" + str(x) + str(y))}))'
        )
    out.append(
        '(gr_rect (start 0 0) (end 130 108) (stroke (width 0.05) (type default)) (fill none) (layer "Edge.Cuts"))'
    )
    out.append(
        '(gr_rect (start 9 37) (end 44 57) (stroke (width 0.15) (type default)) (fill none) (layer "F.Fab"))'
    )
    out.append('(gr_text "AFE / NO DIGITAL CROSSINGS" (at 26 36) (layer "F.Fab") ' + font(1) + ")")
    out.append(
        '(zone (net 0) (net_name "") (layers "F&B.Cu") (name "AFE") (hatch edge 0.5) '
        "(connect_pads (clearance 0)) (min_thickness 0.1) "
        "(keepout (tracks allowed) (vias allowed) (pads allowed) (copperpour allowed) (footprints allowed)) "
        "(polygon (pts (xy 9 37) (xy 44 37) (xy 44 57) (xy 9 57))))"
    )
    points = " ".join(f"(xy {x} {y})" for x, y in BLOCK)
    out.append(
        '(zone (net 0) (net_name "") (layers "F&B.Cu") (hatch edge 0.5) (connect_pads (clearance 0)) '
        "(min_thickness 0.1) (keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) "
        "(copperpour not_allowed) (footprints not_allowed)) (polygon (pts " + points + "))))"
    )
    return "\n".join(out) + "\n"


def libraries():
    """Project-local KiCad libraries so symbols and footprints remain editable."""
    tables = {}
    for kind, dirname in [("sym", "Atlas48.kicad_sym"), ("fp", "Atlas48.pretty")]:
        table = kind + "_lib_table"
        tables["kicad/" + kind + "-lib-table"] = (
            f'({table} (version 7) (lib (name "Atlas48")(type "KiCad")'
            f'(uri "${{KIPRJMOD}}/{dirname}")(options "")(descr "Atlas-48 functional models")))\n'
        )
    defs = schematic().split("(lib_symbols\n", 1)[1].split("\n)\n", 1)[0]
    tables["kicad/Atlas48.kicad_sym"] = (
        '(kicad_symbol_lib (version 20231120) (generator "kicad_symbol_editor")\n'
        + defs.replace('symbol "Atlas48:', 'symbol "')
        + "\n)\n"
    )
    for m in MODELS:
        a, b = bounds(m)
        lines = [
            f'(footprint "{m}" (version 20240108) (generator "pcbnew") (layer "F.Cu")',
            f'(property "Reference" "REF**" (at 0 {-b - 0.75}) (layer "F.SilkS") {font(0.85)})',
            f'(property "Value" "{m}" (at 0 0) (layer "F.Fab") hide {font(1)})',
            f'(fp_rect (start {-a} {-b}) (end {a} {b}) (stroke (width 0.1) (type default)) (fill none) (layer "F.Fab"))',
        ]
        for i, (px, py, w, h, d) in enumerate(pads(m), 1):
            typ = "thru_hole " + ("rect" if i == 1 else "circle") if d else "smd rect"
            layers = (
                f'(drill {d}) (layers "*.Cu" "*.Mask")' if d else '(layers "F.Cu" "F.Paste" "F.Mask")'
            )
            lines.append(f'(pad "{i}" {typ} (at {px} {py}) (size {w} {h}) {layers})')
        tables[f"kicad/Atlas48.pretty/{m}.kicad_mod"] = "\n".join(lines) + "\n)\n"
    return tables


def files(*, kicad_only=False):
    project = {
        "meta": {"filename": "atlas48.kicad_pro", "version": 1},
        "net_settings": {
            "meta": {"version": 3},
            "classes": [
                {
                    "name": "Default" if k == "default" else k,
                    "clearance": 0.15,
                    "track_width": w,
                    "via_diameter": 0.65,
                    "via_drill": 0.3,
                }
                for k, w in CLASSES.items()
            ],
            "netclass_patterns": [
                {"netclass": netclass(n), "pattern": n} for n in NETS if netclass(n) != "default"
            ],
        },
    }
    rules = """(version 1)
(rule "AFE signal separation"
    (condition "A.intersectsArea('AFE') && A.NetClass != 'ANALOG' && A.NetName != 'GND'")
    (constraint disallow track via))
"""
    return {
        "kicad/atlas48.kicad_dru": rules,
        **libraries(),
        **({} if kicad_only else {"eagle/atlas48.sch": eagle(False), "eagle/atlas48.brd": eagle(True)}),
        "kicad/atlas48.kicad_sch": schematic(),
        "kicad/atlas48.kicad_pcb": board(),
        "kicad/atlas48.kicad_pro": json.dumps(project, indent=2) + "\n",
    }


if __name__ == "__main__":
    for name, contents in files().items():
        path = ROOT / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(contents, encoding="utf-8", newline="\n")
