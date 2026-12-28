"""Doors and crew lock kit (zone A + every door of the level).
Split door: origin at floor, centre of opening, y = 0 = centre plane of the leaves; both sides are finished.
Hatch: hinge axis at x = -0.5, y = 0; leaf lies on the -Y side of that plane and swings towards -Y.
Lock walls: origin bottom centre of the front plane y = 0, front faces -Y. Room height 3.2 m, bay 2.5 m."""
import sys
import hs
from hs import *
from hs import _me, _axis, _quad
reset(23)
S45 = math.sqrt(.5)

def fillet(pts, r, n=8):
    """hs.fillet with the arc radius restored: Vector.slerp returns unit vectors in Blender 5.2, which throws small bends metres away."""
    P = [Vector(p) for p in pts]; out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a-b), (c-b); lu, lv = u.length, v.length; u.normalize(); v.normalize(); ang = u.angle(v, math.pi)
        if ang > math.pi-.01: out.append(b); continue
        d = min(r/math.tan(ang/2), lu*.49, lv*.49); rr = d*math.tan(ang/2)
        ctr = b+(u+v).normalized()*(rr/math.sin(ang/2)); s, e = (b+u*d-ctr).normalized(), (b+v*d-ctr).normalized()
        out += [ctr+s.slerp(e, i/n)*rr for i in range(n+1)]
    out.append(P[-1]); return out
hs.fillet = fillet                                                       # pipe() looks the name up in its own module
_sweep0 = hs.sweep
def sweep(pts, r, mat="SteelRaw", n=16, radii=None, caps=True):
    """hs.sweep with rows every 0.15 m on straights (vertex AO needs them) and without the end-cap edges flooding the whole tube with wear."""
    if radii is None:
        P = [Vector(p) for p in pts]; o = [P[0]]
        for a, b in zip(P, P[1:]):
            k = int((b-a).length/.15); o += [a.lerp(b, i/(k+1)) for i in range(1, k+1)]+[b]
        pts = o
    q = _sweep0(pts, r, mat, n, radii, caps); q.smooth = 181; return q
hs.sweep = sweep
_ao0 = hs._bake_ao
def _bake_ao(ob, dist):
    """hs bake, then lift single dark vertices that merely sit under a bolt head (they smear over a whole grid cell)."""
    g = _ao0(ob, dist); me = ob.data; e = np.empty(len(me.edges)*2, np.int32); me.edges.foreach_get("vertices", e); e = e.reshape(-1, 2); N = len(g)
    a = np.concatenate([e[:, 0], e[:, 1]]); b = np.concatenate([e[:, 1], e[:, 0]])
    for _ in range(2):
        deg = np.maximum(np.bincount(a, minlength=N), 1); hi = np.bincount(a, weights=(g[b] > g[a]+.22).astype(float), minlength=N)/deg
        top = np.bincount(a, weights=np.where(g[b] > g[a]+.22, g[b], 0), minlength=N)/np.maximum(hi*deg, 1); bad = hi >= .70; g = np.where(bad, top, g).astype(np.float32)
    return g
hs._bake_ao = _bake_ao

# ------------------------------------------------------------------ local helpers
def rr(w, h, r, c=(0, 0), n=8):
    """Rounded rectangle outline, counter-clockwise."""
    o = []
    for (sx, sy, a0) in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        for i in range(n+1):
            a = math.radians(a0+90*i/n); o.append((c[0]+sx*(w/2-r)+r*math.cos(a), c[1]+sy*(h/2-r)+r*math.sin(a)))
    return o

def rring(w, h, r, prof, at=(0, 0, 0), mat="PaintDark", bv=.006, n=8, seg=2, slice=.2):
    """Sweep a (offset outward, y) profile round a rounded rectangle in XZ. Closed profile = ring; open profile = capped plug."""
    closed = prof[0] == prof[-1]; pr = prof[:-1] if closed else prof; bm = bmesh.new(); rings = []
    for d, y in pr: rings.append([bm.verts.new((x, y, z)) for x, z in rr(w+2*d, h+2*d, max(.0005, r+d), n=n)])
    N = len(rings[0])
    for a, b in list(zip(rings, rings[1:]))+([(rings[-1], rings[0])] if closed else []):
        for i in range(N): bm.faces.new((a[i], a[(i+1) % N], b[(i+1) % N], b[i]))
    if not closed: bm.faces.new(rings[0]); bm.faces.new(rings[-1])
    return Part(_me(bm), mat, bv, seg, slice=slice).move(*at)

def loft(secs, mat, caps=True, smooth=60, raw=True, bv=0, seg=2, slice=9):
    """Skin equal-length closed sections."""
    bm = bmesh.new(); rs = [[bm.verts.new(p) for p in s] for s in secs]; N = len(rs[0])
    for a, b in zip(rs, rs[1:]):
        for i in range(N): bm.faces.new((a[i], a[(i+1) % N], b[(i+1) % N], b[i]))
    if caps: bm.faces.new(rs[0]); bm.faces.new(rs[-1])
    return Part(_me(bm), mat, bv, seg, raw=raw, smooth=smooth, slice=slice)

def sup(a, b, z, e=2.6, c=(0, 0), n=40, front=None):
    """Super-ellipse section at height z. front: different half depth for the -Y half."""
    o = []
    for i in range(n):
        t = 2*math.pi*i/n; x, y = math.cos(t), math.sin(t); bb = front if (front and y < 0) else b
        o.append((c[0]+a*math.copysign(abs(x)**(2/e), x), c[1]+bb*math.copysign(abs(y)**(2/e), y), z))
    return o

def torus(R0, r, at=(0, 0, 0), axis='Z', mat="SteelRaw", n=40, k=10):
    q = lathe([(R0+r*math.cos(2*math.pi*i/k), r*math.sin(2*math.pi*i/k)) for i in range(k)]+[(R0+r, 0)], at, axis, mat, 0, n, slice=9); q.raw = True; q.smooth = 181; return q

def tf(parts, M):
    ps = flat(parts)
    for p in ps: p.M = M @ p.M
    return ps
def aim(parts, c, d, up=0):
    """Turn local +Z to direction d, then place at c."""
    return tf(parts, Matrix.Translation(c) @ Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4() @ Matrix.Rotation(math.radians(up), 4, 'Z'))
def mark(sx, sy, sz, at, mat="PlasticBlack", ry=0):
    """Printed or engraved mark: a tiny box that keeps its colour (no edge wear)."""
    q = box(sx, sy, sz, (0, 0, 0), mat, 0, slice=9); q.raw = True; q.smooth = 181; q.rot(0, ry, 0); return q.move(*at)
def exp(name, parts, **k):
    """export with bevel density matched to part size."""
    ps = flat(parts)
    for q in ps:
        if q.mat in ("PlasticBlack", "Rubber", "Fabric", "Glass") and (q.bv <= .0012 or q.raw): q.raw = True; q.smooth = 181
        if q.raw: continue
        c = [v.co for v in q.me.vertices]; d = max(max(v[i] for v in c)-min(v[i] for v in c) for i in range(3))
        if d < .09: q.seg = 1
        elif d < .45: q.seg = min(q.seg, 2)
        if d < .10: q.slice = 9
    return export(name, ps, **k)
def both(parts): ps = flat(parts); return ps+mirror(ps, 'Y')
def back(parts): return rot(dup(parts), z=180)

def qturn(at, r=.012):
    """Quarter-turn fastener facing -Y."""
    return move([cyl(r*1.25, .003, (0, 0, 0), '-Y', "SteelDark", .0008, 16), cyl(r, .006, (0, 0, 0), '-Y', "SteelRaw", .001, 16), box(r*1.5, .002, r*.3, (0, -.0062, 0), "PlasticBlack", 0, rot=(0, R(-20, 20)+45, 0))], *at)
def hinge(at, L=.12, r=.010, mat="SteelDark"):
    ps = [cyl(r, L/3-.002, (0, 0, -L/2+L/3*i+.001), 'Z', mat if i % 2 else "SteelRaw", .0015, 14) for i in range(3)]
    ps += [cyl(r*.55, L+.012, (0, 0, -L/2-.006), 'Z', "SteelRaw", .001, 10)]
    for s in (-1, 1):
        ps += [box(.034, .005, L, (s*.022, r*.55, 0), mat, .001)] + [bolt((s*.027, r*.55-.0025, z), '-Y', .0042) for z in (-L*.3, L*.3)]
    return move(ps, *at)
def toggle(at, turn=0, s=1.0):
    """Over-centre draw latch, facing -Y, pulls along local Z."""
    ps = [box(.034, .004, .060, (0, -.002, -.02), "SteelGalv", .001), box(.022, .012, .058, (0, -.012, -.018), "SteelRaw", .003, rot=(4, 0, 0)), cyl(.005, .036, (-.018, -.010, .008), 'X', "SteelRaw", .001, 10),
          box(.034, .010, .018, (0, -.005, .050), "SteelGalv", .002)] + [sweep([(x, -.012, .006), (x, -.013, .046), (x*.6, -.014, .050)], .0022, "SteelRaw", 6) for x in (-.011, .011)]
    for p in ps: p.M = Matrix.Scale(s, 4) @ p.M
    return move(rot(ps, y=turn), *at)
def grab(a, b, out=(0, -.05, 0), r=.009, mat="SteelRaw", foot=True):
    a, b, o = Vector(a), Vector(b), Vector(out); ps = [sweep(fillet([a, a+o, b+o, b], .022, 6), r, mat, 12)]
    if foot: ps += [aim([cyl(r*2, .005, mat="SteelDark", bv=.001, n=16)], p, o) for p in (a, b)]
    return ps
def gland(at, axis, r=.010, mat="Brass"):
    ps = [cyl(r*1.9, r*1.1, (0, 0, 0), 'Z', mat, .001, 6), cyl(r*1.45, r*1.1, (0, 0, r*1.1), 'Z', mat, .001, 16), cyl(r*1.7, r*1.0, (0, 0, r*1.6), 'Z', mat, .001, 6, r2=r*1.25)]
    A = _axis(axis)
    for p in ps: p.M = A @ p.M
    return move(ps, *at)
def lamp(at, r=.012, mat="EmisRed", hood=False):
    """Panel indicator facing -Y."""
    ps = [lathe([(r*1.02, 0), (r*1.55, 0), (r*1.55, .004), (r*1.25, .009), (r*1.02, .009), (r*1.02, 0)], (0, 0, 0), '-Y', "Stainless", .0008, 20), lathe([(0, 0), (r, 0), (r, .008), (r*.75, .012), (0, .014)], (0, 0, 0), '-Y', mat, 0, 18)]
    return move(ps, *at)
def button(at, r=.012, mat="PlasticBlack"):
    return move([lathe([(r*1.08, 0), (r*1.6, 0), (r*1.6, .004), (r*1.4, .008), (r*1.08, .008), (r*1.08, 0)], (0, 0, 0), '-Y', "SteelRaw", .0008, 20), cyl(r, .013, (0, 0, 0), '-Y', mat, .002, 18)], *at)
def gauge(at, r=.045, ang=30, stem=True, mat="Stainless"):
    """Dial gauge facing -Y; back of the case at at.y."""
    d = r*.55; ps = [lathe([(0, 0), (r*.92, 0), (r*1.0, r*.08), (r*1.0, d*.8), (r*1.08, d*.84), (r*1.08, d), (r*.93, d*1.02), (r*.90, d*.86), (0, d*.86)], (0, 0, 0), '-Y', mat, .001, 32, slice=9), lathe([(0, 0), (r*.90, 0), (r*.90, .001), (r*.80, .0012), (r*.6, .0012), (r*.3, .0012), (0, .0012)], (0, -d*.87, 0), '-Y', "PaintWhite", 0, 28, slice=9)]
    for i in range(11):
        a = math.radians(225-27*i); ps += [mark(r*(.22 if i % 5 == 0 else .14), .0012, r*(.055 if i % 5 == 0 else .032), (r*.72*math.cos(a), -d*.87-.0016, r*.72*math.sin(a)), "PlasticBlack" if i < 8 else "PaintRed", -math.degrees(a))]
    a = math.radians(90+ang); ps += [mark(r*.88, .0014, r*.060, (r*.24*math.cos(a), -d*.87-.004, r*.24*math.sin(a)), "PlasticBlack", -math.degrees(a)), cyl(r*.09, .005, (0, -d*.87, 0), '-Y', "SteelRaw", .0008, 12)]
    if stem: ps += [cyl(r*.18, r*.55, (0, -d*.45, -r*1.45), 'Z', "Brass", .001, 12), cyl(r*.27, r*.22, (0, -d*.45, -r*1.42), 'Z', "Brass", .001, 6)]
    return move(ps, *at)
def beacon(at, r=.045, mat="EmisRed", axis='-Y'):
    """Caged warning lamp: cast base, ribbed lens, wire guard."""
    ps = [lathe([(0, 0), (r*1.75, 0), (r*1.75, r*.25), (r*1.35, r*.45), (r*1.3, r*.75), (0, r*.75)], (0, 0, 0), 'Z', "SteelDark", .002, 28), lathe([(0, r*.7), (r, r*.7), (r*1.02, r*.9), (r*.98, r*1.1), (r*1.0, r*1.3), (r*.95, r*1.5), (r*.96, r*1.7), (r*.72, r*2.15), (0, r*2.3)], (0, 0, 0), 'Z', mat, 0, 24)]
    for i in range(4):
        a = math.pi/2*i+.4; c, s = math.cos(a), math.sin(a); ps += [sweep(fillet([(c*r*1.45, s*r*1.45, r*.35), (c*r*1.38, s*r*1.38, r*1.9), (c*r*.8, s*r*.8, r*2.6), (0, 0, r*2.6)], r*.5, 5), r*.06, "SteelRaw", 6)]
    ps += [torus(r*1.40, r*.055, (0, 0, r*z), 'Z', "SteelRaw", 28, 6) for z in (1.15, 1.75)] + ring(bolt((r*1.55, 0, r*.25), 'Z', r*.10), 4)
    A = _axis(axis)
    for p in flat(ps): p.M = A @ p.M
    return move(ps, *at)
def figure(x, y):
    """Preview only: 1.75 m scale capsule."""
    r = .22; pr = [(0, 0)]+[(r*math.sin(a), r-r*math.cos(a)) for a in np.linspace(.2, math.pi/2, 8)]+[(r*math.cos(a), 1.75-r+r*math.sin(a)) for a in np.linspace(0, math.pi/2-.2, 8)]+[(0, 1.75)]
    ob = build("fig", [lathe(pr, (x, y, 0), 'Z', "PlasticGrey", 0, 32)], ao=False); return ob

# ------------------------------------------------------------------ split door
def door_frame():
    """2.40 x 2.75 x 0.50 portal. Two half shells with a 0.14 slot for the leaves, splayed jambs, header drive housing."""
    ps = []; F = -.205                                                  # main face plane of one half shell
    h = []                                                               # ---- front half shell
    pil = [(.70, -.07), (1.2, -.07), (1.2, F), (.85, F), (.70, -.118)]
    for s in (-1, 1): h += [poly([(s*x, y) for x, y in (pil if s > 0 else pil[::-1])], 2.75, 'Z', (0, 0, 0), "PaintDark", .008, 3)]
    h += [poly([(-.07, 2.20), (-.07, 2.75), (F, 2.75), (F, 2.29), (-.118, 2.20)], 2.0, 'X', (-1.0, 0, 0), "PaintDark", .008, 3)]
    # rub strips on the splay (machined, bolted) and rubber wipers at the slot mouth
    for s in (-1, 1):
        a = math.degrees(math.atan2(.087, .15)); g = [poly(rect(.115, 1.72, (0, 1.10), ch=.028), .008, "Y", (0, -.008, 0), "PaintAccent", .002, 2)]+bolt_line((-.036, -.008, .32), (-.036, -.008, 1.88), 6, '-Y', .0075)+bolt_line((.036, -.008, .32), (.036, -.008, 1.88), 6, '-Y', .0075)
        rot(g, z=-s*a*-1 if s < 0 else -a); h += move(g, s*.775, -.1615, 0)
        h += [box(.016, .022, 2.20, (s*.704, -.079, 1.10), "Rubber", .004)]
    h += [box(1.40, .022, .016, (0, -.079, 2.204), "Rubber", .004)]
    # cast shoes at the foot of each column
    for s in (-1, 1):
        o = [(.865, .0), (1.195, .0), (1.195, .30), (1.13, .36), (.93, .36), (.865, .28)]
        h += [poly([(s*x, z) for x, z in (o if s > 0 else o[::-1])], .042, 'Y', (0, F-.042, 0), "PaintDark", .010, 3)]
        h += bolts([(s*x, F-.042, z) for x in (.915, 1.145) for z in (.06, .25)], '-Y', .014)
        h += [box(.10, .012, .05, (s*1.03, F-.045, .155), "SteelDark", .003)]                 # jacking pocket cover
    # corner knuckles: thick ochre braces carrying header load into the columns
    for s in (-1, 1):
        o = [(1.185, 1.80), (1.185, 2.36), (.86, 2.685), (.60, 2.685), (.60, 2.56), (.74, 2.50), (.985, 2.255), (1.025, 2.16), (1.025, 1.80)]
        h += [poly([(s*x, z) for x, z in (o if s > 0 else o[::-1])], .042, 'Y', (0, F-.042, 0), "PaintAccent", .009, 3)]
        i = [(1.155, 1.86), (1.155, 2.33), (.84, 2.65), (.66, 2.65), (.66, 2.60), (.80, 2.55), (1.02, 2.31), (1.055, 2.22), (1.055, 1.86)]
        h += bolts([(s*x, F-.042, z) for x, z in ((1.105, 1.88), (1.105, 2.04), (1.105, 2.22), (.985, 2.42), (.88, 2.525), (.68, 2.62))], '-Y', .0135)
    # header: drive housing with recessed status bar and name plate
    hd = [(F+.01, 2.315), (-.236, 2.315), (-.25, 2.335), (-.25, 2.655), (-.225, 2.705), (F+.01, 2.705)]
    h += [cut(poly(hd, 1.10, 'X', (-.55, 0, 0), "PaintGrey", .005, 2), box(.53, .06, .078, (0, -.25, 2.400)))]
    h += [box(.52, .004, .068, (0, -.2215, 2.400), "PlasticBlack", 0)]
    for x in (-.275, .275): h += bolts([(x, -.25, z) for z in (2.365, 2.435)], '-Y', .006)
    h += [box(.66, .006, .175, (0, -.253, 2.555), "SteelRaw", .002)]+bolts([(x, -.256, z) for x in (-.318, .318) for z in (2.482, 2.628)], '-Y', .0055)
    h += bolts([(x, -.25, z) for x in (-.50, .50) for z in (2.365, 2.62)], '-Y', .010)
    for s in (-1, 1):                                                                          # ribs behind the brace feet close the header ends
        h += [box(.03, .034, .40, (s*.572, F-.016, 2.51), "PaintDark", .004)]
    ps += both(h)
    # ---- service side: front (-Y) left column = drive access cover + oil gauge; right column = manual release and call button
    f = []; cx = -1.03
    f += [poly(rect(.29, 1.02, ch4=(.03, .03, .03, .09)), .020, 'Y', (cx, F-.030, 1.07), "PaintGrey", .004, 2), box(.27, .012, 1.0, (cx, F-.005, 1.07), "PlasticBlack", 0)]
    for k in range(4): f += [poly(slot(.17, .022, (cx, .70+.045*k)), .008, 'Y', (0, F-.036, 0), "PaintGrey", .003)]
    f += [poly(rect(.21, .36, (cx, 1.21), ch=.03), .009, 'Y', (0, F-.038, 0), "PaintGrey", .004)]
    f += [qturn((cx+x, F-.030, z), .011) for x in (-.115, .115) for z in (.62, 1.07)]+[qturn((cx+.115, F-.030, 1.53), .011), qturn((cx-.035, F-.030, 1.545), .011)]
    f += [gauge((cx-.055, F, 1.695), .045, -35), gauge((cx+.065, F, 1.70), .032, 60)]
    f += [box(.27, .012, .012, (cx, F-.006, 1.617), "SteelDark", .002)]
    cx = 1.03
    f += [box(.225, .036, .34, (cx, F-.018, 1.30), "PlasticGrey", .010, 3), poly(rect(.19, .30, (cx, 1.30), ch=.012), .005, 'Y', (0, F-.041, 0), "PaintDark", .002)]
    f += [box(.125, .008, .094, (cx, F-.044, 1.375), "PlasticBlack", .003), screen(.112, .080, (cx, F-.0485, 1.375), "keypad")]
    f += [lamp((cx-.055, F-.041, 1.285), .010, "EmisAmber"), lamp((cx+.055, F-.041, 1.285), .010, "Lens"), button((cx, F-.041, 1.215), .022, "PaintAccent")]
    f += bolts([(cx+x, F-.036, 1.30+z) for x in (-.102, .102) for z in (-.158, .158)], '-Y', .0045)
    f += pipe([(cx+.03, F-.018, 1.47), (cx+.03, F-.018, 1.79)], .011, "SteelGalv", weld=False)+[gland((cx+.03, F-.018, 1.465), 'Z', .011), gland((cx+.03, F-.018, 1.80), '-Z', .011)]
    f += [box(.050, .022, .016, (cx+.03, F-.011, 1.64), "SteelDark", .003)]
    # manual release: recessed T-handle behind a frame
    f += [poly(rect(.24, .30, (cx, .72), ch=.03), .024, 'Y', (0, F-.024, 0), "PaintGrey", .005, 2, holes=[rect(.17, .20, (cx, .735), ch=.02)]), box(.19, .004, .22, (cx, F-.003, .735), "PlasticBlack", 0)]
    f += [cyl(.012, .030, (cx, F-.002, .735), '-Y', "SteelRaw", .002, 14), sweep([(cx-.055, F-.032, .735), (cx+.055, F-.032, .735)], .011, "PaintRed", 12), cyl(.022, .006, (cx, F-.002, .735), '-Y', "SteelRaw", .002, 18)]
    f += bolts([(cx+x, F-.024, .72+z) for x in (-.104, .104) for z in (-.12, .12)], '-Y', .006)
    f += bolt_line((cx-.10, F, .48), (cx+.10, F, .48), 3, '-Y', .009)
    ps += f
    # ---- far side (+Y): plain removable covers and one call button
    b = []
    for cx in (-1.03, 1.03):
        b += [poly(rect(.29, 1.30, ch4=(.03, .03, .09, .03)), .020, 'Y', (cx, F-.030, 1.12), "PaintGrey", .004, 2), box(.27, .012, 1.28, (cx, F-.005, 1.12), "PlasticBlack", 0)]
        b += [qturn((cx+x, F-.030, z), .011) for x in (-.115, .115) for z in (.53, 1.10)]+[qturn((cx-.115, F-.030, 1.70), .011)]
        for k in range(3): b += [poly(slot(.17, .022, (cx, .64+.045*k)), .008, 'Y', (0, F-.036, 0), "PaintGrey", .003)]
    b += [box(.12, .030, .17, (1.03, F-.045, 1.24), "PlasticGrey", .008, 3), button((1.03, F-.060, 1.21), .020, "PaintAccent"), lamp((1.03, F-.060, 1.275), .009, "EmisAmber")]
    b += [poly(rect(.21, .40, (-1.03, 1.36), ch=.03), .009, 'Y', (0, F-.038, 0), "PaintGrey", .004)]
    ps += rot(b, z=180)
    # threshold, leaf guide rail, top cap
    ps += [poly([(-.25, -.06), (-.25, -.004), (-.235, .004), (-.012, .004), (-.012, -.02), (.012, -.02), (.012, .004), (.235, .004), (.25, -.004), (.25, -.06)], 1.40, 'X', (-.70, 0, 0), "SteelRaw", .0015)]
    for x in np.linspace(-.6, .6, 7):
        for y in (-.20, -.06, .06, .20): ps += [lathe([(0, 0), (.013, 0), (.0115, .0018), (.006, .0018), (.005, .0005), (0, .0005)], (x, y, .0035), 'Z', "SteelDark", 0, 12)]
    for y in (-.155, -.13, -.105, .105, .13, .155): ps += [box(1.30, .008, .004, (0, y, .0045), "SteelRaw", .0015, 1)]          # anti-slip bars
    ps += [box(2.40, .142, .03, (0, 0, 2.733), "PaintDark", .002)]
    c = [((s*.95, 0, 1.375), (.50, .5, 2.75)) for s in (-1, 1)]+[((0, 0, 2.475), (1.40, .5, .55)), ((0, 0, -.03), (1.40, .5, .06))]
    return exp("SM_Door_Frame", ps, col=c, nanite=True)

