"""Assay lab kit (12 x 11 m, height 3.7). Clean contrast zone: enamel, stainless, coved epoxy.
Wall modules: origin bottom centre of the front plane y = 0, front faces -Y, structure behind (+Y).
Shared wall section so every wall tiles: cove z 0-.14, wainscot -.03 to z 1.0, enamel field y = 0 to z 2.62,
recessed sample-line slot z 2.62-2.80, canted upper cowl to y = -.24 at z 3.7."""
import sys
from hs import *
import hs
from mathutils import noise
reset(23)

def fillet(pts, r, n=8):
    """Round polyline corners. Local copy: mathutils' Vector.slerp returns unit vectors, so the arc must be rescaled."""
    P = [Vector(p) for p in pts]; out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a-b), (c-b); lu, lv = u.length, v.length; u.normalize(); v.normalize(); ang = u.angle(v, math.pi)
        if ang > math.pi-.01: out.append(b); continue
        d = min(r/math.tan(ang/2), lu*.49, lv*.49); rr_ = d*math.tan(ang/2)
        ctr = b+(u+v).normalized()*(rr_/math.sin(ang/2)); s, e = (b+u*d-ctr).normalized(), (b+v*d-ctr).normalized()
        for i in range(n+1): out.append(ctr+s.slerp(e, i/n).normalized()*rr_)
    out.append(P[-1]); return out
if (hs.fillet([(0, 0, 0), (1, 0, 0), (1, 1, 0)], .1)[4]-Vector((1, 0, 0))).length > .1: hs.fillet = fillet    # used by hs.pipe as well

if "prof" in sys.argv:                                   # triangle budget report: python Tools/bl.py Art/kits/lab.py Tank prof
    import inspect, collections
    _cnt = collections.Counter(); _num = collections.Counter(); _i0 = Part.__init__; _fp = hs._finish_part; _src = {}
    def _init(s, *a, **k):
        _i0(s, *a, **k); f = [x.function for x in inspect.stack()[1:7] if x.function not in ("box", "poly", "cyl", "lathe", "tube", "sweep", "copy", "_init", "raw_part", "<module>", "<listcomp>")]
        _src.setdefault(s.me.name, "/".join(f[:2])+":"+str(next((x.lineno for x in inspect.stack()[1:] if x.filename.endswith("lab.py")), 0)))
    def _fin(p, i, pid):
        m = _fp(p, i, pid); k = _src.get(p.me.name, "bolt/cut"); _cnt[k] += sum(len(f.vertices)-2 for f in m.polygons); _num[k] += 1; return m
    Part.__init__ = _init; hs._finish_part = _fin

# =============================================================== kit helpers
def rr(w, h, r, c=(0, 0), n=5):
    """Rounded rectangle outline."""
    o = []
    for sx, sy, a0 in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        for i in range(n+1):
            a = math.radians(a0+90*i/n); o.append((c[0]+sx*(w/2-r)+r*math.cos(a), c[1]+sy*(h/2-r)+r*math.sin(a)))
    return o
def aim(parts, at, d=(0, 0, 1), roll=0):
    """Turn local +Z onto direction d, then translate to `at`."""
    m = Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4() @ Matrix.Rotation(math.radians(roll), 4, 'Z')
    ps = flat(parts)
    for p in ps: p.M = Matrix.Translation(at) @ m @ p.M
    return ps
def raw_part(me, mat, smooth=60, uv=False): return Part(me, mat, 0, raw=True, uv=uv, smooth=smooth)

def fuse(parts, mat, voxel=.006, smooth=4, tris=8000, disp=None):
    """Voxel-merge soft shapes into one skin (gloves, mineral growth). disp(co, no) -> offset along the normal."""
    bm = bmesh.new()
    for p in flat(parts): m = p.me.copy(); m.transform(p.M); bm.from_mesh(m); bpy.data.meshes.remove(m)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("f"); bm.to_mesh(me); bm.free()
    def ev(me, *mods):
        ob = bpy.data.objects.new("t", me); bpy.context.scene.collection.objects.link(ob)
        for t, kw in mods:
            m = ob.modifiers.new(t, t)
            for k, v in kw.items(): setattr(m, k, v)
        bpy.context.view_layer.update(); r = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(ob); return r
    me = ev(me, ('REMESH', dict(mode='VOXEL', voxel_size=voxel)), ('SMOOTH', dict(factor=.5, iterations=smooth)))
    if disp:
        nn = [v.normal.copy() for v in me.vertices]
        for v, n in zip(me.vertices, nn): v.co += n*disp(v.co, n)
        me.update()
    n = sum(len(p.vertices)-2 for p in me.polygons)
    if tris and n > tris: me = ev(me, ('DECIMATE', dict(ratio=tris/n)))
    return raw_part(me, mat, 175)

def surf(fn, nu, nv, t, mat, smooth=40, flip=False):
    """Thick sheet from a function fn(u, v) -> point, u, v in 0..1; thickness t along the normal."""
    bm = bmesh.new(); g = [[bm.verts.new(fn(i/nu, j/nv)) for j in range(nv+1)] for i in range(nu+1)]
    for i in range(nu):
        for j in range(nv): bm.faces.new((g[i][j], g[i+1][j], g[i+1][j+1], g[i][j+1]))
    bm.normal_update(); vs = [v for r in g for v in r]; no = {v: v.normal.copy() for v in vs}
    r = bmesh.ops.extrude_face_region(bm, geom=bm.faces[:]); ex = [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]
    s = -1 if flip else 1
    kd = {tuple(round(c, 6) for c in v.co): no[v] for v in vs}
    for v in ex: v.co += kd[tuple(round(c, 6) for c in v.co)]*t*s
    return raw_part(_mesh(bm), mat, smooth)
def _mesh(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("p"); bm.to_mesh(me); bm.free(); return me
def arc_panel(r, t, h, a0, a1, z=0, mat="PaintWhite", bv=.003, n=None):
    """Curved plate: outer radius r, thickness t, height h, between angles a0..a1 (degrees)."""
    n = n or max(3, int(abs(a1-a0)/5)); A = [math.radians(a0+(a1-a0)*i/n) for i in range(n+1)]
    return poly([(r*math.cos(a), r*math.sin(a)) for a in A]+[((r-t)*math.cos(a), (r-t)*math.sin(a)) for a in A[::-1]], h, 'Z', (0, 0, z), mat, bv)

_fp0 = hs._finish_part
def _finish_clean(p, slot_i, pid):
    """The lab is the clean zone: hold the wear mask back, and keep it off small mouldings where the 2 cm falloff would strip the whole part."""
    me = _fp0(p, slot_i, pid); a = me.attributes["wear"].data; w = np.empty(len(a), np.float32); a.foreach_get("value", w)
    if p.mat.startswith("Paint") or p.mat == "Concrete": k = .60 if np.percentile(w, 25) > .45 else .88     # thin or tiny part: the falloff covers it completely
    else: k = .55 if p.mat not in ("Stainless", "SteelRaw", "SteelGalv", "SteelDark", "FloorPlate") else .60
    a.foreach_set("value", w*min(k, _moulded.get(id(p), (1,))[0])); return me
_moulded = {}
def moulded(p, k=.35):
    """Colour goes through the material (plastic caps): almost no chipping, whatever the falloff says."""
    _moulded[id(p)] = (k, p); return p
hs._finish_part = _finish_clean

# --------------------------------------------------------------- small hardware
def triclamp(r, at, d=(0, 0, 1), roll=0, mat="Stainless"):
    """Sanitary tri-clamp joint on a tube of radius r: ferrules, hinged band, wing nut."""
    q = max(.010, r*.35); O = r+q; h = .0095
    ps = [lathe([(r*.95, -.016), (r+.0015, -.016), (O-.002, -h*.45), (O-.002, h*.45), (r+.0015, .016), (r*.95, .016), (r*.95, -.016)], mat=mat, bv=.0008, n=28, seg=1),
          lathe([(O-.006, -h*.75), (O+.005, -h), (O+.005, h), (O-.006, h*.75), (O-.006, -h*.75)], mat="SteelRaw", bv=.0012, n=28, seg=1),
          box(.016, .012, h*2.1, (O+.010, 0, 0), "SteelRaw", .0015), box(.014, .010, h*2.0, (-O-.008, 0, 0), "SteelRaw", .0015),
          cyl(.0028, .034, (O+.012, -.016, 0), 'Y', "SteelRaw", 0, 8), cyl(.006, .008, (O+.012, .008, 0), 'Y', "SteelRaw", .001, 10),
          box(.005, .010, .024, (O+.012, .017, 0), "SteelRaw", .002)]
    return aim(ps, at, d, roll)
def tubing(pts, r, clamps=(), mat="Stainless", bend=1.8, n=None):
    """Sanitary tube run with tri-clamps at (segment, fraction)."""
    ps = pipe(pts, r, mat, bend=bend, weld=False, n=n or (20 if r > .018 else 12)); V = [Vector(p) for p in pts]
    for k, c in enumerate(clamps): a, b = V[c[0]], V[c[0]+1]; ps += triclamp(r, a.lerp(b, c[1]), b-a, 70*k)
    return ps
def gauge(r, at, val=.4, d=(0, -1, 0), stem=True):
    """Dial gauge facing -Y (back plane at y = 0 before placement)."""
    ps = [lathe([(0, 0), (r*.88, 0), (r*.90, r*.35), (r, r*.42), (r, r*.62), (r*.90, r*.70), (r*.88, r*.52), (0, r*.52)], axis='-Y', mat="Stainless", bv=.0012, n=36),
          cyl(r*.875, .0008, (0, -r*.525, 0), '-Y', "PaintWhite", 0, 36)]
    y = -r*.525-.0012
    for i in range(16):
        a = -135+270*i/15; m = i % 3 == 0; L = r*(.20 if m else .12); p = box(r*(.035 if m else .02), .0008, L, (0, y, r*.80-L/2), "PlasticBlack" if i < 12 else "PaintRed", 0); ps.append(p.rot(y=a))
    ps += [poly([(-r*.035, -r*.2), (r*.035, -r*.2), (r*.008, r*.70), (-r*.008, r*.70)], .001, 'Y', (0, y-.0025, 0), "PaintRed", 0).rot(y=-135+270*val), cyl(r*.09, .004, (0, y, 0), '-Y', "SteelDark", .0008, 12)]
    if stem: ps += [cyl(r*.17, r*.45, (0, -r*.25, -r*.93), '-Z', "Brass", .001, 6), cyl(r*.12, r*.7, (0, -r*.25, -r*.93), '-Z', "Brass", .001, 12)]
    if tuple(d) != (0, -1, 0):
        q = Vector((0, -1, 0)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4()
        for p in ps: p.M = q @ p.M
    return move(ps, *at)
def castor(at, h=.14, ang=0, brake=True, tread="PaintAccent", plate_=True):
    """Swivel castor; `at` = floor point under the swivel axis, top plate at z = h."""
    r = h*.40; w = r*.62; ps = []; o = r*.42
    ps.append(lathe([(r*.70, -w/2), (r*.93, -w/2), (r, -w*.28), (r, w*.28), (r*.93, w/2), (r*.70, w/2), (r*.70, -w/2)], (0, o, r), 'X', tread, .0015, 24, 1))
    ps.append(lathe([(0, -w*.42), (r*.24, -w*.42), (r*.30, -w*.18), (r*.72, -w*.22), (r*.72, w*.22), (r*.30, w*.18), (r*.24, w*.42), (0, w*.42)], (0, o, r), 'X', "PlasticGrey", .001, 24, 1))
    for s in (-1, 1):
        ps.append(poly([(o-r*.30, r*.72), (o+r*.30, r*.72), (o+r*.42, r*1.1), (r*.55, h-.016), (-r*.55, h-.016), (o-r*.50, r*1.25)], .004, 'X', (s*(w/2+.005)-.002, 0, 0), "Stainless", .001))
        ps.append(bolt((s*(w/2+.007), o, r), 'X' if s > 0 else '-X', r*.16, "SteelRaw"))
    ps += [box(w+.014, r*1.1, .005, (0, 0, h-.0165), "Stainless", .001), cyl(r*.52, .008, (0, 0, h-.014), 'Z', "SteelDark", .002, 24)]+([box(.085, .075, .006, (0, 0, h-.003), "Stainless", .0015)] if plate_ else [cyl(r*.34, .022, (0, 0, h-.010), 'Z', "SteelRaw", .001, 14)])
    if brake: ps.append(poly([(o+r*.55, r*1.25), (o+r*1.35, r*.98), (o+r*1.38, r*1.10), (o+r*.6, r*1.42)], w*.8, 'X', (-w*.4, 0, 0), "PaintRed", .002))
    return move(rot(ps, z=ang), *at)
def foot(at, h, r=.028):
    """Levelling foot: disc, spindle, lock nut."""
    x, y, z = at
    return [lathe([(0, 0), (r, 0), (r, .006), (r*.45, .018), (r*.3, .022), (0, .022)], at, 'Z', "SteelRaw", .0015, 24), cyl(r*.26, h-.018, (x, y, z+.016), 'Z', "SteelRaw", .0005, 12), cyl(r*.5, .009, (x, y, z+h-.022), 'Z', "SteelRaw", .001, 6)]
def dhandle(L, at, axis='Z', d=.035, r=.006, mat="Stainless"):
    """D-handle standing off a -Y facing panel."""
    ps = [sweep(fillet([(0, 0, -L/2), (0, -d, -L/2), (0, -d, L/2), (0, 0, L/2)], .014, 6), r, mat, 12), *[cyl(r*1.9, .004, (0, 0, s*L/2), '-Y', mat, .001, 16) for s in (-1, 1)]]
    if axis == 'X': rot(ps, y=90)
    return move(ps, *at)
def hinge(at, h=.07, mat="Stainless"):
    r = .0065; g = .0012; ps = [box(.030, .003, h, (-.017, -.0015, 0), mat, .0008), box(.030, .003, h, (.017, -.0015, 0), mat, .0008)]
    for i in range(3): ps.append(cyl(r, h/3-g, (0, -r*.8, -h/2+h/3*i+g/2), 'Z', mat, .0008, 14))
    ps += [cyl(r*.6, .004, (0, -r*.8, h/2), 'Z', "SteelDark", .001, 10)]+bolts([(s*.022, -.003, z) for s in (-1, 1) for z in (-h*.3, h*.3)], '-Y', .0035, "SteelRaw")
    return move(ps, *at)
def qlatch(at, r=.013, turn=0):
    """Flush quarter-turn latch."""
    ps = [cyl(r, .004, axis='-Y', mat="Stainless", bv=.001, n=24), cyl(r*.72, .0055, axis='-Y', mat="SteelDark", bv=.0008, n=20), box(r*1.25, .005, r*.34, (0, -.006, 0), "SteelRaw", .001)]
    return move(rot(ps, y=turn), *at)
def lever(at, L=.10, turn=0, mat="Stainless"):
    """Cam-lock lever handle on a rose."""
    ps = [cyl(.021, .008, axis='-Y', mat=mat, bv=.0015, n=24), cyl(.009, .026, (0, -.006, 0), '-Y', mat, .001, 16), poly([(-.012, -.013), (.012, -.013), (.010, -L), (-.010, -L), ], .010, 'Y', (0, -.040, .012), mat, .004, 3)]
    return move(rot(ps, y=turn), *at)
def estop(at, r=.020):
    return move([box(r*3.4, .020, r*3.4, (0, -.010, 0), "PaintAccent", .004), cyl(r*.62, .012, (0, -.020, 0), '-Y', "PlasticBlack", .001, 20),
                 lathe([(0, 0), (r*.8, 0), (r, .005), (r*.96, .011), (r*.6, .015), (0, .016)], (0, -.030, 0), '-Y', "PaintRed", .002, 28)], *at)
def lamp(at, slot="EmisGreen", r=.007):
    return move([lathe([(0, 0), (r*1.5, 0), (r*1.5, .003), (r*1.1, .005), (0, .005)], axis='-Y', mat="SteelRaw", bv=.0006, n=18), lathe([(0, .004), (r, .004), (r*.8, .009), (0, .0105)], axis='-Y', mat=slot, bv=.001, n=16)], *at)
def knob(at, r=.014, turn=30, mat="PlasticBlack"):
    ps = [cyl(r*1.25, .002, axis='-Y', mat="SteelRaw", bv=.0005, n=24), lathe([(0, 0), (r, 0), (r*.9, .012), (r*.82, .014), (0, .014)], (0, -.002, 0), '-Y', mat, .001, 20), box(r*.18, .001, r*.75, (0, -.0165, r*.42), "PaintWhite", 0)]
    return move(rot(ps, y=turn), *at)
def dvalve(at, d=(1, 0, 0), up=(0, 0, 1), r=.020, knob_mat="PaintAccent"):
    """Diaphragm valve: forged body on the line, bonnet with four screws, fluted handwheel."""
    ps = [lathe([(0, -r*2.6), (r*1.02, -r*2.6), (r*1.05, -r*1.3), (r*1.7, -r*.9), (r*1.7, r*.9), (r*1.05, r*1.3), (r*1.02, r*2.6), (0, r*2.6)], (0, 0, 0), 'X', "Stainless", .002, 24),
          box(r*3.3, r*3.3, r*.55, (0, 0, r*1.45), "Stainless", .003), box(r*3.3, r*3.3, r*.12, (0, 0, r*1.79), "Rubber", .0005), box(r*3.3, r*3.3, r*.5, (0, 0, r*2.1), "Stainless", .003),
          cyl(r*1.15, r*1.1, (0, 0, r*2.3), 'Z', "Stainless", .002, 24, r*.8), cyl(r*.35, r*1.6, (0, 0, r*3.3), 'Z', "SteelRaw", .001, 12)]
    ps += bolts([(a*r*1.3, b*r*1.3, r*2.35) for a in (-1, 1) for b in (-1, 1)], 'Z', r*.2, "SteelRaw")
    w = []
    for i in range(48): a = 2*math.pi*i/48; k = r*(1.75 if i % 4 < 2 else 1.6); w.append((k*math.cos(a), k*math.sin(a)))
    ps += [poly(w, r*.75, 'Z', (0, 0, r*3.6), knob_mat, .002, smooth=60), cyl(r*.7, r*.2, (0, 0, r*4.35), 'Z', "SteelRaw", .001, 20)]
    X = Vector(d).normalized(); Z = Vector(up); Z = (Z-X*Z.dot(X)).normalized(); Y = Z.cross(X); m = Matrix((X, Y, Z)).transposed().to_4x4()
    for p in ps: p.M = Matrix.Translation(at) @ m @ p.M
    return ps
def bvalve(at, d=(1, 0, 0), up=(0, 0, 1), r=.012, open=True, mat="PaintAccent"):
    """Ball valve with cranked lever."""
    ps = [cyl(r*1.7, r*2.6, (-r*1.3, 0, 0), 'X', "Stainless", .001, 20), cyl(r*1.5, r*1.5, (-r*2.8, 0, 0), 'X', "Stainless", .001, 6), cyl(r*1.5, r*1.5, (r*1.3, 0, 0), 'X', "Stainless", .001, 6),
          cyl(r*.55, r*1.4, (0, 0, r*1.5), 'Z', "SteelRaw", .001, 12), cyl(r*.7, r*.4, (0, 0, r*2.75), 'Z', "SteelDark", .001, 6)]
    l = [poly([(-r*.6, -r*.5), (r*1.0, -r*.5), (r*2.0, -r*.35), (r*7, -r*.35), (r*7, r*.35), (r*2.0, r*.35), (r*1.0, r*.5), (-r*.6, r*.5)], r*.28, 'Z', (0, 0, r*2.5), "SteelRaw", .0008), poly(slot(r*4.6, r*1.05, (r*5.0, 0)), r*.62, 'Z', (0, 0, r*2.33), mat, .002)]
    if not open: rot(l, z=90)
    X = Vector(d).normalized(); Z = Vector(up); Z = (Z-X*Z.dot(X)).normalized(); Y = Z.cross(X); m = Matrix((X, Y, Z)).transposed().to_4x4(); ps += l
    for p in ps: p.M = Matrix.Translation(at) @ m @ p.M
    return ps
def motor(r, L, at=(0, 0, 0), ang=0, mat="PaintBlue"):
    """Finned TEFC motor lying along +X, axis at z = 1.25 r, drive end at x = L."""
    c = r*1.25; ps = [cyl(r*.86, L*.76, (L*.18, 0, c), 'X', mat, .002, 28), lathe([(0, 0), (r*.8, 0), (r, r*.10), (r, L*.18), (r*.9, L*.18), (r*.9, L*.17), (0, L*.17)], (0, 0, c), 'X', mat, .0025, 32),
                      lathe([(0, 0), (r*.95, 0), (r*.95, L*.06), (r*.55, L*.10), (r*.35, L*.12), (0, L*.12)], (L*.92, 0, c), 'X', mat, .0025, 32), cyl(r*.17, r*.8, (L*1.0, 0, c), 'X', "SteelRaw", .001, 14)]
    for i in range(20):
        a = 18*i
        if 60 < a < 120: continue
        ps.append(box(L*.72, r*.045, r*.17, (L*.55, 0, r*.91), mat, .0006, 1, slice=9).rot(x=a-90+0).move(0, 0, c))
    for i in range(5): ps.append(lathe([(r*(.18+.14*i), 0), (r*(.24+.14*i), 0), (r*(.24+.14*i), -.002), (r*(.18+.14*i), -.002), (r*(.18+.14*i), 0)], (-.0005, 0, c), 'X', "PlasticBlack", 0, 28))
    ps += [box(L*.34, r*.95, r*.55, (L*.55, 0, c+r*1.12), mat, .004, 3), box(L*.36, r*1.0, r*.08, (L*.55, 0, c+r*1.42), mat, .002)]+bolts([(L*.55+a*L*.14, b*r*.38, c+r*1.46) for a in (-1, 1) for b in (-1, 1)], 'Z', r*.05, "SteelRaw")
    for x in (L*.30, L*.78): ps += [poly([(-r*.95, 0), (r*.95, 0), (r*.95, r*.14), (r*.55, r*.5), (-r*.55, r*.5), (-r*.95, r*.14)], L*.09, 'X', (x-L*.045, 0, 0), mat, .002)]+bolts([(x, s*r*.78, r*.14) for s in (-1, 1)], 'Z', r*.08, "SteelRaw")
    return move(rot(ps, z=ang), *at)
def gland(at, d=(0, -1, 0), r=.008):
    return aim([cyl(r*1.6, r*.7, mat="PlasticBlack", bv=.0008, n=6), cyl(r*1.45, r*1.3, (0, 0, r*.7), mat="PlasticBlack", bv=.0015, n=16, r2=r*1.1)], at, d)
def wire(pts, r=.006, mat="Rubber", sides=8): return sweep(curve(pts, 10), r, mat, sides)
# ---------------------------------------------------------------- printing
_tx = {}
def text(t, h, at=(0, 0, 0), mat="Paper", w=0, ang=0):
    """Real lettering as flat geometry facing -Y: cap height h, centred on `at`, squeezed to width w when it is longer. Keep it 2.5 mm in front
    of its plate (put `at` there), which is the spacing the layer check of the toolkit asks for."""
    if t not in _tx:
        if "font" not in _tx: _tx["font"] = bpy.data.fonts.load("C:/Windows/Fonts/bahnschrift.ttf")
        def mk(b):
            c = bpy.data.curves.new("tx", 'FONT'); c.body = b; c.font = _tx["font"]; c.resolution_u = 2; c.offset = .012; ob = bpy.data.objects.new("tx", c); bpy.context.scene.collection.objects.link(ob)
            bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(ob); bpy.data.curves.remove(c); return me
        if "cap" not in _tx: m = mk("H"); _tx["cap"] = max(v.co.y for v in m.vertices)-min(v.co.y for v in m.vertices)
        m = mk(t); k = 1/_tx["cap"]; X = [v.co.x*k for v in m.vertices]; c = (min(X)+max(X))/2
        for v in m.vertices: v.co = (v.co.x*k-c, 0, v.co.y*k-.5)
        bm = bmesh.new(); bm.from_mesh(m); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5); bm.normal_update()
        bmesh.ops.reverse_faces(bm, faces=[f for f in bm.faces if f.normal.y > 0]); m = hs._me(bm); m.materials.clear(); _tx[t] = (m, max(X)-min(X))
    m, L = _tx[t]; sx = min(1, w/(L*h)) if w else 1
    if sx < .72: h *= max(.6, sx/.72); sx = min(1, w/(L*h))                       # very long legends also lose height, so the letters keep their shape
    me = m.copy(); me.transform(Matrix.Diagonal((h*sx, 1, h, 1))); q = Part(me, mat, 0, raw=True, smooth=181)
    return (q.rot(y=ang) if ang else q).move(*at)
def tstrip(w, h, at, t, mat="PlasticBlack", ink="Paper"):
    """Small engraved strip with a real word (front of the plate at at.y)."""
    return move([box(w, .0027, h, (0, -.00135, 0), mat, .0005, 1, slice=9), text(t, h*.58, (0, -.0063, 0), ink, w*.88)], *at)
def _cell(name): sign(name, .1); x, y, w, h = hs._signs[name]["rect"]; e = 1.5; return ((x+e)/4096, 1-(y+h-e)/4096, (x+w-e)/4096, 1-(y+e)/4096), h/w
def plabel(name, w, at=(0, 0, 0)):
    """Printed label from the sign atlas, 2.6 mm in front of the surface at at.y, facing -Y."""
    uv, k = _cell(name); return hs._quad(w, w*k, uv, "Sign", at, .0026)
def wrap(name, r, h, z, a=-90, n=10):
    """Printed label around an upright cylinder: height h, centred on angle a, 2.6 mm off the wall of radius r."""
    uv, k = _cell(name); R1 = r+.0026; sp = h/k/R1; bm = bmesh.new(); l = bm.loops.layers.uv.new("UVMap"); C = []
    for i in range(n+1): t = math.radians(a)-sp/2+sp*i/n; C.append([bm.verts.new((R1*math.cos(t), R1*math.sin(t), z+q*h/2)) for q in (-1, 1)])
    for i in range(n):
        f = bm.faces.new((C[i][0], C[i+1][0], C[i+1][1], C[i][1]))
        for lp, (u, v) in zip(f.loops, ((i, 0), (i+1, 0), (i+1, 1), (i, 1))): lp[l].uv = (uv[0]+(uv[2]-uv[0])*u/n, uv[1]+(uv[3]-uv[1])*v)
    return Part(_mesh(bm), "Sign", 0, raw=True, uv="keep", smooth=181)
def tubelabel(name, w, r, at):
    """Printed label on the front of a lying tube (axis X)."""
    uv, k = _cell(name); R1 = r+.0026; sp = w*k/R1; bm = bmesh.new(); l = bm.loops.layers.uv.new("UVMap"); n = 6; C = []
    for i in range(n+1): t = -sp/2+sp*i/n; C.append([bm.verts.new((q*w/2, -R1*math.cos(t), R1*math.sin(t))) for q in (-1, 1)])
    for i in range(n):
        f = bm.faces.new((C[i][0], C[i][1], C[i+1][1], C[i+1][0]))
        for lp, (u, v) in zip(f.loops, ((0, i), (1, i), (1, i+1), (0, i+1))): lp[l].uv = (uv[0]+(uv[2]-uv[0])*u, uv[1]+(uv[3]-uv[1])*v/n)
    return Part(_mesh(bm), "Sign", 0, raw=True, uv="keep", smooth=181).move(*at)
def tankscreen(w, h, at, k):
    """One quarter of the last cell of the screen atlas: k = 0 T-05, 1 T-06, 2 T-07 (alarm)."""
    e = .002; u, v = .75+.125*(k % 2), .25-.125*(k//2); return hs._quad(w, h, (u+e, v-.125+e, u+.125-e, v-e), "Screen", at)
def bottle(at, r=.035, h=.12, kind="lab", mat="PlasticGrey", cap="PaintBlue", label=True, fill=None):
    """Reagent bottle standing on `at`."""
    h = min(h, r*(3.1 if kind == "jar" else 4.4))
    n = r*.42
    if kind == "jar": pr = [(0, 0), (r*.92, 0), (r, r*.10), (r, h*.80), (r*.92, h*.86), (0, h*.86)]; cp = [(0, h*.85), (r*.98, h*.85), (r*.98, h*.99), (r*.9, h), (0, h)]
    else: pr = [(0, 0), (r*.90, 0), (r, r*.12), (r, h*.62), (r*.86, h*.72), (n*1.15, h*.80), (n, h*.83), (n, h*.88), (0, h*.88)]; cp = [(0, h*.86), (n*1.35, h*.86), (n*1.35, h*.98), (n*1.2, h), (0, h)]
    ps = [lathe(pr, mat=mat, bv=.002, n=20, seg=1, slice=9), lathe(cp, mat=cap, bv=.001, n=16, seg=1, slice=9)]
    if label:                                                                              # the printed side looks roughly to the front
        q = int(abs(at[0]*977+at[1]*331+r*5e3)); lh = min(h*(.44 if kind == "jar" else .36), r*1.5); ps.append(wrap(("L_BRINE", "L_ACID", "L_ETOH", "L_BUFFER", "L_GROWTH")[q % 5], r, lh, h*(.43 if kind == "jar" else .365)))
    return move(rot(ps, z=R(0, 360)*.30-54), *at)
def scale_figure(x, y):
    """Preview only: 1.75 m dummy."""
    ps = [lathe([(0, 0), (.16, 0), (.20, .5), (.20, 1.35), (.10, 1.46), (.07, 1.52), (.105, 1.60), (.105, 1.68), (.06, 1.75), (0, 1.75)], (x, y, 0), mat="PaintDark", bv=.02)]
    return build("_figure", ps, ao=False)
def growth(seedpts, tris, voxel=.012, rough=.010, mat="Growth", depth=2):
    """Mineral scale: fused tapered nodules and spicules. seedpts: (base, direction, length, radius) list."""
    ps = []
    def ball(c, r): bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r); ps.append(raw_part(_mesh(bm), mat).move(*c))
    def branch(p, d, L, r, k):
        d = Vector(d).normalized(); q = [Vector(p)]
        for i in range(5): d = (d+Vector((R(-1, 1), R(-1, 1), R(-.6, 1)))*.22).normalized(); q.append(q[-1]+d*L/5)
        ps.append(sweep(q, r, mat, 7, radii=[r*(1-.13*i) for i in range(6)])); ball(q[-1], r*R(.55, .95))
        if k > 0:
            for _ in range(3 if k > 1 else 2):
                j = random_i(1, 4); v = (d+Vector((R(-1, 1), R(-1, 1), R(-.4, .8)))*1.1).normalized(); branch(q[j], v, L*R(.35, .62), r*R(.5, .7), k-1)
    for b, d, L, r in seedpts: ball(b, r*1.25); branch(b, d, L, r, depth)
    def disp(c, n):
        v = noise.noise(c*38)*.5+noise.noise(c*90)*.35; f = noise.noise(c*30, noise_basis='VORONOI_F2F1'); return rough*(v+f*.9-.25)
    return fuse(ps, mat, voxel, 1, tris, disp)
def crust(pts, tris, voxel=.0036, rough=.0042):
    """Scale crust on small samples: tight clusters of stubby nodules. pts: (centre, nodule radius, outward direction)."""
    S = []
    for c, r, d in pts:
        for _ in range(7):
            v = (Vector(d).normalized()+Vector((R(-1, 1), R(-1, 1), R(-1, 1)))*.75).normalized(); o = Vector(c)+Vector((R(-1, 1), R(-1, 1), R(-.4, .4)))*r*1.3; S.append((o, v, r*R(1.2, 2.8), r*R(.45, .85)))
    return growth(S, tris, voxel, rough, depth=1)
def random_i(a, b): return min(b, int(R(a, b+1)))

def glove(path, radii, hand_dir, side=1, mat="Rubber", tris=5200, cr=.0045, up=(0, -1, .15)):
    """Limp isolator glove: long sleeve with folds, palm and fingers fused into one skin."""
    P = curve(path, 8); n = len(P); rs = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(radii)), radii); ps = [sweep(P, .05, mat, 20, radii=list(rs))]
    w = P[-1]; d = Vector(hand_dir).normalized(); X = d.cross(Vector(up)).normalized()*side; N = X.cross(d).normalized()*side
    r = radii[-1]
    def seg(a, b, r0, r1):
        q = [a.lerp(b, i/4) for i in range(5)]; ps.append(sweep(q, r0, mat, 10, radii=[r0+(r1-r0)*i/4 for i in range(5)])); bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r1); ps.append(raw_part(_mesh(bm), mat).move(*b))
    for k in (-1.0, -.33, .33, 1.0): seg(w-d*.02+X*k*r*.35, w+d*.085+X*k*.032, r*.75, .0135)           # palm
    for k, L, c in ((-1.0, .066, .30), (-.33, .080, .16), (.33, .076, .22), (1.0, .056, .42)):          # fingers curl slightly
        a = w+d*.085+X*k*.032; m = a+d*L*.55+X*k*.006+N*L*c*.35; seg(a, m, .0125, .0115); seg(m, m+d*L*.45+N*L*c*.8, .0115, .0100)
    a = w+d*.030-X*.036; m = a+d*.034-X*.030+N*.012; seg(a, m, .0145, .0125); seg(m, m+d*.034-X*.008+N*.012, .0125, .0105)     # thumb
    A = [Vector(p) for p in P]
    def disp(c, no):
        i = min(range(n), key=lambda j: (A[j]-c).length_squared); t = i/(n-1); s = (c-A[i]).dot((A[min(i+1, n-1)]-A[max(i-1, 0)]).normalized())
        u = (t*(n-1)*((A[-1]-A[0]).length/(n-1))+s); k = noise.noise(Vector((c.x*9, c.y*9, c.z*9)))
        return (math.sin(u*150+k*7)*.0045+noise.noise(c*22)*.007)*(1-.75*t)*min(1, t*6+.2) if (c-w).dot(d) < .01 else noise.noise(c*55)*.0016
    skin = fuse(ps, mat, cr, 2, tris, disp); T0 = (P[1]-P[0]).normalized(); bm = bmesh.new(); bm.from_mesh(skin.me); bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if (f.calc_center_median()-P[0]).dot(T0) < .012 and f.normal.dot(T0) < -.55], context='FACES')
    bm.to_mesh(skin.me); bm.free(); k = int(n*.8); lin = sweep(P[:k], .05, mat, 24, radii=[r*.955 for r in rs[:k]]); bm = bmesh.new(); bm.from_mesh(lin.me); bm.normal_update()
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if len(f.verts) > 4 and (f.calc_center_median()-P[0]).length < .01], context='FACES'); bmesh.ops.reverse_faces(bm, faces=bm.faces); bm.to_mesh(lin.me); bm.free()
    return [skin, lin]                                                                                    # open mouth: the player looks into the sleeve

