"""Draw a part's 3D model in Fusion's open, empty package editor, from its datasheet sizes (mm). No mouse.

Open the editor first (model_ui.sh start / save). Then:

    python .claude/skills/fusion-library-part/package_model.py NAME '{"kind": "flat", "body": [2.65, 1.85, 1.05], ...}'

The board is z = 0 and the footprint's origin is the model's. Two-pin parts have the cathode on the left. Kinds:

    gull   bent leads, SOD-323     body [L,W,H], span, lead [width, thickness]
    flat   flat leads, SOD-123FL   body, lead_thickness, cathode [inner x, outer x, width], anode [...]
    cbend  SMA, SMB, SMC           body, span, lead [width, length under the body]
    chip   0603 diode              body, terminal
    led    chip LED                body, terminal, board (its thickness)
    melf   LL-34                   length, diameter, cap
    axial  DO-41, DO-35            length, diameter, span, lead (diameter), glass true/false
    round_led  3 mm, 5 mm          diameter, flange, height, span
    ic     gull-wing IC, SOT, SOP  body, span, pitch, lead [width, thickness, foot], left [pad numbers top to bottom],
                                   right [numbers bottom to top], slots (places per side), and pin1 [x, y] for the dot;
                                   optional standoff, and ep [x, y] for an exposed pad (standoff is then about .05)
    quad   gull-wing QFP           body [X,Y,H], span [X,Y], pitch, lead [width, thickness, foot], pins (per side), pin1 [x, y],
                                   standoff. Pin 1 is the top of the left side, then down and round counterclockwise
    dfn    DFN, SON, no leads      body, pitch, lead [width, thickness, length] for the terminals, left, right, slots, pin1
                                   and ep as for ic, standoff (the body's underside, .02)
    parts  anything else           parts [[name, [[x0,x1,y0,y1,z0,z1], ["cyl",p,q,r], ["sph",p,r]], [R,G,B]], ...]

Prints each body's size, to compare with the datasheet, and saves a picture. The editor's document is not saved.
"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.getcwd(), "src"))
from bridge import FusionBridge, fusion_scratch_dir  # noqa: E402

K, SV, AG, WH, GR, GL = (35, 35, 35), (215, 215, 215), (200, 200, 205), (235, 232, 215), (60, 150, 80), (190, 95, 50)


def bx(x0, x1, y, z0, z1):
    return [min(x0, x1), max(x0, x1), -y, y, z0, z1]


def band(n, w, h):
    return ("Cathode band", [bx(-.4 * n, -.3 * n, w / 2, h, h + .01)], SV)


def two(body, top, cathode, anode):
    return [("Body", body, K), top, ("Cathode lead", cathode, AG), ("Anode lead", anode, AG)]


def gull(body, span, lead):
    (n, w, h), (lw, t), m = body, lead, body[0] / 2 + .04
    leg = lambda s: [bx(s * m, s * span / 2, lw / 2, 0, t), bx(s * m, s * (m + t), lw / 2, 0, h / 2 + t / 2),
                     bx(s * (n / 2 - .05), s * (m + t), lw / 2, h / 2 - t / 2, h / 2 + t / 2)]
    return two([bx(-n / 2, n / 2, w / 2, .05, h)], band(n, w, h), leg(-1), leg(1))


def flat(body, lead_thickness, cathode, anode):
    n, w, h = body
    leg = lambda p: [bx(p[0], p[1], p[2] / 2, 0, lead_thickness)]
    return two([bx(-n / 2, n / 2, w / 2, lead_thickness, h)], band(n, w, h), leg(cathode), leg(anode))


def cbend(body, span, lead, thickness=.23):
    (n, w, h), (lw, under), t, e = body, lead, thickness, span / 2
    leg = lambda s: [bx(s * (e - under), s * e, lw / 2, 0, t), bx(s * (e - t), s * e, lw / 2, 0, (h + t) / 2),
                     bx(s * (n / 2 - .05), s * e, lw / 2, (h - t) / 2, (h + t) / 2)]
    return two([bx(-n / 2, n / 2, w / 2, t, h)], band(n, w, h), leg(-1), leg(1))


def chip(body, terminal):
    (n, w, h), t = body, terminal
    return [("Body", [bx(-n / 2 + t, n / 2 - t, w / 2, .02, h - .02)], K),
            ("Cathode band", [bx(-n / 2 + t + .08, -n / 2 + t + .22, w / 2, h - .02, h - .01)], SV),
            ("Cathode terminal", [bx(-n / 2, -n / 2 + t, w / 2, 0, h)], AG), ("Anode terminal", [bx(n / 2 - t, n / 2, w / 2, 0, h)], AG)]


def led(body, terminal, board):
    (n, w, h), t, b = body, terminal, board
    return [("Lens", [bx(-n / 2 + t, n / 2 - t, w / 2, b, h)], WH), ("Board", [bx(-n / 2 + t, n / 2 - t, w / 2, .01, b)], (225, 225, 225)),
            ("Cathode mark", [bx(-n / 2 + .06, -n / 2 + t - .08, w / 2, b, b + .01)], GR),
            ("Cathode terminal", [bx(-n / 2, -n / 2 + t, w / 2, 0, b)], AG), ("Anode terminal", [bx(n / 2 - t, n / 2, w / 2, 0, b)], AG)]


def melf(length, diameter, cap):
    e, r, t = length / 2, diameter / 2, cap
    c = lambda a, b, q: [["cyl", (a, 0, r), (b, 0, r), q]]
    return [("Glass", c(-e + t, e - t, r - .03), GL), ("Cathode band", c(-e + t + .15, -e + t + .55, r - .015), K),
            ("Cathode cap", c(-e, -e + t, r), AG), ("Anode cap", c(e - t, e, r), AG)]


def axial(length, diameter, span, lead, glass=False, tail=3):
    n, r, e, d = length, diameter / 2, span / 2, lead / 2
    z = r + .1
    leg = lambda s: [["cyl", (s * (n / 2 - .1), 0, z), (s * e, 0, z), d], ["cyl", (s * e, 0, z), (s * e, 0, -tail), d], ["sph", (s * e, 0, z), d]]
    c = lambda a, b, q: [["cyl", (a, 0, z), (b, 0, z), q]]
    return [("Body", c(-n / 2, n / 2, r), GL if glass else K), ("Cathode band", c(-.4 * n, -.28 * n, r + .02), K if glass else SV),
            ("Cathode lead", leg(-1), AG), ("Anode lead", leg(1), AG)]


def round_led(diameter, flange, height, span):
    r, e, w = diameter / 2, span / 2, .25
    leg = lambda x, z: [[x - w, x + w, -w, w, -z, .3]]
    return [("Lens", [["cyl", (0, 0, 0), (0, 0, 1), flange / 2], ["cyl", (0, 0, 0), (0, 0, height - r), r], ["sph", (0, 0, height - r), r]], (200, 30, 30)),
            ("Cathode lead", leg(-e, 2.2), AG), ("Anode lead", leg(e, 3), AG)]


def wing(n, e, t, foot, mid):
    """A gull-wing lead's foot, leg and shoulder as (inner, outer, z0, z1), outward from the centre of a body n wide."""
    return [(e - foot, e, 0, t), (e - foot, e - foot + t, 0, mid + t / 2), (n / 2 - .05, e - foot + t, mid - t / 2, mid + t / 2)]


