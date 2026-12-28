"""Spine corridor kit. Bay = 2.5 m along X, corridor axis at y = 0, inner half-width 1.6, floor z = 0, height 3.1.
Wall modules: origin at bay centre on the floor, back of wall at y = +1.95 (Blender), front faces -Y. In the level the
opposite wall is the same mesh turned 180 degrees.

Section shared by every wall: plinth (0-0.50, footlight), leaning service panels (0.54-1.60), recessed conduit channel
(1.66-2.02), cowl (2.04-2.66) that follows the haunch of the portal frame up to the open-services ceiling.
Run: python Tools/bl.py Art/kits/spine.py [WallA FloorB ... | view]      (no names = everything)"""
import sys
import hs
from hs import *
from mathutils import noise as mn
reset(11)
B = 2.5; W = B-.34; Y0 = 1.95; LEAN = 7; HAUNCH = 34

_sweep0 = hs.sweep
def sweep(pts, r, mat="SteelRaw", n=16, radii=None, caps=True):
    """Toolkit sweep with extra rings on straight runs, so the edge-wear mask of the end caps does not bleed along the pipe."""
    if radii is None:
        P = [Vector(p) for p in pts]; o = [P[0]]; m = len(P)-2
        for i, (a, b) in enumerate(zip(P, P[1:])):
            L = (b-a).length; c = []
            if L > .08 and i == 0: c.append(.032)
            if L > .45: k = int(L/.30); c += [L*j/k for j in range(1, k)]
            if L > .08 and i == m: c.append(L-.032)
            o += [a.lerp(b, t/L) for t in sorted(c)]+[b]
        pts = o
    return _sweep0(pts, r, mat, n, radii, caps)
hs.sweep = sweep
def fillet(pts, r, n=8):
    """Round the corners of a 3D polyline (local fix: Vector.slerp returns unit vectors, so the arc must be scaled by its radius)."""
    P = [Vector(p) for p in pts]; out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a-b), (c-b); lu, lv = u.length, v.length; u.normalize(); v.normalize(); ang = u.angle(v, math.pi)
        if ang > math.pi-.01: out.append(b); continue
        d = min(r/math.tan(ang/2), lu*.49, lv*.49); rr = d*math.tan(ang/2); ctr = b+(u+v).normalized()*(rr/math.sin(ang/2))
        s, e = (b+u*d-ctr).normalized(), (b+v*d-ctr).normalized()
        for i in range(n+1): out.append(ctr+s.slerp(e, i/n)*rr)
    out.append(P[-1]); return out
hs.fillet = fillet
_fin0 = hs._finish_part
def _finish(p, slot_i, pid):
    """Small hardware (under 11 cm) keeps its silhouette but skips the rim slicing, and hairline bevels use one segment. Without
    slices the 2 cm minimum wear falloff would paint such parts bare all over, so their mask is halved instead."""
    if p.raw:
        if p.uv: p = p.copy(); p.smooth = 75                                                                 # sweeps: only the end caps may count as worn edges
        return _fin0(p, slot_i, pid)
    if "worn" in p.me: return _worn(p, slot_i, pid)
    q = p.copy(); C = [v.co for v in p.me.vertices]; big = max(max(c[k] for c in C)-min(c[k] for c in C) for k in range(3))
    if p.bv < .0031: q.seg = 1
    if p.bv < .0011 and min(max(c[k] for c in C)-min(c[k] for c in C) for k in range(3)) < .0065: q.bv = 0              # grating bars, clips: a sub-millimetre bevel is never resolved
    small = big < .11 and p.slice < 5
    if small: q.slice = 9
    me = _fin0(q, slot_i, pid)
    if small:
        a = me.attributes["wear"].data; w = np.empty(len(a), np.float32); a.foreach_get("value", w); a.foreach_set("value", w*.5)
    elif p.mat.startswith("Paint") and p.bv >= .004:                                                        # an evenly bare rim reads as a drawn line: some 30 cm stretches keep most of their paint
        a = me.attributes["wear"].data; w = np.empty(len(a), np.float32); a.foreach_get("value", w)
        for i, v in enumerate(me.vertices):
            if w[i] > .05: c = v.co*3.1+Vector((pid*37, 0, pid*11)); w[i] *= .62+.38*_ss(-.22, .30, mn.noise(c)+.45*mn.noise(c*3.3))
        a.foreach_set("value", w)
    return me
hs._finish_part = _finish
def _ss(a, b, x): t = min(1, max(0, (x-a)/(b-a))); return t*t*(3-2*t)
PROF = [(1.40, 0), (1.93, 0), (1.93, .50), (1.60, .50), (1.505, .43), (1.505, .19), (1.40, .125)]           # plinth section (y, z)
WORN = {3: .40, 4: .48, 6: .64}                                                                            # corner of the section -> share of its length that is bare: ledge, knee, toe (carts and boots)
def _worn(p, slot_i, pid):
    """Finish of the long kick plinths. The toolkit mask is full strength along the whole length of an edge, which gave every bay two
    parallel bands of bare steel; here the bare share follows noise along the edge: clean stretches, single chips, scraped-off runs.
    Fine rings along the edge and 28 mm either side of it keep the chips from smearing into the faces."""
    ob = bpy.data.objects.new("t", p.me); bpy.context.scene.collection.objects.link(ob); m = ob.modifiers.new("bv", 'BEVEL'); m.width, m.segments, m.limit_method = p.bv, p.seg, 'ANGLE'
    m.angle_limit = math.radians(p.smooth); m.use_clamp_overlap = True; bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(ob)
    bm = bmesh.new(); bm.from_mesh(me); n = len(PROF); xs = [v.co.x for v in bm.verts]; x0, x1 = min(xs), max(xs); sd = p.me["worn"]
    for k in WORN:
        c = Vector((0, *PROF[k]))
        for j in (k-1, (k+1) % n):
            t = (Vector((0, *PROF[j]))-c).normalized(); no = Vector((0, -t.z, t.y))
            for d in (.0145, .028):
                fs = [f for f in bm.faces if abs(f.normal.dot(no)) > .999 and abs((f.calc_center_median()-c).dot(no)) < .001]
                bmesh.ops.bisect_plane(bm, geom=list({v for f in fs for v in f.verts})+list({e for f in fs for e in f.edges})+fs, dist=1e-5, plane_co=c+t*d, plane_no=t)
    k = int((x1-x0)/.027)
    for i in range(1, k): bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], dist=1e-5, plane_co=(x0+(x1-x0)*i/k, 0, 0), plane_no=(1, 0, 0))
    uvl = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap"); off = Vector((R(0, 5), R(0, 5)))
    for f in bm.faces:
        q = f.normal; ax = max(range(3), key=lambda k: abs(q[k])); a, b = ((1, 2), (0, 2), (0, 1))[ax]; f.material_index = slot_i; f.smooth = True
        for l in f.loops: l[uvl].uv = (l.vert.co[a]+off.x, l.vert.co[b]+off.y)
    bm.to_mesh(me); bm.free(); w = np.zeros(len(me.vertices), np.float32)
    for k, share in WORN.items():
        def nv(x): return mn.noise(Vector((x*2.6, k*7.3, sd)))+.75*mn.noise(Vector((x*8.5, k*3.1, sd+5)))+.45*mn.noise(Vector((x*21, k*9.7, sd+9)))
        T = float(np.quantile([nv(x0+(x1-x0)*i/400) for i in range(401)], 1-share)); c = PROF[k]
        for i, v in enumerate(me.vertices):
            d = math.hypot(v.co.y-c[0], v.co.z-c[1])
            if d > .034: continue
            b = .04+.90*_ss(T-.16, T+.20, nv(v.co.x)); w[i] = max(w[i], b**(1/3)*(1-_ss(.007, .012+.018*b, d)))
    me.attributes.new("wear", 'FLOAT', 'POINT').data.foreach_set("value", w); me.attributes.new("pid", 'FLOAT', 'POINT').data.foreach_set("value", np.full(len(w), pid, np.float32))
    me.transform(p.M); return me
_bolt0 = hs.bolt; _small = {}
def bolt(at, axis='-Y', r=.009, mat="SteelDark", washer=True):
    """Toolkit bolt; heads under 15 mm across use a lighter master (octagonal washer, single chamfer)."""
    if r > .0076: return _bolt0(at, axis, r, mat, washer)
    if 'b' not in _small or _small['b'].name not in bpy.data.meshes:
        bm = bmesh.new(); rg = lambda q, z, n: [bm.verts.new((q*math.cos(2*math.pi*i/n), q*math.sin(2*math.pi*i/n), z)) for i in range(n)]
        for n, prof in ((8, ((1.45, 0), (1.40, .20))), (6, ((1.0, .20), (.90, .88)))):
            a, b = rg(*prof[0], n), rg(*prof[1], n); bm.faces.new(b)
            for i in range(n): bm.faces.new((a[i], a[(i+1) % n], b[(i+1) % n], b[i]))
        _small['b'] = hs._me(bm, "bolt_s")
    p = Part(_small['b'], mat, 0, raw=True, smooth=28); p.M = hs._axis(axis) @ Matrix.Rotation(R(0, 1), 4, 'Z') @ Matrix.Scale(r, 4); return p.move(*at)
hs.bolt = bolt
def plain(*ps, bv=0):
    """Hidden or soft parts: no bevel, no slicing and no edge-wear mask."""
    ps = flat(*ps)
    for q in ps: q.bv, q.slice, q.smooth = bv, 9, 179
    return ps

# ------------------------------------------------------------------ small fabricated parts (cached masters, instanced)
_m = {}
def inst(key, make, at, M=None):
    """Copy of a cached part list placed at `at` (optionally pre-rotated by matrix M)."""
    if key not in _m: _m[key] = flat(make())
    out = []
    for p in _m[key]:
        q = p.copy(); q.M = Matrix.Translation(at) @ (M or Matrix.Identity(4)) @ q.M; out.append(q)
    return out

def dzus(at, r=.013):
    """Quarter-turn panel fastener facing -Y: dished cup with a slotted stud."""
    def mk(): return [lathe([(0, 0), (r*1.6, 0), (r*1.6, .0018), (r*1.3, .0036), (r*1.12, .0012), (0, .0012)], axis='-Y', mat="SteelRaw", bv=0, n=20),
                      poly(circle(r, n=16), .0032, 'Y', (0, -.0044, 0), "SteelDark", .0005, 1, holes=[rect(r*1.35, r*.30)])]
    return inst(("dz", r), mk, at, Matrix.Rotation(math.radians(R(-30, 30)), 4, 'Y'))
def dzuses(pts, r=.013): return [dzus(p, r) for p in pts]

def csk(at, r=.0115):
    """Countersunk socket screw, head flush with z = at.z, facing up."""
    def mk(): return plain(poly(circle(r, n=12), .0052, 'Z', (0, 0, -.006), "SteelDark", 0, 1, holes=[circle(r*.46, n=6)]), poly(circle(r*.5, n=6), .001, 'Z', (0, 0, -.0055), "PlasticBlack", 0))
    return inst(("csk", r), mk, at, Matrix.Rotation(R(0, 1), 4, 'Z'))

def dhandle(w, at, d=.045, r=.007, mat="SteelRaw", vert=False):
    ps = [sweep(fillet([(-w/2, 0, 0), (-w/2, -d, 0), (w/2, -d, 0), (w/2, 0, 0)], .018, 5), r, mat, 10)]
    ps += [cyl(r*1.9, .006, (s*w/2, 0, 0), '-Y', mat, .001, 16) for s in (-1, 1)]
    if vert: rot(ps, y=90)
    return move(ps, *at)

def strut(L, at, axis='Z', mat="SteelGalv", s=.041):
    """Slotted channel (unistrut), open side towards -Y (axis Z/X) or +Z after rotation."""
    h = s/2; t = .0025; l = .009
    o = [(-h, h), (-h, -h), (-h+l, -h), (-h+l, -h+.007), (-h+t, -h+.007), (-h+t, h-t), (h-t, h-t), (h-t, -h+.007), (h-l, -h+.007), (h-l, -h), (h, -h), (h, h)]
    p = poly(o, L, 'Z', (0, 0, -L/2), mat, .0008, 1)
    if axis == 'X': p.rot(y=90)
    if axis == 'Y': p.rot(x=90); p.rot(y=180)
    return p.move(*at)

def strap(r, at, w=.026, mat="SteelGalv"):
    """Two-bolt pipe clamp for a line along X, foot towards +Y."""
    x, y, z = at
    ps = [tube(r+.0035, r*.985, w, (-w/2, 0, 0), 'X', mat, 0, 18)]
    for s in (-1, 1): ps += [box(w, .005, .026, (0, r*.55, s*(r+.011)), mat, .001, 1), bolt((0, r*.55-.0025, s*(r+.013)), '-Y', .0055)]
    return move(ps, x, y, z)
def strapz(r, at): return move(rot(strap(r, (0, 0, 0)), y=90), *at)

def gland(r, at, axis='Z', mat="Brass"):
    return [lathe([(0, 0), (r*1.75, 0), (r*1.75, r*.7), (r*1.45, r*.85), (r*1.45, r*1.7), (r*1.1, r*2.1), (0, r*2.1)], at, axis, mat, .0006, 12, 1)]

def gauge(at, r=.045, needle=40):
    """Dial gauge facing -Y, stem down."""
    ps = [lathe([(0, 0), (r*.96, 0), (r, .006), (r, .030), (r*1.06, .032), (r*1.06, .040), (r*.92, .040), (r*.92, .032), (0, .032)], axis='-Y', mat="SteelRaw", bv=.0012, n=32),
          cyl(r*.915, .001, (0, -.0325, 0), '-Y', "PaintWhite", 0, 28), cyl(r*.10, .004, (0, -.033, 0), '-Y', "PlasticBlack", .0008, 12)]
    n = box(r*.045, .0012, r*.95, (0, -.0355, r*.30), "PaintRed", 0); n.rot(y=needle); ps.append(n)
    for a in range(-135, 136, 27): t = box(r*.03, .0006, r*.14, (0, -.0340, r*.78), "PlasticBlack", 0); t.rot(y=a); ps.append(t)
    ps += [cyl(r*.2, r*.75, (0, -.016, -r*.95), '-Z', "Brass", .001, 6), cyl(r*.13, r*.6, (0, -.016, -r*1.65), '-Z', "Brass", .001, 12)]
    return move(ps, *at)

def frayed(p, d, r, n=7, L=.05):
    """Torn conductor end: bare copper strands splaying out of the jacket."""
    p, d = Vector(p), Vector(d).normalized(); out = []
    for _ in range(n):
        s = Vector((R(-1, 1), R(-1, 1), R(-1, 1)))*.55; l = L*R(.5, 1.2)
        out.append(sweep([p-d*.004, p+d*l*.4+s*l*.12, p+d*l*.8+s*l*.55, p+d*l+s*l], r*.17, "Copper", 5))
    return out
def cab(pts, r=.011, mat="Rubber", fray=False, n=8, sides=8):
    P = curve(pts, n); ps = [sweep(P, r, mat, sides)]
    if fray: ps += frayed(P[-1], P[-1]-P[-2], r, 6, r*5)
    return ps

def loft(loops, mat, bv=.004, seg=2, closed=True, smooth=32, slice=.12):
    """Solid from a chain of equal-length 3D loops. closed: last loop joins the first (ring-shaped casting)."""
    bm = bmesh.new(); V = [[bm.verts.new(p) for p in l] for l in loops]; n = len(loops[0])
    for a, b in list(zip(V, V[1:]))+([(V[-1], V[0])] if closed else []):
        for i in range(n): bm.faces.new((a[i], a[(i+1) % n], b[(i+1) % n], b[i]))
    if not closed: bm.faces.new(V[0][::-1]); bm.faces.new(V[-1])
    return Part(hs._me(bm), mat, bv, seg, slice=slice, smooth=smooth)
def ringcast(w, h, prof, zc, mat, ch=.07, bv=.004, seg=2):
    """Rectangular ring around an opening w x h: prof = [(offset from opening edge, y)], closed."""
    return loft([[(x, y, z) for x, z in rect(w+2*d, h+2*d, (0, zc), max(.004, ch+d*.55))] for d, y in prof], mat, bv, seg)
def rrect(w, h, r, c=(0, 0), n=3):
    o = []
    for sx, sz, a in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        for i in range(n+1): t = math.radians(a+90*i/n); o.append((c[0]+sx*(w/2-r)+r*math.cos(t), c[1]+sz*(h/2-r)+r*math.sin(t)))
    return o

_G = {'0': 'abcdef', '1': 'bc', '2': 'abged', '3': 'abgcd', '4': 'fgbc', '5': 'afgcd', '6': 'afgedc', '7': 'abc', '8': 'abcdefg', '9': 'abcdfg', 'F': 'afge', 'B': 'abcdefg', '-': 'g'}
def stencil(txt, h, at=(0, 0, 0), mat="PaintWhite", t=.0022):
    """Stencilled block numerals, facing -Y, centred on `at`."""
    w, s, c, g = .56, .165, .075, .035; S = {
        'a': [(0, 1-s), (w, 1-s), (w, 1-c), (w-c, 1), (c, 1), (0, 1-c)], 'd': [(0, c), (c, 0), (w-c, 0), (w, c), (w, s), (0, s)],
        'g': [(g+.02, .5-s/2), (w-g, .5-s/2), (w-g, .5+s/2), (g+.02, .5+s/2)],
        'f': [(0, .5+g*.5), (s, .5+s/2+g), (s, 1-s-g), (0, 1-s-g)], 'b': [(w, .5+g*.5), (w, 1-s-g), (w-s, 1-s-g), (w-s, .5+s/2+g)],
        'e': [(0, s+g), (s, s+g), (s, .5-s/2-g), (0, .5-g*.5)], 'c': [(w, s+g), (w, .5-g*.5), (w-s, .5-s/2-g), (w-s, s+g)]}
    ps = []; x = -(len(txt)*(w+.18)-.18)/2
    for ch in txt:
        if ch == '1': ps += [poly([(p[0]*h, p[1]*h) for p in q], t, 'Y', (x*h, -t, -h/2), mat, .0006, 1) for q in ([(.20, 0), (.20+s, 0), (.20+s, .47), (.20, .47)], [(.20, .53), (.20+s, .53), (.20+s, 1), (.20, 1), (.06, .86), (.06, .72), (.20, .80)])]
        elif ch != ' ': ps += [poly([(p[0]*h, p[1]*h) for p in S[k]], t, 'Y', (x*h, -t, -h/2), mat, .0006, 1) for k in _G[ch]]
        x += w+.18
    return move(ps, *at)

# ------------------------------------------------------------------ wall building blocks
def leaned(parts, x, z=1.07): return move(rot(parts, x=LEAN), x, 1.66-(z-1.07)*math.tan(math.radians(LEAN)), z)

def pressed(w, h, ch4=(0, 0, 0, 0), lip=.065, rec=.013, t=.034, swages=(), mat="PaintGrey", fast=True, inner_ch=.055, holes=()):
    """Pressed service panel facing -Y, centred: rolled rim, field set back by `rec`, stiffening swages (z, width), 1/4-turn fasteners."""
    iw, ih = w-2*lip, h-2*lip
    ps = [poly(rect(w, h, ch4=ch4), t, 'Y', (0, -t, 0), mat, .007, 3, holes=[rect(iw, ih, ch=inner_ch)]),
          poly(rect(iw+.03, ih+.03, ch=inner_ch), t-rec-.003, 'Y', (0, -(t-rec), 0), mat, .002, 1, holes=holes)]
    for z, sw in swages: ps.append(poly(rect(sw, .034, (0, z), ch=.0125), .010, 'Y', (0, -(t-rec)-.008, 0), mat, .0045, 2))
    if fast:
        for x in (-w/2+lip*.5, w/2-lip*.5):
            for z in (-h*.36, 0, h*.36): ps += dzus((x, -t, z))
    return ps

def skin(holes=(), outline=None): return plain(poly(outline or rect(W+.1, 3.22, (0, 1.56)), .05, 'Y', (0, Y0-.025, 0), "PaintDark", 0, 1, holes=holes))