def ex(name, parts, **kw):
    """Export with a slicing policy: only painted / matte faces need the dense rows that carry wear and occlusion."""
    ps = flat(parts)
    for p in ps:
        if p.raw: continue
        c = np.array([v.co[:] for v in p.me.vertices]); L = float((c.max(0)-c.min(0)).max()); keep = p.mat.startswith("Paint") or p.mat in ("Epoxy", "Concrete", "PlasticGrey")
        if len(c) > 150 or L < .10: p.slice = 9
        elif not keep: p.slice = max(p.slice, .30)
    kw.setdefault("ao_dist", .16); return export(name, ps, **kw)

def show(name, cam, target, objs, fov=45, **kw):
    kw.setdefault("ambient", .22); kw.setdefault("key", .55); kw.setdefault("samples", 40); shot("lab_"+name, cam, target, objs, fov, **kw)

# =============================================================== hero: glovebox isolator
IS_A = math.degrees(math.atan2(.10, .72)); IS_L = math.hypot(.10, .72); IS_X = -.08; IS_W = 1.40
def is_front(ps): return move(rot(ps, x=-IS_A), IS_X, -.44, .86)
PORTS = [(-.47, .300), (-.17, .300), (.17, .300), (.47, .300)]
def isolator():
    S = "Stainless"; ps = []; t = .045
    # ---- undercarriage: welded square tube on braked castors, transverse ties, corner gussets
    xs, ys = (-.75, .55), (-.36, .36)
    for x in xs:
        for y in ys:
            ps += [box(t, t, .645, (x, y, .4775), S, .004, 3)]+castor((x, y, 0), .155, 40 if x < 0 else -25, y < 0)
            for s in (-1, 1): ps.append(poly([(0, 0), (.075, 0), (.075, .012), (.012, .075), (0, .075)], .006, 'Y', (0, -.003, 0), S, .0015).rot(y=90 if x < 0 else 180).move(x+(t/2 if x < 0 else -t/2), y, .775) if s > 0 else None)
    for z, a in ((.24, t), (.7775, t)):
        for y in ys: ps.append(box(xs[1]-xs[0]-t, a*.98, a, (sum(xs)/2, y, z), S, .004, 3))
        for x in xs: ps.append(box(a*.98, ys[1]-ys[0]-t, a, (x, 0, z), S, .004, 3))
    for x in xs:
        for y in ys:
            sx, sy = (1 if x < 0 else -1), (1 if y < 0 else -1)
            for z in (.263, .755): ps += [weld((x+sx*t/2, y-.020*0-sy*t*.5, z), (x+sx*t/2, y+sy*t*.5, z), .0022, S), weld((x-sx*t*.5, y+sy*t/2, z), (x+sx*t*.5, y+sy*t/2, z), .0022, S)]
    # shelf tray hung in the lower rails
    ps += [box(1.25, .66, .003, (-.10, 0, .268), S, .001)]
    for y in (-.33, .33): ps.append(box(1.25, .003, .035, (-.10, y, .284), S, .001))
    # shelf equipment: circulation blower, peroxide generator, waste carboy, supply unit
    ps += motor(.072, .24, (-.62, -.10, .27), 0, "PaintBlue")
    ps += [lathe([(0, 0), (.095, 0), (.105, .012), (.105, .060), (.095, .072), (0, .072)], (-.375, -.10, .36), 'X', "SteelRaw", .004, 36)]+ring([bolt((0, .094, 0), 'X', .004)], 8, 'X')*0
    ps += [bolt((-.300, -.10+.096*math.cos(a), .36+.096*math.sin(a)), 'X', .0042, "SteelDark") for a in np.linspace(0, 2*math.pi, 9)[:-1]]
    ps += tubing([(-.34, -.10, .45), (-.34, -.10, .60), (-.34, .10, .60), (-.34, .10, .83)], .024, [(0, .45), (2, .25)])+tubing([(-.303, -.10, .36), (-.22, -.10, .36), (-.22, -.10, .60), (-.22, .10, .60), (-.22, .10, .83)], .019, [(1, .30)])
    g = [box(.34, .40, .25, (0, 0, .125), "PaintWhite", .010, 3), box(.30, .012, .20, (0, -.204, .13), "PlasticGrey", .004)]+louver(.17, .09, 6, (-.045, -.209, .155), "PaintDark", .010, True)
    g += [lamp((.085, -.210, .185)), lamp((.110, -.210, .185), "EmisAmber"), knob((.097, -.210, .130), .013)]+dhandle(.12, (0, 0, .25), 'X', .02, .005)[:0]+[box(.05, .02, .05, (-.10, -.21, .06), "PlasticBlack", .003), cyl(.028, .03, (.09, .02, .25), 'Z', "PlasticBlack", .003, 24)]
    ps += move(g, .05, .04, .27); ps += [wire([(-.05, -.18, .33), (-.06, -.27, .31), (-.20, -.29, .285), (-.40, -.27, .280), (-.52, -.18, .30), (-.50, -.10, .50)], .006)]
    j = [poly(rr(.17, .17, .03), .19, 'Z', (0, 0, 0), "PlasticGrey", .010, 3), lathe([(0, 0), (.045, 0), (.030, .03), (.022, .035), (0, .035)], (0, 0, .19), mat="PlasticGrey", bv=.003, n=24), cyl(.026, .022, (0, 0, .222), 'Z', "PaintRed", .002, 20)]
    ps += move(j, .38, -.16, .27)+[wire([(.38, -.16, .50), (.38, -.14, .60), (.36, -.02, .70), (.34, .02, .80)], .006, "PlasticGrey"), plabel("X_WASTE", .125, (.38, -.245, .37))]
    for k in range(5): ps.append(wire([(.52+.004*k, .30-.02*k, .74), (.40-.03*k, .27, .62-.03*k), (.15-.04*k, .24, .55+.01*k), (-.02+.01*k, .22, .60-.02*k), (.0+.02*k, .20-.02*k, .52)], .0045+.001*(k % 3), "Rubber" if k % 2 else "PlasticBlack"))
    # ---- deck plate + chamber shell
    ps += [poly(rr(1.52, .92, .02), .030, 'Z', (IS_X, 0, .80), S, .004, 3), poly(rr(1.44, .86, .02), .03, 'Z', (IS_X, -.01, .83), S, .003)]
    x0, x1 = IS_X-IS_W/2, IS_X+IS_W/2; pr = [(-.44, .86), (.40, .86), (.40, 1.58), (-.34, 1.58)]
    ps += [poly(pr, .014, 'X', (x1-.014, 0, 0), S, .003)]
    lw = poly(pr, .014, 'X', (x0, 0, 0), S, .003, holes=[circle(.195, (.02, 1.20), 40)]); ps.append(lw)
    bk = poly(rect(IS_W-.03, .72, (IS_X, 1.22)), .014, 'Y', (0, .386, 0), S, .002, holes=[rr(.86, .34, .04, (IS_X-.14, 1.30))]); ps.append(bk)
    ps += [box(IS_W-.03, .75, .012, (IS_X, .02, .868), S, .002), box(IS_W-.002, .74, .014, (IS_X, .03, 1.573), S, .003)]
    for y in (.372,): ps.append(poly([(y, .874), (y+.014, .874), (y+.014, .90)], IS_W-.04, 'X', (x0+.02, 0, 0), S, 0))      # internal cove
    for z in (.86, 1.58):
        for x in (x0+.003, x1-.003): ps.append(weld((x, -.40 if z < 1 else -.31, z), (x, .39, z), .003, S))
    # rear observation frame (glass is in SM_Lab_IsolatorGlass)
    ps += [poly(rr(.98, .46, .05, (IS_X-.14, 1.30)), .012, 'Y', (0, .400, 0), S, .003, holes=[rr(.84, .32, .035, (IS_X-.14, 1.30))])]
    ps += [bolt((IS_X-.14+a, .412, 1.30+b), 'Y', .006, "SteelRaw") for a in np.linspace(-.45, .45, 8) for b in (-.195, .195)]
    # ---- sloped window frame, gasket and clamp strip with screws
    c = (0, IS_L/2); f = [poly(rr(IS_W, IS_L, .018, c), .024, 'Y', (0, -.024, 0), S, .004, 3, holes=[rr(1.27, .60, .045, c)])]
    f += [poly(rr(1.36, .690, .03, c), .010, 'Y', (0, -.034, 0), S, .003, holes=[rr(1.24, .57, .035, c)]), poly(rr(1.262, .592, .04, c), .012, 'Y', (0, -.016, 0), "Rubber", 0, holes=[rr(1.222, .552, .03, c)])]
    f += [bolt((x, -.034, z), '-Y', .0062, "SteelRaw") for x in np.linspace(-.62, .62, 11) for z in (c[1]-.314, c[1]+.314)]+[bolt((s*.649, -.034, z), '-Y', .0062, "SteelRaw") for s in (-1, 1) for z in np.linspace(c[1]-.2, c[1]+.2, 4)]
    # glove ports: moulded ring, black clamp band, inner flange
    for i, (x, z) in enumerate(PORTS):
        r = [lathe([(.098, -.030), (.132, -.030), (.138, -.022), (.138, .006), (.128, .018), (.121, .040), (.112, .046), (.104, .046), (.098, .040), (.098, -.030)], axis='-Y', mat="PaintWhite", bv=.003, n=44),
             lathe([(.120, .020), (.129, .021), (.129, .034), (.119, .034), (.120, .020)], axis='-Y', mat="Rubber", bv=.002, n=48),
             lathe([(.100, -.050), (.126, -.050), (.126, -.030), (.100, -.030), (.100, -.050)], axis='-Y', mat="PlasticGrey", bv=.003, n=48)]
        r += ring([bolt((.1325, -.017, 0), '-Y', .0040, "SteelRaw")], 8, 'Y', start=22)
        r += [box(.020, .014, .030, (0, -.027, -.128), "SteelRaw", .002), cyl(.004, .030, (-.015, -.032, -.128), 'X', "SteelRaw", .0005, 10)]
        if i == 3:                                                                                       # shuttered port: plug with bayonet grip
            r += [lathe([(0, .012), (.097, .012), (.097, .026), (.080, .034), (.050, .030), (0, .030)], axis='-Y', mat="PlasticGrey", bv=.003, n=48), poly(slot(.13, .030), .020, 'Y', (0, -.052, 0), "PlasticBlack", .005, 3).rot(y=35)]
        for q_ in flat(r): q_.M = Matrix.Diagonal((.92, 1, .92, 1)) @ q_.M
        f += move(r, x, 0, z)
    rs_ = (.089, .086, .070, .051, .040)
    ps += is_front(f+move(glove([(0, -.004, 0), (0, -.075, -.010), (.004, -.118, -.075), (.004, -.122, -.180), (0, -.112, -.285)], rs_, (.03, .10, -1), 1, tris=4600), PORTS[2][0], 0, PORTS[2][1]))
    gy, gz = -.44+PORTS[0][1]*.1376, .86+PORTS[0][1]*.9905                                                # inside: limp sleeves drape to the tray right behind the glass
    ps += move(glove([(0, .0, 0), (0, .055, -.006), (.006, .110, -.065), (.024, .145, -.150), (.050, .185, -.222)], rs_, (.55, .80, -.10), 1, up=(0, 0, 1), tris=4600), IS_X+PORTS[0][0], gy, gz)
    ps += move(glove([(0, .0, 0), (0, .060, -.004), (.010, .130, -.045), (.045, .190, -.110), (.085, .225, -.165)], rs_, (.50, .45, -.55), -1, up=(0, -1, .3), tris=4600), IS_X+PORTS[1][0], gy, gz)
    # name plate + warning on the sill
    ps += is_front(sign("m_gloves", .055, (-.655, -.035, .055), False)*0)
    # ---- transfer lock on the left end: flanged barrel, domed round door on a yoke hinge, swing bolts
    a = [lathe([(.180, 0), (.250, 0), (.250, .016), (.206, .016), (.206, .175), (.232, .175), (.232, .195), (.180, .195), (.180, 0)], axis='Z', mat=S, bv=.003, n=64), tube(.226, .184, .006, (0, 0, .195), mat="Rubber", n=56)]
    a += ring([bolt((.229, 0, .016), 'Z', .0075, "SteelRaw")], 16)
    a += [lathe([(0, 0), (.232, 0), (.232, .018), (.212, .024), (.19, .028), (.10, .048), (0, .054)], (0, 0, .201), mat=S, bv=.003, n=64), tube(.072, .056, .012, (0, 0, .250), mat=S, bv=.003), cyl(.057, .004, (0, 0, .250), 'Z', "PlasticBlack", 0, 32)]
    a += ring([bolt((.064, 0, .262), 'Z', .0035, "SteelRaw")], 8)
    sw = [box(.030, .024, .030, (.244, 0, .186), S, .003), cyl(.006, .062, (.250, 0, .182), 'Z', "SteelRaw", .001, 12), cyl(.014, .005, (.250, 0, .222), 'Z', "SteelRaw", .001, 16), box(.046, .012, .010, (.250, 0, .232), "PaintAccent", .004)]
    a += ring(sw, 6, start=30)
    a += [box(.05, .13, .020, (0, .262, .185), S, .004), box(.036, .20, .014, (0, .18, .238), S, .004), cyl(.010, .07, (-.035, .285, .212), 'X', "SteelRaw", .0015, 16), box(.05, .016, .05, (0, .285, .205), S, .004)]
    a += [poly(slot(.13, .026), .018, 'Z', (0, -.13, .243), "PlasticBlack", .005, 3)]
    aa = flat(a); [setattr(p, "M", Matrix(((0, 0, -1, 0), (0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 0, 1))) @ p.M) for p in aa]; ps += move(aa, x0, .02, 1.20)
    ps += [poly([(0, 0), (.15, 0), (.0, -.17)], .008, 'Y', (0, -.004, 0), S, .0015).rot(z=180).move(x0-.002, y, .985) for y in (-.09, .13)]
    # ---- control column: carcass, doors with shadow gaps, sloped operator panel
    cx, cw = .865, .43; y0 = -.38
    ps += [box(cw-.02, .76, 1.50, (cx, .02, .93), "PlasticBlack", .003), box(cw, .012, 1.52, (cx, .400, .935), S, .003)]
    for s in (-1, 1): ps += [box(.012, .755, 1.52, (cx+s*(cw/2-.006), .017, .935), S, .003)]+castor((cx+s*.14, -.28, 0), .155, 15*s, True)[:]+castor((cx+s*.14, .30, 0), .155, -30*s, False)
    ps += [box(cw, .76, .014, (cx, .02, .164), S, .003), box(cw, .77, .016, (cx, .015, 1.698), S, .004)]
    d = plate(cw-.034, .52, .014, (cx, y0+.004, .44), S, .003, ch=.0)+[box(.002, .002, .002, (cx, 0, .3), S, 0)]
    d += louver(.26, .15, 7, (cx-.03, y0-.011, .315), S, .012, True)+dhandle(.10, (cx+.150, y0-.010, .50))+[qlatch((cx+.150, y0-.010, .62))]+hinge((cx-.203, y0-.010, .62))+hinge((cx-.203, y0-.010, .27))
    d += sign("w_electric", .075, (cx-.09, y0-.0105, .56), False)
    d += plate(cw-.034, .30, .014, (cx, y0+.004, .862), S, .003); ps += d
    for i, v in enumerate((.35, .62, .18)): ps += gauge(.044, (cx-.125+.125*i, y0-.010, .915), v, stem=False)
    for i in range(3): ps += knob((cx-.125+.125*i, y0-.010, .785), .017, -60+50*i)+tstrip(.072, .017, (cx-.125+.125*i, y0-.010, .826), ("FLOW", "PRESS", "PURGE")[i])
    # operator panel: tilted, with bezel, function keys, e-stop
    ps += [poly([(y0+.01, 1.02), (y0-.055, 1.06), (y0-.012, 1.54), (y0+.01, 1.60), (y0+.10, 1.60), (y0+.10, 1.02)], cw-.030, 'X', (cx-cw/2+.015, 0, 0), S, .006, 3)]
    q = [poly(rr(.36, .46, .012, (0, .235)), .010, 'Y', (0, -.010, 0), "PlasticBlack", .003), poly(rr(.33, .225, .010, (0, .335)), .010, 'Y', (0, -.018, 0), "PlasticBlack", .003, holes=[rr(.292, .19, .004, (0, .335))])]
    q += [screen(.294, .192, (0, -.0115, .335), "air")]+[box(.024, .006, .014, (-.115+.033*i, -.012, .196), "PlasticGrey", .0015) for i in range(8)]
    q += estop((-.115, -.010, .095), .021)+[lamp((-.02, -.010, .130), "EmisGreen", .009), lamp((.03, -.010, .130), "EmisAmber", .009), lamp((.08, -.010, .130), "Lens", .009)]
    for i, m in enumerate(("PaintGreen", "PlasticBlack", "PaintRed")): q += [cyl(.0135, .004, (-.02+.05*i, -.010, .078), '-Y', "SteelRaw", .0008, 20), cyl(.0105, .009, (-.02+.05*i, -.010, .078), '-Y', m, .0015, 20)]
    q += knob((.140, -.010, .105), .016, 40); ps += move(rot(q, x=-5.1), cx, y0-.055, 1.062)
    ps += plate(cw-.034, .066, .014, (cx, y0+.004, 1.652), S, .003)+sign("LAB", .16, (cx-.10, y0-.0105, 1.652), False)
    sd = plate(.52, .62, .010, (0, 0, .50), S, .003, ch=.02)+louver(.30, .12, 6, (0, -.010, .30), S, .012)+[qlatch((x, -.010, .76)) for x in (-.21, .21)]+hinge((-.15, -.010, .205), .06)[:0]+sign("HV", .15, (-.13, -.010, .66), False)
    sd += [box(.12, .0030, .074, (.17, -.0115, .62), "SteelRaw", .0005)]+[text(t_, .0088, (.17, -.0166, .643-.0155*i), "PlasticBlack", .105) for i, t_ in enumerate(("ISOLATOR I-2", "CLASS 3  -60 Pa", "230 V  6.3 A", "NB-7  1987"))]
    ps += move(rot(sd, z=90), cx+cw/2, .03, .0)
    rr_ = [cyl(.018, .016, (x, 0, .24), '-Y', "SteelRaw", .002, 20) for x in (-.13, -.06, .01)]+[cyl(.012, .024, (x, 0, .24), '-Y', m, .002, 16) for x, m in ((-.13, "PaintBlue"), (-.06, "PaintBlue"), (.01, "PaintRed"))]+[box(.09, .035, .06, (.12, -.015, .25), "PlasticBlack", .005)]
    rr_ += louver(.24, .24, 9, (0, 0, .62), S, .014)+plate(.36, .46, .010, (0, 0, 1.25), S, .003, bolts=4, bolt_r=.006)+sign("w_electric", .08, (0, -.010, 1.30), False)
    ps += move(rot(rr_, z=180), cx, .406, 0)
    # side: key tray, cable entries on top, signal lamp stack
    ps += [cyl(.014, .10, (cx+.14, .28, 1.70), 'Z', S, .001, 14)]
    for i, m in enumerate(("EmisGreen", "Lens", "Lens")): ps += [cyl(.026, .040, (cx+.14, .28, 1.80+.048*i), 'Z', m, .003, 24), cyl(.028, .008, (cx+.14, .28, 1.84+.048*i), 'Z', "PlasticBlack", .001, 24)]
    ps += [cyl(.028, .012, (cx+.14, .28, 1.79), 'Z', "PlasticBlack", .002, 24), lathe([(0, 0), (.028, 0), (.022, .012), (0, .014)], (cx+.14, .28, 1.944), mat="PlasticBlack", bv=.002, n=24)]
    # ---- roof services: two filter housings, manifold, exhaust damper, gauges, lamp housing
    for x in (-.50, .02):
        h = [lathe([(0, 0), (.150, 0), (.150, .012), (.128, .014), (.128, .20), (.143, .205), (.143, .215), (0, .215)], mat=S, bv=.003, n=56), lathe([(.118, .208), (.156, .208), (.156, .232), (.118, .232), (.118, .208)], mat="SteelRaw", bv=.003, n=56),
             lathe([(0, .222), (.143, .222), (.143, .232), (.126, .262), (.07, .286), (.036, .290), (.036, .315), (0, .315)], mat=S, bv=.003, n=56)]
        h += ring([box(.030, .024, .034, (.162, 0, .220), "SteelRaw", .003), cyl(.0045, .05, (.170, -.025, .220), 'Y', "SteelRaw", .0005, 10), box(.016, .010, .016, (.170, .026, .220), "SteelDark", .002)], 2, start=70)
        h += ring([bolt((.140, 0, .012), 'Z', .0055, "SteelRaw")], 10); h += triclamp(.036, (0, 0, .322), roll=30)
        h += [box(.10, .002, .055, (0, -.1285, .11), "PaintAccent", 0)]*0
        ps += move(h, x, .10, 1.58)
    ps += tubing([(-.50, .10, 1.90), (-.50, .10, 2.035), (.40, .10, 2.035)], .036, [(1, .30)])+tubing([(.02, .10, 1.90), (.02, .10, 2.02)], .036)+tubing([(.40, .10, 2.035), (.66, .10, 2.035), (.66, .10, 1.71)], .036, [(0, .28), (1, .55)])
    ps += [cyl(.052, .010, (.66, .10, 1.705), 'Z', S, .002, 28)]+dvalve((.27, .10, 2.035), (1, 0, 0), (0, -1, .55), .024, "PaintAccent")
    ps += [box(1.02, .16, .05, (-.10, -.19, 1.605), "PaintWhite", .008, 3)]+dhandle(.10, (-.10, -.19, 1.63), 'X', .025)[:0]                              # lamp housing on the roof plate
    ps += [box(.94, .12, .006, (-.10, -.19, 1.563), "PlasticGrey", .001), box(.90, .085, .006, (-.10, -.19, 1.5585), "EmisWhite", .001)]
    for x in (-.55, .35): ps += bolts([(x, -.23, 1.63), (x, -.15, 1.63)], 'Z', .005, "SteelRaw")
    gb = [poly(rect(.42, .135, ch4=(0, 0, .02, .02)), .006, 'Y', (0, 0, 0), S, .0015), box(.42, .05, .006, (0, .025, -.0645), S, .0015)]
    for i, v in enumerate((.5, .42, .75)): gb += gauge(.050, (-.135+.135*i, 0, .004), v, stem=False)
    ps += move(rot(gb, x=-12), .30, -.27, 1.70)
    for i in range(3): ps.append(wire([(.165+.135*i, -.245, 1.70), (.165+.13*i, -.20, 1.71), (.15+.11*i, -.09, 1.66+.02*i), (.14+.10*i, .02, 1.60)], .0042, "PlasticGrey"))
    # service umbilical: hose from the roof to the rear, cable bunch into the column
    ps += [hose([(-.50, .23, 1.70), (-.50, .34, 1.72), (-.52, .43, 1.62), (-.60, .46, 1.35), (-.66, .44, 1.0), (-.62, .30, .62), (-.60, .10, .50), (-.62, .0, .47)], .030, "PlasticBlack", .017, .17, n=11), cyl(.040, .05, (-.50, .215, 1.70), 'Y', S, .003, 24)]
    for k in range(4): ps.append(wire([(cx-.10+.03*k, .22, 1.70), (cx-.10+.028*k, .23, 1.80+.02*k), (.52-.03*k, .30, 1.78), (.36-.05*k, .32, 1.62), (.30-.05*k, .33, 1.585)], .0055))
    for k in range(4): ps += gland((cx-.10+.03*k, .22, 1.706), (0, 0, 1), .0062)+gland((.30-.05*k, .33, 1.58), (0, 0, 1), .0062)
    ps += tubing([(.45, .30, 1.58), (.45, .30, 1.86), (.45, .10, 1.86), (.45, .10, 1.998)], .014, [(0, .5)])+bvalve((.45, .30, 1.66), (0, 0, 1), (0, -1, 0), .012)
    # ---- interior: perforated tray, vial rack, balance, dish with scale, forceps, rail with hooks
    for i in range(9): ps.append(box(.004, .56, .014, (-.62+.13*i, .05, .881), S, .001))
    ps += [box(1.14, .60, .004, (-.10, .05, .890), S, .001)]
    z = .892; k = [poly(rect(.26, .09, ch=.006), .008, 'Z', (0, 0, zz), "PaintBlue", .002) for zz in (0, .045)]+[box(.008, .08, .05, (s*.126, 0, .026), "PaintBlue", .002) for s in (-1, 1)]
    for i in range(8):
        for j_ in range(2):
            if (i, j_) in ((2, 0), (5, 1), (6, 0)): continue
            k += [cyl(.0095, .075, (-.105+.030*i, -.02+.04*j_, .010), 'Z', "Lens", .002, 14), cyl(.0105, .014, (-.105+.030*i, -.02+.04*j_, .085), 'Z', "PlasticGrey" if (i+j_) % 3 else "PaintRed", .001, 12)]
    ps += move(rot(k, z=8), .34, .17, z)
    ps += [box(.20, .22, .055, (-.62, .17, z+.0275), "PaintWhite", .008, 3), cyl(.055, .008, (-.62, .19, z+.056), 'Z', S, .002, 32), box(.10, .004, .024, (-.62, .057, z+.030), "PlasticBlack", .001), box(.05, .001, .013, (-.63, .0545, z+.031), "EmisGreen", 0)]
    co = []                                                                                              # split brine-ice core on V-blocks, scale creeping over one end
    for x in (-.15, .13): co.append(poly([(-.052, 0), (.052, 0), (.052, .038), (0, .012), (-.052, .038)], .022, 'X', (x-.011, 0, 0), "PlasticGrey", .002))
    a8 = [math.pi+math.pi*i/14 for i in range(15)]
    co += [poly([(.044*math.cos(a), .060+.044*math.sin(a)) for a in a8]+[(.030, .064), (.004, .058), (-.022, .063)], L, 'X', (x, 0, 0), "Lens", .0015, smooth=24) for x, L in ((-.215, .142), (-.069, .105), (.042, .16))]
    co += [crust([((.10, .0, .062), .016, (0, 0, 1)), ((.15, -.015, .058), .019, (.2, -.6, .8)), ((.19, .0, .045), .016, (1, 0, .3)), ((.055, -.02, .056), .011, (-.2, -.6, 1)), ((.13, -.04, .040), .013, (0, -1, .2))], 9000, .0036, .0048)]
    jk = [poly(rr(.30, .13, .008), .008, 'Z', (0, 0, 0), "Stainless", .002), poly(rr(.44, .13, .008), .006, 'Z', (0, 0, .176), "Stainless", .002), cyl(.004, .20, (-.02, -.05, .09), 'X', "SteelRaw", .0005, 10), cyl(.013, .018, (.18, -.05, .09), 'X', "PaintAccent", .002, 16)]
    for y in (-.052, .052):
        for a in (-1, 1): jk.append(box(.27, .004, .016, (0, y+a*.0025, .092), "SteelRaw", .001).rot(y=a*36, about=(0, 0, .092)))
        jk += [cyl(.005, .012, (x, y-.006, h_), 'Y', "SteelDark", .001, 10) for x, h_ in ((0, .092), (-.105, .014), (.105, .014), (-.105, .170), (.105, .170))]
    ps += move(rot(jk+move(co, 0, 0, .182), z=-7), -.02, .16, z)
    ps += [lathe([(0, 0), (.055, 0), (.058, .014), (.055, .014), (.052, .003), (0, .003)], (.20, -.03, z), mat="Lens", bv=.0008, n=36), crust([((.20, -.03, z+.008), .010, (0, 0, 1)), ((.222, -.02, z+.006), .007, (.5, .3, 1)), ((.18, -.045, z+.006), .006, (-.6, -.2, 1))], 3200, .0026, .003)]
    ps += [sweep([(.32, -.05, z+.004), (.38, -.075, z+.006), (.44, -.095, z+.004)], .0028, "SteelRaw", 8), sweep([(.32, -.05, z+.004), (.385, -.065, z+.006), (.445, -.088, z+.004)], .0028, "SteelRaw", 8)]
    ps += [cyl(.007, 1.10, (-.63, .355, 1.50), 'X', S, .001, 14)]+[box(.014, .035, .024, (x, .370, 1.50), S, .002) for x in (-.60, -.08, .44)]
    for x, L in ((-.40, .13), (-.32, .17), (.10, .15)): ps += [sweep(fillet([(x, .355, 1.512), (x, .343, 1.505), (x, .345, 1.47), (x, .345, 1.50-L)], .006, 4), .003, "SteelRaw", 8), box(.012, .012, .05, (x, .345, 1.50-L-.02), "PlasticBlack", .003)]
    ps += bottle((-.36, .28, z), .034, .13, "lab", "PlasticGrey", "PaintBlue")+bottle((-.27, .30, z), .028, .10, "jar", "PaintWhite", "PaintRed")
    ps += sign("CORROSIVE", .17, (IS_X-.55, -.4615, .815), True)
    col = [((-.08, .0, .48), (1.45, .84, .96)), ((-.08, .02, 1.25), (1.42, .80, .66)), ((-.92, .02, 1.20), (.36, .55, .55)), ((.865, .0, .87), (.44, .86, 1.74)), ((-.05, .05, 1.85), (1.45, .45, .54))]
    ob = ex("SM_Lab_Isolator", ps, col=col)
    # ---- separate glass, same origin
    gl = [poly(rr(1.258, .588, .038, c), .010, 'Y', (0, -.0155, 0), "Glass", .001, 1, holes=[circle(.117, p, 40) for p in PORTS], slice=9)]
    gl = is_front(gl)+[poly(rr(.93, .41, .045, (IS_X-.14, 1.30)), .010, 'Y', (0, .3975-.0085+.0005, 0), "Glass", .001, 1, slice=9)][:0]+[poly(rr(.855, .335, .038, (IS_X-.14, 1.30)), .009, 'Y', (0, .388, 0), "Glass", .001, 1, slice=9)]
    og = ex("SM_Lab_IsolatorGlass", gl, ao=False, nanite=False)
    return ob, og