def top(body, pin1, boxes):
    return [("Body", boxes, K), ("Pin 1 dot", [["cyl", (pin1[0], pin1[1], body[2]), (pin1[0], pin1[1], body[2] + .01), min(.3, body[0] / 8)]], SV)]


def exposed(ep, standoff, inner):
    """The pad under the body, .02 into it. ``inner`` is where the leads start."""
    if not ep:
        return []
    if ep[0] / 2 >= inner:
        raise ValueError("the exposed pad touches the leads")
    return [("Exposed pad", [bx(-ep[0] / 2, ep[0] / 2, ep[1] / 2, 0, standoff + .02)], AG)]


def ic(body, span, pitch, lead, left, right, slots, pin1, standoff=.1, ep=None):
    """Leads left and right. ``left`` and ``right`` name the pad in each place, None for an empty one."""
    (n, w, h), (lw, t, foot) = body, lead
    if len(left) != slots or len(right) != slots:
        raise ValueError("left and right need one entry per slot, null for an empty one")
    e = span / 2
    out = top(body, pin1, [[-n / 2, n / 2, -w / 2, w / 2, standoff, h]]) + exposed(ep, standoff, min(e - foot, n / 2 - .05))
    mid = (h + standoff) / 2
    for s, pads in ((-1, left), (1, right)):
        for i, pad in enumerate(pads):
            if pad is None:
                continue
            y = (slots - 1) / 2 * pitch - i * pitch
            y = y if s < 0 else -y                        # right side runs bottom to top
            q = lambda a, b, z0, z1: [min(s * a, s * b), max(s * a, s * b), y - lw / 2, y + lw / 2, z0, z1]
            out.append(("Pin %s" % pad, [q(*r) for r in wing(n, e, t, foot, mid)], AG))
    return out


def quad(body, span, pitch, lead, pins, pin1, standoff=.1):
    (n, w, h), (lw, t, foot) = body, lead
    out, mid = top(body, pin1, [[-n / 2, n / 2, -w / 2, w / 2, standoff, h]]), (h + standoff) / 2
    for side in range(4):                                 # left, bottom, right, top
        s, k = (-1, -1, 1, 1)[side], side % 2             # k: the axis the leads point along
        for i in range(pins):
            c = ((pins - 1) / 2 * pitch - i * pitch) * (1, -1, -1, 1)[side]
            boxes = []
            for a, b, z0, z1 in wing(body[k], span[k] / 2, t, foot, mid):
                along, across = [min(s * a, s * b), max(s * a, s * b)], [c - lw / 2, c + lw / 2]
                boxes.append((across + along if k else along + across) + [z0, z1])
            out.append(("Pin %d" % (side * pins + i + 1), boxes, AG))
    return out