def plinth(x0, x1, lamp=None, gussets=(), bolts_n=7):
    """Kick plinth: bent plate section bolted down through its toe; optional recessed footlight behind guard bars."""
    p = poly(PROF, x1-x0, 'X', (x0, 0, 0), "PaintDark", .008, 3); ps = [p]
    if lamp is not None:                                                                                    # recess, folded reflector, three stub tubes low behind the bars: seen from standing height the slot shows lamps, sockets and darkness, not one even strip
        cut(p, box(.90, .20, .11, (lamp, 1.520, .310), "PaintDark", 0))
        ps += [poly(rect(.99, .165, (0, 0), ch=.022), .010, 'Y', (lamp, 1.497, .315), "SteelDark", .003, 2, holes=[rect(.885, .0965, (0, -.0048), ch=.008)]),      # thin frame, deep opening: the tubes shine down onto the ledge of the plinth
               poly([(1.509, .3635), (1.509, .3610), (1.574, .3560), (1.603, .3250), (1.592, .2850), (1.560, .2652), (1.509, .2650), (1.509, .2625), (1.561, .2627), (1.594, .2832), (1.6055, .3250), (1.575, .3585)], .888, 'X', (lamp-.444, 0, 0), "Stainless", .0006, 1)]
        ps += [box(.004, .092, .100, (lamp+s_*.446, 1.555, .313), "SteelDark", .001, 1) for s_ in (-1, 1)]
        for i in (-1, 0, 1):
            x = lamp+i*.286; T = (1.527, .3080)
            for s_ in (-1, 1):
                ps += [box(.016, .034, .040, (x+s_*.128, T[0]+.004, .2940), "PlasticBlack", .003, 2), cyl(.0128, .016, (x+s_*.112-.008, *T), 'X', "SteelRaw", .001, 18), cyl(.0112, .018, (x+s_*.095-.009, *T), 'X', "SteelDark", .0004, 16), cyl(.0111, .009, (x+s_*.0815-.0045, *T), 'X', "EmisAmber", 0, 16)]
            ps.append(cyl(.0112, .154, (x-.077, *T), 'X', "EmisWarm", 0, 16))
        for i in range(10): ps.append(box(.0045, .0085, .104, (lamp-.405+.09*i, 1.5035, .310), "SteelDark", .001, 1))
        ps += bolts([(lamp+a, 1.497, .315+b) for a in (-.47, -.235, .235, .47) for b in ((-.0685, .063) if abs(a) < .4 else (0,))], '-Y', .006)
    if x1-x0 > 1: p.me["worn"] = 3+x0*1.7+(0 if lamp is None else lamp*9)
    for x in gussets: ps += [poly([(1.412, .115), (1.51, .175), (1.51, .425), (1.492, .425), (1.420, .165)], .012, 'X', (x-.006, 0, 0), "PaintDark", .003, 2)]
    ps += bolt_line((x0+.075, 1.40, .062), (x1-.075, 1.40, .062), bolts_n, '-Y', .010)
    ps.append(box(x1-x0-.02, .012, .006, (((x0+x1)/2), 1.405, .003), "Rubber", 0))                       # sealant bead at the floor
    return ps

LINES = ((1.72, .020, "SteelGalv", .920), (1.785, .024, "SteelGalv", .966), (1.866, .026, "PaintRed", 1.020), (1.94, .015, "Rubber", 1.061))
YC = 1.853
def shelf(): return [poly([(1.578, 1.60), (1.93, 1.60), (1.93, 1.655), (1.70, 1.655), (1.60, 1.648), (1.578, 1.63)], W, 'X', (-W/2, 0, 0), "PaintDark", .005)]
def services(up=False):
    """Conduits through the channel; up=True turns them up behind the cowl on both sides of an opening."""
    ps = []
    if not up:
        for x in (-.86, -.10, .92): ps.append(strut(.36, (x, 1.905, 1.835)))
        for z, r, m, _ in LINES:
            ps += pipe([(-B/2, YC, z), (B/2, YC, z)], r, m, weld=False)
            for x in (-.86, -.10, .92): ps += strap(r, (x, YC, z))
        ps += [cyl(.032, .055, (-.47, YC, 1.866), 'X', "SteelDark", .003, 20), cyl(.026, .04, (.18, YC, 1.72), 'X', "SteelGalv", .002, 20)]  # couplings
        return ps
    for s in (-1, 1):
        for z, r, m, x in LINES:
            ps += pipe([(s*B/2, YC, z), (s*x, YC, z), (s*x, YC, 2.50)], r, m, weld=False, bend=1.1)
            ps += strapz(r, (s*x, YC, 2.03 if m != "Rubber" else 2.07))
        ps.append(strut(.20, (s*.985, 1.905, 2.03), 'X'))
    return ps

def jbox(at, w=.26, h=.24, d=.12, cover=True):
    """Cast junction box on the back wall, facing -Y; origin at the centre of its back."""
    ps = [poly(rect(w, h, ch=.012), d, 'Y', (0, -d, 0), "PaintGrey", .004, 2, holes=[rect(w-.02, h-.02, ch=.008)]), box(w-.01, .004, h-.01, (0, -.004, 0), "PaintGrey", 0)]
    ps += [box(.03, .008, .03, (s*(w/2+.010), -.004, t*(h/2-.03)), "PaintGrey", .002, 1) for s in (-1, 1) for t in (-1, 1)]
    ps += bolts([(s*(w/2+.012), -.008, t*(h/2-.03)) for s in (-1, 1) for t in (-1, 1)], '-Y', .006)
    if cover:
        ps += [poly(rect(w+.012, h+.012, ch=.014), .010, 'Y', (0, -d-.0115, 0), "PaintGrey", .003, 2), box(w-.004, .004, h-.004, (0, -d-.001, 0), "Rubber", 0),
               poly(rect(w*.62, h*.5, ch=.012), .004, 'Y', (0, -d-.0145, 0), "PaintGrey", .002, 1)]
        ps += bolts([(s*(w/2-.014), -d-.0115, t*(h/2-.014)) for s in (-1, 1) for t in (-1, 1)], '-Y', .0055)
    return move(ps, *at)

TOP = (1.313, 2.657); _s, _c = math.sin(math.radians(HAUNCH)), math.cos(math.radians(HAUNCH))
def cowl(h=.74, louvre=-.52, door=.55, x0=-W/2, x1=W/2, seams=()):
    """Upper cowl facing down into the corridor; its top edge stays at TOP. Local frame: x, z' up the slope, centre = 0."""
    w = x1-x0; xc = (x0+x1)/2; lh = h*.36; H = []
    if louvre is not None: H.append(rect(.70, lh, (louvre-xc, .02), ch=.03))
    ps = [poly(rect(w, h), .026, 'Y', (0, -.026, 0), "PaintGrey", .005, 2, holes=H)]
    if louvre is not None:
        ps += louver(.70, lh, max(4, int(lh/.036)), (louvre-xc, .020, .02), "PaintDark", .036, frame=False)
        ps += [poly(rect(.79, lh+.09, (louvre-xc, .02), ch=.045), .012, 'Y', (0, -.037, 0), "PaintGrey", .004, 2, holes=[rect(.69, lh-.01, (louvre-xc, .02), ch=.03)])]
        ps += bolts([(louvre-xc+a*.372, -.037, .02+b*(lh/2+.022)) for a in (-1, 0, 1) for b in (-1, 1)], '-Y', .006)
    if door is not None:                                                                                   # hinged lamp/relay access door
        dh = h*.60; ps += [poly(rect(.80, dh, (door-xc, 0), ch4=(.05, .05, .012, .012)), .013, 'Y', (0, -.040, 0), "PaintGrey", .005, 3),
                           box(.812, .004, dh+.012, (door-xc, -.0275, 0), "PlasticBlack", 0)]
        for a in (-.28, .28): ps += [cyl(.008, .085, (door-xc+a-.0425, -.038, dh/2+.004), 'X', "SteelRaw", .001, 12), box(.075, .005, .04, (door-xc+a, -.0415, dh/2-.018), "SteelRaw", .001, 1)] + bolts([(door-xc+a+b, -.044, dh/2-.022) for b in (-.024, .024)], '-Y', .0045)
        ps += [y for a in (-.30, .30) for y in dzus((door-xc+a, -.040, -dh/2+.045))]
    for x in seams:                                                                                       # bolted joint straps between cowl sheets
        ps += [poly(rect(.075, h-.055, (x-xc, .012), ch=.012), .008, 'Y', (0, -.0335, 0), "PaintGrey", .003, 2)]+bolts([(x-xc+a, -.0335, z) for a in (-.022, .022) for z in np.linspace(-h/2+.08, h/2-.05, 3)], '-Y', .0065)
    ps += bolts([(x, -.026, z) for x in np.linspace(-w/2+.045, w/2-.045, max(2, int(w/.5))) for z in (h/2-.035, )], '-Y', .008)
    ps += [cyl(.017, w, (-w/2, -.008, -h/2), 'X', "PaintGrey", .003, 20)]                                   # hemmed lower edge
    ps += [box(.05, .05, h-.06, (s*(w/2-.05), .022, 0), "PaintDark", .004) for s in (-1, 1)]
    cy, cz = TOP[0]+h/2*_s, TOP[1]-h/2*_c
    move(rot(ps, x=HAUNCH), xc, cy, cz)
    ps.append(box(w, .22, .012, (xc, 1.83, 2.657-h*_c+.012), "PaintDark", .002, 1))                         # channel lid
    return ps
def cowl_swage(x, h, w=.46):
    q = [poly(rect(w, .034, (0, z), ch=.0125), .010, 'Y', (0, -.034, 0), "PaintGrey", .0045, 2) for z in (-h*.18, -h*.18+.075)]
    return move(rot(q, x=HAUNCH), x, TOP[0]+h/2*_s, TOP[1]-h/2*_c)
def cowl_col(h=.74): return ((0, TOP[0]+h/2*_s+.06, TOP[1]-h/2*_c), (B, .16, h+.05), (HAUNCH, 0, 0))

# ------------------------------------------------------------------ frame
IN = [(-1.30, .0), (-1.30, .42), (-1.42, .58), (-1.42, 2.02), (-.98, 2.72), (.98, 2.72), (1.42, 2.02), (1.42, .58), (1.30, .42), (1.30, .0)]
def ring_loop(z0=-.02): return [(-2.0, z0), (-1.30, z0)]+IN[1:-1]+[(1.30, z0), (2.0, z0), (2.0, 3.45), (-2.0, 3.45)]
def face_flanges(T):
    def off(d): return [(-1.30-d, 0), (-1.30-d, .42+d*.3), (-1.42-d, .58+d*.3), (-1.42-d, 2.02+d*.4), (-.98-d*.6, 2.72+d), (.98+d*.6, 2.72+d), (1.42+d, 2.02+d*.4), (1.42+d, .58+d*.3), (1.30+d, .42+d*.3), (1.30+d, 0)]
    a, b = off(.03), off(.15); ps = []
    for s in (-1, 1):
        ps.append(poly(a+b[::-1], .022, 'X', (s*(T/2+.011)-.011, 0, 0), "PaintDark", .005))
        m = [((p[0]+q[0])/2, (p[1]+q[1])/2) for p, q in zip(a, b)]
        for i in range(len(m)-1):
            L = math.dist(m[i], m[i+1])
            if L < .3: continue
            k = max(2, int(L/.24))
            for j in range(k):
                t = (j+.5)/k; ps.append(bolt((s*(T/2+.022), m[i][0]+(m[i+1][0]-m[i][0])*t, m[i][1]+(m[i+1][1]-m[i][1])*t), 'X' if s > 0 else '-X', .012))
    return ps

def brace(s):
    """Ochre haunch brace of side s: two cheek plates, box web set back between them, knuckle pins, bolted doubler."""
    ps = []
    # pinned haunch brace: two cheek plates, box web set back between them, knuckle pins at both ends
    ch = [(s*1.33, 1.74), (s*1.455, 1.98), (s*1.455, 2.05), (s*1.02, 2.715), (s*.74, 2.715), (s*.74, 2.615), (s*.955, 2.585), (s*1.325, 2.005), (s*1.255, 1.80), (s*1.275, 1.74)]
    for x in (-.115, .093): ps.append(poly(ch if s > 0 else ch[::-1], .022, 'X', (x, 0, 0), "PaintAccent", .006, 2))
    wb = [(s*1.35, 1.80), (s*1.45, 2.05), (s*1.01, 2.71), (s*.80, 2.71), (s*.80, 2.640), (s*.972, 2.610), (s*1.350, 2.012), (s*1.300, 1.80)]
    ps.append(poly(wb if s > 0 else wb[::-1], .19, 'X', (-.095, 0, 0), "PaintAccent", .004, 2))
    for y, z in ((1.30, 1.80), (.84, 2.665), (1.352, 2.055)):
        r = .040 if y != .84 else .034
        for q in (-1, 1): ps += [cyl(r, .014, (q*.115, s*y, z), 'X' if q > 0 else '-X', "PaintAccent", .003, 24), bolt((q*.129, s*y, z), 'X' if q > 0 else '-X', r*.45)]
    d = Vector((0, -s*.80, -.60)).normalized(); mid = Vector((0, s*1.162, 2.311)); up = Vector((0, -s*.535, .845)); M = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
    pl = poly(rect(.15, .40, ch=.02), .010, 'Z', (0, 0, 0), "PaintAccent", .003, 2)                    # doubler plate on the soffit of the brace, bolted
    fr = Matrix((( 1, 0, 0), (0, up.y, d.y), (0, up.z, d.z))).to_4x4(); pl.M = Matrix.Translation(mid) @ fr @ pl.M; ps.append(pl)
    for x in (-.052, .052):
        for t in (-.15, 0, .15): b = bolt((0, 0, 0), 'Z', .012); b.M = Matrix.Translation(mid+d*.010+Vector((x, 0, 0))+up*t) @ M @ b.M; ps.append(b)
    return ps
def shoe(s, T=.34):
    """Cast column shoe of side s: heavy foot, welded gusset ribs, anchor bolts, maker's plate."""
    ps = []
    # cast shoe: heavy foot, welded gusset ribs, anchor bolts
    sh = [(1.20, 0), (1.99, 0), (1.99, .30), (1.31, .30), (1.20, .10)]; ps.append(poly(sh if s > 0 else [(-a, b) for a, b in sh][::-1], T+.09, 'X', (-(T+.09)/2, 0, 0), "PaintDark", .012, 3))
    for x in (-.13, .13):
        g = [(1.215, .095), (1.32, .29), (1.32, .40), (1.295, .40), (1.205, .12)]; ps.append(poly(g if s > 0 else [(-a, b) for a, b in g][::-1], .016, 'X', (x-.008, 0, 0), "PaintDark", .004, 2))
    ps += bolts([(x, s*1.20, .05) for x in (-.15, 0, .15)], '-Y' if s > 0 else 'Y', .013)
    ps.append(poly(rect(.11, .055, ch=.006), .003, 'Y', (0, -.003, 0), "Brass", .0008, 1)); q = ps[-1]                  # maker's plate
    if s < 0: q.rot(z=180)
    n = Vector((0, -s*.873, .488)); q.M = Matrix.Translation((0, s*1.262, .212)) @ Matrix.Rotation(s*-29.3*math.pi/180, 4, 'X') @ q.M
    return ps

def frame():
    """Portal frame between bays: box-section ring, bolted face flanges, pinned ochre haunch braces, cast shoes, cable riser pocket."""
    T = .34; ringp = poly(ring_loop(), T, 'X', (-T/2, 0, 0), "PaintDark", .014, 3); ps = [ringp]
    cut(ringp, *[box(.20, .16, .90, (0, s*1.44, 1.17), "PaintDark", 0) for s in (-1, 1)])                  # riser pockets in the column faces
    ps += face_flanges(T)
    for s in (-1, 1):
        F = []                                                                                             # column furniture authored facing -Y at y = 0, then turned
        F += [poly(rect(.27, .97, ch=.03), .010, 'Y', (0, -.010, 0), "PaintDark", .003, 2, holes=[rect(.195, .895, ch=.012)])]
        F += bolts([(a*.116, -.010, b) for a in (-1, 1) for b in (-.42, -.14, .14, .42)], '-Y', .0065)
        if s > 0:                                                                                          # riser with three armoured cables under ladder clamps
            for x, r in ((-.052, .017), (0, .021), (.054, .015)): F.append(hose([(x, .045, -.47), (x, .045, 0), (x, .045, .47)], r, "SteelGalv" if r > .02 else "Rubber", pitch=.017, depth=.13, n=9))
            for z in (-.36, -.18, 0, .18, .36): F += [poly(rect(.168, .044, (0, z), ch=.008), .012, 'Y', (0, .004, 0), "SteelDark", .003, 2)] + bolts([(a*.068, .004, z) for a in (-1, 1)], '-Y', .006)
        else:                                                                                              # terminal strip + breaker door, other column
            F += [poly(rect(.176, .42, (0, -.205), ch=.010), .014, 'Y', (0, .010, 0), "PaintGrey", .004, 2), poly(rect(.12, .28, (0, -.205), ch=.012), .004, 'Y', (0, .007, 0), "PaintGrey", .0018, 1)] + dzus((.066, .010, -.03), .009) + dzus((.066, .010, -.38), .009)
            F += [cyl(.006, .06, (-.086, .010, z), 'Z', "SteelRaw", .001, 10) for z in (-.36, -.10)]
            F += [box(.18, .03, .012, (0, .025, .03), "SteelDark", .002, 1)] + louver(.15, .33, 8, (0, .060, .235), "PaintDark", .03, frame=False)
        rot(F, z=180 if s < 0 else 0); ps += move(F, 0, s*1.42, 1.17)
        ps += brace(s)+shoe(s)
    # soffit of the ceiling beam: wear strip and two cable drops
    ps.append(poly(rect(.19, 1.30, ch=.03), .022, 'Z', (0, 0, 2.70), "SteelDark", .005, 2))
    for y in (-.56, -.28, 0, .28, .56): ps += bolts([(x, y, 2.70) for x in (-.065, .065)], '-Z', .010)
    return export("SM_Spine_Frame", ps, col=[((0, -1.68, 1.55), (T, .60, 3.1)), ((0, 1.68, 1.55), (T, .60, 3.1)), ((0, 0, 3.05), (T, 3.2, .66)), ((0, -1.22, 2.45), (T, .5, .3), (40, 0, 0)), ((0, 1.22, 2.45), (T, .5, .3), (-40, 0, 0))])

# ------------------------------------------------------------------ walls
WCOL = [((0, 1.70, .25), (B, .6, .5)), ((0, 1.80, 1.1), (B, .42, 1.3))]
def posts(xs, z0=.50, z1=1.60): return [p for x in xs for p in leaned([box(.055, .13, z1-z0-.02, (0, .070, 0), "SteelDark", .004)], x, (z0+z1)/2)]

def wall_a():
    """Closed bay: calm wide panel, narrow panel with a hinged service door, conduit channel, louvred cowl."""
    ps = [skin()]+plinth(-1.055, 1.055, 0, (-.80, .80))+shelf()+services()+cowl()
    ps += posts((-1.045, .235, 1.045))
    ps += leaned(pressed(1.28, 1.06, (.10, 0, 0, .15), swages=((-.36, .92), (-.285, .92), (-.21, .92))), -.42)
    q = pressed(.80, 1.06, (0, .10, .15, 0), lip=.060)                                                     # right: service door in the field
    q += [box(.516, .006, .546, (0, -.0235, .115), "PlasticBlack", 0), poly(rect(.50, .53, (0, .115), ch4=(.02, .06, .02, .02)), .016, 'Y', (0, -.040, 0), "PaintGrey", .005, 3)]
    for z in (.30, -.07): q += [cyl(.0085, .10, (-.258, -.036, z-.05), 'Z', "SteelRaw", .001, 12), box(.045, .005, .085, (-.232, -.042, z), "SteelRaw", .001, 1)]+bolts([(-.226, -.0445, z+b) for b in (-.026, .026)], '-Y', .0045)
    q += [poly(rect(.075, .12, (.185, .115), ch=.012), .006, 'Y', (0, -.045, 0), "SteelDark", .002, 1), box(.020, .014, .078, (.185, -.052, .115), "SteelRaw", .004, 2)]   # paddle latch
    q += [poly(rect(.46, .034, (0, z), ch=.0125), .010, 'Y', (0, -.029, 0), "PaintGrey", .0045, 2) for z in (-.36, -.285)]
    ps += leaned(q, .645)
    ps += jbox((.42, 1.885, 1.825), .28, .27, .085)
    for z, r, m, _ in LINES[:3]: ps += gland(r*.72, (.42-.14, YC, z), '-X', "SteelRaw")+gland(r*.72, (.42+.14, YC, z), 'X', "SteelRaw")
    return export("SM_Spine_WallA", ps, col=WCOL+[cowl_col()])