def pv_isolator():
    o = [REG["SM_Lab_Isolator"], REG["SM_Lab_IsolatorGlass"]]; f = scale_figure(-1.6, -.3)
    show("isolator", (-1.7, -3.0, 1.65), (.0, 0, 1.03), o+[f], 64)
    show("isolator_close", (-.15, -1.25, 1.42), (-.10, 0, 1.12), o, 58)
    show("isolator_ctrl", (1.75, -1.7, 1.75), (.40, -.1, 1.15), o, 58)
    show("isolator_back", (-1.7, 2.0, 1.6), (0, 0, 1.0), o, 52)

# =============================================================== hero: specimen tank T-07
TG0, TG1, TGR = .745, 2.135, .550                                    # glass cylinder z range and outer radius
def tank_flange(z, up=1):
    """Glass retaining flange pair with gasket, bolts at 24 stations (tie rods take every fourth)."""
    q = [lathe([(.50, 0), (.632, 0), (.640, .008), (.640, .030), (.632, .038), (.50, .038), (.50, 0)], mat="Stainless", bv=.003, n=72, seg=2), lathe([(.502, .038), (.622, .038), (.622, .043), (.502, .043), (.502, .038)], mat="Rubber", bv=0, n=72),
         lathe([(.505, .043), (.628, .043), (.628, .070), (.618, .078), (.505, .078), (.505, .043)], mat="Stainless", bv=.003, n=72), lathe([(.5525, .078), (.584, .078), (.584, .112), (.578, .122), (.5525, .122), (.5525, .078)], mat="Stainless", bv=.0025, n=72),
         lathe([(.5505, .10), (.558, .10), (.558, .130), (.5505, .130), (.5505, .10)], mat="Rubber", bv=.001, n=72)]
    for i in range(24):
        a = math.radians(15*i)
        if i % 4 == 0: continue
        q += [bolt((.606*math.cos(a), .606*math.sin(a), .078), 'Z', .0085, "SteelRaw"), bolt((.606*math.cos(a), .606*math.sin(a), 0), '-Z', .0085, "SteelRaw")]
    if up < 0: rot(q, x=180)
    return move(q, 0, 0, z)