def dfn(body, pitch, lead, left, right, slots, pin1, standoff=.02, ep=None):
    """Terminals flush with the body's sides. The body is cut out round them, so no two faces lie in one place."""
    (n, w, h), (lw, t, length) = body, lead
    if len(left) != slots or len(right) != slots:
        raise ValueError("left and right need one entry per slot, null for an empty one")
    m = n / 2 - length
    boxes, pins = [[-n / 2, n / 2, -w / 2, w / 2, t, h], [-m, m, -w / 2, w / 2, standoff, t + .05]], []
    for s, pads in ((-1, left), (1, right)):
        low = -w / 2
        for y, pad in sorted((((slots - 1) / 2 * pitch - i * pitch) * -s, pad) for i, pad in enumerate(pads) if pad is not None):
            boxes.append([*sorted((s * (m - .05), s * n / 2)), low, y - lw / 2, standoff, t + .05])
            low = y + lw / 2
        boxes.append([*sorted((s * (m - .05), s * n / 2)), low, w / 2, standoff, t + .05])
        for i, pad in enumerate(pads):
            if pad is not None:
                y = ((slots - 1) / 2 * pitch - i * pitch) * -s
                pins.append(("Pin %s" % pad, [[*sorted((s * m, s * n / 2)), y - lw / 2, y + lw / 2, 0, t]], AG))
    return top(body, pin1, boxes) + exposed(ep, standoff, m) + pins


KINDS = {f.__name__: f for f in (gull, flat, cbend, chip, led, melf, axial, round_led, ic, quad, dfn)}

DRAW = """import adsk.core, adsk.fusion
def run(_context=None):
    app=adsk.core.Application.get(); d=app.activeDocument; N,parts,shot=%r
    if d.name!=N or d.objectType!='adsk::fusion::FusionDocument': raise RuntimeError('active is '+d.name)
    ds=adsk.fusion.Design.cast(app.activeProduct); root=ds.rootComponent
    if root.allOccurrences.count or root.bRepBodies.count: raise RuntimeError('editor is not empty')
    T=adsk.fusion.TemporaryBRepManager.get(); V=adsk.core.Vector3D.create; U=adsk.fusion.BooleanTypes.UnionBooleanType
    def box(q):
        if q[0]=='sph': return T.createSphere(adsk.core.Point3D.create(*[v/10 for v in q[1]]),q[2]/10)
        if q[0]=='cyl': return T.createCylinderOrCone(adsk.core.Point3D.create(*[v/10 for v in q[1]]),q[3]/10,adsk.core.Point3D.create(*[v/10 for v in q[2]]),q[3]/10)
        x0,x1,y0,y1,z0,z1=[v/10 for v in q]
        return T.createBox(adsk.core.OrientedBoundingBox3D.create(adsk.core.Point3D.create((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),V(1,0,0),V(0,1,0),x1-x0,y1-y0,z1-z0))
    B=[]
    for n,bs,c in parts:
        m=box(bs[0])
        for q in bs[1:]:
            if not T.booleanOperation(m,box(q),U): raise RuntimeError('union failed')
        B.append((n,m,c))
    o=root.occurrences.addNewComponent(adsk.core.Matrix3D.create()); c=o.component; c.name='Model'
    if ds.designType==adsk.fusion.DesignTypes.ParametricDesignType:
        f=c.features.baseFeatures.add(); f.startEdit(); [c.bRepBodies.add(m,f) for n,m,k in B]; f.finishEdit()
    else: [c.bRepBodies.add(m) for n,m,k in B]
    lib=app.materialLibraries.itemByName('Fusion Appearance Library') or app.materialLibraries.itemByName('Fusion 360 Appearance Library'); src=None
    for nm in ('Paint - Enamel Glossy (White)','Plastic - Glossy (White)','Plastic - Matte (White)'): src=src or lib.appearances.itemByName(nm)
    for i,(n,m,k) in enumerate(B):
        x=c.bRepBodies.item(i); x.name=n; a=ds.appearances.itemByName('Body '+str(k)) or ds.appearances.addByCopy(src,'Body '+str(k))
        for p in a.appearanceProperties:
            if p.objectType.endswith('ColorProperty') and p.name=='Color': p.value=adsk.core.Color.create(*k,255)
        x.appearance=a
    adsk.doEvents()
    for x in o.bRepBodies:
        q=x.boundingBox; print(x.name,x.isSolid,[round(v*10,3) for v in (q.minPoint.x,q.minPoint.y,q.minPoint.z,q.maxPoint.x,q.maxPoint.y,q.maxPoint.z)])
    v=app.activeViewport; v.fit(); v.refresh(); print(v.saveAsImageFile(shot,1000,750))
"""


def main():
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    name, spec = sys.argv[1], json.loads(sys.argv[2])
    kind = spec.pop("kind")
    parts = spec["parts"] if kind == "parts" else KINDS[kind](**spec)
    shot = fusion_scratch_dir().replace("\\", "/") + "/model_%s.png" % name
    print(FusionBridge(timeout=90).connect().execute(DRAW % ((name, [[n, b, list(c)] for n, b, c in parts], shot),))["message"])
    print("picture", shot)


if __name__ == "__main__":
    main()