SEAM = [(-.045, .010), (-.045, .74), (.045, .83), (.045, 1.50), (-.045, 1.59), (-.045, 2.235)]
def _leaf(side):
    """side -1 = left (-X) leaf with the claw, +1 = right leaf with keeper and window slit. 0.12 thick."""
    s = side; E = .745; g = .004; sm = [(x+s*g, z) for x, z in SEAM]
    def ol(e, d=0): return ([(s*e, .010+d)]+sm+[(s*e, 2.235-d)]) if s < 0 else ([(s*e, .010+d)]+[(s*e, 2.235-d)]+sm[::-1])
    ps = []; T = .058; C = .018
    def quad(x0, x1, z0, z1, ch4): return rect(x1-x0, z1-z0, ((x0+x1)/2, (z0+z1)/2), ch4=ch4)
    X0, X1 = (-.665, -.125) if s < 0 else (.125, .665)
    up = quad(X0, X1, 1.665, 2.115, (.04, .04, .09, .04)) if s < 0 else quad(.215, X1, 1.395, 2.115, (.10, .04, .04, .09))
    lo = quad(X0, X1, .385, .70, (.04, .04, .04, .04))
    mx0, mx1 = (-.665, -.245) if s < 0 else (.245, .665)
    mid = quad(mx0, mx1, .80, 1.565, (.04, .10, .10, .04)) if s < 0 else quad(mx0, mx1, .80, 1.33, (.10, .04, .04, .10))
    # perimeter casting with the lock pocket notched out of the leading edge
    px = -.175 if s < 0 else .175; pz0, pz1 = .98, 1.35; o = ol(E); q = []
    for i, p in enumerate(o):
        q.append(p)
        if i+1 < len(o) and {round(p[1], 2), round(o[i+1][1], 2)} == {.83, 1.50}:
            n = [(p[0], pz0), (px+(-s*.05), pz0), (px, pz0+.05), (px, pz1-.05), (px+(-s*.05), pz1), (p[0], pz1)]
            q += n if p[1] < 1 else n[::-1]
    WX, WZ = .365, 1.700; slit = rect(.10, .45, (WX, WZ), ch=.025)
    holes = [up, lo, mid]
    ps += [poly(q, 2*T, 'Y', (0, -T, 0), "PaintGrey", .007, 3, holes=holes)]
    ps += [poly(ol(E-.02, .015), 2*C, 'Y', (0, -C, 0), "PaintDark", .002, holes=[slit] if s > 0 else [])]
    f = []                                                               # ---- one face, mirrored to the other
    # pressed inner panels standing off the core
    def ins(o4, d): (x0, z0), (x1, z1) = (min(p[0] for p in o4), min(p[1] for p in o4)), (max(p[0] for p in o4), max(p[1] for p in o4)); return x0+d, x1-d, z0+d, z1-d
    if s < 0:
        a = ins(up, .028); f += [poly(quad(*a, (.03, .03, .075, .03)), .016, 'Y', (0, -C-.016, 0), "PaintGrey", .005, 3, slice=.05)]
        for k in range(3): f += [poly(slot(.30, .022, ((a[0]+a[1])/2, 1.745+.048*k)), .009, 'Y', (0, -C-.022, 0), "PaintGrey", .0035)]
        f += bolts([(x, -C-.016, z) for x in (a[0]+.03, a[1]-.03) for z in (a[2]+.03, (a[2]+a[3])/2)], '-Y', .0075)
    a = ins(lo, .028); f += [poly(quad(*a, (.03,)*4), .016, 'Y', (0, -C-.016, 0), "PaintGrey", .005, 3, slice=.05)]+bolts([(x, -C-.016, z) for x in (a[0]+.03, a[1]-.03) for z in (a[2]+.03, a[3]-.03)], '-Y', .0075)
    f += [poly(rect(.34, .13, ((a[0]+a[1])/2, (a[2]+a[3])/2), ch=.02), .008, 'Y', (0, -C-.022, 0), "PaintGrey", .003)]
    if s < 0:                                                            # drive rack and lock rod behind an open recess
        f += [poly(quad(-.637, -.50, .83, 1.535, (.02,)*4), .016, 'Y', (0, -C-.016, 0), "PaintGrey", .005, 3)]+bolts([(-.57, -C-.016, z) for z in (.87, 1.18, 1.495)], '-Y', .0075)
        f += [box(.20, .014, .60, (-.385, -C-.006, 1.18), "SteelDark", .003), cyl(.017, .60, (-.40, -C-.020, .885), 'Z', "SteelRaw", .002, 18)]
        for z in (.90, 1.02, 1.34, 1.46): f += [box(.070, .036, .040, (-.40, -C-.018, z), "PaintDark", .005)]+bolts([(-.40+x, -C-.036, z) for x in (-.024, .024)], '-Y', .005)
        f += [poly([(-.44, 1.10), (-.355, 1.10), (-.30, 1.13), (-.235, 1.13), (-.235, 1.215), (-.30, 1.215), (-.355, 1.25), (-.44, 1.25)], .030, 'Y', (0, -C-.036, 0), "PaintAccent", .005, 3), bolt((-.40, -C-.036, 1.175), '-Y', .014)]
    else:                                                                # window: bolted ring, gasket; hand pull and test-port cover beside it
        f += [poly(rect(.20, .60, (WX, WZ), ch=.045), .026, 'Y', (0, -C-.026, 0), "PaintDark", .006, 3, holes=[slit]), poly(rect(.108, .458, (WX, WZ), ch=.027), .008, 'Y', (0, -C-.001, 0), "Rubber", .002, holes=[rect(.086, .436, (WX, WZ), ch=.02)])]
        f += bolts([(WX+x, -C-.026, WZ+z) for x in (-.075, .075) for z in (-.21, -.07, .07, .21)], '-Y', .0075)
        f += [poly(quad(.50, .637, 1.423, 2.087, (.02,)*4), .016, 'Y', (0, -C-.016, 0), "PaintGrey", .005, 3, slice=.05)]+bolts([(.5685, -C-.016, z) for z in (1.46, 1.755, 2.05)], '-Y', .0075)
        f += [poly(rect(.05, .22, (.5685, 1.60), ch=.012), .008, 'Y', (0, -C-.022, 0), "PaintGrey", .003), poly(rect(.05, .22, (.5685, 1.90), ch=.012), .008, 'Y', (0, -C-.022, 0), "PaintGrey", .003)]
        a = ins(mid, .028); f += [poly(quad(*a, (.09, .03, .03, .09)), .016, 'Y', (0, -C-.016, 0), "PaintGrey", .005, 3, slice=.05)]+bolts([(a[1]-.03, -C-.016, z) for z in (a[2]+.03, a[3]-.03)]+[(a[0]+.09, -C-.016, z) for z in (a[2]+.03, a[3]-.03)], '-Y', .0075)
        cc = ((a[0]+a[1])/2+.02, (a[2]+a[3])/2); f += [poly(rect(.17, .26, cc, ch=.03), .014, 'Y', (0, -C-.030, 0), "PaintGrey", .004, 2, holes=[rect(.115, .20, cc, ch=.02)]), box(.12, .002, .21, (cc[0], -C-.017, cc[1]), "PlasticBlack", 0), sweep([(cc[0]-.055, -C-.029, cc[1]), (cc[0]+.055, -C-.029, cc[1])], .010, "SteelRaw", 12)]
    # kick plate and lifting pull
    xk0, xk1 = (-.70, -.075) if s < 0 else (.0, .70); xk0, xk1 = (-.70, -.085) if s < 0 else (-.005, .70)
    f += [poly(quad(xk0, xk1, .035, .325, (.0, .0, .03, .03)), .005, 'Y', (0, -T-.005, 0), "SteelRaw", .0015)]+bolts([(x, -T-.005, z) for x in np.linspace(xk0+.03, xk1-.03, 5) for z in (.065, .295)], '-Y', .006)
    ps += both(f)
    # leading-edge seals
    for y in (-.034, .034):
        ps += [sweep([(x-s*.007, y, z) for x, z in sm], .0095, "Rubber", 8)]
    # lock pocket: claw (left) / keeper (right)
    lk = []
    if s < 0:
        lk += [poly([(-.205, 1.10), (-.02, 1.10), (.038, 1.085), (.038, 1.13), (.018, 1.14), (.018, 1.205), (.038, 1.215), (.038, 1.26), (-.02, 1.245), (-.205, 1.245)], .034, 'Y', (0, -C-.034, 0), "SteelRaw", .005, 3)]
        lk += bolts([(-.15, -C-.034, 1.14), (-.15, -C-.034, 1.205), (-.085, -C-.034, 1.1725)], '-Y', .011)
        lk += [box(.05, .028, .05, (-.135, -C-.014, 1.025), "SteelDark", .004), box(.05, .028, .05, (-.135, -C-.014, 1.305), "SteelDark", .004)]
    else:
        lk += [poly([(.062, 1.03), (.165, 1.03), (.165, 1.30), (.062, 1.30), (.062, 1.225), (.10, 1.215), (.10, 1.13), (.062, 1.12)], .034, 'Y', (0, -C-.034, 0), "SteelDark", .006, 3)]+bolts([(.13, -C-.034, 1.065), (.13, -C-.034, 1.265)], '-Y', .011)
    ps += both(lk)
    if s < 0:
        sg = sign("KEEP_CLEAR", .30, (-.395, -C-.0162-.009, 2.0)); ps += [box(.32, .009, .092, (-.395, -C-.0205, 2.0), "SteelRaw", .002)]+sg
        ps += move(rot(sign("KEEP_CLEAR", .30, (0, 0, 0)), z=180), -.395, C+.0162+.009, 2.0)+[box(.32, .009, .092, (-.395, C+.0205, 2.0), "SteelRaw", .002)]
    else:
        ps += [poly(rect(.104, .454, (WX, WZ), ch=.026), .014, 'Y', (0, -.007, 0), "Glass", .001)]
    nm = "SM_Door_LeafL" if s < 0 else "SM_Door_LeafR"
    return exp(nm, ps, col=[((s*.3725, 0, 1.12), (.745, .12, 2.23))], nanite=s < 0, meta=dict(slide=[s*.72, 0, 0]))

def door_status():
    """0.5 x 0.05 lens strip. Back at y = 0, one slot."""
    ps = [poly([(0, -.025), (-.006, -.025), (-.014, -.015), (-.014, .015), (-.006, .025), (0, .025)], .0485, 'X', (-.25+.05*i+.0007, 0, 0), "EmisWhite", .0015) for i in range(10)]
    ps += [box(.498, .006, .044, (0, -.003, 0), "EmisWhite", 0)]
    return exp("SM_Door_Status", ps, col=None)