TSTATE = {"T07": (None, ("EmisGreen", "EmisAmber", "Lens"), (.45, .60)), "T05": (0, ("EmisGreen", "Lens", "Lens"), (.36, .44)), "T06": (1, ("EmisGreen", "EmisAmber", "Lens"), (.52, .78)), "T07X": (2, ("EmisRed", "EmisRed", "EmisAmber"), (.0, .97))}
def tank_body(broken=False, no="T07"):
    """no: T05 (on hold), T06 (active), T07 (as first built); the broken tank is T-07 in alarm."""
    S = "Stainless"; ps = []; scr, lm, gv = TSTATE["T07X" if broken else no]
    # plinth, base ring, ribs (load path: flange -> ribs -> anchored ring)
    ps += [lathe([(0, 0), (.650, 0), (.650, .065), (.632, .085), (0, .085)], mat="Epoxy", bv=.005, n=72), lathe([(.36, .085), (.622, .085), (.622, .105), (.36, .105), (.36, .085)], mat=S, bv=.003, n=72)]
    rib = [poly([(.41, .105), (.612, .105), (.612, .135), (.585, .175), (.585, .575), (.622, .628), (.622, .660), (.41, .660)], .012, 'Y', (0, -.006, 0), S, .002, holes=[slot(.24, .07, (0, 0))[:0] or [(z_[1]*1.0+.50, z_[0]+.40) for z_ in slot(.26, .075)][::-1]]), box(.010, .055, .40, (.588, 0, .375), S, .002)]
    for s in (-1, 1): rib += [bolt((.560, s*.052, .105), 'Z', .013, "SteelDark"), weld((.42, s*.007, .106), (.605, s*.007, .106), .003, S), poly([(.0, 0), (.085, 0), (0, .085)], .008, 'X', (.545, 0, .105), S, .001).move(0, 0, 0) if s > 0 else poly([(0, 0), (0, .085), (-.085, 0)], .008, 'X', (.545, 0, .105), S, .001)]
    ps += ring(rib, 6)
    ps += [lathe([(0, .215), (.06, .215), (.20, .235), (.33, .285), (.385, .345), (.395, .39), (.395, .660), (0, .660)], mat=S, bv=0, n=64, smooth=40), lathe([(.394, .462), (.403, .462), (.403, .500), (.394, .500), (.394, .462)], mat=S, bv=.002, n=64)]
    for z in (.392,): ps.append(lathe([(.392, z-.005), (.3985, z-.002), (.3985, z+.002), (.392, z+.005), (.392, z-.005)], mat=S, bv=0, n=64))
    ps += tank_flange(.660)
    # drain: nozzle under the dish, header ring around the vessel foot
    ps += tubing([(0, 0, .22), (0, 0, .150), (.0, -.46, .150)], .021, [(0, .55), (1, .55)])
    hr = [(.455*math.cos(a), .455*math.sin(a), .150) for a in np.linspace(math.radians(-90), math.radians(-30), 13)]; ps.append(sweep(hr, .021, S, 16)); hr = [(.455*math.cos(a), .455*math.sin(a), .150) for a in np.linspace(math.radians(-90), math.radians(-150), 13)]; ps.append(sweep(hr, .021, S, 16))
    # ---- bay -30: circulation pump on a rail, suction from the header, discharge to the flange
    b = [box(.30, .13, .012, (0, -.505, .122), S, .002)]+motor(.058, .185, (-.155, -.505, .128), 0, "PaintBlue")
    b += [lathe([(0, 0), (.060, 0), (.068, .008), (.068, .040), (.058, .050), (.024, .050), (.024, .062), (0, .062)], (.035, -.505, .2005), 'X', "SteelRaw", .003, 32)]+[bolt((.086, -.505+.054*math.cos(a), .2005+.054*math.sin(a)), 'X', .004, "SteelDark") for a in np.linspace(.4, .4+2*math.pi, 7)[:-1]]
    b += tubing([(.035+.03, -.505, .26), (.065, -.505, .40), (.065, -.505, .52), (.065, -.430, .52), (.065, -.370, .52)], .017, [(0, .30), (3, .05)])+dvalve((.065, -.505, .415), (0, 0, 1), (.25, -1, 0), .0165, "PaintAccent")
    b += tubing([(.095, -.505, .2005), (.165, -.505, .2005), (.165, -.42, .2005), (.165, -.375, .2005)], .017, [(0, .25)])
    b += [wire([(-.06, -.50, .285), (-.09, -.52, .36), (-.15, -.47, .42), (-.19, -.42, .50), (-.19, -.41, .60)], .0055)]
    ps += rot(b, z=60)
    # ---- bay -150: polishing filter, sample cock, thermowell
    b = [lathe([(0, 0), (.050, 0), (.055, .012), (.055, .15), (.050, .156), (0, .156)], (-.05, -.500, .215), mat=S, bv=.002, n=36), lathe([(0, .156), (.050, .156), (.055, .162), (.055, .215), (.035, .245), (.018, .250), (.018, .275), (0, .275)], (-.05, -.500, .215), mat=S, bv=.002, n=36)]
    b += triclamp(.052, (-.05, -.500, .371), roll=-60)+triclamp(.018, (-.05, -.500, .492), roll=20)+gauge(.032, (-.05, -.500+.012, .545), .55)+[cyl(.012, .05, (-.05, -.500, .200), 'Z', S, .001, 16), box(.012, .10, .035, (-.05, -.455, .30), S, .002), cyl(.02, .02, (-.05, -.5, .495), 'Z', S, .002, 20)]
    b += tubing([(-.05, -.500, .205), (-.05, -.500, .155)], .012)+tubing([(-.05+.05, -.500, .40), (.055, -.500, .40), (.055, -.500, .53), (.055, -.375, .53)], .012, [(0, .6)])+bvalve((.055, -.500, .465), (0, 0, 1), (1, -.6, 0), .010)
    b += tubing([(.14, -.375, .30), (.14, -.470, .30), (.14, -.515, .30), (.14, -.515, .245)], .009)+bvalve((.14, -.455, .30), (0, 1, 0), (0, 0, 1), .009, False, "PaintRed")+[lathe([(0, 0), (.034, 0), (.038, .07), (.036, .07), (.032, .004), (0, .004)], (.14, -.515, .1055), mat=S, bv=.001, n=28)]
    ps += rot(b, z=-60)
    # ---- front bay: control desk on brackets
    c = [poly([(-.690, .200), (-.520, .200), (-.520, .620), (-.630, .620), (-.690, .400)], .40, 'X', (-.20, 0, 0), "PaintWhite", .007, 3), box(.36, .004, .165, (0, -.692, .300), S, .001)]
    ang = math.degrees(math.atan2(.06, .22)); q = [poly(rr(.372, .206, .012), .006, 'Y', (0, -.006, 0), "PlasticBlack", .002), poly(rr(.200, .156, .008, (-.062, 0)), .010, 'Y', (0, -.013, 0), "PlasticBlack", .002, holes=[rr(.176, .132, .003, (-.062, 0))]), screen(.178, .134, (-.062, -.0075, 0), "samples") if scr is None else tankscreen(.178, .134, (-.062, -.0075, 0), scr)]
    q += knob((.085, -.006, .055), .015, 20)+knob((.140, -.006, .055), .015, -70)+estop((.112, -.006, -.045), .017)+[lamp((.075+.0375*i, -.006, .005), m) for i, m in enumerate(lm)]
    c += move(rot(q, x=-ang), 0, -.6605, .511)+gauge(.038, (-.115, -.694, .312), gv[0], stem=False)+gauge(.038, (-.020, -.694, .312), gv[1], stem=False)+tstrip(.070, .014, (-.115, -.694, .258), "TANK bar")+tstrip(.070, .014, (-.020, -.694, .258), "TEMP C")+[bolt((x, -.694, z), '-Y', .0045, "SteelRaw") for x in (-.168, .168) for z in (.228, .372)]
    c += [cyl(.014, .012, (.075+.045*i, -.694, .325), '-Y', "SteelRaw", .001, 6) for i in range(2)]+[cyl(.011, .030, (.075+.045*i, -.700, .325), '-Y', "PlasticBlack", .002, 14) for i in range(2)]
    c += [wire([(.075+.045*i, -.728, .325), (.080+.045*i, -.760, .290), (.09+.045*i, -.742, .190), (.10+.04*i, -.69, .125), (.13+.05*i, -.60, .118), (.20+.03*i, -.50, .125)], .006) for i in range(2)]
    c += [box(.03, .10, .05, (s*.16, -.50, .24), S, .002) for s in (-1, 1)]+[box(.03, .10, .05, (s*.16, -.50, .57), S, .002) for s in (-1, 1)]; ps += c
    ps += sign(no, .28, (0, -.652, .672), True)+[box(.022, .040, .006, (x, -.632, .640), S, .001) for x in (-.09, .09)]+[box(.022, .005, .060, (x, -.6485, .652), S, .001) for x in (-.09, .09)]
    # ---- rear bays: curved enamel access panels
    for k in range(3):
        a = 90+(k-1)*60; q = [arc_panel(.606, .012, .435, -25.5, 25.5, .150, "PaintWhite", .003), arc_panel(.614, .008, .16, -14, 14, .33, "PaintWhite", .003)]
        for s in (-1, 1):
            for z in (.19, .545): q += [move(qlatch((0, 0, 0)), 0, 0, 0)][0:0]+rot(move(rot(qlatch((0, 0, 0)), z=90), .606, 0, z), z=s*22)
        for i in range(5): q.append(arc_panel(.609, .010, .008, -12, 12, .20+.022*i, "PlasticBlack", 0))
        ps += rot(q, z=a)
    # ---- tie rods with lock nuts, split guard band
    for i in range(6):
        a = 60*i; x, y = .606*math.cos(math.radians(a)), .606*math.sin(math.radians(a)); bent = broken and i in (4, 5)
        if bent:
            o = Vector((math.cos(math.radians(a)), math.sin(math.radians(a)), 0)); ps.append(sweep(curve([Vector((x, y, .735)), Vector((x, y, .95))+o*.015, Vector((x, y, 1.35))+o*(.13 if i == 4 else .06)+Vector((.03, 0, 0)), Vector((x, y, 1.75))+o*.05, Vector((x, y, 2.15))], 10), .013, "SteelRaw", 14))
        else: ps.append(cyl(.013, 1.42, (x, y, .735), 'Z', "SteelRaw", .001, 18, slice=9))
        for z, d_ in ((.738, 1), (2.142, -1)): ps += [cyl(.028, .005*d_, (x, y, z), 'Z', "SteelRaw", .001, 24), cyl(.024, .022, (x, y, z+.004 if d_ > 0 else z-.026), 'Z', "SteelRaw", .002, 6), cyl(.024, .012, (x, y, z+.029 if d_ > 0 else z-.041), 'Z', "SteelRaw", .002, 6)]
    for z, sp in ((1.44, None),):
        for a0, a1 in (((-58, 238),) if not broken else ((2, 178), (182, 215))):
            ps.append(arc_panel(.590, .010, .045, a0, a1, z-.0225, S, .002, n=int(abs(a1-a0)/4)))
        if not broken: ps += rot(plate(.10, .07, .010, (0, -.590, z), S, .002)+bolts([(sx*.03, -.600, z+sz*.018) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .006, "SteelRaw")+[box(.004, .012, .07, (0, -.597, z), "PlasticBlack", 0)], z=0)+[arc_panel(.590, .010, .045, 238, 302, z-.0225, S, .002)]
        for i in range(6):
            if broken and i in (4, 5): continue
            a = math.radians(60*i); ps += move(rot([box(.040, .046, .060, (0, 0, 0), S, .003), bolt((.020, 0, .017), 'X', .006, "SteelRaw"), bolt((.020, 0, -.017), 'X', .006, "SteelRaw")], z=60*i), .604*math.cos(a), .604*math.sin(a), z)
    # ---- inside: perforated diffuser plate, aeration ring, lamp ring, probes
    hs_ = [circle(.011, (r*math.cos(2*math.pi*(i+.5*(k % 2))/n), r*math.sin(2*math.pi*(i+.5*(k % 2))/n)), 8) for k, (r, n) in enumerate(((.46, 36), (.40, 30), (.34, 26), (.28, 20)))for i in range(n)]
    ps += [poly(circle(.525, n=72), .006, 'Z', (0, 0, .728), S, 0, holes=hs_, slice=9), cyl(.50, .004, (0, 0, .706), 'Z', "PlasticBlack", 0, 48)]
    ps += [sweep([(.43*math.cos(a), .43*math.sin(a), .775) for a in np.linspace(-1.2, 2*math.pi-1.5, 49)], .009, S, 10)]+[box(.014, .010, .045, (.43*math.cos(a), .43*math.sin(a), .752), S, .001) for a in np.linspace(0, 5, 6)]
    ps += [lathe([(0, 2.100), (.535, 2.100), (.535, 2.112), (0, 2.112)], mat="PaintWhite", bv=.002, n=64), lathe([(.40, 2.084), (.475, 2.084), (.485, 2.100), (.39, 2.100), (.40, 2.084)], mat="Lens" if broken else "EmisWhite", bv=.002, n=64), lathe([(.383, 2.070), (.393, 2.070), (.393, 2.100), (.383, 2.100), (.383, 2.070)], mat=S, bv=.001, n=56)]
    for x, y, L in ((.23, .10, .74), (.255, .02, .55), (-.24, .14, .90)):
        ps += [cyl(.0075, L, (x, y, 2.10), '-Z', S, .001, 12, slice=9), cyl(.019, .03, (x, y, 2.10), '-Z', S, .002, 20), cyl(.012, .075, (x, y, 2.10-L), '-Z', "PlasticBlack", .003, 16), cyl(.013, .010, (x, y, 2.10-L-.02), '-Z', "PaintAccent", .001, 16)]
    # ---- cap: flange, enamel shroud with vents, dished head, manway, sample manifold, lamp head
    ps += tank_flange(2.220, -1)
    ps += [lathe([(0, 2.220), (.612, 2.220), (.612, 2.236), (.590, 2.246), (.590, 2.385), (.565, 2.415), (.45, 2.425), (0, 2.425)], mat="PaintWhite", bv=.004, n=72, seg=3), lathe([(0, 2.425), (.40, 2.425), (.40, 2.440), (.32, 2.475), (.18, 2.497), (0, 2.502)], mat=S, bv=.002, n=64)]
    for i in range(12):
        if i in (8, 9, 10): continue
        a = 30*i+15; ps += rot([poly(rr(.17, .080, .012), .006, 'Y', (0, -.5945, 2.316), S, .002, holes=[rr(.145, .055, .006)])]+[box(.143, .004, .005, (0, -.5925, 2.297+.0095*j), "PlasticBlack" if j % 2 else S, 0) for j in range(5)], z=a+90) if i % 2 == 0 else rot([box(.022, .030, .150, (0, -.600, 2.315), S, .004), bolt((0, -.615, 2.36), '-Y', .007, "SteelRaw"), bolt((0, -.615, 2.27), '-Y', .007, "SteelRaw")], z=a+90)
    ps += ring([box(.012, .032, .028, (.400, 0, 2.432), S, .002), bolt((.418, 0, 2.425), 'Z', .006, "SteelRaw")], 12, start=8)
    m = [lathe([(.10, 0), (.128, 0), (.128, .045), (.150, .045), (.150, .058), (.10, .058), (.10, 0)], mat=S, bv=.002, n=48), lathe([(0, .060), (.150, .060), (.150, .073), (.12, .082), (0, .090)], mat=S, bv=.002, n=48), sweep(fillet([(-.055, 0, .083), (-.055, 0, .118), (.055, 0, .118), (.055, 0, .083)], .015, 5), .007, S, 10), box(.05, .035, .028, (-.165, 0, .055), S, .003)]
    m += ring([box(.034, .022, .012, (.158, 0, .075), S, .002), cyl(.005, .055, (.162, 0, .035), 'Z', "SteelRaw", .0006, 10), cyl(.013, .012, (.162, 0, .084), 'Z', "SteelRaw", .002, 6)], 5, start=36); ps += move(m, .0, .02, 2.485)
    # manifold: half ring header with four drops, each with a valve
    H = 2.610; Rm = .335; ps.append(sweep([(Rm*math.cos(a), Rm*math.sin(a), H) for a in np.linspace(math.radians(-22), math.radians(202), 41)], .020, S, 18))
    for i, a in enumerate((5, 60, 120, 175)):
        x, y = Rm*math.cos(math.radians(a)), Rm*math.sin(math.radians(a)); o = (math.cos(math.radians(a)), math.sin(math.radians(a)), .15)
        ps += [cyl(.013, .20, (x, y, H-.18), 'Z', S, .001, 16, slice=9), cyl(.024, .010, (x, y, 2.432), 'Z', S, .002, 20)]+(dvalve((x, y, 2.532), (0, 0, 1), o, .0135, ("PaintAccent", "PaintBlue", "PaintAccent", "PaintRed")[i]))+triclamp(.013, (x, y, 2.478), roll=40*i)
    for a, d_ in ((-22, -1), (202, 1)):
        x, y = Rm*math.cos(math.radians(a)), Rm*math.sin(math.radians(a)); t = Vector((math.sin(math.radians(a)), -math.cos(math.radians(a)), 0))*(1 if a < 0 else -1); ps += triclamp(.020, (x, y, H), t, 20)+aim([cyl(.027, .008, (0, 0, .004), mat=S, bv=.002, n=24)], (x, y, H), t)
    # front lamp head aimed down through a sight port, conduit drop
    l = [lathe([(0, 0), (.060, 0), (.060, .014), (.052, .018), (.052, .085), (.045, .098), (0, .102)], mat="PaintDark", bv=.003, n=36), lathe([(.050, -.012), (.072, -.012), (.072, 0), (.050, 0), (.050, -.012)], mat=S, bv=.002, n=36)]+ring([box(.006, .012, .060, (.055, 0, .050), "PaintDark", .001)], 14)+ring([bolt((.064, 0, 0), 'Z', .004, "SteelRaw")], 6)
    ps += aim(l, (0, -.285, 2.488), (0, -.24, 1)); ps += gland((0, -.300, 2.590), (0, -.24, 1), .008)+[wire([(0, -.305, 2.605), (.02, -.31, 2.65), (.12, -.29, 2.665), (.22, -.22, 2.64), (.235, -.15, 2.56), (.235, -.13, 2.46)], .0065)]+gland((.235, -.13, 2.455), (0, 0, 1), .008)
    for a in (-55, 65, 185): ps += rot([poly([(-.035, 0), (.035, 0), (.035, .035), (.018, .075), (-.018, .075), (-.035, .035)], .014, 'Y', (0, -.007, 0), "PaintAccent", .004, 3, holes=[circle(.014, (0, .050), 14)[::-1]]).rot(z=90).move(.505, 0, 2.418)], z=a)
    return ps
def specimen(kind="calm"):
    """Mineral growth on the sample core: reef-like in the intact tank, burst through the front in the broken one."""
    b = [((0, 0, .735), (.05, .02, 1), .62, .105), ((.05, .03, 1.15), (.12, -.05, 1), .42, .070), ((-.10, .05, .735), (-.35, .2, 1), .34, .060), ((.13, -.06, .735), (.4, -.3, 1), .30, .055), ((.02, -.13, .74), (.05, -.6, 1), .24, .045), ((-.05, .15, .74), (-.1, .5, 1), .30, .050), ((-.18, -.08, .74), (-.6, -.3, .8), .20, .042), ((.20, .10, .74), (.6, .3, .7), .20, .042)]
    if kind == "calm": return [growth(b, 26000, .0085, .013)]
    if kind == "hold":                                                                        # T-05: a low dormant cushion round the core
        b = [((0, 0, .735), (-.06, .05, 1), .40, .090), ((-.13, .05, .735), (-.45, .15, 1), .22, .060), ((.12, .09, .735), (.4, .35, 1), .26, .055), ((.05, -.14, .735), (.2, -.6, 1), .20, .055), ((-.08, -.12, .735), (-.3, -.5, 1), .17, .050), ((.0, .17, .735), (0, .6, 1), .20, .050)]; return [growth(b, 20000, .0085, .015)]
    if kind == "active":                                                                      # T-06: climbed to the lamp ring, two arms lie against the glass towards the front
        b = [((0, 0, .735), (.03, -.02, 1), .80, .125), ((.03, .02, 1.30), (-.15, .10, 1), .46, .085), ((.06, -.06, 1.05), (.55, -.75, .55), .46, .070), ((.33, -.36, 1.27), (-.05, -.10, 1), .34, .050), ((-.08, -.05, .95), (-.70, -.62, .45), .50, .068), ((-.36, -.33, 1.14), (.05, -.05, 1), .40, .046), ((-.10, .08, .735), (-.5, .4, 1), .44, .075), ((.14, .09, .735), (.6, .5, .9), .42, .070), ((.10, -.16, .735), (.3, -.9, .35), .34, .066), ((-.17, -.12, .735), (-.8, -.5, .4), .34, .060), ((.02, .05, 1.62), (.35, .2, .8), .28, .048), ((-.02, .04, 1.60), (-.5, .1, .7), .30, .045)]; return [growth(b, 34000, .0090, .014)]
    b = [((0, 0, .735), (.0, -.12, 1), .60, .13), ((.0, -.10, 1.0), (.15, -.9, .45), .42, .095), ((-.10, .05, .735), (-.3, .1, 1), .42, .085), ((.13, -.06, .735), (.5, -.5, .9), .40, .075), ((.05, -.30, .80), (.1, -1, .25), .34, .070), ((-.16, -.28, .78), (-.3, -1, .1), .30, .060), ((.10, -.50, .80), (.05, -.7, -.8), .30, .055), ((-.10, -.54, .78), (-.1, -.4, -1), .34, .045), ((.21, -.46, .77), (.5, -.6, -.5), .24, .042), ((-.05, .15, .74), (-.1, .5, 1), .34, .06)]
    return [growth(b, 36000, .0095, .015)]
def pin_core():
    """Core clamp the growth started on: steel stake with a cracked ice core."""
    return [cyl(.030, .012, (0, 0, .734), 'Z', "Stainless", .002, 24), cyl(.052, .30, (.055, .02, 1.40), 'Z', "Lens", .004, 28).rot(x=2, y=5, about=(0, 0, 1.4)), tube(.060, .050, .022, (.062, .02, 1.45), mat="SteelRaw", n=28).rot(y=5, about=(0, 0, 1.4)), tube(.060, .050, .022, (.075, .02, 1.64), mat="SteelRaw", n=28).rot(y=5, about=(0, 0, 1.4)),
            cyl(.008, .50, (-.012, .035, 1.62), 'Z', "SteelRaw", .001, 12, slice=9), box(.07, .02, .02, (.02, .03, 1.655), "SteelRaw", .003)]
TANK_COL = [((0, 0, 1.24), (1.24, .62, 2.48)), ((0, 0, 1.24), (.62, 1.24, 2.48)), ((0, 0, 1.24), (1.0, 1.0, 2.48)), ((0, -.62, .42), (.42, .18, .44))]
def tank():
    o = ex("SM_Lab_Tank", tank_body()+specimen()+pin_core(), col=TANK_COL)
    g = ex("SM_Lab_TankGlass", [tube(TGR, TGR-.016, TG1-TG0, (0, 0, TG0), mat="Glass", bv=.001, n=96)], ao=False, nanite=False); return o, g
def tank_var(no):
    return ex("SM_Lab_Tank"+no, tank_body(False, no)+specimen("hold" if no == "T05" else "active")+pin_core(), col=TANK_COL)
def pv_tankv(no):
    def f():
        o = [REG["SM_Lab_Tank"+no]]; show("tank_"+no.lower(), (-1.3, -3.6, 1.65), (-.15, 0, 1.33), o, 52, res=(1000, 1100)); show("tank_"+no.lower()+"_desk", (.05, -1.45, 1.05), (0, -.6, .50), o, 50)
    return f
def jag(z0, sgn, hi, lo, a0=0, span=360, front=None):
    """Broken rim of the glass cylinder: curved strip with a jagged free edge. front = (centre deg, half width) where only stubs remain."""
    P = []; a = a0
    while a < a0+span:
        pk = R(*hi) if R(0, 1) < .45 else R(*lo); d = abs((a-front[0]+180) % 360-180) if front else 999
        if front and d < front[1]: pk = R(.012, .05)
        elif front and d < front[1]*1.6: pk *= .55
        P.append((a, pk)); a += R(5, 15)
    P.append((a0+span, P[0][1] if span == 360 else .02)); n = int(span/3); A = [p[0] for p in P]; hh = [p[1] for p in P]; an = sorted(set([a0+span*i/n for i in range(n+1)]+A)); an = [x for i, x in enumerate(an) if i == 0 or x-an[i-1] > .4]
    bm = bmesh.new(); ri, ro = TGR-.016, TGR; C = []
    for x in an:
        h = float(np.interp(x, A, hh)); c, s = math.cos(math.radians(x)), math.sin(math.radians(x)); C.append([bm.verts.new((r*c, r*s, z)) for r, z in ((ro, z0), (ro, z0+sgn*h), (ri, z0+sgn*(h-.010)), (ri, z0))])
    for p, q in zip(C, C[1:]):
        for i in range(4): bm.faces.new((p[i], q[i], q[(i+1) % 4], p[(i+1) % 4]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6); return raw_part(_mesh(bm), "Glass", 40)
def shard(w, t=.014):
    k = random_i(3, 5); a = sorted(R(0, 2*math.pi) for _ in range(k)); q = [(w*R(.6, 1)*math.cos(x), w*R(.35, .8)*math.sin(x)) for x in a]
    ar = sum(q[i][0]*q[i-1][1]-q[i-1][0]*q[i][1] for i in range(k))
    if abs(ar) < w*w*.25: return shard(w, t)
    return poly(q, t, 'Z', mat="Glass", bv=.0006, seg=1, slice=9)
def tank_broken():
    ps = tank_body(True)+specimen("burst")
    ps += [jag(TG0, 1, (.22, .52), (.05, .16), front=(-88, 34)), jag(TG1, -1, (.10, .34), (.02, .07), front=(-70, 60))]
    for i in range(46):                                                                                   # glass thrown outward from the burst (front)
        a = math.radians(-90+R(-75, 75)); r = .70+.62*R(0, 1)**1.5; w = R(.018, .075)*(1.25-.5*(r-.7)); ps.append(shard(w).rot(x=R(-5, 5), y=R(-5, 5), z=R(0, 360)).move(r*math.cos(a), r*math.sin(a), .002))
    ps += [shard(R(.03, .07)).rot(x=R(-25, 25), y=R(-20, 20), z=R(0, 360)).move(.60*math.cos(a), .60*math.sin(a), .748) for a in (-2.2, -1.9, -.8)]
    ps += [arc_panel(.590, .010, .045, 0, 74, 0, "Stainless", .002).rot(x=90).move(-.25, -.98, .012).rot(z=-20, about=(0, -.98, 0))][:0]
    ps += [growth([((-.10, -.80, .0), (-.2, -.3, .25), .16, .030), ((.10, -.90, .0), (.4, -.4, .02), .14, .030), ((-.20, -.72, .0), (-.6, .1, .05), .14, .032), ((.22, -.72, 0), (.4, .2, .06), .12, .030)], 9000, .006, .008)]
    return ex("SM_Lab_TankBroken", ps, col=TANK_COL, nanite=False)
def pv_tank():
    o = [REG["SM_Lab_Tank"], REG["SM_Lab_TankGlass"]]; f = scale_figure(-1.25, -.1)
    show("tank", (-1.3, -3.6, 1.65), (-.15, 0, 1.33), o+[f], 52, res=(1000, 1100))
    show("tank_base", (.75, -1.55, 1.05), (.08, -.2, .50), o, 58); show("tank_cap", (-.9, -1.35, 2.9), (0, 0, 2.38), o, 55); show("tank_mid", (.25, -1.45, 1.55), (0, 0, 1.30), o, 60)
def pv_tankb():
    o = [REG["SM_Lab_TankBroken"]]; show("tankbroken", (-1.2, -3.4, 1.65), (0, -.1, 1.2), o, 55, res=(1000, 1100)); show("tankbroken_close", (.7, -1.6, 1.5), (0, -.2, .85), o, 60)

# =============================================================== architecture
W = 2.5; HW = W/2; H_ = 3.7
def seams(xs, z0, z1, y, mat="PlasticGrey"):
    """Recessed sealant behind panel joints."""
    return [box(.016, .004, z1-z0, (x, y, (z0+z1)/2), mat, 0) for x in xs]
def cove(w=W, x=0, back=.03, s=1):
    """Epoxy floor cove with stainless capping bead."""
    a = [(-.030-.055*(1-math.sin(t)), .003+.075*(1-math.cos(t))) for t in np.linspace(0, math.pi/2, 9)]
    pr = [(back, 0), (-.105, 0), (-.105, .0015)]+a+[(-.030, .128), (back, .128)]
    return [poly(pr, w, 'X', (x-w/2, 0, 0), "Epoxy", .0012, 1), poly([(back, .126), (-.0345, .126), (-.0365, .130), (-.0345, .136), (-.028, .142), (back, .142)], w, 'X', (x-w/2, 0, 0), "Stainless", .0008, 1)]
def bumper(w=W, x=0):
    """Stainless crash rail capping the wainscot, on a dark shadow bed."""
    return [poly([(.02, 1.002), (-.050, 1.002), (-.068, 1.010), (-.076, 1.022), (-.076, 1.040), (-.068, 1.052), (-.050, 1.060), (.0, 1.060), (.02, 1.056)], w, 'X', (x-w/2, 0, 0), "Stainless", .0015, 2, smooth=20), box(w, .03, .014, (x, .0, .995), "PlasticBlack", 0)]
def epanel(x0, x1, z0, z1, y=0, t=.026, holes=(), mat="PaintWhite", g=.004, r=.012):
    """Folded enamel panel between joints (g = half joint)."""
    w, h = x1-x0-2*g, z1-z0-2*g; c = ((x0+x1)/2, (z0+z1)/2)
    return poly(rr(w, h, r, c, 3), t, 'Y', (0, y, 0), mat, .0035, 3, holes=holes)
def services(w=W, x=0):
    """Recessed slot at z 2.62-2.80 with the lab utility lines (sample, coolant, vacuum) on saddles."""
    ps = [box(w, .010, .24, (x, .135, 2.71), "PaintDark", .001), poly([(-.002, 2.604), (.135, 2.604), (.135, 2.612), (.006, 2.612), (.006, 2.626), (-.002, 2.626)], w, 'X', (x-w/2, 0, 0), "Stainless", .001), poly([(-.002, 2.794), (.006, 2.794), (.006, 2.806), (.135, 2.806), (.135, 2.814), (-.002, 2.814)], w, 'X', (x-w/2, 0, 0), "Stainless", .001)]
    L = [(2.648, .016, "Stainless"), (2.692, .020, "PaintBlue"), (2.735, .012, "Stainless"), (2.768, .010, "Copper")]
    for z, r, m in L: ps.append(cyl(r, w, (x-w/2, .080, z), 'X', m, .0008, 18, slice=.6))
    n = max(2, int(round(w/.85)))
    for i in range(n):
        X = x-w/2+w*(i+.5)/n; ps += [box(.030, .008, .150, (X, .118, 2.706), "SteelGalv", .001), box(.034, .022, .152, (X, .106, 2.706), "SteelGalv", .002)]
        for z, r, m in L: ps += [tube(r+.004, r*.97, .020, (X-.010, .080, z), 'X', "SteelRaw", .001, 18), box(.016, .010, .008, (X, .080-r-.003, z), "SteelRaw", .001)]
    return ps
def cowl(w=W, x=0, split=(0,)):
    """Canted enamel cowl turning the wall into the ceiling."""
    ps = []; xs = [x-w/2]+[x+q for q in split]+[x+w/2]
    pr = [(.06, 2.814), (-.004, 2.814), (-.016, 2.826), (-.222, 3.50), (-.240, 3.585), (-.246, 3.712), (.06, 3.712)]
    for a, b in zip(xs, xs[1:]): ps.append(poly(pr, b-a-.008, 'X', (a+.004, 0, 0), "PlasticGrey", .0035, 3, smooth=28))
    pi = [(.05, 2.83), (-.002, 2.83), (-.214, 3.50), (-.232, 3.585), (-.238, 3.705), (.05, 3.705)]; ps.append(poly(pi, w, 'X', (x-w/2, 0, 0), "PlasticGrey", 0))
    return ps
def ribs():
    """Half portal ribs on both module edges (a pair makes one 0.16 m rib), stainless shoe, bolted knee splice."""
    pr = [(.02, .0), (-.088, .0), (-.088, 2.70), (-.100, 2.80), (-.292, 3.44), (-.312, 3.56), (-.318, 3.712), (.02, 3.712)]; ps = []; b = .080
    for s in (-1, 1):
        x0 = -HW if s < 0 else HW-b; ps.append(poly(pr, b, 'X', (x0, 0, 0), "PaintGrey", .005, 3, smooth=24))
        ps.append(poly([(.02, .0), (-.112, .0), (-.112, .16), (-.0935, .20), (-.0935, .235), (.02, .235)], b+.010, 'X', (x0-(.010 if s > 0 else 0), 0, 0), "Stainless", .003, 2))
        xm = s*(HW-.036); ps += [bolt((xm, -.0935-.0185*(z < .15), z), '-Y', .0085, "SteelRaw") for z in (.055, .115)]
        ps += [box(.054, .008, .30, (xm, -.092, 2.45), "Stainless", .002), box(.030, .006, .60, (xm, -.0885, 1.55), "PaintDark", .002)]+[bolt((xm, -.096, z), '-Y', .008, "SteelRaw") for z in (2.34, 2.45, 2.56)]
        d = Vector((0, -.192, .64)).normalized(); n_ = Vector((0, -d.z, d.y)); q = Vector((0, -.196, 3.12)); r_ = [box(.054, .008, .30, (0, -.002, 0), "Stainless", .002)]+[bolt((0, -.006, z), '-Y', .008, "SteelRaw") for z in (-.11, 0, .11)]
        ps += move(rot(r_, x=math.degrees(math.atan2(.192, .64))), xm, -.196-.0015, 3.12)
    return ps
def carcass(w=W, x=0, z1=H_, y=.16, t=.05): return [box(w, t, z1, (x, y+t/2, z1/2), "PlasticBlack", 0, slice=9)]
def return_grille(x, z, w=.92, h=.66, y=-.030):
    """Low-level return air grille: perforated-look blade pack in a hinged stainless frame with two latches."""
    ps = [poly(rr(w, h, .012), .016, 'Y', (0, -.016, 0), "Stainless", .003, 3, holes=[rr(w-.10, h-.13, .008, (0, -.012))]), poly(rr(w-.085, h-.115, .010, (0, -.012)), .010, 'Y', (0, -.010, 0), "PlasticBlack", 0, holes=[rr(w-.102, h-.132, .008, (0, -.012))]), box(w-.09, .004, h-.12, (0, .055, -.012), "PlasticBlack", 0)]
    n = 26
    for i in range(n): ps.append(poly([(0, -.006), (.020, .006), (.020, .0085), (0, -.0035)], w-.096, 'X', (-(w-.096)/2, -.006, -.012-(h-.14)/2+(h-.14)*(i+.5)/n), "Stainless", 0))
    for a in (-1/6, 1/6): ps.append(box(.010, .014, h-.128, (a*w, -.004, -.012), "Stainless", .001))
    ps += [qlatch((s*(w/2-.10), -.016, h/2-.026)) for s in (-1, 1)]+[hinge((s*w*.30, -.016, -h/2+.0), .06).copy() if False else None for s in ()]+[*tstrip(.105, .021, (0, -.016, h/2-.026), "RETURN R-1")]
    for s in (-1, 1): ps += [cyl(.006, .11, (s*w*.28-.055, -.019, -h/2+.006), 'X', "Stainless", .001, 12), bolt((s*(w/2-.022), -.016, -h/2+.05), '-Y', .005, "SteelRaw"), bolt((s*(w/2-.022), -.016, h/2-.07), '-Y', .005, "SteelRaw")]
    return move(ps, x, y, z)
def wall_base(split_low=(0,), split_mid=(0,), low_holes={}, mid_holes={}, skip_low=(), skip_mid=(), cowl_split=(0,)):
    """Everything common to the wall family. Hole / skip dictionaries are keyed by panel index."""
    ps = carcass()+cove()+bumper()+services()+cowl(split=cowl_split)+ribs(); X = [-HW]+list(split_low)+[HW]
    for i, (a, b) in enumerate(zip(X, X[1:])):
        if i not in skip_low: ps.append(epanel(a, b, .142, .988, -.030, .030, low_holes.get(i, ()), mat="Epoxy"))
    X = [-HW]+list(split_mid)+[HW]
    for i, (a, b) in enumerate(zip(X, X[1:])):
        if i not in skip_mid: ps.append(epanel(a, b, 1.060, 2.604, 0, .026, mid_holes.get(i, ())))
    return ps
WALL_COL = [((0, .06, 1.85), (W, .30, 3.7)), ((0, -.12, 3.45), (W, .24, .5))]
def wall_a():
    gx = .625; gw, gh = .92, .66; gz = .545
    ps = wall_base(low_holes={1: [rr(gw-.06, gh-.06, .01, (gx, gz))]})
    ps += [box(W, .004, .846, (0, .006, .565), "PlasticGrey", 0).move(-0.0, 0, 0)][:0]+[box(HW, .004, .85, (-HW/2, .004, .565), "PlasticGrey", 0), box(W, .004, 1.55, (0, .022, 1.83), "PlasticGrey", 0)]+seams((.008, HW-.008), .142, .988, -.006)
    ps += [box(.05, .10, .85, (x, .07, .56), "PaintDark", .002) for x in (.10, 1.16)]+return_grille(gx, gz, gw, gh)
    # room-pressure station: two gauges and a sample tap on a flush stainless plate, line drops from the slot
    p = [poly(rr(.36, .46, .016), .010, 'Y', (0, -.010, 0), "Stainless", .003, 3)]+[bolt((a, -.010, b), '-Y', .005, "SteelRaw") for a in (-.155, .155) for b in (-.205, .205)]
    p += gauge(.052, (-.075, -.010, .105), .46, stem=False)+gauge(.052, (.075, -.010, .105), .30, stem=False)+tstrip(.112, .020, (-.075, -.010, .030), "ROOM Pa")+tstrip(.112, .020, (.075, -.010, .030), "HALL Pa")
    p += [cyl(.013, .014, (x, -.010, -.055), '-Y', "SteelRaw", .001, 6) for x in (-.09, -.03)]+[lamp((.05, -.010, -.055), "EmisGreen"), lamp((.085, -.010, -.055), "Lens")]+[plabel("X_DP", .175, (0, -.010, -.148))]
    ps += move(p, -.62, 0, 1.62)
    for x in (-.66, -.60): ps += [cyl(.0065, .60, (x, -.014, 1.85), 'Z', "Stainless", .0005, 12), sweep(fillet([(x, -.014, 2.44), (x, -.014, 2.59), (x, .055, 2.59+.045)], .02, 5), .0065, "Stainless", 12)]+[box(.022, .020, .012, (x, -.010, z), "SteelRaw", .001) for z in (2.02, 2.36)]
    # double socket and data point above the rail
    d = [poly(rr(.16, .09, .010), .014, 'Y', (0, -.014, 0), "PlasticGrey", .003, 3)]
    for x in (-.038, .038): d += [cyl(.024, .0012, (x, -.0142, 0), '-Y', "PlasticBlack", 0, 24)]+[cyl(.0035, .0012, (x+a, -.0152, 0), '-Y', "Brass", 0, 8) for a in (-.009, .009)]
    ps += dup(d, .42, 0, 1.20)+dup(d, .62, 0, 1.20)
    # inspection hatch to the plenum behind the right panel, flush cap screws at the panel corners
    k_ = [poly(rr(.46, .56, .022), .007, 'Y', (0, -.007, 0), "Stainless", .002, holes=[rr(.424, .524, .014)]), poly(rr(.416, .516, .012), .010, 'Y', (0, -.004, 0), "PaintWhite", .0025, 3)]+[qlatch((a_*.180, -.004, b_*.225), .012, 45*(a_ > 0)) for a_ in (-1, 1) for b_ in (-1, 1)]+[plabel("D8", .125, (0, -.004, .195)), poly(slot(.11, .024, (0, -.20)), .004, 'Y', (0, -.0048, 0), "PlasticBlack", .001)]
    ps += move(k_, .76, 0, 2.02)
    for x0_, x1_ in ((-HW, 0), (0, HW)):
        for z_ in (1.12, 1.83, 2.545): ps += [cyl(.0075, .0025, (x, -.0002, z_), '-Y', "SteelRaw", .0007, 16) for x in ((x0_+.05 if x0_ > -1 else x0_+.13), (x1_-.05 if x1_ < 1 else x1_-.13))]
    # supply slot diffuser in the right-hand cowl panel
    v = [poly(rr(.80, .15, .012), .008, 'Y', (0, -.008, 0), "Stainless", .002, holes=[rr(.76, .11, .008)]), box(.77, .003, .12, (0, -.001, 0), "PlasticBlack", 0)]+[box(.755, .010, .003, (0, -.004, -.045+.0225*i), "Stainless", .0005).rot(x=0) for i in range(5)]
    ps += move(rot(v, x=math.degrees(math.atan2(.206, .674))), .625, -.119, 3.163)
    return ex("SM_Lab_WallA", ps, col=WALL_COL)
def wall_b():
    # left: glazed-look reagent niche with shelves over drawers; right: pass-through chamber
    nx0, nx1, nz0, nz1 = -1.08, .18, 1.16, 2.50; px, pz, pw_, ph = .72, 1.62, .62, .66; D = .30
    ps = cove()+bumper()+services()+cowl(split=(0,))+ribs()
    ps += [box(nx0+HW, .05, H_, ((nx0-HW)/2, .185, H_/2), "PaintDark", 0), box(px-pw_/2-nx1-.02, .05, H_, ((px-pw_/2+nx1)/2-.01+.01, .185, H_/2), "PaintDark", 0), box(HW-px-pw_/2, .05, H_, ((HW+px+pw_/2)/2, .185, H_/2), "PaintDark", 0), box(W, .05, 1.13, (0, .185, .565), "PaintDark", 0), box(W, .05, H_-2.52, (0, .185, (H_+2.52)/2), "PaintDark", 0), box(W, .03, H_, (0, .485, H_/2), "PaintDark", 0)]
    ps += [epanel(-HW, .335, 1.060, 2.604, 0, .026, [rr(nx1-nx0, nz1-nz0, .02, ((nx0+nx1)/2, (nz0+nz1)/2))]), epanel(.335, HW, 1.060, 2.604, 0, .026, [rr(pw_, ph, .05, (px, pz))]), box(W, .004, .05, (0, .02, 1.085), "PlasticGrey", 0), box(.016, .004, 1.54, (.335, .022, 1.83), "PlasticGrey", 0), box(W, .004, .05, (0, .02, 2.58), "PlasticGrey", 0)]
    # ---- niche: stainless liner, two shelves with lips, contents
    cx = (nx0+nx1)/2; nw = nx1-nx0; nh = nz1-nz0; ring_ = rr(nw+.004, nh+.004, .02, (cx, (nz0+nz1)/2))
    ps += [poly(rr(nw+.03, nh+.03, .03, (cx, (nz0+nz1)/2)), D, 'Y', (0, .004, 0), "Stainless", 0, holes=[ring_], smooth=40), box(nw+.02, .004, nh+.02, (cx, .004+D, (nz0+nz1)/2), "PaintWhite", 0), poly(rr(nw+.07, nh+.07, .045, (cx, (nz0+nz1)/2)), .008, 'Y', (0, -.008, 0), "Stainless", .0025, holes=[rr(nw-.004, nh-.004, .018, (cx, (nz0+nz1)/2))])]
    sh = [nz0+.004, nz0+.45, nz0+.88]
    for z in sh[1:]: ps += [box(nw-.004, D-.03, .012, (cx, .175, z-.006), "Stainless", .002), box(nw-.004, .003, .030, (cx, .040, z+.006), "Stainless", .001)]+[box(.012, .20, .030, (x, .18, z-.027), "Stainless", .001) for x in (nx0+.04, cx, nx1-.04)]
    ps += [box(.014, D-.04, nh, (cx+.21, .170, (nz0+nz1)/2), "Stainless", .001), box(nw-.10, .030, .014, (cx, .075, nz1-.012), "PlasticGrey", .002), box(nw-.16, .018, .006, (cx, .075, nz1-.021), "EmisWhite", .001)]
    x = nx0+.07; K = [("lab", "PlasticGrey", "PaintBlue"), ("lab", "PlasticBlack", "PaintRed"), ("jar", "PaintWhite", "PaintRed"), ("jar", "PaintWhite", "PlasticBlack"), ("lab", "PlasticGrey", "PlasticBlack")]
    for lv, (r0, r1, h0, h1) in enumerate(((.050, .062, .20, .27), (.036, .046, .13, .19), (.036, .055, .12, .20))):
        x = nx0+.075; k = random_i(0, 5) % 5
        while x < nx1-.07:
            r = R(r0, r1)
            if abs(x-(cx+.21)) < r+.012: x += .03; continue
            if lv == 2 and x > cx+.20: break
            if R(0, 1) < (.16 if lv != 1 else .30): x += r*1.6; continue
            if R(0, 1) < .35: k = random_i(0, 4)
            ps += bottle((x, .13+R(-.03, .03), sh[lv]), r, R(h0, h1), *K[k]); x += 2*r+R(.012, .035)
            if R(0, 1) < .5 and lv == 0: ps += bottle((x-2*r, .25, sh[lv]), r*.9, R(h0, h1), *K[(k+1) % 5])
    for xb, hb in ((nx1-.12, .13), (nx1-.13, .10)): ps += [box(.17, .20, hb, (xb, .16, sh[2]+hb/2+(.13 if hb < .12 else 0)), "PlasticGrey", .006, 3), box(.174, .204, .022, (xb, .16, sh[2]+hb-.010+(.13 if hb < .12 else 0)), "PaintBlue" if hb < .12 else "PlasticGrey", .003), plabel("X_GLOVES" if hb < .12 else "X_FILTER", .092, (xb, .060, sh[2]+hb*.42+(.13 if hb < .12 else 0)))]
    ps += bottle((nx1-.20, .10, sh[1]), .04, .16, *K[0])[:0]+[p_.rot(y=90, about=(-.60, .12, sh[1])).move(0, 0, .040) for p_ in bottle((-.60, .12, sh[1]), .036, .14, *K[1])][:0]
    # ---- drawers + doors in the wainscot
    X = [-HW, -.83, -.41, .335]
    for qi, (a, b, cells) in enumerate(((-HW, -.83, 4), (-.83, -.41, 4))):
        hh = (.988-.142)/cells
        for i in range(cells): z = .142+hh*i; ps += [epanel(a, b, z, z+hh, -.032, .024, mat="Stainless", g=.005, r=.008)]+move([box(.15, .022, .004, (0, -.011, .016), "SteelRaw", .001), box(.15, .004, .024, (0, -.020, .006), "SteelRaw", .001), plabel(("D1", "D2", "D9", "D4", "D3", "D5", "D8", "D10")[4*qi+i], .125, (0, 0, -.040))], (a+b)/2, -.032, z+hh-.045)
    xm = (-.41+.335)/2
    for a, b, s_ in ((-.41, xm, 1), (xm, .335, -1)): ps += [epanel(a, b, .142, .988, -.032, .024, mat="Stainless", g=.005, r=.008)]+dhandle(.16, ((b-.035) if s_ > 0 else (a+.035), -.032, .74))+[hinge(((a if s_ > 0 else b), -.032, z), .06) for z in (.28, .86)]
    ps += [box(W, .004, .85, (0, .0, .565), "PlasticBlack", 0)]+[epanel(.335, HW, .142, .988, -.030, .030, mat="Epoxy")]
    ps += move([poly(rr(.56, .30, .012), .008, 'Y', (0, -.008, 0), "Stainless", .002, holes=[rr(.50, .24, .008)]), box(.52, .003, .26, (0, -.001, 0), "PlasticBlack", 0)]+[box(.50, .010, .003, (0, -.004, -.108+.024*i), "Stainless", .0005) for i in range(10)], .79, -.030, .36)
    ps += sign("w_corrosive", .10, (-.62, -.0335, .30), False)[:0]
    # ---- pass-through: thick cast frame, chamber, vertically sliding sash half open, interlock box
    fr = [poly(rr(pw_+.17, ph+.17, .085), .034, 'Y', (0, -.034, 0), "Stainless", .006, 3, holes=[rr(pw_-.006, ph-.006, .045)]), poly(rr(pw_+.05, ph+.05, .065), .010, 'Y', (0, -.044, 0), "Rubber", .003, holes=[rr(pw_+.012, ph+.012, .052)])]
    fr += [bolt((a, -.034, b), '-Y', .0068, "SteelRaw") for a in np.linspace(-.27, .27, 5) for b in (-(ph/2+.058), ph/2+.058)]+[bolt((s*(pw_/2+.058), -.034, b), '-Y', .0068, "SteelRaw") for s in (-1, 1) for b in np.linspace(-.27, .27, 5)]
    fr += [poly(rr(pw_+.03, ph+.03, .06), .435, 'Y', (0, .002, 0), "Stainless", 0, holes=[rr(pw_, ph, .05)], smooth=40), box(pw_+.02, .010, ph+.02, (0, .440, 0), "Stainless", .001)]
    fr += [poly(rr(pw_-.10, ph-.10, .05), .010, 'Y', (0, .422, 0), "Stainless", .003, holes=[rr(pw_-.20, ph-.20, .035)]), box(pw_-.19, .004, ph-.19, (0, .432, 0), "PlasticBlack", 0)]+[bolt((a*(pw_/2-.075), .422, b*(ph/2-.075)), '-Y', .006, "SteelRaw") for a in (-1, 0, 1) for b in (-1, 1)]
    fr += [box(pw_-.03, .36, .006, (0, .22, -ph/2+.045), "Stainless", .001)]+[box(.010, .34, .010, (x, .22, -ph/2+.053), "Stainless", .001) for x in np.linspace(-.24, .24, 9)]+[box(.40, .05, .012, (0, .22, ph/2-.012), "PlasticGrey", .002), box(.36, .032, .004, (0, .22, ph/2-.020), "EmisWhite", .001)]
    sash = [poly(rr(pw_-.012, .36, .030), .014, 'Y', (0, -.007, 0), "Stainless", .003, holes=[rr(pw_-.13, .22, .03)]), poly(rr(pw_-.10, .25, .04), .006, 'Y', (0, -.011, 0), "Rubber", .001, holes=[rr(pw_-.14, .21, .03)]), box(pw_-.12, .004, .23, (0, .003, 0), "PlasticGrey", 0)]+dhandle(.22, (0, -.007, -.148), 'X', .035, .008)
    fr += move(sash, 0, .040, .155)+[box(.012, .030, ph-.10, (s*(pw_/2-.004), .040, 0), "Stainless", .001) for s in (-1, 1)]
    ps += move(fr, px, 0, pz)
    ps += [cyl(.030, .16, (px-.14, .22, pz-ph/2+.058), 'Z', "Lens", .003, 24), cyl(.034, .030, (px-.14, .22, pz-ph/2+.215), 'Z', "PaintAccent", .002, 24), cyl(.034, .018, (px-.14, .22, pz-ph/2+.053), 'Z', "PaintAccent", .002, 24)]+[box(.20, .13, .09, (px+.10, .24, pz-ph/2+.103), "PaintWhite", .010, 3).rot(z=12, about=(px+.1, .24, 0)), box(.202, .132, .006, (px+.10, .24, pz-ph/2+.122), "PlasticBlack", 0).rot(z=12, about=(px+.1, .24, 0))]
    il = [box(.085, .030, .24, (0, -.015, 0), "PlasticGrey", .005, 3), lamp((0, -.030, .080), "EmisRed", .012), lamp((0, -.030, .035), "Lens", .012), cyl(.015, .006, (0, -.030, -.030), '-Y', "SteelRaw", .001, 20), cyl(.012, .012, (0, -.030, -.030), '-Y', "PaintGreen", .002, 20), *tstrip(.066, .018, (0, -.030, -.082), "INTERLOCK")]
    ps += move(il, px+.0, 0, pz+.55)+[cyl(.008, .24, (px, -.012, pz+.66), 'Z', "SteelGalv", .001, 12)]+gland((px, -.012, pz+.665), (0, 0, 1), .007)
    return ex("SM_Lab_WallB", ps, col=[((0, .24, 1.85), (W, .5, 3.7)), ((0, -.03, .52), (W, .12, 1.04)), ((0, -.12, 3.45), (W, .24, .5))])
def wall_glass():
    """Free-standing observation partition, 0.16 deep, finished on both sides (y 0 .. .16)."""
    T = .16; ps = []; side = cove(back=T/2-.002)+[poly(pp, W, 'X', (-HW, 0, 0), "Stainless", .0015, 2, smooth=20) for pp in ([(T/2, 1.002), (-.030, 1.002), (-.044, 1.010), (-.050, 1.022), (-.050, 1.036), (-.044, 1.048), (-.030, 1.056), (T/2, 1.062)],)]
    side += [box(W, .02, .014, (0, -.012, .995), "PlasticBlack", 0), epanel(-HW, 0, .142, .988, -.030, .030, mat="Epoxy"), epanel(0, HW, .142, .988, -.030, .030, mat="Epoxy"), box(W, .004, .85, (0, .004, .565), "PlasticGrey", 0)]
    side += [epanel(-HW, 0, 2.80, 3.708, .0, .024, mat="PlasticGrey"), epanel(0, HW, 2.80, 3.708, .0, .024, [rr(.94, .24, .01, (.625, 3.25))], mat="PlasticGrey")]
    side += [poly(rr(1.0, .30, .014, (.625, 3.25)), .010, 'Y', (0, -.010, 0), "Stainless", .003, holes=[rr(.92, .22, .010, (.625, 3.25))])]+[poly([(0, -.008), (.030, .008), (.030, .0105), (0, -.0055)], .93, 'X', (.16, -.004, 3.155+.0212*i), "Stainless", 0) for i in range(10)]+[bolt((.625+a*.48, -.010, 3.25+b*.13), '-Y', .005, "SteelRaw") for a in (-1, 1) for b in (-1, 1)]+[
              box(W, .004, .90, (0, .020, 3.25), "PlasticGrey", 0)]
    side += [poly([(T/2, 2.590), (.004, 2.590), (-.036, 2.612), (-.036, 2.760), (-.004, 2.792), (T/2, 2.792)], W, 'X', (-HW, 0, 0), "Stainless", .003, 3)]+bolts([(x, -.036, 2.686) for x in (-1.1, -.55, .55, 1.1)], '-Y', .008, "SteelRaw")
    # glazing frame: jambs, centre mullion, sill bead, gaskets
    for x, w in ((-HW+.0225, .045), (0, .060), (HW-.0225, .045)): side += [box(w, .052, 1.53, (x, .026, 1.826), "Stainless", .003)]
    for xc in (-.6175, .6175):
        side += [poly(rr(1.170, 1.524, .012, (xc, 1.826)), .012, 'Y', (0, .040, 0), "Rubber", .001, holes=[rr(1.140, 1.494, .012, (xc, 1.826))]), poly(rr(1.176, 1.530, .012, (xc, 1.826)), .018, 'Y', (0, .022, 0), "Stainless", .002, holes=[rr(1.150, 1.504, .014, (xc, 1.826))])]
        side += [bolt((xc+a, .022, z), '-Y', .0045, "SteelRaw") for a in (-.581, .581) for z in np.linspace(1.16, 2.50, 5)][:0]
    ps += side+move(rot([p.copy() for p in flat(side)], z=180), 0, T, 0)
    ps += [box(W, .012, 1.0, (0, T/2, .5), "PaintDark", 0), box(W, .012, .9, (0, T/2, 3.25), "PlasticBlack", 0)]
    # blind cassette with a few lowered slats on the room side, cord; intercom grille on the sill side
    ps += [poly([(-.036, 2.590), (-.086, 2.590), (-.098, 2.606), (-.098, 2.668), (-.080, 2.686), (-.036, 2.686)], 1.16, 'X', (-1.20, 0, 0), "PlasticGrey", .004, 3)]+bolts([(-1.15, -.098, 2.637), (-.09, -.098, 2.637)], '-Y', .006, "SteelRaw")
    for i in range(9): ps.append(poly([(-.080, 0), (-.067, .004), (-.054, 0), (-.054, .0012), (-.067, .0052), (-.080, .0012)], 1.12, 'X', (-1.18, 0, 2.565-.026*i), "PaintWhite", 0).rot(y=.25*i if i > 5 else 0, about=(-.6, 0, 2.4)))
    ps += [box(1.12, .030, .012, (-.62, -.067, 2.318), "PlasticGrey", .002).rot(y=1.8, about=(-.6, 0, 2.4))]+[cyl(.0012, .30, (x, -.067, 2.30), 'Z', "Fabric", 0, 6) for x in (-1.08, -.62, -.16)]+[cyl(.0016, .95, (-1.165, -.090, 1.66), 'Z', "Fabric", 0, 6), lathe([(0, 0), (.007, .004), (.005, .035), (0, .038)], (-1.165, -.090, 1.625), mat="PlasticGrey", bv=.001, n=14)]
    ps += move([poly(rr(.20, .13, .012), .022, 'Y', (0, -.022, 0), "PlasticGrey", .004, 3), box(.03, .012, .03, (.065, -.022, -.025), "PlasticBlack", .003), lamp((.065, -.022, .030), "EmisGreen")]+[box(.09, .002, .004, (-.035, -.0215, -.040+.011*i), "PlasticBlack", 0) for i in range(8)], .90, -.030, .86)
    g = ex("SM_Lab_PartitionGlass", [box(1.160, .012, 1.514, (xc, T/2, 1.826), "Glass", .001, 1, slice=9) for xc in (-.6175, .6175)], ao=False, nanite=False)
    return ex("SM_Lab_WallGlass", ps, col=[((0, T/2, .53), (W, .24, 1.06)), ((0, T/2, 1.83), (W, .05, 1.53)), ((0, T/2, 3.15), (W, .22, 1.12))])
def column():
    """Structural column, 0.56 sq, enamel clad with epoxy plinth, stainless corner guards and a bolted head."""
    a = .27; ps = [poly(rect(.70, .70, ch=.07), .20, 'Z', (0, 0, 0), "Epoxy", .014, 3), poly(rect(.61, .61, ch=.07), .012, 'Z', (0, 0, .20), "Stainless", .003)]
    ps += [poly(rect(.48, .48, ch=.06), 2.85, 'Z', (0, 0, .2), "PaintDark", 0)]
    face = [epanel(-.195, .195, .215, 1.20, -a, .024, mat="Stainless", g=.003), epanel(-.195, .195, 1.20, 2.62, -a, .024, g=.003), box(.40, .004, 2.42, (0, -a+.022, 1.41), "PlasticGrey", 0)]
    for z in (.30, 1.10, 1.30, 2.52): face += [cyl(.007, .003, (x, -a, z), '-Y', "SteelRaw", .0008, 14) for x in (-.17, .17)]
    c = [poly([(-.205, -a), (-.196, -a), (-.196, -a+.010), (-.200, -a+.012), (-a+.012, -.200), (-a+.010, -.196), (-a, -.196), (-a, -.205)], 1.30, 'Z', (0, 0, .214), "Stainless", .0025, 2)]+[poly([(-.203, -a+.002), (-.198, -a+.012), (-a+.012, -.198), (-a+.002, -.203)], 1.10, 'Z', (0, 0, 1.516), "PaintWhite", .003, 3)]
    # head: collar, haunch gussets, cap plate bolted to the ceiling steel
    h = [poly([(-a-.012, 2.63), (-a-.10, 2.96), (-a-.10, 3.02), (-a+.03, 3.02), (-a+.03, 2.63)], .035, 'X', (x-.0175, 0, 0), "PaintAccent", .005, 3) for x in (-.13, .13)]+[bolt((x, -a-.045, 3.00), 'Z', .012, "SteelDark") for x in ()]
    for k in range(4): ps += rot([p.copy() for p in flat(face, c, h)], z=90*k)
    ps += [poly(rect(.60, .60, ch=.07), .05, 'Z', (0, 0, 2.615), "Stainless", .004, 3), poly(rect(.76, .76, ch=.08), .026, 'Z', (0, 0, 3.02), "PaintGrey", .005), poly(rect(.64, .64, ch=.08), .022, 'Z', (0, 0, 3.046), "PaintGrey", .004), poly(rect(.50, .50, ch=.06), H_-3.06+.01, 'Z', (0, 0, 3.06), "PaintGrey", .006, 3), poly(rect(.62, .62, ch=.07), .035, 'Z', (0, 0, H_-.045), "Stainless", .004)]
    for k in range(4): ps += rot([poly([(-.25, 3.068), (-.345, 3.068), (-.30, 3.20), (-.262, 3.62), (-.25, 3.62)], .016, 'X', (x-.008, 0, 0), "PaintGrey", .003) for x in (-.12, .12)], z=90*k)
    ps += [bolt((s*.33, t*.33 if abs(t) == 1 else 0, 3.02), '-Z', .014, "SteelDark") for s in (-1, 1) for t in (-1, 1)][:0]+[bolt((x, y, 3.046), 'Z', .013, "SteelDark") for a_ in (-.20, 0, .20) for q_ in (-.350, .350) for x, y in ((a_, q_), (q_, a_))]
    # front face service: isolator switch, sockets, e-stop; side: gas/vac risers that enter the plinth and the head
    f = [poly(rr(.30, .36, .014), .040, 'Y', (0, -.040, 0), "Stainless", .005, 3)]+[bolt((x, -.040, z), '-Y', .005, "SteelRaw") for x in (-.13, .13) for z in (-.16, .16)]+estop((-.075, -.040, .085), .022)+knob((.070, -.040, .085), .024, 45, "PaintRed")
    for x in (-.075, .070): f += [poly(rr(.082, .082, .008, (x, -.065)), .010, 'Y', (0, -.050, 0), "PlasticGrey", .003), cyl(.022, .0012, (x, -.0502, -.065), '-Y', "PlasticBlack", 0, 22)]+[cyl(.003, .0012, (x+q, -.0512, -.065), '-Y', "Brass", 0, 8) for q in (-.008, .008)]
    f += tstrip(.130, .022, (0, -.040, .013), "STOP   ISOLATE"); ps += move(f, 0, -a, 1.38)+[cyl(.012, 1.06, (0, -a-.018, 1.56), 'Z', "SteelGalv", .001, 14)]+gland((0, -a-.018, 1.555), (0, 0, 1), .009)+[box(.05, .012, .018, (0, -a-.008, z), "SteelRaw", .001) for z in (1.80, 2.30)]
    r = []
    for i, (m, q) in enumerate((("Stainless", .016), ("Copper", .012), ("PaintBlue", .016), ("Stainless", .010))):
        x = -.135+.088*i; r += [cyl(q, 2.46, (x, -a-.045, .195), 'Z', m, .001, 16, slice=.8), cyl(q+.010, .012, (x, -a-.045, .20), 'Z', "SteelRaw", .002, 18), cyl(q+.010, .012, (x, -a-.045, 2.622), 'Z', "SteelRaw", .002, 18)]
        for z in (.75, 1.55, 2.30): r.append(tube(q+.004, q*.97, .022, (x, -a-.045, z), 'Z', "SteelRaw", .001, 16))
    for z in (.75, 1.55, 2.30): r += [box(.36, .024, .028, (0, -a-.014, z+.011), "SteelGalv", .002)]
    r += dvalve((-.135, -a-.045, 1.18), (0, 0, 1), (0, -1, 0), .017, "PaintAccent")+bvalve((.041, -a-.045, 1.22), (0, 0, 1), (0, -1, 0), .013, True, "PaintBlue")
    ps += [box(.36, .07, .05, (0, -a-.035, 2.645), "Stainless", .004)][:0]+rot(r, z=90)
    return ex("SM_Lab_Column", ps, col=[((0, 0, .10), (.70, .70, .20)), ((0, 0, 1.85), (.66, .66, 3.7))])
# ---------------------------------------------------------------- floor and ceiling
def floor_slab(holes=()):
    ps = [poly(rect(W, W), .10, 'Z', (0, 0, -.106), "Concrete", 0, holes=holes)]
    xs, ys = [-HW, .0, HW], [-HW, .55, HW]                                                                # sheets with welded seams (flush within 0.6 mm)
    return ps, xs, ys
def seamed(xs, ys, holes=()):
    ps = []; g = .0035
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        for j, (c, d) in enumerate(zip(ys, ys[1:])):
            hh = [h for h in holes if a < sum(p[0] for p in h)/len(h) < b and c < sum(p[1] for p in h)/len(h) < d]
            ps.append(poly(rect(b-a-2*g, d-c-2*g, ((a+b)/2, (c+d)/2)), .006, 'Z', (0, 0, -.006), "Epoxy", .0006, 1, holes=hh, slice=.25))
    for x in xs[1:-1]: ps.append(box(2*g, W, .005, (x, 0, -.0032), "PlasticGrey", 0, slice=9))
    for x in (xs[0], xs[-1]): s = 1 if x < 0 else -1; ps.append(box(g, W, .005, (x+s*g/2, 0, -.0032), "PlasticGrey", 0, slice=9))
    for y in ys[1:-1]: ps.append(box(W-2*g, 2*g, .0049, (0, y, -.0032), "PlasticGrey", 0, slice=9))
    for y in (ys[0], ys[-1]): s = 1 if y < 0 else -1; ps.append(box(W-2*g, g, .0049, (0, y+s*g/2, -.0032), "PlasticGrey", 0, slice=9))
    return ps
FLOOR_COL = [((0, 0, -.10), (W, W, .20))]
def floor():
    ps, xs, ys = floor_slab(); ps += seamed(xs, ys, [rr(.31, .31, .02, (-.62, -.55))])
    h = [poly(rr(.302, .302, .018), .008, 'Z', (0, 0, -.0085), "Stainless", .001, holes=[rr(.262, .262, .012)]), poly(rr(.256, .256, .011), .007, 'Z', (0, 0, -.0082), "FloorPlate", .001)]+[cyl(.008, .0012, (a*.108, b*.108, -.0014), 'Z', "SteelDark", .0003, 14) for a in (-1, 1) for b in (-1, 1)]
    h += [poly(slot(.05, .016, (0, -.09)), .001, 'Z', (0, 0, -.0014), "PlasticBlack", 0)]
    ps += move(h, -.62, -.55, 0); return ex("SM_Lab_Floor", ps, col=FLOOR_COL)
def floor_drain():
    """Linear channel drain with lift-out grating and a round sump under a removable cap."""
    cw, cl = .17, 1.70; hole = rr(cw, cl, .012, (.55, -.10)); hub = circle(.125, (-.55, -.35), 36); ps, xs, ys = floor_slab([hole, hub]); xs, ys = [-HW, .0, HW], [-HW, HW]
    ps += seamed(xs, ys, [hole, hub]); S = "Stainless"
    c = [poly(rr(cw+.0, cl, .012), .004, 'Z', (0, 0, -.004), S, .0008, holes=[rr(cw-.022, cl-.022, .008)]), poly(rr(cw+.004, cl+.004, .013), .095, 'Z', (0, 0, -.098), S, 0, holes=[rr(cw-.006, cl-.006, .010)]), box(cw, cl, .004, (0, 0, -.098), S, 0)]
    c += grating(cw-.026, cl-.026, (0, 0, -.0012), S, .0145, (.0025, .018), .11, True)+[box(cw-.02, .012, .012, (0, y, -.028), S, .001) for y in np.linspace(-.8, .8, 5)]+[cyl(.045, .003, (0, .2, -.096), 'Z', "PlasticBlack", 0, 28)]
    ps += move(c, .55, -.10, 0)
    r = [tube(.125, .104, .006, (0, 0, -.006), mat=S, bv=.001, n=48), cyl(.128, .09, (0, 0, -.097), 'Z', S, 0, 40)][:1]+[tube(.127, .118, .09, (0, 0, -.096), mat=S, bv=0, n=40), cyl(.124, .003, (0, 0, -.098), 'Z', "PlasticBlack", 0, 40)]
    hl = [circle(.0065, (q*math.cos(2*math.pi*i/n+q*9), q*math.sin(2*math.pi*i/n+q*9)), 8) for q, n in ((.085, 20), (.063, 14), (.041, 9)) for i in range(n)]
    r += [poly(circle(.1025, n=48), .004, 'Z', (0, 0, -.0055), S, .0006, holes=hl, slice=9), cyl(.009, .0015, (0, 0, -.0025), 'Z', "SteelDark", .0003, 6)]
    ps += move(r, -.55, -.35, 0); return ex("SM_Lab_FloorDrain", ps, col=FLOOR_COL)
def ceil_panel(x0, x1, y0, y1, holes=(), z=0, mat="PaintWhite", g=.004): return poly(rr(x1-x0-2*g, y1-y0-2*g, .008, ((x0+x1)/2, (y0+y1)/2), 3), .024, 'Z', (0, 0, z), mat, .003, 2, holes=holes)
def light_panel(on=True):
    """Recessed 1.2 x 0.6 cleanroom luminaire: folded frame, reflector, lens."""
    w, l = .60, 1.20; ps = [poly(rr(w+.02, l+.02, .014), .008, 'Z', (0, 0, -.006), "Stainless", .002, holes=[rr(w-.055, l-.055, .012)])]
    ps += [poly([(-.275, 0), (.275, 0), (.255, .05), (-.255, .05)], 1.13, 'Y', (0, -.565, .0), "PaintWhite", 0)][:0]+[box(w-.05, l-.05, .008, (0, 0, .022), "EmisWhite" if on else "Lens", .001), box(.012, l-.05, .012, (0, 0, .012), "PaintWhite", .001)]+[box(w-.05, .012, .012, (0, y, .012), "PaintWhite", .001) for y in (-.30, 0, .30)]
    ps += [box(w-.04, l-.04, .11, (0, 0, .085), "SteelGalv", .004)]+[cyl(.0065, .0015, (a*.288, b*y, -.006), '-Z', "SteelDark", .0004, 12) for a in (-1, 1) for b in (-1, 1) for y in (.18, .52)]
    return ps
def filter_grille(w=.90, l=.90):
    """Terminal filter with swirl-free perforated diffuser, dished 15 mm below the frame."""
    n = 17; hl = [slot(.030, .009, (-(w-.16)/2+(w-.16)*i/(n-1), -(l-.16)/2+(l-.16)*j/(n-1))) for i in range(n) for j in range(n)] if False else []
    ps = [poly(rr(w, l, .016), .010, 'Z', (0, 0, -.008), "Stainless", .003, holes=[rr(w-.08, l-.08, .010)]), box(w-.05, l-.05, .004, (0, 0, .050), "PlasticBlack", 0)]
    m = 30
    for i in range(m): ps.append(box(w-.078, .0035, .012, (0, -(l-.09)/2+(l-.09)*(i+.5)/m, .004), "Stainless", 0, 1, slice=9))
    for i in range(7): ps.append(box(.004, l-.078, .014, (-(w-.09)/2+(w-.09)*(i+.5)/7, 0, .010), "Stainless", 0, 1, slice=9))
    ps += [box(.05, .05, .006, (0, 0, -.003), "Stainless", .002), cyl(.008, .003, (0, 0, -.006), '-Z', "SteelDark", .0008, 6), box(w-.04, l-.04, .16, (0, 0, .135), "SteelGalv", .004)]
    for a in (-1, 1):
        for b in (-1, 1): ps.append(cyl(.007, .003, (a*(w/2-.02), b*(l/2-.02), -.008), '-Z', "SteelRaw", .0008, 14))
    return ps
def sprinkler(at):
    ps = [lathe([(0, 0), (.040, 0), (.040, .003), (.024, .010), (.012, .012), (0, .012)], axis='-Z', mat="Stainless", bv=.001, n=28), cyl(.011, .030, axis='-Z', mat="Brass", bv=.001, n=14), cyl(.014, .008, (0, 0, -.018), '-Z', "Brass", .001, 6)]
    for s in (-1, 1): ps.append(sweep(fillet([(s*.010, 0, -.028), (s*.015, 0, -.044), (0, 0, -.060)], .006, 4), .0022, "Brass", 8))
    ps += [cyl(.0028, .026, (0, 0, -.030), '-Z', "PaintRed", .001, 10), cyl(.019, .002, (0, 0, -.061), '-Z', "Brass", .0005, 20)]+[box(.010, .003, .002, (.021*math.cos(a), .021*math.sin(a), -.062), "Brass", 0).rot(z=0) for a in np.linspace(0, 5.6, 9)]
    return move(ps, *at)
def ceil_common():
    """Suspension grid and plenum closure above the panels."""
    ps = [box(W, W, .02, (0, 0, .46), "PaintDark", 0)]
    for x in (-HW, 0, HW): ps.append(box(.040 if x == 0 else .020, W, .05, (x if x == 0 else x-math.copysign(.010, x), 0, .050), "SteelGalv", .002))
    for y in (-HW, 0, HW): ps.append(box(W-.04, .040 if y == 0 else .020, .048, (0, y if y == 0 else y-math.copysign(.010, y), .050), "SteelGalv", .002))
    for x in (-HW+.03, 0, HW-.03):
        for y in (-HW+.03, 0, HW-.03): ps.append(cyl(.005, .38, (x, y, .07), 'Z', "SteelGalv", 0, 8, slice=9))
    return ps+[box(W, .012, .005, (0, y, .012), "PlasticGrey", 0) for y in (0,)]+[box(.012, W, .005, (x, 0, .0125), "PlasticGrey", 0) for x in (0,)]+[box(.006, W, .005, (s*(HW-.003), 0, .0125), "PlasticGrey", 0) for s in (-1, 1)]+[box(W, .006, .005, (0, s*(HW-.003), .012), "PlasticGrey", 0) for s in (-1, 1)]
CEIL_COL = [((0, 0, .25), (W, W, .5))]
LP, FP = (-.625, .0), (.625, .625)
def ceil():
    ps = ceil_common(); ps += [ceil_panel(-HW, 0, -HW, HW, [rr(.58, 1.18, .014, LP)]), ceil_panel(0, HW, 0, HW, [rr(.86, .86, .014, FP)]), ceil_panel(0, HW, -HW, 0)]
    ps += move(light_panel(True), *LP)+move(filter_grille(), *FP)+sprinkler((.625, -.80, 0))
    d = [lathe([(0, 0), (.052, 0), (.052, .012), (.044, .020), (.030, .036), (0, .040)], axis='-Z', mat="PaintWhite", bv=.003, n=36), tube(.047, .040, .006, (0, 0, -.026), '-Z', "PlasticBlack", .001, 32), lamp((0, 0, 0), "EmisRed", .003).__class__ and box(.004, .004, .002, (.02, 0, -.037), "EmisRed", 0)]; ps += move(d, .625, -.30, 0)
    return ex("SM_Lab_Ceil", ps, col=CEIL_COL)
def ceil_dark():
    """Lamp dead, diffuser frame sprung, one 0.6 x 1.2 access panel hanging on its hinge with the plenum services visible."""
    ho = (.0+.30+.02, -HW+.04, .93, -.04); hx0, hx1, hy0, hy1 = .22, .90, -1.21, -.04
    ps = ceil_common()[1:]+[box(W, W, .02, (0, 0, .46), "PaintDark", 0)]
    ps += [ceil_panel(-HW, 0, -HW, HW, [rr(.58, 1.18, .014, LP)]), ceil_panel(0, HW, 0, HW, [rr(.86, .86, .014, FP)]), poly(rr(HW-.008, HW-.008, .008, (HW/2, -HW/2), 3), .024, 'Z', (0, 0, 0), "PaintWhite", .003, 2, holes=[rr(hx1-hx0, hy1-hy0-.02, .012, ((hx0+hx1)/2, (hy0+hy1)/2))])]
    ps += move(light_panel(False), *LP)+move(filter_grille(), *FP)
    cx, w, l = (hx0+hx1)/2, hx1-hx0-.012, hy1-hy0-.034; ps += [poly(rr(hx1-hx0+.05, hy1-hy0+.03, .02, (cx, (hy0+hy1)/2)), .006, 'Z', (0, 0, -.005), "Stainless", .002, holes=[rr(hx1-hx0-.012, hy1-hy0-.032, .010, (cx, (hy0+hy1)/2))])]
    # the hanging leaf, hinge line along X at y = hy1 side, swung ~74 degrees
    leaf = [poly(rr(w, l, .010, (0, -l/2)), .022, 'Z', (0, 0, 0), "PaintWhite", .003, 2), poly(rr(w-.04, l-.04, .010, (0, -l/2)), .010, 'Z', (0, 0, .022), "SteelGalv", .002, holes=[rr(w-.09, l-.09, .01, (0, -l/2))])]
    fw, fl = w-.100, l-.100; m_ = int(fl/.026); z_ = lambda i: .026 if i % 2 else .050; pl = [(-l/2-fl/2+fl*i/m_, z_(i)) for i in range(m_+1)]                 # pleats run across, 24 mm deep
    leaf += [poly(pl+[(a_, b_-.0035) for a_, b_ in pl[::-1]], fw, 'X', (-fw/2, 0, 0), "Paper", 0, smooth=8)]+[box(.006, fl, .026, (x, -l/2, .0385), "SteelGalv", .001) for x in (-fw/2, fw/2)]
    P_ = .058; k_ = int((fw+fl)/P_)+1; zg = .0545                                                                        # expanded-metal guard: two crossing sets of strands clipped to the frame
    for sg in (-1, 1):
        for i in range(k_+1):
            c_ = -(fw+fl)/2+P_*i+.012; pts_ = [q for q in ((-fw/2, c_+sg*fw/2), (fw/2, c_-sg*fw/2))]; a_, b_ = [Vector((x, y, zg+.0012*sg)) for x, y in pts_]
            t0, t1 = 0., 1.; dy = b_.y-a_.y
            for lim, up in ((-fl/2, False), (fl/2, True)):
                t = (lim-a_.y)/dy
                if (dy > 0) == up: t1 = min(t1, t)
                else: t0 = max(t0, t)
            if t1-t0 > .03: q0, q1 = a_.lerp(b_, t0), a_.lerp(b_, t1); leaf.append(sweep([q0+Vector((0, -l/2, 0)), q1+Vector((0, -l/2, 0))], .0019, "SteelGalv", 5))
    leaf += [box(.022, l-.05, .006, (x, -l/2, .0605), "SteelGalv", .0015) for x in (-.14, .14)]+[bolt((x, y, .0635), 'Z', .006, "SteelDark") for x in (-.14, .14) for y in (-.045, -l/2, -l+.045)]+[cyl(.010, .012, (x, -l+.03, .030), 'Z', "SteelDark", .001, 6) for x in (-.2, .2)]+[box(.05, .05, .006, (x, -.02, .030), "SteelRaw", .001) for x in (-.2, .2)]
    ps += move(rot(leaf, x=74), cx, hy1-.025, -.004)+[cyl(.007, .09, (cx+x-.045, hy1-.022, .006), 'X', "SteelRaw", .001, 12) for x in (-.2, .2)]
    # plenum: duct with flange, insulated branch, cable tray, dangling flex conduits, broken stay wire
    ps += [box(1.10, .34, .22, (.64, -.86, .315), "SteelGalv", .004)]+[poly(rect(.38, .26), .025, 'X', (x, -.86, .315), "SteelGalv", .003) for x in (.30, .82)]+[box(1.05, .008, .012, (.64, -1.032, z), "SteelGalv", .001) for z in (.26, .37)]
    ps += [cyl(.085, .95, (.05, -.44, .33), 'X', "Foil", .004, 24, slice=9)]+[tube(.0865, .083, .02, (.15+.2*i, -.44, .33), 'X', "SteelRaw", .001, 24) for i in range(5)]+[cyl(.018, 1.2, (.02, -.24, .28), 'X', "PaintRed", .001, 14, slice=9), cyl(.013, 1.2, (.02, -.18, .30), 'X', "SteelGalv", .001, 12, slice=9)]
    ps += [hose([(.30, -.24, .30), (.34, -.34, .20), (.40, -.52, -.05), (.47, -.60, -.30), (.52, -.55, -.42), (.55, -.50, -.40)], .014, "PlasticBlack", .008, .16, n=9), wire([(.80, -.30, .30), (.79, -.42, .15), (.78, -.66, -.10), (.76, -.72, -.34)], .005), wire([(.80, -.28, .30), (.80, -.44, .12), (.82, -.58, -.02), (.84, -.60, -.18)], .005, "PlasticGrey"), wire([(.24, -.14, .30), (.24, -.12, .1), (.25, -.17, -.12), (.255, -.20, -.30)], .0016, "SteelRaw", 6)]
    ps += [cyl(.007, .02, (.555, -.495, -.398), 'Y', "Brass", .001, 8), cyl(.0035, .025, (.76, -.72, -.36), 'Z', "Copper", 0, 6)]
    return ex("SM_Lab_CeilDark", ps, col=CEIL_COL)
def inst(o, x=0, y=0, z=0, a=0): q = o.copy(); q.location = (x, y, z); q.rotation_euler.z = math.radians(a); bpy.context.scene.collection.objects.link(q); return q
def pv_wall(n, tag):
    def f():
        o = REG["SM_Lab_"+n]; f_ = scale_figure(-1.0, -.7); L = [((.8, -2.2, 3.3), 110, (1, .96, .90), 1.0), ((-1.8, -1.6, 2.2), 25, (.7, .85, 1), .6)]
        show(tag, (.55, -2.9, 1.65), (0, 0, 1.70), [o, f_]+([REG["SM_Lab_PartitionGlass"]] if n == "WallGlass" else []), 74, res=(1000, 1000), lights=L, ambient=.35)
        show(tag+"_close", (.2, -1.15, 1.60), (.35 if n != "WallGlass" else -.5, 0, 1.45 if n == "WallB" else 1.1 if n == "WallA" else 2.2), [o]+([REG["SM_Lab_PartitionGlass"]] if n == "WallGlass" else []), 75, lights=L, ambient=.35)
    return f
def pv_ceil(n, tag):
    def f(): show(tag, (.55, -1.5, -1.9), (.0, .05, 0), [REG["SM_Lab_"+n]], 72, lights=[((.6, -1.6, -1.6), 70, (1, .96, .9), .6), ((-1.2, 1.0, -1.8), 30, (.7, .85, 1), .6)], ambient=.3, floor=False)
    return f
def pv_floor(n, tag):
    def f(): show(tag, (.2, -1.9, 1.5), (0, -.1, 0), [REG["SM_Lab_"+n]], 60, lights=[((.0, 1.8, 1.8), 50, (1, .96, .9), .8), ((-1.6, -.8, 1.4), 20, (.7, .85, 1), .6)], ambient=.25, floor=False)
    return f
def pv_col():
    o = REG["SM_Lab_Column"]; show("column", (1.5, -2.3, 1.65), (0, 0, 1.75), [o, scale_figure(-.9, 0)], 78, res=(900, 1100), ambient=.35, lights=[((1.2, -2.0, 3.0), 90, (1, .96, .9), .8), ((-1.8, -1.2, 1.8), 25, (.7, .85, 1), .6)])
    show("column_close", (.9, -1.0, 1.55), (.05, 0, 1.35), [o], 62, ambient=.35, lights=[((1.2, -2.0, 3.0), 90, (1, .96, .9), .8)])

# =============================================================== furniture and instruments
def sink_bowl(w, d, h):
    return [poly(rr(w+.036, d+.036, .05), .004, 'Z', (0, 0, -.001), "Stainless", .001, holes=[rr(w, d, .035)]), poly(rr(w+.004, d+.004, .037), h, 'Z', (0, 0, -h), "Stainless", 0, holes=[rr(w, d, .035)], smooth=40), box(w, d, .004, (0, 0, -h+.002), "Stainless", 0),
            tube(.042, .030, .003, (0, 0, -h+.004), mat="SteelRaw", n=28), cyl(.030, .002, (0, 0, -h+.004), 'Z', "PlasticBlack", 0, 24)]+[box(.052, .004, .003, (0, 0, -h+.0065), "SteelRaw", 0).rot(z=60*i) for i in range(3)]
def tap(at):
    return move([cyl(.024, .020, mat="Stainless", bv=.003, n=24), cyl(.016, .10, (0, 0, .018), 'Z', "Stainless", .001, 18), sweep(fillet([(0, 0, .11), (0, 0, .34), (0, -.19, .34), (0, -.19, .235)], .085, 10), .0095, "Stainless", 14), lathe([(.0095, 0), (.0135, .004), (.0135, .030), (.0085, .036), (.0085, 0), (.0095, 0)], (0, -.19, .222), mat="Stainless", bv=.001, n=18)]
                +[q for s, m in ((-1, "PaintRed"), (1, "PaintBlue")) for q in (cyl(.011, .05, (0, 0, .075), 'X' if s > 0 else '-X', "Stainless", .001, 14), cyl(.013, .022, (s*.052, 0, .066), 'Z', "Stainless", .002, 16), box(.012, .060, .007, (s*.052, -.018, .092), "Stainless", .002), cyl(.0065, .003, (s*.052, 0, .0955), 'Z', m, .0005, 14))], *at)
def gastap(at, m):
    return move([cyl(.016, .008, axis='-Y', mat="Stainless", bv=.001, n=20), cyl(.009, .035, (0, -.006, 0), '-Y', "Stainless", .001, 16), lathe([(0, 0), (.007, 0), (.007, .010), (.0055, .014), (.0065, .018), (.005, .022), (.006, .027), (.0035, .034), (0, .034)], (0, -.036, 0), '-Y', "Stainless", .0005, 14), cyl(.006, .022, (0, -.024, 0), 'Z', "Stainless", .0008, 12), poly(slot(.050, .012), .007, 'Z', (0, -.024, .020), m, .002)], *at)
def socket(at, n=2):
    ps = [poly(rr(.078*n, .078, .008), .012, 'Y', (0, -.012, 0), "PlasticGrey", .003)]
    for i in range(n): x = .076*(i-(n-1)/2); ps += [cyl(.022, .0012, (x, -.0122, 0), '-Y', "PlasticBlack", 0, 20)]+[cyl(.0032, .0012, (x+a, -.0132, 0), '-Y', "Brass", 0, 8) for a in (-.009, .009)]
    return move(ps, *at)
def tube_rack(at, ang=0, n=6, rows=2, miss=.25, mat="PaintBlue"):
    w = .030*n+.02; ps = [poly(rect(w, .032*rows+.02, ch=.005), .006, 'Z', (0, 0, z), mat, .0015) for z in (0, .05)]+[box(.006, .032*rows+.015, .054, (s*(w/2-.004), 0, .027), mat, .0015) for s in (-1, 1)]
    for i in range(n):
        for j in range(rows):
            if R(0, 1) < miss: continue
            x, y = .030*(i-(n-1)/2), .032*(j-(rows-1)/2); ps += [cyl(.0088, .082, (x, y, .007), 'Z', "Lens", .002, 14), cyl(.0100, .015, (x, y, .086), 'Z', ("PlasticGrey", "PaintRed", "PaintBlue")[random_i(0, 2)], .001, 12)]
    return move(rot(ps, z=ang), *at)
def bench():
    """Wet bench: sink cabinet (door ajar), knee space, drawer pedestal, epoxy top with marine edge, reagent rack with services."""
    S = "Stainless"; ps = []; w, d, h = 2.40, .78, .90; y0, y1 = -.39, .39; sx = -.80
    def cab(x0, x1, open_front=False):
        t = .018; q = [box(t, d-.09, .765, (x, .025, .4825), "Stainless", .002) for x in (x0+t/2, x1-t/2)]+[box(x1-x0, d-.10, t, ((x0+x1)/2, .025, .109), "Stainless", .002), box(x1-x0, .012, .765, ((x0+x1)/2, y1-.030, .4825), "Stainless", .001), box(x1-x0-.02, d-.17, .10, ((x0+x1)/2, .035, .05), "PlasticBlack", .002)]
        return q+[box(x1-x0-.02, .05, .03, ((x0+x1)/2, y0+.035+.02, .850), "Stainless", .002)]
    ps += cab(-1.18, -.42)+cab(.50, 1.18)+[box(.66, d-.14, .70, (.84, .04, .50), "PlasticBlack", 0)]
    # top with sink cut-out, raised marine edge
    ps += [poly(rr(w, d, .012), .032, 'Z', (0, 0, h-.032), "PlasticBlack", .004, 3, holes=[rr(.475, .395, .05, (sx, -.03))]), poly(rr(w, d, .012), .006, 'Z', (0, 0, h-.001), "PlasticBlack", .0025, 2, holes=[rr(w-.036, d-.036, .010)])]
    ps += move(sink_bowl(.45, .37, .21), sx, -.03, h)+tap((sx+.02, .235, h))
    ps += [cyl(.0235, .13, (sx, -.03, .56), 'Z', "PlasticGrey", .002, 18)]+[sweep(fillet([(sx, -.03, .57), (sx, -.03, .47), (sx+.10, -.03, .47), (sx+.10, -.03, .58), (sx+.10, .355, .58)], .045, 6), .020, "PlasticGrey", 14)]+[cyl(.027, .022, (sx, -.03, z), 'Z', "PlasticGrey", .002, 18) for z in (.55, .64)]
    ps += [wire([(sx-.03, .235, .87), (sx-.05, .24, .70), (sx-.10, .30, .55), (sx-.12, .35, .50)], .006, "SteelRaw"), wire([(sx+.07, .235, .87), (sx+.10, .25, .72), (sx+.02, .31, .52), (sx-.02, .35, .50)], .006, "SteelRaw")]
    # knee space: rear panel, stretcher, cable tray
    ps += [box(.92, .014, .45, (.04, y1-.06, .625), "PaintWhite", .002), box(.92, .05, .06, (.04, y0+.06, .835), S, .004), box(.92, .08, .003, (.04, .26, .60), S, .001), box(.92, .003, .04, (.04, .22, .62), S, .001)]+[wire([(-.42, .26, .612), (-.1, .25, .608), (.2, .27, .608), (.5, .26, .615)], .005) for _ in range(2)]
    # sink cabinet doors: right one ajar
    def door(x0, x1, hinge_left, a):
        wd = x1-x0-.006; q = [poly(rr(wd, .725, .010, (wd/2 if hinge_left else -wd/2, 0)), .018, 'Y', (0, -.018, 0), "PaintWhite", .004, 3), poly(rr(wd-.10, .62, .012, (wd/2 if hinge_left else -wd/2, 0)), .004, 'Y', (0, -.0205, 0), "PaintWhite", .0018, 2)]+dhandle(.14, ((wd-.04) if hinge_left else -(wd-.04), -.018, .24), 'Z', .032)
        rot(q, z=-a if hinge_left else a); return move(q, x0+.003 if hinge_left else x1-.003, y0+.048, .4825)
    ps += door(-1.18, -.80, True, 0)+door(-.80, -.42, False, 38)
    ps += bottle((-.62, .05, .118), .075, .30, "jar", "PlasticGrey", "PaintRed")+bottle((-.62, .24, .118), .055, .24, "lab", "PlasticBlack", "PaintBlue")+bottle((-.98, .10, .118), .06, .22, "lab", "PlasticGrey", "PlasticBlack")
    # drawers, one pulled
    for i, (z0, hh, pull) in enumerate(((.12, .275, 0), (.40, .215, .0), (.62, .115, .12), (.74, .125, 0))):
        q = [poly(rr(.672, hh-.008, .008, (.84, z0+hh/2)), .018, 'Y', (0, y0+.030, 0), "PaintWhite", .004, 3)]+[box(.20, .024, .004, (.84, y0+.018, z0+hh-.040), S, .001), box(.20, .004, .022, (.84, y0+.008, z0+hh-.049), S, .001)]+[plabel(("D5", "D8", "D1", "D2")[i], .100, (.615, y0+.030, z0+hh-.046))]
        if pull: q += [box(.62, .30, .004, (.84, y0+.20, z0+.012), S, 0)]+[box(.003, .30, hh-.05, (.84+s_*.31, y0+.20, z0+hh/2-.012), S, 0) for s_ in (-1, 1)]+[sweep([(.62, y0+.10, z0+.024), (.80, y0+.14, z0+.024)], .004, "SteelRaw", 8), box(.12, .08, .02, (1.0, y0+.13, z0+.024), "PlasticBlack", .004)]
        ps += move(q, 0, -pull, 0)
    # reagent rack: posts, service trunking, two lipped shelves
    xs = (-1.16, .0, 1.16)
    for x in xs: ps += [box(.045, .045, .86, (x, .335, h+.43), S, .004), box(.10, .08, .008, (x, .335, h+.009), S, .002)]+[bolt((x+a, .335-.026, h+.013), 'Z', .0055, "SteelRaw") for a in (-.034, .034)]+[box(.047, .004, .30, (x, .312, h+.62), "PlasticBlack", 0)]
    ps += [poly([(.315, h+.085), (.225, h+.095), (.210, h+.11), (.210, h+.185), (.225, h+.20), (.315, h+.21)], 2.30, 'X', (-1.15, 0, 0), S, .003, 3)]
    for x, n in ((-.98, 2), (.30, 3), (.92, 2)): ps += socket((x, .210, h+.147), n)
    for x, m in ((-.36, "PaintAccent"), (-.27, "PaintBlue"), (-.18, "PaintAccent"), (.60, "PaintGreen")): ps += gastap((x, .210, h+.147), m)
    for z in (h+.42, h+.76):
        ps += [box(2.36, .235, .018, (0, .265, z), "Stainless", .003), box(2.36, .004, .030, (0, .148, z+.004), S, .001), cyl(.004, 2.36, (-1.18, .150, z+.050), 'X', S, 0, 10, slice=9)]+[cyl(.004, .045, (x, .150, z+.008), 'Z', S, 0, 8) for x in np.linspace(-1.17, 1.17, 7)]
        for x in xs: ps.append(poly([(.315, z-.075), (.315, z-.009), (.165, z-.009), (.165, z-.018)], .006, 'X', (x-.003, 0, 0), S, .001))
    x = -1.08; K = [("lab", "PlasticBlack", "PaintRed"), ("lab", "PlasticGrey", "PaintBlue"), ("jar", "PaintWhite", "PaintRed"), ("jar", "PlasticGrey", "PlasticBlack")]
    while x < 1.08:
        r = R(.034, .050); lo = R(0, 1)
        if lo > .22: ps += bottle((x, .265+R(-.02, .02), h+.429), r, R(.14, .23), *K[random_i(0, 3)])
        x += 2*r+R(.012, .05 if lo > .22 else .15)
    x = -.95
    while x < .55:
        r = R(.040, .058)
        if R(0, 1) > .3: ps += bottle((x, .27, h+.769), r, R(.17, .25), *K[random_i(0, 3)])
        x += 2*r+R(.02, .08)
    ps += [box(.26, .18, .15, (.86, .27, h+.844), "PlasticGrey", .006, 3), box(.264, .184, .026, (.86, .27, h+.905), "PlasticGrey", .003), plabel("X_FILTER", .105, (.86, .180, h+.830))]
    # working clutter: tube rack, tray with core slices, log sheet, wash bottle, glove box
    ps += tube_rack((.18, .02, h), 12, 7, 2)+tube_rack((.02, .13, h), -4, 5, 2, .5, "PlasticGrey")
    t = [poly(rr(.36, .24, .02), .004, 'Z', (0, 0, 0), S, 0), poly(rr(.36, .24, .02), .022, 'Z', (0, 0, 0), S, .001, holes=[rr(.352, .232, .017)])]+[cyl(.044, .018, (x_, y_, .005), 'Z', "Lens", .0015, 24) for x_, y_ in ((-.11, .045), (-.005, .05), (-.10, -.055), (.10, .03))]+[crust([((-.005, .05, .022), .0085, (0, 0, 1)), ((-.125, .04, .020), .008, (-.4, .1, 1)), ((.10, .02, .020), .007, (.2, -.5, .8))], 3600, .0026, .003)]+[sweep([(.05, -.05, .010), (.13, -.075, .012)], .003, "SteelRaw", 8)]
    ps += move(rot(t, z=-6), .66, -.10, h+.001)+sign("sheet_log", .19, (0, 0, 0), False)[:0]+[box(.21, .297, .0012, (-.22, -.16, h+.0008), "Paper", 0).rot(z=9, about=(-.22, -.16, 0)), box(.21, .297, .0012, (-.24, -.13, h+.0036), "Paper", 0).rot(z=-3, about=(-.22, -.16, 0)), *move(rot(sign("form_assay", .200, (0, 0, 0), False), x=-90, z=0), -.24, -.13, h+.0034), cyl(.0045, .14, (-.18, -.20, h+.0118), 'X', "PaintBlue", .001, 8).rot(z=35, about=(-.18, -.2, 0))]
    b = bottle((0, 0, 0), .036, .15, "lab", "PlasticGrey", "PaintBlue")+[sweep(fillet([(0, 0, .148), (0, 0, .185), (-.075, 0, .150)], .015, 5), .003, "PlasticGrey", 8)]; ps += move(b, -.47, .10, h)
    ps += [box(.24, .12, .09, (1.02, .13, h+.045), "PaintWhite", .004), poly(slot(.13, .05), .002, 'Z', (1.02, .13, h+.0895), "PlasticBlack", 0)]+[surf(lambda u, v: Vector((1.02+(u-.5)*.10, .13+(v-.5)*.035+.02*math.sin(u*5), h+.09+.045*math.sin(math.pi*u)*math.sin(math.pi*v)+.01*math.sin(u*9))), 10, 6, .001, "PaintBlue")]
    return ex("SM_Lab_Bench", ps, col=[((0, .0, .45), (2.4, .78, .90)), ((0, .265, 1.30), (2.38, .25, .86))])
def spectrometer():
    """Bench-top emission spectrometer: cast base, optics housing, open sample stage, source tower with fibre."""
    S = "Stainless"; ps = [box(.78, .48, .035, (0, .0, .040), "PaintDark", .006, 3)]+[cyl(.022, .024, (x, y, 0), 'Z', "Rubber", .003, 20) for x in (-.33, .33) for y in (-.19, .19)]
    # optics housing (right two thirds): sloped front, vents, seam line, corner screws
    pr = [(-.225, .062), (.225, .062), (.225, .400), (.10, .430), (-.095, .430), (-.200, .235), (-.225, .190)]
    ps += [poly(pr, .50, 'X', (-.115, 0, 0), "PaintWhite", .012, 3), poly([(y*1.012, .058+(z-.062)*1.012+.004) for y, z in pr], .010, 'X', (.120, 0, 0), "PaintDark", .003), poly([(-.236, .058), (-.120, .058), (-.120, .062), (-.232, .066), (-.232, .19), (-.236, .19)], .47, 'X', (-.10, 0, 0), S, 0)]
    a = math.degrees(math.atan2(.105, .195)); q = [poly(rr(.215, .185, .010, (0, 0)), .012, 'Y', (0, -.012, 0), "PlasticBlack", .003, holes=[rr(.190, .145, .004, (0, .008))]), screen(.194, .149, (0, -.004, .008), "spectrum"), box(.020, .002, .004, (.08, -.0125, -.078), "EmisGreen", 0)]
    ps += move(rot(q, x=-a), .015, -.1500, .331)
    k = [poly(rr(.205, .185, .008), .008, 'Y', (0, -.008, 0), "PlasticGrey", .002)]+knob((-.055, -.008, .045), .017, 60)+knob((.0, -.008, .045), .012, -40)+[lamp((.045, -.008, .052), "EmisAmber"), lamp((.075, -.008, .052), "EmisGreen")]+[box(.018, .006, .013, (-.066+.024*(i % 4), -.0105, -.010-.020*(i//4)), "PlasticBlack" if i % 5 else "PaintAccent", .0015) for i in range(12)]+[box(.030, .008, .045, (.070, -.010, -.032), "PlasticBlack", .003)]
    ps += move(rot(k, x=-a), .255, -.150, .331)[:]
    ps += [box(.09, .0012, .022, (-.02, -.2372, .135), "PaintDark", 0)]+[box(.13, .010, .006, (.27, -.232, .10+.016*i), "PlasticBlack", 0) for i in range(5)]
    ps += rot(louver(.26, .14, 7, (0, 0, 0), "PaintDark", .010, True), z=90)[:0]+move(rot(louver(.24, .15, 7, (0, 0, 0), "PlasticGrey", .010, True), z=90), .385, .02, .20)
    for x in (-.07, .33): ps += [cyl(.006, .003, (x, y, .430), 'Z', "SteelRaw", .0006, 12) for y in (-.06, .06)]
    # sample stage bay on the left: lid slid back, XY stage, holder with core slice, viewing hood
    ps += [box(.245, .45, .012, (-.2525, 0, .066), S, .002), box(.012, .45, .19, (-.372, 0, .155), "PaintWhite", .004), box(.245, .012, .30, (-.2525, .219, .215), "PaintWhite", .004), poly([(-.225, .245), (-.225, .062), (-.215, .062), (-.215, .245)], .235, 'X', (-.37, 0, 0), "PaintWhite", .003, 2)]
    ps += [poly([(.225, .250), (.225, .262), (-.03, .262), (-.05, .254), (-.05, .250)], .238, 'X', (-.372, 0, 0), "PaintWhite", .003), poly([(.225, .368), (.215, .368), (.215, .250), (.225, .250)], .238, 'X', (-.372, 0, 0), "PaintWhite", 0)]+dhandle(.10, (-.2525, -.052, .256), 'X', .02, .005)
    ps += [box(.15, .15, .018, (-.250, -.07, .083), "SteelDark", .002), box(.11, .13, .014, (-.250, -.075, .101), "SteelRaw", .002), cyl(.004, .10, (-.33, -.03, .083), 'X', "SteelRaw", 0, 10), cyl(.014, .020, (-.175, -.07, .092), 'X', "SteelRaw", .001, 24), cyl(.036, .012, (-.250, -.075, .108), 'Z', "Lens", .001, 28), box(.012, .05, .016, (-.250, -.128, .116), S, .002)]
    ps += [crust([((-.250, -.075, .121), .0085, (0, 0, 1)), ((-.266, -.066, .120), .006, (-.4, .3, 1))], 2200, .0024, .0028)]
    ps += [lathe([(0, 0), (.010, 0), (.018, .020), (.024, .060), (.024, .095), (0, .095)], (-.250, -.02, .150), mat="SteelDark", bv=.002, n=24), box(.05, .20, .040, (-.250, .09, .225), "PaintDark", .004)]
    # source tower with cooling fins and an armoured fibre looping to the housing
    ps += [cyl(.062, .02, (-.255, .115, .262), 'Z', "PaintDark", .003, 32), lathe([(0, 0), (.050, 0), (.050, .15), (.040, .165), (0, .168)], (-.255, .115, .280), mat="PaintDark", bv=.003, n=32)]+[cyl(.060, .004, (-.255, .115, .295+.0135*i), 'Z', "SteelRaw", .0008, 32) for i in range(9)]+[lathe([(0, 0), (.018, 0), (.018, .02), (.012, .026), (0, .026)], (-.255, .115, .445), mat="Brass", bv=.001, n=18)]
    ps += [hose([(-.255, .115, .468), (-.255, .11, .53), (-.18, .10, .56), (-.06, .08, .54), (-.02, .06, .48), (-.02, .06, .432)], .0085, "SteelRaw", .0055, .10, n=9), cyl(.015, .012, (-.02, .06, .429), 'Z', "Brass", .001, 6)]
    ps += [box(.07, .02, .05, (.25, .232, .13), "PlasticBlack", .003), wire([(.25, .24, .13), (.25, .30, .10), (.22, .33, .02), (.10, .34, .006), (-.05, .33, .006)], .0045)]+gland((.12, .225, .13), (0, 1, 0), .007)+[wire([(.12, .245, .13), (.12, .30, .09), (.10, .34, .02), (.0, .35, .006), (-.08, .345, .006)], .0055)]
    return ex("SM_Lab_Spectrometer", ps, col=[((0, .0, .22), (.78, .48, .44))])
def centrifuge():
    """Bench-top centrifuge, lid propped open on two gas struts, eight-place rotor half loaded."""
    S = "Stainless"; ps = []; body = poly(rr(.54, .60, .05), .235, 'Z', (0, 0, .030), "PaintWhite", .012, 3, holes=[circle(.196, (0, .055), 48)], smooth=30); ps.append(body)
    ps += [poly(rr(.525, .585, .045), .012, 'Z', (0, 0, .020), "PaintDark", .003), lathe([(.150, .0), (.196, .0), (.196, .205), (.206, .240), (.212, .240), (.212, .236)][:0] or [(.170, .045), (.197, .060), (.197, .262), (.214, .262), (.214, .270), (.190, .270), (.190, .064), (.166, .050), (.170, .045)], (0, .055, 0), mat=S, bv=.0015, n=48), cyl(.172, .006, (0, .055, .045), 'Z', S, 0, 40), lathe([(.200, 0), (.212, .002), (.208, .012), (.202, .012), (.200, 0)], (0, .055, .269), mat="Rubber", bv=.002, n=48)]
    ps += [cyl(.022, .020, (x, y, 0), 'Z', "Rubber", .003, 20) for x in (-.21, .21) for y in (-.24, .24)]
    # rotor: forged hub, angled pockets
    r = [lathe([(0, .055), (.055, .055), (.155, .100), (.165, .110), (.160, .125), (.095, .205), (.070, .215), (0, .215)], mat="SteelDark", bv=.003, n=48), cyl(.030, .012, (0, 0, .213), 'Z', S, .002, 24), cyl(.014, .022, (0, 0, .222), 'Z', "SteelRaw", .002, 6)]
    for i in range(8):
        q = [tube(.0215, .0165, .030, (0, 0, .028), mat=S, bv=.001, n=22), cyl(.0165, .004, (0, 0, .034), 'Z', "PlasticBlack", 0, 18)]
        if i in (0, 1, 4, 5, 6): q += [cyl(.0135, .040, (0, 0, .030), 'Z', "Lens", .001, 16), cyl(.0155, .016, (0, 0, .066), 'Z', "PaintBlue" if i % 2 else "PaintRed", .001, 18)]
        r += rot(move(rot(q, y=40), .080, 0, .125), z=45*i+12)
    ps += move(r, 0, .055, 0)
    # lid
    l = [poly(rr(.52, .50, .05, (0, -.25)), .040, 'Z', (0, 0, 0), "PaintWhite", .012, 3, smooth=30), lathe([(0, -.012), (.186, -.012), (.194, .002), (0, .002)], (0, -.245, 0), mat=S, bv=.002, n=48), cyl(.050, .006, (0, -.245, .038), 'Z', "PlasticBlack", .002, 32), box(.09, .020, .030, (0, -.488, -.010), S, .003), poly(rr(.20, .028, .010, (0, -.505)), .016, 'Z', (0, 0, .010), "PlasticBlack", .004)]
    for i in range(4): l.append(box(.30-.05*i, .008, .003, (0, -.38+.022*i, .0405), "PlasticGrey", .001))
    ps += move(rot(l, x=-62), 0, .285, .285)+[box(.10, .045, .050, (x, .280, .272), "PaintDark", .004) for x in (-.17, .17)]+[cyl(.008, .13, (x-.065, .285, .288), 'X', S, .001, 14) for x in (-.17, .17)]
    for s_ in (-1, 1):
        a, b = Vector((s_*.232, .02, .270)), Vector((s_*.232, .285-.27*math.cos(math.radians(62)), .285+.27*math.sin(math.radians(62)))); m = a.lerp(b, .55); ps += [sweep([a, m], .0085, "PlasticBlack", 12), sweep([m, b], .0045, "SteelRaw", 10), box(.012, .024, .020, tuple(a), "SteelDark", .002), box(.012, .024, .020, tuple(b), "SteelDark", .002)]
    # front panel
    f = [poly(rr(.46, .125, .012), .010, 'Y', (0, -.010, 0), "PaintDark", .003), poly(rr(.150, .062, .006, (-.12, .012)), .006, 'Y', (0, -.015, 0), "PlasticBlack", .002, holes=[rr(.128, .042, .003, (-.12, .012))]), box(.128, .001, .042, (-.12, -.0115, .012), "PlasticBlack", 0)]+[box(.0035, .0006, .018, (-.165+.011*i, -.0125, .012), "EmisAmber", 0) for i in range(8) if i != 3]+[box(.10, .0008, .008, (-.12, -.0106, -.036), "PlasticGrey", 0)]
    f += knob((.010, -.010, .008), .020, 80)+knob((.075, -.010, .008), .020, -30)+[cyl(.014, .004, (.150, -.010, .012), '-Y', "SteelRaw", .001, 20), cyl(.011, .010, (.150, -.010, .012), '-Y', "PaintGreen", .002, 20), cyl(.014, .004, (.195, -.010, .012), '-Y', "SteelRaw", .001, 20), cyl(.011, .010, (.195, -.010, .012), '-Y', "PaintRed", .002, 20)]
    ps += move(f, 0, -.2995, .155)+move(rot(louver(.26, .10, 5, (0, 0, 0), "PlasticGrey", .008, True), z=90), .2695, .02, .13)+[wire([(.16, .30, .10), (.16, .35, .07), (.12, .37, .008), (.0, .375, .006)], .005)]+gland((.16, .299, .10), (0, 1, 0), .006)
    return ex("SM_Lab_Centrifuge", ps, col=[((0, 0, .15), (.54, .62, .30)), ((0, .31, .50), (.52, .22, .46))])
def cart():
    """Stainless three-deck trolley, bent push handle, bumper corners, loaded with samples."""
    S = "Stainless"; ps = []; L, D = .86, .52; px, py = L/2-.03, D/2-.03
    for x in (-px, px):
        for y in (-py, py): ps += castor((x, y, 0), .135, 25 if x < 0 else -35, x > 0, "PlasticGrey")+[cyl(.014, .70 if x < 0 else .73, (x, y, .135), 'Z', S, .001, 18, slice=.4), cyl(.030, .014, (x, y, .128), 'Z', "Rubber", .003, 20)]
    for z in (.20, .50, .82):
        ps += [poly(rr(L, D, .03), .003, 'Z', (0, 0, z), S, 0, slice=.2), poly(rr(L, D, .03), .036, 'Z', (0, 0, z-.012), S, .001, holes=[rr(L-.006, D-.006, .027)]), poly(rr(L+.006, D+.006, .033), .010, 'Z', (0, 0, z+.018), S, .003, holes=[rr(L-.012, D-.012, .024)])]
        for x in (-px, px):
            for y in (-py, py): ps.append(tube(.018, .0138, .030, (x, y, z-.016), mat=S, bv=.001, n=18))
        for y in (-.12, .12): ps.append(box(L-.08, .03, .012, (0, y, z-.007), S, .002))
    ps += [sweep(fillet([(-px, -py, .83), (-px, -py, .90), (-px-.09, -py, .955), (-px-.09, py, .955), (-px, py, .90), (-px, py, .83)], .045, 7), .014, S, 16), sweep([(-px-.09, -.12, .955), (-px-.09, .12, .955)], .0175, "Rubber", 16)]
    ps += [sweep(fillet([(px, -py, .86), (px, -py, .91), (px, py, .91), (px, py, .86)], .03, 5), .009, S, 12)]
    # load
    ps += tube_rack((-.20, .08, .823), 8, 7, 3, .3)+tube_rack((.14, -.12, .823), -20, 6, 2, .55, "PlasticGrey")+bottle((.30, .12, .823), .055, .21, "lab", "PlasticBlack", "PaintRed")+bottle((.18, .15, .823), .040, .15, "jar", "PaintWhite", "PaintBlue")
    k = [poly(rr(.26, .15, .03), .012, 'Z', (0, 0, 0), S, .001), poly(rr(.27, .16, .035), .050, 'Z', (0, 0, 0), S, .002, holes=[rr(.262, .152, .031)])]+[sweep([(-.09+.02*i, -.05, .050), (-.02+.02*i, .02, .030), (.03+.02*i, .05, .020)], .003, "SteelRaw", 8) for i in range(3)]; ps += move(rot(k, z=-10), -.22, -.13, .823)
    ps += [box(.32, .30, .20, (.18, .02, .605), "PlasticGrey", .010, 3), box(.33, .31, .030, (.18, .02, .705), "PaintBlue", .006, 3), plabel("X_SLIDES", .115, (.18, -.130, .60))]+dhandle(.10, (.18, -.13, .685), 'X', .02, .005)+bottle((-.25, .05, .503), .06, .22, "jar", "PlasticGrey", "PlasticBlack")+bottle((-.12, .10, .503), .045, .17, "lab", "PlasticGrey", "PaintBlue")
    ps += [plabel("X_WASTE", .125, (-.12, -.150, .318)), box(.10, .006, .020, (-.12, -.1505, .388), "PlasticBlack", .002), *[box(.290, .010, .010, (-.12, -.150, z_), "PlasticGrey", .004, 3) for z_ in (.235, .255)]]
    ps += [poly(rr(.40, .30, .05), .22, 'Z', (-.12, 0, .203), "PlasticGrey", .008, 3, holes=[rr(.384, .284, .042, (0, 0))]), box(.38, .28, .10, (-.12, 0, .26), "PlasticBlack", 0)]+[surf(lambda u, v, a=a, x=x: Vector((x+(u-.5)*.20, (v-.5)*.24, .335+.045*math.sin(3*u+a)*math.cos(5*v+a)+.03*math.sin(9*u*v+a))), 14, 14, .002, m) for a, x, m in ((.4, -.18, "PaintBlue"), (2.2, -.06, "Fabric"))]
    ps += [poly(rr(.412, .312, .0561), .012, 'Z', (-.12, 0, .419), "PlasticGrey", .004, holes=[rr(.372, .272, .040)])]
    return ex("SM_Lab_Cart", ps, col=[((0, 0, .46), (.90, .56, .92))])
def cylinder_gas(r, h, mat, reg=True, cap=False):
    dome = lambda a, b, k: [(r*(.35+.65*math.cos(t)**.85), h*(.80+.145*math.sin(t))) for t in (a+(b-a)*q/k for q in range(k+1))]; t1, t2, t3 = .28, .66, 1.52       # shoulder; the colour ring is painted, so it is a slice of the same surface
    ps = [lathe([(0, .006), (r*.55, .006), (r*.80, 0), (r*.96, .004), (r, .03), (r, h*.30), (r, h*.55)]+dome(0, t1, 4)+[(0, dome(t1, t1, 1)[0][1])], mat=mat, bv=0, n=56, slice=9)]
    ps += [lathe([(0, dome(t1, t1, 1)[0][1])]+dome(t1, t2, 5)+[(0, dome(t2, t2, 1)[0][1])], mat="PaintAccent" if mat != "PaintAccent" else "PaintWhite", bv=0, n=56, slice=9)]
    ps += [lathe([(0, dome(t2, t2, 1)[0][1])]+dome(t2, t3, 7)+[(r*.34, h*.955), (0, h*.955)], mat=mat, bv=0, n=56, slice=9)]
    ps += [wrap("CYL_HE" if mat == "PaintGrey" else "CYL_N2", r, .125, h*.55, n=16)]
    z = h*.955
    if cap: return ps+[lathe([(0, 0), (.043, 0), (.043, .10), (.034, .13), (0, .135)], (0, 0, z-.012), mat="SteelDark", bv=.003, n=28)]+[box(.020, .10, .05, (0, 0, z+.045), "PlasticBlack", .008, 3)]
    ps += [lathe([(0, 0), (.020, 0), (.016, .045), (.013, .055), (0, .055)], (0, 0, z), mat="Brass", bv=.001, n=20), cyl(.010, .045, (0, 0, z+.03), '-Y', "Brass", .001, 14), cyl(.005, .02, (0, 0, z+.055), 'Z', "SteelRaw", 0, 10)]+[p_ for p_ in handwheel(.034, (0, 0, z+.080), 'Z', "PaintBlue", 5)]
    if reg:
        ps += [cyl(.015, .020, (0, -.040, z+.03), '-Y', "Brass", .001, 6), cyl(.013, .040, (0, -.058, z+.03), '-Y', "Brass", .002, 18), lathe([(0, 0), (.028, 0), (.030, .006), (.030, .020), (.022, .030), (.014, .045), (0, .045)], (0, -.095, z+.03), '-Y', "Brass", .0015, 28), cyl(.016, .025, (0, -.138, z+.03), '-Y', "PlasticBlack", .003, 20)]
        for s_, v in ((-1, .7), (1, .25)): ps += [sweep([(0, -.092, z+.03), (s_*.045, -.092, z+.062)], .0055, "Brass", 10)]+gauge(.027, (s_*.048, -.088, z+.088), v)
        ps += [cyl(.006, .035, (0, -.092, z+.008), '-Z', "Brass", .0005, 12)]
    return ps
def gas_rack():
    """Three cylinders in a welded frame, chained; two regulated, one capped. Pigtails go to a small header."""
    S = "Stainless"; ps = []; Wd, y1 = 1.00, .20
    ps += [poly(rr(Wd, .42, .02), .008, 'Z', (0, 0, .0), "PaintGrey", .002), poly(rr(Wd, .42, .02), .035, 'Z', (0, 0, 0), "PaintGrey", .002, holes=[rr(Wd-.012, .408, .016)])]
    for x in (-Wd/2+.025, Wd/2-.025): ps += [box(.05, .05, 1.84, (x, y1-.025, .92), "PaintGrey", .004, 3), poly([(y1-.05, .035), (y1-.20, .035), (y1-.05, .26)], .008, 'X', (x-.004, 0, 0), "PaintGrey", .002)]+[bolt((x+(.02 if x < 0 else -.02), -.17, .008), 'Z', .010, "SteelDark")]
    for z in (.55, 1.20, 1.80): ps += [box(Wd-.10, .040, .05, (0, y1-.022, z), "PaintGrey", .004, 3)]
    X = (-.305, 0, .305); rad = .115
    for z in (.55, 1.20):                                                                                 # saddles
        for x in X: ps += [poly([(-.13, .0), (-.13, .075), (-.095, .075)]+[(.119*math.cos(a), .119-.055*0+.119*math.sin(a)-.0) for a in np.linspace(math.radians(215), math.radians(325), 10)]+[(.095, .075), (.13, .075), (.13, 0)], .045, 'Z', (0, 0, 0), "PaintGrey", .003).rot(z=180).move(x, y1-.042, z-.022)]
    cy = y1-.042-.119-.002
    ps += move(cylinder_gas(rad, 1.50, "PaintGreen"), X[0], cy, .008)+move(cylinder_gas(rad, 1.52, "PaintGrey"), X[1], cy, .008)+move(cylinder_gas(rad, 1.40, "PaintGreen", cap=True), X[2], cy, .008)
    # chain: links alternate, hung across the front, one spare tail with hook
    def chain(P, pitch=.024):
        P = curve(P, 24); L_ = [0]
        for a, b in zip(P, P[1:]): L_.append(L_[-1]+(b-a).length)
        n = int(L_[-1]/pitch); o = []
        for i in range(n):
            s_ = (i+.5)*pitch; j = max(0, min(len(P)-2, int(np.searchsorted(L_, s_))-1)); c = P[j].lerp(P[j+1], (s_-L_[j])/max(1e-6, L_[j+1]-L_[j])); t = (P[j+1]-P[j]).normalized()
            pts = [(.0085*math.cos(a), 0, .0085*math.sin(a)+(.0065 if math.sin(a) > 0 else -.0065)) for a in np.linspace(0, 2*math.pi, 11)]; o += aim([sweep(pts, .0026, "SteelGalv", 5, caps=False).rot(z=90*(i % 2))], c, t)
        return o
    fy = cy-rad-.010; xe = Wd/2-.025
    ps += chain([(-xe, y1-.055, 1.02), (-xe+.03, cy+.0, 1.01), (-.38, fy+.010, .99), (X[0], fy-.004, .985), (-.15, fy+.035, .975), (0, fy-.004, .985), (.15, fy+.035, .975), (X[2], fy-.004, .985), (.38, fy+.010, .99), (xe-.03, cy, 1.01), (xe, y1-.055, 1.02)])+chain([(xe, y1-.06, 1.01), (xe+.004, y1-.065, .90), (xe, y1-.06, .80)])
    for s_ in (-1, 1): ps += [box(.012, .02, .04, (s_*xe, y1-.055, 1.025), "SteelRaw", .002), bolt((s_*xe, y1-.052, 1.06), '-Y', .007, "SteelRaw")]
    # header with isolation valves and pigtails
    ps += [poly(rr(.70, .16, .012, (0, 1.72)), .008, 'Y', (0, y1-.050, 0), S, .002), cyl(.011, .60, (-.30, y1-.085, 1.74), 'X', S, .001, 16)]+[box(.016, .035, .030, (x, y1-.072, 1.74), S, .002) for x in (-.24, .10, .26)]
    for x, m in ((-.17, "PaintGreen"), (.02, "PaintAccent")): ps += [cyl(.012, .03, (x, y1-.085, 1.725), 'Z', S, .001, 6)]+bvalve((x, y1-.085, 1.690), (0, 0, 1), (0, -1, 0), .009, True, m)
    ps += [cyl(.013, .02, (.30, y1-.085, 1.74), 'X', S, .001, 6), sweep(fillet([(.32, y1-.085, 1.74), (.42, y1-.085, 1.74), (.42, y1-.085, 1.84)], .03, 6), .008, "Copper", 12), cyl(.012, .02, (.42, y1-.085, 1.835), 'Z', "Brass", .001, 6)]
    for i, (x, xt, hh) in enumerate(((X[0], -.17, 1.50), (X[1], .02, 1.52))): z = hh*.955+.008-.03; ps += [wire([(x, cy-.092, z+.002), (x+.004, cy-.100, z-.045), (x+.035, cy-.135, z-.105), (x+.105, cy-.130, z-.085), (xt+.055, cy-.045, z+.055), (xt+.006, y1-.092, 1.60), (xt, y1-.085, 1.668)], .0052, "SteelRaw")]
    ps += sign("PRESSURE", .28, (.0, y1-.0455, 1.88-.10), True)[:0]+sign("w_pressure", .10, (X[2], cy-rad-.0045, .62), False)[:0]
    return ex("SM_Lab_GasRack", ps, col=[((0, .0, .78), (1.0, .42, 1.56)), ((0, .16, 1.70), (1.0, .10, .28))])
def stool():
    """Height-adjustable lab stool: five-spoke cast base on castors, foot ring, gas spring, worn seat."""
    ps = [lathe([(0, .075), (.050, .075), (.050, .130), (.034, .150), (0, .150)], mat="SteelRaw", bv=.003, n=32)]
    sp = [poly([(.03, .088), (.26, .078), (.275, .072), (.275, .098), (.26, .106), (.03, .140)], .036, 'Y', (0, -.018, 0), "SteelRaw", .007, 3)]
    for i in range(5): a = 72*i+18; ps += rot([p_.copy() for p_ in sp], z=a)+[q for q in castor((.262*math.cos(math.radians(a)), .262*math.sin(math.radians(a)), 0), .080, 63*i, False, "PlasticBlack", False)]
    ps += [cyl(.025, .22, (0, 0, .15), 'Z', "PlasticBlack", .002, 24), lathe([(.0, .36), (.027, .36), (.027, .38), (.014, .385), (.014, .58), (0, .58)], mat="SteelRaw", bv=.001, n=24)]
    ps += [sweep([(.20*math.cos(a), .20*math.sin(a), .285) for a in np.linspace(0, 2*math.pi, 49)], .0105, "Stainless", 12, caps=False), tube(.034, .0255, .05, (0, 0, .262), mat="Stainless", bv=.002, n=24), cyl(.006, .03, (.030, 0, .287), 'X', "SteelDark", .001, 10), cyl(.016, .012, (.058, 0, .287), 'X', "PlasticBlack", .003, 16)]+[sweep([(.032*math.cos(a), .032*math.sin(a), .285), (.195*math.cos(a), .195*math.sin(a), .285)], .007, "Stainless", 10) for a in np.radians((36, 108, 180, 252, 324))]
    ps += [box(.17, .14, .022, (0, 0, .588), "SteelDark", .004), box(.24, .05, .012, (0, 0, .602), "SteelDark", .003), box(.05, .24, .012, (0, 0, .602), "SteelDark", .003), sweep(fillet([(.06, .02, .585), (.16, .05, .578), (.20, .06, .560)], .02, 4), .0045, "SteelRaw", 8), box(.05, .018, .010, (.205, .062, .558), "PlasticBlack", .004, 3)]
    ps += [lathe([(0, .606), (.165, .606), (.178, .614), (.180, .622), (.170, .626), (0, .626)], mat="PlasticBlack", bv=.002, n=48), lathe([(0, .624), (.172, .624), (.186, .636), (.188, .655), (.178, .676), (.150, .686), (.08, .680), (0, .676)], mat="Rubber", bv=.004, n=56, seg=3, smooth=45, slice=9), sweep([(.1845*math.cos(a), .1845*math.sin(a), .668) for a in np.linspace(0, 2*math.pi, 57)], .003, "Rubber", 6, caps=False)]
    ps += [poly(rect(.052, .11, ch=.008), .0014, 'Z', (.10, -.06, .6845), "PlasticBlack", 0).rot(z=33, about=(.10, -.06, 0)), poly(rect(.050, .10, ch=.008), .0014, 'Z', (.09, -.055, .6852), "PlasticBlack", 0).rot(z=-50, about=(.10, -.06, 0))]
    return ex("SM_Lab_Stool", ps, col=[((0, 0, .34), (.36, .36, .68))])
def core_rack():
    """Inclined rack for one-metre brine-ice core tubes: 5 x 3 cradles, two tubes missing, one drawn out and split open."""
    S = "Stainless"; ps = []; Wd, D, Hh = 1.30, .56, 1.86
    for x in (-Wd/2+.02, Wd/2-.02):
        ps += [box(.04, .04, Hh-.06, (x, y, Hh/2+.03), S, .003, 3) for y in (-D/2+.02, D/2-.02)]+[box(.04, D-.08, .035, (x, 0, z), S, .003) for z in (.12, Hh-.02)]+[q for y in (-D/2+.02, D/2-.02) for q in foot((x, y, 0), .062, .030)]
        ps += [box(.004, .05, Hh*.56, (x, 0, .98), S, .001).rot(x=a, about=(x, 0, .98)) for a in (17,)]
    ps += [box(Wd-.08, .035, .035, (0, y, z), S, .003) for y in (-D/2+.02, D/2-.02) for z in (.12, Hh-.02)]
    # five levels: tubes lie along X on notched cradle bars
    tr = .046; lv = [.24, .50, .76, 1.02, 1.28, 1.54]; ys = (-.165, 0, .165); L = 1.12; caps = ("PaintBlue", "PaintBlue", "PaintAccent", "PaintRed")
    miss = {(2, 0), (4, 1)}; split = (3, 0)
    for k, z in enumerate(lv):
        for x in (-Wd/2+.075, Wd/2-.075):
            n_ = []
            for y in ys: n_ += [(y+(tr+.004)*math.cos(a), .046+(tr+.004)*math.sin(a)) for a in np.linspace(math.pi, 2*math.pi, 11)]
            ps.append(poly([(-D/2+.04, 0), (D/2-.04, 0), (D/2-.04, .046)]+n_[::-1]+[(-D/2+.04, .046)], .012, 'X', (x-.006, 0, z-tr-.004), "PlasticGrey", .0015))
            ps.append(box(.03, D-.08, .016, (x, 0, z-tr-.012), S, .002))
        ps += [box(Wd-.04, .012, .055, (0, -D/2-.001, z-tr-.02), S, .002)]+[plabel(f"K{(2*k+i) % 5+1}", .125, (-.44+.30*i, -D/2-.007, z-tr-.02)) for i in range(3)]
        for j, y in enumerate(ys):
            if (k, j) in miss: continue
            sh_ = R(-.02, .02); c = caps[random_i(0, 3)]; pull = -.0
            if (k, j) == split:                                                                           # half shell with the core exposed, scale grown through the break
                hs__ = [math.pi+math.pi*i/14 for i in range(15)]; ps.append(poly([(y+tr*math.cos(a), z+tr*math.sin(a)) for a in hs__]+[(y+(tr-.003)*math.cos(a), z+(tr-.003)*math.sin(a)) for a in hs__[::-1]], L, 'X', (-L/2, 0, 0), "PlasticGrey", .0008, smooth=24))
                xx = -L/2+.03
                for ln in (.21, .16, .09, .24, .18, .10): ps.append(cyl(tr-.0045, ln-.004, (xx, y, z), 'X', "Lens", .003, 28).rot(y=R(-.5, .5), about=(xx, y, z))); xx += ln+R(.002, .012)
                ps.append(crust([((-.10, y, z+.036), .021, (0, -.2, 1)), ((-.045, y-.015, z+.034), .024, (.1, -.6, .8)), ((.015, y, z+.040), .018, (.4, .1, 1)), ((-.155, y+.005, z+.040), .014, (-.4, .1, 1)), ((-.05, y-.040, z+.004), .020, (0, -1, -.1)), ((.045, y-.02, z+.036), .011, (.6, -.3, .6)), ((-.04, y-.046, z-.035), .014, (0, -.8, -.8))], 11000, .0042, .006))
            else:
                ps += [cyl(tr, L-.06, (-L/2+.03+sh_, y, z), 'X', "PlasticGrey" if (k+j) % 4 else S, 0, 26, slice=.5), *[moulded(lathe([(0, 0), (tr+.004, 0), (tr+.004, .040), (tr+.001, .044), (0, .044)], (s_*(L/2+.012)+sh_, y, z), '-X' if s_ > 0 else 'X', c, .002, 26, 1)) for s_ in (-1, 1)]]
                if j == 0: ps += [tubelabel(f"K{(3*k+1) % 5+1}", .165, tr, (-.25+sh_, y, z))]
                if j == 0: ps += [box(.012, .016, .020, (s_*(L/2+.0)+sh_, y-tr-.010, z), "SteelRaw", .002) for s_ in (-1, 1)]
    # top tray, header sign, drip pan
    ps += [box(Wd, D, .010, (0, 0, Hh+.002), S, .002), poly(rr(Wd-.06, D-.06, .02), .026, 'Z', (0, 0, .145), S, .001, holes=[rr(Wd-.068, D-.068, .016)]), box(Wd-.065, D-.065, .003, (0, 0, .148), S, 0), box(Wd-.16, .010, .11, (0, -D/2+.0, 1.745), "PaintWhite", .003)]+[plabel("CORES", .400, (-.335, -D/2-.005, 1.745))]+sign("w_cold", .088, (.505, -D/2-.0055, 1.745), False)+[bolt((x, -D/2-.005, 1.745), '-Y', .006, "SteelRaw") for x in (-.553, .553)]+[plabel("D7", .230, (.10, -D/2-.005, 1.745))]
    ps += [cyl(.012, .06, (.45, .10, .146), '-Z', S, .001, 14), box(.30, .22, .15, (-.34, .0, Hh+.082), "PlasticGrey", .008, 3), box(.306, .226, .022, (-.34, .0, Hh+.150), "PaintBlue", .003)]
    return ex("SM_Lab_CoreRack", ps, col=[((0, 0, .94), (1.30, .56, 1.88))])
def shower():
    """Emergency shower and eyewash on one DN32 riser, floor flange, wall stay; pull rod and foot treadle."""
    G = "PaintGreen"; ps = []; r = .021; y0 = .02
    ps += [lathe([(0, 0), (.115, 0), (.115, .012), (.040, .016), (.032, .045), (0, .045)], (0, y0, 0), mat=G, bv=.002, n=36)]+[bolt((.088*math.cos(a), y0+.088*math.sin(a), .012), 'Z', .010, "SteelDark") for a in (.78, 2.36, 3.93, 5.5)]
    ps += [sweep(fillet([(0, y0, .02), (0, y0, 2.36), (0, y0-.62, 2.36), (0, y0-.62, 2.28)], .07, 10), r, G, 20)]
    for z in (.62, .98, 1.45, 2.02): ps.append(lathe([(r*.95, -.028), (r+.009, -.028), (r+.011, -.022), (r+.011, .022), (r+.009, .028), (r*.95, .028), (r*.95, -.028)], (0, y0, z), mat=G, bv=.002, n=24))
    # shower head: spun dish with orifice plate
    ps += [lathe([(0, 0), (.022, 0), (.030, -.02), (.10, -.055), (.128, -.085), (.130, -.105), (.122, -.105), (.120, -.090), (0, -.088)], (0, y0-.62, 2.285), mat="Stainless", bv=.002, n=48)]
    hl = [circle(.0045, (q*math.cos(2*math.pi*i/n), q*math.sin(2*math.pi*i/n)), 6) for q, n in ((.10, 26), (.075, 20), (.05, 13), (.025, 7)) for i in range(n)]; ps += [poly(circle(.120, n=40), .003, 'Z', (0, y0-.62, 2.182), "Stainless", 0, holes=hl, slice=9)]
    # valve and pull rod
    ps += bvalve((0, y0-.24, 2.36), (0, 1, 0), (1, 0, 0), .022, False, "PaintAccent")
    ps += [sweep([(.056, y0-.24, 2.36), (.056, y0-.24, 2.47), (.056, y0-.24, 2.30)][1:], .0045, "SteelRaw", 8), sweep([(.060, y0-.32, 2.35), (.060, y0-.32, 1.72)], .0045, "SteelRaw", 8), box(.012, .10, .012, (.058, y0-.28, 2.352), "SteelRaw", .002)]
    t = [(0, 0), (.095, -.155), (-.095, -.155)]; ps += [sweep(fillet([(t[0][0], 0, t[0][1]), (t[1][0], 0, t[1][1]), (t[2][0], 0, t[2][1]), (t[0][0], 0, t[0][1])], .02, 5), .0065, "PaintAccent", 10).move(.060, y0-.32, 1.725)]
    # wall stays
    for z in (1.70, .45): ps += [box(.05, .19, .012, (0, y0+.095, z), G, .002), box(.12, .010, .12, (0, y0+.19, z), G, .003), box(.06, .030, .040, (0, y0+.012, z), G, .003)]+[bolt((a, y0+.185, z+b), '-Y', .007, "SteelDark") for a in (-.042, .042) for b in (-.042, .042)]
    # eyewash: stay-open valve on the riser, arm through the bowl wall, twin nozzles with one cap flipped, drain back into the waste pipe
    B0 = y0-.345; ps += [sweep(fillet([(0, y0, .985), (0, B0, .985), (0, B0, 1.025)], .03, 5), .015, G, 16), box(.052, .056, .050, (0, y0-.085, .985), "Brass", .005, 3), cyl(.013, .030, (.020, y0-.085, .985), 'X', "Brass", .001, 6)]
    bowl = [(0, 0), (.040, 0), (.10, .012), (.145, .045), (.165, .090), (.172, .092), (.172, .097), (.160, .097), (.140, .052), (.097, .019), (0, .010)]
    ps += [lathe(bowl, (0, B0, .925), mat="Stainless", bv=.001, n=56, smooth=40), tube(.026, .017, .004, (0, B0-.04, .935), mat="SteelRaw", n=24), cyl(.016, .06, (0, B0-.04, .87), 'Z', "Stainless", .001, 16), cyl(.023, .020, (0, y0-.170, .985), 'Y', G, .002, 20)]
    ps += [sweep(fillet([(-.055, B0, 1.062), (-.055, B0, 1.022), (.055, B0, 1.022), (.055, B0, 1.062)], .015, 5), .010, G, 14)]
    for s_ in (-1, 1): ps += [lathe([(0, 0), (.013, 0), (.026, .016), (.028, .030), (.024, .036), (0, .037)], (s_*.055, B0, 1.058), mat="PlasticGrey", bv=.0015, n=24)]+([cyl(.030, .006, (s_*.055, B0, 1.095), 'Z', "PaintAccent", .002, 24)] if s_ < 0 else [cyl(.030, .006, (0, 0, 0), 'Z', "PaintAccent", .002, 24).rot(y=70).move(.092, B0, 1.075), box(.012, .010, .004, (.084, B0, 1.050), "PaintAccent", .001)])
    ps += [sweep([(.045, y0-.085, .985), (.135, y0-.085, .985)], .006, "SteelRaw", 10), poly(rr(.12, .14, .015), .004, 'X', (.133, y0-.110, 1.035), "PaintAccent", .0015), bolt((.139, y0-.085, .985), 'X', .006, "SteelRaw")]
    ps += [sweep(fillet([(0, B0-.04, .88), (0, B0-.04, .70), (0, y0-.055, .70), (0, y0-.055, .03)], .05, 7), .016, G, 14), lathe([(.0155, -.018), (.024, -.018), (.024, .018), (.0155, .018), (.0155, -.018)], (0, y0-.055, .40), mat=G, bv=.002, n=18), lathe([(0, 0), (.040, 0), (.040, .006), (.020, .016), (0, .016)], (0, y0-.055, .010), mat=G, bv=.001, n=24)]
    # treadle
    ps += [poly([(-.095, 0), (.095, 0), (.095, .15), (-.095, .15)], .006, 'Z', (.0, y0-.44, .055), "SteelRaw", .002).rot(x=-12, about=(0, y0-.30, .06))]+[box(.17, .008, .004, (0, y0-.42+.022*i, .055-.0045*(5-i)+.022), "SteelRaw", .001) for i in range(6)][:0]+[cyl(.006, .22, (-.11, y0-.29, .055), 'X', "SteelDark", .001, 12), box(.02, .03, .05, (-.11, y0-.29, .03), G, .003), box(.02, .03, .05, (.11, y0-.29, .03), G, .003), sweep([(.085, y0-.30, .06), (.085, y0-.085, .09), (.085, y0-.085, .975)], .004, "SteelRaw", 8)]
    ps += sign("g_eyewash", .20, (0, y0+.17, 1.36), True)[:0]+move(sign("g_eyewash", .22, (0, 0, 0), True), 0, y0-.034, 1.86)+[box(.03, .012, .06, (0, y0-.027, 1.86), "SteelRaw", .002)]
    return ex("SM_Lab_Shower", ps, col=[((0, .02, 1.18), (.14, .14, 2.36)), ((0, -.32, .98), (.36, .36, .24))])
def lamp_arm():
    """Ceiling-mounted examination lamp. Origin = ceiling plate; head hangs about 1.45 m below."""
    E = "PaintWhite"; ps = [lathe([(0, 0), (.150, 0), (.150, -.012), (.120, -.018), (.085, -.045), (.045, -.060), (0, -.060)], mat=E, bv=.003, n=48)]+ring([bolt((.132, 0, -.0145), '-Z', .009, "SteelDark")], 6)
    ps += [cyl(.030, .42, (0, 0, -.05), '-Z', E, .002, 28, slice=9), lathe([(.0, -.46), (.046, -.46), (.050, -.468), (.050, -.560), (.046, -.568), (0, -.568)], mat="PlasticGrey", bv=.002, n=36), tube(.052, .045, .012, (0, 0, -.52), mat="Stainless", bv=.001, n=36)]
    def arm(a, b, w0, w1, h_):                                                                             # tapered boxed arm with side recess and end joints
        a, b = Vector(a), Vector(b); L = (b-a).length; q = [poly([(0, -h_/2), (L, -h_/2*w1/w0), (L, h_/2*w1/w0), (0, h_/2)], w0, 'Y', (0, -w0/2, 0), E, .010, 3)]
        for s_ in (-1, 1): q.append(poly([(L*.16, -h_*.20), (L*.84, -h_*.17), (L*.84, h_*.17), (L*.16, h_*.20)], .003, 'Y', (0, s_*(w0/2+.0005)-.0015, 0), "PlasticGrey", .001))
        d = (b-a).normalized(); ry = -math.degrees(math.asin(d.z)); rz = math.degrees(math.atan2(d.y, d.x)); return move(rot(rot(q, y=ry), z=rz), *a)
    p1 = Vector((.62*math.cos(.5), .62*math.sin(.5), -.515)); ps += arm((0, 0, -.515), p1, .062, .046, .085)
    ps += [cyl(.044, .13, (p1.x, p1.y, -.455), '-Z', "PlasticGrey", .004, 32), tube(.046, .040, .008, (p1.x, p1.y, -.52), mat="Stainless", bv=.001, n=32)]
    q0 = p1+Vector((0, 0, -.10)); q1 = q0+Vector((-.56*math.cos(-.35)*.8, .56*math.sin(-.35)*.9-.10, -.42)); ps += arm(q0, q1, .046, .040, .070)
    ps += [cyl(.030, .075, (q0.x, q0.y-.0375, q0.z), 'Y', "PlasticGrey", .003, 28), cyl(.028, .075, (q1.x, q1.y-.0375, q1.z), 'Y', "PlasticGrey", .003, 28), cyl(.012, .30, (q1.x, q1.y, q1.z), '-Z', "Stainless", .001, 18), cyl(.020, .05, (q1.x, q1.y, q1.z-.05), '-Z', "PlasticGrey", .003, 24)]
    sp = [sweep([q0.lerp(q1, .10)+Vector((0, .030, .045)), q0.lerp(q1, .62)+Vector((0, .030, .040))], .010, "SteelRaw", 12)][:0]
    hc = Vector((q1.x, q1.y, q1.z-.42))
    # yoke and head: dished reflector with ring of lenses, rim, grip, cooling dome
    h = [sweep(fillet([(-.245, 0, 0), (-.245, 0, .13), (.245, 0, .13), (.245, 0, 0)], .07, 8), .011, "Stainless", 14), cyl(.024, .03, (0, 0, .115), 'Z', "Stainless", .003, 22)]
    for s_ in (-1, 1): h += [cyl(.026, .022, (s_*.232, 0, 0), 'X' if s_ > 0 else '-X', "PlasticBlack", .003, 24)]
    H2 = [lathe([(0, .085), (.06, .085), (.11, .070), (.195, .040), (.224, .010), (.224, -.018), (.214, -.026), (.206, -.026), (.206, -.012), (0, -.012)], mat=E, bv=.004, n=64, seg=3), lathe([(.190, -.024), (.216, -.024), (.216, -.034), (.190, -.034), (.190, -.024)], mat="Rubber", bv=.003, n=64)]
    H2 += [cyl(.203, .003, (0, 0, -.0155), 'Z', "PlasticBlack", 0, 48)]
    for r_, n in ((.150, 9), (.075, 5)): H2 += [q for i in range(n) for q in (lathe([(.030, 0), (.034, 0), (.034, -.009), (.030, -.009), (.030, 0)], (r_*math.cos(2*math.pi*i/n), r_*math.sin(2*math.pi*i/n), -.014), mat="SteelRaw", bv=.001, n=24), lathe([(0, 0), (.030, 0), (.028, -.004), (.016, -.008), (0, -.009)], (r_*math.cos(2*math.pi*i/n), r_*math.sin(2*math.pi*i/n), -.014), mat="EmisWhite", bv=.0008, n=20))]
    H2 += [cyl(.014, .09, (0, 0, -.012), '-Z', "PlasticGrey", .004, 20), lathe([(.0, 0), (.020, 0), (.022, -.01), (.018, -.05), (0, -.052)], (0, 0, -.052), mat="PlasticGrey", bv=.003, n=24)]+[box(.10, .010, .012, (.10*math.cos(a), .10*math.sin(a), .080), E, .002).rot(z=0) for a in ()]
    H2 += ring([box(.080, .006, .020, (.138, 0, .061), "PlasticGrey", .002).rot(y=19.5, about=(.138, 0, .061))], 14)+[q for q in dhandle(.16, (0, 0, 0), 'X', .045, .008)][:0]
    H2 += rot([sweep(fillet([(.222, -.10, -.002), (.262, -.10, -.002), (.262, .10, -.002), (.222, .10, -.002)], .03, 6), .008, "Stainless", 12)], z=90)
    h += rot(H2, x=16); ps += move(rot(h, z=25), *hc)
    ps += [wire([tuple(Vector((q1.x+.02, q1.y+.01, q1.z-.10))), tuple(Vector((q1.x+.05, q1.y+.05, q1.z-.20))), tuple(Vector((q1.x+.03, q1.y+.05, q1.z-.30))), tuple(Vector((hc.x+.01, hc.y+.03, hc.z+.075)))], .0045), wire([(.03, .02, -.46), (.10, .09, -.44), (.25, .16, -.455), (.42, .24, -.460), (.52, .28, -.47)], .006), wire([tuple(q0+Vector((0, .034, .03))), tuple(q0.lerp(q1, .4)+Vector((.02, .034, -.01))), tuple(q1+Vector((0, .034, .02)))], .005)]
    return ex("SM_Lab_LampArm", ps, col=None, meta=dict(lamp=[round(v, 3) for v in hc]))
def glassware():
    """Bench-top set on 0.62 x 0.34 m: beakers, flasks, graduated cylinder, retort stand with separating funnel. Slot Glass."""
    def shell(pr, t, at, n=36, sm=40):                                                                      # thin-walled vessel from an outer profile
        o = pr+[(max(0, r-t), z if i else z+t) for i, (r, z) in list(enumerate(pr))[::-1]]; o = [(r, z) for r, z in o]; o[-1] = (0, pr[0][1]+t); return lathe(o, at, mat="Glass", bv=0, n=n, smooth=sm, slice=9)
    ps = []; G = []
    def beaker(at, r, h): return [shell([(0, 0), (r*.92, 0), (r, r*.10), (r, h*.94), (r*1.06, h)], .0022, at)]
    def flask(at, r, h): return [shell([(0, 0), (r*.90, 0), (r, r*.10), (r*.97, r*.24), (r*.36, h*.70), (r*.30, h*.76), (r*.30, h*.96), (r*.38, h)], .0022, at)]
    def liquid(at, r, h, m="Lens", top=None): return [cyl(r, h, (at[0], at[1], at[2]+.0028), 'Z', m, .001, 30, r2=top)]
    ps += beaker((-.24, -.08, 0), .046, .125)+liquid((-.24, -.08, 0), .0425, .055, "PaintBlue")+beaker((-.13, -.11, 0), .032, .085)+beaker((-.265, .06, 0), .036, .10)
    ps += flask((-.13, .035, 0), .056, .165)+liquid((-.13, .035, 0), .0515, .040, "Lens", .0425)+flask((-.01, -.10, 0), .042, .125)
    ps += [shell([(0, .010), (.0165, .010), (.0175, .016), (.0175, .255), (.021, .262)], .0018, (.055, .055, 0), 24)]+[lathe([(0, 0), (.036, 0), (.036, .006), (.020, .011), (0, .011)], (.055, .055, 0), mat="PlasticGrey", bv=.001, n=6)]
    ps += [cyl(.0032, .19, (-.235, -.085, .012), 'Z', "Glass", 0, 10).rot(x=10, y=9, about=(-.235, -.085, .012))]
    # petri dishes, one with scale
    for i, (x, y) in enumerate(((.08, -.11), (.08, -.11), (.165, -.125))): z = .017*(i % 2) if i < 2 else 0; ps += [shell([(0, 0), (.044, 0), (.044, .014)], .0016, (x, y, z), 32)]
    ps += [crust([((.165, -.125, .006), .009, (0, 0, 1)), ((.182, -.118, .005), .006, (.6, .2, .8))], 2600, .0024, .0028), crust([((-.13, .035, .036), .012, (0, 0, 1)), ((-.108, .025, .034), .008, (.5, -.3, .8))], 2600, .0028, .003)]
    # retort stand with boss, ring clamp and separating funnel
    ps += [box(.13, .19, .014, (.235, .06, .007), "PaintDark", .004, 3), cyl(.006, .46, (.235, .13, .010), 'Z', "Stainless", .001, 14, slice=9), box(.026, .032, .026, (.235, .124, .335), "SteelRaw", .003), cyl(.004, .034, (.235, .140, .335), 'Y', "SteelRaw", 0, 8), box(.022, .004, .008, (.235, .175, .335), "SteelRaw", .001), sweep([(.235, .11, .335), (.235, .068, .335)], .004, "SteelRaw", 8), sweep([(.235+.034*math.cos(a), .034+.034*math.sin(a), .335) for a in np.linspace(0, 2*math.pi, 29)], .0035, "SteelRaw", 8, caps=False)]
    ps += [lathe([(.0045, .165), (.007, .165), (.007, .232), (.022, .285), (.040, .325), (.043, .350), (.036, .382), (.013, .402), (.012, .425), (.0095, .425), (.0105, .400), (.034, .380), (.041, .350), (.038, .326), (.020, .287), (.0045, .234), (.0045, .165)], (.235, .034, 0), mat="Glass", bv=0, n=32, smooth=40, slice=9), lathe([(0, .240), (.004, .240), (.0195, .288), (.034, .318), (0, .318)], (.235, .034, 0), mat="PaintAccent", bv=0, n=28, slice=9), cyl(.0055, .034, (.218, .034, .222), 'X', "PlasticGrey", .001, 12), box(.004, .024, .010, (.254, .034, .222), "PlasticGrey", .002), lathe([(0, 0), (.0125, 0), (.015, .012), (.010, .020), (.013, .034), (0, .036)], (.235, .034, .421), mat="PlasticGrey", bv=.001, n=20)]
    ps += beaker((.235, .034, .014), .030, .080)+liquid((.235, .034, .014), .0268, .012, "PaintAccent")
    return ex("SM_Lab_Glassware", ps, col=None, nanite=False)
def pv_lamp():
    L = [((1.0, -1.6, -2.3), 45, (1, .95, .88), .6), ((-1.4, -.6, -1.2), 18, (.7, .85, 1), .6)]
    show("lamparm", (.9, -1.9, -1.9), (.15, .05, -.82), [REG["SM_Lab_LampArm"]], 68, floor=False, lights=L, ambient=.3); show("lamparm_head", (.55, -.75, -1.95), (.12, .0, -1.45), [REG["SM_Lab_LampArm"]], 50, floor=False, lights=L, ambient=.3)
def pv(n, tag, cam, tgt, fov=50, fig=None, extra=(), **kw):
    def f():
        o = [REG["SM_Lab_"+n]]; show(tag, cam, tgt, o+([scale_figure(*fig)] if fig else []), fov, **kw)
        for t2, c2, g2, f2 in extra: show(t2, c2, g2, o, f2)
    return f

def pv_room():
    g = lambda n: REG["SM_Lab_"+n]; O = []; P = lambda n, *a: O.append(inst(g(n), *a)); L = []
    for ix in range(4):
        for iy in range(3):
            x, y = -3.75+2.5*ix, -2.5+2.5*iy; P("FloorDrain" if (ix, iy) == (1, 1) else "Floor", x, y); dark = (ix, iy) in ((3, 2), (1, 0)); P("CeilDark" if dark else "Ceil", x, y, 3.7, 0)
            if not dark: L.append(((x-.625, y, 3.62), 42, (.93, .97, 1.0), .9))
    for ix in range(4): P("WallB" if ix == 1 else "WallA", -3.75+2.5*ix, 3.75)
    for iy in range(3): P("WallA" if iy != 1 else "WallB", 5.0, -2.5+2.5*iy, 0, -90)
    for iy in range(3): P("WallGlass", -5.0, -2.5+2.5*iy, 0, 90); P("PartitionGlass", -5.0, -2.5+2.5*iy, 0, 90)
    P("Column", 1.4, 1.2); P("Isolator", -1.5, 1.7, 0, 0); P("IsolatorGlass", -1.5, 1.7, 0, 0); P("Tank", 3.6, 2.4); P("TankGlass", 3.6, 2.4); P("TankBroken", 3.3, -.4, 0, -50)
    P("Bench", -3.6, 3.2); P("Stool", -3.4, 2.3); P("Cart", .55, .3, 0, 25); P("GasRack", 1.3, 3.35); P("CoreRack", 4.45, 1.0, 0, -90); P("LampArm", -1.4, .5, 3.7); P("Shower", -4.55, .2, 0, 90)
    show("room", (-3.1, -3.2, 1.65), (.9, 1.6, 1.35), O, 82, lights=L, ambient=.03, floor=False, samples=64, res=(1600, 900)); show("room_b", (.4, -2.6, 1.65), (-1.6, 3.0, 1.25), O, 78, lights=L, ambient=.03, floor=False, samples=64, res=(1600, 900))
    for o in O: bpy.data.objects.remove(o)

# =============================================================== registry
KIT = {"SM_Lab_Isolator": (isolator, pv_isolator), "SM_Lab_Tank": (tank, pv_tank), "SM_Lab_TankBroken": (tank_broken, pv_tankb), "SM_Lab_TankT05": (lambda: tank_var("T05"), pv_tankv("T05")), "SM_Lab_TankT06": (lambda: tank_var("T06"), pv_tankv("T06")),
       "SM_Lab_WallA": (wall_a, pv_wall("WallA", "walla")), "SM_Lab_WallB": (wall_b, pv_wall("WallB", "wallb")), "SM_Lab_WallGlass": (wall_glass, pv_wall("WallGlass", "wallglass")), "SM_Lab_Column": (column, pv_col),
       "SM_Lab_Ceil": (ceil, pv_ceil("Ceil", "ceil")), "SM_Lab_CeilDark": (ceil_dark, pv_ceil("CeilDark", "ceildark")), "SM_Lab_Floor": (floor, pv_floor("Floor", "floor")), "SM_Lab_FloorDrain": (floor_drain, pv_floor("FloorDrain", "floordrain")),
       "SM_Lab_Bench": (bench, pv("Bench", "bench", (.6, -2.7, 1.65), (0, 0, .92), 72, (-1.6, -.2), (("bench_close", (-.2, -1.0, 1.5), (-.35, .1, .95), 65),))),
       "SM_Lab_Spectrometer": (spectrometer, pv("Spectrometer", "spectrometer", (-.55, -1.0, .75), (0, 0, .27), 60)), "SM_Lab_Centrifuge": (centrifuge, pv("Centrifuge", "centrifuge", (-.5, -1.0, .85), (0, .05, .37), 64)),
       "SM_Lab_Cart": (cart, pv("Cart", "cart", (-1.0, -1.6, 1.45), (0, 0, .52), 60, (-.95, .5))), "SM_Lab_GasRack": (gas_rack, pv("GasRack", "gasrack", (1.0, -2.7, 1.6), (-.1, 0, .92), 56, (-1.05, .1), res=(1000, 1100), extra=(("gasrack_close", (.25, -.95, 1.65), (-.05, 0, 1.45), 55),))),
       "SM_Lab_Stool": (stool, pv("Stool", "stool", (.8, -1.3, 1.10), (0, 0, .34), 46)), "SM_Lab_CoreRack": (core_rack, pv("CoreRack", "corerack", (-1.1, -2.9, 1.65), (.1, 0, 1.0), 56, (1.05, .1), res=(1000, 1100), extra=(("corerack_close", (-.35, -1.0, 1.35), (-.02, -.1, 1.0), 55),))),
       "SM_Lab_Shower": (shower, pv("Shower", "shower", (1.4, -3.0, 1.6), (-.2, -.2, 1.27), 58, (-.9, -.1), res=(1000, 1100), extra=(("shower_close", (.55, -1.05, 1.4), (0, -.2, .98), 50),))), "SM_Lab_LampArm": (lamp_arm, pv_lamp),
       "SM_Lab_Glassware": (glassware, pv("Glassware", "glassware", (-.25, -.80, .46), (0, 0, .19), 54))}
if __name__ == "__main__":
    av = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    nopv = "nopv" in av; names = [a if a.startswith("SM_") else "SM_Lab_"+a for a in av if a not in ("nopv", "prof", "room")] or list(KIT)
    for n in names: random.seed(1); seed(sum(map(ord, n))); KIT[n][0]()
    if "prof" in av: [print(f"{v:8d} {_num[k]:4d}  {k}") for k, v in _cnt.most_common(28)]
    if "room" in av: pv_room(); nopv = True
    if not nopv:
        for n in names:
            if KIT[n][1]: KIT[n][1]()