def wall_b():
    """Service panel removed: open cavity with brine riser, valve, branch, opened junction box; the panel leans on the plinth."""
    ps = [skin()]+plinth(-1.055, 1.055, -.45, (-1.0, .10, .80))+shelf()+services()+cowl(louvre=.50, door=-.52)
    # fixed right-hand panel
    ps += posts((-1.045, .0, 1.045)); ps += leaned(pressed(1.03, 1.06, (0, .10, .15, 0), swages=((-.36, .70), (-.285, .70), (-.21, .70))), .535)
    # opening frame: angle flange with clip nuts and a torn gasket
    F = [poly(rect(1.03, 1.05, ch=.02), .006, 'Y', (0, .0, 0), "SteelDark", .0015, 1, holes=[rect(.93, .95, ch=.05)]), poly(rect(.97, .99, ch=.045), .007, 'Y', (0, -.006, 0), "Rubber", .002, 1, holes=[rect(.95, .97, ch=.045)])]
    for x in (-.4975, .4975):
        for z in (-.38, 0, .38): F += [box(.022, .004, .034, (x, -.002, z), "SteelRaw", .001, 1), cyl(.006, .001, (x, -.004, z), '-Y', "PlasticBlack", 0, 12)]
    ps += leaned(F, -.535)
    # cavity structure
    for z in (.70, 1.46): ps.append(poly([(1.925, z-.05), (1.885, z-.03), (1.885, z+.03), (1.925, z+.05)][::-1], 1.10, 'X', (-1.08, 0, 0), "PaintDark", .003, 2))
    ps += bolts([(x, 1.885, z) for z in (.70, 1.46) for x in (-.98, -.50, -.10)], '-Y', .007)
    # brine riser DN80 out of the plinth, gate valve, up through the shelf
    ry, rx, r = 1.785, -.80, .042
    ps += pipe([(rx, ry, .46), (rx, ry, 2.20)], r, "SteelGalv", weld=False); ps += [tube(r+.030, r*.98, .018, (rx, ry, .50), 'Z', "SteelDark", .003, 24), tube(r+.022, r*.98, .014, (rx, ry, 1.652), 'Z', "SteelDark", .003, 24)]
    ps += bolts([(rx+.060*math.cos(a), ry+.060*math.sin(a), .518) for a in np.linspace(.5, 5.7, 5)], 'Z', .006)
    ps += [cyl(r+.0015, .07, (rx, ry, 1.42), 'Z', "PaintGreen", .0006, 28)]                                 # teal brine band
    vz = .96; ps += flange(r, (rx, ry, vz-.115), 'Z', "SteelDark", .016, 6)+flange(r, (rx, ry, vz+.115), 'Z', "SteelDark", .016, 6)
    ps += [lathe([(0, -.10), (.046, -.10), (.050, -.075), (.066, -.045), (.070, 0), (.066, .045), (.050, .075), (.046, .10), (0, .10)], (rx, ry, vz), 'Z', "PaintDark", .004, 26),
           lathe([(0, 0), (.046, 0), (.046, .062), (.060, .064), (.060, .078), (.040, .080), (.034, .105), (.018, .112), (.018, .125), (0, .125)], (rx, ry-.020, vz), '-Y', "PaintDark", .003, 28)]
    ps += [bolt((rx+.051*math.cos(a), ry-.098, vz+.051*math.sin(a)), '-Y', .006) for a in np.linspace(.4, 6.68, 7)[:-1]]
    ps += handwheel(.080, (rx, ry-.205, vz), '-Y', "PaintRed")
    # tapping with gauge above the valve
    ps += pipe([(rx, ry, 1.24), (rx+.115, ry-.03, 1.24), (rx+.115, ry-.03, 1.26)], .008, "Brass", weld=False)+[cyl(.015, .02, (rx+.045, ry-.012, 1.24), 'X', "Brass", .001, 6)]
    ps += gauge((rx+.115, ry-.014, 1.345), .042, -35)
    tg = sign("tag_maint", .075, (0, 0, 0)); rot(tg, y=-6); ps += move(tg, rx+.045, ry-.222, vz-.205); ps += cab([(rx+.048, ry-.224, vz-.155), (rx+.052, ry-.218, vz-.10), (rx+.052, ry-.205, vz-.062)], .0012, "PaintWhite", n=5, sides=5)   # lock-out tag on the wheel
    # DN50 branch: plinth -> elbow -> elbow into the hull with a wall flange
    ps += pipe([(-.60, 1.80, .46), (-.60, 1.80, .80), (-.27, 1.80, .80), (-.27, 1.95, .80)], .029, "SteelGalv", bend=1.3)
    ps += [tube(.052, .0285, .014, (-.60, 1.80, .50), 'Z', "SteelDark", .003, 20), tube(.062, .0285, .012, (-.27, 1.925, .80), '-Y', "SteelDark", .003, 20)]+[bolt((-.27+.047*math.cos(a), 1.913, .80+.047*math.sin(a)), '-Y', .006) for a in (.8, 2.37, 3.94, 5.5)]
    ps += [tube(.0375, .0285, .030, (-.47, 1.80, .80), 'X', "SteelRaw", .002, 28), cyl(.0302, .05, (-.60, 1.80, .62), 'Z', "PaintGreen", .0005, 24)]
    ps += pipe([(-.44, 1.86, .46), (-.44, 1.86, 1.02), (.12, 1.86, 1.02)], .011, "Copper", weld=False)+[cyl(.017, .022, (-.44, 1.86, .66), 'Z', "Brass", .001, 6), cyl(.017, .022, (-.20, 1.86, 1.02), 'X', "Brass", .001, 6)]
    # opened junction box, its cover swinging on one screw, leads pulled out over the lip
    jx, jz = -.24, 1.30; ps += jbox((jx, 1.885, jz), .27, .27, .10, cover=False)+[strut(.42, (jx+a, 1.905, jz), 'Z') for a in (-.085, .085)]
    cv = [poly(rect(.282, .282, ch=.014), .008, 'Y', (0, -.008, 0), "PaintGrey", .003, 2), box(.26, .003, .26, (0, .0015, 0), "Rubber", 0)]; cv = move(cv, .127, 0, -.127); rot(cv, y=51); ps += move(cv, jx+.121, 1.779, jz-.121)
    ps += bolts([(jx+.121, 1.771, jz-.121)], '-Y', .0055)
    for i in range(7): ps += [box(.018, .022, .036, (jx-.075+.024*i, 1.862, jz+.045), "PlasticGrey", .002, 1), cyl(.0035, .002, (jx-.075+.024*i, 1.851, jz+.052), '-Y', "SteelRaw", 0, 8)]
    ps.append(box(.20, .012, .012, (jx, 1.872, jz+.02), "SteelRaw", .001, 1))
    cols = ["PaintRed", "PlasticBlack", "PaintBlue", "Rubber", "PlasticGrey", "PaintRed", "Rubber"]
    for i, m in enumerate(cols):
        x = jx-.075+.024*i; e = R(-.10, .10); ez = R(.60, .82); ey = R(1.585, 1.63); L = (x, 1.848, jz+.035)
        ps += cab([L, (x, 1.795, jz-.02), (x+e*.2, 1.742, jz-.125), (x+e*.7, 1.700, jz-.32), (x+e, ey, ez)], .0042, m, True, 4, 8)
    for i in range(6):                                                                                     # loom from the channel into the box, tied
        a = i*1.05; o = Vector((.017*math.cos(a), .012*math.sin(a), 0)); ps += cab([Vector((jx+.03, 1.835, 1.70))+o, Vector((jx+.03, 1.835, 1.56))+o, Vector((jx+.03, 1.838, 1.43))+o*.9], .0075, "Rubber", n=3, sides=8)
    ps += [tube(.031, .024, .008, (jx+.03, 1.835, z), 'Z', "PlasticGrey", .001, 14) for z in (1.50, 1.58)]+gland(.022, (jx+.03, 1.835, jz+.135), 'Z', "SteelDark")
    for i in range(8):                                                                                     # free-running loom behind the pipes
        z = 1.115+.013*(i % 4); y = 1.875-.014*(i//4); ps += cab([(-1.12, y, z+.03), (-.95, y, z+.01), (-.70, y-.004*R(0, 1), z-.012), (-.45, y, z), (-.10, y, z+.02), (.15, y, z)], R(.005, .009), "Rubber", n=2, sides=8)
    ps += [strap(.034, (x, 1.866, 1.14)) for x in (-.62, -.05)]
    # the removed panel: seen from behind, hat stiffeners, resting on the floor against plinth and neighbour panel
    q = pressed(1.03, 1.06, (.10, 0, 0, .15), fast=False)
    q += [poly(rect(.78, .07, (0, z), ch=.010), .020, 'Y', (0, 0, 0), "PaintDark", .004, 2) for z in (-.26, .24)]+[box(.68, .004, .012, (0, .001, z), "Rubber", 0) for z in (-.505, .505)]
    q += [z for x in (-.48, .48) for y in (-.38, 0, .38) for z in [cyl(.013, .010, (x, 0, y), 'Y', "SteelDark", .0015, 10), box(.006, .006, .026, (x, .012, y), "SteelRaw", .001, 1)]]
    rot(q, z=180); rot(q, y=1.2); move(q, 0, 0, .543); rot(q, x=-14.0); ps += move(q, .47, 1.345, .0)
    return export("SM_Spine_WallB", ps, col=WCOL+[cowl_col(), ((.47, 1.46, .5), (1.05, .12, 1.0), (-14, 0, 0))])

GW, GH, GZ, GY = 1.50, .85, 1.55, 2.02
def wall_window():
    """Hall window: cast splayed embrasure bolted through the hull, condensation tray with blower tube, wiper."""
    ps = [skin([rect(GW+.16, GH+.16, (0, GZ), .09)])]+plinth(-1.055, 1.055, 0, (-.80, .80))+services(True)
    ps += cowl(.565, None, None, seams=(-.36, .36))+[q for x in (-.72, 0, .72) for q in cowl_swage(x, .565)]
    # one-piece casting: splay to the glass, straight tunnel to the hall side
    ps.append(ringcast(GW, GH, [(0, 2.45), (0, GY-.022), (.075, 1.605), (.083, 1.572), (.145, 1.572), (.152, 1.590), (.152, 1.660), (.060, 1.700), (.040, 1.98), (.040, 2.45)], GZ, "PaintGrey", .065, .007, 3))
    fl = [(x, 1.572, z) for x in np.linspace(-.80, .80, 9) for z in (GZ-GH/2-.114, GZ+GH/2+.114)]+[(s*(GW/2+.114), 1.572, GZ+z) for s in (-1, 1) for z in (-.33, -.11, .11, .33)]
    ps += bolts(fl, '-Y', .0145)
    for s in (-1, 1): ps.append(ringcast(GW, GH, [(-.034, GY+s*.0145), (-.034, GY+s*.030), (.004, GY+s*.034), (.004, GY+s*.0145)], GZ, "SteelDark", .05, .003, 2))   # clamping rings
    for s in (-1, 1): ps.append(ringcast(GW, GH, [(-.040, GY+s*.0122), (-.040, GY+s*.0185), (.002, GY+s*.0185), (.002, GY+s*.0122)], GZ, "Rubber", .05, .001, 1))
    ps += bolts([(x, GY-.033, GZ+s*(GH/2-.015)) for x in np.linspace(-.66, .66, 8) for s in (-1, 1)]+[(s*(GW/2-.015), GY-.033, GZ+z) for s in (-1, 1) for z in (-.28, 0, .28)], '-Y', .0065)
    # outer skin collar where the casting passes the hull
    ps.append(ringcast(GW, GH, [(.036, 1.965), (.036, 1.985), (.10, 1.985), (.10, 1.965)], GZ, "PaintDark", .06, .003, 1))
    # condensation tray on the sill: bent stainless trough, blower tube with nozzles, drain down into the plinth
    zs = GZ-GH/2                                                                                          # sill edge at the glass
    ps.append(poly([(1.655, zs-.054), (1.652, zs+.004), (1.659, zs+.004), (1.664, zs-.046), (1.905, zs-.006), (1.912, zs+.030), (1.919, zs+.029), (1.913, zs-.012)], 1.42, 'X', (-.71, 0, 0), "Stainless", .0015, 1))
    ps += [poly([(1.653, zs-.052), (1.652, zs+.003), (1.918, zs+.028), (1.912, zs-.012)], .004, 'X', (x, 0, 0), "Stainless", .001, 1) for x in (-.712, .708)]
    ps += [sweep([(-.69, 1.878, zs+.034), (.69, 1.878, zs+.034)], .0125, "SteelRaw", 14)]+[strapz(.0125, (0, 0, 0))[0].rot(y=90).move(x, 1.878, zs+.034) for x in (-.62, 0, .62)]
    for x in np.linspace(-.60, .60, 13): n = cyl(.0055, .016, (0, 0, .010), 'Z', "Brass", .001, 8); n.rot(x=-28); ps.append(n.move(x, 1.878, zs+.034))
    ps += [box(.02, .05, .012, (x, 1.888, zs+.014), "SteelDark", .002, 1) for x in (-.62, 0, .62)]
    ps += pipe([(.69, 1.878, zs+.034), (.735, 1.878, zs+.034), (.735, 1.878, zs-.05)], .0125, "SteelRaw", weld=False)
    # wiper: motor pod on the lower ring, arm and blade parked at an angle, blade in contact with the glass
    px, pz = -.42, zs+.075; ps += [cyl(.030, .040, (px, GY-.034, pz), '-Y', "PlasticBlack", .004, 24), cyl(.016, .012, (px, GY-.074, pz), '-Y', "SteelRaw", .002, 16), box(.10, .030, .055, (px-.01, GY-.045, pz-.052), "PlasticBlack", .006, 2)]
    arm = [box(.40, .006, .016, (.20, -.066, 0), "SteelDark", .002, 1), box(.012, .046, .012, (.40, -.043, 0), "SteelDark", .002, 1), box(.030, .008, .030, (.02, -.067, 0), "SteelDark", .003, 1)]
    bl = [box(.018, .010, .52, (.40, -.0225, .02), "SteelDark", .002, 1), box(.004, .012, .50, (.40, -.0125, .02), "Rubber", 0)]; rot(bl, y=-8, about=(.40, 0, 0)); arm += bl; rot(arm, y=-32); ps += move(arm, px, GY, pz)
    # low access panel under the sill and the tray drain
    ps += [box(.055, .15, .40, (s*1.045, 1.76, .70), "SteelDark", .004) for s in (-1, 1)]
    q = pressed(2.10, .385, (.06, .06, 0, 0), lip=.050, swages=((0, 1.55),), fast=False, inner_ch=.035); q += [y for x in (-.96, -.32, .32, .96) for z in (-.168, .168) for y in dzus((x, -.034, z), .011)]; ps += leaned(q, 0, .745)
    ps += pipe([(.60, 1.70, zs-.062), (.60, 1.70, zs-.13), (.60, 1.585, zs-.155), (.60, 1.585, .575), (.60, 1.62, .47)], .011, "Copper", weld=False)
    ps += [cyl(.018, .016, (.60, 1.585, .90), 'Z', "Brass", .001, 6), *move(rot(strap(.011, (0, 0, 0), mat="SteelDark"), y=90), .60, 1.585, .70)]
    # side stiles carry the casting into the plinth; grab bar on the frame
    for s in (-1, 1): ps.append(poly(rect(.10, 1.62, (s*1.00, 1.31)), .012, 'Y', (0, 1.888, 0), "PaintDark", .003, 1))
    ps += dhandle(1.30, (0, 1.572, GZ-GH/2-.055), .06, .011, "PaintAccent")
    return export("SM_Spine_WallWindow", ps, col=[((0, 1.78, .55), (B, .55, 1.10)), ((0, 1.78, 2.56), (B, .45, 1.16)), ((-1.02, 1.95, 1.5), (.46, .95, 1.0)), ((1.02, 1.95, 1.5), (.46, .95, 1.0)), ((0, GY, GZ), (1.6, .06, .9))])

def window_glass():
    ps = [poly(rect(GW, GH, (0, GZ), ch=.060), .024, 'Y', (0, GY-.012, 0), "Glass", .001, 1)]
    return export("SM_Spine_WindowGlass", ps, ao=False)

HW, HH = 1.10, 2.05
def wall_hatch():
    """Bay with a clear opening 1.10 x 2.05: heavy bolted portal lining, ochre jamb guards, threshold plate through the wall."""
    a = HW/2; o = [(-1.13, -.05), (-a-.05, -.05), (-a-.05, HH+.05), (a+.05, HH+.05), (a+.05, -.05), (1.13, -.05), (1.13, 3.17), (-1.13, 3.17)]
    ps = [skin(outline=o)]+plinth(-1.055, -.735, None, (), 3)+plinth(.735, 1.055, None, (), 3)+services(True)+cowl(.50, None, None, seams=(-.36, .36))+[q for x in (-.72, 0, .72) for q in cowl_swage(x, .50)]
    U = lambda i, k, z0=0.0: [(-a-k, z0), (-a-i, z0), (-a-i, HH+i), (a+i, HH+i), (a+i, z0), (a+k, z0), (a+k, HH+k), (-a-k, HH+k)]
    ln = poly(U(0, .055), .90, 'Y', (0, 1.55, 0), "PaintGrey", .006, 2); ps.append(ln)                       # tunnel lining to y = 2.45
    cut(ln, *[poly(rect(.62, 1.52, (2.03, 1.05), ch=.07), .036, 'X', (s*(a+.017)-.018, 0, 0), "PaintGrey", 0) for s in (-1, 1)], poly(rect(.80, .62, (0, 2.03), ch=.06), .036, 'Z', (0, 0, HH-.001), "PaintGrey", 0))
    for s in (-1, 1):                                                                                       # pressed bays in the tunnel sides: ribs, bolts and a grab rail on the hinge side
        ps += [poly(rect(.50, .036, (2.03, z), ch=.013), .012, 'X', (s*(a+.030)-.006, 0, 0), "PaintGrey", .0045, 2) for z in (.50, .58, .66)]
        ps += [bolt((s*a, y, z), '-X' if s > 0 else 'X', .010) for y in (1.66, 2.40) for z in (.45, 1.05, 1.65)]
    ps += [sweep(fillet([(a+.034, 2.03, .92), (a-.0+.004, 2.03, .92), (a+.004, 2.03, 1.32), (a+.034, 2.03, 1.32)], .02, 5), .008, "PaintAccent", 10)]
    ps.append(poly(U(.012, .150), .075, 'Y', (0, 1.485, 0), "PaintDark", .010, 3))                           # front architrave
    ps.append(poly(U(.030, .175), .020, 'Y', (0, 1.560, 0), "PaintDark", .004, 2))
    ps += bolts([(s*(a+.095), 1.485, z) for s in (-1, 1) for z in (.62, .90, 1.18, 1.46, 1.74)]+[(x, 1.485, HH+.085) for x in (-.36, -.12, .12, .36)], '-Y', .0135)
    for s in (-1, 1):                                                                                       # cart guards: folded ochre plate around the jamb edge, knee-high feet
        g = [(a+.001, 1.70), (a+.001, 1.478), (a+.160, 1.478), (a+.160, 1.487), (a+.010, 1.487), (a+.010, 1.70)]; g = g if s > 0 else [(-x, y) for x, y in g][::-1]
        gd = poly(g, .46, 'Z', (0, 0, .10), "PaintAccent", .003, 2); ps += [gd]+bolts([(s*(a+.085), 1.478, z) for z in (.16, .50)], '-Y', .0095)
        ps.append(poly([(1.40, 0), (1.56, 0), (1.56, .10), (1.44, .10)], .19, 'X', (s*(a+.095)-.095, 0, 0), "PaintDark", .008, 3)); ps += bolts([(s*(a+.045), 1.41, .045), (s*(a+.145), 1.41, .045)], '-Y', .010)
        ps.append(poly(rect(.10, .10, (0, 0)), .012, 'Y', (0, 0, 0), "PaintDark", .003, 1).move(s*1.0, 1.888, .60))
    # narrow side panels: left with recessed grab handle, right with key-switch call box
    ql = pressed(.335, 1.04, (.05, 0, 0, .06), lip=.045, fast=False, inner_ch=.03, swages=((-.36, .18), (-.30, .18), (-.24, .18))); ql += [y for z in (-.46, .46) for y in dzus((0, -.034, z), .011)]; ql += dhandle(.30, (.0, -.021, .10), .05, .009, "PaintAccent", vert=True)
    ps += leaned(ql, -.905)
    qr = pressed(.335, 1.04, (0, .05, .06, 0), lip=.045, fast=False, inner_ch=.03); qr += [y for z in (-.46, .46) for y in dzus((0, -.034, z), .011)]
    qr += [poly(rect(.17, .30, (0, .17), ch=.014), .060, 'Y', (0, -.078, 0), "PlasticGrey", .006, 3), poly(rect(.135, .10, (0, .245), ch=.006), .004, 'Y', (0, -.081, 0), "PlasticBlack", .001, 1)]
    qr += [box(.115, .003, .006, (0, -.0835, .215+.012*i), "PlasticGrey", .001, 1) for i in range(6)]+[cyl(.021, .010, (-.035, -.078, .115), '-Y', "SteelRaw", .002, 24), box(.004, .003, .016, (-.035, -.089, .115), "PlasticBlack", 0), cyl(.017, .016, (.035, -.078, .115), '-Y', "PaintRed", .003, 20), lathe([(0, 0), (.011, 0), (.011, .004), (.006, .009), (0, .010)], (.0, -.078, .160), '-Y', "EmisAmber", .001, 16)]
    qr += [hose([(0, -.048, .02), (0, -.050, -.10), (.012, -.058, -.20), (.02, -.062, -.29), (.02, -.050, -.345), (.02, -.026, -.36)], .011, "Rubber", pitch=.014, depth=.14, n=9)]+gland(.0125, (.02, -.019, -.36), '-Y', "SteelRaw")
    ps += leaned(qr, .905)
    ps += posts((-1.05, 1.05))
    # threshold: chequer plate through the wall, two nosing bars, drain slot
    ps.append(poly(rect(HW+.02, .857, (0, 2.0315)), .014, 'Z', (0, 0, -.014), "FloorPlate", .002, 1, holes=[circle(.0125, (x, y), 12) for x in (-.48, .48) for y in (1.72, 2.05, 2.38)]))
    ps += [y for x in (-.48, .48) for y0 in (1.72, 2.05, 2.38) for y in csk((x, y0, -.001))]
    ps.append(box(HW+.10, .84, .04, (0, 2.03, -.036), "PaintDark", .003, 1))
    for y in (1.645, 2.26): ps.append(poly([(y-.022, -.002), (y+.022, -.002), (y+.014, .005), (y-.014, .005)], HW-.02, 'X', (-HW/2+.01, 0, 0), "SteelRaw", .0015, 1))
    # header plate carries the zone sign in the level (flat at y = 1.485, z = 2.14 .. 2.24)
    for s in (-1, 1): ps.append(poly([(1.50, HH+.14), (1.60, HH+.14), (1.60, HH+.30), (1.585, HH+.30)], .014, 'X', (s*.46-.007, 0, 0), "PaintDark", .003, 1))
    return export("SM_Spine_WallHatch", ps, col=[((s*.90, 1.92, 1.1), (.70, 1.06, 2.2)) for s in (-1, 1)]+[((0, 1.92, 2.60), (B, 1.06, 1.10)), ((0, 1.92, -.05), (1.2, 1.06, .10))])

# ------------------------------------------------------------------ floors (walking surface exactly z = 0)
def fplate(x0, x1, y0, y1, screws=(), mat="FloorPlate", ch=.0, t=.012, eyes=(), slots=(), missing=(), gap=.004, pry=()):
    """Removable floor plate: countersunk screws, recessed folding lifting eyes, anti-slip inlay slots, pry slots."""
    w, l = x1-x0-2*gap, y1-y0-2*gap; cx, cy = (x0+x1)/2, (y0+y1)/2; H = [circle(.0128, (x-cx, y-cy), 12) for x, y in screws]
    H += [circle(.044, (x-cx, y-cy), 24) for x, y in eyes]+[slot(L, .030, (x-cx, y-cy), 3) for x, y, L in slots]+[slot(.060, .016, (x-cx, y-cy), 4) for x, y in pry]
    ps = [poly(rect(w, l, ch=ch), t, 'Z', (cx, cy, -t), mat, .002, 1, holes=H, slice=.16)]
    for i, (x, y) in enumerate(screws): ps += csk((x, y, -.0008)) if i not in missing else [cyl(.0128, .001, (x, y, -.022), mat="PlasticBlack", bv=0, n=12)]
    for x, y in eyes: ps += lift_eye((x, y, 0))
    for x, y, L in slots:                                                                                  # ribbed rubber anti-slip inlay
        ps += plain(poly(slot(L-.002, .028, (x, y), 4), .007, 'Z', (0, 0, -.0095), "Rubber", 0, 1), *[box(L-.030, .0045, .003, (x, y+q, -.0020), "Rubber", 0) for q in (-.0085, 0, .0085)])
    for x, y in pry: ps.append(box(.066, .022, .002, (x, y, -.016), "PlasticBlack", 0))
    return ps
def lift_eye(at):
    def mk():
        r = [Vector((.024*math.cos(a), .024*math.sin(a)+.004, -.0065)) for a in np.linspace(0, 2*math.pi, 19)]
        return [lathe([(.0435, -.001), (.0435, -.020), (0, -.020), (0, -.017), (.036, -.017), (.039, -.001), (.0435, -.001)], mat="SteelRaw", bv=0, n=24), sweep(r, .0036, "SteelDark", 7, caps=False),
                poly(rect(.030, .014, (0, -.021), ch=.003), .011, 'Z', (0, 0, -.0165), "SteelRaw", .0015, 1)]
    return inst("eye", mk, at, Matrix.Rotation(R(0, 6.28), 4, 'Z'))

YP, YC1, YG0, YG1 = .748, .988, 1.008, 1.194                                                                # plate edge, cover edge, gutter
def carcass(cx=(0,), pan=True):
    """Welded sub-frame: stringers, cross beams, closed pan."""
    ps = [poly(rect(.050, .150), B, 'X', (-B/2, y, -.0895), "PaintDark") for y in (-YP, YP)]
    ps += [poly(rect(.018, .150), B, 'X', (-B/2, s*y, -.0895), "PaintDark") for s in (-1, 1) for y in (YC1+.008, YG1+.010)]
    ps += [box(.055, 2.38, .110, (x, 0, -.0695), "PaintDark") for x in (*cx, -B/2+.036, B/2-.036)]
    if pan: ps.append(box(B, 3.2, .016, (0, 0, -.172), "PaintDark"))
    return plain(ps)
def gutter(s, grates, x0=-B/2, x1=B/2, askew=None, drain=.62):
    """Side gutter: folded galvanised trough, lift-out gratings, strainer outlet."""
    o = [(YG0+.0, -.016), (YG0+.022, -.112), (YG1-.022, -.112), (YG1, -.016), (YG1-.004, -.016), (YG1-.025, -.108), (YG0+.025, -.108), (YG0+.004, -.016)]
    ps = [poly(o if s > 0 else [(-a, b) for a, b in o][::-1], x1-x0, 'X', (x0, 0, 0), "SteelGalv", .001, 1)]; yc = s*(YG0+YG1)/2
    ps += [box(x1-x0, .010, .016, (0+(x0+x1)/2, s*y, -.0335), "PaintDark", .001, 1) for y in (YG0+.004, YG1-.004)]          # seat rails
    for i, x in enumerate(grates):
        g = grating(.592, YG1-YG0-.012, (0, 0, 0), "SteelGalv", .0245, (.0032, .024), .055)
        if askew == i: rot(g, x=s*-9, z=7); move(g, x+.03, yc-s*.02, .022)
        else: move(g, x, yc, -.0015)
        ps += g
    if drain is not None: ps += [tube(.046, .036, .006, (drain, yc, -.108), 'Z', "SteelRaw", .0015, 24), cyl(.037, .002, (drain, yc, -.108), mat="PlasticBlack", bv=0, n=20)]+[box(.005, .072, .004, (drain+a, yc, -.104), "SteelRaw", .001, 1) for a in (-.022, -.008, .008, .022)]
    return ps
def edges(s, x0=-B/2, x1=B/2): return fplate(x0, x1, *sorted((s*(YG1+.004), s*1.6)), screws=[(x, s*1.232) for x in np.linspace(x0+.09, x1-.09, max(2, int((x1-x0)/.45)))], mat="PaintDark", gap=.0)
def sills():
    """Half sill strip at each module joint; two neighbours make one 120 mm strip under the portal frame."""
    ps = []
    for s in (-1, 1): ps += fplate(*sorted((s*(B/2-.060), s*B/2)), -YP+.0, YP, screws=[(s*(B/2-.032), y) for y in np.linspace(-.66, .66, 6)], mat="PaintDark", gap=.0, t=.014)
    return ps
def covers(s, joint=0.0, missing=()):
    """Longitudinal cable covers: dark plates with pry slots, screwed at the ends."""
    ps = []; ys = sorted((s*(YP), s*YC1)); yc = s*(YP+YC1)/2
    for a, b in ((-B/2, joint), (joint, B/2)):
        ps += fplate(a, b, *ys, screws=[(a+.05, yc-.085), (a+.05, yc+.085), (b-.05, yc-.085), (b-.05, yc+.085)], mat="PaintDark", gap=.003, pry=[((a+b)/2-.30, yc), ((a+b)/2+.30, yc)], ch=.012, missing=missing)
    return ps
XS = B/2-.060
def centre(x0, x1, y0=-YP, y1=YP, missing=(), eyes=True):
    ex = .085; sc = [(x, y) for x in (x0+.040, x1-.040) for y in np.linspace(y0+.10, y1-.10, max(2, int((y1-y0)/.42)+1))]+[((x0+x1)/2, y) for y in (y0+.040, y1-.040)]
    ey = [(x0+.17, y0+(y1-y0)*.5), (x1-.17, y0+(y1-y0)*.5)] if eyes else []
    n = 5 if y1-y0 > 1 else 3; p = .070; sl = [((x0+x1)/2, y, .52) for c in ((y0+(y1-y0)*.25, y0+(y1-y0)*.75) if y1-y0 > 1 else ((y0+y1)/2,)) for y in [c+p*(i-(n-1)/2) for i in range(n)]]
    return fplate(x0, x1, y0, y1, sc, ch=.055, eyes=ey, slots=sl, missing=missing)
FCOL = [((0, 0, -.08), (B, 3.2, .16))]

def floor_a():
    """Closed corridor floor: two big plates, cable covers, gutters."""
    ps = carcass()+sills()+centre(-XS, 0)+centre(0, XS)
    for s in (-1, 1): ps += covers(s, s*.31)+gutter(s, (-.93, -.31, .31, .93), drain=s*.62)+edges(s)
    return export("SM_Spine_FloorA", ps, col=FCOL)

def floor_b():
    """Worn floor: one half plate lifted out and dropped askew, cables and conduit below, gutter grating kicked out of its seat."""
    ps = carcass()+sills()+centre(-XS, 0, missing=(3, 6))+centre(0, XS, -YP, 0, missing=(1,))
    ps += [box(1.16, .055, .11, (.60, 0, -.0695), "PaintDark", .003, 1)]
    for s in (-1, 1): ps += covers(s, s*.31, missing=(2,) if s > 0 else ())+gutter(s, (-.93, -.31, .31, .93), askew=2 if s > 0 else None, drain=s*.62)+edges(s)
    # seat flange with rubber strip around the open bay x 0..1.19, y 0..0.75
    x0, x1, y0, y1 = 0, XS, 0, YP
    ps += [box(1.10, .022, .004, (.60, y, -.0125), "Rubber", .001, 1) for y in (.040, .708)]+[box(.022, .66, .004, (x, .374, -.0125), "Rubber", .001, 1) for x in (.045, 1.150)]
    for x in (.04, 1.15): ps += [tube(.012, .006, .004, (x, y, -.0145), 'Z', "SteelRaw", .0006, 14) for y in (.10, .374, .648)]
    # services in the bay: strut cross-members, conduit pair, cable loom with a slack loop, splice box
    for x in (.20, .62, 1.02): q = strut(.70, (0, 0, 0), 'Z'); q.rot(x=-90); ps.append(q.move(x, .374, -.142))
    ps += pipe([(-.05, .12, -.100), (1.25, .12, -.100)], .020, "SteelGalv", weld=False)+pipe([(-.05, .175, -.104), (1.25, .175, -.104)], .016, "SteelGalv", weld=False)
    for x in (.20, 1.02):
        for y, r in ((.12, .020), (.175, .016)): ps += [box(.024, r*2+.03, .004, (x, y, -.100+r+.001), "SteelDark", .001, 1), *bolts([(x, y-r-.010, -.100+r+.002)], 'Z', .0045)]
    cl = ["Rubber", "PlasticBlack", "PaintRed", "Rubber", "PlasticGrey", "Rubber", "PaintBlue", "Rubber", "PlasticBlack", "Rubber", "Rubber"]
    for i, m in enumerate(cl):
        y = .30+.034*i; r = R(.008, .0145); a = R(-.02, .02); b = R(-.03, .03); up = R(.0, .03) if i in (3, 4, 7) else 0
        ps += cab([(-.06, y, -.116+r), (.18, y+a*.5, -.116+r), (.42, y+a, -.108+r+up), (.64, y+b, -.112+r+up*1.2), (.90, y+b*.5, -.116+r), (1.24, y, -.116+r)], r, m, n=7, sides=9)
    ps += cab([(-.08, .665, -.110), (.12, .60, -.095), (.32, .50, -.045), (.50, .45, -.010), (.655, .52, .006), (.60, .645, -.012), (.40, .665, -.045), (.36, .57, -.060), (.55, .585, -.080), (.86, .60, -.110)], .010, "Rubber", n=8, sides=9)
    ps += [poly(rect(.17, .12, (.90, .60), ch=.010), .055, 'Z', (0, 0, -.150), "PlasticGrey", .004, 2), poly(rect(.176, .126, (.90, .60), ch=.012), .008, 'Z', (0, 0, -.095), "PlasticGrey", .002, 1)]+bolts([(.90+a, .60+b, -.087) for a in (-.07, .07) for b in (-.046, .046)], 'Z', .0045)
    # the plate itself: pulled over its neighbours, one corner down in the bay, prying bar marks left to the material
    q = centre(0, XS, 0, YP, missing=range(9)); move(q, -XS/2, -YP/2, .0135); rot(q, z=-17); rot(q, x=-.9, y=1.1); ps += move(q, .22, .02, .0085)
    # its screws, thrown in a small group
    for x, y in ((.92, .86), (.965, .90), (.90, .925), (1.03, .845)): b = bolt((0, 0, 0), 'Z', .0075, washer=False); b.rot(x=R(60, 100), z=R(0, 360)); ps.append(b.move(x, y, .009))
    return export("SM_Spine_FloorB", ps, col=FCOL)

def floor_grate():
    """Open bay: 1.5 (X) x 2.2 (Y) bar grating on beams, nothing closed below; plated aprons at both ends."""
    gx, gy = .75, 1.10; ps = []
    for s in (-1, 1):
        ps += [beam(3.2, .16, .075, axis='Y', at=(s*(gx+.045), 0, -.094)), box(.055, 2.38, .110, (s*(B/2-.036), 0, -.0695), "PaintDark", .003, 1)]
        ps += [beam(2*gx+.05, .16, .075, axis='X', at=(0, s*(gy+.045), -.094)), beam(2*gx, .10, .06, axis='X', at=(0, s*.37, -.082))]
        ps += [box(2*gx, .045, .006, (0, s*(gy-.020), -.0345), "PaintDark", .001, 1), box(.045, 2*gy, .006, (s*(gx-.020), 0, -.0345), "PaintDark", .001, 1)]      # seat angles
        for y in (-.37, .37): ps += [box(.008, .05, .085, (s*(gx-.012)+0, y+.033, -.080), "PaintDark", .001, 1)]+bolts([(s*(gx-.025), y+.038, z) for z in (-.060, -.100)], 'Y', .008)
        a = sorted((s*gx, s*(B/2))); ps += fplate(*a, -gy, gy, screws=[(s*(gx+.045), y) for y in np.linspace(-1.02, 1.02, 6)]+[(s*(B/2-.045), y) for y in np.linspace(-1.02, 1.02, 6)], gap=.0, slots=[(s*(gx+.25), y, .30) for y in np.linspace(-.42, .42, 7)], t=.014)
        ps += fplate(-B/2, B/2, *sorted((s*gy, s*1.6)), screws=[(x, s*(gy+.05)) for x in np.linspace(-1.15, 1.15, 7)], mat="PaintDark", gap=.0, t=.014)
        ps.append(poly([(gy+.004, 0), (gy-.006, 0), (gy-.006, -.034), (gy+.004, -.034)][::-1], 2*gx, 'X', (-gx, 0, 0), "PaintAccent", .0015, 1) if s > 0 else poly([(-gy-.004, 0), (-gy+.006, 0), (-gy+.006, -.034), (-gy-.004, -.034)], 2*gx, 'X', (-gx, 0, 0), "PaintAccent", .0015, 1))
    for cx in (-gx/2, gx/2): ps += grating(gx-.018, 2*gy-.030, (cx, 0, -.0012), "SteelGalv", .030, (.0045, .030), .10)
    for x in (-gx/2, gx/2):                                                                                 # saddle clips over the bearing bars
        for y in (-.37, .37): ps += [poly([(-.034, -.004), (.034, -.004), (.034, .0015), (-.034, .0015)], .030, 'Y', (x+.15, y-.015, 0), "SteelRaw", .001, 1), csk((x+.15, y, .0022), .008)]
    # brine sample line and two cables hung from the beams: parallax seen through the bars
    ps += pipe([(-B/2, .62, -.235), (B/2, .62, -.235)], .030, "SteelGalv", weld=False)+[cyl(.0312, .08, (.28, .62, -.235), 'X', "PaintGreen", .0005, 24)]
    for x in (-gx-.045, gx+.045): ps += [tube(.0335, .0295, .022, (x-.011, .62, -.235), 'X', "SteelDark", .001, 20), cyl(.005, .035, (x, .62, -.205), 'Z', "SteelRaw", .0005, 10)]
    for y, r in ((-.56, .014), (-.60, .010), (-.635, .012)): ps += cab([(-B/2, y, -.19), (-gx-.045, y, -.185+r), (-.3, y+.01, -.215), (.3, y-.008, -.22), (gx+.045, y, -.185+r), (B/2, y, -.19)], r, "Rubber", n=8, sides=9)
    return export("SM_Spine_FloorGrate", ps, col=FCOL)

# ------------------------------------------------------------------ ceilings
def deck():
    """Pressure deck above the services: plate, two T-ribs, longitudinal stiffeners."""
    ps = plain(box(W+.10, 3.94, .04, (0, 0, 3.17), "PaintDark"), *[box(W+.06, .010, .06, (0, y, 3.12), "PaintDark") for y in (-1.50, -.05, 1.20, 1.55)])
    for x in (-.72, .72): q = beam(3.90, .11, .09, .008, .012, 'Y', (x, 0, 3.096), "PaintDark", 'I'); q.slice = .9; ps.append(q)
    for s in (-1, 1): ps.append(poly([(1.25, 2.700), (1.36, 2.700), (1.36, 2.708), (1.258, 2.708), (1.258, 2.755), (1.25, 2.755)] if s > 0 else [(-a, b) for a, b in ((1.25, 2.700), (1.36, 2.700), (1.36, 2.708), (1.258, 2.708), (1.258, 2.755), (1.25, 2.755))][::-1], W, 'X', (-W/2, 0, 0), "PaintDark", .002, 1))  # eave angle over the cowl
    return ps
def rod(x, y, z0, z1=3.06, r=.0045): return [cyl(r, z1-z0, (x, y, z0), 'Z', "SteelGalv", .0005, 8), *[cyl(r*2.1, .007, (x, y, z), 'Z', "SteelDark", .0006, 6) for z in (z0+.012, z1-.016)], cyl(r*2.4, .002, (x, y, z0+.0095), 'Z', "SteelRaw", 0, 12)]
def trapeze(x, y0, y1, z=2.774): return [strut(y1-y0, (x, (y0+y1)/2, z), 'Y')]+rod(x, y0+.03, z-.030)+rod(x, y1-.03, z-.030)

DY, DW, DZ, DH = -.62, .62, 2.942, .290
def duct_seg(x0, x1):
    """Sheet-metal duct length with cross-broken faces (each face rises to a shallow centre)."""
    bm = bmesh.new(); a, b = DW/2, DH/2; L = x1-x0; cs = [(-a, -b), (a, -b), (a, b), (-a, b)]; V = [[bm.verts.new((x, y, z)) for y, z in cs] for x in (x0, x1)]
    for i in range(4):
        j = (i+1) % 4; q = (V[0][i], V[0][j], V[1][j], V[1][i]); c = sum((v.co for v in q), Vector())/4; n = Vector((0, c.y/a if abs(c.y) > .9*a else 0, c.z/b if abs(c.z) > .9*b else 0)); m = bm.verts.new(c+n*.011)
        for k in range(4): bm.faces.new((q[k], q[(k+1) % 4], m))
    bm.faces.new(V[0]); bm.faces.new(V[1]); p = Part(hs._me(bm), "SteelGalv", .0025, 2, smooth=20); return p.move(0, DY, DZ)
def duct_joint(x, cleats=True):
    ps = [poly(rect(DW+.060, DH+.060, (DY, DZ)), .005, 'X', (x+s*.0045-.0025, 0, 0), "SteelGalv", .001, 1, holes=[rect(DW-.02, DH-.02, (DY, DZ))]) for s in (-1, 1)]
    for s in (-1, 1): ps += [box(.026, DW+.004, .004, (x+s*.019, DY, DZ+q*(DH/2+.003)), "SteelGalv", .001, 1) for q in (-1, 1)]+[box(.026, .004, DH+.008, (x+s*.019, DY+q*(DW/2+.003), DZ), "SteelGalv", .001, 1) for q in (-1, 1)]
    pts = [(DY+a, DZ+q*(DH/2+.018)) for a in (-.31, -.155, 0, .155, .31) for q in (-1, 1)]+[(DY+q*(DW/2+.018), DZ) for q in (-1, 1)]
    for y, z in pts: ps += [bolt((x+.007, y, z), 'X', .0055), bolt((x-.007, y, z), '-X', .0055)]
    return ps
def duct(x0=-B/2, x1=B/2, joint=(-.30, ), spigot=.46):
    ps = []; xs = [x0, *joint, x1]
    for a, b in zip(xs, xs[1:]): ps.append(duct_seg(a+(.007 if a != x0 else 0), b-(.007 if b != x1 else 0)))
    for x in joint: ps += duct_joint(x)
    for x in (-.72, .72): ps += trapeze(x, DY-DW/2-.05, DY+DW/2+.05)
    if spigot is not None:                                                                                 # supply grille on a short plenum under the duct
        g = [poly(rect(.42, .30, ch=.012), .030, 'Y', (0, -.030, 0), "PaintGrey", .003, 2, holes=[rect(.36, .24)])]+louver(.36, .24, 8, (0, .0, 0), "PaintGrey", .024, frame=False)+bolts([(a, -.030, b) for a in (-.195, .195) for b in (-.135, 0, .135)], '-Y', .0045)
        rot(g, x=90); ps += move(g, spigot, DY, 2.790)
    return ps
def tray(yc, x0=-B/2, x1=B/2, w=.30, z=2.796, rungs=None):
    """Ladder cable tray: folded side rails, slotted rungs, splice plates."""
    ps = []
    for s in (-1, 1):
        o = [(0, 0), (.022, 0), (.022, .003), (.003, .003), (.003, .062), (.014, .062), (.014, .065), (0, .065)]; o = o if s < 0 else [(-a, b) for a, b in o][::-1]
        ps.append(poly([(yc+s*w/2+a, z+b) for a, b in o], x1-x0, 'X', (x0, 0, 0), "SteelGalv", .0008, 1))
        ps += [box(.13, .003, .046, (-.36, yc+s*(w/2+.0015), z+.033), "SteelGalv", .0008, 1)]+bolts([(-.36+a, yc+s*(w/2+.003), z+.033) for a in (-.045, .045)], 'Y' if s > 0 else '-Y', .0045)
    for x in (rungs if rungs is not None else np.arange(x0+.125, x1, .25)): ps.append(box(.030, w-.004, .010, (float(x), yc, z+.009), "SteelGalv", .0015, 1))
    return ps
def laid(yc, n, w=.30, z=2.810, r=(.007, .017), x0=-B/2, x1=B/2, mats=("Rubber",)*7+("PlasticBlack", "PlasticGrey", "PaintBlue")):
    """Cables lying in a tray: two loose layers with slow wander, tied at intervals."""
    ps = []; y = yc-w/2+.022; layer = 0; lo = z
    for i in range(n):
        q = R(*r); y += q
        if y > yc+w/2-.022: y = yc-w/2+.034+q; lo = z+2*r[1]*.72; layer += 1
        a = [R(-.008, .008)*(1+layer) for _ in range(6)]; zz = lo+q
        ps.append(sweep(curve([(x0+(x1-x0)*k/5, min(yc+w/2-q-.008, max(yc-w/2+q+.008, y+a[k])), zz+(R(-.003, .003) if layer else 0)) for k in range(6)], 4), q, mats[int(R(0, len(mats)-.01))], 8)); y += q+R(.0005, .006)
    return ps
def sprinkler(yc=1.10, z=2.900, xh=.34):
    ps = pipe([(-B/2, yc, z), (B/2, yc, z)], .024, "PaintRed", weld=False)
    for x in (-.72, .72): ps += [tube(.0275, .0236, .022, (x-.011, yc, z), 'X', "SteelGalv", .0008, 18)]+rod(x, yc, z+.026)[:1]+[cyl(.009, .010, (x, yc, z+.026), 'Z', "SteelDark", .0008, 6)]
    ps += [cyl(.032, .075, (-.62+.18, yc, z), 'X', "SteelDark", .004, 24), box(.03, .10, .018, (-.44+.0375, yc, z), "SteelDark", .004, 2)]           # grooved coupling
    ps += [cyl(.031, .070, (xh-.035, yc, z), 'X', "PaintRed", .004, 22), cyl(.019, .055, (xh, yc, z-.070), 'Z', "PaintRed", .003, 18), cyl(.013, .030, (xh, yc, z-.098), 'Z', "Brass", .001, 6)]
    ps += [sweep([(xh+s*.004, yc, z-.098), (xh+s*.013, yc, z-.110), (xh+s*.012, yc, z-.128), (xh, yc, z-.136)], .0022, "Brass", 6) for s in (-1, 1)]+[cyl(.0028, .032, (xh, yc, z-.132), 'Z', "PaintRed", 0, 8), cyl(.017, .0015, (xh, yc, z-.139), 'Z', "Brass", .0004, 16)]
    return ps
def light_bracket():
    """Fixture mount at the corridor centre: two struts, spine plate with slotted holes (underside z = 2.75), pull box, flexible tail to the tray."""
    ps = [strut(.62, (x, 0, 2.800), 'Y') for x in (-.42, .42)]+[y for x in (-.42, .42) for s in (-1, 1) for y in rod(x, s*.275, 2.775)]
    ps += [poly(rect(1.30, .130, ch=.018), .006, 'Z', (0, 0, 2.750), "PaintGrey", .002, 1, holes=[slot(.050, .012, (x, y), 3) for x in (-.56, -.15, .15, .56) for y in (-.038, .038)])]
    ps += [box(1.30, .005, .022, (0, s*.0655, 2.765), "PaintGrey", .0015, 1) for s in (-1, 1)]+bolts([(x, 0, 2.750) for x in (-.42, .42)], '-Z', .009)
    ps += [poly(rect(.13, .11, (0, 0), ch=.008), .055, 'Z', (.08, 0, 2.757), "PlasticGrey", .004, 2)]
    ps += [hose([(.08, .05, 2.785), (.09, .13, 2.80), (.12, .20, 2.86), (.16, .26, 2.895), (.22, .33, 2.868)], .010, "Rubber", pitch=.014, depth=.14, n=8)]+gland(.010, (.08, .055, 2.785), 'Y', "Brass")
    return ps
def ceil_panel(w, l):
    """Hinged perforated ceiling panel, face down, origin at hinge edge centre; extends to -Y by l."""
    H = [slot(.060, .010, (x, -l/2+y), 3) for x in np.linspace(-w/2+.15, w/2-.15, 7) for y in np.linspace(-.10, .10, 5)]
    ps = plain(poly(rect(w, l, (0, -l/2), ch=.022), .003, 'Z', (0, 0, 0), "PaintGrey", 0, 1, holes=H))
    ps += [poly(rect(w, l, (0, -l/2), ch=.022), .022, 'Z', (0, 0, .001), "PaintGrey", .002, 1, holes=[rect(w-.012, l-.012, (0, -l/2), ch=.018)])]
    ps += [poly(rect(w-.10, .030, (0, -l/2+y), ch=.011), .007, 'Z', (0, 0, -.006), "PaintGrey", .003, 2) for y in (-.165, .165)]
    for x in (-w*.30, w*.30): ps += [cyl(.0065, .07, (x-.035, .004, .006), 'X', "SteelRaw", .001, 10), box(.06, .036, .003, (x, -.020, -.0015), "SteelRaw", .0008, 1)]+bolts([(x+a, -.024, -.003) for a in (-.018, .018)], '-Z', .004)
    for x in (-w*.38, w*.38): d = dzus((0, 0, 0), .011); rot(d, x=90); ps += move(d, x, -l+.026, 0)
    return ps
PX, PY, PZ = -.575, 1.165, 2.738
def conduits_l():
    ps = []
    for y, z, r, m in ((-1.075, 2.90, .017, "SteelGalv"), (-1.125, 2.90, .013, "SteelGalv")): ps += pipe([(-B/2, y, z), (B/2, y, z)], r, m, weld=False)
    for x in (-.72, .72): ps += [strut(.16, (x, -1.10, 2.940), 'Y')]+[tube(r+.003, r*.98, .02, (x-.01, y, 2.90), 'X', "SteelGalv", .0006, 14) for y, r in ((-1.075, .017), (-1.125, .013))]+rod(x, -1.10, 2.93)
    return ps
def panel_frame():
    """Fixed channel frame that carries the hinged panels on the tray side."""
    ps = [box(.030, .97, .024, (x, .69, 2.752), "PaintDark", .003, 1) for x in (-1.065, -.080)]+[box(1.00, .030, .024, (PX, y, 2.752), "PaintDark", .003, 1) for y in (.205, 1.182)]
    for x in (-1.0, -.12): ps += rod(x, 1.182, 2.75)+rod(x, .205, 2.75)
    return ps
def ceil_a():
    ps = deck()+duct()+conduits_l()+sprinkler()+light_bracket()+tray(.42)+tray(.82)+laid(.42, 17)+laid(.82, 13, r=(.009, .021))
    for x in (-.72, .72): ps += trapeze(x, .22, 1.03)
    ps += panel_frame()+move(ceil_panel(.95, .955), PX, PY, PZ)
    return export("SM_Spine_CeilA", ps, col=[((0, 0, 2.98), (B, 3.6, .42))])

def ceil_b():
    """Same services after the shock: panel unlatched and caught by its stay wires, tray 2 lost rungs, loops of cable down to z = 2.17 on the +Y side."""
    ps = deck()+duct(joint=(.34,), spigot=-.48)+conduits_l()+sprinkler(xh=-.35)+light_bracket()+tray(.42)+laid(.42, 15)+tray(.82, rungs=[x for x in np.arange(-B/2+.125, B/2, .25) if not .1 < x < .8])+laid(.82, 6, r=(.009, .018))
    for x in (-.72, .72): ps += trapeze(x, .22, 1.03)
    A = 36; q = ceil_panel(.95, .955); rot(q, x=A); rot(q, y=1.2); ps += panel_frame()+move(q, PX, PY+.004, PZ)
    ca, sa = math.cos(math.radians(A)), math.sin(math.radians(A))
    for x in (-.44, .44):                                                                                   # stay wires from the frame to the free edge, eye bolts at both ends
        e = Vector((PX+x, PY-.925*ca, PZ-.925*sa+.030-x*.021)); t = Vector((PX+x, .205, 2.742)); ps += [sweep([t, e], .0022, "SteelRaw", 6), cyl(.007, .014, (t.x, t.y, 2.728), 'Z', "SteelDark", .001, 10), cyl(.006, .012, e-Vector((0, 0, .008)), 'Z', "SteelDark", .001, 10)]
    broken = box(.030, .296, .010, (0, 0, 0), "SteelGalv", .0015, 1); broken.rot(y=20, z=28, x=-24); ps.append(broken.move(.62, .83, 2.775))
    for i in range(10):                                                                                     # loops that slid through the missing rungs, clear of the panel
        x0, x1 = R(.06, .20), R(.66, .84); y = R(.70, .94); d = 2.17+.045*i+R(0, .02); xm = (x0+x1)/2+R(-.08, .08); r = R(.006, .0135); f = R(-.16, .06)
        ps += cab([(x0-.40, y, 2.835), (x0-.12, y, 2.832), (x0, y, 2.80), (x0+.06, y+f*.4, 2.66), (xm-.09, y+f, d+.035+r), (xm+.09, y+f, d+.03+r), (x1-.06, y+f*.4, 2.66), (x1, y, 2.80), (x1+.12, y, 2.832), (x1+.40, y, 2.835)], r, ["Rubber", "Rubber", "PlasticBlack", "PaintBlue", "PlasticGrey"][i % 5], n=6, sides=8)
    for x, y, d, r, m in ((.30, .60, 2.245, .010, "Rubber"), (.36, .66, 2.34, .007, "PaintRed"), (.44, .68, 2.42, .008, "Rubber")):                                   # torn ends
        ps += cab([(x-.40, y+.12, 2.832), (x-.10, y+.10, 2.815), (x-.01, y+.05, 2.70), (x+.02, y, (2.70+d)/2), (x+R(-.03, .05), y-.02, d+.045)], r, m, True, 7, 8)
    for x, r, m in ((-.72, .011, "Rubber"), (-.66, .008, "PaintBlue"), (-.60, .009, "PlasticBlack")):         # cables lying across the dropped panel and over its free edge
        P = lambda y: PZ-(PY-y)*sa/ca+.024+r-(x-PX)*.021
        ps += cab([(x-.45, .74, 2.836), (x-.14, .72, 2.815), (x-.02, .66, 2.62), (x+.01, .585, P(.585)+.02), (x+.02, .50, P(.50)), (x+.025, .42, P(.42)+.004), (x+.03, .386, P(.42)+.010), (x+.03+R(-.02, .02), .372, P(.42)-.004)], r, m, True, 7, 8)
    return export("SM_Spine_CeilB", ps, col=[((0, 0, 2.98), (B, 3.6, .42))])

# ------------------------------------------------------------------ security gate (portal, thickness along X, replaces a frame on a bay line)
def face(parts, d):
    """Turn a module authored facing -Y so that it faces d."""
    return rot(parts, z={'-X': -90, 'X': 90, 'Y': 180, '-Y': 0}[d])
def rhs(L, w, h, at, axis, mat="PaintDark", bv=.006): 
    d = {'X': (L, w, h), 'Y': (w, L, h), 'Z': (w, h, L)}[axis]; return box(*d, at, mat, bv, 3)
XL = .060                                                                                                    # leaf plane
def gate_frame():
    """Security portal: frame outline of the kit, header with top-hung track, lock post, fixed grille wings, pocket for the leaf on +Y."""
    T = .34; ringp = poly(ring_loop(), T, 'X', (-T/2, 0, 0), "PaintDark", .014, 3); ps = [ringp]
    cut(ringp, box(.115, 1.30, 2.60, (XL+.002, 1.65, 1.13), "PaintDark", 0))                                 # slot for the sliding leaf
    ps += face_flanges(T)
    # header: box girder, stiffeners, track channel with cover, bolted knees
    ps += [rhs(2.86, .20, .20, (-.03, 0, 2.325), 'Y', "PaintDark", .010), rhs(2.60, .022, .10, (-.141, 0, 2.325), 'Y', "PaintAccent", .004)]
    for y in np.linspace(-1.2, 1.2, 9): ps += [bolt((-.152, y, 2.325), '-X', .010)]
    tr = [(.010, 2.265), (.010, 2.455), (.125, 2.455), (.125, 2.265), (.113, 2.265), (.113, 2.443), (.022, 2.443), (.022, 2.265)]
    ps.append(poly([(a, b) for a, b in tr][::-1], 3.04, 'Z', (0, 0, 0), "PaintDark", .003, 2)); q = ps[-1]; q.M = Matrix(((1, 0, 0, 0), (0, 0, 1, -.78), (0, 1, 0, 0), (0, 0, 0, 1))) @ q.M
    ps += [box(.004, 2.06, .10, (.129, .24, 2.385), "PaintAccent", .001, 1)]+bolts([(.131, y, 2.385) for y in np.linspace(-.70, 1.18, 7)], 'X', .008)
    ps += [box(.10, .050, .028, (XL+.008, y, 2.279), "SteelRaw", .002, 1) for y in (-.765, )]                # end stop
    for s in (-1, 1):                                                                                        # wire mesh lintel between header and frame soffit
        ps += [cyl(.0085, .33, (-.05, s*y, 2.41), 'Z', "SteelDark", .001, 10) for y in np.linspace(.06, .92, 9)]
    ps += [box(.05, 2.05, .012, (-.05, 0, 2.565), "SteelDark", .003, 1)]
    # posts beside the clear opening of 1.40
    for s in (-1, 1):
        ps += [rhs(2.235, .150, .120, (-.055, s*.762, 1.1175), 'Z', "PaintDark", .010), rhs(.26, .19, .16, (-.055, s*.782, .13), 'Z', "PaintDark", .012)]
        ps += bolts([(-.151, s*(.782+a), z) for a in (-.05, .05) for z in (.07, .20)], '-X', .011)
        for x, d in ((-.131, '-X'),): ps += [box(.010, .055, 1.55, (x, s*.762, 1.22), "SteelDark", .003, 1)]+bolts([(x-.005, s*.762, z) for z in (.50, .86, 1.22, 1.58, 1.94)], d, .008)
        ps += [poly([(s*.7030, .28), (s*.7030, 1.10), (s*.7000, 1.10), (s*.7000, .28)][::s], .150, 'X', (-.13, 0, 0), "PaintAccent", .0012, 1)]  # cart guard
        # fixed grille wings
        ya, yb = s*.822, s*1.415; ym = (ya+yb)/2; L = abs(yb-ya)
        ps += [rhs(L+.05, .060, .110, (-.07, ym, .055), 'Y', "PaintDark", .006), rhs(L+.05, .014, .060, (-.07, ym, 1.06), 'Y', "PaintDark", .003), rhs(L+.05, .014, .060, (-.07, ym, 1.72), 'Y', "PaintDark", .003), rhs(L+.05, .060, .050, (-.07, ym, 2.21), 'Y', "PaintDark", .005)]
        ps += [cyl(.0115, 2.12, (-.07, s*y, .095), 'Z', "SteelDark", .001, 14) for y in np.linspace(.905, 1.325, 5)]
        ps += [box(.012, L+.03, .34, (-.07, ym, .30), "PaintGrey", .003, 1)]+[box(.010, L*.75, .030, (-.077, ym, z), "PaintGrey", .004, 2) for z in (.24, .32)]
        # knee gussets under the header
        k = [(s*.84, 2.225), (s*1.02, 2.225), (s*.84, 2.02)]; ps.append(poly(k if s < 0 else k[::-1], .014, 'X', (-.035, 0, 0), "PaintAccent", .004, 2))
        # shoes as on the bay frames
        sh = [(1.20, 0), (1.99, 0), (1.99, .30), (1.31, .30), (1.20, .10)]
        shoe = poly(sh if s > 0 else [(-a, b) for a, b in sh][::-1], T+.09, 'X', (-(T+.09)/2, 0, 0), "PaintDark", .012, 3); ps.append(shoe)
        if s > 0: cut(shoe, box(.115, 1.3, .50, (XL+.002, 1.65, .25), "PaintDark", 0))
        ps += bolts([(x, s*1.20, .05) for x in (-.16, -.08)], '-Y' if s > 0 else 'Y', .012)
    # lock keep on the -Y post, cable to the header, status repeater
    ps += [box(.060, .055, .36, (.050, -.795, 1.14), "PaintDark", .006), box(.012, .060, .30, (.086, -.795, 1.14), "SteelRaw", .003, 1)]+bolts([(.092, -.795, z) for z in (1.02, 1.26)], 'X', .008)
    ps += [cyl(.014, .004, (.060, -.7675, z), 'Y', "PlasticBlack", 0, 18) for z in (1.09, 1.20)]
    ps += pipe([(.055, -.800, 1.32), (.055, -.800, 2.30)], .0095, "SteelGalv", weld=False)+[box(.012, .034, .016, (.050, -.800, z), "SteelDark", .002, 1) for z in (1.55, 1.95)]
    # floor track, flush: slotted bar with guide groove, drained
    ps += [box(.030, 2.90, .012, (XL-.034, .66, -.006+.0008), "SteelRaw", .002, 1), box(.030, 2.90, .012, (XL+.034, .66, -.006+.0008), "SteelRaw", .002, 1), *plain(box(.040, 2.90, .004, (XL, .66, -.012), "PlasticBlack"))]
    ps += [csk((XL+a, y, .0010), .007) for a in (-.034, .034) for y in np.linspace(-.70, 1.30, 7)]
    # leaf pocket outside the hull line
    pk = [(-.060, 1.95), (-.060, 2.31), (.180, 2.31), (.180, 1.95), (.166, 1.95), (.166, 2.296), (-.046, 2.296), (-.046, 1.95)]; ps += plain(poly(pk, 2.52, 'Z', (0, 0, -.02), "PaintDark"), box(.24, .36, .014, (.060, 2.13, 2.507), "PaintDark"))
    return export("SM_Spine_GateFrame", ps, col=[((0, s*1.205, 1.55), (T, 1.01, 3.1)) for s in (-1, 1)]+[((0, 0, 2.70), (T, 2.4, .90))])

def gate_leaf():
    """Sliding leaf (closed position, slides +Y by 1.50): RHS frame, bars, kick plate, lock box with status lens on both faces."""
    y0, y1, z0, z1 = -.752, .752, .022, 2.245; w = .050; ps = []
    for y in (y0+.032, y1-.032): ps.append(rhs(z1-z0, w, .064, (XL, y, (z0+z1)/2), 'Z', "PaintAccent", .007))
    for z, h in ((z0+.04, .08), (.52, .050), (1.44, .044), (z1-.032, .064)): ps.append(rhs(y1-y0-.10, w-.004, h, (XL, 0, z), 'Y', "PaintAccent", .006))
    ys = [-.576+.1048*i for i in range(12)]
    for y in ys: ps += [cyl(.0125, 1.68, (XL, y, .53), 'Z', "SteelRaw", .001, 16)]+[tube(.0175, .0123, .006, (XL, y, z), 'Z', "SteelDark", .0015, 14) for z in (.545, 1.412, 1.462)]
    # kick plate: pressed sheet each side, welded in
    for s, d in ((-1, '-X'), (1, 'X')):
        k = [poly(rect(1.37, .385, ch=.03), .006, 'Y', (0, -.006, 0), "PaintGrey", .002, 1), poly(rect(1.20, .20, ch=.045), .012, 'Y', (0, -.014, 0), "PaintGrey", .005, 3)]+bolts([(a, -.006, b) for a in np.linspace(-.64, .64, 6) for b in (-.165, .165)], '-Y', .0065)
        ps += move(face(k, d), XL+s*.012, 0, .300)
    # hangers: twin rollers on brackets, running in the header track
    for y in (-.52, .52):
        ps += [box(.012, .20, .13, (XL, y, 2.300), "SteelDark", .004, 2), box(.040, .22, .018, (XL, y, 2.252), "SteelDark", .003, 1)]
        for a in (-.058, .058): ps += [cyl(.034, .018, (XL-.027, y+a, 2.345), 'X', "SteelRaw", .003, 24), cyl(.034, .018, (XL+.009, y+a, 2.345), 'X', "SteelRaw", .003, 24), bolt((XL+.027, y+a, 2.345), 'X', .009)]
    ps += [box(.018, .10, .030, (XL, y, .006), "PlasticBlack", .003, 1) for y in (-.62, .62)]                # floor guide shoes
    # lock box: housed between two extra stiles, both faces finished
    ly, lz = -.600, 1.14; ps += [box(.112, .205, .40, (XL, ly, lz), "PaintDark", .009, 3)]
    for s, d in ((-1, '-X'), (1, 'X')):
        f = [poly(rect(.180, .370, ch=.014), .008, 'Y', (0, -.008, 0), "PaintGrey", .003, 2)]+bolts([(a, -.008, b) for a in (-.074, .074) for b in (-.168, .168)], '-Y', .0055)
        f += [lathe([(0, 0), (.032, 0), (.032, .010), (.026, .016), (.021, .016), (.021, .008), (0, .008)], (0, -.008, .105), '-Y', "SteelDark", .0015, 28), lathe([(0, 0), (.0205, 0), (.0195, .006), (.012, .012), (0, .014)], (0, -.012, .105), '-Y', "EmisRed", .0008, 24)]
        f += [cyl(.022, .010, (.030, -.008, .015), '-Y', "SteelRaw", .002, 24), *plain(box(.0045, .002, .018, (.030, -.0185, .015), "PlasticBlack")), poly(rect(.052, .070, (-.035, .015), ch=.004), .004, 'Y', (0, -.011, 0), "PlasticBlack", .001, 1)]
        for i in range(12): f.append(box(.0115, .004, .0115, (-.035-.0155+.0155*(i % 3), -.0125, .015+.024-.016*(i//3)), "PlasticGrey", .0015, 1))
        if s > 0: f += [cyl(.019, .018, (0, -.008, -.090), '-Y', "SteelRaw", .003, 24), box(.030, .016, .125, (0, -.036, -.125), "SteelRaw", .005, 3), cyl(.012, .030, (0, -.018, -.090), '-Y', "SteelRaw", .001, 16)]                      # release lever, corridor east side only
        else: f += [poly(rect(.10, .055, (0, -.105), ch=.006), .004, 'Y', (0, -.011, 0), "SteelRaw", .001, 1)]+[cyl(.004, .002, (a, -.011, -.105), '-Y', "SteelDark", 0, 8) for a in (-.04, .04)]                                              # blanked on the west side
        ps += move(face(f, d), XL+s*.056, ly, lz)
    ps += [cyl(.0125, .058, (XL, -.792, z), 'Y', "SteelRaw", .0025, 18) for z in (1.09, 1.20)]              # bolts thrown into the keep
    # energy-chain style hose from the lock box to the hanger
    ps += [hose([(XL+.030, ly+.045, lz+.20), (XL+.045, ly+.050, 1.60), (XL+.040, ly+.030, 1.95), (XL+.020, ly+.070, 2.24)], .0105, "Rubber", pitch=.012, n=10)]+gland(.0105, (XL+.030, ly+.045, lz+.198), 'Z', "Brass")
    ps += [tube(.0145, .0100, .014, (XL+.043, ly+.044, z), 'Z', "SteelDark", .001, 14) for z in (1.44, 1.86)]
    # pull handle and warning plate wired to the bars (approach side -X only)
    for s in (-1, 1): h = dhandle(.34, (0, 0, 0), .055, .010, "SteelRaw", vert=True); ps += move(face(h, '-X' if s < 0 else 'X'), XL+s*.024, -.720, 1.72)
    # the plate is sandwiched against five bars: dark painted back, two clamp flats behind the bars, studs with nuts between them
    sg = sign("NO_ENTRY", .50, (0, 0, 0), False)+plain(poly(rect(.514, .139, ch=.008), .005, 'Y', (0, -.003, 0), "PaintDark"))+[box(.004, .012, .115, (s*.253, .007, 0), "PaintDark", .001, 1) for s in (-1, 1)]
    for z in (-.040, .040):
        sg += [poly(rect(.488, .024, (0, z), ch=.006), .005, 'Y', (0, .0312, 0), "PaintDark", .001, 1)]
        for a in (-.1600, .0498, .1546): sg += [cyl(.0032, .046, (a, .000, z), 'Y', "SteelRaw", .0005, 10), bolt((a, .0362, z), 'Y', .0062, "SteelGalv"), bolt((a, -.0036, z), '-Y', .005)]
    face(sg, '-X'); ps += move(sg, XL-.018, .16, 1.64)
    return export("SM_Spine_GateLeaf", ps, col=[((XL, 0, 1.13), (.09, 1.50, 2.24))])

# ------------------------------------------------------------------ end wall
def end_wall():
    """Corridor bulkhead, front faces -X, plate face on x = 0: stiffened pressure plate, blanked-off personnel flange, cable transit, frame number."""
    ps = [poly(ring_loop(), .17, 'Y', (0, -.12, 0), "PaintDark", .012, 3)]                                   # ring matches the portal frame section
    ps += plain(poly([(-2.0, -.02), (2.0, -.02), (2.0, 3.45), (-2.0, 3.45)], .05, 'Y', (0, .05, 0), "PaintDark"))
    def off(d): return [(-1.30-d, 0), (-1.30-d, .42+d*.3), (-1.42-d, .58+d*.3), (-1.42-d, 2.02+d*.4), (-.98-d*.6, 2.72+d), (.98+d*.6, 2.72+d), (1.42+d, 2.02+d*.4), (1.42+d, .58+d*.3), (1.30+d, .42+d*.3), (1.30+d, 0)]
    a, b = off(.03), off(.15); ps.append(poly(a+b[::-1], .022, 'Y', (0, -.142, 0), "PaintDark", .005)); m = [((p[0]+q[0])/2, (p[1]+q[1])/2) for p, q in zip(a, b)]
    for i in range(len(m)-1):
        k = max(1, int(math.dist(m[i], m[i+1])/.22)); ps += [bolt((m[i][0]+(m[i+1][0]-m[i][0])*(j+.5)/k, -.142, m[i][1]+(m[i+1][1]-m[i][1])*(j+.5)/k), '-Y', .012) for j in range(k)]
    C = 1.20                                                                                                # flange centre height
    ps.append(poly([(-1.44, -.02), (1.44, -.02), (1.44, 2.05), (1.0, 2.74), (-1.0, 2.74), (-1.44, 2.05)], .03, 'Y', (0, 0, 0), "PaintGrey", .004, 2, holes=[circle(.60, (0, C), 48)]))
    # T-stiffeners with coped ends and gussets
    for x in (-.98, .98): ps += [box(.014, .085, 2.70 if x < 0 else 2.70, (x, -.042, 1.35), "PaintGrey", .003, 1), poly(rect(.075, 2.70, (x, 1.35)), .014, 'Y', (0, -.098, 0), "PaintGrey", .004, 2)]
    for z in (.34, 2.06):
        ps += [box(1.95, .085, .014, (0, -.042, z), "PaintGrey", .003, 1), poly(rect(1.885, .075, (0, z)), .014, 'Y', (0, -.0985, 0), "PaintGrey", .004, 2)]
        for s in (-1, 1):
            ps += [box(.42, .060, .012, (s*1.20, -.030, z), "PaintGrey", .003, 1)]
            d = .24 if z < 1 else -.24; g = [(s*.70, z), (s*.975, z), (s*.975, z+d)]; ps.append(poly(g if (s > 0) == (d > 0) else g[::-1], .012, 'Y', (0, -.055, 0), "PaintGrey", .003, 1))
    for z in (.34, 2.06): ps += [weld((-.97, -.002, z+q), (.97, -.002, z+q), .0070, "PaintGrey") for q in (-.010, .010)]
    # blanked-off personnel flange: machined ring, gasket, dished cover, studs, lifting bows
    ps.append(lathe([(.585, -.02), (.755, -.02), (.755, .055), (.745, .065), (.600, .065), (.585, .055), (.585, -.02)], (0, 0, C), '-Y', "PaintDark", .005, 72, 2))
    ps.append(lathe([(0, .070), (.735, .070), (.735, .104), (.725, .112), (.575, .112), (.545, .119), (.500, .146), (.40, .176), (.25, .198), (.10, .206), (0, .207)], (0, 0, C), '-Y', "PaintGrey", .004, 72, 2, slice=9))
    ps += plain(lathe([(.60, .064), (.712, .064), (.712, .071), (.60, .071), (.60, .064)], (0, 0, C), '-Y', "Rubber", 0, 60))
    for i in range(24):
        q = 2*math.pi*(i+.5)/24; x, z = .672*math.cos(q), C+.672*math.sin(q); ps += [cyl(.0085, .032, (x, -.112, z), '-Y', "SteelRaw", .001, 10), bolt((x, -.110, z), '-Y', .0165)]
    for s in (-1, 1): ps += [sweep(fillet([(s*.33, -.170, C-.09), (s*.33, -.245, C-.09), (s*.33, -.245, C+.09), (s*.33, -.170, C+.09)], .025, 5), .010, "SteelRaw", 12)]
    for z in (C-.26, C+.26):                                                                                # davit hinge on local -X
        ps += [cyl(.026, .13, (-.820, -.130, z-.065), 'Z', "PaintAccent", .004, 24), poly([(-.835, z-.045), (-.60, z-.030), (-.60, z+.030), (-.835, z+.045)], .024, 'Y', (0, -.140, 0), "PaintAccent", .005, 2), box(.07, .115, .10, (-.850, -.060, z), "PaintDark", .006), bolt((-.820, -.130, z+.065), 'Z', .016), bolt((-.655, -.140, z), '-Y', .012)]
    ps.append(cyl(.016, .80, (-.820, -.130, C-.40), 'Z', "SteelRaw", .002, 18))
    ps += [cyl(.019, .035, (.10, -.200, C+.30), '-Y', "Brass", .001, 6)]+pipe([(.10, -.225, C+.30), (.10, -.262, C+.30), (.10, -.262, C+.235)], .010, "Brass", weld=False)+[cyl(.0165, .030, (.10, -.262, C+.235), '-Z', "Brass", .001, 6)]   # vent plug
    # pressure tapping of the far side: root valve and gauge on local -X
    ps += gauge((-1.20, -.030, 1.52), .055, 35)+[box(.09, .018, .20, (-1.20, -.009, 1.47), "SteelDark", .003, 1)]+pipe([(-1.20, -.046, 1.44), (-1.20, -.046, 1.24), (-1.20, .02, 1.24)], .009, "Copper", weld=False)
    ps += [cyl(.021, .05, (-1.20, -.046, 1.29), 'Z', "Brass", .002, 6), cyl(.009, .045, (-1.20, -.060, 1.315), '-Y', "SteelRaw", .001, 12), box(.012, .010, .075, (-1.20, -.100, 1.30), "PaintRed", .003, 2), tube(.028, .010, .008, (-1.20, 0, 1.24), '-Y', "SteelDark", .002, 24)]
    # multi-cable transit on local +X, upper course: frame, rubber modules, cables sweeping up to gland boxes in the ring soffit
    tx, tz = .52, 2.37; ps.append(poly(rect(.46, .34, (tx, tz), ch=.02), .070, 'Y', (0, -.070, 0), "PaintDark", .006, 2, holes=[rect(.36, .24, (tx, tz))]))
    ps += bolts([(tx+q, -.070, tz+w) for q in (-.205, -.07, .07, .205) for w in (-.147, .147)]+[(tx+q, -.070, tz) for q in (-.205, .205)], '-Y', .007)
    for i in range(6):
        for j in range(4): ps += plain(box(.0575, .050, .0575, (tx-.15+.06*i, -.034, tz-.09+.06*j), "Rubber"))
    ps.append(box(.36, .052, .010, (tx, -.036, tz), "SteelRaw", .001, 1))
    for n, (i, j, r, mt) in enumerate(((0, 3, .015, "Rubber"), (1, 3, .012, "Rubber"), (2, 3, .017, "PlasticBlack"), (4, 3, .013, "Rubber"), (0, 1, .011, "PaintBlue"), (1, 1, .014, "Rubber"), (3, 1, .012, "PlasticGrey"), (4, 0, .016, "Rubber"))):
        x, z = tx-.15+.06*i, tz-.09+.06*j; ps += cab([(x, -.03, z), (x, -.075, z+.002), (x+R(-.01, .01), -.105+.010*(j == 3)-.02*(j < 2), z+.06), (x+R(-.02, .02), -.100+.015*(j == 3)-.02*(j < 2), (z+2.74)/2+.03), (x+R(-.01, .01), -.090, 2.76)], r, mt, n=7, sides=9)
    ps.append(box(.42, .10, .028, (tx, -.085, 2.712), "SteelDark", .004, 2))
    # frame number on the calm upper course, warning plate and kick strip below
    ps += stencil("F-13", .23, (-.42, 0, 2.38))
    ps += [poly(rect(2.56, .125, (0, .085), ch=.0), .012, 'Y', (0, -.012, 0), "PaintDark", .004, 2)]+bolt_line((-1.2, -.012, .085), (1.2, -.012, .085), 9, '-Y', .009)
    ps += sign("PRESSURE", .30, (1.21, -.002, 1.50))
    return export("SM_Spine_EndWall", face(ps, '-X'), col=[((-.04, 0, 1.6), (.40, 4.0, 3.3))])

# ------------------------------------------------------------------ collapse: deformed sheet metal
def jag(amp, n):
    """Random tear line: piecewise linear teeth, 0..amp."""
    if not amp: return lambda t: 0.0
    xs = sorted(R(0, 1) for _ in range(max(5, n))); ys = [amp*(R(0, 1)**2.6*.85+R(0, .15)) for _ in xs]; return lambda t: float(np.interp(t, xs, ys))
def gridsolid(P, UV, t, mat, closed=False, smooth=75):
    """Thin solid from a point grid P[i][j]; closed joins the last i-row to the first (tubes)."""
    P = np.asarray(P, float); n0, n1 = P.shape[:2]
    if closed: du = np.roll(P, -1, 0)-np.roll(P, 1, 0)
    else: du = np.gradient(P, axis=0)
    dv = np.gradient(P, axis=1); N = np.cross(du, dv); N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    A, Bk = P+N*t/2, P-N*t/2; bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); uv = {}
    va = [[bm.verts.new(A[i, j]) for j in range(n1)] for i in range(n0)]; vb = [[bm.verts.new(Bk[i, j]) for j in range(n1)] for i in range(n0)]
    rng = range(n0) if closed else range(n0-1)
    def fc(q, w):
        f = bm.faces.new(q)
        for l, c in zip(f.loops, w): l[uvl].uv = c
    for i in rng:
        k = (i+1) % n0
        for j in range(n1-1):
            w = (UV[i][j], (UV[k][j] if k else (UV[i][j][0]+.05, UV[i][j][1])), (UV[k][j+1] if k else (UV[i][j+1][0]+.05, UV[i][j+1][1])), UV[i][j+1])
            for q in ((0, 1, 2), (0, 2, 3)):                                                                # same diagonal on both skins, or thin sheets poke through themselves
                c = ((i, j), (k, j), (k, j+1), (i, j+1)); fc([va[c[r][0]][c[r][1]] for r in q], [w[r] for r in q]); fc([vb[c[r][0]][c[r][1]] for r in q[::-1]], [w[r] for r in q[::-1]])
        for j in (0, n1-1): fc((va[i][j], va[k][j], vb[k][j], vb[i][j]), [UV[i][j]]*4)
    if not closed:
        for i in (0, n0-1):
            for j in range(n1-1): fc((va[i][j], va[i][j+1], vb[i][j+1], vb[i][j]), [UV[i][j]]*4)
    p = Part(hs._me(bm), mat, .002, raw=True, uv=True, smooth=smooth); return p
def sheet(fn, nu, nv, size, t=.003, mat="PaintGrey", tear=(0, 0, 0, 0), curl=0.0, teeth=14, nz=0.0, nf=3.0, smooth=75, dents=(), creases=(), ufn=None):
    """Deformed plate: fn(u, v) -> point. tear = depth of the torn margin on (u0, u1, v0, v1), curl bends torn margins out of plane."""
    a = [jag(x, teeth) for x in tear]; o = Vector((R(0, 90), R(0, 90), R(0, 90))); P = np.zeros((nu+1, nv+1, 3)); UV = [[None]*(nv+1) for _ in range(nu+1)]; C = np.zeros((nu+1, nv+1))
    for i in range(nu+1):
        for j in range(nv+1):
            u, v = i/nu, j/nv; uu = a[0](v)+(1-a[0](v)-a[1](v))*u; vv = a[2](u)+(1-a[2](u)-a[3](u))*v
            P[i, j] = fn(uu, vv)[:]; UV[i][j] = (ufn(uu) if ufn else uu*size[0], vv*size[1])
            for k, (d, q) in enumerate(((u, v), (1-u, v), (v, u), (1-v, u))):
                if tear[k]: C[i, j] += curl*max(0, 1-d/.13)**2*(mn.noise(Vector((q*teeth*.6, k*7.3, o.x)))*2.2+.35)
            for du, dv, r, h in dents: C[i, j] += h*max(0, 1-math.hypot((uu-du)*size[0], (vv-dv)*size[1])/r)**1.5
            for cu, cv, an, wd, h in creases: C[i, j] += h*max(0, 1-abs((uu-cu)*size[0]*math.cos(an)+(vv-cv)*size[1]*math.sin(an))/wd)
            if nz: C[i, j] += nz*mn.noise(Vector(P[i, j])*nf+o)
    N = np.cross(np.gradient(P, axis=0), np.gradient(P, axis=1)); N /= np.maximum(np.linalg.norm(N, axis=2, keepdims=True), 1e-9)
    return gridsolid(P+N*C[..., None], UV, t, mat, False, smooth)
def cross(w, corr=None, lip=.026, swage=()):
    """Cross-section knots (x, offset) of a sheet: trapezoidal deck, or flat panel with return lips and pressed swages at x."""
    if corr:
        p, d = corr; n = int(round(w/p)); o = []
        for i in range(n): x = -w/2+i*p; o += [(x, 0), (x+.20*p, 0), (x+.40*p, 0), (x+.50*p, d), (x+.70*p, d), (x+.90*p, d)]
        return o+[(w/2, 0), (w/2+.018, 0)]
    f = [-w/2]
    for x in sorted(swage): f += [x-.028, x-.014, x+.014, x+.028]
    f.append(w/2); o = [(-w/2, -lip), (-w/2, -lip*.5)] if lip else []
    for i, (a, b) in enumerate(zip(f, f[1:])):
        up = (i % 4) in (1, 2, 3); n = 1 if up else max(1, int(round((b-a)/.060)))
        for k in range(n): o.append((a+(b-a)*k/n, .010 if (i % 4) in (2, 3) else 0))
    return o+[(w/2, 0)]+([(w/2, -lip*.5), (w/2, -lip)] if lip else [])
def bent(w, L, th, t=.003, mat="PaintGrey", nu=None, nv=None, corr=None, twist=0.0, lip=0, swage=(), quilt=0, **k):
    """Plate folded along its length: th = [(fraction, heading deg)], 0 = local +Z, positive bends towards local -Y.
    corr = (pitch, depth) trapezoidal deck profile across the width; lip = return edge; quilt = tufting depth on a 0.11 m grid."""
    N = 240; q = np.linspace(0, 1, N+1); an = np.radians(np.interp(q, [a for a, _ in th], [b for _, b in th])); st = L/N
    Y = -np.concatenate([[0], np.cumsum(np.sin((an[1:]+an[:-1])/2))])*st; Z = np.concatenate([[0], np.cumsum(np.cos((an[1:]+an[:-1])/2))])*st
    kn = cross(w, corr, lip, swage) if (corr or lip) else [(-w/2+w*i/(nu or max(6, int(w/.055))), 0) for i in range((nu or max(6, int(w/.055)))+1)]
    K = np.arange(len(kn))/(len(kn)-1); KX = [a for a, _ in kn]; KO = [b for _, b in kn]; m = np.concatenate([[0], np.cumsum([math.dist(a, b) for a, b in zip(kn, kn[1:])])])
    def fn(u, v):
        x, o = np.interp(u, K, KX), np.interp(u, K, KO); y, z, a = np.interp(v, q, Y), np.interp(v, q, Z), np.interp(v, q, an)
        if quilt: o += quilt*(abs(math.sin(math.pi*(x/.11+v*L/.11)/1.414)*math.sin(math.pi*(x/.11-v*L/.11)/1.414))**.55)
        g = math.radians(twist)*v; y += -math.cos(a)*o; z += -math.sin(a)*o; return Vector((x*math.cos(g)-y*math.sin(g)*.3, y+x*math.sin(g), z))
    nv = nv or max(8, int(L/.05)); return sheet(fn, len(kn)-1, nv, (w, L), t, mat, ufn=lambda u: float(np.interp(u, K, m)), **k)
def orient(parts, o, w, l):
    """Place parts so that local X -> w, local Z -> l (made orthogonal), origin -> o."""
    Z = Vector(l).normalized(); X = Vector(w); X = (X-Z*X.dot(Z)).normalized(); Y = Z.cross(X); M = Matrix((X, Y, Z)).transposed().to_4x4(); M.translation = o; ps = flat(parts)
    for p in ps: p.M = M @ p.M
    return ps
def along(path, n, up=(0, 0, 1)):
    """n+1 equally spaced (point, tangent, side, up) frames on a smooth path."""
    P = curve(path, 16); L = np.concatenate([[0], np.cumsum([(b-a).length for a, b in zip(P, P[1:])])]); A = np.array([p[:] for p in P]); s = np.linspace(0, L[-1], n+1); Q = [Vector([np.interp(x, L, A[:, k]) for k in range(3)]) for x in s]; o = []
    for i, p in enumerate(Q): T = (Q[min(i+1, n)]-Q[max(i-1, 0)]).normalized(); S = T.cross(Vector(up)).normalized(); o.append((p, T, S, S.cross(T)))
    return o, L[-1]
def bentbar(path, prof, n, mat="PaintDark", up=(0, 0, 1), bv=.003, pinch=(), twist=0):
    """Rolled section swept along a bent path; prof in (side, up). pinch = [(t, width, amount)] locally crushes the section height."""
    F, L = along(path, n, up); loops = []
    for i, (p, T, S, U) in enumerate(F):
        t = i/n; k = 1-sum(a*max(0, 1-abs(t-c)/w) for c, w, a in pinch); g = math.radians(twist)*t; S2, U2 = S*math.cos(g)+U*math.sin(g), U*math.cos(g)-S*math.sin(g)
        loops.append([p+S2*a*(1+(1-k)*.35)+U2*b*k for a, b in prof])
    return loft(loops, mat, bv, 1, closed=False, slice=9)
def crushed_duct(path, n, up=(0, 0, 1), w=DW, h=DH, crush=(), tear=(0, 0), curl=.0, mat="SteelGalv", joints=(), nz=.010, seams=True, t=.0024):
    """Rectangular duct flattened and folded along a path; crush = [(t, half width, amount)]; joints = flange frames at path fractions."""
    F, L = along(path, n, up); nw, nh = 18, 9; pr = [(-1+2*i/nw, -1) for i in range(nw)]+[(1, -1+2*i/nh) for i in range(nh)]+[(1-2*i/nw, 1) for i in range(nw)]+[(-1, 1-2*i/nh) for i in range(nh)]
    m = len(pr); o = Vector((R(0, 90), R(0, 90), R(0, 90))); a0, a1 = jag(tear[0], 11), jag(tear[1], 11); tri = lambda x: abs(2*((x/6.2832) % 1.0)-1)*2-1
    cr = [(R(0, 1), R(-1, 1), R(-1.1, 1.1), R(.06, .13), R(.014, .038)*(1 if R(0, 1) > .35 else -1), f, max([c[2]*max(.25, 1-abs(0)) for c in crush] or [.4])) for f in range(4) for _ in range(int(L*4))]; per = np.cumsum([0]+[math.hypot((pr[(i+1) % m][0]-pr[i][0])*w/2, (pr[(i+1) % m][1]-pr[i][1])*h/2) for i in range(m)])
    def sec(t, a, b, grow=0.0):
        c = min(.92, sum(k*max(0, 1-abs(t-q)/d)**.8 for q, d, k in crush)); sx = w/2*(1+.22*c)+grow; sy = h/2*(1-.80*c)+grow; x, y = a*sx, b*sy
        if abs(b) == 1: y -= b*c*h*.10*(1-a*a)*(1 if b > 0 else .4); y += b*.006*(1-a*a)
        fold = sum(k*tri((t-q)/d*8.0+a*1.6)*max(0, 1-abs(t-q)/d) for q, d, k in crush); y += fold*.034*(a if abs(b) == 1 else a*.8); x += fold*.022*b
        near = min(1, .42+sum(k*max(0, 1-abs(t-q)/(d*2.2)) for q, d, k in crush))                             # random ridge creases, stronger near the crushed zones
        for ct, ca, an, wd, hh, fc, _ in cr:
            if fc < 2 and abs(b) == 1 and (b > 0) == (fc == 0): y += b*hh*near*(1-a**6)*max(0, 1-abs((t-ct)*L*math.cos(an)+(a-ca)*w/2*math.sin(an))/wd)*max(0, 1-abs(t-ct)*L/.45)
            if fc > 1 and abs(a) == 1 and (a > 0) == (fc == 2): x += a*hh*near*(1-b**4)*max(0, 1-abs((t-ct)*L*math.cos(an)+(b-ca)*h/2*math.sin(an))/wd)*max(0, 1-abs(t-ct)*L/.45)
        return x, y
    def pt(t, a, b, grow=0.0):
        f = min(max(t, 0), 1)*n; i = min(int(f), n-1); q = f-i; A, B2 = F[i], F[i+1]; p, S, U = A[0].lerp(B2[0], q), A[2].lerp(B2[2], q), A[3].lerp(B2[3], q); x, y = sec(t, a, b, grow); P = p+S*x+U*y
        return P+(S*a*(abs(a) == 1)+U*b*(abs(b) == 1))*nz*mn.noise(P*5+o)*1.4 if not grow else P
    G, UV = [], []
    for k, (a, b) in enumerate(pr):
        t0, t1 = a0(k/m), 1-a1(k/m); row, ur = [], []
        for i in range(n+1):
            v = i/n; tt = t0+(t1-t0)*v; P = pt(tt, a, b)
            for e, tr in ((v, tear[0]), (1-v, tear[1])):
                if tr and curl: P = P+(F[min(n, int(tt*n))][2]*a*(abs(a) == 1)+F[min(n, int(tt*n))][3]*b*(abs(b) == 1))*curl*max(0, 1-e/.10)**2*(mn.noise(Vector((k*.33, e > .5, o.y)))*1.6+.55)
            row.append(P[:]); ur.append((per[k], tt*L))
        G.append(row); UV.append(ur)
    ps = [gridsolid(G, UV, t, mat, True)]
    for q in joints:                                                                                        # angle-iron joint frames follow the crushed section
        cs = [(-1, -1), (1, -1), (1, 1), (-1, 1)]; e = .004/L; lp = []
        for tt, g in ((q-e, .001), (q-e, .030), (q+e, .030), (q+e, .001)): lp.append([pt(tt, a, b, g) for a, b in cs])
        ps.append(loft(lp, mat, .001, 1)); f = F[min(n, int(q*n))]
        for a, b in [(x, y) for x in (-.8, -.27, .27, .8) for y in (-1, 1)]+[(x, 0) for x in (-1, 1)]:
            c = bolt((0, 0, 0), 'Z', .0055); P = pt(q, a, b, .016); c.M = Matrix.Translation(P+f[1]*.005) @ Vector((0, 0, 1)).rotation_difference(f[1]).to_matrix().to_4x4() @ c.M; ps.append(c)
    return ps
def bent_tray(path, n=26, w=.30, up=(0, 0, 1), twist=0, miss=()):
    """Ladder tray buckled along a path."""
    F, L = along(path, n, up); ps = []; o = [(0, 0), (.020, 0), (.020, .004), (.004, .004), (.004, .062), (.013, .062), (.013, .066), (0, .066)]
    def side(sg): return bentbar(path, [(sg*(w/2-a), b) for a, b in o][::sg], n, "SteelGalv", up, .0008, twist=twist)
    ps += [side(1), side(-1)]; k = int(L/.25)
    for i in range(k):
        if i in miss: continue
        f = F[int((i+.5)/k*n)]; g = math.radians(twist)*(i+.5)/k; S2, U2 = f[2]*math.cos(g)+f[3]*math.sin(g), f[3]*math.cos(g)-f[2]*math.sin(g); r = box(.030, w-.004, .010, (0, 0, 0), "SteelGalv", .0012, 1); M = Matrix((f[1], -S2, U2)).transposed().to_4x4(); M.translation = f[0]+U2*.009; r.M = M @ r.M; ps.append(r)
    return ps
def hull(size, n=16, mat="Concrete", bv=.006):
    """Broken chunk: bevelled convex hull of random points."""
    bm = bmesh.new()
    for _ in range(n): v = Vector((R(-1, 1), R(-1, 1), R(-1, 1))); v *= R(.75, 1.0)/max(abs(v.x), abs(v.y), abs(v.z)); bm.verts.new((v.x*size[0]/2, v.y*size[1]/2, v.z*size[2]/2))
    r = bmesh.ops.convex_hull(bm, input=bm.verts[:]); bmesh.ops.delete(bm, geom=list({g for g in r["geom_unused"]+r["geom_interior"] if isinstance(g, bmesh.types.BMVert)}), context='VERTS')
    bmesh.ops.dissolve_limit(bm, angle_limit=.25, verts=bm.verts, edges=bm.edges); return Part(hs._me(bm), mat, bv, 1, slice=9)
def heap(x, y):
    """Height of the rubble bed."""
    k = math.exp(-((x+.05)/1.05)**2)*(.80+.25*math.cos((y+.35)*1.6)); n = mn.noise(Vector((x*1.7, y*1.7, 3.1)))*.13+mn.noise(Vector((x*5, y*5, 8.7)))*.035+abs(mn.noise(Vector((x*12, y*12, 1.2))))*.014
    return max(-.03, .50*k+n*min(1, k*2.2+.05)-.045)

def collapse():
    """Roof fall across the corridor (hero). Centre on a bay line in place of the frame there; leave out both neighbouring ceiling modules."""
    seed(41); ps = []; X1 = 2.36
    # surviving shell above: dark cap, side closers, torn corrugated deck bending down at both ends, stub ribs
    ps += plain(box(2*X1, 3.94, .04, (0, 0, 3.43), "PaintDark"), *[box(2*X1, .04, .42, (0, s*1.955, 3.24), "PaintDark") for s in (-1, 1)])
    for d, sg in ((-1, 1), (1, -1)):
        q = bent(3.88, 1.35 if d < 0 else 1.10, [(0, 0), (.42, 3), (.70, 26), (1, 66)], .004, "SteelGalv", None, 24, (.194, .045), tear=(0, 0, 0, .48), curl=.06, teeth=22, nz=.004)
        ps += orient(q, (d*X1, 0, 3.17), (0, sg, 0), (sg, 0, 0))
        r = beam(3.90, .11, .09, .008, .012, 'Y', (d*1.97, 0, 3.085), "PaintDark", 'I'); r.slice = .9; ps.append(r)
    ps.append(bentbar([(-.62, -1.9, 3.10), (-.66, -.9, 3.06), (-.80, -.10, 2.78), (-.72, .5, 2.40)], [(-.045, -.055), (.045, -.055), (.045, -.043), (.004, -.043), (.004, .043), (.045, .043), (.045, .055), (-.045, .055), (-.045, .043), (-.004, .043), (-.004, -.043), (-.045, -.043)], 22, "PaintDark", bv=.002, pinch=((.62, .1, .5),)))
    ps.append(bentbar([(.55, 1.9, 3.10), (.58, 1.1, 3.02), (.72, .35, 2.62)], [(-.045, -.055), (.045, -.055), (.045, -.043), (.004, -.043), (.004, .043), (.045, .043), (.045, .055), (-.045, .055), (-.045, .043), (-.004, .043), (-.004, -.043), (-.045, -.043)], 16, "PaintDark", bv=.002))
    # standing columns of the failed portal frame
    T = .34
    for s in (-1, 1):
        c = [(2.0, -.02), (1.30, -.02), (1.30, .42), (1.42, .58), (1.42, 2.02)]+([(1.24, 2.31), (1.22, 2.40), (1.33, 2.44), (1.30, 2.58), (1.44, 2.62), (1.42, 3.10)] if s < 0 else [(1.12, 2.50), (1.09, 2.62), (1.20, 2.66), (1.22, 2.80), (1.36, 2.83), (1.40, 3.12)])+[(2.0, 3.12)]
        ps.append(poly([(s*a, b) for a, b in c][::-s], T, 'X', (-T/2, 0, 0), "PaintDark", .012, 2)); ps += shoe(s)
        for q in (-1, 1): ps += [poly(rect(.12, 1.42, (s*1.51, 1.31)), .022, 'X', (q*(T/2+.011)-.011, 0, 0), "PaintDark", .005)]+[bolt((q*(T/2+.022), s*1.51, z), 'X' if q > 0 else '-X', .012) for z in (.72, .96, 1.20, 1.44, 1.68, 1.92)]
        ps += [poly(rect(.20, .90, ch=.03), .010, 'Y', (0, -.010, 0), "PaintDark", .003, 2).rot(z=180 if s < 0 else 0).move(0, s*1.42, 1.17)]
    ps += brace(1)
    # main ceiling beam: hinged down from the +Y haunch, buckled at a third, nose buried at -Y; its ochre brace torn loose with it
    I = [(-.165, -.135), (.165, -.135), (.165, -.113), (.011, -.113), (.011, .113), (.165, .113), (.165, .135), (-.165, .135), (-.165, .113), (-.011, .113), (-.011, -.113), (-.165, -.113)]
    bp = [(.02, 1.36, 2.76), (-.04, 1.02, 2.62), (-.22, .55, 2.12), (-.46, .05, 1.42), (-.62, -.48, .90), (-.72, -1.08, .34)]
    ps.append(bentbar(bp, I, 40, "PaintDark", (0, .55, .84), .004, pinch=((.33, .10, .42),), twist=16)); F, L = along(bp, 40, (0, .55, .84))
    for i in (4, 9, 18, 23, 28, 33):                                                                        # web stiffeners
        p0, T0, S0, U0 = F[i]; g = math.radians(16)*i/40; S2, U2 = S0*math.cos(g)+U0*math.sin(g), U0*math.cos(g)-S0*math.sin(g)
        for q in (-1, 1): w = box(.145, .010, .222, (q*.084, 0, 0), "PaintDark", .003, 1); M = Matrix((S2, T0, U2)).transposed().to_4x4(); M.translation = p0; w.M = M @ w.M; ps.append(w)
        for q in (-.11, .11): b = bolt((0, 0, 0), 'Z', .013); b.M = Matrix.Translation(p0+U2*.135+S2*q) @ Vector((0, 0, 1)).rotation_difference(U2).to_matrix().to_4x4() @ b.M; ps.append(b)
    br = brace(-1); move(br, 0, 1.2, -2.3); rot(br, x=78, y=18, z=-62); ps += move(br, -1.02, -.78, .60)
    # duct A: still hung at the east end, folded over the beam, torn mouth on the rubble facing west
    A = [(X1, DY, DZ), (1.75, DY, DZ-.01), (1.20, -.56, 2.84), (.55, -.36, 2.50), (.0, -.14, 2.16), (-.44, .02, 1.80), (-.92, .22, 1.16), (-1.36, .36, .78), (-2.00, .50, .62)]
    ps += crushed_duct(A, 100, (0, 0, 1), crush=((.25, .06, .70), (.535, .085, .95), (.76, .09, .65)), tear=(0, .055), curl=.10, joints=(.14, .42, .895), nz=.003)
    # duct B: loose length lying against the beam on the -Y side
    ps += crushed_duct([(-1.98, -1.06, .17), (-1.72, -.86, .20), (-1.44, -.62, .33), (-1.16, -.42, .56)], 46, (.10, .22, 1), crush=((.66, .24, .72),), tear=(.10, .06), curl=.09, joints=(.30,), nz=.003)
    # west duct stub, ripped just past its hanger
    ps += crushed_duct([(-X1, DY, DZ), (-2.0, DY, DZ), (-1.62, DY+.02, DZ-.03), (-1.40, DY+.03, DZ-.10)], 26, tear=(0, .30), curl=.10, joints=(.42,), nz=.003); ps += trapeze(-1.98, DY-DW/2-.05, DY+DW/2+.05)+trapeze(1.98, DY-DW/2-.05, DY+DW/2+.05)
    # cable trays: one falls out of the west ceiling, one out of the east
    t1 = [(-X1, .42, 2.80), (-1.95, .42, 2.79), (-1.55, .46, 2.66), (-1.20, .60, 2.18), (-1.02, .82, 1.48), (-1.18, 1.04, .72), (-1.55, 1.12, .24)]
    t2 = [(X1, .62, 2.80), (1.90, .62, 2.78), (1.45, .58, 2.52), (1.12, .40, 1.86), (.98, .10, 1.10), (1.20, -.18, .52)]
    ps += bent_tray(t1, 34, twist=-28, miss=(5, 9))+bent_tray(t2, 30, twist=24, miss=(4,))
    M_ = ["Rubber"]*5+["PlasticBlack", "PlasticGrey", "PaintBlue"]
    for tr, dz in ((t1, .022), (t2, .022)):                                                                 # cables that stayed with the trays, then spilled
        for i in range(12):
            o = Vector((0, -.115+.021*i, dz+R(0, .022))); k = len(tr); q = [Vector(p)+o*(1 if j < 3 else 1.0)+Vector((R(-1, 1), R(-1, 1), R(-.4, 1)))*(.004 if j < 2 else .035*(j-1)) for j, p in enumerate(tr)]
            c = int(R(3.2, k+.99)); ps += cab(q[:c], R(.007, .015), M_[int(R(0, 7.99))], True, 5, 8)
    # sprinkler main and conduits broken off
    ps += pipe([(-X1, 1.10, 2.90), (-1.72, 1.10, 2.90), (-1.28, 1.02, 2.58), (-1.10, .98, 2.12)], .024, "PaintRed", bend=2.2, weld=False)+[tube(.0245, .0185, .02, (0, 0, 0), 'Z', "SteelRaw", .001, 18).rot(x=8, y=-160).move(-1.10, .98, 2.125)]
    ps += pipe([(X1, 1.10, 2.90), (1.30, 1.10, 2.90), (.95, 1.05, 2.78)], .024, "PaintRed", bend=2.2, weld=False)
    for y, r, e in ((-1.075, .017, (-1.15, -1.0, 2.25)), (-1.125, .013, (-1.35, -1.2, 2.45))): ps += pipe([(-X1, y, 2.90), (-1.75, y, 2.90), (-1.42, y+.03, 2.72), e], r, "SteelGalv", bend=2.5, weld=False)
    # deck plates and ceiling panels, sheared and folded: they close most of the section
    S = [ # (w, L, heading list, material, corr, swages, origin, width dir, length dir, tears, twist, creases)
        (1.323, 2.50, [(0, 0), (.36, 3), (.40, 30), (.66, 27), (.70, -6), (1, -12)], "SteelGalv", (.147, .045), (), (.30, -.95, 3.13), (.20, 1, .28), (-.16, .22, -1), (0, 0, .03, .09), 7, ((.3, .55, .5, .10, .05),)),
        (1.10, 2.05, [(0, 0), (.44, -2), (.47, 28), (.80, 32), (.83, 60), (1, 62)], "PaintGrey", None, (-.30, .30), (.40, .92, 3.10), (.22, 1, -.16), (-.12, -.12, -1), (0, 0, .04, .07), -8, ((.5, .3, 1.0, .22, .05), (.4, .75, 2.2, .18, -.04))),
        (1.25, 1.75, [(0, 0), (.56, 4), (.60, -38), (1, -44)], "PaintGrey", None, (-.35, 0, .35), (.62, -.30, .08), (.12, 1, .10), (-.34, .05, 1), (0, 0, 0, .08), 6, ((.4, .3, .8, .25, .05), (.65, .7, 2.4, .20, -.04))),
        (1.20, 2.15, [(0, 0), (.36, -3), (.40, -34), (1, -22)], "SteelGalv", (.150, .045), (), (1.02, -.66, 3.02), (-.22, 1, .50), (.24, .42, -1), (0, 0, .04, .11), -8, ((.6, .4, .3, .10, .05),)),
        (.95, 1.45, [(0, 0), (.62, 3), (.66, 40), (1, 44)], "PaintGrey", None, (-.22, .22), (-.50, 1.20, .20), (1, .10, -.12), (.10, .10, 1), (0, 0, 0, .06), 5, ((.5, .4, .7, .20, .045),)),
        (.90, 1.25, [(0, 0), (.44, 6), (.48, 52), (1, 58)], "PaintGrey", None, (0,), (-1.40, -.14, .10), (.25, 1, .18), (.62, .10, .80), (0, 0, .04, .06), -6, ((.6, .3, 2.0, .18, .04),)),
        (.85, 1.30, [(0, 0), (.42, -5), (.46, -56), (1, -66)], "PaintGrey", None, (-.18, .18), (1.60, .55, .06), (-.1, 1, .15), (-.55, 0, .80), (0, 0, .03, .06), 9, ((.4, .3, .9, .20, .04),)),
        (.60, 1.05, [(0, 0), (.5, 10), (.55, 46), (1, 40)], "SteelGalv", (.120, .034), (), (-1.28, 1.05, .12), (.7, .7, .1), (.35, -.45, .75), (0, 0, .06, .14), 4, ()),
        (1.00, 1.55, [(0, 0), (.30, 2), (.34, -30), (1, -36)], "PaintDark", None, (-.25, .25), (-.30, -1.42, 2.95), (.55, .25, -.35), (-.42, .30, -1), (0, 0, .03, .08), 10, ((.5, .5, .8, .22, .05),))]
    for w, L, th, m, co, sw, o, wd, ld, tr, tw, cr in S:
        q = bent(w, L, th, .004, m, None, None, co, tw, lip=0 if co else .028, swage=sw, tear=tr, curl=.045, teeth=11, nz=.004, nf=2.2, dents=((.35, .55, .20, .030), (.7, .25, .15, -.025)), creases=cr); ps += orient(q, o, wd, ld)
    # insulation: foil-faced quilt on a glass-wool core, hanging out of the deck, slumped over the duct and in the pile
    def quilt(w, L, th, o, wd, ld, core=.034):
        n = int(L/.022); f = bent(w, L, th, .003, "Foil", int(w/.022), n, tear=(.02, .02, .03, .10), curl=.02, teeth=12, nz=.010, nf=4, smooth=179, quilt=.014)
        g = bent(w+.012, L+.05, th, core, "Fabric", int(w/.045), int(L/.045), tear=(.02, .02, .0, .06), teeth=18, nz=.016, nf=7, smooth=179); g.move(0, core/2+.022, 0); return orient([f, g], o, wd, ld)
    ps += quilt(.62, 1.30, [(0, 60), (.18, 8), (.6, -6), (1, 14)], (-1.00, -.78, 3.10), (.2, 1, 0), (-.05, 0, -1))
    ps += quilt(.50, .80, [(0, 50), (.25, 6), (1, -10)], (-1.12, .30, 3.08), (.1, 1, 0), (-.12, .1, -1))
    ps += quilt(.70, 1.10, [(0, -70), (.2, -15), (1, 4)], (1.02, .55, 3.10), (.1, -1, 0), (.1, 0, -1))
    ps += quilt(.78, .90, [(0, 78), (.30, 60), (.55, 40), (.8, 4), (1, -8)], (-.50, .00, 1.98), (.35, 1, .1), (-.30, .1, -.70), .045)
    ps += quilt(.60, .80, [(0, 66), (.4, 80), (1, 96)], (-1.85, -.50, .16), (.1, 1, .1), (.05, 0, 1), .05)
    # torn looms hanging from the deck in clusters
    for cx, cy, n, z0, a0, a1 in ((-1.25, -.25, 13, 3.12, .5, 1.75), (-.95, .95, 9, 3.10, .4, 1.4), (-.35, -1.15, 8, 3.10, .5, 1.6), (.85, .1, 12, 3.12, .4, 1.7), (1.25, -1.0, 7, 3.10, .4, 1.3)):
        dr = Vector((R(-1, 1), R(-1, 1), 0))*.22
        for i in range(n):
            x, y = cx+R(-.13, .13), cy+R(-.15, .15); L = R(a0, a1); e = dr*L+Vector((R(-.12, .12), R(-.12, .12), 0)); J = lambda k: Vector((R(-k, k), R(-k, k), R(-k, k)*.4))
            ps += cab([(x-.1*R(-1, 1), y, z0+.02), (x, y, z0-.05), Vector((x+e.x*.35, y+e.y*.35, z0-.05-L*.36))+J(.05), Vector((x+e.x*.7, y+e.y*.7, z0-.05-L*.68))+J(.07), Vector((x+e.x*1.0, y+e.y*1.0, z0-.05-L*.88))+J(.05), Vector((x+e.x*1.25, y+e.y*1.25, z0-.05-L))+J(.07)], R(.0045, .013), M_[int(R(0, 7.99))], True, 5, 8)
    for i in range(11):                                                                                     # heavy cables swagged from the ceiling into the pile, clear of the ducts
        lft = i < 6; x = R(-1.5, -.9); y = R(-.55, -.25) if lft else R(.98, 1.22); xe = R(-1.9, -1.2); ye = R(-.45, -.12) if lft else R(1.0, 1.25); ym = (y+ye)/2
        ps += cab([(x+.3, y, 3.08), (x+.05, y, 2.95), (x-.12, y+R(-.06, .06), 2.35), (x-.05+R(-.08, .08), ym+R(-.08, .08), 1.62), (xe-.10, ym+R(-.05, .05), .85), (xe-.12, ye, heap(xe, ye)+.12), (xe+.10, ye+.10, heap(xe+.10, ye+.10)+.03), (xe+.34, ye+.02, heap(xe+.34, ye+.02)+.015), (xe+.52, ye-.10, heap(xe+.52, ye-.1)-.03)], R(.009, .017), M_[int(R(0, 6.99))], False, 7, 8)
    # rubble bed, chunks of fire-proofing screed, loose hardware
    ps.append(sheet(lambda u, v: Vector((-2.22+4.44*u, -1.60+3.20*v, heap(-2.22+4.44*u, -1.60+3.20*v))), 96, 66, (4.44, 3.2), .012, "Concrete", smooth=60))
    for i in range(120):
        x = R(-1, 1); x = math.copysign(abs(x)**1.25, x)*1.95; y = R(-1.32, 1.32); k = R(.05, .16)*(1.7 if R(0, 1) > .86 and abs(x) < 1.3 else 1); h = heap(x, y); c = hull((k*R(.8, 1.7), k*R(.7, 1.2), k*R(.35, .8)), int(R(10, 20))); c.rot(x=R(-28, 28), y=R(-28, 28), z=R(0, 360)); ps.append(c.move(x, y, h+k*R(.10, .30)))
    for i in range(190):
        x, y = R(-2.10, 2.10), R(-1.34, 1.34); k = R(.012, .038); c = hull((k*R(1, 1.8), k, k*R(.5, .9)), 9, bv=.0015); c.rot(z=R(0, 360), x=R(-20, 20)); ps.append(c.move(x, y, max(0, heap(x, y))+k*.22))
    for i in range(26):                                                                                     # small plates, clip angles, rungs, cut strut, bolts
        x, y = R(-1.9, 1.9), R(-1.25, 1.25); h = max(0, heap(x, y)); q = bent(R(.10, .26), R(.14, .36), [(0, 80), (.5, 84), (.55, R(100, 140)), (1, 130)], .003, ["PaintGrey", "SteelGalv", "PaintDark"][i % 3], None, 9, lip=.02, tear=(0, 0, 0, .20), curl=.02, teeth=6); ps += orient(q, (x, y, h+.02), (math.cos(i*2.1), math.sin(i*2.1), R(-.1, .2)), (0, 0, 1))
    for i in range(7): st = strut(R(.25, .75), (0, 0, 0), 'X'); st.rot(x=R(0, 360), y=R(-22, 22), z=R(0, 360)); x, y = R(-1.6, 1.6), R(-1.0, 1.0); ps.append(st.move(x, y, heap(x, y)+.05))
    for i in range(26): b = bolt((0, 0, 0), 'Z', R(.007, .012), washer=False); b.rot(x=R(50, 110), z=R(0, 360)); x, y = R(-2.05, -.9) if i < 16 else R(.9, 2.05), R(-1.2, 1.2); ps.append(b.move(x, y, max(0, heap(x, y))+.010))
    ps += cab([(-1.95, -.75, .012), (-1.70, -.40, .02), (-1.92, -.05, .014), (-2.12, .30, .012), (-1.85, .75, .02), (-1.45, .95, .10)], .011, "Rubber", True, 8, 9)
    return export("SM_Spine_Collapse", ps, col=[((0, 0, 1.62), (2.9, 3.6, 3.24)), ((-1.72, 0, .32), (.70, 2.9, .64)), ((1.72, 0, .32), (.70, 2.9, .64)), ((0, 0, 3.10), (4.72, 3.6, .30))], ao_dist=.35)

# ------------------------------------------------------------------ driver
ASSETS = {k: v for k, v in dict(Frame="frame", WallA="wall_a", WallB="wall_b", WindowGlass="window_glass", WallWindow="wall_window", WallHatch="wall_hatch", FloorA="floor_a", FloorB="floor_b",
          FloorGrate="floor_grate", CeilA="ceil_a", CeilB="ceil_b", Collapse="collapse", GateFrame="gate_frame", GateLeaf="gate_leaf", EndWall="end_wall").items() if v in globals()}
def load(name):
    """Exported FBX back into the scene with preview materials (checks the file the level will use)."""
    old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, name+".fbx")); new = [o for o in bpy.data.objects if o not in old]
    for o in [o for o in new if o.name.startswith("UCX") or o.type != 'MESH']: bpy.data.objects.remove(o)
    ob = next(o for o in bpy.data.objects if o not in old)
    for s in ob.material_slots: s.material = material(s.material.name.split(".")[0])
    return ob
def put(o, x=0, y=0, z=0, r=0):
    q = o.copy(); q.location = (x, y, z); q.rotation_euler.z = math.radians(r)+o.rotation_euler.z; bpy.context.scene.collection.objects.link(q); return q
def person(x, y):
    p = [lathe([(0, 0), (.16, 0), (.22, .5), (.24, 1.35), (.10, 1.48), (.115, 1.62), (.09, 1.73), (0, 1.75)], mat="PlasticGrey", n=24)]
    o = build("person", move(p, x, y, 0), ao=False); return o
ON = lambda n: any(a == n or a.startswith(n+":") for a in ARGS) or not ARGS
if __name__ == "__main__":
    ARGS = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    if "stats" in ARGS:                                                                                     # triangle cost per part family
        from collections import Counter
        f0, C, i0, c0 = hs._finish_part, Counter(), Part.__init__, Part.copy
        def src():
            f = sys._getframe(2); r = []
            while f:
                if f.f_code.co_filename.endswith("spine.py") and f.f_code.co_name not in ("<module>", "<listcomp>", "<lambda>"): r.append("%s:%d" % (f.f_code.co_name, f.f_lineno))
                f = f.f_back
            return " < ".join(r[-1:-3:-1])
        SRC = {}
        def i1(self, *a, **k): i0(self, *a, **k); SRC[id(self)] = (self, src())
        def c1(self): q = c0(self); SRC[id(q)] = (q, src()); return q
        Part.__init__, Part.copy = i1, c1
        def f1(p, i, pid):
            m = f0(p, i, pid); m.calc_loop_triangles(); C[SRC.get(id(p), (0, "?"))[1]] += len(m.loop_triangles); return m
        hs._finish_part = f1; ARGS.remove("stats"); CAM0 = True
    else: CAM0 = False
    LB = [((-1.0, -1.0, 2.5), 45, (1, .96, .9), .7), ((1.2, -.6, 1.2), 14, (.8, .9, 1), .6)]
    CAM = {"Frame": [((-3.4, -.5, 1.6), (0, .1, 1.62), 68), ((-1.0, .35, 1.75), (0, 1.32, 1.9), 62), ((-1.1, -.3, 1.0), (0, -1.35, .75), 62)], "WallA": [((0, -1.0, 1.5), (0, 1.8, 1.35), 80), ((.5, .55, 1.5), (.55, 1.7, 1.25), 62)],
           "WallB": [((0, -1.0, 1.5), (0, 1.8, 1.35), 80), ((-.40, .75, 1.35), (-.50, 1.8, 1.10), 68)], "WallWindow": [((0, -1.0, 1.55), (0, 1.8, 1.35), 80), ((-.75, .85, 1.55), (.0, 1.95, 1.22), 62)],
           "FloorA": [((-1.9, -.9, 1.5), (.1, .15, 0), 75), ((-.35, -1.35, .75), (.25, -.75, 0), 60)], "FloorB": [((-.9, -1.1, 1.5), (.35, .25, 0), 75), ((.1, -.35, .75), (.62, .42, -.05), 65)],
           "FloorGrate": [((-1.9, -.9, 1.5), (.1, .15, 0), 75), ((-.2, -.9, .7), (.35, -.2, -.05), 65)], "CeilA": [((-1.6, -.1, 1.65), (.3, 0, 3.0), 90), ((.3, -.15, 2.2), (.75, .65, 2.85), 75)],
           "CeilB": [((-1.9, -.5, 1.65), (-.2, .3, 2.75), 85), ((.35, -.1, 2.0), (-.55, .75, 2.5), 75)], "GateFrame": [((-3.0, -.6, 1.6), (0, .1, 1.35), 70), ((-.95, -.35, 1.4), (0, -1.0, 1.15), 65)], "GateLeaf": [((-2.1, -.5, 1.5), (0, 0, 1.15), 65), ((.75, -.35, 1.45), (.06, -.55, 1.2), 55)],
           "EndWall": [((-3.0, -.4, 1.6), (0, 0, 1.45), 68), ((-1.05, -.2, 1.85), (0, -.35, 1.9), 65)], "Collapse": [((-4.4, -.15, 1.62), (0, .05, 1.40), 80), ((-3.3, .55, 1.60), (-.9, .05, .85), 64), ((4.4, .2, 1.62), (0, 0, 1.40), 80), ((-2.7, -.75, 1.5), (-.7, -.3, 2.3), 66)], "WallHatch": [((.3, -1.1, 1.6), (0, 1.8, 1.3), 82), ((-.35, .55, 1.5), (.75, 1.6, 1.0), 65)]}
    if "view" in ARGS:
        ARGS.remove("view"); LD = {}
        def S(n, x, r=0, y=0):
            if n not in LD: LD[n] = load("SM_Spine_"+n)
            return put(LD[n], x, y, 0, r)
        def bay(x, w0, w1, f, c, fr=True): return [S(w0, x), S(w1, x, 180), S(f, x), S(c, x)]+([S("Frame", x-B/2)] if fr else [])
        E = bay(0, "WallA", "WallB", "FloorA", "CeilA")+bay(B, "WallWindow", "WallA", "FloorB", "CeilA")+[S("WindowGlass", B)]+bay(2*B, "WallB", "WallHatch", "FloorA", "CeilB")+bay(3*B, "WallHatch", "WallA", "FloorGrate", "CeilA")+bay(4*B, "WallA", "WallWindow", "FloorA", "CeilA")
        E += [S("GateFrame", 4.5*B), S("GateLeaf", 4.5*B)]+bay(5*B, "WallA", "WallA", "FloorA", "CeilA", False)+[S("EndWall", 5.5*B)]+[person(6.1, .35)]
        L = [((x, 0, 2.70), 26, (1, .95, .88), .9) for x in (0, 2*B, 4*B, 5*B)]+[((3*B, 3.0, 1.6), 40, (.75, .88, 1), .8), ((B, 3.2, 1.8), 40, (.75, .88, 1), .8)]
        shot("spine_assembled", (-1.1, -.15, 1.65), (6, .10, 1.42), E, 82, (1600, 900), 64, lights=L, ambient=.12, floor=False)
        shot("spine_assembled2", (3.3, -.75, 1.65), (8.6, .55, 1.25), E, 80, (1600, 900), 64, lights=L, ambient=.12, floor=False)
        if not ARGS: sys.exit(0)
    for n, fn in ASSETS.items():
        if not ON(n): continue
        o = globals()[fn]()
        if CAM0: print(n, *[f"\n   {v:7d} {k}" for k, v in C.most_common(26)]); C.clear(); continue
        for i, (c, t, f) in enumerate(CAM.get(n, [])):
            vis = [o]; ceil = n.startswith("Ceil"); L = LB
            if n[:4] in ("Wall", "Ceil") and i == 0 and "Frame" not in ARGS and os.path.exists(os.path.join(OUT, "SM_Spine_Frame.fbx")):
                fr = REG.get("_fr") or load("SM_Spine_Frame"); REG["_fr"] = fr; vis += [put(fr, -B/2), put(fr, B/2)]
            if n == "WallWindow" and "SM_Spine_WindowGlass" in REG: vis.append(REG["SM_Spine_WindowGlass"])
            if n == "GateLeaf" and i == 0: gf = REG.get("SM_Spine_GateFrame") or load("SM_Spine_GateFrame"); vis += [gf]
            if ceil: L = [((-1.2, -.8, 1.2), 40, (1, .97, .92), .8), ((1.4, .6, 1.5), 22, (.85, .92, 1), .8)]
            if n.startswith("Floor"): L = [((-.6, -.6, 2.6), 90, (1, .97, .92), 1.6), ((1.6, 1.4, 1.6), 40, (.85, .92, 1), 1.2)]
            if n[:4] in ("Gate", "EndW", "Coll", "Fram"): L = [((-2.4, .9, 2.4), 70, (1, .96, .9), .8), ((-1.6, -1.3, 1.0), 22, (.8, .9, 1), .7), ((2.2, .4, 2.3), 45, (1, .97, .92), .8)]
            if n == "Collapse" and i in (0, 2) and os.path.exists(os.path.join(OUT, "SM_Spine_WallA.fbx")):
                if "_wa" not in REG: REG["_wa"], REG["_fr"], REG["_fl"] = load("SM_Spine_WallA"), load("SM_Spine_Frame"), load("SM_Spine_FloorA")
                vis += [put(REG["_wa"], x, 0, 0, r) for x in (-3.75, -1.25, 1.25, 3.75) for r in (0, 180)]+[put(REG["_fr"], x) for x in (-5, -2.5, 2.5, 5)]+[put(REG["_fl"], x) for x in (-3.75, -1.25, 1.25, 3.75)]
                L = [((-3.6, 0, 2.6), 55, (1, .96, .9), .6), ((-1.9, -.9, 2.0), 14, (.8, .9, 1), .4), ((3.4, 0, 2.6), 55, (1, .96, .9), .6), ((.3, .9, 1.2), 10, (1, .8, .6), .3)]
            shot(f"spine_{n}" + ("_close"+(str(i) if i > 1 else "") if i else ""), c, t, vis, f, lights=L, ambient=.35, samples=32, floor=not ceil)