# ------------------------------------------------------------------ manual hatch
HDOGS = [(s, z) for s in (-1, 1) for z in (.36, 1.02, 1.68)]                                          # locking bolt heights
DOOR_SIGNS = {"A": "CREW_LOCK", "B": "SPINE", "C": "PUMP", "D": "HALL", "E": "CONTROL", "F": "LAB"}                    # sector letter -> room sign of the atlas
def door_sign(k):
    """Room name plate for the blank header plate of SM_Door_Frame. Origin = origin of the door; covers the -Y side, turn 180 for the other side.
    The plate names the room behind the door as seen by the reader in front of it."""
    y = -.256; ps = [box(.600, .0045, .1500, (0, y-.0017, 2.555), "SteelDark", .0012, 2), box(.592, .003, .1420, (0, y-.0050, 2.555), "PaintWhite", .0008, 1)]
    ps += move(sign(DOOR_SIGNS[k], .578, (0, 0, 0), False), 0, y-.0065, 2.555)+bolts([(sx*.2925, y-.0040, 2.555+sz*.067) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .0032)
    return exp("SM_Sign_Door_"+k, ps, col=None, ao_dist=.05)

def hatch_frame():
    """Watertight frame. Clear 1.00 x 1.95. Sleeve 1.09 x 2.045 goes back to y = +0.25, bolting flange 1.36 x 2.19 behind the leaf plane."""
    ps = []; W, H = 1.0, 1.95
    def n_(d, z0=.0, ch=.10): c = ch+d*.41; x = W/2+d; t = H+d; return [(-x, z0), (-x, t-c), (-x+c, t), (x-c, t), (x, t-c), (x, z0)]
    def portal(d0, d1, y0, y1, mat, bv=.006, seg=3):
        a, b = n_(d0), n_(d1); return poly(a+b[::-1], y1-y0, 'Y', (0, y0, 0), mat, bv, seg)
    ps += [portal(0, .045, .008, .25, "PaintDark", .004), portal(.0, .032, -.004, .02, "SteelRaw", .003), portal(.044, .178, .034, .064, "PaintDark", .006), portal(.150, .182, .018, .05, "PaintDark", .005)]
    ps += [portal(.032, .052, .004, .034, "Rubber", .003, 2)]
    # flange bolts
    for s in (-1, 1): ps += [bolt((s*(W/2+.108), .034, z), '-Y', .012) for z in np.linspace(.12, 1.86, 9) if min(abs(z-q) for q in (.36, 1.02, 1.68)) > .10]
    ps += [bolt((x, .034, H+.108), '-Y', .012) for x in np.linspace(-.34, .34, 5)]
    # stiffening ribs, inside the wall sleeve edge (seen from the far side)
    ps += [portal(.0, .05, .225, .262, "SteelRaw", .003)]
    # keepers on both jambs: open towards -Y so the bolts leave with the leaf
    for s, z in HDOGS:
        x = s*(W/2+.105)
        ps += [box(.085, .085, .030, (x, .0, z+.036), "PaintAccent", .005, 3), box(.085, .085, .030, (x, .0, z-.036), "PaintAccent", .005, 3), box(.085, .022, .10, (x, .030, z), "PaintAccent", .004), box(.030, .070, .10, (x+s*.028, .0, z), "PaintAccent", .005, 3)]
        ps += [box(.10, .012, .17, (x, .030, z), "PaintDark", .004)]+[bolt((x, .024, z+k), '-Y', .009) for k in (-.068, .068)]
    # hinge lugs (two), barrel axis x = -0.5, y = 0
    for z in (.62, 1.44):
        for k in (-.075, .075):
            ps += [poly([(-.655, .034), (-.655, .004), (-.62, -.012), (-.512, -.030), (-.485, -.022), (-.472, .0), (-.485, .022), (-.512, .034)], .042, 'Z', (0, 0, z+k-.021), "PaintDark", .005, 3)]
        ps += [box(.11, .018, .30, (-.600, .028, z), "PaintDark", .005)]+[bolt((-.615, .019, z+k), '-Y', .011) for k in (-.125, 0, .125)]
        ps += [cyl(.0125, .22, (-.5, 0, z-.11), 'Z', "SteelRaw", .002, 16), cyl(.020, .010, (-.5, 0, z+.097), 'Z', "SteelDark", .002, 16)]
    # head: grease manifold and position switch, right shoulder
    ps += [box(.10, .050, .070, (.36, .012, H+.125), "PlasticGrey", .006, 3), lamp((.335, -.013, H+.125), .009, "EmisAmber")]
    ps += pipe([(.41, .012, H+.125), (.56, .012, H+.125), (.625, .012, H+.06), (.625, .012, 1.765)], .008, "SteelGalv", weld=False)+[gland((.41, .012, H+.125), 'X', .008)]
    # threshold: low ramped sill
    ps += [poly([(-.10, -.05), (-.10, -.002), (-.06, .010), (.23, .010), (.262, -.002), (.262, -.05)], W+.002, 'X', (-W/2-.001, 0, 0), "SteelRaw", .002)]
    ps += [box(W-.10, .010, .005, (0, y, .011), "SteelRaw", .0018, 1) for y in (.03, .06, .09, .12, .15, .18)]
    c = [((s*.60, .13, 1.05), (.20, .27, 2.1)) for s in (-1, 1)]+[((0, .13, 2.05), (1.40, .27, .20)), ((0, .08, -.025), (1.0, .36, .05))]
    return exp("SM_Hatch_Frame", ps, col=c, meta=dict(leaf_offset=[-.5, 0, 0]))

def hatch_leaf():
    """Swing leaf; local origin = hinge axis at the floor. Occupies x -0.02..1.03, y -0.075..0. Opens towards -Y (up to 105 deg)."""
    ps = []; X0, X1, Z0, Z1 = -.018, 1.030, .022, 1.980; cx, cz = (X0+X1)/2, (Z0+Z1)/2; w, h = X1-X0, Z1-Z0; ax = .5       # ax = opening centre
    def ol(d, ch): return rect(w-2*d, h-2*d, (cx, cz), ch4=(.03, .03, ch, ch))
    hz = (.62, 1.44)
    skin = poly(ol(0, .115), .022, 'Y', (0, -.022, 0), "PaintGrey", .004, 2); rim = poly(ol(0, .115), .050, 'Y', (0, -.068, 0), "PaintGrey", .007, 3, holes=[rect(w-.13, h-.13, (cx, cz), ch=.09)])
    nt = lambda: [box(.12, .3, .245, (-.018, 0, z), bv=0) for z in hz]                      # notches for the hinge barrels
    ps += [cut(skin, nt()), cut(rim, nt())]
    # hinge straps
    for z in hz:
        ps += [cyl(.030, .098, (0, 0, z-.049), 'Z', "SteelDark", .003, 22), poly([(.0, -.028), (.05, -.082), (.40, -.082), (.42, -.068), (.05, -.068), (.05, -.022), (.03, .0), (.0, .0)], .088, 'Z', (0, 0, z-.044), "PaintDark", .004, 2)]
        ps += [bolt((x, -.082, z+k), '-Y', .011) for x in (.09, .17, .25, .33) for k in (-.024, .024)]
    # stiffeners: two horizontals, pressed dished fields between
    fields = [(.115, .54), (.70, 1.34), (1.52, 1.90)]
    for z in (.62, 1.44): ps += [poly(rect(w-.10, .13, (cx, z), ch=.0), .036, 'Y', (0, -.056, 0), "PaintGrey", .006, 3)]
    for i, (a, b) in enumerate(fields):
        o = rect(w-.20, b-a-.03, (cx, (a+b)/2), ch=.05); ps += [poly(o, .012, 'Y', (0, -.034, 0), "PaintGrey", .005, 3, slice=.06)]
    for x in (.20, .30, .74, .84): ps += [poly(rect(.030, .30, (x, .335), ch=.012), .010, 'Y', (0, -.042, 0), "PaintGrey", .004)]
    # locking gear: hub, crank plate, six rods to guided bolts
    H0 = (ax, 1.02)
    ps += [cyl(.135, .034, (ax, -.028, H0[1]), '-Y', "PaintDark", .006, 40, seg=3), cyl(.105, .012, (ax, -.060, H0[1]), '-Y', "SteelRaw", .003, 40), cyl(.040, .040, (ax, -.060, H0[1]), '-Y', "SteelDark", .004, 24)]
    ps += ring(bolt((ax+.120, -.062, H0[1]), '-Y', .0085), 10, 'Y', (ax, 0, H0[1]), 18)
    for s, z in HDOGS:
        e = Vector((ax+s*.425, -.082, z)); d = Vector((s, 0, (z-H0[1])*.9)).normalized(); c = Vector((ax, -.078, H0[1]))+Vector((d.x, 0, d.z))*.078
        ps += [sweep([c, e], .0105, "SteelRaw", 12)]
        for q, r in ((c, .019), (e, .020)): ps += [cyl(r, .030, q+Vector((0, .016, 0)), '-Y', "SteelDark", .003, 18), bolt(q-Vector((0, .014, 0)), '-Y', .0085)]
        ps += [box(.115, .038, .074, (ax+s*.445, -.086+.012, z), "PaintDark", .006, 3), box(.150, .026, .034, (ax+s*.480, -.062+.012, z), "SteelRaw", .004, 3)]
        ps += [box(.055, .044, .088, (ax+s*.470, -.066, z), "PaintDark", .006, 3)]+[bolt((ax+s*.470, -.088, z+k), '-Y', .0075) for k in (-.032, .032)]
    ps += handwheel(.17, (ax, -.150, H0[1]), '-Y', "PaintAccent", 5)
    ps += [cyl(.022, .10, (ax, -.060, H0[1]), '-Y', "SteelRaw", .002, 18)]
    # direction plate, sight glass, label
    ps += [box(.25, .004, .068, (ax+.02, -.0355, .335), "SteelRaw", .001)]+move(sign("KEEP_CLEAR", .235, (0, 0, 0), False), ax+.02, -.0375+.0025, .335)
    ps += [lathe([(.046, 0), (.082, 0), (.082, .010), (.066, .026), (.046, .026), (.046, 0)], (ax, -.022, 1.71), '-Y', "SteelDark", .002, 32), lathe([(0, 0), (.047, 0), (.044, .014), (0, .020)], (ax, -.022, 1.71), '-Y', "Lens", 0, 28)]+ring(bolt((ax+.072, -.040, 1.71), '-Y', .006), 6, 'Y', (ax, 0, 1.71), 30)
    # far side: ribs, gasket channel, small wheel for exit
    b = [box(w-.16, .030, .050, (cx, .015, z), "PaintGrey", .005) for z in (.36, .74, 1.36, 1.68)]
    b += [box(.045, .031, h-.16, (x, .0155, cz), "PaintGrey", .005) for x in (.17, .83)]
    b += [poly(rect(.955, h-.085, (ax, cz), ch=.085), .034, 'Y', (0, 0, 0), "PaintGrey", .006, 3, holes=[rect(.865, h-.175, (ax, cz), ch=.065)])]
    b += [bolt((x, .030, z), 'Y', .009) for x in (.17, .83) for z in (.36, .74, 1.36, 1.68)]
    ps += [p for p in b]+[box(w-.10, .008, h-.12, (cx, .003, cz), "PaintDark", .002)]
    ps += [cyl(.10, .022, (ax, .004, H0[1]), 'Y', "PaintDark", .004, 32), cyl(.05, .03, (ax, .02, H0[1]), 'Y', "SteelDark", .003, 24)]+handwheel(.12, (ax, .075, H0[1]), 'Y', "PaintAccent", 5)
    return exp("SM_Hatch_Leaf", ps, col=[((.505, -.035, 1.0), (1.05, .07, 1.96))], meta=dict(hinge="Z axis at origin, opens towards -Y (negative rotation about Blender Z), 0..105 deg"))

# ------------------------------------------------------------------ outer hatch
def outer_hatch():
    """End wall 6.0 x 3.2 m of the crew lock with the pressure door closed. Door 1.90 x 2.30, corners r 0.42, centre z = 1.32."""
    ps = []; DW, DH, DR, CZ = 1.90, 2.30, .42, 1.32; HZ = 1.10                                             # HZ = locking hub height
    ps += [box(6.0, .05, 3.2, (0, .20, 1.6), "PaintDark", .002)]
    # ---- cast door ring, cut flush with the floor
    ringp = [(.012, .18), (.012, -.05), (.045, -.085), (.185, -.085), (.215, -.125), (.315, -.125), (.385, -.06), (.385, .18), (.012, .18)]
    fr = cut(rring(DW, DH, DR, ringp, (0, 0, CZ), "PaintDark", .010, 10, 3), box(4, 1, 1, (0, 0, -.5)))
    ps += [fr, rring(DW, DH, DR, [(.004, .02), (.004, -.040), (.020, -.052), (.034, -.052), (.034, .02), (.004, .02)], (0, 0, CZ), "Rubber", .003, 10)]
    # ring bolts on the raised outer land
    def path(d, k):                                                                             # k evenly spaced points round the ring at offset d -> (x, z, normal angle)
        o = rr(DW+2*d, DH+2*d, DR+d, (0, CZ), 24); L = [0]
        for a, b in zip(o, o[1:]+o[:1]): L.append(L[-1]+math.dist(a, b))
        out = []
        for i in range(k):
            t = L[-1]*(i+.5)/k; j = max(q for q in range(len(o)) if L[q] <= t); a, b = o[j], o[(j+1) % len(o)]; f = (t-L[j])/(L[j+1]-L[j]); out.append((a[0]+(b[0]-a[0])*f, a[1]+(b[1]-a[1])*f))
        return out
    ps += [bolt((x, -.125, z), '-Y', .016) for x, z in path(.265, 44) if z > .06 and not (x < -1.0 and (abs(z-1.17) < .13))]
    # ---- door leaf: machined land, stepped dished body
    ps += [rring(DW, DH, DR, [(0, .10), (0, -.045), (-.006, -.052), (-.075, -.052), (-.075, .10), (0, .10)], (0, 0, CZ), "SteelRaw", .004, 10)]
    ps += [rring(DW, DH, DR, [(-.070, .10), (-.070, -.030), (-.20, -.030), (-.245, -.085), (-.30, -.100)], (0, 0, CZ), "PaintGrey", .010, 10, 3, slice=.10)]
    ps += [rring(DW, DH, DR, [(-.075, -.02), (-.075, -.060), (-.095, -.068), (-.185, -.068), (-.205, -.060), (-.205, -.02), (-.075, -.02)], (0, 0, CZ), "PaintGrey", .006, 10, 3)]
    # locking band that couples all bolts
    ps += [rring(DW, DH, DR, [(-.262, -.05), (-.262, -.118), (-.268, -.124), (-.296, -.124), (-.302, -.118), (-.302, -.05), (-.262, -.05)], (0, 0, CZ), "SteelRaw", .002, 10)]
    # ---- radial bolts: guide block on the door, chromed shaft, socket on the ring
    def unit():
        u = [box(.150, .060, .110, (0, -.088, -.140), "PaintDark", .008, 3), box(.100, .020, .070, (0, -.124, -.140), "PaintDark", .005, 3)]
        u += bolts([(x, -.118, z) for x in (-.058, .058) for z in (-.178, -.102)], '-Y', .010)
        u += [cyl(.030, .30, (0, -.098, -.235), 'Z', "SteelRaw", .003, 24), tube(.040, .029, .018, (0, -.098, -.085), 'Z', "SteelDark", .003, 24), tube(.040, .029, .016, (0, -.098, -.211), 'Z', "SteelDark", .003, 24)]
        u += [box(.060, .050, .060, (0, -.108, -.282), "SteelDark", .006, 3), cyl(.014, .062, (0, -.075, -.282), '-Y', "SteelRaw", .002, 14), bolt((0, -.135, -.282), '-Y', .010)]
        u += [poly([(-.085, .040), (.085, .040), (.085, .125), (.055, .165), (-.055, .165), (-.085, .125)], .090, 'Y', (0, -.160, 0), "PaintDark", .010, 3), tube(.046, .029, .020, (0, -.098, .024), 'Z', "SteelRaw", .003, 28)]
        u += bolts([(x, -.160, .105) for x in (-.058, .058)], '-Y', .012)+[box(.050, .010, .030, (0, -.162, .105), "PaintAccent", .003)]
        return u
    pos = [(s*DW/2, z, s*90) for s in (-1, 1) for z in (.78, 1.32, 1.86)]+[(x, CZ+DH/2, 0) for x in (-.34, .34)]+[(x, CZ-DH/2, 180) for x in (-.34, .34)]
    cc = (DW/2-DR+DR*S45, DH/2-DR+DR*S45); pos += [(sx*cc[0], CZ+sz*cc[1], sx*(45 if sz > 0 else 135)) for sx in (-1, 1) for sz in (-1, 1)]
    for x, z, a in pos:
        u = unit()
        ps += move(rot(u, y=a), x, 0, z)
    # ---- central bearing with rotary lock actuator, push rods to the band
    ps += [lathe([(0, 0), (.285, 0), (.285, .025), (.255, .050), (.235, .055), (.235, .085), (0, .085)], (0, -.095, HZ), '-Y', "PaintDark", .006, 48, 3)]+ring(bolt((.262, -.140, HZ), '-Y', .012), 16, 'Y', (0, 0, HZ))
    for a in (0, 32, -32, -90):
        c, d = math.cos(math.radians(a)), math.sin(math.radians(a)); L = .665/c if abs(a) < 60 else HZ-(CZ-DH/2)-.282; e = Vector((c*L, -.135, HZ+d*L)); q = Vector((c*.20, -.135, HZ+d*.20))
        ps += [sweep([q, e], .017, "SteelRaw", 16)]+aim([cyl(.028, .050, mat="SteelDark", bv=.004, n=20), cyl(.024, .030, (0, 0, .05), 'Z', "SteelDark", .003, 6)], q.lerp(e, .22), e-q)+aim([cyl(.028, .050, mat="SteelDark", bv=.004, n=20)], q.lerp(e, .80), e-q)
        ps += move(rot([box(.075, .060, .080, (0, -.128, .268), "SteelDark", .008, 3), bolt((0, -.158, .272), '-Y', .013)], y=90-a), 0, 0, HZ)
        ps += [cyl(.034, .044, e+Vector((0, .020, 0)), '-Y', "SteelDark", .004, 24), bolt(e-Vector((0, .024, 0)), '-Y', .013)]
    # ---- yoke: fabricated wishbone that carries the door on the hinge column
    Y0 = -.285; yo = [(-1.610, .34), (-1.40, .34), (-1.28, .375), (-.16, .845), (.12, .865), (.235, 1.0), (.235, 1.20), (.12, 1.335), (-.16, 1.355), (-1.28, 1.955), (-1.40, 2.00), (-1.610, 2.00)]
    yh = [(-1.41, .60), (-1.30, .585), (-.47, .935), (-.385, 1.10), (-.47, 1.275), (-1.30, 1.72), (-1.41, 1.72)]
    ps += [poly(yo, .070, 'Y', (0, Y0, 0), "PaintAccent", .010, 3, holes=[yh], slice=.10)]
    ps += [poly([(-1.30, .425), (-.30, .845), (-.30, .885), (-.36, .895), (-1.30, .50)], .018, 'Y', (0, Y0-.018, 0), "PaintAccent", .005, 3), poly([(-1.30, 1.90), (-1.30, 1.81), (-.36, 1.305), (-.30, 1.315), (-.30, 1.355)][::-1], .018, 'Y', (0, Y0-.018, 0), "PaintAccent", .005, 3)]
    for i in range(5): t = i/4; ps += [bolt((-1.25+.86*t, Y0-.018, .485+.360*t), '-Y', .013), bolt((-1.25+.86*t, Y0-.018, 1.830-.465*t), '-Y', .013)]
    ps += [box(.205, .10, .20, (-1.51, Y0+.035, z), "PaintAccent", .012, 3) for z in (.44, 1.90)]
    ps += [lathe([(0, 0), (.200, 0), (.200, .030), (.178, .046), (.140, .046), (.132, .062), (.075, .062), (.068, .052), (0, .052)], (0, Y0, HZ), '-Y', "PaintDark", .005, 44, 3)]+ring(bolt((.170, Y0-.044, HZ), '-Y', .012), 12, 'Y', (0, 0, HZ))
    ps += [cyl(.046, .020, (0, Y0-.050, HZ), '-Y', "SteelRaw", .003, 6)]
    ps += [tube(.215, .10, .055, (0, Y0+.125, HZ), '-Y', "SteelRaw", .004, 44)]
    # hinge column
    AX, AY = -1.51, -.250
    ps += [cyl(.048, 2.02, (AX, AY, .16), 'Z', "SteelRaw", .004, 28)]
    ps += [tube(.078, .049, 1.40, (AX, AY, .47), 'Z', "PaintAccent", .004, 32)]+[tube(.088, .070, .035, (AX, AY, z), 'Z', "SteelDark", .004, 32) for z in (.62, 1.15, 1.70)]
    for z in (.245, 2.105):
        blk = [(-.115, .05), (.115, .05), (.115, -.27), (.095, -.32), (.055, -.350), (-.055, -.350), (-.095, -.32), (-.115, -.27)]
        ps += [poly(blk, .120, 'Z', (AX, 0, z-.060), "PaintDark", .012, 3), box(.33, .040, .27, (AX, .035, z), "PaintDark", .008, 3)]
        ps += [poly([(k*.115, .02), (k*.155, .02), (k*.115, -.16)] if k > 0 else [(k*.115, .02), (k*.115, -.16), (k*.155, .02)], .022, 'Z', (AX, 0, z-.011), "PaintDark", .004) for k in (-1, 1)]
        ps += [tube(.075, .047, .014, (AX, AY, z+k), 'Z', "SteelRaw", .003, 28) for k in (-.074, .060)]+bolts([(AX+x, .015, z+k) for x in (-.138, .138) for k in (-.10, .10)], '-Y', .016)
        ps += bolts([(AX+x, -.350, z+k) for x in (-.032, .032) for k in (-.034, .034)], '-Y', .010)
    # ---- hydraulic rams from the wall to crank lugs on the yoke
    for z in (1.555, .775):
        for k in (-.030, .030): ps += [poly([(-1.60, Y0+.068), (-1.79, Y0+.045), (-1.80, Y0-.01), (-1.76, Y0-.03), (-1.60, Y0+.0)], .022, 'Z', (0, 0, z+k-.011), "PaintAccent", .005, 3)]
        p0, p1 = Vector((-1.765, Y0+.012, z)), Vector((-2.660, -.150, z)); d = p1-p0; L = d.length
        r = [cyl(.026, .30, (0, 0, .03), 'Z', "Stainless", .002, 24), cyl(.036, .05, (0, 0, -.035), 'Z', "SteelDark", .006, 24, seg=3), lathe([(.027, 0), (.058, 0), (.064, .008), (.064, .055), (.056, .062), (.027, .062), (.027, 0)], (0, 0, .27), 'Z', "SteelDark", .003, 32)]
        r += [cyl(.052, .46, (0, 0, .33), 'Z', "PaintDark", .003, 32), cyl(.063, .055, (0, 0, .78), 'Z', "SteelDark", .005, 32), cyl(.034, L-.83, (0, 0, .83), 'Z', "SteelDark", .006, 24)]
        r += [sweep([(.066*math.cos(a), .066*math.sin(a), .285), (.066*math.cos(a), .066*math.sin(a), .825)], .006, "SteelRaw", 8) for a in (.785, 2.356, 3.927, 5.498)]+[bolt((.066*math.cos(a), .066*math.sin(a), .832), 'Z', .009) for a in (.785, 2.356, 3.927, 5.498)]
        ps += aim(r, p0, d)+[cyl(.018, .11, p0+Vector((0, 0, -.055)), 'Z', "SteelRaw", .002, 18), cyl(.020, .14, p1+Vector((0, 0, -.07)), 'Z', "SteelRaw", .002, 18)]
        ps += [box(.045, .16, .030, (p1.x, -.105, z+k), "PaintDark", .008, 3) for k in (-.052, .052)]+[box(.17, .030, .25, (p1.x, -.018, z), "PaintDark", .006, 3)]+bolts([(p1.x+x, -.033, z+k) for x in (-.055, .055) for k in (-.092, .092)], '-Y', .013)
        for f, tx in ((.31, -2.20 if z > 1 else -2.29), (.80, -2.62 if z > 1 else -2.51)):       # ports, short hoses, clamped hard lines down to the manifold
            q = p0+d*(f/L)+Vector((0, 0, -.062)); T = Vector((tx, -.048, z-.27)); m = q.lerp(T, .5)
            ps += [cyl(.013, .026, q+Vector((0, 0, -.022)), 'Z', "Brass", .001, 6), cyl(.013, .030, T+Vector((0, 0, -.012)), 'Z', "Brass", .001, 6)]
            ps += [hose([q+Vector((0, 0, -.015)), q+Vector((0, -.008, -.070)), m+Vector((0, -.045, -.035)), T+Vector((0, -.012, .062)), T], .0125, "Rubber", .014, .07, n=8)]
            ps += pipe([T, (tx, -.048, .40)], .0085, "SteelRaw", weld=False)+[box(.05, .020, .022, (tx, -.036, k), "SteelDark", .003) for k in ((.62, .98, 1.18) if z > 1 else (.46,))]
    # ---- porthole, frosted, bolted clamp ring
    ph = 1.795
    ps += [lathe([(.160, 0), (.262, 0), (.262, .018), (.235, .040), (.185, .050), (.170, .046), (.160, .020), (.160, 0)], (0, -.085, ph), '-Y', "SteelDark", .004, 48, 3)]+ring(bolt((.212, -.131, ph), '-Y', .013), 12, 'Y', (0, 0, ph), 15)
    ps += [lathe([(0, 0), (.163, 0), (.163, .010), (.120, .021), (.060, .027), (0, .029)], (0, -.088, ph), '-Y', "Lens", 0, 44), lathe([(.150, 0), (.166, 0), (.166, .018), (.150, .014), (.150, 0)], (0, -.095, ph), '-Y', "Rubber", .002, 44)]
    ps += [torus(.198, .0085, (0, -.180, ph), 'Y', "PaintAccent", 44, 10)]+[sweep([(x*.8, -.176, ph-math.sqrt(.198**2-x*x*.64)), (x*.8, -.186, ph), (x*.8, -.176, ph+math.sqrt(.198**2-x*x*.64))], .0065, "PaintAccent", 8) for x in (-.09, .09)]
    ps += [sweep([(.198*math.cos(a), -.180, ph+.198*math.sin(a)), (.245*math.cos(a), -.105, ph+.245*math.sin(a))], .0075, "PaintAccent", 8) for a in (.6, 2.54, 3.74, 5.68)]
    # pressed pads and label on the calm lower half of the door
    ps += [poly(rect(.36, .20, (.34, .60), ch=.035), .014, 'Y', (0, -.110, 0), "PaintGrey", .005, 3, slice=.05), box(.316, .004, .088, (.34, -.111, .612), "SteelRaw", .001)]+move(sign("PRESSURE", .30, (0, 0, 0), False), .34, -.1105, .612)
    ps += [poly(rect(.36, .20, (-.34, .60), ch=.035), .014, 'Y', (0, -.110, 0), "PaintGrey", .005, 3, slice=.05)]+bolts([(-.34+x, -.110, .60+z) for x in (-.145, .145) for z in (-.065, .065)], '-Y', .010)
    # lifting lugs at the head of the door
    for x in (-.17, .17): ps += [poly([(x-.05, 2.10), (x+.05, 2.10), (x+.028, 2.175), (x-.028, 2.175)], .030, 'Y', (0, -.128, 0), "PaintDark", .006, 3)]
    # ---- flanks: carcass posts, plinth, header
    ps += [poly([(.18, 0), (-.10, 0), (-.10, .14), (-.045, .20), (-.045, .30), (.18, .30)][::-1], 1.68, 'X', (s*2.16-.84, 0, 0), "PaintDark", .008, 3) for s in (-1, 1)]
    for s in (-1, 1): ps += bolt_line((s*2.16-.70, -.10, .07), (s*2.16+.70, -.10, .07), 6, '-Y', .011)
    ps += [poly([(.18, 2.93), (-.03, 2.93), (-.10, 2.985), (-.10, 3.2), (.18, 3.2)][::-1], 6.0, 'X', (-3.0, 0, 0), "PaintDark", .008, 3)]+bolt_line((-2.85, -.10, 3.09), (2.85, -.10, 3.09), 20, '-Y', .011)
    for s in (-1, 1): ps += [box(.14, .26, 2.70, (s*2.93, .05, 1.62), "PaintDark", .012, 3), box(.055, .03, 2.40, (s*2.93, -.085, 1.62), "SteelDark", .005)]+bolt_line((s*2.93, -.10, .55), (s*2.93, -.10, 2.70), 7, '-Y', .012)
    # corner gussets above the ring with caged warning lamps
    for s in (-1, 1):
        o = [(.93, 2.925), (1.40, 2.42), (1.40, 2.925)]; ps += [poly([(s*x, z) for x, z in (o if s > 0 else o[::-1])], .16, 'Y', (0, -.02, 0), "PaintDark", .008, 3)]
        ps += [box(.19, .03, .19, (s*1.285, -.035, 2.785), "PaintDark", .008, 3)]+bolts([(s*1.285+x, -.050, 2.785+z) for x in (-.075, .075) for z in (-.075, .075)], '-Y', .008)+beacon((s*1.285, -.050, 2.785), .038, "EmisRed" if s < 0 else "EmisAmber")
        ps += pipe([(s*1.285, -.018, 2.86), (s*1.285, -.018, 2.95)], .011, "SteelGalv", weld=False)
    # left flank covers behind the rams
    ps += [poly(rect(1.40, .78, (0, 0), ch4=(.0, .0, .0, .10)), .030, 'Y', (-2.135, -.012, 2.515), "PaintGrey", .006, 3, slice=.08)]+bolts([(-2.135+x, -.012, 2.515+z) for x in (-.65, .0, .65) for z in (-.34, .34) if not (x < -.1 and z > 0)], '-Y', .010)
    ps += [poly(rect(1.10, .36, (-2.135, 2.50), ch=.05), .010, 'Y', (0, -.021, 0), "PaintGrey", .0045, 3, slice=.08), box(.76, .006, .195, (-2.135, -.0235, 2.50), "SteelRaw", .0015)]+move(sign("CREW_LOCK", .74, (0, 0, 0), False), -2.135, -.0245, 2.50)
    ps += [poly(rect(1.40, 1.16, (0, 0)), .025, 'Y', (-2.135, .010, 1.49), "PaintGrey", .005, 2, slice=.10), poly(rect(1.40, .46, (0, 0)), .025, 'Y', (-2.135, .010, .625), "PaintGrey", .005, 2, slice=.10)]
    ps += [box(1.40, .03, .10, (-2.135, .04, z), "PlasticBlack", 0) for z in (.885, 2.095)]
    # hydraulic manifold block on the plinth
    ps += [box(.62, .12, .13, (-2.42, -.075, .345), "SteelRaw", .008, 3), box(.10, .085, .09, (-2.80, -.06, .385), "PaintDark", .006, 3)]+bolts([(-2.42+x, -.135, .345) for x in (-.27, .27)], '-Y', .013)
    for x in (-2.62, -2.51, -2.29, -2.20): ps += [cyl(.017, .035, (x, -.075, .405), 'Z', "Brass", .002, 6)]
    for x in (-2.52, -2.42, -2.32): ps += [cyl(.021, .035, (x, -.13, .345), '-Y', "SteelDark", .003, 20), cyl(.010, .018, (x, -.165, .345), '-Y', "Brass", .002, 6)]
    # ---- right flank: lower cover, instrument recess, upper cover
    ps += [poly(rect(1.40, .56, (2.135, .625)), .030, 'Y', (0, -.012, 0), "PaintGrey", .006, 3, slice=.08)]+bolts([(2.135+x, -.012, .625+z) for x in (-.65, 0, .65) for z in (-.23, .23)], '-Y', .010)
    for k in range(4): ps += [poly(slot(.62, .034, (2.42, .50+.075*k)), .012, 'Y', (0, -.022, 0), "PaintGrey", .005, 3)]
    ps += [poly(rect(1.40, .78, (2.135, 2.515), ch4=(.0, .0, .10, .0)), .030, 'Y', (0, -.012, 0), "PaintGrey", .006, 3, slice=.08)]+bolts([(2.135+x, -.012, 2.515+z) for x in (-.65, .0, .65) for z in (-.34, .34) if not (x > .1 and z > 0)], '-Y', .010)
    ps += [poly(rect(.62, .36, (1.86, 2.50), ch=.05), .010, 'Y', (0, -.021, 0), "PaintGrey", .0045, 3, slice=.08), box(.515, .006, .134, (1.86, -.0235, 2.50), "SteelRaw", .0015)]+move(sign("NO_ENTRY", .50, (0, 0, 0), False), 1.86, -.0245, 2.50)
    ps += louver(.46, .30, 8, (2.50, -.010, 2.50), "PaintDark", .026)
    # recess box and instruments
    rx, rz, rw, rh = 2.135, 1.515, 1.40, 1.12
    ps += [poly(rect(rw, rh, (rx, rz)), .030, 'Y', (0, -.012, 0), "PaintGrey", .006, 3, holes=[rect(1.16, .90, (rx, rz), ch=.08)]), poly(rect(1.22, .96, (rx, rz), ch=.085), .035, 'Y', (0, -.040, 0), "PaintDark", .006, 3, holes=[rect(1.14, .88, (rx, rz), ch=.075)])]
    ps += bolts([(rx+x, -.040, rz+z) for x in (-.59, .59) for z in (-.30, 0, .30)]+[(rx+x, -.040, rz+z) for x in (-.40, 0, .40) for z in (-.46, .46)], '-Y', .008)
    ps += [box(1.30, .010, 1.04, (rx, .130, rz), "PaintDark", .002), box(1.16, .10, .012, (rx, .07, rz+.45), "PaintDark", .002), box(1.16, .10, .012, (rx, .07, rz-.45), "PaintDark", .002)]
    ps += [poly(rect(.74, .62, (1.985, 1.60), ch=.04), .012, 'Y', (0, .058, 0), "PaintGrey", .004, 2, slice=.06)]+[cyl(.012, .07, (1.985+x, .06, 1.60+z), 'Y', "SteelDark", .001, 12) for x in (-.33, .33) for z in (-.27, .27)]+bolts([(1.985+x, .058, 1.60+z) for x in (-.33, .33) for z in (-.27, .27)], '-Y', .009)
    g = [(1.835, 1.665, .125, 28), (2.095, 1.745, .070, -50), (2.255, 1.745, .070, 75), (2.095, 1.560, .070, 110), (2.255, 1.560, .070, -10)]
    for x, z, r, a in g: ps += gauge((x, .058, z), r, a, stem=z != 1.745)
    ps += [box(.20, .004, .030, (1.835, .056, 1.848), "SteelRaw", .001)]+[box(.10, .004, .022, (x, .056, z), "SteelRaw", .001) for x in (2.095, 2.255) for z in (1.645,)]
    for i, m in enumerate(("EmisRed", "Lens", "EmisAmber", "Lens")): ps += lamp((2.075+.066*i, .058, 1.868), .012, m)
    # impulse tubing from the gauges to a tapped header in the recess
    ps += pipe([(1.62, .010, 1.155), (2.62, .010, 1.155)], .024, "Stainless", weld=False)+[cyl(.030, .022, (2.60, .010, 1.155), 'X', "SteelDark", .004, 20)]+[cyl(.032, .03, (x, .010, 1.155), 'X', "SteelDark", .003, 20) for x in (1.70, 2.15, 2.52)]
    for x, y, z in ((1.835, .027, 1.492), (2.095, .041, 1.464), (2.255, .041, 1.464)):
        ps += pipe([(x, y, z), (x, y, z-.03), (x, .010, z-.075), (x, .010, 1.18)], .0065, "Copper", weld=False)+[cyl(.012, .022, (x, .010, 1.172), 'Z', "Brass", .001, 6), cyl(.011, .034, (x, .010, 1.245), 'Z', "Brass", .001, 6), box(.007, .010, .040, (x, -.012, 1.262), "SteelRaw", .002)]
    # control lever box at the right of the recess
    ps += [box(.24, .11, .56, (2.535, .075, 1.60), "PaintGreen", .008, 3), poly(rect(.20, .52, (2.535, 1.60), ch=.02), .008, 'Y', (0, .013, 0), "PaintGreen", .003, 2)]+[poly(rect(.055, .24, (2.535, 1.69), ch=.02), .004, 'Y', (0, .010, 0), "PlasticBlack", .001)]
    ps += [sweep([(2.535, .02, 1.63), (2.535, -.095, 1.72)], .010, "SteelRaw", 12), lathe([(0, 0), (.014, 0), (.021, .012), (.021, .045), (.012, .058), (0, .060)], (0, 0, 0), 'Z', "PaintRed", .002, 20)]; aim([ps[-1]], (2.535, -.092, 1.718), (0, -.115, .09))
    ps += [button((2.535+x, .013, 1.43), .017, m) for x, m in ((-.045, "PlasticBlack"), (.045, "PaintAccent"))]+[lamp((2.535, .013, 1.50), .010, "EmisAmber")]
    ps += pipe([(2.535, .07, 1.86), (2.535, .07, 1.97)], .013, "SteelGalv", weld=False)+[gland((2.535, .07, 1.88), 'Z', .012)]
    # equalising line from the instrument header through a valve into the door ring
    ps += pipe([(1.62, .010, 1.155), (1.55, .010, 1.155)], .024, "Stainless", weld=False)
    ps += pipe([(1.72, .02, .72), (1.72, -.105, .72), (1.30, -.105, .72)], .030, "Stainless", bend=1.2)+aim(flange(.030, (0, 0, 0), 'Z', "SteelRaw", .012, 6, False), (1.72, -.024, .72), (0, 1, 0))
    ps += flange(.030, (1.385, -.105, .72), 'X', "SteelRaw", .012, 6)+[cyl(.050, .075, (1.50, -.105, .72), 'Z', "SteelDark", .006, 24)]+[lathe([(0, 0), (.046, 0), (.052, .010), (.052, .088), (.046, .098), (0, .098)], (1.451, -.105, .72), 'X', "SteelDark", .003, 28)]
    ps += [cyl(.026, .05, (1.50, -.15, .72), '-Y', "SteelDark", .004, 20)]+handwheel(.085, (1.50, -.265, .72), '-Y', "PaintAccent", 5)
    # tread plate on the ring sill
    ps += [box(1.10, .20, .012, (0, -.205, .012), "SteelRaw", .003), poly([(-.31, 0), (-.105, 0), (-.105, .105), (-.125, .115)], 1.10, 'X', (-.55, 0, .010), "PaintDark", .006, 2)]
    ps += [poly([(-.300, .020), (-.122, .118), (-.128, .128), (-.306, .030)][::-1], 1.06, 'X', (-.53, 0, 0), "FloorPlate", .002)]+[box(1.0, .006, .010, (0, -.285+.032*i, .037+.0176*i), "FloorPlate", .002, 1, rot=(29, 0, 0)) for i in range(5)]
    return exp("SM_Lock_OuterHatch", ps, col=[((0, .02, 1.6), (6.0, .42, 3.2)), ((-.75, -.25, 1.17), (1.9, .16, 1.9)), ((-2.25, -.12, 1.2), (.95, .16, 1.0))])

# ------------------------------------------------------------------ suit parts and small props
from mathutils import noise
def fabric(part, amp=.004, f=14, fz=34, off=0):
    """Displace a dense raw part along its normals: horizontal compression folds plus soft lumps."""
    part.me = part.me.copy(); bm = bmesh.new(); bm.from_mesh(part.me); bm.normal_update(); o = Vector((off, off*1.7, 0))
    for v in bm.verts:
        q = part.M @ v.co; a = noise.noise(Vector((q.x*f, q.y*f, q.z*fz))+o); b = noise.noise(q*7+o); v.co += v.normal*(amp*(1-2*abs(a))*1.0+amp*.9*b)
    bm.to_mesh(part.me); bm.free(); return part
def limb(pts, r0, r1, bellows=(), mat="Fabric", n=22, step=.0125, bend=.10, amp=.0045, off=0):
    """Pressure-suit limb. bellows: list of (centre 0..1, length m) convolutes along the path."""
    P = fillet(pts, bend, 10); L = [0]
    for a, b in zip(P, P[1:]): L.append(L[-1]+(b-a).length)
    m = max(4, int(L[-1]/step)); sv = np.linspace(0, L[-1], m); arr = np.array([q[:] for q in P]); Q = np.stack([np.interp(sv, L, arr[:, k]) for k in range(3)], 1); rad = []
    for x in sv:
        r = r0+(r1-r0)*x/L[-1]
        for c, l in bellows:
            u = (x-c*L[-1])/(l/2)
            if abs(u) < 1: r *= 1.05+.085*math.cos(2*math.pi*(x-c*L[-1])/.040)*min(1, (1-abs(u))*4)
        rad.append(r)
    return fabric(sweep([Vector(q) for q in Q], r0, mat, n, radii=rad), amp, off=off)
def ribbon(pts, nrm, w, t, mat="Fabric"):
    """Flat strap through pts; nrm = outward normal per point."""
    secs = []; P = [Vector(p) for p in pts]
    for i, p in enumerate(P):
        T = (P[min(i+1, len(P)-1)]-P[max(0, i-1)]).normalized(); N = Vector(nrm[i]).normalized(); B = T.cross(N).normalized()
        secs.append([p+B*a*w/2+N*b*t for a, b in ((-1, 0), (1, 0), (1, .8), (.92, 1), (-.92, 1), (-1, .8))])
    return loft(secs, mat, smooth=181)
def dens(o, step=.012):
    """Closed outline resampled so long straights follow a curved surface; overlaps by one point to hide the seam."""
    out = []
    for a, b in zip(o, o[1:]+o[:1]): k = max(1, int(math.dist(a, b)/step)); out += [(a[0]+(b[0]-a[0])*i/k, a[1]+(b[1]-a[1])*i/k) for i in range(k)]
    return out+out[:2]
def cr(keys, k=5):
    """Catmull-Rom through tuples of any length."""
    K = [np.array(x, float) for x in keys]; K = [2*K[0]-K[1]]+K+[2*K[-1]-K[-2]]; o = []
    for i in range(1, len(K)-2):
        a, b, c, d = K[i-1:i+3]
        for j in range(k): t = j/k; o.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    return o+[K[-2]]
def torus_y(R0, r, at, mat, n=40, k=10): return torus(R0, r, at, 'Y', mat, n, k)

def helmet_parts():
    """Pressure helmet, neck-ring plane at z = 0, looks to -Y. About 0.34 wide, 0.37 high."""
    A, B, C, Z = .148, .168, .165, .188; ps = []
    def ell(k, n=48, m=22, z0=-.158): return loft([[(A*k*math.sin(t)*math.cos(2*math.pi*i/n), B*k*math.sin(t)*math.sin(2*math.pi*i/n), Z+C*k*math.cos(t)) for i in range(n)] for t in np.linspace(.06, math.acos(z0/C), m)], "PaintWhite", smooth=70)
    shell = ell(1.0); vo = rr(.232, .176, .070, (0, Z+.012), 8)
    shell = cut(shell, poly(vo, .32, 'Y', (0, -.33, 0), bv=0)); shell.raw = True; shell.smooth = 60
    inner = ell(.90, 24, 12); inner.mat = "PlasticBlack"; material("PlasticBlack"); vis = ell(.972, 40, 18, -.13); vis.mat = "Glass"; material("Glass")
    vis = cut(vis, box(.5, .36, .6, (0, .115, .2), bv=0), box(.5, .5, .2, (0, 0, Z-.215), bv=0)); vis.raw = True; vis.smooth = 60
    ps += [shell, inner, vis]
    def onto(x, z, k=1.0):                                                                    # point and normal on the shell, front half
        q = 1-(x/A)**2-((z-Z)/C)**2; y = -B*math.sqrt(max(0, q)); return Vector((x*k, y*k, Z+(z-Z)*k)), Vector((x/A**2, y/B**2, (z-Z)/C**2)).normalized()
    ob = rr(.232, .176, .070, (0, Z+.012), 10); pts = [onto(x, z)[0] for x, z in dens(ob)]; ps += [sweep(pts, .0075, "SteelDark", 10, caps=False)]
    og = rr(.252, .196, .080, (0, Z+.012), 10); pts = [onto(x, z, 1.004)[0] for x, z in dens(og)]; ps += [sweep(pts, .0085, "PaintAccent", 10, caps=False)]
    for i in range(0, len(og), 4): c, nn = onto(*og[i], 1.045); ps += [aim([bolt((0, 0, 0), 'Z', .0042)], c, nn)]
    # collar between shell and ring, neck ring, latch dogs, chin vent
    ps += [loft([sup(a, b, z, 2, n=48) for z, a, b in ((.020, .118, .118), (.046, .123, .124), (.066, .127, .133), (.090, .127, .143), (.105, .118, .134))], "PaintWhite")]
    ps += [lathe([(.106, -.012), (.142, -.012), (.142, .004), (.134, .012), (.134, .026), (.124, .044), (.106, .044), (.106, -.012)], (0, 0, 0), 'Z', "SteelRaw", .0015, 44)]
    ps += ring([box(.020, .034, .018, (.146, 0, .002), "SteelDark", .003), bolt((.156, 0, .002), 'X', .004)], 6, 'Z', start=30)
    ps += [box(.050, .020, .022, (0, -.140, .058), "PlasticBlack", .004, rot=(22, 0, 0))]+[mark(.036, .003, .003, (0, -.1515+.0016*k, .052+.005*k), "SteelRaw") for k in range(3)]
    # side bosses: hinge for the visor cover, ear-cup housings, lamp pod on the left, camera on the right
    for sx in (-1, 1):
        b = [lathe([(0, 0), (.043, 0), (.043, .008), (.034, .018), (.020, .018), (.018, .014), (0, .014)], (0, 0, 0), 'Z', "PaintDark", .002, 30), bolt((0, 0, .014), 'Z', .008)]+ring(bolt((.034, 0, .013), 'Z', .0032), 6)
        ps += aim(b, (sx*(A-.004), .018, Z-.012), (sx, 0, 0))
    ps += aim([cyl(.019, .070, mat="PaintDark", bv=.003, n=22), tube(.022, .016, .012, (0, 0, .066), 'Z', "SteelRaw", .0015, 22), cyl(.0165, .004, (0, 0, .066), 'Z', "Lens", 0, 20)], (-.128, -.030, Z+.118), (0, -1, -.06))
    ps += [box(.030, .055, .030, (-.120, -.004, Z+.098), "PaintDark", .005, rot=(0, -38, 0))]
    ps += [box(.030, .060, .026, (.122, -.030, Z+.112), "PaintDark", .005, rot=(0, 40, 0))]+aim([cyl(.009, .010, mat="PlasticBlack", bv=.001, n=16), cyl(.006, .012, mat="Lens", bv=0, n=14)], (.124, -.058, Z+.114), (0, -1, 0))
    # crown rib with lifting bail, rear air elbow
    rib = [Vector((0, (B+.004)*math.sin(a), Z+(C+.004)*math.cos(a))) for a in np.linspace(-.42, 1.55, 16)]; ps += [ribbon(rib, [(0, q.y/B**2, (q.z-Z)/C**2) for q in rib], .034, .008, "PaintWhite")]
    ps += grab((0, -.035, Z+C+.004), (0, .065, Z+C-.010), (0, 0, .030), .0055, "SteelRaw")
    ps += [cyl(.030, .022, (.045, B*.86, Z-.045), 'Y', "SteelDark", .003, 24), cyl(.030, .022, (-.045, B*.86, Z-.045), 'Y', "SteelDark", .003, 24), cyl(.019, .034, (.045, B*.86, Z-.045), 'Y', "Brass", .002, 6), cyl(.019, .034, (-.045, B*.86, Z-.045), 'Y', "PaintBlue", .003, 20)]
    return ps

def prop_helmet():
    # rests on its neck ring
    return exp("SM_Prop_Helmet", move(helmet_parts(), 0, 0, .012), col='box', nanite=False, ao_dist=.10)

def boot(side=1):
    """One boot, toe to -Y, sole at z = 0, top of cuff at z = 0.30."""
    s = side; ps = []
    def foot(k=1.0, dz=0):                                                                    # sole outline
        o = []
        for i in range(56):
            t = 2*math.pi*i/56; x, y = math.cos(t), math.sin(t); w = .056+.008*(-y if y < 0 else -.25*y)*1.2; o.append((k*(w*math.copysign(abs(x)**.8, x)+s*.010*max(0, -y)), k*(.158*math.copysign(abs(y)**.86, y))))
        return o
    ps += [poly(foot(1.05), .016, 'Z', (0, 0, .012), "Rubber", .003), poly(foot(1.02), .012, 'Z', (0, 0, .028), "SteelDark", .002), poly(foot(1.045), .012, 'Z', (0, 0, .040), "Rubber", .003)]
    for i in range(9):
        y = -.135+.034*i
        if abs(y-.03) < .02: continue
        w = .108*max(0, 1-(abs(y)/.165)**2.6); ps += [box(w, .018, .014, (s*.010*max(0, -y/.158), y, .007), "Rubber", .003, 1)]
    K = [(.050, .057, .157, 0, 0), (.075, .058, .156, .000, 0), (.100, .056, .142, .010, 0), (.122, .053, .112, .034, 0), (.145, .053, .090, .050, 0), (.180, .058, .083, .054, 0), (.230, .065, .083, .055, 0), (.285, .070, .084, .055, 0)]
    secs = [sup(a, b, z, 2.3, (s*.006*max(0, 1-(z-.05)/.08), cy), 34) for z, a, b, cy, _ in cr(K, 4)]
    ps += [fabric(loft(secs, "Fabric"), .0028, 16, 40, s*3)]
    cap = [sup(a*1.09, b*1.045, z, 2.3, (s*.006, cy), 40) for z, a, b, cy in cr([(.050, .057, .157, 0), (.072, .058, .156, 0), (.092, .057, .145, .004), (.104, .054, .134, .010)], 4)]
    tc = loft(cap, "PaintDark"); tc = cut(tc, box(.3, .3, .3, (0, .075, .08), bv=0)); tc.raw = True; ps += [tc]
    hc = loft([sup(a*1.09, b*1.05, z, 2.3, (0, cy), 40) for z, a, b, cy in cr([(.050, .057, .157, 0), (.090, .057, .150, .004), (.135, .053, .100, .046), (.17, .057, .085, .055)], 4)], "PaintDark"); hc = cut(hc, box(.3, .4, .4, (0, -.115, .1), bv=0)); hc.raw = True; ps += [hc]
    for z, a, b, cy, tilt in ((.128, .053, .103, .040, -24), (.185, .058, .083, .054, -6), (.245, .067, .084, .055, 0)):
        o = sup(a*1.05, b*1.05, 0, 2.3, (0, 0), 32); o.append(o[0]); st = ribbon(o, [(x/a**2, y/b**2, 0) for x, y, _ in o], .024, .004, "Rubber")
        g = [st, box(.022, .007, .030, (s*a*1.12, -.012, 0), "SteelRaw", .002, rot=(0, 0, s*90)), box(.010, .012, .022, (s*a*1.16, -.012, 0), "SteelDark", .002)]
        ps += move(rot(g, x=tilt), 0, cy, z)
    ps += [lathe([(.066, 0), (.081, 0), (.085, .006), (.085, .016), (.079, .024), (.066, .024), (.066, 0)], (0, .055, .280), 'Z', "SteelRaw", .0015, 36), cyl(.060, .004, (0, .055, .272), 'Z', "PlasticBlack", 0, 28)]; ps[-1].raw = True; ps[-1].smooth = 181
    return ps
def prop_boots():
    a = rot(boot(1), z=7); b = rot(boot(-1), z=-16)
    return exp("SM_Prop_Boots", move(a, .095, .0, 0)+move(b, -.100, -.035, 0), col='box', ao_dist=.12)

def connector(r=.022, mat="Brass"):
    """Quick-disconnect plug along +Z (cable side at z = 0)."""
    return [cyl(r*.75, r*1.2, (0, 0, -r*.2), 'Z', "Rubber", .002, 20, r2=r*.9), cyl(r, r*1.6, (0, 0, r*1.0), 'Z', mat, .002, 24), tube(r*1.22, r, r*1.1, (0, 0, r*1.5), 'Z', "SteelRaw", .0015, 28), cyl(r*.72, r*1.0, (0, 0, r*2.6), 'Z', "SteelDark", .0015, 20)]+ring(box(r*.12, r*.3, r*.9, (r*1.22, 0, r*2.05), "SteelRaw", .001, 1), 10)
def ground(parts, z=.001):
    """Flatten whatever dips below the floor: soft goods resting on it."""
    ps = flat(parts)
    for q in ps:
        c = [q.M @ v.co for v in q.me.vertices]
        if min(v.z for v in c) >= z: continue
        q.me = q.me.copy(); I = q.M.inverted()
        for v, w in zip(q.me.vertices, c):
            if w.z < z: v.co = I @ Vector((w.x, w.y, z))
    return ps
def prop_umbilical():
    """Coiled life-support umbilical lying on the floor: hose, power and comms bundle, 6 turns, two connectors."""
    seed(5); ps = []; pts = []; T = 6.15; N = int(T*36)
    for i in range(N+1):
        t = i/N*T; a = 2*math.pi*t; lay = min(t, 3.0) if t < 3 else 6-t if t < 6 else 0
        r = .150+.030*(t % 3)+.010*math.sin(a*1+t*2.1); z = .021+(.038 if t > 3 else 0)+.004*math.sin(3*a+t); pts.append(Vector((r*math.cos(a)*1.10, r*math.sin(a), z)))
    e = pts[-1]; d = (pts[-1]-pts[-3]).normalized(); tail = [e, e+d*.09+Vector((.010, 0, -.010)), e+d*.20+Vector((.06, -.02, -.028)), e+d*.30+Vector((.13, -.075, -.030))]
    s0 = pts[0]; d0 = (pts[0]-pts[2]).normalized(); head = [s0+d0*.12+Vector((-.035, .015, .045)), s0+d0*.05+Vector((-.012, .004, .012))]
    P = curve(head+pts[::4]+tail[1:], 8)
    ps += [sweep(P, .0165, "Rubber", 12)]
    # power + comms line spiralling round the hose
    L = 0; q2 = []
    for i, p in enumerate(P):
        if i: L += (p-P[i-1]).length
        t = (P[min(i+1, len(P)-1)]-P[max(0, i-1)]).normalized(); n1 = t.cross(Vector((0, 0, 1))).normalized(); n2 = n1.cross(t); w = L*16; q2.append(p+(n1*math.cos(w)+n2*math.sin(w))*.0195+Vector((0, 0, .003)))
    ps += [sweep(q2, .0050, "PaintAccent", 8)]
    for i, dd, m in ((0, P[0]-P[3], "Brass"), (-1, P[-1]-P[-4], "SteelRaw")): ps += aim(connector(.022, m), P[i], dd)
    for a in (35, 155, 275):                                                                  # hook-and-loop ties
        o = [Vector((.180+.056*math.cos(t), 0, .038+.045*math.sin(t))) for t in np.linspace(0, 2*math.pi, 17)]; g = [ribbon(o, [q-Vector((.18, 0, .038)) for q in o], .026, .003, "Fabric")]
        ps += rot(g, z=a)
    return exp("SM_Prop_Umbilical", ground(ps), col=None, ao_dist=.10)

# ------------------------------------------------------------------ hard suit
def oring(a, b, e, prof, z=0, mat="SteelRaw", bv=.002, n=48):
    """Closed (offset, z) profile swept round a horizontal super-ellipse."""
    rs = [sup(a+d, b+d, h, e, n=n) for d, h in prof[:-1]]; bm = bmesh.new(); R_ = [[bm.verts.new(p) for p in r] for r in rs]
    for u, v in zip(R_, R_[1:]+R_[:1]):
        for i in range(n): bm.faces.new((u[i], u[(i+1) % n], v[(i+1) % n], v[i]))
    return Part(_me(bm), mat, bv, 2, slice=9).move(0, 0, z)
TK = [(0, .163, .132), (.04, .170, .138), (.14, .176, .144), (.26, .200, .156), (.35, .206, .158), (.42, .186, .148), (.465, .152, .136), (.505, .126, .124)]; TE = 2.7
def surf(x, z, k=1.0):
    """Front point of the torso shell at (x, z)."""
    a, b = (np.interp(z, [t[0] for t in TK], [t[i] for t in TK]) for i in (1, 2)); return Vector((x, -b*k*max(0, 1-(abs(x)/a)**TE)**(1/TE), z))
def glove(s=1, curl=.5):
    """Hand along +Z from the wrist ring, palm to -Y."""
    ps = [fabric(loft([sup(a, b, z, 2.2, n=26) for z, a, b in cr([(0, .054, .052), (.03, .056, .050), (.065, .047, .038), (.085, .044, .033)], 4)], "Fabric"), .002, 20, 60, s)]
    ps += [loft([sup(a, b, z, 2.6, n=26) for z, a, b in cr([(.070, .044, .034), (.095, .049, .030), (.130, .052, .025), (.158, .049, .021), (.170, .044, .015)], 4)], "Rubber")]
    ps += [poly([(-.036, .095), (.036, .095), (.044, .110), (.042, .150), (-.042, .150), (-.044, .110)], .010, 'Y', (0, .019, 0), "PaintDark", .003)]
    for i, x in enumerate((-.037, -.0125, .0125, .036)):
        l = (.068, .082, .078, .062)[i]; c = curl*(1+.12*i); P = [Vector((x, 0, .155))]; a = .1
        for k in range(3): a += c*.55; P.append(P[-1]+Vector((x*.05, -math.sin(a), math.cos(a)))*l*(.42, .32, .26)[k])
        Q = curve(P, 5); m = len(Q); ps += [sweep(Q, .0125, "Rubber", 10, radii=[.0135-.0035*j/m-(.004 if j == m-1 else 0)+(.0010 if j in (5, 10) else 0) for j in range(m)])]
    Q = curve([(s*.040, -.004, .085), (s*.062, -.018, .112), (s*.066, -.036, .142), (s*.058, -.050, .165)], 5); ps += [sweep(Q, .013, "Rubber", 10, radii=[.0165-.005*j/len(Q) for j in range(len(Q))])]
    return ps
def arm(s, pts, off=0, curl=.5, roll=0):
    P = [Vector(q) for q in pts]; ps = [limb(P, .077, .055, ((.20, .15), (.60, .15)), off=off, bend=.09)]
    F = fillet(P, .09, 10); L = [0]
    for a, b in zip(F, F[1:]): L.append(L[-1]+(b-a).length)
    def at(t):
        d = t*L[-1]; j = max(0, min(len(F)-2, next((i-1 for i, l in enumerate(L) if l > d), len(F)-2))); return F[j].lerp(F[j+1], (d-L[j])/max(1e-6, L[j+1]-L[j])), (F[j+1]-F[j]).normalized()
    c, d = at(.40); ps += aim([tube(.073, .060, .045, (0, 0, -.022), 'Z', "PaintAccent", .004, 28), tube(.0765, .066, .010, (0, 0, -.026), 'Z', "SteelRaw", .002, 28), tube(.0765, .066, .010, (0, 0, .018), 'Z', "SteelRaw", .002, 28)], c, d)
    c, d = at(.80); ps += aim([tube(.066, .050, .060, (0, 0, -.030), 'Z', "PaintWhite", .006, 28)], c, d)+aim([box(.030, .012, .050, (0, -.066, 0), "PlasticBlack", .003), box(.022, .004, .030, (0, -.073, 0), "Lens", .001)], c, d, 0)
    c, d = at(.985); w = [lathe([(.048, -.014), (.061, -.014), (.066, -.008), (.066, .008), (.061, .014), (.048, .014), (.048, -.014)], (0, 0, 0), 'Z', "SteelRaw", .0015, 30)]+ring(box(.007, .012, .018, (.067, 0, 0), "SteelDark", .002), 6)
    return ps+aim(w, c, d)+aim(glove(s, curl), c+d*.010, d, roll)
def torso(helmet=True, armpts=None, off=0, curl=(.5, .5), roll=(0, 0)):
    """Hard upper torso, waist ring at z = 0, front to -Y, hangs from the pack bail at (0, .165, .56)."""
    ps = [loft([sup(a, b, z, TE, n=48) for z, a, b in cr(TK, 5)], "PaintWhite", smooth=70)]
    ps += [oring(.150, .119, TE, [(0, -.022), (.022, -.022), (.026, -.016), (.026, .010), (.020, .018), (0, .018), (0, -.022)], 0), oring(.150, .119, TE, [(.010, -.030), (.020, -.030), (.020, -.020), (.010, -.020), (.010, -.030)], 0, "Rubber", .001)]
    for a in (25, 65, 115, 155, 205, 245, 295, 335):
        t = math.radians(a); x, y = math.cos(t), math.sin(t); q = (.176*math.copysign(abs(x)**(2/TE), x), .145*math.copysign(abs(y)**(2/TE), y)); ps += [box(.018, .014, .024, (q[0], q[1], -.002), "SteelDark", .003, rot=(0, 0, a))]
    ps += [lathe([(.100, .492), (.140, .492), (.143, .498), (.143, .512), (.136, .520), (.100, .520), (.100, .492)], (0, 0, 0), 'Z', "SteelRaw", .0015, 44)]
    if helmet: ps += move(helmet_parts(), 0, 0, .530)
    else: ps += [lathe([(0, .500), (.104, .500), (.104, .506), (0, .506)], (0, 0, 0), 'Z', "PlasticBlack", 0, 36)]; ps[-1].raw = True; ps[-1].smooth = 181
    # shoulder bearings and arms
    AP = armpts or [[(s*.190, 0, .362), (s*.262, 0, .305), (s*.283, -.010, .10), (s*.262, -.075, -.150)] for s in (-1, 1)]
    for s, P, c, r_ in zip((-1, 1), AP, curl, roll):
        d = (Vector(P[1])-Vector(P[0])).normalized(); ps += aim([lathe([(0, -.050), (.100, -.050), (.100, -.006), (.094, .004), (0, .004)], (0, 0, 0), 'Z', "PaintWhite", .006, 36, 3), lathe([(.070, .0), (.091, .0), (.095, .006), (.095, .020), (.090, .026), (.070, .026), (.070, 0)], (0, 0, 0), 'Z', "SteelRaw", .0015, 36)]+ring(bolt((.083, 0, .026), 'Z', .0035), 10), P[0], d)
        ps += arm(s, P, off+s, c, r_)
    # harness: two straps, belt, buckles
    for s in (-1, 1):
        zz = np.linspace(.462, .022, 16); q = [surf(s*(.080+.035*(.46-z)/.44), z, 1.005) for z in zz]; ps += [ribbon(q, [(p_.x*4, p_.y*18, .12 if z > .38 else 0) for p_, z in zip(q, zz)], .034, .004, "Fabric")]
        c = surf(s*.100, .085, 1.0); ps += [box(.046, .010, .034, c+Vector((0, -.006, 0)), "SteelRaw", .002, rot=(0, 0, s*8)), box(.030, .008, .020, c+Vector((0, -.012, 0)), "SteelDark", .002, rot=(0, 0, s*8))]
    o = [Vector(q) for q in sup(.1765*1.012, .1425*1.012, .062, TE, n=48)]; o += o[:2]; ps += [ribbon(o, [(q.x*30, q.y*45, 0) for q in o], .036, .004, "Fabric"), box(.060, .012, .044, surf(0, .062, 1.03)+Vector((0, -.004, 0)), "SteelRaw", .003)]
    # chest control module with gauges, knobs, hose ports
    y0 = -.150; ps += [poly([(-.105, .165), (.105, .165), (.118, .185), (.118, .300), (.085, .335), (-.085, .335), (-.118, .300), (-.118, .185)], .075, 'Y', (0, y0-.055, 0), "PaintDark", .008, 3), poly([(-.090, .180), (.090, .180), (.102, .195), (.102, .292), (.078, .318), (-.078, .318), (-.102, .292), (-.102, .195)], .008, 'Y', (0, y0-.062, 0), "PaintGrey", .003)]
    yf = y0-.062; ps += gauge((-.050, yf+.004, .262), .030, 40, False)+[box(.070, .006, .040, (.045, yf-.001, .272), "PlasticBlack", .002), screen(.060, .031, (.045, yf-.0045, .272), "air")]
    ps += [cyl(.013, .018, (x, yf, .212), '-Y', "PlasticBlack", .003, 12) for x in (-.070, -.030)]+[lamp((x, yf, .226), .005, m) for x, m in ((.020, "EmisGreen"), (.045, "Lens"), (.070, "EmisAmber"))]+[box(.060, .004, .012, (.045, yf-.001, .202), "PaintAccent", .001)]
    for s in (-1, 1): ps += [cyl(.014, .030, (s*.112, y0-.018, .225), 'X' if s > 0 else '-X', "Brass", .002, 16), hose([(s*.140, y0-.018, .225), (s*.185, y0-.012, .215), (s*.222, -.050, .19), (s*.200, .070, .20), (s*.140, .125, .22)], .0115, "Rubber" if s < 0 else "PaintBlue", .010, .10, n=9)]
    # back pack with hanger bail
    ps += [poly(rect(.34, .47, (0, .245), ch=.045), .105, 'Y', (0, .115, 0), "PaintWhite", .014, 3), poly(rect(.27, .36, (0, .245), ch=.03), .010, 'Y', (0, .217, 0), "PaintGrey", .004)]
    ps += grab((-.070, .165, .478), (.070, .165, .478), (0, 0, .085), .010, "SteelRaw")
    return ps
def legs(hip, L_, R_, off=0, tilt=0):
    """Lower assembly. hip = waist-ring centre; L_/R_ = polylines hip joint -> knee -> ankle (absolute). Boots are added by the caller."""
    ps = [fabric(loft([sup(a, b, z, 2.5, n=40) for z, a, b in cr([(0, .160, .130), (-.05, .168, .138), (-.11, .174, .138), (-.17, .165, .125), (-.215, .13, .10), (-.235, .07, .06)], 5)], "Fabric"), .006, 12, 26, off)]
    ps += [oring(.146, .115, TE, [(0, -.010), (.026, -.010), (.026, .012), (.018, .018), (0, .018), (0, -.010)], 0), oring(.150, .120, 2.5, [(.010, -.055), (.026, -.055), (.028, -.025), (.010, -.025), (.010, -.055)], 0, "Fabric", .003)]
    ps = move(rot(ps, x=tilt), *hip)
    for s, P in ((-1, L_), (1, R_)):
        A_, K_, C_ = (Vector(q) for q in P); u = ((A_-K_).normalized()+(C_-K_).normalized()); f = (-u if u.length > .25 else Vector((0, -1, 0))); f = Vector((f.x*.3, f.y, f.z)).normalized(); ax = (A_-C_).normalized(); f = (f-ax*f.dot(ax)).normalized(); rt = ax.cross(f).normalized()
        F_ = fillet(P, .10, 10); M = Matrix.Translation((F_[6] if len(F_) > 6 else K_)+f*.083) @ Matrix((rt, ax, f)).transposed().to_4x4()
        ps += tf([poly(rect(.108, .128, ch=.026), .018, 'Z', (0, 0, -.006), "PaintDark", .006, 3), poly(rect(.066, .080, ch=.016), .006, 'Z', (0, 0, .011), "PaintDark", .003)]+[box(.150, .020, .006, (0, k, -.012), "Rubber", .001) for k in (-.045, .045)], M)
        if s < 0: q = A_.lerp(K_, .42); d_ = (K_-A_).normalized(); side = Vector((-1, 0, 0)); side = (side-d_*side.dot(d_)).normalized(); M = Matrix.Translation(q+side*.088) @ Matrix((d_.cross(side), d_, side)).transposed().to_4x4(); ps += tf([poly(rect(.10, .15, ch=.012), .022, 'Z', (0, 0, -.010), "Fabric", .006, 3), box(.104, .046, .008, (0, -.055, .014), "Fabric", .003), box(.022, .014, .006, (0, -.040, .019), "SteelRaw", .001)], M)
        ps += [limb(P, .094, .066, ((.50, .17),), off=off+3*s, bend=.10, amp=.0055)]; q = Vector(P[-1]); d = (Vector(P[-1])-Vector(P[-2])).normalized(); ps += aim([tube(.074, .055, .022, (0, 0, -.014), 'Z', "SteelRaw", .002, 32)], q, d)
    return ps

# ------------------------------------------------------------------ crew lock modules
def lock_shell(plinth=True):
    """Shared carcass so wall modules line up: half ribs at x = +-1.25, header beam, plinth."""
    ps = []
    for s in (-1, 1):
        ps += [box(.070, .20, 2.70, (s*1.215, .02, 1.62), "PaintDark", .010, 3), box(.030, .022, 2.36, (s*1.232, -.086, 1.62), "SteelDark", .004)]+bolt_line((s*1.205, -.080, .50), (s*1.205, -.080, 2.74), 8, '-Y', .010)
    ps += [poly([(.18, 2.93), (-.03, 2.93), (-.10, 2.985), (-.10, 3.2), (.18, 3.2)][::-1], 2.5, 'X', (-1.25, 0, 0), "PaintDark", .008, 3)]+bolt_line((-1.10, -.10, 3.09), (1.10, -.10, 3.09), 8, '-Y', .011)
    if plinth: ps += [poly([(.18, 0), (-.10, 0), (-.10, .14), (-.045, .20), (-.045, .30), (.18, .30)][::-1], 2.5, 'X', (-1.25, 0, 0), "PaintDark", .008, 3)]+bolt_line((-1.10, -.10, .07), (1.10, -.10, .07), 8, '-Y', .011)
    return ps
def rail(x0, x1, z, y=-.115, n=2):
    """Ochre grab rail on cast standoffs."""
    ps = [sweep([(x0, y, z), (x1, y, z)], .0165, "PaintAccent", 18)]+[lathe([(0, 0), (.019, 0), (.022, .006), (.019, .016), (0, .020)], (x, y, z), a, "SteelDark", .002, 20) for x, a in ((x0, '-X'), (x1, 'X'))]
    for x in np.linspace(x0+.10, x1-.10, n): ps += [cyl(.0125, abs(y)-.004, (x, y, z), 'Y', "SteelDark", .001, 14), cyl(.026, .040, (x-.020, y, z), 'X', "SteelDark", .004, 22), poly(rect(.075, .075, (x, z), ch=.018), .012, 'Y', (0, -.022, 0), "SteelDark", .003)]+bolts([(x+a, -.022, z+b) for a, b in ((-.024, -.024), (.024, .024), (-.024, .024), (.024, -.024))], '-Y', .0055)
    return ps
def lock_wall_a():
    """Side wall bay: pressed panels, grab rail, breathing-air station in a niche, service line, leaning return-air cowl."""
    ps = [box(2.5, .05, 3.2, (0, .205, 1.6), "PaintDark", .002)]+lock_shell(); W = 2.34
    # lower covers
    for x, w in ((-.595, 1.15), (.595, 1.15)):
        ps += [poly(rect(w, .60, (x, .645), ch4=(0, 0, .06 if x < 0 else 0, 0 if x < 0 else .06)), .030, 'Y', (0, -.030, 0), "PaintGrey", .006, 3, slice=.08), poly(rect(w-.24, .34, (x, .645), ch=.045), .011, 'Y', (0, -.040, 0), "PaintGrey", .005, 3, slice=.08)]
        ps += bolts([(x+a, -.030, .645+b) for a in (-w/2+.05, 0, w/2-.05) for b in (-.255, .255)], '-Y', .010)
    ps += [box(W, .02, .06, (0, .02, .985), "PlasticBlack", 0)]+rail(-1.06, 1.06, 1.055, -.095, 4)
    # large calm panel on the left, niche on the right
    ps += [poly(rect(1.42, .90, (-.46, 1.575), ch4=(0, 0, .10, 0)), .030, 'Y', (0, -.030, 0), "PaintGrey", .006, 3, slice=.08)]+[poly(slot(.94, .040, (-.52, z)), .012, 'Y', (0, -.041, 0), "PaintGrey", .005, 3) for z in (1.30, 1.37, 1.44)]
    ps += bolts([(-.46+a, -.030, 1.575+b) for a, b in ((-.655, -.40), (0, -.40), (.655, -.40), (-.655, 0), (.655, 0), (-.655, .40), (0, .40), (.56, .40))], '-Y', .010)
    ps += [box(.60, .006, .160, (-.62, -.033, 1.78), "SteelRaw", .0015)]+move(sign("CREW_LOCK", .575, (0, 0, 0), False), -.62, -.0335, 1.78)
    nx, nz = .72, 1.575
    ps += [poly(rect(.90, .90, (nx, nz), ch4=(0, 0, 0, .10)), .030, 'Y', (0, -.030, 0), "PaintGrey", .006, 3, holes=[rect(.68, .66, (nx, nz), ch=.07)]), poly(rect(.76, .74, (nx, nz), ch=.08), .030, 'Y', (0, -.052, 0), "PaintDark", .006, 3, holes=[rect(.66, .64, (nx, nz), ch=.065)])]+bolts([(nx+a, -.052, nz+b) for a in (-.355, .355) for b in (-.22, .0, .22)]+[(nx+a, -.052, nz+b) for a in (-.22, .22) for b in (-.345, .345)], '-Y', .008)
    ps += [box(.80, .010, .80, (nx, .150, nz), "PaintDark", .002)]+[box(.68, .15, .010, (nx, .075, nz+b), "PaintDark", .002) for b in (-.335, .335)]+[box(.010, .15, .66, (nx+a, .075, nz), "PaintDark", .002) for a in (-.345, .345)]
    # breathing air: regulator, three quick couplings, spare hose on a peg
    ps += pipe([(nx-.29, .085, nz+.33), (nx-.29, .085, nz+.03), (nx+.33, .085, nz+.03)], .017, "PaintBlue", weld=False)+[cyl(.022, .024, (nx+.312, .085, nz+.03), 'X', "SteelDark", .003, 6)]+[box(.085, .070, .060, (nx-.06, .085, nz+.03), "SteelRaw", .006, 3), cyl(.026, .040, (nx-.06, .050, nz+.03), '-Y', "SteelDark", .004, 12)]+gauge((nx-.06, .070, nz+.155), .045, 20)
    ps += [cyl(.022, .05, (nx-.29, .085, nz+.12), 'Z', "Brass", .003, 6), box(.012, .060, .016, (nx-.29, .045, nz+.145), "PaintAccent", .003)]
    for x in (.07, .17, .27):
        ps += [cyl(.012, .06, (nx+x, .085, nz+.03), '-Z', "Brass", .001, 12), cyl(.019, .034, (nx+x, .085, nz-.018), '-Z', "SteelRaw", .002, 24), cyl(.022, .014, (nx+x, .085, nz-.024), '-Z', "Brass", .002, 24), box(.050, .005, .024, (nx+x, .142, nz+.085), "SteelRaw", .001)]+[cyl(.021, .010, (nx+x, .085, nz-.052), '-Z', "Rubber", .003, 20)]*(x != .17)
    P = [(nx+.17, .085, nz-.055), (nx+.17, .070, nz-.13), (nx+.06, .030, nz-.26), (nx-.10, .040, nz-.28), (nx-.22, .060, nz-.18), (nx-.20, .070, nz-.075), (nx-.12, .060, nz-.055), (nx-.06, .045, nz-.13), (nx-.12, .035, nz-.225), (nx-.21, .030, nz-.20)]
    ps += [hose(P, .011, "Rubber", .010, .09, n=9)]+aim(connector(.014), P[-1], Vector(P[-1])-Vector(P[-2]))+[cyl(.010, .10, (nx-.16, .145, nz-.085), '-Y', "SteelRaw", .002, 14), cyl(.020, .008, (nx-.16, .046, nz-.085), '-Y', "SteelRaw", .002, 18)]
    # service line under the cowl
    ps += [box(W, .02, .24, (0, .12, 2.14), "PaintDark", .002), poly([(.15, 2.025), (-.045, 2.025), (-.045, 2.045), (.02, 2.06), (.15, 2.06)][::-1], W, 'X', (-W/2, 0, 0), "PaintDark", .004)]
    for z, y, r, m in ((2.100, .030, .022, "PaintBlue"), (2.158, .045, .016, "SteelGalv"), (2.200, .045, .016, "SteelGalv")): ps += pipe([(-1.25, y, z), (1.25, y, z)], r, m, weld=False)
    for x in (-.86, -.05, .55): ps += [box(.030, .085, .150, (x, .078, 2.150), "SteelDark", .003)]+[box(.034, .014, .012, (x, .008, z), "SteelRaw", .002) for z in (2.128, 2.180)]
    # leaning cowl
    H = .80; c = [poly(rect(W, H, ch=0), .030, 'Y', (0, -.030, 0), "PaintGrey", .006, 3, holes=[rect(.90, .34, (.52, .02), ch=.04)], slice=.10)]
    c += louver(.88, .32, 9, (.52, .014, .02), "PaintDark", .034, frame=False)+[poly(rect(1.02, .46, (.52, .02), ch=.06), .014, 'Y', (0, -.043, 0), "PaintGrey", .005, 3, holes=[rect(.90, .34, (.52, .02), ch=.04)])]+[qturn((.52+a, -.043, .02+b), .012) for a in (-.47, .47) for b in (-.13, .13)]
    c += [poly(rect(.92, .50, (-.58, .02), ch=.06), .012, 'Y', (0, -.041, 0), "PaintGrey", .005, 3, slice=.08)]+bolts([(x, -.030, z) for x in (-1.10, -.02, 1.10) for z in (-.35, .35)], '-Y', .010)
    ps += move(rot(c, x=14), 0, -.002, 2.590)
    return exp("SM_Lock_WallA", ps, col=[((0, .10, 1.6), (2.5, .26, 3.2)), ((0, -.07, 1.055), (2.3, .10, .08))])

BX = (-.81, 0, .81)
def bay_floor(): return .345
def lock_locker():
    """Three open suit bays. Bay 1: complete hard suit. Bay 2: torso rolled out on its rail, helmet off, legs left sitting. Bay 3: empty."""
    seed(41); ps = [box(2.5, .04, 3.2, (0, .480, 1.6), "PaintDark", .002)]; F = .345
    for s in (-1, 1): ps += [box(.070, .56, 2.70, (s*1.215, .190, 1.62), "PaintDark", .010, 3), box(.030, .022, 2.36, (s*1.232, -.096, 1.62), "SteelDark", .004)]+bolt_line((s*1.205, -.090, .50), (s*1.205, -.090, 2.74), 8, '-Y', .010)
    ps += [poly([(.46, 2.93), (-.03, 2.93), (-.10, 2.985), (-.10, 3.2), (.46, 3.2)][::-1], 2.5, 'X', (-1.25, 0, 0), "PaintDark", .008, 3)]+bolt_line((-1.10, -.10, 3.09), (1.10, -.10, 3.09), 8, '-Y', .011)
    # plinth with a drained floor pan per bay
    ps += [poly([(.46, 0), (-.10, 0), (-.10, .14), (-.060, .19), (-.060, F), (-.020, F), (-.020, F-.045), (.46, F-.045)][::-1], 2.5, 'X', (-1.25, 0, 0), "PaintDark", .007, 3)]+bolt_line((-1.10, -.10, .07), (1.10, -.10, .07), 8, '-Y', .011)
    for i, x in enumerate(BX):
        ps += move(grating(.70, .46, (0, 0, 0), "SteelGalv", .046, (.005, .026), .115), x, .215, F-.004)+[box(.30, .010, .070, (x, -.064, .268), "SteelRaw", .002)]+bolts([(x+a, -.069, .268) for a in (-.135, .135)], '-Y', .005)
    # dividers with rubber edge
    for x in (-.405, .405): ps += [box(.060, .46, 2.02, (x, .225, F+1.005), "PaintGrey", .008, 3, slice=.10), box(.070, .040, 2.02, (x, -.010, F+1.005), "PaintDark", .010, 3), box(.030, .012, 1.40, (x, -.033, F+.95), "Rubber", .004)]+bolt_line((x-.0, -.030, F+.10), (x, -.030, F+.16), 2, '-Y', .008)+bolt_line((x, -.030, F+1.80), (x, -.030, F+1.90), 2, '-Y', .008)
    # header boxes, one hinged cover per bay
    ps += [poly([(.46, 2.345), (.02, 2.345), (-.045, 2.40), (-.045, 2.93), (.46, 2.93)][::-1], 2.36, 'X', (-1.18, 0, 0), "PaintDark", .006, 3)]
    for i, x in enumerate(BX):
        ps += [poly(rect(.735, .46, (x, 2.665), ch4=(.05, .05, 0, 0)), .026, 'Y', (0, -.075, 0), "PaintGrey", .005, 3, slice=.08), poly(rect(.42, .22, (x-.09, 2.70), ch=.035), .010, 'Y', (0, -.084, 0), "PaintGrey", .004, 3, slice=.08)]
        ps += [qturn((x+a, -.075, 2.475), .012) for a in (-.24, .24)]+bolts([(x+a, -.075, 2.865) for a in (-.32, 0, .32)], '-Y', .008)
        ps += [box(.17, .005, .075, (x-.09, -.0845, 2.70), "SteelRaw", .0015)]+[mark(.018, .002, .044, (x-.09-.015*i+.030*k, -.088, 2.70)) for k in range(i+1)]
        ps += [lamp((x+.255, -.075, 2.74), .013, ("EmisGreen", "EmisAmber", "Lens")[i]), lamp((x+.255, -.075, 2.665), .013, "Lens")]
        # lamp strip in the soffit, rail, back panel
        ps += [box(.54, .085, .030, (x, .105, 2.338), "PaintDark", .005), box(.50, .055, .012, (x, .105, 2.320), "EmisWhite" if i < 2 else "Lens", .004)]
        ps += [poly(rect(.70, 1.92, (x, F+.985), ch=.03), .012, 'Y', (0, .448, 0), "PaintGrey", .004, 2, slice=.10)]+[poly(slot(.42, .036, (x, .56+.075*k)), .010, 'Y', (0, .440, 0), "PaintGrey", .004, 3) for k in range(4)]
        ps += [beam(.44, .050, .060, .008, .008, 'Y', (x, .230, 2.290), "SteelRaw", 'I')]+[box(.05, .05, .10, (x, .435, 2.270), "SteelDark", .006)]
        for a in (-.26, .26): ps += [box(.030, .030, 1.52, (x+a, .435, 1.35), "SteelGalv", .003)]+[box(.045, .012, .05, (x+a, .418, z), "SteelDark", .003) for z in (.75, 1.35, 1.95)]
        # charging socket on the right cheek
        q = Vector((x+.335, .075, 1.93)); ps += [box(.055, .13, .20, q+Vector((.012, 0, 0)), "PaintGreen", .006, 3), cyl(.024, .020, q+Vector((-.016, 0, -.045)), '-X', "SteelRaw", .003, 24), lamp((0, 0, 0), .008, "EmisGreen" if i == 0 else "Lens")]
        tf(ps[-1], Matrix.Translation(q+Vector((-.016, 0, .050))) @ Matrix.Rotation(math.radians(-90), 4, 'Z'))
        # boot clamps
        for a in (-.115, .115): ps += [box(.020, .16, .020, (x+a-.075, .25, F+.008), "SteelRaw", .003), box(.020, .16, .020, (x+a+.075, .25, F+.008), "SteelRaw", .003), box(.13, .018, .045, (x+a, .345, F+.020), "PaintAccent", .004)]
    def carriage(x, y, h=.10):
        c = [box(.095, .10, .030, (x, y, 2.252), "SteelDark", .005, 3)]+[cyl(.017, .012, (x+a, y+b, 2.274), 'X' if a > 0 else '-X', "SteelRaw", .002, 18) for a in (-.026, .026) for b in (-.030, .030)]+[cyl(.012, .05, (x, y, 2.195), 'Z', "SteelRaw", .002, 14)]
        k = [Vector((x, y, 2.200))]+[Vector((x+.030*math.sin(t), y, 2.158-.0+.030*math.cos(t))) for t in np.linspace(.0, 4.3, 12)]; return c+[sweep(k, .0095, "SteelRaw", 10), cyl(.016, .02, (x, y, 2.193), 'Z', "SteelDark", .003, 6)]
    def cord(a, b, sag, n=20, R0=.021, r=.0065, tail=.10):
        """Coiled charging cord between two points."""
        a, b = Vector(a), Vector(b); C = curve([a, a.lerp(b, .25)+Vector((0, -.04, -sag*.75)), a.lerp(b, .5)+Vector((0, -.06, -sag)), a.lerp(b, .75)+Vector((0, -.04, -sag*.75)), b], 10); L = [0]
        for u, v in zip(C, C[1:]): L.append(L[-1]+(v-u).length)
        arr = np.array([c[:] for c in C]); n = int(n*1.7); m = n*11; o = []
        for i in range(m+1):
            d = i/m*L[-1]; q = Vector([np.interp(d, L, arr[:, k]) for k in range(3)]); e = Vector([np.interp(min(L[-1], d+.01), L, arr[:, k]) for k in range(3)])-Vector([np.interp(max(0, d-.01), L, arr[:, k]) for k in range(3)]); e.normalize()
            u = e.cross(Vector((0, 1, .3))).normalized(); v = e.cross(u); w = min(1, d/tail, (L[-1]-d)/tail); t = 2*math.pi*n*i/m; o.append(q+(u*math.cos(t)+v*math.sin(t))*R0*w)
        return [sweep(o, r, "Rubber", 7)]
    # ---- bay 1: complete suit
    x = BX[0]; wz = 1.350; Y = .205
    ps += move(torso(True, off=1), x, Y, wz)+carriage(x, Y+.165)
    ps += legs((x, Y, wz-.030), [(x-.088, Y, wz-.16), (x-.104, Y-.012, wz-.46), (x-.110, Y+.045, wz-.735)], [(x+.088, Y, wz-.16), (x+.104, Y-.020, wz-.46), (x+.112, Y+.045, wz-.735)], 5)
    for s in (-1, 1): ps += move(rot(boot(s), z=s*5), x+s*.112, Y-.010, F+.002)
    ps += cord((x+.300, .075, 1.885), (x+.150, Y-.215, 1.555), .20, 22)+aim(connector(.012), (x+.150, Y-.215, 1.555), (-1, .35, 0))
    # ---- bay 2: torso rolled forward and turned, right arm hooked over nothing, helmet on the pan, legs sitting
    x = BX[1]
    ap = [[(-.190, 0, .362), (-.262, -.010, .300), (-.275, -.060, .09), (-.225, -.160, -.110)], [(.190, 0, .362), (.268, .0, .310), (.300, .020, .10), (.300, .000, -.165)]]
    t = torso(False, ap, 9, (.25, .8), (30, -20)); rot(t, x=7, about=(0, .165, .56)); rot(t, z=24, about=(0, .165, .56)); ps += move(t, x+.015, .010-.165+.165, 1.600)+carriage(x+.015, .175)
    L_ = [(x-.080, .250, .700), (x-.125, -.030, .800), (x-.135, .020, F+.290)]; Rr = [(x+.080, .250, .690), (x+.155, -.045, .755), (x+.180, .000, F+.290)]
    ps += legs((x, .335, .830), L_, Rr, 11, -48); ps += move(rot(boot(-1), z=-8), x-.135, -.035, F+.002)+move(rot(boot(1), z=16), x+.178, -.055, F+.002)
    ps += cord((x+.300, .075, 1.885), (x+.300, .060, 1.06), .05, 20, tail=.16)+aim(connector(.012), (x+.300, .060, 1.06), (0, -.1, -1))
    # ---- bay 3: empty hanger, cord hanging, log sheet
    x = BX[2]; ps += carriage(x, .24)+[sweep(fillet([(x-.20, .24, 2.02), (x-.13, .24, 2.075), (x, .24, 2.128), (x+.13, .24, 2.075), (x+.20, .24, 2.02)], .04, 5), .011, "SteelRaw", 12)]+[cyl(.018, .045, (x+a, .24, 2.005), 'Z', "Rubber", .004, 14) for a in (-.20, .20)]
    ps += cord((x+.300, .075, 1.885), (x+.270, .080, 1.12), .06, 24, tail=.14)+aim(connector(.012), (x+.270, .080, 1.12), (0, .1, -1))+move(sign("sheet_log", .155, (0, 0, 0)), x-.14, .4475, 1.62)
    ps += move(rot([q for q in helmet_parts()], z=38), x-.075, .205, F+.016)
    c = [((0, .22, .17), (2.5, .64, .345)), ((0, .46, 1.6), (2.5, .08, 3.2)), ((0, .21, 2.77), (2.5, .58, .85))]+[((q, .20, 1.4), (.07, .56, 2.2)) for q in (-1.215, -.405, .405, 1.215)]+[((BX[0], .20, 1.4), (.62, .40, 2.1)), ((BX[1], .08, 1.35), (.62, .55, 2.0))]
    ps = flat(ps); LOCKER_GLASS[:] = [q for q in ps if q.mat == "Glass"]
    return exp("SM_Lock_WallLocker", [q for q in ps if q.mat != "Glass"], col=c)
LOCKER_GLASS = []
def lock_locker_glass():
    """Visors of the two helmets in SM_Lock_WallLocker; same origin."""
    if not LOCKER_GLASS: lock_locker()
    return exp("SM_Lock_WallLockerGlass", LOCKER_GLASS, col=None, nanite=False, ao=False)

def lock_ceil():
    """2.5 x 3.0 ceiling: recessed lamp trough, two decontamination spray lines, service covers, exhaust grille. Lines drop 0.09 m."""
    ps = [box(2.5, 3.0, .03, (0, 0, .255), "PaintDark", .002)]
    for s in (-1, 1): ps += [box(.070, 3.0, .24, (s*1.215, 0, .125), "PaintDark", .008, 3), box(2.36, .060, .20, (0, s*1.470, .140), "PaintDark", .006, 3)]+bolt_line((s*1.205, -1.35, .005), (s*1.205, 1.35, .005), 8, '-Z', .010)
    # lamp trough
    def zpoly(o, t, z, mat, bv=.005, holes=(), **k): return poly(o, t, 'Z', (0, 0, z), mat, bv, 3, holes=holes, **k)
    ps += [zpoly(rect(1.74, .62, ch=.06), .030, .020, "PaintGrey", holes=[rect(1.50, .40, ch=.03)], slice=.10), zpoly(rect(1.58, .47, ch=.04), .024, .008, "PaintDark", .004, holes=[rect(1.48, .38, ch=.025)])]
    ps += [loft([[(x*k, y*q, z) for x, y in rect(1.50, .40)] for k, q, z in ((1.0, 1.0, .03), (1.0, 1.0, .05), (.93, .66, .175), (.90, .60, .176))], "PaintWhite", caps=False, raw=False, bv=0, smooth=30)]
    ps += [box(.65, .215, .012, (sx*.335, 0, .168), "EmisWhite", .004) for sx in (-1, 1)]+[box(.030, .26, .020, (0, 0, .165), "PaintDark", .004)]
    for x in np.linspace(-.66, .66, 9): ps += [sweep([(x, -.195, .022), (x, .195, .022)], .0045, "SteelRaw", 8)]
    for y in (-.10, 0, .10): ps += [sweep([(-.745, y, .013), (.745, y, .013)], .0045, "SteelRaw", 8)]
    ps += bolts([(a, b, .008) for a in np.linspace(-.72, .72, 5) for b in (-.213, .213)], '-Z', .007)
    # covers: long one at +Y, split pair at -Y with the grille
    def cover(cx, cy, w, l, swage=True):
        c = [zpoly(rect(w, l, (cx, cy), ch=.05), .026, .040, "PaintGrey", slice=.10)]
        if swage: c += [zpoly(rect(w-.20, l-.22, (cx, cy), ch=.04), .010, .032, "PaintGrey", .004, slice=.10)]
        for a in (-w/2+.06, w/2-.06):
            for b in (-l/2+.06, l/2-.06): c += [bolt((cx+a, cy+b, .040), '-Z', .010)]
        return c
    ps += cover(0, .945, 2.30, .94)+cover(-.585, -.945, 1.13, .94)
    for k in range(3): ps += [zpoly(slot(1.7, .040, (0, .80+.10*k)), .010, .024, "PaintGrey", .004)]
    gx, gy = .585, -.945; ps += [zpoly(rect(1.13, .94, (gx, gy), ch=.05), .026, .040, "PaintGrey", holes=[rect(.66, .56, (gx, gy), ch=.04)], slice=.10), zpoly(rect(.78, .68, (gx, gy), ch=.05), .016, .026, "PaintDark", .004, holes=[rect(.66, .56, (gx, gy), ch=.04)]), box(.70, .60, .004, (gx, gy, .20), "PlasticBlack", 0)]
    ps += [box(.66, .0035, .060, (gx, gy-.255+.0425*i, .062), "PaintDark", .001, 1, rot=(32, 0, 0)) for i in range(13)]+bolts([(gx+a, gy+b, .026) for a in (-.36, .36) for b in (-.30, 0, .30)]+[(gx+a, gy+b, .040) for a in (-.505, .505) for b in (-.41, .41)], '-Z', .009)
    # spray lines
    for y in (-.415, .415):
        ps += [sweep([(-1.25, y, -.020), (1.25, y, -.020)], .0165, "Stainless", 18)]+[cyl(.023, .034, (x, y, -.020), 'X', "SteelRaw", .003, 6) for x in (-1.247, 1.213)]
        for x in (-.86, .0, .86): ps += [box(.030, .060, .008, (x, y, .014), "SteelDark", .002), sweep(fillet([(x, y-.021, .014), (x, y-.021, -.026), (x, y-.012, -.040), (x, y+.012, -.040), (x, y+.021, -.026), (x, y+.021, .014)], .008, 4), .004, "SteelDark", 8)]
        for x in (-1.05, -.63, -.21, .21, .63, 1.05): ps += [tube(.0235, .016, .030, (x-.015, y, -.020), 'X', "SteelRaw", .002, 20), lathe([(0, 0), (.0095, 0), (.0095, .016), (.0150, .018), (.0150, .032), (.0085, .044), (.0050, .044), (.0040, .036), (0, .036)], (x, y, -.034), '-Z', "Brass", .001, 18), cyl(.0125, .010, (x, y, -.036), '-Z', "Brass", .001, 6)]
    ps += pipe([(-1.02, .415, -.020), (-1.02, .415, .06)], .014, "Stainless", weld=False)+[cyl(.027, .05, (-1.02, .415, -.012), 'Z', "SteelDark", .004, 20), box(.055, .050, .055, (-1.02, .470, .000), "PaintBlue", .006, 3), lamp((0, 0, 0), .006, "Lens")]
    tf(ps[-1], Matrix.Translation((-1.02, .470, -.0275)) @ Matrix.Rotation(math.radians(90), 4, 'X'))
    return exp("SM_Lock_Ceil", ps, col=[((0, 0, .14), (2.5, 3.0, .27))])

def lock_floor():
    """2.5 x 3.0 floor, z = 0 walking surface. Grated drain channel along X at y = 0, tread plates, studded rubber mats at the walls."""
    ps = [poly([(-1.5, -.16), (1.5, -.16), (1.5, -.030), (.205, -.030), (.205, -.10), (.03, -.135), (-.03, -.135), (-.205, -.10), (-.205, -.030), (-1.5, -.030)], 2.5, 'X', (-1.25, 0, 0), "PaintDark", .002)]
    for x in (-.625, .625): ps += grating(1.236, .345, (x, 0, 0), "SteelGalv", .0325, (.0045, .028), .086)
    for s in (-1, 1): ps += [poly([(.180, -.034), (.226, -.034), (.226, 0), (.186, 0), (.186, -.030), (.180, -.030)] if s > 0 else [(-.226, -.034), (-.180, -.034), (-.180, -.030), (-.186, -.030), (-.186, 0), (-.226, 0)], 2.5, 'X', (-1.25, 0, 0), "SteelRaw", .0012)]
    def cs(x, y, z=.0): return [lathe([(.0045, -.002), (.0135, -.0005), (.0145, .0006), (.0105, .0006), (.0060, -.001), (.0045, -.002)], (x, y, z), 'Z', "SteelDark", 0, 14)]
    for s in (-1, 1):
        for x in (-.625, .625):                                                                 # tread plates next to the channel
            ps += [poly(rect(1.243, .630, (x, s*.545), ch=.012), .028, 'Z', (0, 0, -.029), "FloorPlate", .0025, 2, slice=.12)]+[cs(x+a, s*.545+b, -.001) for a in (-.585, 0, .585) for b in (-.28, .28)]
            for i in range(12):
                for j in range(5):
                    if (i in (0, 11) and j in (0, 4)) or (i in (5, 6) and j == 2): continue
                    a = 45 if (i+j) % 2 else -45; ps += [box(.052, .010, .0032, (x-.52+.0945*i, s*.545-.205+.1025*j, .0), "FloorPlate", .0012, 1, rot=(0, 0, a), slice=9)]
            for a in (-.045, .045): ps += [tube(.017, .011, .003, (x+a, s*.545, -.0015), 'Z', "SteelRaw", .0008, 18)]       # lifting-eye sockets
            ps += [poly(slot(.13, .055, (x, s*.545)), .0030, 'Z', (0, 0, -.0010), "SteelRaw", .0008)]
        for x in (-.8335, 0, .8335):                                                            # studded rubber mats
            ps += [box(.826, .620, .026, (x, s*1.182, -.0145), "FloorRubber", .003, 2, slice=.3)]+[lathe([(0, .0), (.0165, 0), (.0135, .0028), (0, .0032)], (x-.372+.0676*i, s*1.182-.264+.066*j, -.0017), 'Z', "FloorRubber", 0, 10) for i in range(12) for j in range(9)]
    for q in flat(ps):
        if q.mat == "FloorRubber" and len(q.me.vertices) < 40 and q.bv == 0: q.raw = True; q.smooth = 181
    # drain bowl under the grating
    ps += [lathe([(.030, 0), (.055, 0), (.055, .010), (.045, .014), (.030, .010), (.030, 0)], (.40, 0, -.137), 'Z', "Stainless", .001, 26), cyl(.031, .004, (.40, 0, -.136), 'Z', "PlasticBlack", 0, 20)]
    return exp("SM_Lock_Floor", ps, col=[((0, 0, -.08), (2.5, 3.0, .16))])

def lock_bench():
    """Changing bench 1.8 x 0.42 x 0.46 with a slatted seat and a wire shelf for boots."""
    ps = []
    for i, y in enumerate((-.150, -.050, .050, .150)): ps += [poly(rect(1.80, .086, (0, y), ch=.008), .026, 'Z', (0, 0, .434), "PlasticGrey", .006, 3, slice=.15)]+[lathe([(0, 0), (.011, 0), (.009, .002), (.005, .002), (.004, -.001), (0, -.001)], (x, y, .4595), 'Z', "SteelRaw", 0, 12) for x in (-.70, .70)]
    for x in (-.70, .70):
        ps += [poly([(-.185, .030), (.185, .030), (.150, .385), (.195, .410), (.195, .434), (-.195, .434), (-.195, .410), (-.150, .385)], .040, 'X', (x-.020, 0, 0), "PaintDark", .006, 3, holes=[[(-.120, .09), (.120, .09), (.098, .345), (-.098, .345)]]), box(.10, .44, .014, (x, 0, .022), "PaintDark", .004), box(.110, .45, .012, (x, 0, .006), "Rubber", .004)]
        ps += bolts([(x+a, b, .029) for a in (-.034, .034) for b in (-.150, .150)], 'Z', .009)+[poly([(-.05, .435), (.05, .435), (.02, .36), (-.02, .36)][::-1], .008, 'Y', (x, -.004, 0), "PaintDark", .002)]
    for y in (-.165, .165): ps += [beam(1.44, .045, .028, .004, .004, 'X', (0, y, .409), "PaintDark", 'C')]
    for y in np.linspace(-.120, .120, 6): ps += [sweep([(-.70, y, .165), (.70, y, .165)], .0045, "SteelGalv", 8)]
    for x in (-.45, 0, .45): ps += [sweep([(x, -.135, .158), (x, .135, .158)], .0055, "SteelGalv", 8)]
    ps += [sweep(fillet([(-.695, y, .185), (.695, y, .185)], .01), .008, "SteelGalv", 10) for y in (-.140, .140)]
    # undersuit left hanging over the front edge
    path = [(.150-.02*i, .4640) for i in range(17)]+[(-.170-.022*math.sin(t), .4430+.0215*math.cos(t)) for t in np.linspace(.2, math.pi/2, 6)]+[(-.1925-.0015*i, .4430-.0150*i) for i in range(1, 19)]
    def cloth(w, x0, pth, k, side=1):
        nu = 34; top = []; m = len(pth)
        for off in (0, 1):
            g = []
            for j, (y, z) in enumerate(pth):
                h = max(0, (j-16)/(m-16)); T = (pth[min(j+1, m-1)][0]-pth[max(0, j-1)][0], pth[min(j+1, m-1)][1]-pth[max(0, j-1)][1]); L = math.hypot(*T); nn = (T[1]/L, -T[0]/L)
                r = []
                for i in range(nu+1):
                    u = i/nu; ww = w*(1-.16*h+.05*noise.noise(Vector((j*.12, k, 0)))); f = (.5+.5*math.sin(u*17+k+1.6*noise.noise(Vector((u*2, j*.10, k)))))*(.004+.020*h)+(.5+.5*noise.noise(Vector((u*5, j*.22, k+7))))*.007*(1-.4*h)
                    f += .0045*off; r.append(Vector((x0+(u-.5)*ww+.02*h*math.sin(k), y+nn[0]*f, z+nn[1]*f)))
                g.append(r)
            top.append(g)
        bm = bmesh.new(); V = [[[bm.verts.new(q) for q in r] for r in g] for g in top]
        for o, g in enumerate(V):
            for j in range(m-1):
                for i in range(nu): bm.faces.new((g[j][i], g[j][i+1], g[j+1][i+1], g[j+1][i]))
        A, B = V
        for j in range(m-1): bm.faces.new((A[j][0], A[j+1][0], B[j+1][0], B[j][0])); bm.faces.new((A[j][nu], A[j+1][nu], B[j+1][nu], B[j][nu]))
        for i in range(nu): bm.faces.new((A[0][i], A[0][i+1], B[0][i+1], B[0][i])); bm.faces.new((A[-1][i], A[-1][i+1], B[-1][i+1], B[-1][i]))
        return Part(_me(bm), "Fabric", 0, raw=True, smooth=181)
    ps += [cloth(.34, -.42, path, 1.0), cloth(.13, -.30, [(y-.004 if j > 16 else y, z+.0075) for j, (y, z) in enumerate(path[3:-5])], 4.0)]
    return exp("SM_Lock_Bench", ps, col=[((0, 0, .23), (1.80, .42, .46))], ao_dist=.15)

def lock_arch():
    """Walk-through decontamination gantry. Clear 1.50 x 2.20, outer 2.16 x 2.62, 0.62 deep; supply riser to z = 3.2."""
    ps = []; OP = [(-.75, 0), (-.75, 1.93), (-.48, 2.20), (.48, 2.20), (.75, 1.93), (.75, 0)]
    def off(d): c = d*.41; return [(-.75-d, 0), (-.75-d, 1.93+c), (-.48-c, 2.20+d), (.48+c, 2.20+d), (.75+d, 1.93+c), (.75+d, 0)]
    def portal(d0, d1, y0, y1, mat, bv=.006, z0=0): a, b = off(d0), off(d1); return poly(a+b[::-1], y1-y0, 'Y', (0, y0, z0), mat, bv, 3, slice=.055 if mat == "PaintGrey" else .12)
    for s in (-1, 1):
        q = [portal(.005, .300, -.225, -.190, "PaintGrey", .007), portal(.0, .040, -.245, -.180, "PaintAccent", .007), portal(.255, .315, -.240, -.180, "PaintDark", .007)]
        # pressed fields and bolts on the portal plate
        for sx in (-1, 1):
            q += [poly(rect(.150, .62, (sx*.8975, 1.52), ch=.025), .010, 'Y', (0, -.233, 0), "PaintGrey", .004, 3)]+[poly(rect(.150, .62, (sx*.8975, .74), ch=.025), .010, 'Y', (0, -.233, 0), "PaintGrey", .004, 3)]
            q += bolts([(sx*x, -.225, z) for x in (.820, .975) for z in (.37, 1.13, 1.88)], '-Y', .009)
        q += bolts([(x, -.225, 2.35) for x in (-.40, -.20, 0, .20, .40)], '-Y', .010)
        ps += q if s < 0 else mirror(q, 'Y')
    # inner liner and outer casing
    ps += [portal(.070, .090, -.192, .192, "PaintDark", .004), portal(.270, .292, -.192, .192, "PaintDark", .004)]
    # spray hoops with nozzles aimed at the walker
    def along(o, k): 
        L = [0]; out = []
        for a, b in zip(o, o[1:]): L.append(L[-1]+math.dist(a, b))
        for i in range(k):
            t = L[-1]*(i+.5)/k; j = max(q for q in range(len(o)-1) if L[q] <= t); a, b = o[j], o[j+1]; f = (t-L[j])/(L[j+1]-L[j]); out.append(((a[0]+(b[0]-a[0])*f, a[1]+(b[1]-a[1])*f), ((b[1]-a[1])/math.dist(a, b), -(b[0]-a[0])/math.dist(a, b))))
        return out
    hp = off(.047); hp[0] = (hp[0][0], .10); hp[-1] = (hp[-1][0], .10)
    for y in (-.105, .105):
        ps += [sweep(fillet([(a, y, b) for a, b in hp], .07, 6), .0165, "Stainless", 16)]+[cyl(.022, .030, (a, y, .085), 'Z', "SteelRaw", .003, 6) for a in (hp[0][0], hp[-1][0])]
        for (px, pz), (nx, nz) in along(hp, 13):
            ps += aim([lathe([(0, -.022), (.021, -.022), (.021, .012), (.012, .016), (.012, .024), (.0165, .026), (.0165, .036), (.008, .044), (0, .040)], (0, 0, 0), 'Z', "Brass", .001, 18)], (px, y, pz), (nx, 0, nz))
        for (px, pz), (nx, nz) in along(hp, 8): ps += aim([box(.030, .050, .012, (0, 0, -.026), "SteelDark", .002)], (px, y, pz), (nx, 0, nz))
    # lamp bars in the liner
    for s in (-1, 1): ps += [box(.018, .060, .90, (s*.813, 0, 1.30), "PaintDark", .004), box(.012, .038, .84, (s*.802, 0, 1.30), "EmisWhite", .004)]+[box(.022, .066, .012, (s*.807, 0, 1.30+k), "SteelRaw", .002) for k in (-.43, -.215, 0, .215, .43)]
    # feet with anchor bolts and drip channel
    for s in (-1, 1):
        ps += [box(.36, .62, .020, (s*.930, 0, .010), "PaintDark", .004), box(.34, .47, .14, (s*.925, 0, .085), "PaintDark", .012, 3)]+bolts([(s*.930+a, b, .020) for a in (-.14, .14) for b in (-.275, .275)], 'Z', .014)
    ps += [tf([poly(rect(.30, .74, (0, z), ch=.035), .014, 'Y', (0, -.014, 0), "PaintGrey", .004, 3), poly(rect(.18, .50, (0, z), ch=.025), .008, 'Y', (0, -.021, 0), "PaintGrey", .003, 3)]+[qturn((a, -.014, z+b), .010) for a in (-.125, .125) for b in (-.33, .33)], Matrix.Translation((-1.042, 0, 0)) @ Matrix.Rotation(math.radians(-90), 4, 'Z')) for z in (.62, 1.44)]
    ps += [tf([poly(rect(.30, .62, (0, .60), ch=.035), .014, 'Y', (0, -.014, 0), "PaintGrey", .004, 3)]+[qturn((a, -.014, .60+b), .010) for a in (-.125, .125) for b in (-.27, .27)], Matrix.Translation((1.042, 0, 0)) @ Matrix.Rotation(math.radians(90), 4, 'Z'))]
    # valve station on the outside of the right post, hose feed, riser to the ceiling
    x = 1.055; ps += [box(.10, .28, .46, (x+.028, 0, 1.25), "PaintGreen", .008, 3), box(.012, .24, .42, (x+.080, 0, 1.25), "PaintGreen", .004)]+[tf([lamp((0, 0, 0), .011, m)], Matrix.Translation((x+.086, y, 1.38)) @ Matrix.Rotation(math.radians(90), 4, 'Z')) for y, m in ((-.06, "EmisGreen"), (.0, "Lens"), (.06, "Lens"))]
    ps += handwheel(.065, (x+.150, 0, 1.18), 'X', "PaintBlue", 5)+pipe([(x+.03, .07, 1.48), (x+.03, .07, 2.50), (.62, .07, 2.50)], .020, "Stainless", bend=1.6)
    for y in (-.105, .105): ps += pipe([(.62 if y > 0 else .40, y, 2.50), (.62 if y > 0 else .40, y, 2.24)], .014, "Stainless", weld=False)
    ps += pipe([(.62, .07, 2.50), (.30, .07, 2.50), (.30, .07, 3.20)], .020, "Stainless", bend=1.6)+pipe([(.40, .07, 2.50), (.40, -.105, 2.50)], .014, "Stainless", weld=False)+flange(.022, (.30, .07, 2.86), 'Z', "SteelRaw", .012, 6)+[lathe([(.021, 0), (.060, 0), (.060, .010), (.030, .022), (.021, .022), (.021, 0)], (.30, .07, 3.20), '-Z', "SteelDark", .002, 28)]
    # header box: warning beacon and rules
    ps += [box(.92, .30, .10, (-.10, 0, 2.565), "PaintDark", .010, 3)]+beacon((-.46, 0, 2.615), .040, "EmisAmber", 'Z')
    ps += [sign(n_, .095, (sx*.8975, -.233, 1.62)) for n_, sx in (("m_goggles", -1), ("m_gloves", 1))]+[sign("w_slip", .095, (-.8975, -.233, 1.44))]
    return exp("SM_Lock_DeconArch", ps, col=[((s*.915, 0, 1.25), (.33, .50, 2.5)) for s in (-1, 1)]+[((0, 0, 2.42), (2.16, .50, .40))]+[((s*.70, 0, 2.15), (.36, .50, .10), (0, s*45, 0)) for s in (-1, 1)])

def lock_panel():
    """Lock control panel 0.45 x 0.60 x 0.13. Back at y = 0, origin at the centre."""
    ps = [poly(rect(.47, .62, ch=.030), .014, 'Y', (0, -.014, 0), "PaintDark", .004, 2), poly(rect(.45, .60, ch=.026), .085, 'Y', (0, -.095, 0), "PaintGreen", .008, 3), poly(rect(.415, .565, ch=.020), .009, 'Y', (0, -.103, 0), "PaintGrey", .003, 2, slice=.06)]; Y = -.103
    ps += bolts([(a, Y, b) for a in (-.190, .190) for b in (-.265, .265)], '-Y', .007)+[hinge((-.232, -.070, z), .10, .008, "SteelDark") for z in (-.17, .17)]
    # screen in a hooded bezel
    ps += [poly(rect(.262, .186, (-.052, .155), ch=.014), .020, 'Y', (0, Y-.020, 0), "PlasticBlack", .004, 2, holes=[rect(.226, .150, (-.052, .155), ch=.006)]), screen(.224, .148, (-.052, Y-.003, .155), "doors"), box(.270, .030, .010, (-.052, Y-.014, .253), "PlasticBlack", .003)]
    # lamps column with tags
    for i, m in enumerate(("EmisRed", "EmisAmber", "Lens", "Lens")): ps += [lamp((.120, Y, .222-.045*i), .010, m), box(.040, .003, .015, (.165, Y-.001, .222-.045*i), "SteelRaw", .0008)]
    # lock lever: slotted quadrant and forged handle
    lx, lz = .120, -.105
    ps += [poly(rect(.130, .270, (lx, lz), ch=.022), .012, 'Y', (0, Y-.012, 0), "PaintDark", .004, 2), poly(slot(.200, .030, (0, 0)), .003, 'Y', (0, 0, 0), "PlasticBlack", .0008).rot(0, 90, 0).move(lx, Y-.0145, lz)]
    ps += bolts([(lx+a, Y-.012, lz+b) for a in (-.048, .048) for b in (-.115, .115)], '-Y', .006)+[cyl(.027, .020, (lx, Y-.014, lz-.005), '-Y', "SteelDark", .003, 28)]
    v = Vector((0, -.120, .090)); b0 = Vector((lx, Y-.018, lz)); ps += [sweep([b0, b0+v*.55, b0+v], .0105, "SteelRaw", 14)]+aim([lathe([(0, 0), (.013, 0), (.019, .008), (.0165, .030), (.0185, .055), (.0175, .078), (.010, .088), (0, .089)], (0, 0, 0), 'Z', "PaintRed", .001, 24)], b0+v*.80, v)
    for a in (-.034, .034): ps += [poly([(Y-.012, lz-.055), (Y-.012, lz+.050), (Y-.036, lz+.035), (Y-.044, lz-.004), (Y-.036, lz-.040)], .006, 'X', (lx+a-.003, 0, 0), "SteelDark", .0015)]
    # push buttons, guarded main button, key switch
    for i, m in enumerate(("PlasticBlack", "PlasticBlack")): ps += [button((-.165+.062*i, Y, -.010), .013, m), box(.044, .003, .014, (-.165+.062*i, Y-.001, .025), "SteelRaw", .0008)]
    ps += [lathe([(.030, 0), (.043, 0), (.043, .006), (.036, .020), (.030, .020), (.030, 0)], (-.118, Y, -.115), '-Y', "PaintAccent", .002, 32), lathe([(0, 0), (.027, 0), (.029, .012), (.024, .022), (0, .025)], (-.118, Y, -.115), '-Y', "PaintRed", .002, 28)]
    ps += [cyl(.013, .008, (-.035, Y, -.010), '-Y', "SteelRaw", .002, 24), mark(.003, .003, .012, (-.035, Y-.0085, -.010)), box(.022, .012, .005, (-.035, Y-.014, -.010), "Brass", .001, rot=(0, 90, 0))]
    ps += [box(.170, .003, .046, (-.098, Y-.001, -.205), "SteelRaw", .001)]+move(sign("KEEP_CLEAR", .160, (0, 0, 0), False), -.098, Y+.0008, -.205)
    # cable entry
    for x in (-.12, -.05): ps += [gland((x, -.050, .300), 'Z', .012)]+pipe([(x, -.050, .31), (x, -.050, .375), (x, .004, .40)], .010, "SteelGalv", weld=False)
    return exp("SM_Lock_Panel", ps, col='box', ao_dist=.10)

# ------------------------------------------------------------------ dispatch
OBJ = {}
def place(name, x=0, y=0, z=0, rz=0):
    o = OBJ[name].copy(); o.location = (x, y, z); o.rotation_euler.z = math.radians(rz); bpy.context.scene.collection.objects.link(o); return o

def pv_door():
    fs = [OBJ[k] for k in ("SM_Door_Frame", "SM_Door_LeafL", "SM_Door_LeafR") if k in OBJ]
    if len(fs) < 3: return
    st = [place("SM_Door_Status", 0, -.223, 2.40), place("SM_Door_Status", 0, .223, 2.40, 180)] if "SM_Door_Status" in OBJ else []
    fg = figure(-1.55, -.5); L = [((-1.6, -3.0, 3.2), 90, (1, .95, .88), .6), ((2.6, -2.0, 1.6), 30, (.7, .85, 1), 1.0), ((0, 2.5, 3), 50, (1, 1, 1), .8)]
    shot("doorlock_door", (.65, -3.4, 1.6), (-.12, 0, 1.34), fs+st+[fg], 50, (1000, 1100), lights=L, ambient=.12)
    shot("doorlock_door_close", (.35, -1.25, 1.55), (.05, 0, 1.35), fs+st, 62, lights=L, ambient=.12)
    shot("doorlock_door_head", (-.55, -1.5, 1.75), (-.25, 0, 2.3), fs+st, 62, lights=L, ambient=.12)
    OBJ["SM_Door_LeafL"].location.x = -.60; OBJ["SM_Door_LeafR"].location.x = .60
    shot("doorlock_door_back", (-1.0, 3.3, 1.6), (0, 0, 1.3), fs+st, 50, (1000, 1100), lights=[(( 1.6, 3.0, 3.2), 90, (1, .95, .88), .6), ((-2.6, 2.0, 1.6), 30, (.7, .85, 1), 1.0), ((0, -2.5, 3), 50, (1, 1, 1), .8)], ambient=.12)
    OBJ["SM_Door_LeafL"].location.x = OBJ["SM_Door_LeafR"].location.x = 0

def pv_doorsign():
    fs = [OBJ[k] for k in ("SM_Door_Frame", "SM_Sign_Door_F")]; shot("doorlock_doorsign", (.35, -1.5, 2.0), (0, -.25, 2.50), fs, 45, (1100, 700), ambient=.12)
def pv_hatch():
    if not all(k in OBJ for k in ("SM_Hatch_Frame", "SM_Hatch_Leaf")): return
    f, l = OBJ["SM_Hatch_Frame"], OBJ["SM_Hatch_Leaf"]; l.location.x = -.5; fg = figure(1.1, -.1)
    L = [((-1.4, -2.6, 2.9), 60, (1, .95, .88), .5), ((2.4, -1.8, 1.4), 22, (.7, .85, 1), 1.0), ((0, 2.5, 3), 40, (1, 1, 1), .8)]
    shot("doorlock_hatch", (.55, -2.7, 1.55), (.12, 0, 1.06), [f, l, fg], 48, (1000, 1100), lights=L, ambient=.12)
    shot("doorlock_hatch_close", (-.35, -1.0, 1.45), (.05, 0, 1.1), [f, l], 62, lights=L, ambient=.12)
    l.rotation_euler.z = math.radians(-80)
    shot("doorlock_hatch_open", (1.4, -2.2, 1.6), (-.2, 0, 1.0), [f, l], 55, (1000, 1100), lights=L, ambient=.12); l.rotation_euler.z = 0

def pv_outer():
    o = OBJ.get("SM_Lock_OuterHatch")
    if not o: return
    fg = figure(3.35, -.5); L = [((-1.8, -3.2, 3.0), 110, (1, .95, .88), .5), ((3.0, -2.2, 1.6), 40, (.7, .85, 1), .8), ((0, -1.2, 3.1), 25, (1, 1, 1), .5)]
    shot("doorlock_outer", (.5, -4.7, 1.65), (0, 0, 1.55), [o, fg], 72, (1500, 850), lights=L, ambient=.10)
    shot("doorlock_outer_close", (.55, -1.55, 1.6), (-.15, 0, 1.45), [o], 70, lights=L, ambient=.10)
    shot("doorlock_outer_right", (1.7, -1.5, 1.6), (2.0, 0, 1.42), [o], 66, lights=L, ambient=.10)
    shot("doorlock_outer_left", (-2.0, -1.7, 1.55), (-1.9, 0, 1.2), [o], 70, lights=L, ambient=.10)

def pv_props():
    X = {"SM_Prop_Helmet": -.42, "SM_Prop_Boots": 0, "SM_Prop_Umbilical": .55}; fs = []
    for k, x in X.items():
        if k in OBJ: OBJ[k].location.x = x; fs.append(OBJ[k])
    L = [((-1.0, -1.5, 1.5), 22, (1, .95, .88), .3), ((1.6, -1.0, .8), 7, (.7, .85, 1), .5), ((0, 1.4, 1.3), 16, (1, 1, 1), .4)]
    shot("doorlock_props", (.15, -1.55, .75), (.10, 0, .13), fs, 50, lights=L, ambient=.12)
    if "SM_Prop_Helmet" in OBJ: shot("doorlock_helmet", (-.68, -.66, .36), (-.42, 0, .19), [OBJ["SM_Prop_Helmet"]], 40, (900, 800), lights=L, ambient=.12)
    if "SM_Prop_Umbilical" in OBJ: shot("doorlock_umbilical", (.55, -.75, .55), (.55, 0, .05), [OBJ["SM_Prop_Umbilical"]], 45, (900, 700), lights=L, ambient=.12)
    if "SM_Prop_Boots" in OBJ: shot("doorlock_boots", (.45, -.65, .45), (0, 0, .13), [OBJ["SM_Prop_Boots"]], 40, (900, 800), lights=L, ambient=.12)
    for o in fs: o.location.x = 0

def _std(o, cam, tgt, fov=60, res=(1100, 900), e=1.0, name=None, extra=(), amb=.12):
    if o is None: return
    c = Vector(tgt); L = [((c.x-1.6, -2.9, 2.9), 75*e, (1, .95, .88), .6), ((c.x+2.4, -2.0, 1.4), 28*e, (.7, .85, 1), .9), ((c.x, 2.4, 3.0), 40*e, (1, 1, 1), .8)]
    shot(name, cam, tgt, [o, *extra], fov, res, lights=L, ambient=amb)
def pv_wall():
    o = OBJ.get("SM_Lock_WallA"); fg = figure(1.55, -.45)
    _std(o, (.5, -3.0, 1.65), (.05, 0, 1.6), 66, name="doorlock_walla", extra=[fg]); _std(o, (.45, -1.15, 1.65), (.65, 0, 1.55), 62, name="doorlock_walla_close")
def pv_locker():
    o = OBJ.get("SM_Lock_WallLocker"); gl = [OBJ[k] for k in ("SM_Lock_WallLockerGlass",) if k in OBJ]; fg = figure(1.60, -.45)
    _std(o, (.35, -3.1, 1.65), (.05, 0, 1.55), 66, name="doorlock_locker", extra=[fg, *gl]); _std(o, (-.55, -1.35, 1.70), (-.55, .1, 1.45), 66, name="doorlock_locker_close", extra=gl)
    _std(o, (.45, -1.45, 1.55), (.25, .1, .95), 70, name="doorlock_locker_mid", extra=gl)
def pv_room():
    c, f = OBJ.get("SM_Lock_Ceil"), OBJ.get("SM_Lock_Floor")
    if c: c.location.z = 3.2; shot("doorlock_ceil", (.9, -1.7, 1.5), (0, .1, 3.2), [c], 75, lights=[((-1.2, -1.2, 1.4), 26, (1, .95, .88), .8), ((1.6, 1.2, 1.2), 14, (.7, .85, 1), .9)], ambient=.25, floor=False); c.location.z = 0
    if f: shot("doorlock_floor", (.9, -1.55, 1.45), (0, .25, 0), [f], 66, lights=[((-1.2, 1.6, 2.0), 40, (1, .95, .88), .6), ((1.8, -.8, 1.6), 14, (.7, .85, 1), .9)], ambient=.15, floor=False)
def pv_gear():
    o = OBJ.get("SM_Lock_DeconArch"); fg = figure(0, .05)
    if o: _std(o, (1.5, -3.0, 1.6), (.05, 0, 1.4), 58, (1000, 1150), name="doorlock_arch", extra=[fg]); _std(o, (.30, -1.3, 1.6), (.75, .1, 1.45), 62, name="doorlock_arch_close")
    o = OBJ.get("SM_Lock_Bench")
    if o: shot("doorlock_bench", (.9, -1.5, 1.0), (0, 0, .24), [o], 58, lights=[((-1.2, -1.5, 1.8), 30, (1, .95, .88), .4), ((1.6, -.8, .9), 9, (.7, .85, 1), .7), ((0, 1.5, 1.6), 18, (1, 1, 1), .5)], ambient=.12)
    o = OBJ.get("SM_Lock_Panel")
    if o: shot("doorlock_panel", (.32, -.85, .12), (0, 0, .02), [o], 45, (900, 1000), lights=[((-.7, -1.1, .9), 11, (1, .95, .88), .3), ((1.0, -.8, .1), 4, (.7, .85, 1), .5), ((0, .5, 1.2), 6, (1, 1, 1), .4)], ambient=.15, floor=False)

def pv_assembly():
    """Two bays of the crew lock with the outer hatch at the end."""
    g = lambda *a: fs.append(place(*a)); fs = []; g("SM_Lock_OuterHatch", 0, 0, 0)
    g("SM_Lock_WallLocker", -3, -1.25, 0, 90); g("SM_Lock_WallLockerGlass", -3, -1.25, 0, 90); g("SM_Lock_WallA", -3, -3.75, 0, 90); g("SM_Lock_WallA", 3, -1.25, 0, -90); g("SM_Lock_WallLocker", 3, -3.75, 0, -90); g("SM_Lock_WallLockerGlass", 3, -3.75, 0, -90)
    for x in (-1.5, 1.5):
        for y in (-1.25, -3.75, -6.25): g("SM_Lock_Floor", x, y, 0, 90); g("SM_Lock_Ceil", x, y, 3.2, 90)
    g("SM_Lock_Bench", -1.55, -3.2, 0, 90); g("SM_Lock_DeconArch", .55, -3.0, 0); g("SM_Prop_Helmet", -1.60, -2.75, .46, 70); g("SM_Prop_Boots", -1.15, -3.55, 0, 60); g("SM_Prop_Umbilical", -.75, -1.5, 0, 0); g("SM_Lock_Panel", -2.955, -4.85+1.6, 1.45, 90)
    L = [((-1.5, -3.75, 3.0), 45, (.85, .93, 1), .9), ((1.5, -1.25, 3.0), 45, (.85, .93, 1), .9), ((1.0, -6.0, 2.6), 40, (1, .9, .8), .8)]
    shot("doorlock_assembly", (-.35, -6.6, 1.65), (.05, 0, 1.45), fs, 78, (1600, 900), 96, lights=L, ambient=.03, floor=False)
    shot("doorlock_assembly_side", (1.9, -4.6, 1.65), (-3, -2.2, 1.35), fs, 78, (1600, 900), 96, lights=L, ambient=.03, floor=False)
    for o in fs: bpy.data.objects.remove(o)

KIT = {"SM_Door_Frame": door_frame, "SM_Door_LeafL": lambda: _leaf(-1), "SM_Door_LeafR": lambda: _leaf(1), "SM_Door_Status": door_status,
       **{"SM_Sign_Door_"+k: (lambda k=k: door_sign(k)) for k in DOOR_SIGNS},
       "SM_Hatch_Frame": hatch_frame, "SM_Hatch_Leaf": hatch_leaf, "SM_Lock_OuterHatch": outer_hatch,
       "SM_Prop_Helmet": prop_helmet, "SM_Prop_Boots": prop_boots, "SM_Prop_Umbilical": prop_umbilical,
       "SM_Lock_WallA": lock_wall_a, "SM_Lock_WallLocker": lock_locker, "SM_Lock_WallLockerGlass": lock_locker_glass, "SM_Lock_Ceil": lock_ceil, "SM_Lock_Floor": lock_floor,
       "SM_Lock_Bench": lock_bench, "SM_Lock_DeconArch": lock_arch, "SM_Lock_Panel": lock_panel}
GROUPS = {"doorsign": (["SM_Door_Frame", "SM_Sign_Door_F"], pv_doorsign), "door": (["SM_Door_Frame", "SM_Door_LeafL", "SM_Door_LeafR", "SM_Door_Status"], pv_door), "hatch": (["SM_Hatch_Frame", "SM_Hatch_Leaf"], pv_hatch), "outer": (["SM_Lock_OuterHatch"], pv_outer),
          "props": (["SM_Prop_Helmet", "SM_Prop_Boots", "SM_Prop_Umbilical"], pv_props),
          "wall": (["SM_Lock_WallA"], pv_wall), "locker": (["SM_Lock_WallLocker", "SM_Lock_WallLockerGlass"], pv_locker), "room": (["SM_Lock_Ceil", "SM_Lock_Floor"], pv_room),
          "gear": (["SM_Lock_DeconArch", "SM_Lock_Bench", "SM_Lock_Panel"], pv_gear),
          "assembly": ([k for k in KIT if k.startswith(("SM_Lock", "SM_Prop"))], pv_assembly)}

if __name__ == "__main__":
    av = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []; noshot = "noshot" in av; prof = "prof" in av; av = [a for a in av if a not in ("noshot", "prof")]
    if prof:                                                             # triangle count per source line group
        import collections, inspect; cnt = collections.Counter(); _f = hs._finish_part; _i = Part.__init__; tag = {}
        def ini(s_, me, *a, **k):
            _i(s_, me, *a, **k); fr_ = [f for f in inspect.stack(0)[1:9] if f.filename.endswith("doorlock.py")]; tag[me.name] = "/".join(str(f.lineno) for f in fr_[:3])
        def fin(p_, *a):
            m = _f(p_, *a); cnt[tag.get(p_.me.name, p_.me.name)] += sum(len(q.vertices)-2 for q in m.polygons); return m
        Part.__init__ = ini; hs._finish_part = fin; import atexit; atexit.register(lambda: [print(v, k) for k, v in cnt.most_common(22)])
    todo = []; pv = []
    for a in av or [g for g in GROUPS]:
        if a in GROUPS: todo += GROUPS[a][0]; pv.append(GROUPS[a][1])
        elif a in KIT: todo.append(a)
        else: raise SystemExit(f"unknown asset/group {a}")
    for k in dict.fromkeys(todo): seed(abs(sum(map(ord, k)))); OBJ[k] = KIT[k]()
    if not noshot:
        for f in dict.fromkeys(pv): f()
