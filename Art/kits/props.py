"""Props kit: lights, tools and storage, debris and loose cables.
Run: python Tools/bl.py Art/kits/props.py [asset names | group names | view=<assembled view>]
Free-standing: origin at floor centre, front faces -Y. Wall-mounted: back at y = 0, origin at the centre of the back.
Hanging lights: origin at the mounting point, body goes down."""
import sys, zlib
from hs import *
from mathutils import noise
import hs
reset(23)

ASSETS, VIEWS = {}, {}
def asset(name, cam=(.9, -1.5, .9), target=(0, 0, .3), fov=40, **kw):
    """Register a builder. The builder returns (parts, collision boxes)."""
    def deco(f): ASSETS[name] = (f, dict(cam=cam, target=target, fov=fov, **kw)); return f
    return deco

# ------------------------------------------------------------------ toolkit corrections (this process only)
def fillet(pts, r, n=8):
    """Round polyline corners. hs.fillet relies on Vector.slerp, which returns unit-length vectors, so arcs of
    radius r come out with radius 1 m; this version keeps the arc radius."""
    P = [Vector(p) for p in pts]; out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a-b), (c-b); lu, lv = u.length, v.length; u.normalize(); v.normalize(); ang = u.angle(v, math.pi)
        if ang > math.pi-.01 or ang < .02: out.append(b); continue
        d = min(r/math.tan(ang/2), lu*.49, lv*.49); rr_ = d*math.tan(ang/2); ctr = b+(u+v).normalized()*(rr_/math.sin(ang/2))
        s, e = (b+u*d-ctr), (b+v*d-ctr); ax = s.cross(e).normalized(); tot = s.angle(e)
        for i in range(n+1): out.append(ctr+Matrix.Rotation(tot*i/n, 3, ax) @ s)
    out.append(P[-1]); return out
hs.fillet = fillet
_fp0 = hs._finish_part
POST = {}                                                                                                 # name -> function on the finished vertices of a part whose mesh carries that name as "post"
def _finish_part(p, slot_i, pid):
    """Small solids have vertices only on their edges, so the wear mask would strip all their paint: cap it by size."""
    c = np.empty(len(p.me.vertices)*3, np.float32); p.me.vertices.foreach_get("co", c); c = c.reshape(-1, 3); q = sorted((c.max(0)-c.min(0))*p.M.median_scale); d = q[1]
    p = p.copy()                                                                                          # triangle budget: tiny bevels need one segment, tiny parts need no slicing
    if not p.raw:
        if p.bv <= (.0016 if LOD == 1 else .0035): p.seg = 1
        if LOD < 1 and q[2] < .06: p.bv, p.slice = (0 if p.bv < .0012 else p.bv), 9
        if d < .10 and q[2] < .32: p.slice = 9
        elif q[2] > .55 and not p.me.get("post"): p.slice = max(p.slice, .26)
    me = _fp0(p, slot_i, pid)
    if not p.raw:                                                                                         # clamped bevels leave zero-area slivers
        bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.dissolve_degenerate(bm, dist=2e-5, edges=bm.edges[:]); bm.to_mesh(me); bm.free()
    if d > .03 and not p.raw:                                                                             # rims and frames: use the mean face width instead of the overall size
        bm = bmesh.new(); bm.from_mesh(p.me); th = math.radians(p.smooth); E = sum(e.calc_length() for e in bm.edges if len(e.link_faces) == 2 and abs(e.calc_face_angle_signed(0)) > th)
        if E > 1e-6: d = min(d, 2.6*sum(f.calc_area() for f in bm.faces)/E*p.M.median_scale)
        bm.free()
    cap = min(.88, .54+max(0, d-.015)*1.2)
    if p.mat in ("SteelGalv", "Stainless", "SteelRaw", "Brass", "Copper", "Foil"): cap = min(cap, .66)
    cap = min(cap, p.me.get("wcap", 1))
    if p.raw and p.uv is True: cap = .35
    if p.mat in ("Concrete", "Rock", "Paper", "Foil", "Growth", "Rust"): cap = min(cap, .35)
    if p.mat in ("Lens", "Glass", "Rubber", "Fabric", "Paper", "PlasticBlack") or p.mat.startswith("Emis"): cap = min(cap, .5)
    if cap < 1:
        w = np.empty(len(me.vertices), np.float32); a = me.attributes["wear"].data; a.foreach_get("value", w); a.foreach_set("value", np.minimum(w, cap))
    if p.me.get("post"): v = np.empty(len(me.vertices)*3, np.float32); me.vertices.foreach_get("co", v); me.vertices.foreach_set("co", POST[p.me["post"]](v.reshape(-1, 3).astype(float)).astype(np.float32).ravel()); me.update()
    return me
hs._finish_part = _finish_part
def calm(part, c):
    """Limit the paint-wear mask of one part."""
    part.me["wcap"] = c; return part
LOD = 1.0                                                                                                 # < 1 while building loaded furniture: small round parts get fewer sides
_lathe0, _sweep0 = hs.lathe, hs.sweep
def lathe(profile, at=(0, 0, 0), axis='Z', mat="PaintGrey", bv=.004, n=48, seg=2, slice=.2, smooth=None):
    if LOD < 1:
        r = max(abs(a) for a, _ in profile); n = max(10 if r < .012 else 14, int(n*LOD)); bv, seg = (0 if bv <= .0011 else bv), 1
    return _lathe0(profile, at, axis, mat, bv, n, seg, slice, smooth)
def sweep(pts, r, mat="SteelRaw", n=16, radii=None, caps=True):
    pts = list(pts)
    if LOD < 1:
        n = max(5, int(n*LOD))
        if radii is None and len(pts) > 24 and caps and r < .007: pts = pts[:-1:2]+[pts[-1]]
    return _sweep0(pts, r, mat, n, radii, caps)
hs.lathe, hs.sweep = lathe, sweep

# ------------------------------------------------------------------ local helpers
def bounds(parts):
    lo, hi = Vector((1e9,)*3), Vector((-1e9,)*3)
    for p in flat(parts):
        for v in p.me.vertices:
            c = p.M @ v.co
            for k in range(3): lo[k] = min(lo[k], c[k]); hi[k] = max(hi[k], c[k])
    return lo, hi
def ground(parts, z=0.0):
    """Drop a group so that its lowest vertex touches z."""
    ps = flat(parts); return move(ps, z=z-bounds(ps)[0].z)
def place(parts, at=(0, 0, 0), d=(0, 0, 1), spin=0):
    """Point local +Z along d, then translate."""
    m = Matrix.Translation(at) @ Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4() @ Matrix.Rotation(math.radians(spin), 4, 'Z')
    ps = flat(parts)
    for p in ps: p.M = m @ p.M
    return ps
def deform(part, f):
    part.me = part.me.copy()
    for v in part.me.vertices: v.co = f(v.co.copy())
    part.me.update(); return part
def bake(part):
    """Apply the transform to the mesh so that later deforms work in object space."""
    part.me = part.me.copy(); part.me.transform(part.M); part.M = Matrix.Identity(4); return part

def rr(w, h, r, c=(0, 0), n=4):
    """Rounded rectangle outline (CCW)."""
    o = []; r = min(r, w*.499, h*.499)
    for sx, sy, a0 in ((1, -1, -90), (1, 1, 0), (-1, 1, 90), (-1, -1, 180)):
        for i in range(n+1):
            a = math.radians(a0+90*i/n); o.append((c[0]+sx*(w/2-r)+r*math.cos(a), c[1]+sy*(h/2-r)+r*math.sin(a)))
    return o
def vslot(w, h, c=(0, 0), n=16):
    """Upright stadium outline."""
    return [(c[0]-b, c[1]+a) for a, b in slot(h, w, n=n)]

def loft(loops, mat="PaintGrey", bv=.003, seg=2, caps=(True, True), smooth=32, slice=.12):
    """Skin a list of closed 3D loops with equal point counts."""
    bm = bmesh.new(); V = [[bm.verts.new(p) for p in l] for l in loops]; n = len(V[0])
    for a, b in zip(V, V[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i+1) % n], b[(i+1) % n], b[i]))
    if caps[0]: bm.faces.new(V[0][::-1])
    if caps[1]: bm.faces.new(V[-1])
    return Part(hs._me(bm), mat, bv, seg, slice=slice, smooth=smooth)
def zloft(secs, mat, bv=.003, r=.03, n=4, **k):
    """Rounded-box loft along Z: secs = [(z, w, d[, r[, cx, cy]])]."""
    L = []
    for s in secs:
        z, w, d = s[:3]; q = s[3] if len(s) > 3 else r; c = s[4:6] if len(s) > 4 else (0, 0)
        L.append([(a, b, z) for a, b in rr(w, d, q, c, n)])
    return loft(L, mat, bv, **k)

def sheet(f, nu, nv, t=.0015, mat="PaintGrey"):
    """Bent sheet metal: f(u, v) -> point for u, v in 0..1, thickness t along the surface normal."""
    P = [[Vector(f(i/nu, j/nv)) for j in range(nv+1)] for i in range(nu+1)]; bm = bmesh.new(); A, B = [], []
    for i in range(nu+1):
        a, b = [], []
        for j in range(nv+1):
            du = P[min(i+1, nu)][j]-P[max(i-1, 0)][j]; dv = P[i][min(j+1, nv)]-P[i][max(j-1, 0)]; n = du.cross(dv)
            n = n.normalized() if n.length > 1e-9 else Vector((0, 0, 1))
            a.append(bm.verts.new(P[i][j]+n*t/2)); b.append(bm.verts.new(P[i][j]-n*t/2))
        A.append(a); B.append(b)
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((A[i][j], A[i+1][j], A[i+1][j+1], A[i][j+1])); bm.faces.new((B[i][j], B[i][j+1], B[i+1][j+1], B[i+1][j]))
    for i in range(nu):
        bm.faces.new((A[i][0], B[i][0], B[i+1][0], A[i+1][0])); bm.faces.new((A[i][nv], A[i+1][nv], B[i+1][nv], B[i][nv]))
    for j in range(nv):
        bm.faces.new((A[0][j], A[0][j+1], B[0][j+1], B[0][j])); bm.faces.new((A[nu][j], B[nu][j], B[nu][j+1], A[nu][j+1]))
    return Part(hs._me(bm), mat, 0, raw=True, smooth=40)

def chunk(sx, sy, sz, mat="Concrete", cuts=7, rough=.012, sub=3, keep_top=True, pebbles=0):
    """Broken slab piece: a box trimmed by random planes (wide side down), fractured faces roughened, cast faces kept flat."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = Vector((v.co.x*sx, v.co.y*sy, v.co.z*sz))
    s = min(sx, sy)
    for i in range(cuts):
        a = 2*math.pi*(i+R(-.35, .35))/cuts; no = Vector((math.cos(a), math.sin(a), R(-.10, .60))).normalized()
        co = Vector((math.cos(a)*sx*R(.26, .47), math.sin(a)*sy*R(.26, .47), 0))
        r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], plane_co=co, plane_no=no, clear_outer=True)
        e = [g for g in r["geom_cut"] if isinstance(g, bmesh.types.BMEdge)]
        if e: bmesh.ops.edgeloop_fill(bm, edges=e)
    if sub:                                                                                               # refine the fracture faces down to `sub` metres, leave cast faces coarse
        cast_f = lambda f: keep_top and abs(f.normal.z) > .985
        for _ in range(9):
            bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3]); bm.normal_update(); E = [e for e in bm.edges if e.calc_length() > sub and any(not cast_f(f) for f in e.link_faces)]
            if not E: break
            bmesh.ops.subdivide_edges(bm, edges=E, cuts=1)
        bmesh.ops.triangulate(bm, faces=bm.faces[:])
    off = Vector((R(0, 50), R(0, 50), R(0, 50))); bm.normal_update(); mv = []; pb = []; k = 1/max(s, .02)
    for v in bm.verts:
        cast = keep_top and abs(abs(v.normal.z)-1) < .02; q = v.co*k+off
        d = .70*noise.noise(q*2.4)+.42*noise.noise(q*6)-.42*abs(noise.noise(q*11))+.26*noise.noise(q*21); mv.append((v, v.normal*(0 if cast else d*rough)))
        if pebbles and not cast and abs(v.normal.z) < .8: pb.append((v.co.copy(), v.normal.copy()))
    flat_ = {f for f in bm.faces if keep_top and abs(f.normal.z) > .985}; fv = {v for f in flat_ for v in f.verts}
    for v, d in mv: v.co += Vector((d.x, d.y, 0)) if v in fv else d
    if flat_: bmesh.ops.dissolve_limit(bm, angle_limit=.02, verts=list(fv), edges=list({e for f in flat_ for e in f.edges if all(g in flat_ for g in e.link_faces)})); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    p = Part(hs._me(bm), mat, 0, raw=True, smooth=40)
    if not pebbles: return p
    out = [p]; rk = [pb[int(R(0, len(pb)-.01))] for _ in range(pebbles)] if pb else []                       # exposed aggregate
    for c, n in rk:
        g = bmesh.new(); bmesh.ops.create_icosphere(g, subdivisions=1, radius=R(.006, .014)); st = Vector((R(.7, 1.2), R(.7, 1.2), R(.6, 1)))
        for v in g.verts: v.co = Vector((v.co.x*st.x, v.co.y*st.y, v.co.z*st.z))
        out.append(Part(hs._me(g), "Rock", 0, raw=True, smooth=70).move(*(c-n*.004)))
    return out

_sj = None
def csign(name, w, r, at=(0, 0, 0), a0=-90, n=16, tilt=0):
    """Printed label wrapped on an upright cylinder of radius r (axis through at, centred on angle a0)."""
    global _sj
    if _sj is None: _sj = {k["id"]: k for k in json.load(open(os.path.join(ROOT, "Art", "lib", "signs.json"), encoding="utf-8"))["signs"]}
    x, y, sw, sh = _sj[name]["rect"]; S = 4096; h = w*sh/sw; bm = bmesh.new(); uv = bm.loops.layers.uv.new("UVMap"); c = []
    for i in range(n+1):
        t = i/n; a = math.radians(a0)+(t-.5)*w/r
        c.append([(bm.verts.new((r*math.cos(a), r*math.sin(a), s*h/2)), ((x+t*sw)/S, 1-(y+(.5-s/2)*sh)/S)) for s in (-1, 1)])
    for p, q in zip(c, c[1:]):
        f = bm.faces.new([k[0] for k in (p[0], q[0], q[1], p[1])])
        for l, k in zip(f.loops, (p[0], q[0], q[1], p[1])): l[uv].uv = k[1]
    me = bpy.data.meshes.new("cs"); bm.to_mesh(me); bm.free(); return Part(me, "Sign", 0, raw=True, uv="keep").move(*at)

def wire(pts, r=.003, mat="SteelGalv", bend=.012, n=8): return sweep(fillet(pts, bend, 5) if bend else [Vector(p) for p in pts], r, mat, n)
def loop_wire(outline, r, mat, axis='Z', at=(0, 0, 0), n=8):
    """Closed wire following a 2D outline."""
    m = {'Z': lambda a, b: (a, b, 0), 'Y': lambda a, b: (a, 0, b), 'X': lambda a, b: (0, a, b)}[axis]; P = [m(a, b) for a, b in outline]
    return sweep(P+[P[0], P[1]], r, mat, n, caps=False).move(*at)
def spiral(r, h, turns, wr, mat="Rubber", n=8, seg=14):
    m = int(turns*seg); return sweep([(r*math.cos(2*math.pi*i/seg), r*math.sin(2*math.pi*i/seg), h*i/m) for i in range(m+1)], wr, mat, n)
def coil_cord(pts, r, wr, pitch, mat="Rubber", n=6, seg=10):
    """Helical phone / tool cord wound around a control curve."""
    P = curve(pts, 24); L = [0]
    for a, b in zip(P, P[1:]): L.append(L[-1]+(b-a).length)
    arr = np.array([p[:] for p in P]); m = int(L[-1]/pitch*seg); s = np.linspace(0, L[-1], m)
    Q = [Vector(q) for q in np.stack([np.interp(s, L, arr[:, k]) for k in range(3)], 1)]; o = []; nr = None
    for i, q in enumerate(Q):
        t = (Q[min(i+1, m-1)]-Q[max(i-1, 0)]).normalized()
        if nr is None: nr = t.cross(Vector((0, 0, 1)) if abs(t.z) < .9 else Vector((1, 0, 0))).normalized()
        nr = (nr-t*nr.dot(t)).normalized(); b = t.cross(nr); a = 2*math.pi*i/seg; k = min(1, i/seg, (m-1-i)/seg)
        o.append(q+(nr*math.cos(a)+b*math.sin(a))*r*k)
    return sweep(o, wr, mat, n)
_link = {}
def chain(pts, wr=.003, mat="SteelGalv"):
    """Welded link chain along a polyline of control points."""
    L, W = wr*9.5, wr*5.4; key = "l"
    if key not in _link or _link[key].name not in bpy.data.meshes:
        o = slot(9.5-1, 5.4-1, n=5); P = [(0, a, b) for a, b in o]; _link[key] = sweep(P+[P[0], P[1]], 1.0, mat, 6, caps=False).me
    P = [Vector(p) for p in pts]; D = [0]
    for a, b in zip(P, P[1:]): D.append(D[-1]+(b-a).length)
    pitch = L-2.05*wr; m = max(1, int(D[-1]/pitch)); arr = np.array([p[:] for p in P]); ps = []
    q = [Vector([np.interp((i)*D[-1]/m, D, arr[:, k]) for k in range(3)]) for i in range(m+1)]
    for i in range(m):
        c = (q[i]+q[i+1])/2; d = (q[i+1]-q[i]).normalized(); p = Part(_link[key], mat, 0, raw=True, smooth=60)
        p.M = Matrix.Translation(c) @ Vector((0, 1, 0)).rotation_difference(d).to_matrix().to_4x4() @ Matrix.Rotation(math.pi/2*(i % 2)+.25, 4, 'Y') @ Matrix.Scale(wr, 4); ps.append(p)
    return ps
def fcurve(pts, r, n=10):
    """Cable path lying on the floor: smooth curve that never dips under z = r."""
    return [Vector((p.x, p.y, max(r, p.z))) for p in curve(pts, n)]
def catenary(a, b, sag, n=16):
    a, b = Vector(a), Vector(b); return [a.lerp(b, i/n)+Vector((0, 0, -sag*4*(i/n)*(1-i/n))) for i in range(n+1)]
def gland(at, d=(0, 0, 1), r=.011, mat="Brass"):
    """Cable gland: hex body, dome nut, short rubber boot; base at `at`, pointing along d."""
    hx = circle(r*1.7, n=6); return place([poly(hx, r*.9, 'Z', (0, 0, 0), mat, r*.08, 1, smooth=28), lathe([(0, 0), (r*1.45, 0), (r*1.45, r*.8), (r*1.05, r*1.5), (0, r*1.5)], (0, 0, r*.9), 'Z', mat, r*.07, 16)], at, d)
def screw(at, axis='-Y', r=.005, mat="SteelRaw"):
    """Pan-head slotted screw."""
    p = lathe([(0, 0), (r, 0), (r*.95, r*.35), (r*.55, r*.6), (0, r*.65)], mat=mat, bv=0, n=12); q = box(r*1.7, r*.28, r*.12, (0, 0, r*.62), "SteelDark", 0)
    A = hs._axis(axis) @ Matrix.Rotation(R(0, 3), 4, 'Z')
    for k in (p, q): k.M = A @ k.M
    p.raw = True; return move([p, q], *at)
def screws(pts, axis='-Y', r=.005, mat="SteelRaw"): return [screw(p, axis, r, mat) for p in pts]
def castor(r=.05, swivel=0, brake=False, w=.032):
    """Swivel castor, top plate at z = 0, wheel below."""
    H = r*2+.045; ps = [box(.085, .075, .006, (0, 0, -.003), "SteelGalv", .0015)]+bolts([(x, y, -.006) for x in (-.032, .032) for y in (-.027, .027)], '-Z', .005)
    f = [cyl(.026, .016, (0, 0, -.022), 'Z', "SteelGalv", .003, 20)]; zc = -H+r; off = .028
    for s in (-1, 1): f.append(poly([(-.030, -.020), (.030, -.020), (off+.016, zc-.010), (off-.014, zc-.014)][::-1], .004, 'X', (s*(w/2+.005)-.002, 0, 0), "SteelGalv", .001))
    f.append(box(w+.014, .062, .005, (0, 0, -.0225), "SteelGalv", .001))
    f += [lathe([(0, -w/2), (r*.62, -w/2), (r*.62, w/2), (0, w/2)], (0, off, zc), 'X', "PlasticGrey", .003, 24), lathe([(r*.60, -w/2), (r*.90, -w/2), (r, -w*.30), (r, w*.30), (r*.90, w/2), (r*.60, w/2), (r*.60, -w/2)], (0, off, zc), 'X', "Rubber", .002, 32),
          cyl(.006, w+.030, (-(w+.030)/2, off, zc), 'X', "SteelDark", .001, 10), cyl(.013, w+.004, (-(w+.004)/2, off, zc), 'X', "SteelDark", .001, 14)]
    if brake: f.append(box(w+.004, .045, .008, (0, -.030, zc+r*.62), "PaintRed", .002, rot=(28, 0, 0)))
    return ps+rot(f, z=swivel)
def figure(x=0, y=0):
    """1.75 m scale figure, preview only."""
    m = bpy.data.materials.get("_fig") or bpy.data.materials.new("_fig"); m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs["Base Color"].default_value = (.35, .12, .10, 1); o = []
    for r, z0, z1 in ((.22, 0, 1.50), (.11, 1.48, 1.75)):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=(x, y, 0), segments=24, ring_count=16); b = bpy.context.object; b.data.materials.append(m)
        for v in b.data.vertices: v.co.z += (z1-r) if v.co.z > 0 else (z0+r)
        o.append(b)
    return o

# ------------------------------------------------------------------ hand tools (lie flat on z = 0 along X unless noted)
def t_spanner(L=.22, s=.017, mat="SteelRaw"):
    """Combination spanner: open jaw at +X, ring at -X."""
    t = s*.42; Ro = s*1.08; a15 = math.radians(15); hw = s*.5; o = []; N = 20; a0 = math.asin(hw/Ro)
    for i in range(N+1): a = a0+(2*math.pi-2*a0)*i/N; o.append((Ro*math.cos(a), Ro*math.sin(a)))
    o += [(-hw*.35, -hw), (-hw*.85, -hw*.45), (-hw*.85, hw*.45), (-hw*.35, hw)]
    ca, sa = math.cos(a15), math.sin(a15); o = [(L/2-Ro+x*ca-y*sa, x*sa+y*ca) for x, y in o]
    x0, x1 = -L/2+s*1.1, L/2-Ro*1.75; w0, w1 = s*.30, s*.40
    return [poly(o, t, 'Z', (0, 0, 0), mat, t*.14, 2), poly([(x0, -w0), (x1, -w1), (x1, w1), (x0, w0)], t*.72, 'Z', (0, 0, t*.14), mat, t*.16),
            poly([(x0+L*.12, -w0*.45), (x1-L*.08, -w1*.45), (x1-L*.08, w1*.45), (x0+L*.12, w0*.45)], t*.84, 'Z', (0, 0, t*.08), mat, t*.05, 1),
            lathe([(s*.53, 0), (s*.86, 0), (s*.86, t*1.15), (s*.53, t*1.15), (s*.53, 0)], (-L/2+s*.86, 0, 0), 'Z', mat, t*.12, 12)]
def t_driver(L=.22, r=.014, mat="PaintAccent", flat_tip=True):
    """Screwdriver, handle at -X."""
    hl = L*.42; o = [(r*(1-.10*(i % 2))*math.cos(2*math.pi*i/16), r*(1-.10*(i % 2))*math.sin(2*math.pi*i/16)) for i in range(16)]
    L0 = [[(x*k, y*k, z) for x, y in o] for z, k in ((0, .55), (hl*.05, .85), (hl*.14, 1), (hl*.68, 1), (hl*.80, .72), (hl*.90, .72), (hl, .88))]
    ps = [loft(L0, mat, .0012, 1, smooth=50), cyl(r*.30, L-hl, (0, 0, hl), 'Z', "SteelRaw", 0, 10), cyl(r*.55, hl*.06, (0, 0, hl), 'Z', "SteelRaw", .0005, 12)]
    if flat_tip: ps.append(poly([(-r*.30, 0), (r*.30, 0), (r*.46, L*.05), (r*.46, L*.075), (-r*.46, L*.075), (-r*.46, L*.05)], r*.16, 'Y', (0, -r*.08, L-L*.06), "SteelDark", .0002, 1))
    return move(place(ps, (-L/2, 0, 0), (1, 0, 0)), z=r)
def t_hammer(L=.32):
    """Ball-pein hammer, head at +X, face towards -Y."""
    hz = .017; hd = [lathe([(0, -.052), (.0135, -.052), (.0165, -.048), (.0165, -.030), (.0120, -.022), (.0130, .012), (.0105, .020), (.0135, .030), (.0140, .040), (.0115, .049), (.0065, .054), (0, .0555)], (L/2-.018, 0, hz), 'Y', "SteelRaw", .0008, 24)]
    hl = L-.02; S = []
    for x, w, h in ((-L/2, .012, .010), (-L/2+.004, .015, .0125), (-L/2+.03, .0150, .0125), (-L/2+hl*.35, .0125, .0100), (-L/2+hl*.7, .0095, .0080), (L/2-.004, .0095, .0085)): S.append([(x, a, hz+b) for a, b in circle(1, n=12)] if False else [(x, w*math.cos(k*math.pi/6), hz+h*math.sin(k*math.pi/6)) for k in range(12)])
    return hd+[loft(S[:4], "Rubber", .001, 1), loft(S[3:], "PaintAccent", .0006, 1)]
def t_pliers(L=.19, open_=14):
    """Combination pliers, jaws at +X."""
    ps = []
    for s in (-1, 1):
        jaw = [(-.012, -.010), (.012, -.011), (.030, -.0085), (.052, -.0045), (.052, 0), (.012, 0), (.004, .006), (-.010, .010)]
        h = [poly(jaw if s > 0 else [(a, -b) for a, b in jaw][::-1], .009, 'Z', (0, 0, .001), "SteelDark", .0012)]
        q = [(-.008, s*.006, .0055), (-.03, s*.014, .0055), (-.07, s*.019, .0055), (-(L-.055), s*.014, .0055)]; h.append(sweep(curve(q, 6), .0058, "Rubber", 10, radii=None))
        ps += rot(h, z=s*open_*.5)
    ps.append(cyl(.0085, .013, (0, 0, -.001), 'Z', "SteelRaw", .0012, 18)); return ground(move(ps, L/2-.052))
def t_adjustable(L=.25):
    t = .011; k = L/.25
    body = [(-.118, -.008), (.060, -.0115), (.078, -.028), (.108, -.030), (.122, -.022), (.122, -.013), (.092, -.011), (.092, .016), (.080, .024), (.062, .017), (.050, .0115), (-.118, .0095), (-.125, .001)]
    ps = [poly([(a*k, b*k) for a, b in body], t*k, 'Z', (0, 0, 0), "SteelRaw", .0018), poly([(a*k, b*k) for a, b in [(.0935, -.004), (.122, -.004), (.124, .004), (.112, .017), (.0935, .021)]], t*.86*k, 'Z', (0, 0, t*.07*k), "SteelRaw", .0014),
          poly([(a*k, b*k) for a, b in [(-.09, -.0035), (.035, -.0050), (.035, .0050), (-.09, .0045)]], .0012, 'Z', (0, 0, t*k-.0002), "PaintDark", .0004, 1), cyl(.0062*k, .018*k, (.074*k, .004*k, t*.5*k), 'X', "SteelDark", .0006, 14)]
    ps.append(tube(.0085*k, .0045*k, t*k, (-.112*k, .0005, 0), 'Z', "SteelRaw", .001, 16)); return ps
def t_pipewrench(L=.60, mat="PaintAccent"):
    """Heavy pipe wrench lying on its side, jaw at +X: I-section cast handle, hook jaw on a threaded shank, knurled nut, heel jaw."""
    k = L/.60; c2 = lambda pts, n=5: [(v.x, v.y) for v in curve([(a, b, 0) for a, b in pts], n)]; g, dk = "SteelRaw", "SteelDark"
    lo = c2([(-.272, -.0205), (-.240, -.0160), (-.120, -.0175), (.010, -.0225), (.036, -.0200), (.052, -.0060)])+[(.104, -.0060), (.112, -.0130), (.180, -.0130)]
    hi = c2([(.178, .0390), (.140, .0420), (.095, .0330), (.030, .0235), (-.120, .0175), (-.240, .0160), (-.272, .0205)]); tail = [(-.279+.0215*math.cos(math.radians(a)), .0215*math.sin(math.radians(a))) for a in range(110, 251, 14)]
    ps = [poly(lo+hi+tail, .015, 'Z', (0, 0, .0065), mat, .0030, 2, holes=[circle(.0095, (-.279, 0), 18)]), poly([(-.279+.0225*math.cos(math.radians(a)), .0225*math.sin(math.radians(a))) for a in range(0, 360, 15)], .021, 'Z', (0, 0, .0035), mat, .0040, 3, holes=[circle(.0095, (-.279, 0), 18)])]
    rim = lambda e, w: [(a, b-(.0012 if w > 0 else -.0012)) for a, b in e]+[(a, b+w) for a, b in e[::-1]]
    ps += [poly(rim([q for q in lo if -.268 < q[0] < .054], .0068), .028, 'Z', (0, 0, 0), mat, .0028, 2), poly(rim([q for q in hi if -.268 < q[0] < .125][::-1], -.0068)[::-1], .028, 'Z', (0, 0, 0), mat, .0028, 2)]      # flanges
    ps.append(poly([(.112, -.0130), (.182, -.0130), (.186, -.006), (.186, .034), (.178, .0400), (.140, .0425), (.100, .0345), (.092, .020), (.104, -.004)], .028, 'Z', (0, 0, 0), mat, .0040, 3))                      # head
    ps.append(poly([(.104, -.056), (.108, -.060), (.148, -.060), (.152, -.056), (.152, -.010), (.104, -.010)], .034, 'Z', (0, 0, -.003), mat, .0035, 3))                                                            # housing round the shank
    for i in range(4): ps.append(box(.0050, .011, .0024, (-.150+.013*i, 0, .0220), mat, .0010, 1, rot=(0, 0, -14)))                                                                                                   # cast size mark
    saw = lambda x, y0, y1, n, d: [q for i in range(n) for q in ((x, y0+(y1-y0)*i/n), (x+d, y0+(y1-y0)*(i+.35)/n))]+[(x, y1)]
    ps.append(poly(saw(.1905, -.010, .034, 12, .0030)+[(.180, .034), (.180, -.010)], .024, 'Z', (0, 0, .002), g, 0))
    th = lambda y, d: [(.046+.0016*i, y+(d if i % 2 else 0)) for i in range(38)]                                                                                                                                     # thread flanks
    jaw = [(.044, -.0385)]+th(-.0400, .0016)+[(.150, -.0415)]+c2([(.215, -.0420), (.243, -.0370), (.262, -.0200), (.2675, .0080), (.2640, .0380), (.2520, .0560), (.2400, .0570), (.2345, .0500)])+[(.2345, -.0040)]+c2([(.2330, -.0100), (.2270, -.0170), (.2160, -.0195)], 4)+[(.150, -.0195)]+th(-.0210, -.0016)[::-1]+[(.044, -.0225)]
    ps.append(poly(jaw, .0185, 'Z', (0, 0, .00475), dk, .0014, 2)); ps.append(poly([(a, b) for a, b in saw(.2325, .0480, -.0030, 14, -.0030)]+[(.2400, -.0030), (.2400, .0480)], .0178, 'Z', (0, 0, .0051), g, 0))
    ps.append(lathe([(0, 0), (.0195, 0), (.0210, .0030), (.0210, .0290), (.0195, .0320), (0, .0320)], (.062, -.030, .014), 'X', g, .0008, 28))
    for i in range(26): a = 2*math.pi*i/26; ps.append(box(.0240, .0017, .0024, (.078, -.030+.0211*math.cos(a), .014+.0211*math.sin(a)), g, .0003, 1, rot=(math.degrees(a)-90, 0, 0)))
    ps += [cyl(.0042, .040, (.140, -.052, -.006), 'Z', g, .001, 12), box(.030, .0020, .012, (.166, -.0170, .014), g, .0006, 1)]
    ps = rot(ps, y=-1.15)
    if k != 1:
        for p in ps: p.M = Matrix.Scale(k, 4) @ p.M
    return ground(ps)
def t_socket(s=.017, h=.032):
    return [lathe([(s*.42, 0), (s*.72, 0), (s*.72, h*.55), (s*.62, h*.62), (s*.62, h), (s*.30, h), (s*.30, h*.6), (s*.42, h*.6), (s*.42, 0)], mat="SteelRaw", bv=.0006, n=18)]
def t_ratchet(L=.24):
    return [cyl(.017, .016, (L/2-.017, 0, .001), 'Z', "SteelRaw", .002, 24), cyl(.011, .004, (L/2-.017, 0, .017), 'Z', "SteelDark", .001, 16), box(.011, .011, .012, (L/2-.017, 0, .022), "SteelRaw", .001),
            place([lathe([(0, 0), (.009, .001), (.0115, .006), (.0105, .05), (.0115, .095), (.0075, .105), (.0065, L-.045), (.009, L-.030), (0, L-.030)], mat="SteelRaw", bv=.0004, n=16)], (-L/2, 0, .0115), (1, 0, 0)),
            place([tube(.0122, .009, .075, (0, 0, .018), 'Z', "Rubber", .0008, 16)], (-L/2, 0, .0115), (1, 0, 0))]
def t_tape(r=.045, w=.024, mat="PlasticBlack"):
    return [tube(r, r*.78, w, mat=mat, bv=.0015, n=36), tube(r*.785, r*.72, w+.001, mat="Paper", bv=.0005, n=36), poly([(r*.3, r-.0005), (r*.95, r-.006), (r*.95, r-.0085), (r*.3, r-.003)], w*.96, 'Z', (0, 0, w*.02), mat, 0)]
def t_can(r=.033, h=.19, mat="PaintRed", cap="PlasticGrey"):
    """Aerosol can, upright: rolled rims, printed body with a colour ring, hazard label and small icon, domed top, ribbed cap. Always built round (no furniture LOD)."""
    n = 28; k = {"PaintRed": "HOT", "PaintBlue": "CORROSIVE"}.get(mat, "PRESSURE"); a = R(-125, -55); L = lambda pr, m, seg=1: _lathe0(pr, (0, 0, 0), 'Z', m, 0, n, seg, .2, 40)
    ps = [L([(0, .004), (r*.80, .004), (r*.90, .0005), (r*.985, .0005), (r, .003), (r*.985, .0065), (r*.965, .008), (r*.965, h*.03)], "SteelGalv"), calm(L([(r*.965, h*.03), (r*.975, h*.045), (r*.975, h*.60), (r*.965, h*.60)], mat), .52),
          L([(r*.965, h*.60), (r*.9755, h*.603), (r*.9755, h*.655), (r*.965, h*.655)], "PaintWhite"), calm(L([(r*.965, h*.655), (r*.975, h*.658), (r*.975, h*.725), (r*.965, h*.73)], mat), .52),
          L([(r*.965, h*.73), (r*.995, h*.735), (r, h*.747), (r*.985, h*.757), (r*.93, h*.765), (r*.80, h*.795), (r*.64, h*.812), (r*.62, h*.822), (0, h*.822)], "SteelGalv"),
          L([(r*.70, h*.800), (r*.745, h*.800), (r*.735, h*.93), (r*.70, h*.985), (r*.63, h), (0, h)], cap)]
    ps += [cyl(.0009, h*.10, (r*.742*math.cos(q), r*.742*math.sin(q), h*.815), 'Z', cap, 0, 5) for q in np.linspace(0, 2*math.pi, 19)[:-1]]
    return ps+[csign(k, r*2.35, r*.975+.0004, (0, 0, h*.43), a, 12), csign("w_general", r*.72, r*.975+.0004, (0, 0, h*.215), a-24, 6), csign("m_gloves", r*.72, r*.975+.0004, (0, 0, h*.215), a+24, 6)]
def t_tin(r=.055, h=.12, mat="SteelGalv", band="PaintGreen"):
    return [lathe([(0, .004), (r*.93, .004), (r*.95, 0), (r, .002), (r*.985, .008), (r*.985, h-.010), (r, h-.004), (r*.95, h), (r*.91, h-.007), (0, h-.007)], mat=mat, bv=.0006, n=36), tube(r*.992, r*.97, h*.62, (0, 0, h*.19), 'Z', band, .0002, 36), lathe([(0, 0), (r*.70, 0), (r*.72, .004), (r*.60, .006), (0, .005)], (0, 0, h-.008), 'Z', mat, .0006, 32)]
def t_rag(w=.26, d=.20, h=.022, mat="Fabric", s=0):
    """Crumpled cloth lying on a surface."""
    def f(u, v):
        x, y = (u-.5)*w, (v-.5)*d; a = noise.noise((u*2.1+s, v*2.1, s)); b = noise.noise((u*5+s, v*5, 3+s)); e = min(u, 1-u, v, 1-v)*4
        return (x*(.86+.18*a)+.02*b, y*(.88+.2*b)+.02*a, .002+h*max(0, .35+a*1.1+b*.5)*min(1, .25+e))
    return ground([sheet(f, 26, 20, .0018, mat)])
def t_torch(L=.24, mat="PlasticBlack"):
    """Hand torch along X, lens at +X, dark."""
    b = lathe([(0, 0), (.015, 0), (.018, .004), (.018, .022), (.0165, .026), (.0165, .15), (.019, .158), (.026, .19), (.028, .198), (.028, L), (.024, L), (.023, L-.006), (0, L-.006)], mat=mat, bv=.0008, n=28)
    ps = [b, cyl(.0235, .002, (0, 0, L-.0065), 'Z', "Lens", 0, 28)]+[tube(.0174, .016, .004, (0, 0, .034+.009*i), 'Z', mat, .0006, 24) for i in range(11)]+[box(.010, .008, .024, (0, .0175, .163), "Rubber", .002)]
    return move(place(ps, (-L/2, 0, 0), (1, 0, 0)), z=.028)

# ================================================================== lights
def besa(at, d='-Y', r=.030, h=.045, mat="PaintDark"):
    """Round conduit box with a screwed lid; back at `at`, pointing along d."""
    ps = [lathe([(0, 0), (r*1.12, 0), (r*1.12, .004), (r, .008), (r, h-.006), (0, h-.006)], mat=mat, bv=.0015, n=28), cyl(r*1.02, .006, (0, 0, h-.006), 'Z', mat, .0015, 28)]
    ps += [screw((x, 0, h), 'Z', .0035) for x in (-r*.68, r*.68)]; A = hs._axis(d)
    for p in flat(ps): p.M = A @ p.M
    return move(ps, *at)

def fluted_globe(y0=-.0800, D=.0405, a=.0538, hs_=.060, nf=13, nc=6):
    """Clear pressed glass over a lamp bulb, as opaque surfaces: every upright flute works as a small lens and shows its own squeezed picture of the bulb behind it
    (slot EmisWarm); between them the glass is dark (PlasticBlack), dust has settled in the bottom of the globe (Fabric)."""
    N = lambda *c: noise.noise(Vector(c)); m = nf*nc; w = a/nf; X = [-a+2*a*i/m for i in range(m+1)]; X[0] += .0004; X[-1] -= .0004
    def bulb(x):                                                                                          # height range of the bulb at x: pear shape on a neck
        r = .0265; q = 1-(x/r)**2
        if q <= 0: return None
        return .014-.032*math.sqrt(q)-(.026 if abs(x) < .0125 else .026*max(0, 1-(abs(x)-.0125)/.0045)), .014+.034*math.sqrt(q)
    def col(i):
        x = X[i]; f = min(nf-1, i//nc); k = (i-f*nc)/nc*2-1; h = hs_+math.sqrt(max(0, a*a-x*x)); c = -a+(2*f+1)*w; o = []
        b = bulb(c-1.55*k*w*1.6); d = -h+.0125+.0065*N(x*70, 3, 1)+.0035*N(x*230, 5, 2)+.010*abs(x/a)**2
        lo, hi, on = (max(b[0], d+.002), b[1], 1) if b else (.0, .012, 0)
        for z0, z1, n in ((-h, d, 3), (d, lo, 7), (lo, hi, 12), (hi, h, 7)): o += [z0+(z1-z0)*j/n for j in range(n)]
        o.append(h); rib = .0022*math.cos(k*math.pi/2); P = []
        for z in o: q = min(1, math.hypot(x, max(0, abs(z)-hs_))/a); dome = (1-q**2.6)**.5; P.append(Vector((x, y0-D*dome-rib*min(1, dome*2.2), z)))
        return P, on
    C = [col(i) for i in range(m+1)]; ps = []
    for slot_, use in (("Fabric", lambda j, on: j < 3), ("EmisWarm", lambda j, on: 10 <= j < 22 and on), ("PlasticBlack", lambda j, on: j >= 3 and not (10 <= j < 22 and on))):
        bm = bmesh.new(); V = {}
        def v(i, j):
            if (i, j) not in V: V[i, j] = bm.verts.new(C[i][0][j])
            return V[i, j]
        for i in range(m):
            for j in range(29):
                if use(j, C[i][1] and C[i+1][1]): bm.faces.new((v(i, j), v(i+1, j), v(i+1, j+1), v(i, j+1)))
        me = bpy.data.meshes.new("globe"); bm.to_mesh(me); bm.free(); ps.append(Part(me, slot_, 0, raw=True, smooth=50))
    return ps

@asset("SM_Light_Caged", (.62, -.80, .22), (0, .02, .10), 38, floor=False)
def light_caged():
    """Bulkhead lamp on a stand-off bracket. The lamp body ends at y = 0; the wall may lie anywhere from y = 0.10 to 0.155 behind it (plate, clip and box are sunk into it)."""
    ps = [poly(vslot(.150, .270, n=24), .014, 'Y', (0, -.014, 0), "PaintDark", .004, 3)]
    # wall plate with anchors and two folded channel arms
    ps += [poly(rect(.215, .345, ch=.030), .060, 'Y', (0, .0985, 0), "PaintDark", .004, 2)]+[bolt((sx*.084, .0985, sz*.135), '-Y', .0088, "SteelDark") for sx in (-1, 1) for sz in (-1, 1)]
    for z in (-.088, .088): ps += [poly([(-.030, z-.018), (-.026, z-.018), (-.026, z+.014), (.026, z+.014), (.026, z-.018), (.030, z-.018), (.030, z+.018), (-.030, z+.018)], .104, 'Y', (0, -.002, 0), "PaintDark", .0012, 1), *[poly([(-.002, z-.018), (.010, z-.018), (.010, z+.018), (-.002, z+.018)], .003, 'X', (s*.0315-.0015, 0, 0), "PaintDark", .0008, 1) for s in (-1, 1)]]+screws([(s*.030, .050, z+.002) for s in (-1, 1)][:1], '-X', .0045)+screws([(.030, .050, z+.002)], 'X', .0045)
    for sx in (-1, 1):                                                                                    # cast mounting ears with bosses
        for sz in (-1, 1): ps += move(rot([poly(slot(.095, .038), .012, 'Y', (0, -.012, 0), "PaintDark", .004, 3), cyl(.014, .008, (.029, -.011, 0), '-Y', "PaintDark", .0015, 20), bolt((.029, -.0185, 0), '-Y', .0075)], y=-45*sz if sx > 0 else 180+45*sz), sx*.046, 0, sz*.106)
    L = [[(a, y, b) for a, b in vslot(w, w+.12, n=24)] for y, w in ((-.010, .146), (-.040, .140), (-.054, .148), (-.062, .148))]
    ps.append(loft(L, "PaintDark", .003, 2))                                                               # cast body with a draft and a sealing lip
    for i in range(5):                                                                                    # cooling ribs down both flanks
        for s in (-1, 1): ps.append(box(.010, .034, .006, (s*.0735, -.030, -.044+.022*i), "PaintDark", .0015))
    ps.append(poly(vslot(.140, .260, n=24), .004, 'Y', (0, -.0655, 0), "Rubber", .0005, holes=[vslot(.108, .228, n=24)]))
    ps.append(poly(vslot(.150, .270, n=24), .010, 'Y', (0, -.0750, 0), "SteelRaw", .003, 2, holes=[vslot(.112, .232, n=24)]))
    ps += bolts([(sx*.0655, -.0750, z) for sx in (-1, 1) for z in (-.055, .055)]+[(sx*.030, -.0750, sz*.119) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .0052)
    D, rows = .052, 15; L = []
    for i in range(rows):                                                                                 # glass: a pressed frosted collar, above it the clear fluted globe with the bulb in it
        t = i/(rows-1)*.97; w = .110*math.sqrt(1-t*t*.90)-(.0022 if i in (2, 4) else 0); L.append([(a, -.070-D*t, b) for a, b in vslot(w, w+.12*(1-.10*t), n=24)])
    ps += [loft(L[:4], "Lens", 0, 1, caps=(True, False), slice=9, smooth=60), *fluted_globe()]
    g = "SteelRaw"; r = .0034                                                                              # welded wire guard
    for z in (-.075, 0, .075): ps.append(wire([(-.064, -.074, z), (-.064, -.112, z), (-.040, -.134, z), (.040, -.134, z), (.064, -.112, z), (.064, -.074, z)], r, g, .016))
    for x in (-.026, .026): ps.append(wire([(x, -.074, -.126), (x, -.112, -.126), (x, -.1385, -.098), (x, -.1385, .098), (x, -.112, .126), (x, -.074, .126)], r, g, .016))
    q = "SteelGalv"; c = .075                                                                              # feed: gland, offset bend back to the wall, clip on a spacer, round box
    ps += gland((0, -.024, .130), (0, 0, 1), .0095, "SteelRaw"); ps.append(sweep(fillet([(0, -.024, .140), (0, -.024, .172), (0, c, .236), (0, c, .345)], .040, 8), .0105, q, 20)); ps.append(cyl(.0135, .016, (0, -.024, .147), 'Z', q, .001, 6))
    ps += [box(.052, .070, .020, (0, c+.0105+.035, .286), "PaintDark", .002), tube(.0142, .0102, .016, (0, c, .278), 'Z', q, .0008, 28), *[box(.017, .003, .016, (s*.0185, c+.0090, .286), q, .0006) for s in (-1, 1)], *screws([(s*.0195, c+.0075, .286) for s in (-1, 1)], '-Y', .0042)]
    ps += besa((0, .157, .366), '-Y', .032, .110); ps.append(cyl(.0145, .018, (0, c, .326), 'Z', "SteelRaw", .001, 6))
    return ps, None

def _tube_body(lamp, guard_open=0.0, tubes=(1, 1)):
    """Twin-tube fixture body; ceiling at z = 0, housing hangs 30 mm below on brackets."""
    L = 1.25; ps = []
    sec = [(-.052, -.030), (.052, -.030), (.086, -.058), (.086, -.074), (-.086, -.074), (-.086, -.058)]
    ps.append(poly(sec, L-.06, 'X', (-(L-.06)/2, 0, 0), "PaintGrey", .0025, 2))
    ps.append(poly([(-.080, -.0735), (.080, -.0735), (.080, -.079), (.026, -.079), (0, -.092), (-.026, -.079), (-.080, -.079)][::-1], L-.12, 'X', (-(L-.12)/2, 0, 0), "PaintWhite", .0015, 1))   # folded reflector
    for s in (-1, 1):                                                                                     # moulded end caps carrying the lamp holders
        o = [(-.056, -.026), (.056, -.026), (.092, -.054), (.092, -.112), (.074, -.130), (-.074, -.130), (-.092, -.112), (-.092, -.054)]
        x = s*(L/2-.0225); ps.append(poly(o, .045, 'X', (x-.0225, 0, 0), "PaintDark", .005, 3)); ps.append(poly([(a*.72, -.078+(b+.078)*.72) for a, b in o], .006, 'X', (s*(L/2+.003)-.003, 0, 0), "PaintDark", .002))
        for y, z in ((-.066, -.060), (.066, -.060), (-.066, -.112), (.066, -.112)): ps += [screw((s*(L/2), y, z), 'X' if s > 0 else '-X', .0045)]
        for y in (-.043, .043): ps.append(cyl(.0185, .020, (s*(L/2-.045)-(.020 if s > 0 else 0), y, -.102), 'X', "PlasticBlack", .002, 20))
    for k, y in enumerate((-.043, .043)):
        a = L/2-.068
        if tubes[k] == 1:
            ps.append(cyl(.0145, 2*a, (-a, y, -.102), 'X', lamp, 0, 20, slice=9)); ps += [cyl(.0150, .014, (s*a-(.014 if s > 0 else 0), y, -.102), 'X', "SteelRaw", .0006, 20) for s in (-1, 1)]
        elif tubes[k] == .5:                                                                              # snapped lamp: one metal cap with a jagged glass stub
            n = 20; e = [R(.05, .16) for _ in range(n)]; f = lambda u, v: Vector((-a+.002+v*e[int(u*n+.5) % n], y+.0143*math.cos(2*math.pi*u), -.102+.0143*math.sin(2*math.pi*u)))
            ps += [sheet(f, n, 3, .0011, lamp), cyl(.0150, .014, (-a, y, -.102), 'X', "SteelRaw", .0006, 20)]
    # quarter-turn latches and the cable entry box
    for x in (-.30, .30):
        for s in (-1, 1): ps += [box(.036, .010, .030, (x, s*.0885, -.068), "SteelRaw", .002), box(.016, .010, .034, (x, s*.0945, -.070), "SteelRaw", .0025)]
    ps.append(box(.150, .080, .010, (0, 0, -.026), "PaintGrey", .002))
    g = []                                                                                                # wire guard, hinged along +Y
    N = 9; xs = [-.54+1.08*i/(N-1) for i in range(N)]
    for x in xs: g.append(wire([(x, .0885, -.076), (x, .0885, -.116), (x, .066, -.138), (x, -.066, -.138), (x, -.0885, -.116), (x, -.0885, -.076)], .0019, "SteelGalv", .012, 6))
    for y, z in ((-.0905, -.080), (.0905, -.080), (-.092, -.108), (.092, -.108), (-.043, -.1405), (0, -.1405), (.043, -.1405)): g.append(sweep([(-.545, y, z), (.545, y, z)], .0019, "SteelGalv", 6))
    if guard_open: rot(g, x=guard_open, about=(0, .0905, -.078))
    return ps+g
def _tube_brackets(xs=(-.42, .42)):
    ps = []
    for x in xs:
        ps += [poly([(-.075, 0), (.075, 0), (.075, -.005), (.034, -.005), (.034, -.031), (-.034, -.031), (-.034, -.005), (-.075, -.005)][::-1], .040, 'X', (x-.020, 0, 0), "SteelGalv", .0012, 1)]
        ps += bolts([(x, y, -.005) for y in (-.056, .056)], '-Z', .0065)
    return ps
@asset("SM_Light_Tube", (.75, -1.0, -.62), (0, 0, -.07), 50, floor=False)
def light_tube():
    ps = _tube_body("EmisWhite")+_tube_brackets(); ps += besa((0, 0, 0), '-Z', .036, .024)
    return ps, None
@asset("SM_Light_TubeBroken", (.95, -1.25, -.75), (.05, 0, -.28), 44, floor=False)
def light_tube_broken():
    b = _tube_body("Lens", 62, (1, .5)); b.append(box(.030, .030, .012, (0, 0, -.018), "PlasticBlack", .002)); rot(b, y=23, x=4, about=(-.42, 0, -.030)); move(b, z=-.076); ps = b+_tube_brackets((-.42,)); e = b[-1].M.translation
    for s in (-1, 1): ps.append(sheet(lambda u, v, s=s: (-.434+.028*u+.012*math.sin(v*math.pi), s*(.034+.012*math.sin(v*math.pi*1.0)), -.012-.104*v), 3, 10, .0030, "SteelGalv"))      # stretched straps still carrying the hinge end
    # torn-off bracket stays on the ceiling: one leg bent down, one empty hole
    ps += [box(.040, .046, .005, (.42, .052, -.0025), "SteelGalv", .0012), bolt((.42, .056, -.005), '-Z', .0065), sheet(lambda u, v: (.40+.04*u, .030-.034*v, -.004-.052*v*v-.006*math.sin(u*3)*v), 6, 8, .0042, "SteelGalv")]
    ps += besa((0, 0, 0), '-Z', .036, .024)
    for i, (r, dx) in enumerate(((.0052, 0), (.0030, .012), (.0030, -.012))): ps.append(sweep(curve([(dx, 0, -.024), (dx*1.5+.02, -.022-.02*i, -.085-.02*i), e+Vector((dx+.030-.02*i, -.030-.012*i, .036)), e+Vector((dx*.9, .004*i, -.004))], 10), r, ("Rubber", "PaintRed", "Copper")[i], 8))
    return ps, None

def flood(w=.24, h=.20, d=.085, lens="EmisWarm", body="PaintDark", trim="PaintAccent"):
    """Yoke-mounted flood head. Pivot at the origin, beam towards -Y."""
    ps = [loft([[(a, y, b) for a, b in rr(w*k, h*k, .022)] for y, k in ((d*.50, .70), (d*.42, .78), (-d*.10, .96), (-d*.35, .97))], body, .004, 2)]
    for i in range(9): ps.append(poly([(d*.36, -h*.30), (d*.80, -h*.26), (d*.80, h*.26), (d*.36, h*.30)], .0045, 'X', (-w*.30+w*.60*i/8-.002, 0, 0), body, .0012, 1))        # cooling fins
    ps.append(poly(rr(w+.014, h+.014, .026), .020, 'Y', (0, -d*.35-.020, 0), trim, .004, 3, holes=[rr(w-.030, h-.030, .016)]))
    ps.append(poly(rr(w-.028, h-.028, .016), .004, 'Y', (0, -d*.35-.013, 0), lens, 0, 1, slice=9)); y = -d*.35-.020
    ps += bolts([(sx*(w/2-.006), y, sz*(h/2-.006)) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .0045)
    for i in range(4): x = -w*.32+w*.64*i/3; ps.append(wire([(x, y+.003, -h/2+.004), (x, y-.020, -h/2+.010), (x, y-.020, h/2-.010), (x, y+.003, h/2-.004)], .0021, "SteelGalv", .010, 6))
    for i in range(3): z = -h*.28+h*.56*i/2; ps.append(wire([(-w/2+.004, y+.003, z), (-w/2+.010, y-.0165, z), (w/2-.010, y-.0165, z), (w/2-.004, y+.003, z)], .0021, "SteelGalv", .010, 6))
    ps.append(wire([(-w*.26, d*.05, h/2-.006), (-w*.26, d*.05, h/2+.034), (w*.26, d*.05, h/2+.034), (w*.26, d*.05, h/2-.006)], .0065, "PlasticBlack", .016, 10))                    # carrying handle
    yk = []                                                                                               # flat-bar yoke with locking knobs
    for s in (-1, 1):
        yk += [box(.005, .032, h*.5+.045, (s*(w/2+.016), 0, -h*.25-.010), "SteelGalv", .0012), cyl(.011, .016, (s*(w/2+.0185)-(0 if s > 0 else .016), 0, 0), 'X', "SteelRaw", .001, 14)]
        yk.append(place([lathe([(0, 0), (.017, 0), (.019, .004), (.019, .014), (.015, .018), (0, .018)], mat="PlasticBlack", bv=.001, n=12)], (s*(w/2+.034), 0, 0), (s, 0, 0)))
        ps.append(cyl(.015, .010, (s*(w/2+.004)-(0 if s > 0 else .010), 0, 0), 'X', body, .0015, 16))
    yk.append(box(w+.037, .032, .005, (0, 0, -h*.5-.0325), "SteelGalv", .0012))
    ps += gland((-w*.22, d*.36, -h*.33), (0, .35, -1), .007, "PlasticBlack")
    return ps, yk
@asset("SM_Light_Work", (1.5, -2.7, 1.30), (0.05, 0, .92), 46, close=((.55, -.95, 1.35), (0, 0, 1.52), 45))
def light_work():
    ps = []; y = "PaintAccent"
    ps += [tube(.0215, .0170, .88, (0, 0, .30), 'Z', y, .001, 20), cyl(.0150, .62, (0, 0, .93), 'Z', "SteelRaw", .001, 18)]
    for z, r in ((1.165, .029), (.76, .034), (.385, .031)): ps.append(lathe([(.0215, 0), (r, .004), (r, .038), (.0215, .042), (.0215, 0)], (0, 0, z), 'Z', "PlasticBlack", .002, 24))      # clamp collars
    ps += [cyl(.0055, .045, (.026, 0, 1.186), 'X', "SteelRaw", .0008, 10), lathe([(0, 0), (.019, 0), (.019, .012), (0, .016)], (.066, 0, 1.186), 'X', "PlasticBlack", .003, 6)]
    ps.append(lathe([(0, -.012), (.014, -.010), (.0215, .004), (.0215, .010), (0, .010)], (0, 0, .296), 'Z', "Rubber", .001, 18))
    for i in range(3):                                                                                    # legs: tube, pivot lugs, brace, rubber foot
        a = 90+120*i; leg = []; top, foot = Vector((.040, 0, .775)), Vector((.455, 0, .026)); m = top.lerp(foot, .55)
        leg += [sweep([top, foot], .0125, y, 14), sweep([foot+(top-foot)*.004, foot.lerp(top, .045)], .0175, "Rubber", 14)]
        leg += [lathe([(0, 0), (.030, 0), (.032, .006), (.022, .016), (.012, .026), (0, .026)], (foot.x+.003, 0, 0), 'Z', "Rubber", .002, 20)]
        for s in (-1, 1): leg += [poly([(.020, .768), (.056, .748), (.060, .776), (.050, .790), (.020, .792)], .0035, 'Y', (0, s*.0150-.00175, 0), "SteelGalv", .0008, 1), box((m-Vector((.030, 0, .406))).length+.02, .0030, .016, ((m.x+.030)/2, s*.0145, (m.z+.406)/2), "SteelGalv", .0008, 1, rot=(0, -math.degrees(math.atan2(m.z-.406, m.x-.030)), 0))]
        leg += [bolt((.045, -.0175, .772), '-Y', .0055), bolt((.045, .0175, .772), 'Y', .0055), bolt((m.x, -.0165, m.z), '-Y', .0045), bolt((m.x, .0165, m.z), 'Y', .0045), bolt((.032, -.0165, .406), '-Y', .0045), bolt((.032, .0165, .406), 'Y', .0045)]
        ps += rot(leg, z=a)
    # cross bar, two heads
    ps += [box(.62, .028, .028, (0, 0, 1.500), y, .003), box(.075, .050, .044, (0, 0, 1.500), "PaintDark", .005, 3), cyl(.021, .05, (0, 0, 1.450), 'Z', "PaintDark", .002, 20)]+bolts([(x, -.025, 1.5) for x in (-.022, .022)], '-Y', .005)
    ps += [box(.012, .032, .032, (s*.312, 0, 1.5), "PlasticBlack", .003) for s in (-1, 1)]
    for s, tilt, pan in ((-1, 16, -10), (1, 5, 17)):
        hd, yk = flood(); rot(hd, x=tilt); g = move(rot(hd+yk, z=pan), s*.180, 0, 1.500+.014+.1325+.006); ps += g; ps += [cyl(.012, .034, (s*.180, 0, 1.480), 'Z', "SteelDark", .001, 14), bolt((s*.180, 0, 1.4860), '-Z', .009), cyl(.016, .008, (s*.180, 0, 1.512), 'Z', "SteelDark", .001, 16)]
        ps.append(sweep(curve([(s*.180-.052, .045, 1.555), (s*.145-.02, .085, 1.470), (s*.075, .080, 1.350), (s*.020, .062, 1.150), (s*.012, .050, 1.075)], 8), .0048, "Rubber", 8))
    # switch box on the mast, supply lead to the floor
    ps += [box(.092, .058, .125, (0, .056, 1.010), "PaintDark", .006, 3), box(.080, .008, .110, (0, .0885, 1.010), "PaintGrey", .002), box(.022, .010, .034, (0, .095, 1.02), "PlasticBlack", .002, rot=(12, 0, 0)), tube(.029, .0212, .030, (0, 0, .985), 'Z', "SteelGalv", .001, 20), box(.028, .016, .030, (0, .026, 1.0), "SteelGalv", .001)]
    ps += screws([(x, .0925, 1.010+z) for x in (-.032, .032) for z in (-.046, .046)], 'Y', .0035)
    for x in (-.016, .016): ps += gland((x, .056, 1.0725), (0, 0, 1), .0055, "PlasticBlack")
    ps += gland((0, .056, .9475), (0, 0, -1), .0065, "PlasticBlack"); r = .0052
    lead = fcurve([(0, .056, .935), (.010, .075, .80), (.050, .055, .55), (.105, .070, .25), (.155, .14, .05), (.21, .24, r), (.33, .33, r), (.47, .28, r), (.50, .10, r), (.38, -.02, r), (.26, .04, r+.001), (.27, .19, r+.008), (.40, .24, r+.004), (.60, .16, r), (.68, .02, r)], r, 10)
    ps.append(sweep(lead, r, "Rubber", 10)); ps += move(place([lathe([(0, 0), (.009, 0), (.012, .012), (.021, .030), (.024, .034), (.024, .078), (0, .078)], mat="PaintBlue", bv=.0015, n=20), tube(.0215, .019, .030, (0, 0, .076), 'Z', "PaintBlue", .0008, 20)]+[cyl(.0022, .026, (.010*math.cos(a), .010*math.sin(a), .078), 'Z', "Brass", .0004, 8) for a in (0, 2.09, 4.19)], (0, 0, 0), (.42, -.9, 0)), .678, .024, .0255)
    return ps, [((0, 0, .42), (.72, .72, .84)), ((0, 0, 1.25), (.70, .24, .85))]

@asset("SM_Light_Beacon", (.34, -.50, .30), (0, 0, .11), 38)
def light_beacon():
    ps = []; d = "PaintDark"
    ps.append(lathe([(0, 0), (.094, 0), (.096, .004), (.096, .010), (.080, .016), (.074, .024), (.072, .060), (.078, .066), (.078, .074), (0, .074)], mat=d, bv=.003, n=48, seg=3))
    for i in range(4):
        a = 45+90*i; ps += rot([poly(rr(.048, .034, .014, (.100, 0)), .012, 'Z', (0, 0, 0), d, .003, 2), cyl(.012, .005, (.106, 0, .011), 'Z', d, .001, 16), bolt((.106, 0, .0155), 'Z', .0065)], z=a)
    for i in range(20):
        a = 18*i
        if a in (252, 270, 288): continue
        ps += rot([box(.006, .0045, .030, (.0745, 0, .042), d, .0012, 1)], z=a)
    n = 72; L = []                                                                                        # fluted lens
    for z, r in ((.072, .064), (.150, .061), (.166, .057), (.176, .048)): L.append([(r*(1+.022*math.cos(2*math.pi*k/3))*math.cos(2*math.pi*k/n), r*(1+.022*math.cos(2*math.pi*k/3))*math.sin(2*math.pi*k/n), z) for k in range(n)])
    ps.append(loft(L, "EmisRed", 0, 1, slice=9, smooth=70)); ps.append(tube(.070, .060, .006, (0, 0, .074), 'Z', "Rubber", .001, 40)); ps.append(tube(.0735, .066, .010, (0, 0, .077), 'Z', "SteelRaw", .002, 40))
    ps.append(lathe([(0, .172), (.050, .172), (.056, .178), (.054, .188), (.036, .197), (0, .199)], mat=d, bv=.0025, n=36, seg=3)); ps.append(bolt((0, 0, .1985), 'Z', .008))
    for i in range(4): ps += rot([wire([(.0755, 0, .068), (.0855, 0, .082), (.0855, 0, .178), (.046, 0, .194)], .0034, "SteelRaw", .012), cyl(.0065, .012, (.0755, 0, .062), 'Z', "SteelRaw", .001, 10)], z=45+90*i)
    ps.append(loop_wire(circle(.0855, n=48), .0030, "SteelRaw", 'Z', (0, 0, .125)))
    ps += [box(.052, .014, .026, (0, -.074, .044), "PaintGrey", .002)]+screws([(x, -.081, .044) for x in (-.019, .019)], '-Y', .003)
    ps += gland((-.052, .052, .040), (-1, 1, 0), .0080, "SteelRaw"); ps += pipe([(-.066, .066, .040), (-.100, .100, .040), (-.100, .100, .0)], .0075, "SteelGalv", 1.2, weld=False)
    ps.append(lathe([(0, 0), (.020, 0), (.018, .005), (0, .005)], (-.100, .100, 0), 'Z', "SteelRaw", .001, 18))
    return ps, None

@asset("SM_Light_Foot", (.38, -.68, .30), (0.02, -.04, .03), 48, floor=False)
def light_foot():
    """Low wayfinding light: hooded casting that throws its beam onto the floor."""
    W = .46; d = "PaintDark"; ps = [poly(rr(W+.07, .128, .014), .034, 'Y', (0, -.008, 0), d, .0025)]                                                        # the back plate is a deep pan, sunk up to 25 mm into an uneven wall
    prof = [(-.006, -.054), (-.036, -.054), (-.036, -.046), (-.012, -.038), (-.012, .026), (-.050, .038), (-.076, .028), (-.082, .032), (-.082, .040), (-.052, .056), (-.006, .056)]
    ps.append(poly(prof, W-.044, 'X', (-(W-.044)/2, 0, 0), d, .0025, 2))
    chk = [(-.004, -.058), (-.042, -.058), (-.086, .010), (-.086, .043), (-.054, .060), (-.004, .060)]
    for s in (-1, 1): ps.append(poly(chk, .024, 'X', (s*(W/2-.010)-.012, 0, 0), d, .004, 3)); ps += screws([(s*(W/2+.002), y, z) for y, z in ((-.018, -.042), (-.022, .044), (-.070, .026))], 'X' if s > 0 else '-X', .0035)
    ps.append(poly([(-.0125, -.040), (-.0125, .028), (-.044, .034), (-.030, .024), (-.0185, .008), (-.0165, -.010), (-.0200, -.030), (-.030, -.040)], W-.050, 'X', (-(W-.050)/2, 0, 0), "PaintWhite", .0008, 1))      # enamelled reflector trough
    ps.append(cyl(.0085, W-.100, (-(W-.100)/2, -.0325, -.004), 'X', "EmisWarm", .002, 28, slice=9)); ps += [k for s in (-1, 1) for k in (cyl(.0110, .018, (s*(W/2-.041)-.009, -.0325, -.004), 'X', "SteelRaw", .001, 24), box(.010, .026, .030, (s*(W/2-.029), -.0270, -.004), "PlasticBlack", .002))]
    for i in range(8): x = -.175+.35*i/7; ps.append(wire([(x, -.030, -.050), (x, -.050, -.040), (x, -.062, .034)], .0032, "SteelRaw", .012))
    ps.append(sweep([(-W/2+.02, -.0520, -.022), (W/2-.02, -.0520, -.022)], .0028, "SteelRaw", 8))
    ps += bolts([(s*(W/2+.018), -.008, z) for s in (-1, 1) for z in (-.040, .040)], '-Y', .0062)
    ps += gland((W/2-.09, -.024, .054), (0, 0, 1), .0075, "SteelRaw"); ps.append(cyl(.0075, .072, (W/2-.09, -.024, .064), 'Z', "SteelGalv", .0004, 12)); ps += besa((W/2-.09, 0, .155), '-Y', .024, .036)
    return ps, None

@asset("SM_Light_Pendant", (1.1, -1.7, -1.75), (0, 0, -.92), 60, floor=False)
def light_pendant():
    ps = [box(.16, .16, .010, (0, 0, -.005), "SteelGalv", .002)]+bolts([(x, y, -.010) for x in (-.058, .058) for y in (-.058, .058)], '-Z', .0085)
    ps += [wire([(0, -.022, -.010), (0, -.022, -.050), (0, .022, -.050), (0, .022, -.010)], .0070, "SteelRaw", .020, 10)]                                    # welded eye, shackle, rod
    ps += [wire([(-.017, 0, -.092), (-.017, 0, -.050), (.017, 0, -.050), (.017, 0, -.092)], .0055, "SteelRaw", .016, 10), cyl(.0060, .060, (-.030, 0, -.094), 'X', "SteelRaw", .001, 12), bolt((.030, 0, -.094), 'X', .007)]
    ps += [lathe([(0, 0), (.011, 0), (.011, .050), (0, .050)], (0, 0, -.140), 'Z', "SteelRaw", .002, 6), tube(.0135, .009, .60, (0, 0, -.735), 'Z', "SteelGalv", .001, 18), cyl(.021, .040, (0, 0, -.755), 'Z', "SteelRaw", .002, 6)]
    d = "PaintDark"; z = -1.05                                                                               # ballast casting with fins, cap and cable entry
    ps.append(lathe([(0, z), (.078, z), (.092, z+.020), (.092, z+.200), (.110, z+.206), (.110, z+.222), (.098, z+.230), (.060, z+.262), (.028, z+.296), (0, z+.296)], mat=d, bv=.004, n=48, seg=3))
    for i in range(16): ps += rot([poly([(.086, z+.014), (.112, z+.030), (.120, z+.050), (.120, z+.190), (.108, z+.204), (.086, z+.204)], .005, 'Y', (0, -.0025, 0), d, .0012, 1)], z=22.5*i+11.25)
    for i in range(6): ps += rot([bolt((.103, 0, z+.226), 'Z', .005)], z=60*i)
    ps += [lathe([(0, z), (.062, z), (.070, z-.012), (.070, z-.034), (.118, z-.040), (.118, z-.052), (0, z-.052)], mat="SteelRaw", bv=.002, n=40)]
    R0 = [(.108, z-.048), (.150, z-.056), (.206, z-.092), (.252, z-.150), (.282, z-.220), (.298, z-.290)]                                                   # spun dish: outside enamel, inside white
    ps.append(lathe(R0+[(r-.003, h-.0005) for r, h in R0[::-1]]+[R0[0]], mat="PaintGreen", bv=0, n=64)); ps.append(lathe([(r-.0045, h-.002) for r, h in R0]+[(r-.006, h-.002) for r, h in R0[::-1]]+[(R0[0][0]-.0045, R0[0][1]-.002)], mat="PaintWhite", bv=0, n=64))
    ps.append(loop_wire(circle(.2985, n=64), .0060, "PaintGreen", 'Z', (0, 0, z-.291), 10))
    for r, h in ((.176, z-.0735), (.267, z-.186)): ps.append(loop_wire(circle(r+.0015, n=64), .0030, "PaintGreen", 'Z', (0, 0, h), 6))                      # spun stiffening beads
    ps.append(lathe([(0, z-.052), (.040, z-.052), (.055, z-.085), (.092, z-.130), (.105, z-.175), (.096, z-.225), (.066, z-.262), (.030, z-.278), (0, z-.281)], mat="EmisWhite", bv=0, n=40, slice=9))
    for i in range(4): ps += rot([wire([(-.296, 0, z-.293), (-.24, 0, z-.322), (0, 0, z-.340), (.24, 0, z-.322), (.296, 0, z-.293)], .0026, "SteelGalv", .05, 6)], z=45*i)
    for r, h in ((.105, z-.3345), (.205, z-.3270)): ps.append(loop_wire(circle(r, n=48), .0024, "SteelGalv", 'Z', (0, 0, h), 6))
    for i in range(3): ps += rot([box(.030, .020, .012, (.298, 0, z-.286), "SteelRaw", .002), screw((.3135, 0, z-.286), 'X', .004)], z=120*i+20)
    ps += gland((.052, 0, z+.262), (.35, 0, 1), .009, "SteelRaw"); ps.append(sweep(curve([(.060, 0, z+.286), (.070, .01, z+.36), (.030, .024, z+.50), (.022, .018, z+.75), (.030, .015, -.10), (.050, .010, -.012)], 8), .0060, "Rubber", 10))
    for h in (z+.50, z+.70): ps.append(tube(.026, .0225, .008, (.008, .006, h), 'Z', "PlasticBlack", .001, 18))
    ps += [wire([(-.105, 0, z+.215), (-.10, .01, z+.40), (-.060, .01, -.30), (-.050, .008, -.012)], .0018, "SteelRaw", .10, 6)]                                 # safety wire
    return ps, None

# ================================================================== drums and cases
def _drum_rad(z):
    r = .2840
    for zc in (.305, .585): r += max(0, 1-abs(z-zc)/.021)*.0150
    for a, b in ((.055, .205), (.680, .815)):
        if a < z < b: r += .0036*(1-math.cos(math.pi*6*(z-a)/(b-a)))-.0025
    return r
def _drum_shell(dents=(), open_=False, mat="PaintBlue"):
    zs = sorted(set([.024, .040, .240, .262, .345, .375, .410, .445, .480, .515, .545, .630, .655, .832, .850, .862, .305, .585, .284, .326, .564, .606]+[.055+.150*i/18 for i in range(19)]+[.680+.135*i/18 for i in range(19)]))
    out = [(.2700, .010)]+[(_drum_rad(z), z) for z in zs if z > .016]
    if open_: prof = out+[(r-.0022, z) for r, z in out[::-1]]+[out[0]]
    else: prof = [(0, .010)]+out+[(0, .862)]
    p = lathe(prof, mat=mat, bv=.0022, n=64, seg=1, slice=9, smooth=46); p.smooth = 46
    def f(v):
        r = math.hypot(v.x, v.y)
        if r < .2: return v
        a = math.atan2(v.y, v.x); k = 0
        for da, dz, ra, rz, dep in dents:
            u = (a-math.radians(da)+math.pi) % (2*math.pi)-math.pi; k += dep*math.exp(-((u*r/ra)**2+((v.z-dz)/rz)**2)**1.2)
        k += .0012*noise.noise(Vector((v.x*7, v.y*7, v.z*5))); s = (r-k)/r; return Vector((v.x*s, v.y*s, v.z))
    deform(p, f); ps = [p]
    if open_:                                                                                             # stained lining and floor, dented with the shell
        ps.append(deform(lathe([(.2690, .018), (.2790, .018)]+[(_drum_rad(z)-.0032, z) for z in zs if .03 < z < .85]+[(.2790, .85)]+[(.2690, z) for z in zs[::-1] if .03 < z < .85]+[(.2690, .018)], mat="Rust", bv=0, n=64, slice=9), f)); ps[-1].smooth = 90
        ps.append(lathe([(0, .012), (.10, .012), (.106, .016), (.276, .020), (.276, .010), (0, .010)], mat="Rust", bv=.001, n=64, slice=9))
        ps.append(lathe([(0, .0045), (.200, .0045), (.206, .0070), (.272, .0070), (.272, .0098), (0, .0098)], mat=mat, bv=.001, n=64, slice=9))
    ps.append(lathe([(.268, 0), (.2865, 0), (.2895, .004), (.2895, .018), (.2850, .022), (.272, .018), (.268, 0)], mat=mat, bv=.0015, n=64, slice=9))                                                    # seamed bottom chime
    ps.append(lathe([(.2790, 0), (.2885, 0), (.2885, .012), (.2790, .012), (.2790, 0)], (0, 0, .852), 'Z', mat, .0015, 64, slice=9))
    return ps
def _drum_lid(mat="PaintBlue"):
    """Loose lid, rim plane at z = 0, pressed bead rings and two bungs."""
    t = [(0, -.010), (.088, -.010), (.095, -.004), (.118, -.004), (.125, -.010), (.196, -.010), (.203, -.004), (.226, -.004), (.233, -.010), (.258, -.010), (.267, .006), (.274, .012), (.288, .012), (.292, .006), (.292, -.004)]
    ps = [lathe(t+[(.289, -.004), (.288, .008), (.272, .008), (.262, -.013), (0, -.013)], mat=mat, bv=.0015, n=64, slice=9)]
    ps += move([lathe([(0, 0), (.040, 0), (.040, .006), (.034, .009), (0, .009)], mat=mat, bv=.0015, n=32), lathe([(0, 0), (.029, 0), (.029, .010), (.024, .013), (.014, .013), (.013, .006), (0, .006)], (0, 0, .006), 'Z', "SteelGalv", .0012, 24)], .165, -.055, -.010)
    ps += move([lathe([(0, 0), (.024, 0), (.024, .006), (0, .006)], mat=mat, bv=.0015, n=24), poly(circle(.0155, n=6), .012, 'Z', (0, 0, .006), "SteelGalv", .0012, 1)], -.165, .055, -.010)
    return ps
def _drum_ring(lever=-62):
    """Lever clamp ring centred on z = 0."""
    g = "SteelGalv"; ps = [lathe([(.283, -.013), (.2945, -.013), (.2985, -.008), (.2985, .008), (.2945, .013), (.283, .013), (.283, .010), (.292, .008), (.292, -.008), (.283, -.010), (.283, -.013)], mat=g, bv=.0012, n=64, slice=9)]
    arc = [math.radians(-19+38*i/10) for i in range(11)]; o = [(.3055*math.cos(a), .3055*math.sin(a)) for a in arc]+[(.3015*math.cos(a), .3015*math.sin(a)) for a in arc[::-1]]
    l = [poly(o, .021, 'Z', (0, 0, -.0105), g, .0014)]
    for a in (-19, 15): l += rot([box(.016, .024, .026, (.302, 0, 0), g, .002), bolt((.302, 0, .013), 'Z', .0042), bolt((.302, 0, -.013), '-Z', .0042)], z=a)
    l += rot([wire([(.309, -.012, 0), (.318, -.004, 0), (.318, .010, 0), (.309, .018, 0)], .0022, "SteelRaw", .006, 6)], z=20)
    return ps+rot(l, z=lever)
@asset("SM_Prop_Drum", (.72, -1.42, 1.12), (0, 0, .42), 48, close=((-.1, -.85, .62), (0, -.25, .45), 44))
def drum():
    ps = _drum_shell(((-150, .47, .085, .11, .020), (15, .73, .05, .06, .012), (-38, .16, .07, .05, .010)))
    ps += move(_drum_lid(), z=.866)+move(_drum_ring(), z=.862)
    ps += [csign("CORROSIVE", .43, .2862, (0, 0, .500)), csign("w_corrosive", .100, .2866, (0, 0, .386), -109), csign("tag_maint", .066, .2866, (0, 0, .386), -82)]
    return ps, [((0, 0, .44), (.52, .52, .88))]
@asset("SM_Prop_DrumTipped", (1.45, -1.75, 1.15), (.16, -.08, .18), 44)
def drum_tipped():
    ps = _drum_shell(((-118, .44, .15, .13, .024), (60, .80, .10, .07, .018), (150, .20, .08, .08, .014)), True)
    ps += [csign("CORROSIVE", .43, .2862, (0, 0, .500), 28), csign("w_corrosive", .100, .2866, (0, 0, .386), 10)]
    rot(ps, y=90); rot(ps, x=14); ps = move(ground(ps), x=-.56); rot(ps, z=-14)
    ps += move(ground(_drum_ring(-120)), .58, -.36, 0); l = ground(rot(_drum_lid(), z=70)); ps += move(ground(rot(l, x=-4.3)), .68, .115, 0)
    return ps, [((-.13, .03, .29), (.90, .58, .58), (0, 0, -14))]

def _corner_arc(w, d, r, off, t, z0, z1, mat, bv=.004, ext=.05):
    """Wrap-around corner guards for an upright rounded box (all four corners)."""
    n = 6; arc = [math.radians(90*i/n) for i in range(n+1)]; R1, R0 = r+off, r+off-t
    o = [(ext*-1, R1)][:0]; o = [(R1*math.cos(a), R1*math.sin(a)) for a in arc]; o = [(R1, -ext)]+o+[(-ext, R1)]; i = [(R0*math.cos(a), R0*math.sin(a)) for a in arc]; i = [(R0, -ext)]+i+[(-ext, R0)]
    out = []
    for k, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        p = poly(o+i[::-1], z1-z0, 'Z', (0, 0, z0), mat, bv, 2); p.rot(z=90*k); out.append(p.move(sx*(w/2-r), sy*(d/2-r)))
    return out
def _latch(x, y, z, k=1.0):
    """Butterfly twist latch across a parting line at height z, front towards -Y."""
    g = "SteelRaw"; ps = [poly(rr(.074, .062, .008, (0, -.046)), .004, 'Y', (0, -.004, 0), "SteelGalv", .001, 1), poly(rr(.074, .034, .008, (0, .030)), .004, 'Y', (0, -.004, 0), "SteelGalv", .001, 1)]
    ps += [poly(rr(.040, .080, .006, (0, -.008)), .006, 'Y', (0, -.011, 0), g, .0015), cyl(.0145, .012, (0, -.010, -.034), '-Y', g, .0012, 18), box(.034, .012, .010, (0, -.010, .031), g, .002)]
    ps.append(poly([(-.031, .008), (-.024, .015), (-.008, .0095), (.008, .0095), (.024, .015), (.031, .008), (.031, -.008), (.024, -.015), (.008, -.0095), (-.008, -.0095), (-.024, -.015), (-.031, -.008)], .006, 'Y', (0, -.027, -.034), g, .0018))
    ps += [cyl(.0042, .003, (sx*.029, -.004, z_), '-Y', "SteelDark", .001, 10) for sx in (-1, 1) for z_ in (-.068, -.026, .040)]
    if k != 1:
        for p in flat(ps): p.M = Matrix.Scale(k, 4) @ p.M
    return move(ps, x, y, z)
def _case_handle(L=.15, drop=.055):
    """Spring handle on a recessed plate; back at y = 0, faces -Y."""
    ps = [poly(rr(L+.05, drop+.050, .010, (0, -.012)), .004, 'Y', (0, -.004, 0), "SteelGalv", .0012, 1), wire([(-L/2, -.012, 0), (-L/2, -.016, -drop), (L/2, -.016, -drop), (L/2, -.012, 0)], .0045, "SteelRaw", .012, 8), place([tube(.0098, .0044, L-.036, (0, 0, -(L-.036)/2), 'Z', "Rubber", .002, 14)], (0, -.016, -drop), (1, 0, 0))]
    ps += [box(.026, .014, .020, (s*L/2, -.010, .001), "SteelGalv", .003) for s in (-1, 1)]+[cyl(.0042, .003, (s*(L/2+.015), -.004, z), '-Y', "SteelDark", .001, 10) for s in (-1, 1) for z in (.006, -drop-.022)]
    return ps
@asset("SM_Prop_Crate", (1.05, -1.45, .95), (0, 0, .22), 40, close=((.42, -.80, .52), (.22, -.28, .32), 38))
def crate(W=1.0, D=.6, H=.5, label="PUMP"):
    """Moulded transit case: drafted ribbed tub, tongue-and-groove lid, twist latches, end handles."""
    m, k = "PlasticGrey", "PlasticBlack"; zp = H*.66; r = .055; e = .014; w, d = W-2*e, D-2*e; ps = []
    ps.append(zloft([(.016, w-.052, d-.052, r-.012), (.024, w-.034, d-.034, r-.006), (.050, w-.026, d-.026, r), (zp-.030, w-.012, d-.012, r), (zp-.026, W-.006, D-.006, r+.006), (zp-.004, W-.006, D-.006, r+.006)], m, .003, seg=2)); calm(ps[-1], .60)
    ps.append(zloft([(zp-.005, w-.004, d-.004, r), (zp+.005, w-.004, d-.004, r)], "Rubber", 0))
    ps.append(zloft([(zp+.004, W-.006, D-.006, r+.006), (zp+.026, W-.006, D-.006, r+.006), (zp+.030, w-.012, d-.012, r), (H-.036, w-.022, d-.022, r), (H-.018, w-.050, d-.050, r-.014), (H-.018, w-.050, d-.050, r-.014)][:-1], m, .003)); calm(ps[-1], .60)
    # lid: raised stacking plateau with a sunk label field and three grip ribs
    ps.append(poly(rr(w-.13, d-.13, .035), .014, 'Z', (0, 0, H-.0185), m, .004, 3, holes=[rr(.300, .180, .014, (w*.5-.255, 0))])); calm(ps[-1], .62); ps.append(poly(rr(.296, .176, .013, (w*.5-.255, 0)), .004, 'Z', (0, 0, H-.0185), "PaintAccent", .001, 1))
    for i in range(4): ps.append(poly(slot(w*.42, .026), .007, 'Z', (-w*.16, -.135+.09*i, H-.006), m, .0028, 2))
    for sx in (-1, 1):
        for sy in (-1, 1): ps.append(poly(rr(.070, .070, .014, (sx*(w/2-.105), sy*(d/2-.105))), .012, 'Z', (0, 0, H-.0055), k, .003))
    # tub ribs: paired verticals carry stacking load down to the feet
    for x in (-.405, -.345, -.075, .075, .345, .405):
        for s in (-1, 1): ps.append(poly([(0, 0), (s*.022, .014), (s*.022, zp-.111), (0, zp-.094)], .018, 'X', (x*W-.009, s*(d/2-.011), .060), m, .003))
    for s in (-1, 1):
        for x in (-.21, .21): ps.append(poly(rr(.20, zp*.42, .016), .010, 'Y', (x*W, s*(d/2-.012)-(.010 if s < 0 else 0), zp*.40), m, .003))
        for y in (-.20, .20): ps.append(poly([(0, 0), (.022*s, .014), (.022*s, zp-.111), (0, zp-.094)], .018, 'Y', (s*(w/2-.011), y*D/.6-.009, .060), m, .003))
    ps += _corner_arc(w, d, r, .004, .014, .030, .110, k); ps += _corner_arc(w, d, r, .003, .013, H-.095, H-.034, k)
    for sx in (-1, 1):
        for sy in (-1, 1): ps.append(cyl(.026, .020, (sx*(w/2-.085), sy*(d/2-.085), 0), 'Z', "Rubber", .004, 20))
    for x in (-.27, .27): ps += _latch(x*W, -(D/2-.0035), zp)
    for s in (-1, 1): ps += move(rot(_latch(0, 0, 0), z=90*s), s*(W/2-.0035), -.150, zp); ps += move(rot(_case_handle(), z=90*s), s*(w/2-.010), .045, zp*.66)
    for x in (-.30, 0, .30): ps += [cyl(.0075, .090, (x*W-.045, D/2+.002, zp), 'X', "SteelRaw", .001, 12), box(.080, .006, .050, (x*W, D/2-.003, zp-.022), "SteelGalv", .0015), box(.080, .006, .050, (x*W, D/2-.003, zp+.022), "SteelGalv", .0015)]
    ps += [cyl(.014, .008, (0, -(D/2-.004), zp-.055), '-Y', k, .002, 18), poly(circle(.009, n=6), .004, 'Y', (0, -(D/2-.004)-.012, zp-.055), "SteelRaw", .0008, 1), box(.050, .012, .044, (0, -(d/2-.010), zp-.055), k, .003)]      # pressure relief valve
    ps += move(sign("tag_maint", .085, (0, 0, 0), backing=False), -.235, -(d/2+.0095), zp*.40)
    if label: ps += move(rot(sign(label, .270, (0, 0, 0), backing=False), x=-90), w*.5-.255, 0, H-.0145)
    return ps, [((0, 0, H/2), (W, D, H))]
@asset("SM_Prop_CrateSmall", (.62, -.85, .60), (0, 0, .13), 38)
def crate_small():
    """Sheet-steel instrument case: extruded edge rails, ball corners, carrying handle on top."""
    W, D, H = .48, .34, .30; zp = .205; g, b = "PaintGreen", "SteelRaw"; ps = []
    for z0, z1 in ((.012, zp-.003), (zp+.003, H-.004)):
        ps.append(zloft([(z0, W-.016, D-.016, .006), (z1, W-.016, D-.016, .006)], g, .002, n=2))
        for s in (-1, 1):
            zz = (z0+z1)/2; h = z1-z0
            for sw in ((-.26, .26) if s < 0 and z0 < .1 else (-.26, 0, .26)): ps.append(poly(rr(.016, h-.060, .0075), .005, 'Y', (sw*W, s*(D/2-.008)-(.005 if s < 0 else 0), zz), g, .002))
    for z in (.010, zp-.012, zp+.012, H-.010):                                                             # extruded rails around each half
        ps.append(poly(rr(W, D, .010, n=3), .018, 'Z', (0, 0, z-.009), b, .003, 2, holes=[rr(W-.030, D-.030, .006, n=3)]))
    ps.append(zloft([(zp-.004, W-.012, D-.012, .006), (zp+.004, W-.012, D-.012, .006)], "Rubber", 0))
    for sx in (-1, 1):
        for sy in (-1, 1):
            ps.append(box(.013, .013, H-.030, (sx*(W/2-.0065), sy*(D/2-.0065), H/2), b, .003))
            for z in (.016, H-.016): ps.append(box(.036, .036, .034, (sx*(W/2-.0145), sy*(D/2-.0145), z), b, .008, 3))
            ps.append(cyl(.013, .012, (sx*(W/2-.045), sy*(D/2-.045), 0), 'Z', "Rubber", .003, 16))
    for x in (-.135, .135): ps += _latch(x, -(D/2+.0005), zp, .72)
    ps += [box(.080, .006, .044, (x, D/2+.002, zp), b, .0015) for x in (-.13, .13)]+[cyl(.0060, .080, (x-.04, D/2+.006, zp), 'X', b, .001, 12) for x in (-.13, .13)]
    ps += [wire([(-.070, 0, H-.002), (-.070, 0, H+.034), (.070, 0, H+.034), (.070, 0, H-.002)], .0055, b, .014, 10), place([tube(.0125, .0054, .100, (0, 0, -.05), 'Z', "Rubber", .003, 16)], (0, 0, H+.034), (1, 0, 0))]+[lathe([(0, 0), (.015, 0), (.013, .008), (0, .008)], (s*.070, 0, H-.0045), 'Z', b, .0015, 16) for s in (-1, 1)]
    ps += [box(.110, .004, .062, (0, -(D/2-.006), .105), "SteelRaw", .001)]+move(sign("P102", .100, (0, 0, 0), backing=False), 0, -(D/2-.0065), .105)
    return ps, [((0, 0, H/2), (W, D, H))]

# ================================================================== tools and tool storage
@asset("SM_Prop_Wrench", (.16, -.62, .46), (0, 0, .01), 44)
def wrench(): return t_pipewrench(.60), None

def _grinder():
    """Angle grinder lying on its gear head and tail; disc edge up at an angle. Body along X, head at -X."""
    b = "PaintGreen"; ps = [place([lathe([(0, 0), (.0300, 0), (.0330, .004), (.0330, .030), (.0310, .034), (.0310, .115), (.0270, .124), (.0255, .165), (.0275, .205), (.0275, .238), (.0240, .246), (0, .246)], mat=b, bv=.002, n=32, seg=2)], (-.135, 0, 0), (1, 0, 0))]
    ps += [place([tube(.0345, .031, .0035, (0, 0, .040+.008*i), 'Z', "PlasticBlack", .0008, 32)], (-.135, 0, 0), (1, 0, 0)) for i in range(5)]                                      # cooling slots band
    ps += [loft([[(x, y, z) for y, z in rr(w, h, .012, (0, c))] for x, w, h, c in ((-.130, .064, .060, 0), (-.150, .062, .058, 0), (-.185, .054, .052, -.002), (-.204, .036, .034, -.004))], "SteelRaw", .003, 2)]
    ps += screws([(-.1295-.004, y, z) for y, z in ()]); ps += [cyl(.0085, .020, (-.168, 0, .024), 'Z', "SteelDark", .0015, 16), cyl(.022, .024, (-.172, 0, -.046), 'Z', "SteelRaw", .002, 24)]     # spindle lock, bearing nose
    ps += [cyl(.0625, .0030, (-.172, 0, -.0560), 'Z', "SteelDark", .0004, 56), cyl(.0190, .0050, (-.172, 0, -.0610), 'Z', "SteelRaw", .001, 24), cyl(.0070, .010, (-.172, 0, -.0660), 'Z', "SteelRaw", .0008, 12), cyl(.040, .0034, (-.172, 0, -.0562), 'Z', "Paper", .0002, 40)]
    n = 26; a = [math.radians(-95+190*i/n) for i in range(n+1)]                                               # half guard: rim band and web
    o = [(.0690*math.cos(t), .0690*math.sin(t)) for t in a]+[(.0672*math.cos(t), .0672*math.sin(t)) for t in a[::-1]]; ps.append(poly(o, .022, 'Z', (-.172, 0, -.0640), "SteelGalv", .0005, 1))
    o = [(.0685*math.cos(t), .0685*math.sin(t)) for t in a]+[(.0205*math.cos(t), .0205*math.sin(t)) for t in a[::-1]]; ps.append(poly(o, .0018, 'Z', (-.172, 0, -.0435), "SteelGalv", .0005, 1)); ps.append(tube(.0255, .0218, .010, (-.172, 0, -.0440), 'Z', "SteelGalv", .001, 28))
    ps += [place([lathe([(0, 0), (.006, 0), (.006, .014), (.020, .016), (.021, .020), (.0145, .026), (.0135, .060), (.0155, .092), (.0165, .108), (.0125, .116), (0, .116)], mat="PlasticBlack", bv=.0012, n=20)], (-.166, .028, 0), (0, 1, .12))]
    ps += [box(.046, .015, .008, (-.055, 0, .0325), "PlasticBlack", .002), box(.018, .012, .007, (-.050, 0, .0380), "PaintAccent", .002), box(.075, .001, .024, (-.020, -.0312, .0), "PaintAccent", .0003, 1)]
    ps.append(place([lathe([(0, 0), (.0100, 0), (.0072, .040), (.0050, .042), (0, .042)], mat="Rubber", bv=.0008, n=14)], (.110, 0, 0), (1, 0, 0))); return ps
def _rest(g, tail):
    """Tip a tool about Y until its tail (last `tail` parts) and its head both touch the floor."""
    lo, hi = 0.0, 40.0
    for _ in range(14):
        m = (lo+hi)/2; q = rot([p.copy() for p in g], y=m); a, b = bounds(q[:-tail])[0].z, bounds(q[-tail:])[0].z
        if b > a: lo = m
        else: hi = m
    return ground(rot(g, y=lo))
@asset("SM_Prop_GrinderSet", (.30, -.78, .55), (.02, -.02, .02), 44)
def grinder_set():
    g = _grinder(); b0 = g.pop(0); boot = g.pop(-1); g = _rest(rot(g+[b0, boot], x=-68), 2); ps = move(g, -.03, .06, 0); e = ps[-1].M @ Vector((0, 0, .040)); d = (ps[-1].M.to_3x3() @ Vector((0, 0, 1))); r = .0044
    ps.append(sweep(fcurve([e, e+d*.05+Vector((0, 0, -.006)), (.265, .06, r), (.33, -.01, r), (.28, -.115, r), (.15, -.135, r), (.09, -.09, r), (.15, -.055, r+.0005), (.255, -.095, r*3.05), (.35, -.150, r), (.37, -.19, r)], r, 10), r, "Rubber", 10))
    ps += move(rot(place([lathe([(0, 0), (.008, 0), (.012, .010), (.0185, .022), (.0185, .046), (0, .046)], mat="PlasticBlack", bv=.0015, n=20)]+[box(.0015, .006, .020, (x, 0, .055), "Brass", .0004, 1) for x in (-.007, .007)], (0, 0, 0), (0, 0, 1)), x=90), .372, -.190, .0186)
    # loose discs: a stack of three, one leaning on the stack, flange spanner
    def disc(m="SteelDark"): return [lathe([(.011, 0), (.024, .0014), (.0625, .0014), (.0625, .0040), (.024, .0040), (.011, .0026), (.011, 0)], mat=m, bv=.0003, n=56), lathe([(.012, .0032), (.022, .0046), (.043, .0046), (.043, .0040), (.012, .0026), (.012, .0032)], mat="Paper", bv=0, n=40), tube(.0135, .0105, .0040, (0, 0, .0010), 'Z', "SteelGalv", .0003, 20)]
    for i in range(3): ps += move(rot(disc("SteelDark" if i != 1 else "Rust"), z=50*i), -.235+.006*i, -.105-.004*i, .0044*i)
    l = rot(disc(), y=9.3); ps += move(ground(l), -.147, -.112, 0)
    s = [poly([(-.055, -.007), (.030, -.009), (.045, -.022), (.062, -.022), (.052, -.008), (.052, .008), (.062, .022), (.045, .022), (.030, .009), (-.055, .007), (-.062, 0)], .0045, 'Z', (0, 0, 0), "SteelRaw", .0008), cyl(.0028, .009, (.053, -.017, 0), 'Z', "SteelDark", .0004, 10), cyl(.0028, .009, (.053, .017, 0), 'Z', "SteelDark", .0004, 10)]
    ps += move(rot(s, z=24), .02, -.165, 0)
    # goggles
    L = [[(x*k, y*k, z) for x, y in rr(.150, .062, .026, n=6)] for z, k in ((.030, 1.0), (.012, .98), (0, .88))]
    gg = [loft(L, "Rubber", .002, 2), poly(rr(.134, .048, .020, n=6), .004, 'Z', (0, 0, .0285), "Lens", .001, 1), poly(rr(.150, .063, .026, n=6), .005, 'Z', (0, 0, .029), "PlasticBlack", .0015, 2, holes=[rr(.130, .044, .019, n=6)])]
    gg += [cyl(.0070, .004, (sx*.045, sy*.0265, .033), 'Z', "PlasticBlack", .001, 12) for sx in (-1, 1) for sy in (-1, 1)]
    st = [(-.073, 0, .012), (-.098, .030, .010), (-.080, .095, .011), (0, .125, .010), (.085, .090, .011), (.100, .025, .010), (.073, 0, .012)]; C = curve(st, 8)
    gg.append(sheet(lambda u, v: C[min(len(C)-1, int(u*(len(C)-1)+.5))]+Vector((0, 0, (v-.5)*.019)), len(C)-1, 1, .0016, "Fabric"))
    ps += move(rot(gg, z=-22), .13, .185, 0)
    return ps, None

def _drawer_front(w, h, m="PaintDark"):
    """Folded drawer front, back at y = 0, with a full-width pull rail and label holder."""
    ps = [poly(rr(w, h, .004, n=2), .014, 'Y', (0, -.014, 0), m, .0025)]
    ps.append(poly([(-.013, h/2-.030), (-.026, h/2-.026), (-.031, h/2-.010), (-.027, h/2-.003), (-.013, h/2-.003), (-.013, h/2-.007), (-.0245, h/2-.007), (-.0275, h/2-.011), (-.0235, h/2-.0225), (-.013, h/2-.0255)], w-.020, 'X', (-(w-.020)/2, 0, 0), "SteelGalv", .0008, 1))
    if h > .09: ps.append(box(.075, .003, .022, (-w*.28, -.0150, -h*.14), "SteelRaw", .0008, 1)); ps += sign(_part(), .066, (-w*.28, -.0137, -h*.14), backing=False)
    return ps
def _drawer_box(w, d, h, m="SteelGalv"):
    """Open drawer tray behind its front (front plane at y = 0, tray runs to +Y), floor at z = 0."""
    t = .0022; ps = [box(w, d, t, (0, d/2, t/2), m, .0006, 1), box(w, t, h, (0, d-t/2, h/2), m, .0006, 1)]
    for s in (-1, 1): ps += [box(t, d, h, (s*(w/2-t/2), d/2, h/2), m, .0006, 1), box(.010, d*.94, .020, (s*(w/2+.006), d*.50, h*.42), "SteelRaw", .001, 1)]
    return ps
@asset("SM_Prop_ToolCart", (1.15, -1.62, 1.55), (.02, -.04, .50), 42, close=((.45, -1.02, 1.42), (0, -.18, .82), 46))
def tool_cart():
    """Five-drawer service trolley with the second drawer run out and tools on the mat."""
    W, D, Z0, Z1 = .70, .44, .155, .885; m, a = "PaintDark", "PaintAccent"; ps = []
    for s in (-1, 1): ps.append(box(.004, D-.02, Z1-Z0, (s*(W/2-.004), 0, (Z0+Z1)/2), m, .001)); ps.append(poly(rr(D-.13, .46, .020, (0, (Z0+Z1)/2)), .006, 'X', (s*(W/2+.0005)-.003, 0, 0), m, .003))
    ps += [box(W-.01, .004, Z1-Z0, (0, D/2-.012, (Z0+Z1)/2), m, .001), box(W-.01, D-.02, .006, (0, 0, Z0+.003), m, .001), box(W-.01, D-.02, .006, (0, 0, Z1-.003), m, .001)]
    post = [(-.030, -.030), (.012, -.030), (.030, -.012), (.030, .030), (.018, .030), (.018, -.006), (.006, -.018), (-.030, -.018)]                                        # folded corner posts
    for sx in (-1, 1):
        for sy in (-1, 1):
            o = [(x*sx, -y*sy if sy > 0 else y) for x, y in post]; o = [(x, (y if sy < 0 else y)) for x, y in o]; ar = sum(o[i-1][0]*o[i][1]-o[i][0]*o[i-1][1] for i in range(len(o)))
            ps.append(poly(o if ar > 0 else o[::-1], Z1-Z0+.028, 'Z', (sx*(W/2-.022), sy*(D/2-.020)+(0), Z0-.014), a, .003, 2)); ps += bolts([(sx*(W/2-.034), -(D/2+.010), z) for z in (Z0+.012, Z1-.012)] if sy < 0 else [], '-Y', .0055)
    ps.append(poly([(-W/2+.01, -.030), (W/2-.01, -.030), (W/2-.01, .012), (-W/2+.01, .012)], .020, 'Y', (0, -D/2-.004, Z0), a, .003)); ps.append(box(W-.02, .020, .042, (0, D/2-.006, Z0-.009), a, .003))
    for s in (-1, 1): ps.append(box(.020, D-.04, .042, (s*(W/2-.010), 0, Z0-.009), a, .003))
    # drawers
    hs_, z, dw = (.075, .075, .105, .165, .225), Z1-.012, W-.112; yf = -D/2+.004
    for i, h in enumerate(hs_):
        zc = z-h/2; f = _drawer_front(dw, h-.006); z -= h
        if i == 1:
            out = .285; ps += move(f, 0, yf-out, zc); t = _drawer_box(dw-.030, D-.05, h-.022); ps += move(t, 0, yf-out, zc-h/2+.008); zz, yy = zc-h/2+.0105, yf-out; k = []
            for s in (-1, 1): ps += [box(.008, D-.06, .026, (s*(dw/2+.002), yf+D/2-.03, zc-.005), "SteelRaw", .001)]
            for j in range(9): s_ = .010+.0016*j; k += move(t_socket(s_, .030+.0012*j), -.205+sum(.0215+.0034*q for q in range(j)), .050, 0)
            for j in range(7): s_ = .010+.0014*j; k += move(t_socket(s_*.9, .050), -.200+sum(.024+.003*q for q in range(j)), .105, 0)
            k += [box(.40, .020, .010, (-.055, .0515, .002), "SteelGalv", .001), move(rot(t_ratchet(.24), z=4), -.09, .165, 0), move(rot(t_ratchet(.17), z=184), .10, .200, 0), move(rot(t_spanner(.24, .022), z=96), .200, .150, 0), move(rot(t_spanner(.20, .018), z=88), .240, .130, 0), move(rot(t_spanner(.18, .016), z=79), .165, .120, 0), move(t_tape(.032, .018), -.16, .230, 0)]
            ps += move(k, 0, yy, zz)
        else: ps += move(f, 0, yf, zc)
    ps += move([cyl(.011, .006, (0, 0, 0), '-Y', "SteelRaw", .001, 18), box(.003, .003, .010, (0, -.006, 0), "SteelDark", .0004)], dw/2-.03, yf-.013, Z1-.052)
    # top tray with rubber mat, end handle
    ps.append(poly(rr(W+.030, D+.040, .030), .044, 'Z', (0, 0, Z1), a, .005, 3, holes=[rr(W+.006, D+.016, .020)])); ps.append(poly(rr(W+.008, D+.018, .020), .008, 'Z', (0, 0, Z1), "Rubber", 0, 1))
    for i in range(27): ps.append(box(W-.01, .0032, .0024, (0, -D/2+.012+(D-.024)*i/26, Z1+.0086), "Rubber", .0008, 1, slice=9))
    ps += [sweep(fillet([(W/2+.010, -.150, Z1-.060), (W/2+.085, -.150, Z1+.020), (W/2+.085, .150, Z1+.020), (W/2+.010, .150, Z1-.060)], .035), .0125, "SteelGalv", 14)]
    for s in (-1, 1): ps += [box(.008, .046, .060, (W/2+.004, s*.150, Z1-.066), "SteelGalv", .002)]+bolts([(W/2+.008, s*.150+q, Z1-.066) for q in (-.016, .016)], 'X', .005)
    ps.append(place([tube(.0165, .0122, .200, (0, 0, -.10), 'Z', "Rubber", .003, 18)], (W/2+.085, 0, Z1+.020), (0, 1, 0)))
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))): ps += move(castor(.050, (20, -35, 0, 0)[i], sy < 0), sx*(W/2-.075), sy*(D/2-.070), .1455)
    # loose tools on the mat
    zt = Z1+.0098
    ps += move(rot(t_hammer(.30), z=22), -.13, .06, zt)+move(rot(t_adjustable(.25), z=-12), .06, -.095, zt)+move(rot(t_driver(.24, .0145), z=8), -.17, -.130, zt)+move(rot(t_driver(.19, .012, "PaintRed", False), z=-3), -.18, -.170, zt)
    ps += move(rot(t_rag(.24, .20, .030, s=3), z=30), .215, .070, zt)+move(t_can(.0325, .20, "PaintBlue"), .285, -.150, zt)+move(rot(t_torch(.22), z=62), .150, .02, zt)+move(t_tape(.043, .024), -.285, .150, zt)
    return ps, [((0, 0, .47), (W+.03, D+.04, .94)), ((0, -.36, .78), (dw, .29, .10))]

@asset("SM_Prop_Toolbox", (.40, -.80, .98), (0, 0, .13), 40)
def toolbox():
    """Cantilever steel toolbox, opened: two tiers of trays on parallel arms over a deep bottom bin."""
    m = "PaintGreen"; L = .46; ps = []; t = .0022
    def tray(w, d, h, div=()):
        o = [box(w, d, t, (0, 0, t/2), m, .0005, 1)]
        for s in (-1, 1): o += [box(w, t, h, (0, s*(d/2-t/2), h/2), m, .0006, 1), box(t, d, h, (s*(w/2-t/2), 0, h/2), m, .0006, 1), sweep([(-w/2, s*(d/2-.001), h), (w/2, s*(d/2-.001), h)], .0028, m, 8), sweep([(s*(w/2-.001), -d/2, h), (s*(w/2-.001), d/2, h)], .0028, m, 8)]
        for x in div: o.append(box(t, d-.004, h*.85, (x, 0, h*.43), "SteelGalv", .0005, 1))
        return o
    ps += tray(L, .210, .115); ps += [poly(slot(L*.78, .020), .004, 'Y', (0, s*.105-(.004 if s < 0 else 0), .060), m, .0018, 2) for s in (-1, 1)]
    ps += [box(L-.03, .016, .006, (0, s*.085, -.002), "SteelDark", .002) for s in (-1, 1)]
    T1, T2 = (.118, .124), (.222, .187)                                                                        # (y offset, z) of tray tiers
    for s in (-1, 1):
        ps += move(tray(L-.004, .104, .050, (-.09, .07)), 0, s*T1[0], T1[1]); ps += move(tray(L-.004, .104, .050, (.02,) if s < 0 else ()), 0, s*T2[0], T2[1])
        for x in (-1, 1):                                                                                     # parallelogram arms on both ends
            X = x*(L/2+.0035); q = 'X' if x > 0 else '-X'
            for (y0, z0), (y1, z1) in (((.035, .085), (T1[0]-.035, T1[1]+.030)), ((.075, .085), (T1[0]+.005, T1[1]+.030)), ((T1[0]-.010, T1[1]+.026), (T2[0]-.035, T2[1]+.030)), ((T1[0]+.030, T1[1]+.026), (T2[0]+.005, T2[1]+.030))):
                a, b = Vector((0, s*y0, z0)), Vector((0, s*y1, z1)); dd = b-a; ps.append(rot([poly(slot(dd.length+.016, .014), .0025, 'X', (-.00125, 0, 0), "SteelRaw", .0006, 1)], x=math.degrees(math.atan2(dd.z, dd.y)))[0].move(X+x*(.0028 if y0 > .1 else 0), (a.y+b.y)/2, (a.z+b.z)/2))
                ps += [cyl(.0052, .0045, (X+x*(.0028 if y0 > .1 else 0), p.y, p.z), q, "SteelDark", .001, 12) for p in (a, b)]
        ps.append(wire([(-.155, s*(T2[0]+.052), T2[1]+.040), (-.155, s*(T2[0]+.082), T2[1]+.012), (.155, s*(T2[0]+.082), T2[1]+.012), (.155, s*(T2[0]+.052), T2[1]+.040)], .0052, "SteelRaw", .016, 10))   # half handles folded outward
        ps += [box(.022, .012, .018, (x, s*(T2[0]+.054), T2[1]+.040), "SteelGalv", .002) for x in (-.155, .155)]
    # contents
    k = [move(rot(t_hammer(.30), z=6), -.02, .035, .012), move(rot(t_pipewrench(.34), z=-4), .00, -.045, .010), move(t_tape(.040, .022), .17, .030, .004), move(rot(t_torch(.20), z=12), .10, .075, .006)]
    y1, z1 = T1[0], T1[1]+.004; y2, z2 = T2[0], T2[1]+.004
    k += [move(rot(t_driver(.20, .013, c), z=r_), -.02+.01*i, -y2-.030+.020*i, z2) for i, (c, r_) in enumerate((("PaintAccent", 2), ("PaintRed", -3), ("PaintAccent", 3)))][:3]
    k += [move(rot(t_pliers(.17), z=4), .14, -y2+.012, z2), move(t_spanner(.26, .024), -.03, y2+.018, z2), move(rot(t_spanner(.22, .020), z=3), -.02, y2-.014, z2), move(rot(t_spanner(.18, .017), z=-6), .02, y2-.036, z2)]
    for i in range(6): k.append(move(t_socket(.011+.0018*i, .030), -.200+.024*i, -y1-.012, z1))
    for i in range(14): k.append(bolt((R(-.06, .05), -y1+R(-.036, .036), z1+R(0, .006)), ('Z', 'X', 'Y')[i % 3], R(.0045, .0065), ("SteelGalv", "SteelDark", "Brass")[i % 3]))
    k += [move(rot(t_adjustable(.17), z=8), .145, -y1, z1), move(rot(t_pliers(.16), z=172), -.14, y1, z1), move(rot(t_rag(.10, .08, .02, s=9), z=10), .0, y1, z1), move(t_can(.022, .08, "SteelGalv", "PaintRed"), .13, y1, z1), move(t_tin(.025, .036), .185, y1, z1)]
    ps += k; ps = move(ps, z=.006)
    ps += [cyl(.011, .008, (sx*.20, sy*.085, 0), 'Z', "Rubber", .002, 14) for sx in (-1, 1) for sy in (-1, 1)]
    return ps, None

# ================================================================== containers
@asset("SM_Prop_Jerrycan", (.55, -.85, .62), (0, 0, .22), 38)
def jerrycan(m="PaintGreen"):
    """20 l steel can: two pressed half shells with a flanged seam, three-bar handle, cam spout."""
    ps = [zloft([(0, .300, .118, .030), (.012, .330, .146, .040), (.040, .338, .154, .042), (.360, .338, .154, .042), (.385, .330, .146, .040), (.402, .292, .112, .030)], m, .003, n=11)]; calm(ps[0], .72)
    o, i = rr(.352, .412, .036, (0, .201), 6), rr(.330, .392, .030, (0, .201), 6); ps.append(poly(o, .0045, 'Y', (0, -.00225, 0), m, .0012, 1, holes=[i]))                                        # weld seam around the narrow sides
    for s in (-1, 1):                                                                                     # pressed cross and rim on both faces
        y = s*.0765; q = lambda p, t: poly(p, t, 'Y', (0, y-(t if s < 0 else 0), 0), m, .0022, 2)
        ps.append(q(rr(.268, .300, .030, (0, .200), 4), .0035)); a = math.degrees(math.atan2(.20, .15))
        for k in (a, 180-a): ps.append(poly(slot(.285, .030), .0075, 'Y', (0, y-(.0075 if s < 0 else 0), 0), m, .0032, 2).rot(y=-k).move(0, 0, .200))
        ps.append(poly(circle(.034, n=20), .0085, 'Y', (0, y-(.0085 if s < 0 else 0), .200), m, .003, 2))
    for y in (-.038, 0, .038): ps.append(wire([(-.095, y, .398), (-.080, y, .436), (.060, y, .436), (.072, y, .398)], .0085, m, .022, 12))
    ps += [box(.022, .100, .020, (-.092, 0, .404), m, .005, 3), box(.020, .100, .020, (.069, 0, .404), m, .005, 3)]
    sp = [cyl(.0265, .030, (0, 0, 0), 'Z', m, .002, 24), cyl(.0300, .013, (0, 0, .026), 'Z', "SteelGalv", .003, 28), box(.018, .070, .008, (0, 0, .042), "SteelGalv", .002), box(.046, .010, .024, (0, -.034, .030), "SteelGalv", .002), box(.030, .012, .040, (0, .037, .020), "SteelGalv", .003), cyl(.0032, .070, (0, 0, 0), 'X', "SteelRaw", .0005, 8).move(-.035, .034, .016)]
    ps += move(rot(sp, y=30), .118, 0, .386); return ps, None
@asset("SM_Prop_Bucket", (.50, -.82, .66), (.01, 0, .20), 40)
def bucket():
    g = "SteelGalv"; pr = [(0, .012), (.098, .012), (.104, 0), (.107, 0), (.1085, .012), (.1170, .070), (.1190, .073), (.1186, .077), (.1390, .205), (.1412, .208), (.1405, .212), (.1500, .283)]
    ps = [lathe(pr+[(r-.0016, z) for r, z in pr[:3:-1]]+[(.106, .016), (0, .016)], mat=g, bv=.0008, n=56, slice=9), loop_wire(circle(.1510, n=56), .0042, g, 'Z', (0, 0, .284), 10)]
    for s in (-1, 1): ps += [poly(rr(.052, .040, .012), .0022, 'X', (s*.1480-.0011, 0, .255), g, .0006, 1).rot(y=s*7, about=(s*.148, 0, .255)), tube(.0085, .0042, .0060, (s*.1500-(0 if s > 0 else .006), 0, .262), 'X', g, .001, 16)]+[cyl(.0040, .0035, (s*.1490-(0 if s > 0 else .0035), y, .244), 'X', "SteelDark", .001, 8) for y in (-.016, .016)]
    a = [math.radians(180*i/22) for i in range(23)]; b = [(.1560*math.cos(t), -.171*math.sin(t), .262-.045*math.sin(t)) for t in a]                                                                     # bail resting on the front rim
    ps.append(sweep(b, .0032, "SteelRaw", 8)); k = b[8:15]; ps.append(sweep(k, .0092, "PlasticBlack", 12, radii=[.0075]+[.0098, .0092, .0096, .0092, .0098]+[.0075]))
    def rag(u, v):
        s = (u-.5)*.21; a = math.radians(48)+s/.150; L = -.10+v*.27; w = (.005+.06*abs(L))*(.8*math.sin(s*74+v*1.6)+.9*noise.noise(Vector((s*16, v*3, 1)))); L *= 1+.25*noise.noise(Vector((s*9, 5, 2))); fold = .010
        if L < -fold: r, z = .1400-.010+w*.7, .291+L*.98+fold
        elif L < fold: t = (L+fold)/(2*fold)*math.pi; r, z = .1500-.0100*math.cos(t), .291+.0070*math.sin(t)
        else: q = L-fold; r, z = .1610+max(-.0055*(1-q/.02 if q < .02 else 0), w*.9+.006*min(1, q/.04)), .291-q
        return (r*math.cos(a), r*math.sin(a), z)
    ps.append(sheet(rag, 44, 40, .0016, "Fabric"))
    h = [cyl(.0115, .40, (0, 0, .055), 'Z', "PaintAccent", .003, 14, .0100), box(.120, .032, .028, (0, 0, .045), "PlasticGrey", .005, 3)]+[cyl(.0040, .034, (x, y, .004), 'Z', "SteelDark", 0, 6) for x in np.linspace(-.050, .050, 8) for y in (-.009, 0, .009)]
    ps += move(rot(rot(h, y=24), z=128), -.022, .024, .022); return ps, None
@asset("SM_Prop_GasBottle", (.90, -1.9, 1.30), (0, 0, .78), 58, close=((.38, -.62, 1.62), (0, 0, 1.40), 40))
def gas_bottle():
    r = .115; m = "PaintDark"; dome = [(.040+.075*math.cos(t)**.85, 1.200+.172*math.sin(t)) for t in [math.pi/2*i/12 for i in range(12)]]; pr = [(0, .035), (.060, .030), (.090, .034), (.108, .052), (r, .080)]+dome+[(.040, 1.378), (.038, 1.400), (0, 1.400)]
    ps = [lathe(pr, mat=m, bv=0, n=56, slice=.2, smooth=60), tube(.1165, .104, .058, (0, 0, 0), 'Z', m, .004, 56)]
    sh = [(r+.0009, 1.180)]+[(a+.0009, b+.0004) for a, b in dome]; ps.append(lathe(sh+[(a-.004, b-.002) for a, b in sh[::-1]]+[sh[0]], mat="PaintWhite", bv=0, n=56, slice=9))         # shoulder colour
    ps += [tube(.0455, .0370, .034, (0, 0, 1.372), 'Z', "SteelRaw", .002, 32), lathe([(0, 1.398), (.0165, 1.398), (.0165, 1.412), (.0125, 1.418), (.0125, 1.470), (.0165, 1.474), (.0165, 1.490), (0, 1.490)], mat="Brass", bv=.0015, n=20)]
    ps += [poly(circle(.0185, n=6), .012, 'Z', (0, 0, 1.402), "Brass", .0015, 1), cyl(.0120, .034, (0, 0, 1.442), '-Y', "Brass", .001, 18), poly(circle(.0165, n=6), .012, 'Y', (0, -.046, 1.442), "Brass", .0012, 1), cyl(.0095, .022, (0, 0, 1.450), 'Y', "Brass", .001, 14), tube(.0145, .0050, .008, (0, .018, 1.450), 'Y', "SteelRaw", .001, 12)]
    ps += handwheel(.034, (0, 0, 1.512), 'Z', "PaintAccent", 5)
    n = 30; a = [math.radians(-55+290*i/n) for i in range(n+1)]                                               # tulip guard with a service opening at the front
    def gd(u, v):
        t = math.radians(-52+284*u); k = 1-.55*max(0, 1-min(u, 1-u)/.12)**2; z = 1.372+v*.185*k; q = .0580+.020*math.sin(min(1, v*1.5)*math.pi/2); return (q*math.cos(t), q*math.sin(t), z)
    ps += [sheet(gd, 44, 8, .0040, m)]; e = [gd(i/60, 1) for i in range(61)]; ps.append(sweep(e, .0055, m, 8)); ps.append(tube(.0610, .0440, .010, (0, 0, 1.368), 'Z', m, .003, 36))
    ps += [csign("PRESSURE", .26, r+.0016, (0, 0, .93)), csign("w_pressure", .105, r+.0016, (0, 0, .82)), csign("tag_maint", .060, r+.0016, (0, 0, .815), -30)]
    ps += [tube(r+.0012, r-.002, .010, (0, 0, z), 'Z', "Rubber", .001, 56) for z in (.36, .74)]
    return ps, [((0, 0, .77), (.23, .23, 1.54))]

@asset("SM_Prop_Extinguisher", (.62, -1.0, .20), (0, -.08, .0), 44, floor=False)
def extinguisher():
    y = -.112; r = .078; m = "PaintRed"; pr = [(0, -.290), (.048, -.292), (.066, -.286), (.076, -.268), (r, -.250), (r, .115), (.074, .146), (.060, .172), (.038, .188), (.026, .192), (.026, .204), (0, .204)]
    ps = [lathe(pr, (0, y, 0), mat=m, bv=0, n=48, smooth=60), tube(r-.002, r-.010, .022, (0, y, -.304), 'Z', "PlasticBlack", .003, 48)]
    b = "SteelRaw"; ps += [lathe([(0, 0), (.024, 0), (.024, .014), (.019, .018), (.019, .052), (0, .052)], (0, y, .200), 'Z', "Brass", .002, 24), poly(circle(.0270, n=6), .012, 'Z', (0, y, .204), "Brass", .002, 1)]
    ps += [poly([(-.018, .238), (.018, .238), (.022, .250), (.105, .262), (.105, .268), (.020, .262), (-.018, .260)], .024, 'Y', (0, y-.012, 0), "PlasticBlack", .002), poly([(-.020, .272), (.014, .280), (.040, .300), (.108, .306), (.108, .312), (.036, .308), (.008, .290), (-.020, .284)], .022, 'Y', (0, y-.011, 0), "PlasticBlack", .002)]
    ps += [box(.010, .003, .056, (-.012, y+s*.0125, .264), b, .0008, 1) for s in (-1, 1)]+[cyl(.0035, .034, (.010, y-.017, .271), 'Y', b, .0005, 10), loop_wire(circle(.0125, n=20), .0014, b, 'X', (.010, y-.026, .258), 6)]
    ps += [cyl(.0165, .014, (0, y-.018, .226), '-Y', "SteelRaw", .0015, 24), cyl(.0140, .0012, (0, y-.032, .226), '-Y', "Paper", 0, 24), box(.0016, .001, .013, (.002, y-.0336, .229), "PaintRed", 0, rot=(0, 25, 0)), tube(.0165, .0138, .0030, (0, y-.0315, .226), '-Y', b, .0005, 24)]
    ps += [poly(circle(.0100, n=6), .012, 'X', (-.034, y, .230), "Brass", .001, 1), sweep(curve([(-.034, y, .230), (-.062, y-.004, .222), (-.092, y-.012, .150), (-.0955, y-.016, .02), (-.0935, y-.014, -.075)], 10), .0072, "Rubber", 12)]
    ps += [place([lathe([(0, 0), (.0095, 0), (.0110, .012), (.0110, .050), (.0085, .060), (.0135, .135), (.0165, .165), (.0145, .165), (.0110, .135), (0, .100)], mat="PlasticBlack", bv=.001, n=24)], (-.0935, y-.014, -.070), (.02, -.02, -1))]
    ps += [tube(r+.0024, r-.001, .016, (0, y, -.115), 'Z', "Rubber", .001, 48), box(.016, .016, .020, (-.0835, y-.012, -.107), "Rubber", .003)]
    # bracket: back channel, saddle, foot hook and a strap with an over-centre latch
    ps += [poly(rr(.074, .420, .010, (0, -.045)), .005, 'Y', (0, -.005, 0), "SteelGalv", .0012, 1), box(.030, .022, .36, (0, -.016, -.045), "SteelGalv", .002)]+bolts([(0, -.0275, .115+z) for z in (0, )]+[(x, -.005, z) for x in (0,) for z in (.150, -.240)], '-Y', .0060)
    ps += [box(.052, .175, .005, (0, -.092, -.3075), "SteelGalv", .0012), box(.052, .005, .030, (0, -.180, -.2945), "SteelGalv", .0012), box(.052, .005, .050, (0, -.008, -.285), "SteelGalv", .0012)]
    n = 40; a = [math.radians(100+340*i/n) for i in range(n+1)]; ps.append(tube(r+.0022, r-.001, .024, (0, y, .040), 'Z', "SteelGalv", .0005, 56)); ps += [box(.052, .012, .030, (.018, y-r-.004, .052), "SteelGalv", .002), box(.040, .008, .020, (.012, y-r-.0125, .052), b, .002), cyl(.0035, .032, (.036, y-r-.009, .036), 'Z', b, .0005, 10)]
    for s in (-1, 1): ps.append(box(.004, .050, .024, (s*.034, -.040, .052), "SteelGalv", .001, 1))
    ps += [csign("f_extinguisher", .085, r+.0014, (0, y, -.030)), csign("tag_maint", .052, r+.0014, (0, y, -.200), -72)]
    return ps, None

@asset("SM_Prop_FireCabinet", (.75, -1.55, .30), (0, -.08, .10), 58, floor=False)
def fire_cabinet():
    """Hose-reel cabinet: folded steel box, glazed door, reel, valve and lance inside. 0.72 x 0.84 x 0.24."""
    W, H, D = .72, .84, .22; m = "PaintRed"; ps = [box(W, .003, H, (0, -.0015, 0), m, .0005, 1)]
    ps.append(poly(rr(W, H, .012, n=3), D-.004, 'Y', (0, -D, 0), m, .003, holes=[rr(W-.008, H-.008, .009, n=3)]))
    ps.append(poly(rr(W+.030, H+.030, .016, n=3), .006, 'Y', (0, -D-.002, 0), m, .002, holes=[rr(W-.060, H-.060, .010, n=3)]))
    ps += bolts([(sx*(W/2-.05), -.003, sz*(H/2-.06)) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .008)
    # door, 3 mm shadow gap, window with gasket
    y = -D-.004; hole = rr(.520, .520, .050, (0, .085), 6); ps.append(poly(rr(W-.004, H-.004, .012, n=3), .024, 'Y', (0, y-.024, 0), m, .004, 3, holes=[hole]))
    ps.append(poly(rr(.556, .556, .062, (0, .085), 6), .006, 'Y', (0, y-.030, 0), "Rubber", .002, 2, holes=[rr(.500, .500, .044, (0, .085), 6)])); ps.append(poly(rr(.530, .530, .050, (0, .085), 6), .004, 'Y', (0, y-.018, 0), "Glass", 0, slice=9))
    for z in (-.30, .30): ps += [cyl(.0075, .090, (-W/2-.004, y-.012, z-.045), 'Z', "SteelRaw", .001, 14), box(.036, .004, .076, (-W/2+.022, y-.026, z), "SteelGalv", .001)]+screws([(-W/2+.028, y-.028, z+q) for q in (-.024, .024)], '-Y', .004)
    ps += [poly(rr(.060, .120, .010, (W/2-.055, -.260)), .005, 'Y', (0, y-.029, 0), "SteelRaw", .0015), cyl(.0125, .016, (W/2-.055, y-.029, -.232), '-Y', "SteelRaw", .0015, 18), box(.020, .012, .085, (W/2-.055, y-.047, -.262), "PlasticBlack", .004, 3), cyl(.0070, .003, (W/2-.055, y-.029, -.300), '-Y', "Brass", .0008, 12)]
    ps += move(sign("KEEP_CLEAR", .330, (0, 0, 0)), -.120, y-.024, -.270); 
    # reel
    c = (0, -.105, .085); ps += [cyl(.030, .180, (c[0], -.004, c[2]), '-Y', "SteelRaw", .002, 24)]
    ps.append(lathe([(.030, 0), (.250, 0), (.258, -.006), (.262, -.004), (.262, .003), (.250, .005), (.030, .005), (.030, 0)], (c[0], -.045, c[2]), 'Y', m, .001, 56))
    ps += [lathe([(.222, 0), (.250, 0), (.258, -.006), (.262, -.004), (.262, .003), (.250, .006), (.226, .006), (.222, .003), (.222, 0)], (c[0], -.168, c[2]), '-Y', m, .001, 56), lathe([(.030, 0), (.075, 0), (.075, .005), (.030, .008), (.030, 0)], (c[0], -.168, c[2]), '-Y', m, .001, 32)]      # open front flange: rim, spokes, boss
    for k in range(6): ps.append(poly([(-.016, .066), (.016, .066), (.011, .230), (-.011, .230)], .005, 'Y', (0, 0, 0), m, .0015).rot(y=60*k).move(c[0], -.172, c[2]))
    for k in range(3):
        for q in range(4): ps.append(loop_wire(circle(.232-.026*k, n=48), .0128, "Rubber", 'Y', (c[0], -.064-.0275*q, c[2]), 10))
    ps.append(cyl(.165, .110, (c[0], -.052, c[2]), '-Y', m, .001, 40))
    ps += [cyl(.046, .010, (c[0], -.168, c[2]), '-Y', "SteelRaw", .002, 28), bolt((c[0], -.180, c[2]), '-Y', .014)]+bolts([(c[0]+.034*math.cos(t), -.178, c[2]+.034*math.sin(t)) for t in np.arange(6)*math.pi/3], '-Y', .004)
    ps += pipe([(.29, -.075, H/2+.13), (.29, -.075, -.18), (.20, -.075, -.18)], .0170, "PaintRed", 1.4)+handwheel(.040, (.29, -.140, -.05), '-Y', "PaintAccent", 4)+[cyl(.026, .058, (.29, -.075, -.079), 'Z', "Brass", .003, 20), cyl(.0125, .050, (.29, -.075, -.05), '-Y', "Brass", .001, 16)]
    ps += [sweep(curve([(.20, -.075, -.18), (.12, -.085, -.185), (.02, -.10, -.165), (-.08, -.11, -.13)], 8), .0128, "Rubber", 12), place([lathe([(0, 0), (.016, 0), (.018, .02), (.018, .06), (.012, .075), (.012, .17), (.015, .19), (.015, .215), (.009, .215), (0, .20)], mat="Brass", bv=.001, n=20)], (-.17, -.10, -.335), (1, 0, .06))]
    ps += [sweep(curve([(-.17, -.10, -.335), (-.24, -.10, -.33), (-.285, -.105, -.25), (-.262, -.11, -.10), (-.232, -.115, .06)], 8), .0128, "Rubber", 12)]

    ps += [tube(.0300, .0165, .010, (.29, -.075, H/2+.0145), 'Z', "SteelRaw", .002, 24)]+pipe([(.29, -.075, H/2+.12), (.29, -.075, H/2+.17), (.29, -.075, H/2+.22)], .0170, "PaintRed", 1.4)[:1]+flange(.0170, (.29, -.075, H/2+.225), 'Z', "PaintRed", .010, 4, False)
    return ps, [((0, -.125, 0), (W+.03, .25, H+.03))]

# ================================================================== electrical and signalling
def _escutcheon(x, z, r): return [lathe([(r*.96, 0), (r*2.1, 0), (r*2.0, .004), (r*1.15, .009), (r*.96, .009), (r*.96, 0)], (x, 0, z), '-Y', "SteelRaw", .001, 24)]
def _box_services(W, H, D, tops=(-.10, -.02), bots=(-.10, 0, .10)):
    """Conduits from the top gland plate into the wall, cables from the bottom glands into a wall sleeve."""
    ps = []; y = -D*.45
    for x in tops: ps += pipe([(x, y, H/2), (x, y, H/2+.115), (x, .012, H/2+.115)], .0125, "SteelGalv", 2.0, weld=False)+[poly(circle(.0205, n=6), .012, 'Z', (x, y, H/2), "SteelGalv", .0012, 1), tube(.0165, .0125, .010, (x, y, H/2+.012), 'Z', "SteelGalv", .001, 18)]+_escutcheon(x, H/2+.115, .0125)
    for i, x in enumerate(bots):
        ps += gland((x, y, -H/2), (0, 0, -1), .0100, "SteelRaw"); ps.append(sweep(curve([(x, y, -H/2-.012), (x, y, -H/2-.055), (x*.55, y*.72, -H/2-.115), (x*.40, .010, -H/2-.140)], 10), .0075, "Rubber", 10))
    ps.append(poly(slot(.135, .046, (0, -H/2-.140)), .010, 'Y', (0, -.010, 0), "PaintDark", .003, 2, holes=[slot(.108, .024, (0, -H/2-.140))])); ps.append(box(.110, .002, .026, (0, -.003, -H/2-.140), "PlasticBlack", 0))
    return ps
def _fuse_shell(W, H, D, m="PaintGreen"):
    ps = [box(W, .003, H, (0, -.0015, 0), m, .0005, 1), poly(rr(W, H, .010, n=3), D-.0045, 'Y', (0, -D, 0), m, .0025, holes=[rr(W-.010, H-.010, .006, n=3)])]
    ps.append(poly(rr(W-.008, H-.008, .008, n=3), .008, 'Y', (0, -D-.004, 0), "Rubber", .001, 1, holes=[rr(W-.030, H-.030, .004, n=3)]))
    for sx in (-1, 1):
        for sz in (-1, 1): ps += [poly(rr(.034, .040, .010, (sx*W*.36, sz*(H/2+.012))), .004, 'Y', (0, -.004, 0), "SteelGalv", .001, 1), bolt((sx*W*.36, -.004, sz*(H/2+.018)), '-Y', .0058)]
    ps += [box(W*.86, D*.6, .004, (0, -D*.5, s*(H/2+.0015)), "SteelGalv", .001) for s in (-1, 1)]+screws([(sx*W*.38, -D*q, H/2+.0035) for sx in (-1, 1) for q in (.28, .72)], 'Z', .004)
    return ps
def _fuse_door(W, H, D, m="PaintGreen"):
    """Door in closed position."""
    y = -D-.0045; ps = [calm(poly(rr(W+.006, H+.006, .012, n=3), .018, 'Y', (0, y-.018, 0), m, .0035, 3), .76), calm(poly(rr(W-.060, H-.060, .020), .005, 'Y', (0, y-.0225, 0), m, .0022, 2), .70)]
    yy = y-.018
    for z in (-H*.33, H*.33): ps += [cyl(.0060, .060, (W/2+.007, y-.006, z-.030), 'Z', "SteelRaw", .001, 12), box(.004, .016, .056, (W/2+.004, y-.008, z), "SteelRaw", .001)]
    for z in (-H*.30, H*.30): ps += [cyl(.0135, .006, (-W/2+.020, yy, z), '-Y', "SteelRaw", .0015, 20), box(.0045, .004, .016, (-W/2+.020, yy-.0065, z), "SteelDark", .0008, 1, rot=(0, 25, 0))]
    ps += [cyl(.036, .006, (.080, y-.0225, -.120), '-Y', "PaintAccent", .0015, 32), cyl(.024, .016, (.080, y-.0285, -.120), '-Y', "PlasticBlack", .002, 24), box(.016, .022, .060, (.080, y-.050, -.120), "PaintRed", .004, 3)]
    ps += move(sign("HV", .230, (0, 0, 0)), 0, y-.0225, .195); ps += move(sign("w_electric", .090, (0, 0, 0)), -.075, y-.0225, -.115)
    for i, c in enumerate(("EmisGreen", "Lens", "EmisRed")): x = -.050+.050*i; ps += [cyl(.0115, .005, (x, y-.0225, .080), '-Y', "SteelRaw", .001, 20), lathe([(0, 0), (.0078, 0), (.0078, .006), (.0055, .0095), (0, .0105)], (x, y-.0275, .080), '-Y', c, .0005, 16)]
    return ps
@asset("SM_Prop_FuseBox", (.58, -1.10, .24), (0, -.06, 0), 58, floor=False)
def fuse_box():
    W, H, D = .42, .62, .15; return _fuse_shell(W, H, D)+_fuse_door(W, H, D)+_box_services(W, H, D), [((0, -.09, 0), (W+.02, .18, H+.02))]
@asset("SM_Prop_FuseBoxOpen", (-.55, -1.15, .25), (.10, -.08, -.06), 62, floor=False, close=((-.18, -.62, .12), (0, 0, 0), 48))
def fuse_box_open():
    W, H, D = .42, .62, .15; ps = _fuse_shell(W, H, D)+_box_services(W, H, D, bots=(-.10, .10)); dr = _fuse_door(W, H, D)
    y = -D-.0045; dr += [box(.200, .020, .130, (0, y+.010, -.10), "PaintGreen", .003), box(.185, .003, .150, (.004, y+.012, -.055), "Paper", .001, 1)]; ps += rot(dr, z=118, about=(W/2+.007, y-.006, 0))      # drawing pocket on the inside of the door
    ps.append(box(W-.050, .003, H-.050, (0, -.018, 0), "SteelGalv", .001)); ps += screws([(sx*(W/2-.040), -.0195, sz*(H/2-.040)) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .005); yb = -.0195
    for z in (.130, -.030):                                                                                # two DIN rows of breakers
        ps.append(poly([(yb, z-.0175), (yb-.0075, z-.0175), (yb-.0075, z+.0175), (yb, z+.0175)], W-.070, 'X', (-(W-.070)/2, 0, 0), "SteelRaw", .0008, 1)); n = 15
        for i in range(n):
            x = -.150+.0212*i; off_ = (z > 0 and i in (4, 5, 11)) or (z < 0 and i in (2, 9))
            if z < 0 and i in (6, 7): continue                                                              # pulled breakers leave the rail bare
            m = "PlasticBlack" if (z < 0 and i > 11) else "PlasticGrey"; ps += [box(.0200, .046, .082, (x, yb-.030, z), m, .0012, 1), box(.0200, .022, .044, (x, yb-.062, z), m, .0012, 1), box(.009, .016, .014, (x, yb-.077, z+(-.008 if off_ else .008)), "PaintRed" if i % 5 == 4 else "PlasticBlack", .0015, 1, rot=(35 if off_ else -35, 0, 0))]
            for q in (-.032, .032): ps.append(cyl(.0042, .001, (x, yb-.0528, z+q), '-Y', "SteelDark", 0, 8))
    for i, z in enumerate((.262, .240, .218)): ps += [box(W-.100, .004, .014, (0, yb-.030-.010*i, z), "Copper", .001, 1)]+[box(.016, .022+.010*i, .018, (s*(W/2-.062), yb-.012-.005*i, z), "PlasticGrey", .002) for s in (-1, 1)]+bolts([(x, yb-.032-.010*i, z) for x in (-.09+.03*i, .06+.03*i)], '-Y', .0042, "Brass")
    for z, h in ((.050, .034), (-.118, .034)): ps += [box(W-.070, .046, h, (0, yb-.023, z), "PlasticGrey", .002)]+[box(.0045, .050, h*.72, (-.165+.0125*i, yb-.023, z), "PlasticBlack", 0) for i in range(27)]
    ps += [box(.016, .040, .044, (-.140+.0185*i, yb-.020, -.205), ("PlasticGrey", "PaintBlue", "PlasticGrey", "PaintAccent")[i % 4], .0012, 1) for i in range(14)]+[cyl(.0040, .001, (-.140+.0185*i, yb-.040, -.193), '-Y', "SteelDark", 0, 8) for i in range(14)]
    c = ("Rubber", "PaintRed", "PaintBlue", "PaintAccent", "Rubber")                                         # looms: busbar to row 1, duct to rows, terminals
    for i in range(12): x = -.145+.0265*i; ps.append(sweep(curve([(x, yb-.052, .162), (x+R(-.004, .004), yb-.068-R(0, .012), .186), (x+R(-.02, .02), yb-.050, .212), (x+R(-.02, .02), yb-.040, .222)], 6), .0021, c[i % 3], 6))
    for z0, z1 in ((.098, .066), (-.062, -.102), (.002, .034)):
        for i in range(14):
            if z0 != .098 and i in (6, 7): continue
            x = -.150+.0212*i; ps.append(sweep(curve([(x, yb-.0525, z0), (x+R(-.002, .002), yb-.064-R(0, .010), (z0+z1)/2), (x+R(-.004, .004), yb-.044, z1)], 5), .0020, c[(i*3) % 5], 6))
    for i in range(14): x = -.140+.0185*i; ps.append(sweep(curve([(x, yb-.040, -.186), (x, yb-.056-R(0, .01), -.160), (x+R(-.004, .004), yb-.043, -.134)], 5), .0020, c[(i*2) % 5], 6)); ps.append(sweep(curve([(x, yb-.040, -.222), (x*.8, yb-.054, -.250), ((-.10 if x < 0 else .10)+R(-.006, .006), -.068, -.300)], 5), .0022, c[i % 5], 6))
    for i, (x, l) in enumerate(((-.022, .30), (-.008, .36), (.004, .24), (.012, .40))):                           # leads pulled out through the open door, stripped ends
        P = curve([(x, yb-.045, .036), (x*1.2, yb-.095, .010), (x*1.6-.01, yb-.150-.008*i, -.060), (x*2-.015, yb-.158-.01*i, -.060-l*.6), (x*2.6-.01, yb-.140-.012*i, -.060-l)], 9); ps += [sweep(P, .0024, c[i], 6), sweep([P[-1], P[-1]+(P[-1]-P[-2]).normalized()*.012], .0012, "Copper", 6)]
    return ps, [((0, -.08, 0), (W+.02, .16, H+.02))]
def perforated(w, h, pitch, hole, t=.0015, mat="PaintGrey", walls=True):
    """Real perforated sheet facing -Y, centred, front at y = 0 (square holes, no back faces)."""
    nx, nz = int(w/pitch), int(h/pitch); bm = bmesh.new(); vs = {}; mx, mz = (w-nx*pitch)/2, (h-nz*pitch)/2
    def V(x, y, z):
        k = (round(x, 6), round(y, 6), round(z, 6))
        if k not in vs: vs[k] = bm.verts.new(k)
        return vs[k]
    for i in range(nx):
        for j in range(nz):
            x0, z0 = -w/2+mx+i*pitch, -h/2+mz+j*pitch; c = [(x0, z0), (x0+pitch, z0), (x0+pitch, z0+pitch), (x0, z0+pitch)]; g = (pitch-hole)/2; d = [(x0+g, z0+g), (x0+pitch-g, z0+g), (x0+pitch-g, z0+pitch-g), (x0+g, z0+pitch-g)]
            for a in range(4):
                b = (a+1) % 4; bm.faces.new((V(c[a][0], 0, c[a][1]), V(c[b][0], 0, c[b][1]), V(d[b][0], 0, d[b][1]), V(d[a][0], 0, d[a][1])))
                if walls: bm.faces.new((V(d[a][0], 0, d[a][1]), V(d[b][0], 0, d[b][1]), V(d[b][0], t, d[b][1]), V(d[a][0], t, d[a][1])))
    x0, x1, z0, z1 = -w/2+mx, w/2-mx, -h/2+mz, h/2-mz
    if mx > 1e-4 or mz > 1e-4:
        for a, b, c_, d_ in ((-w/2, x0, -h/2, h/2), (x1, w/2, -h/2, h/2), (x0, x1, -h/2, z0), (x0, x1, z1, h/2)):
            if b-a > 1e-5 and d_-c_ > 1e-5: bm.faces.new([bm.verts.new((x, 0, z)) for x, z in ((a, c_), (b, c_), (b, d_), (a, d_))])
    me = bpy.data.meshes.new("pf"); bm.to_mesh(me); bm.free(); p = Part(me, mat, 0, raw=True, smooth=100); return p
@asset("SM_Prop_Intercom", (.36, -.66, .10), (-.01, -.04, .0), 58, floor=False)
def intercom():
    m = "PaintDark"; ps = [poly(rr(.200, .300, .016), .008, 'Y', (0, -.008, 0), m, .0025)]
    ps.append(loft([[(a, y, b) for a, b in rr(w, h, .018)] for y, w, h in ((-.006, .180, .280), (-.050, .172, .272), (-.060, .160, .260))], "PaintGrey", .004, 3))
    ps += bolts([(sx*.088, -.008, sz*.138) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .0058)
    # hooded speaker with real perforation
    ps += [poly(rr(.082, .094, .008, (.032, .066)), .010, 'Y', (0, -.068, 0), m, .0025, holes=[rr(.066, .076, .005, (.032, .066))]), box(.068, .002, .078, (.032, -.0605, .066), "PlasticBlack", 0), move([perforated(.064, .074, .0066, .0040, .0012, "SteelRaw")], .032, -.0645, .066)]
    ps.append(poly([(-.058, .128), (-.080, .122), (-.080, .117), (-.058, .118)], .092, 'X', (-.014, 0, 0), m, .0015))
    ps += [cyl(.0185, .007, (.012, -.059, -.018), '-Y', "SteelRaw", .0015, 28), lathe([(0, 0), (.0140, 0), (.0140, .006), (.0120, .0080), (0, .0070)], (.012, -.066, -.018), '-Y', "PaintAccent", .0008, 24)]
    ps += [cyl(.0070, .004, (.056, -.059, -.010+q), '-Y', "SteelRaw", .0008, 16) for q in (0, -.022)]+[lathe([(0, 0), (.0045, 0), (.0040, .0035), (0, .0045)], (.056, -.063, -.010+q), '-Y', c, 0, 12) for q, c in ((0, "EmisGreen"), (-.022, "Lens"))]
    for i in range(12): ps.append(box(.0125, .006, .0095, (.004+.0185*(i % 4), -.0625, -.056-.0145*(i//4)), "PlasticBlack", .0018, 2))
    ps += [box(.080, .003, .050, (.032, -.0605, -.0705), "SteelRaw", .001)]
    # handset in its cradle on the left, coiled cord to the bottom
    x = -.052; S = [(.100, .020, .026, -.098), (.092, .030, .040, -.098), (.060, .032, .042, -.098), (.045, .024, .028, -.108), (0, .021, .020, -.112), (-.045, .024, .028, -.108), (-.060, .032, .042, -.098), (-.092, .030, .040, -.098), (-.100, .020, .026, -.098)]
    ps.append(loft([[(x+a, y+b*1.0, z) for a, b in rr(w*1.25, d, min(w, d)*.35)] for z, w, d, y in S[::-1]], "PlasticBlack", .002, 2, smooth=50))
    for z in (.074, -.074): ps += [box(.052, .022, .016, (x, -.066, z), m, .003), cyl(.0150, .010, (x, -.074, z), '-Y', "PlasticBlack", .002, 20)]
    for z in (.040,): ps.append(poly([(-.058, z-.010), (-.100, z-.010), (-.132, z-.002), (-.132, z+.006), (-.126, z+.006), (-.100, z+.002), (-.058, z+.004)][::-1], .010, 'X', (x-.031, 0, 0), "SteelRaw", .0015, 1)); ps.append(poly([(-.058, z-.010), (-.100, z-.010), (-.132, z-.002), (-.132, z+.006), (-.126, z+.006), (-.100, z+.002), (-.058, z+.004)][::-1], .010, 'X', (x+.021, 0, 0), "SteelRaw", .0015, 1))
    ps.append(coil_cord([(x, -.098, -.100), (x-.004, -.108, -.150), (x+.018, -.090, -.225), (x+.060, -.060, -.215), (x+.066, -.036, -.150)], .0062, .0019, .0050)); ps += gland((.014, -.034, -.138), (0, 0, -1), .0052, "PlasticBlack")
    ps += gland((.045, -.030, .138), (0, 0, 1), .0095, "SteelRaw"); ps.append(cyl(.0100, .070, (.045, -.030, .150), 'Z', "SteelGalv", .0005, 14)); ps += besa((.045, 0, .245), '-Y', .028, .046)
    return ps, None
@asset("SM_Prop_Camera", (.50, -.72, .16), (.02, -.16, -.03), 40, floor=False)
def camera():
    m = "PaintGrey"; ps = [poly(rr(.110, .130, .014), .010, 'Y', (0, -.010, 0), "PaintDark", .003)]+bolts([(sx*.042, -.010, sz*.050) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .0058)
    ps += [place([lathe([(0, 0), (.032, 0), (.024, .010), (.0165, .022), (.0165, .140), (0, .140)], mat="PaintDark", bv=.002, n=24)], (0, -.009, -.010), (0, -1, 0)), cyl(.0200, .040, (0, -.155, -.034), 'Z', "PaintDark", .003, 20), poly(circle(.013, n=6), .010, 'Z', (0, -.155, .006), "SteelRaw", .0012, 1)]
    ps += [lathe([(0, 0), (.022, .001), (.026, .014), (.022, .028), (0, .030)], (0, -.155, -.062), 'Z', "SteelDark", .001, 24)]
    h = []; S = [(-.128, .082, .078), (-.122, .092, .088), (.092, .092, .088), (.098, .084, .080)]                 # housing: beam direction -Y in local space
    h.append(loft([[(a, y, b) for a, b in rr(w, d, .012)] for y, w, d in S], m, .0025)); h.append(poly(rr(.098, .094, .014), .012, 'Y', (0, -.136, 0), "PaintDark", .003, holes=[rr(.072, .064, .008)]))
    h += [box(.074, .003, .066, (0, -.1265, 0), "PlasticBlack", 0), lathe([(0, 0), (.0240, 0), (.0250, .004), (.0250, .010), (.0200, .010), (.0180, .006), (0, .0045)], (0, -.1275, .004), '-Y', "PlasticBlack", .0008, 32), lathe([(0, .0045), (.0178, .0055), (.0150, .0090), (.0080, .0112), (0, .0118)], (0, -.1275, .004), '-Y', "PlasticBlack", 0, 28), lathe([(.0182, .0052), (.0196, .0100), (.0204, .0100), (.0204, .0052), (.0182, .0052)], (0, -.1275, .004), '-Y', "SteelRaw", 0, 32)]
    h += [cyl(.0028, .003, (.029*math.cos(t), -.128, .029*math.sin(t)*.9+.002), '-Y', "SteelDark", 0, 10) for t in np.arange(10)*math.pi/5]+[cyl(.0030, .004, (.030, -.128, -.0255), '-Y', "EmisRed", 0, 10)]
    h += [poly([(-.055, .030), (-.0515, .030), (-.0515, .0485), (.0515, .0485), (.0515, .030), (.055, .030), (.055, .052), (-.055, .052)], .270, 'Y', (0, -.178, 0), m, .0012, 1), box(.030, .060, .008, (0, 0, -.0475), "SteelDark", .002)]+screws([(sx*.040, -.136, sz*.038) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .0032)

    h += [poly(rr(.060, .050, .006), .006, 'Y', (0, .098, 0), "PaintDark", .0015)]+gland((.018, .104, -.010), (0, 1, 0), .0070, "SteelRaw"); mk = box(.001, .001, .001, (.018, .118, -.010), "PlasticBlack", 0); h.append(mk)
    rot(h, x=-16); rot(h, z=24); move(h, 0, -.155, -.108); ps += h; e = mk.M.translation; d = (mk.M.to_3x3() @ Vector((0, 1, 0))).normalized()
    ps.append(sweep(curve([e, e+d*.022, (.066, -.028, -.165), (.050, -.024, -.110), (.034, -.026, -.072)], 9), .0050, "Rubber", 10)); ps += [box(.030, .034, .012, (.034, -.024, -.060), "PaintDark", .002)]
    ps += move([box(.052, .001, .026, (0, 0, 0), "SteelRaw", .0003, 1)], 0, -.0105, .040); return ps, None

# ================================================================== workshop furniture
def t_hacksaw():
    fr = wire([(-.150, 0, .010), (-.150, .085, .010), (-.120, .100, .010), (.190, .100, .010), (.210, .085, .010), (.210, 0, .010)], .0058, "SteelRaw", .02, 10)
    h = poly([(-.165, .020), (-.165, -.035), (-.180, -.095), (-.215, -.100), (-.235, -.085), (-.262, -.012), (-.262, .030), (-.235, .052), (-.190, .050)], .024, 'Z', (0, 0, -.002), "PaintAccent", .005, 3, holes=[[(-.188, .022), (-.188, -.030), (-.200, -.070), (-.215, -.070), (-.236, -.010), (-.236, .020), (-.222, .030)][::-1]])
    return ground([fr, h, box(.362, .0125, .0011, (.030, -.004, .010), "SteelDark", 0), cyl(.0070, .018, (-.150, -.004, .010), '-X', "SteelRaw", .001, 12), cyl(.0060, .024, (.210, -.004, .010), 'X', "SteelRaw", .001, 12), poly([(-.012, -.004), (.012, -.004), (.012, .004), (-.012, .004)], .006, 'X', (.232, -.004, .010), "SteelRaw", .001, 1)])
def vice(jaw=.045):
    """Bench vice on a swivel base; jaws open towards -Y. Origin at the bench surface."""
    m = "PaintBlue"; ps = [lathe([(0, 0), (.078, 0), (.080, .004), (.080, .016), (.068, .024), (.062, .030), (.062, .040), (0, .040)], mat=m, bv=.003, n=40)]
    for a in (30, 150, 270): ps += rot([poly(rr(.052, .040, .016, (.086, 0)), .014, 'Z', (0, 0, 0), m, .003), bolt((.090, 0, .014), 'Z', .0082)], z=a)
    for a in (90, 210): ps += rot([cyl(.0075, .030, (.060, 0, .028), 'X', "SteelRaw", .001, 12), wire([(.088, 0, .010), (.088, 0, .048)], .0038, "SteelRaw", 0, 8)], z=a)
    ps.append(poly([(.100, .038), (.112, .070), (.112, .150), (.100, .158), (.040, .160), (.034, .178), (-.006, .178), (-.006, .118), (-.012, .100), (-.030, .060), (-.030, .038)][::-1], .072, 'X', (-.036, 0, 0), m, .006, 3))                      # rear body with anvil
    ps.append(poly([(.034, .120), (.034, .178), (-.006, .178), (-.006, .120)], .128, 'X', (-.064, 0, 0), m, .006, 3)); ps.append(box(.060, .052, .010, (0, .078, .1605), "SteelRaw", .002))
    j = -.006-jaw; ps.append(poly([(j, .178), (j-.034, .178), (j-.046, .160), (j-.050, .120), (j-.050, .072), (j, .072)][::-1], .072, 'X', (-.036, 0, 0), m, .006, 3)); ps.append(poly([(j, .178), (j-.030, .178), (j-.030, .124), (j, .124)][::-1], .128, 'X', (-.064, 0, 0), m, .005, 3))
    ps += [box(.044, .20, .040, (0, j+.080, .096), "SteelRaw", .004)]
    for y, s in ((-.0075, -1), (j+.0015, 1)):
        ps.append(box(.126, .008, .036, (0, y-.001 if s < 0 else y+.002, .1585), "SteelRaw", .0012)); ps += [cyl(.0042, .002, (x, y+s*.0045, .1585), 'Y' if s > 0 else '-Y', "SteelDark", .0004, 10) for x in (-.04, .04)]
    ps += [cyl(.0215, .012, (0, j-.049, .096), '-Y', "SteelRaw", .002, 24), cyl(.0130, .050, (0, j-.058, .096), '-Y', "SteelRaw", .001, 18), cyl(.0190, .024, (0, j-.082, .096), '-Y', "SteelRaw", .003, 20)]
    h = [cyl(.0058, .230, (0, 0, -.115), 'Z', "SteelRaw", .0005, 12), lathe([(0, -.012), (.0095, -.009), (.0110, 0), (.0095, .009), (0, .012)], (0, 0, .115), 'Z', "SteelRaw", .001, 16), lathe([(0, -.012), (.0095, -.009), (.0110, 0), (.0095, .009), (0, .012)], (0, 0, -.115), 'Z', "SteelRaw", .001, 16)]
    return ps+move(rot(h, y=24), .018, j-.094, .088)
def hang(parts, x, z, y=0.0, a=0):
    """Hang a tool (modelled flat, +X end up) on a board whose front is y."""
    ps = flat(parts); rot(ps, x=90); rot(ps, y=-90+a); return move(ps, x, y, z)
def hook(x, z, y, L=.030): return [wire([(x, y+.004, z), (x, y-L, z), (x, y-L-.004, z+.012)], .0026, "SteelRaw", .006, 6), box(.012, .0022, .030, (x, y-.0012, z-.006), "SteelRaw", .0006, 1)]
def _tray(w, d, h, m="PlasticGrey", t=.003):
    return [zloft([(0, w-.012, d-.012, .010), (.004, w-.004, d-.004, .012), (h, w, d, .013)], m, .0012, caps=(True, False)) if False else poly(rr(w, d, .012), t, 'Z', (0, 0, 0), m, .001), poly(rr(w, d, .012), h, 'Z', (0, 0, 0), m, .0014, 1, holes=[rr(w-2*t, d-2*t, .010)])]
@asset("SM_Prop_Workbench", (1.45, -2.75, 1.75), (0, -.02, .94), 54, lod=.55, close=((.10, -1.15, 1.55), (.12, .05, 1.02), 58), close2=((.95, -1.30, 1.25), (.35, -.10, .85), 50))
def workbench():
    """2.0 m fitter's bench: welded frame, steel top, drawer pedestal, vice, tool board. A steam-valve wheel is half rebuilt on it."""
    g, d = "PaintGreen", "PaintDark"; W, D, H = 2.0, .75, .90; ps = []
    for sx in (-1, 1):
        for sy in (-1, 1): ps += [box(.060, .060, .815, (sx*.945, sy*.315, .0275+.4075-.010), g, .005, 3), box(.120, .110, .010, (sx*.945, sy*.315, .005), "SteelDark", .002)]+bolts([(sx*(.945+.045), sy*.315+q, .010) for q in (-.038, .038)], 'Z', .0085)
        ps += [box(.045, .570, .045, (sx*.945, 0, .190), g, .004), box(.045, .570, .060, (sx*.945, 0, .805), g, .004), weld((sx*.968, -.284, .775), (sx*.968, -.284, .835), .003), weld((sx*.968, -.284, .166), (sx*.968, -.284, .214), .003)]
    for sy in (-1, 1): ps.append(box(1.830, .045, .060, (0, sy*.315, .805), g, .004))
    ps += [box(1.830, .045, .045, (0, .315, .190), g, .004), box(1.830, .045, .045, (0, -.225, .190), g, .004)]
    ps += [box(W-.02, D-.02, .034, (0, 0, .853), d, .002), box(W, D-.004, .010, (0, .002, H-.005), "SteelDark", .002), poly([(-D/2-.004, H), (-D/2-.004, H-.058), (-D/2+.004, H-.058), (-D/2+.004, H-.008), (-D/2+.050, H-.008), (-D/2+.050, H+.0015), (-D/2, H+.0015)][::-1], W+.004, 'X', (-W/2-.002, 0, 0), "SteelRaw", .0022)]
    ps += bolts([(x, -D/2-.004, H-.034) for x in np.linspace(-.92, .92, 6)], '-Y', .006)
    # pedestal with three drawers, hung from the top frame
    px, pw = -.62, .52; ps += [box(pw, .56, .004, (px, .0, .335), g, .001), box(pw, .004, .50, (px, .278, .585), g, .001)]+[box(.004, .56, .50, (px+s*(pw/2-.002), 0, .585), g, .001) for s in (-1, 1)]+[box(pw, .56, .003, (px, 0, .834), g, .001)]
    z = .828
    for i, h in enumerate((.115, .155, .220)):
        out = .0 if i != 0 else .075; ps += move(_drawer_front(pw-.012, h-.006, g), px, -.280-out, z-h/2); z -= h
        if out: ps += move(_drawer_box(pw-.040, .50, h-.030), px, -.280-out, z+.010)
        ps += move([cyl(.0095, .005, (0, 0, 0), '-Y', "SteelRaw", .001, 16)], px+pw/2-.035, -.294-out, z+h*.42)
    # lower deck with stores
    ps += [box(1.80, .555, .004, (0, .045, .2145), d, .001), poly([(-.236, .205), (-.236, .236), (-.230, .236), (-.230, .2165), (-.20, .2165), (-.20, .2125), (-.226, .2125), (-.226, .205)], 1.80, 'X', (-.90, 0, 0), d, .001, 1)]
    ps += move(rot(jerrycan()[0], z=82), .74, .10, .2168)+move(rot(crate_small()[0], z=-7), .30, .03, .2168); hc = _coil(.115, .0095, 6, "Rubber", 2); ps += move(hc, -.60, .02, .2168)
    # backboard: posts, perforated board, shelf with a dead lamp under it
    yb = .335
    for sx in (-1, 1): ps += [box(.045, .035, 1.00, (sx*.955, yb+.012, H+.50-.0), g, .004), box(.075, .080, .008, (sx*.955, yb-.005, H+.0045), g, .002)]+bolts([(sx*.955, yb-.034, H+.008)], 'Z', .0065)
    ps += [box(1.90, .016, .035, (0, yb+.008, z_), g, .003) for z_ in (H+.150, H+.830)]; bz0, bz1 = H+.165, H+.815; yf = yb-.004
    ps += move([perforated(1.865, bz1-bz0, .038, .0105, .0018, "PaintGrey", False)], 0, yf, (bz0+bz1)/2); ps += [box(1.865, .002, bz1-bz0, (0, yf+.012, (bz0+bz1)/2), "PlasticBlack", 0)]
    ps += screws([(sx*q, yf, z_) for sx in (-1, 1) for q in (.914, .31) for z_ in (bz0+.018, bz1-.018)], '-Y', .0060)
    ps += [box(1.90, .190, .004, (0, yb-.080, H+.900), g, .001), poly([(yb-.175, H+.880), (yb-.175, H+.925), (yb-.171, H+.925), (yb-.171, H+.880)][::-1], 1.90, 'X', (-.95, 0, 0), g, .001, 1)]+[poly([(yb, H+.898), (yb-.165, H+.898), (yb-.165, H+.885), (yb-.010, H+.780), (yb, H+.780)][::-1] if False else [(yb, H+.780), (yb, H+.898), (yb-.165, H+.898), (yb-.165, H+.885), (yb-.012, H+.780)], .004, 'X', (x-.002, 0, 0), g, .001, 1) for x in (-.935, 0, .935)]
    ps += move([poly([(-.040, 0), (.040, 0), (.052, -.040), (.044, -.040), (.034, -.008), (-.034, -.008), (-.044, -.040), (-.052, -.040)][::-1], 1.10, 'X', (-.55, 0, 0), "PaintWhite", .0012, 1), cyl(.0125, 1.03, (-.515, 0, -.024), 'X', "Lens", .001, 18)]+[box(.030, .072, .036, (s*.535, 0, -.020), "PlasticBlack", .003) for s in (-1, 1)], -.10, yb-.120, H+.898)
    # tools on the board (gaps where some are missing)
    for i, (L, s) in enumerate(((.30, .030), (.27, .027), (.245, .024), (.22, .021), (.20, .019), (.18, .017), (.165, .015), (.15, .013))):
        x = -.86+.066*i; ps += hook(x, bz1-.075, yf)
        if i not in (2, 6): ps += hang(t_spanner(L, s), x, bz1-.075-L/2+s*.35, yf-.004, R(-2, 2))
    for i, L in enumerate((.32, .27)): x = -.245+.115*i; ps += hook(x-.022, bz1-.075, yf)+hook(x+.022, bz1-.075, yf)+hang(t_hammer(L), x, bz1-.052-L/2, yf-.006)
    hx = .20; ps += hook(hx-.05, bz1-.085, yf)+hook(hx+.17, bz1-.085, yf); hk = t_hacksaw(); rot(hk, x=90); ps += move(hk, hx+.03, yf-.003, bz1-.200)
    for i in range(3): x = .575+.095*i; ps += hook(x, bz1-.060, yf)+(hang(t_pliers(.19, 10), x, bz1-.150, yf-.006, 180) if i != 1 else hang(t_adjustable(.24), x, bz1-.190, yf-.006, 180))
    ps += hook(.875, bz1-.060, yf, .055); q = t_tape(.052, .024)+move(t_tape(.045, .020, "PaintRed"), 0, -.004, .025); rot(q, x=90); ps += move(q, .875, yf-.004, bz1-.095)
    ps += [box(.36, .034, .006, (.02, yf-.017, bz0+.215), g, .0015), box(.36, .003, .030, (.02, yf-.0015, bz0+.200), g, .001)]; dr = ("PaintAccent", "PaintRed", "PaintAccent", "PlasticBlack", "PaintRed", "PaintAccent")
    for i in range(6):
        if i != 3: x = -.130+.060*i; L = .235-.012*i; ps += hang(t_driver(L, .0135-.0004*i, dr[i], i % 2 == 0), x, bz0+.222-L*.08+(.0), yf-.0035+.0, 180)
    x = -.66; ps += hook(x, bz0+.230, yf, .05); L_ = loop_wire([(a*.95, b*1.35) for a, b in circle(.085, n=32)], .0050, "Rubber", 'Y', (0, 0, 0), 8)
    for i in range(5): q = L_.copy(); ps.append(q.rot(y=R(-7, 7)).move(x+R(-.006, .006), yf-.010-.0085*i, bz0+.122+R(-.004, .004)))
    ps += hook(.66, bz0+.250, yf, .04)+hang(t_pipewrench(.36), .655, bz0+.115, yf-.004, 180)
    # socket strip
    ps += [box(.42, .045, .075, (-.36, yb-.030, H+.090), "PaintDark", .004)]+pipe([(-.57, yb-.030, H+.090), (-.80, yb-.030, H+.090), (-.905, yb-.030, H+.090)], .0100, "SteelGalv", weld=False)+[box(.050, .060, .065, (-.920, yb-.026, H+.090), "PaintDark", .003)]
    for i in range(4): x = -.51+.10*i; ps += [cyl(.0250, .004, (x, yb-.052, H+.090), '-Y', "PlasticGrey", .001, 24), lathe([(0, 0), (.019, 0), (.021, .0045), (.0225, .0045), (.0225, 0)][:-1]+[(.0225, -.001), (0, -.001)], (x, yb-.056, H+.090), '-Y', "PlasticBlack", 0, 20)]+[cyl(.0022, .0010, (x+a, yb-.0565, H+.090), '-Y', "Brass", 0, 6) for a in (-.008, .008)]
    # work in progress on the top
    t = H+.0012; ps += move(vice(.050), .640, -.215, t)+[tube(.0235, .0190, .170, (.640, -.215-.031, t+.105), 'Z', "SteelRaw", .001, 24)]
    v = handwheel(.150, (0, 0, 0), 'Z', "PaintRed", 5); ps += move(ground(rot(v[:2]+v[3:-1], x=0)), .10, -.10, t)
    ps.append(poly(circle(.092, n=40), .018, 'Z', (-.20, -.165, t), "SteelRaw", .0025, 2, holes=[circle(.055, n=32)]+[circle(.0085, (.0745*math.cos(q), .0745*math.sin(q)), 10) for q in np.arange(8)*math.pi/4])); ps.append(tube(.068, .055, .008, (-.20, -.165, t+.017), 'Z', "SteelRaw", .002, 32))
    ps += []+move([lathe([(.053, 0), (.082, 0), (.082, .0028), (.053, .0028), (.053, 0)], mat="Rubber", bv=0, n=40)], -.045, -.245, t)
    ps += move([poly(circle(.036, n=6), .034, 'Z', (0, 0, 0), "Brass", .003), cyl(.021, .055, (0, 0, .034), 'Z', "Brass", .002, 24), cyl(.0095, .185, (0, 0, .070), 'Z', "SteelRaw", .001, 16)]+[tube(.0108, .0092, .0022, (0, 0, .175+.0042*i), 'Z', "SteelRaw", .0004, 14) for i in range(18)], .330, -.045, t)                    # valve spindle and gland nut
    b = _tray(.24, .16, .032, "SteelGalv", .0025)
    for i in range(26): b.append(bolt((R(-.10, .10), R(-.06, .06), .004+R(0, .012)), ('Z', 'X', 'Y', '-X')[i % 4], R(.0052, .0085), ("SteelGalv", "SteelDark", "Brass")[i % 3]))
    ps += move(rot(b, z=9), -.44, -.200, t)+move(rot(t_rag(.30, .24, .040, s=5), z=-18), .375, -.225, t)+move(t_can(.033, .20, "PaintAccent", "PaintRed"), .385, .130, t)+move(t_tin(.052, .11), .270, .175, t)+move(t_tin(.040, .085, "SteelGalv", "PaintRed"), .165, .195, t)
    gd = _grinder(); b0 = gd.pop(0); boot = gd.pop(-1); gd = _rest(rot(gd+[b0, boot], x=-68), 2); e = gd[-1].M @ Vector((0, 0, .040)); r = .0044; ps += move(rot(gd, z=-28), -.66, .055, t); e = gd[-1].M @ Vector((0, 0, .040)); dd = gd[-1].M.to_3x3() @ Vector((0, 0, 1))
    ps.append(sweep(fcurve([e, e+dd*.05, (-.44, -.02, t+r), (-.36, .05, t+r), (-.34, .16, t+r), (-.33, .245, t+.03), (-.312, .255, t+.075)], t+r, 10), r, "Rubber", 8)); ps += [cyl(.0165, .034, (-.310, yb-.057, H+.090), '-Y', "PlasticBlack", .003, 18)]
    cb = [box(.235, .325, .0035, (0, 0, .0018), "PaintDark", .001, 1), box(.212, .300, .0012, (0, -.006, .0042), "Paper", 0), box(.085, .026, .010, (0, .148, .0085), "SteelRaw", .002)]+rot(sign("sheet_log", .205, (0, 0, 0), backing=False), x=-90); move(cb[-1:], 0, -.006, .0015); ps += move(rot(cb, z=11), -.055, .130, t)
    ps += move(rot(t_driver(.24, .0145), z=36), .215, -.255, t)+move(rot(t_spanner(.27, .026), z=-14), -.14, -.02, t)
    # top shelf stores
    ts = H+.902
    for x, r_, h, b_ in ((-.84, .055, .13, "PaintGreen"), (-.72, .055, .13, "PaintRed"), (-.59, .042, .10, "PaintBlue"), (.80, .060, .15, "PaintGreen")): ps += move(t_tin(r_, h, "SteelGalv", b_), x, yb-.080, ts)
    for i in range(3): ps += move(t_can(.033, .20, ("PaintRed", "PaintBlue", "PaintRed")[i], "PlasticGrey"), .42+.078*i, yb-.085+.01*(i % 2), ts)
    ps += move(rot(_carton(.26, .15, .12), z=4), -.32, yb-.080, ts)+move(rot(_carton(.20, .13, .09), z=-3), -.05, yb-.080, ts)
    return ps, [((0, 0, .45), (W, D, .90)), ((0, .335, 1.38), (1.96, .09, .96))]
def _carton(w, d, h):
    """Closed cardboard box with flaps and tape."""
    return [box(w, d, h, (0, 0, h/2), "Paper", .0020, 1), box(w-.004, d*.485, .0022, (0, -d*.248, h+.0008), "Paper", .0007, 1), box(w-.004, d*.485, .0022, (0, d*.248, h+.0008), "Paper", .0007, 1), box(w*1.001, .045, .0006, (0, 0, h+.0024), "PlasticGrey", 0), box(.0006, .045, h*.4, (w/2+.0003, 0, h*.8), "PlasticGrey", 0), box(.0006, .045, h*.4, (-w/2-.0003, 0, h*.8), "PlasticGrey", 0), ]+sign(_part(), min(w*.52, h*.95), (w*.16, -d/2+.003, h*.62), backing=False)+sign("w_general", h*.24, (-w*.34, -d/2+.003, h*.26), backing=False)
_PN = ("P101", "V12", "E201", "P103", "T07", "C01", "P102", "MB1"); _pn = [0]
def _part():
    """Next part number for a stock label (printed tag artwork, 4:1)."""
    _pn[0] += 1; return _PN[_pn[0] % len(_PN)]
def _bin(w=.205, d=.30, h=.15, m="PaintBlue", fill=0):
    """Open-front picking bin with lip, label slot and small parts inside."""
    t = .003; side = [(-d/2, 0), (d/2, 0), (d/2, h), (-d*.12, h), (-d*.30, h*.52), (-d/2-.018, h*.52)]
    ps = [box(w, d, t, (0, 0, t/2), m, .0008, 1), box(w, t, h, (0, d/2-t/2, h/2), m, .0008, 1), poly([(-d/2, 0), (-d/2+t, 0), (-d/2-.018+t, h*.52), (-d/2-.018, h*.52)], w, 'X', (-w/2, 0, 0), m, .0008, 1)]
    ps += [poly(side, t, 'X', (s*(w/2-t/2)-t/2, 0, 0), m, .0008, 1) for s in (-1, 1)]+[box(w+.006, .007, .007, (0, -d/2-.019, h*.52), m, .002), box(w*.56, .0020, .032, (0, -d/2-.0122, h*.30), "SteelRaw", .0003, 1, rot=(-13, 0, 0)), *move(rot(sign(_part(), w*.52, backing=False), x=-13), 0, -d/2-.0122, h*.30), box(w+.006, .008, .010, (0, d/2-.002, h-.004), m, .002)]
    for s in (-1, 1): ps.append(sweep([(s*(w/2-.001), -d/2-.018, h*.52), (s*(w/2-.001), -d*.30, h*.52), (s*(w/2-.001), -d*.12, h), (s*(w/2-.001), d/2, h)], .0030, m, 6))
    if fill:
        ps.append(box(w-.008, d*.86, h*.22, (0, 0, h*.12), "SteelDark", .004))
        for i in range(fill): ps.append(bolt((R(-w*.42, w*.42), R(-d*.40, d*.36), h*.24+R(-.004, .012)), ('Z', 'X', 'Y', '-X', '-Y')[i % 5], R(.007, .012), ("SteelGalv", "SteelDark", "SteelRaw", "Brass")[(i*7) % 4]))
    return ps
def _coil(R0, wr, turns, mat, layers=2, jitter=.35, tie=True, seg=30):
    """Coiled line lying flat: `turns` side-by-side/stacked loops as one continuous sweep."""
    pts = []; per = max(1, turns//layers); n = turns*seg; ph = R(0, 9)
    for i in range(n+1):
        t = i/seg; k = min(turns-1, int(t)); f = t-k; f = 0 if f < .8 else (f-.8)/.2; f = f*f*(3-2*f)
        def slot_(q): lay = min(layers-1, q//per); idx = q-lay*per; idx = idx if lay % 2 == 0 else per-1-idx; return R0-(idx-(per-1)/2)*wr*2.08+(wr if lay % 2 else 0), wr+lay*wr*1.86
        a, b = slot_(k), slot_(min(turns-1, k+1)); r = a[0]+(b[0]-a[0])*f; z = a[1]+(b[1]-a[1])*f; an = 2*math.pi*t
        w = noise.noise(Vector((math.cos(an)*1.3+ph, math.sin(an)*1.3, t*.33)))*wr*jitter*3; r += w; pts.append(Vector((r*math.cos(an)*1.03, r*math.sin(an), z+max(0, w)*.35)))
    ps = [_sweep0(pts, wr, mat, 9 if LOD < 1 else 10)]
    if tie:
        for a in (40, 165, 285):
            W, Hh = (per*wr*2.08)/2+wr*.75, layers*wr*1.86+wr*.4; ps += rot([sheet(lambda u, v, W=W, Hh=Hh: (R0+(W*1.05)*math.cos(2*math.pi*u)*(1 if abs(math.cos(2*math.pi*u)) < .8 else 1.0), (v-.5)*wr*1.5, max(.0012, Hh*.53+Hh*.56*math.sin(2*math.pi*u))), 22, 1, .0016, "Fabric")], z=a)
    return ps
def _line_end(at, d, r, kind="cam"):
    """Hose end fitting pointing along d."""
    if kind == "cam":
        g = [lathe([(0, 0), (r*1.18, 0), (r*1.22, r*.2), (r*1.22, r*1.9), (r*1.02, r*2.0), (0, r*2.0)], mat="SteelGalv", bv=r*.05, n=20), lathe([(0, r*1.9), (r*1.0, r*1.9), (r*1.0, r*2.5), (r*1.55, r*2.6), (r*1.55, r*4.6), (r*1.30, r*4.75), (r*1.0, r*4.75), (r*.95, r*2.9), (0, r*2.9)], mat="Brass", bv=r*.07, n=28)]
        for s in (-1, 1): g += [box(r*.55, r*.5, r*1.7, (s*r*1.62, 0, r*3.4), "Brass", r*.1), wire([(s*r*1.8, 0, r*3.0), (s*r*2.15, 0, r*2.4), (s*r*2.0, 0, r*1.0)], r*.16, "SteelRaw", r*.3, 6)]
        for z in (.45, 1.15): g.append(tube(r*1.30, r*1.15, r*.34, (0, 0, r*z), 'Z', "SteelRaw", r*.05, 24))
    else: g = [lathe([(0, 0), (r*1.2, 0), (r*1.25, r*.3), (r*1.25, r*2.0), (0, r*2.0)], mat="SteelRaw", bv=r*.06, n=20), poly(circle(r*1.65, n=6), r*1.5, 'Z', (0, 0, r*1.9), "Brass", r*.1), lathe([(0, r*3.3), (r*1.2, r*3.3), (r*1.2, r*4.6), (r*.8, r*4.6), (r*.75, r*3.8), (0, r*3.8)], mat="Brass", bv=r*.05, n=20)]
    return place(g, at, d)
@asset("SM_Prop_HoseCoil", (.55, -.85, .62), (0, 0, .03), 44)
def hose_coil():
    """Acid-wash hose, coiled flat and strapped; both couplings lie on the floor."""
    r = .0145; ps = _coil(.205, r, 9, "Rubber", 3, .22, seg=54); P = ps[0].me.vertices; n = len(P)//10; c = lambda i: sum((P[i*10+k].co for k in range(10)), Vector())/10
    a, a2 = c(0), c(1); d = (a-a2).normalized(); e = fcurve([a2, a, a+d*.06+Vector((.012, 0, 0)), (.285, -.200, r*1.3), (.235, -.300, r*1.3)], r, 8); ps.append(sweep(e, r, "Rubber", 10)); ps += _line_end(e[-1], e[-1]-e[-2], r); move(ps[-8:], z=.004)
    b, b2 = c(n-1), c(n-2); d = (b-b2).normalized(); e = fcurve([b2, b, b+d*.07, b+d*.13+Vector((.05, .02, -.030)), (.330, .180, r*1.35), (.390, .110, r*1.35)], r, 8); ps.append(sweep(e, r, "Rubber", 10)); ps += _line_end(e[-1], e[-1]-e[-2], r, "nut")
    return move(ps, z=max(0, -bounds(ps)[0].z)), None
@asset("SM_Prop_HoseRun", (1.2, -2.9, 1.5), (.1, 0, 0), 76, close=((.15, -.70, .55), (.0, .05, .02), 48))
def hose_run():
    """4 m of wire-reinforced suction hose snaking along X, joined by a cam coupling near the middle."""
    r = .026; pts = [(-1.90, -.30, r), (-1.55, -.24, r), (-1.10, .10, r), (-.62, .30, r), (-.16, .15, r), (.0, .055, r)]; q = [(.1125, -.0670, r), (.32, -.170, r), (.76, -.30, r), (1.18, -.10, r), (1.52, .22, r), (1.86, .28, r)]
    ps = [hose(pts, r, "Rubber", .017, .11, n=14), hose(q, r, "Rubber", .017, .11, n=14)]; d = (Vector(q[0])-Vector(pts[-1])).normalized(); a, b = Vector(pts[-1]), Vector(q[0]); m = (a+b)/2; rr_ = r*.86
    g = _line_end(a-d*.012, d, rr_)+place([lathe([(0, 0), (r*1.05, 0), (r*1.08, r*.2), (r*1.08, r*1.9), (r*.9, r*2.1), (r*.9, r*3.0), (0, r*3.0)], mat="SteelGalv", bv=.001, n=20), tube(r*1.16, r*1.02, r*.34, (0, 0, r*.4), 'Z', "SteelRaw", .001, 24), tube(r*1.16, r*1.02, r*.34, (0, 0, r*1.1), 'Z', "SteelRaw", .001, 24)], b+d*.012, -d)
    ps += move(g, z=.009)
    e0 = Vector(pts[0]); ps += move(_line_end(e0+Vector((.012, .001, 0)), (-1, -.10, 0), rr_), z=.009); e1 = Vector(q[-1]); ps += move(_line_end(e1-Vector((.012, 0, 0)), (1, .06, 0), rr_, "nut"), z=.012)
    return move(ps, z=max(0, -bounds(ps)[0].z)), None
@asset("SM_Prop_CableReel", (.95, -1.35, .95), (0, 0, .28), 40)
def cable_reel():
    """Power-cable reel in a tubular stand, crank on one side, socket plate on the other. Axle along X."""
    a = "PaintAccent"; ps = []; zc = .335; w = .30
    for s in (-1, 1):
        x = s*(w/2+.052); ps += [sweep(fillet([(x, -.250, .014), (x, -.225, .014), (x, -.075, zc+.235), (x, .075, zc+.235), (x, .225, .014), (x, .250, .014)], .045), .0125, a, 14)]
        ps += [sweep([(x, -.170, .1105), (x, .170, .1105)], .0100, a, 12), box(.006, .070, .300, (x, 0, .235), a, .002), lathe([(0, 0), (.034, 0), (.034, .010), (.020, .014), (0, .014)], (x, 0, zc), 'X' if s > 0 else '-X', "SteelRaw", .002, 24), bolt((x+s*.014, 0, zc), 'X' if s > 0 else '-X', .012)]
        ps += [sweep([(x, y, .014), (x, y*1.13, .014)], .0165, "Rubber", 14) for y in (-.235, .235)]
        fl = [lathe([(.028, 0), (.075, 0), (.082, .007), (.150, .007), (.157, 0), (.214, 0), (.221, .004), (.221, .009), (.214, .0055), (.028, .0035), (.028, 0)] if False else [(.028, 0), (.075, 0), (.082, .006), (.150, .006), (.157, 0), (.215, 0), (.222, .004), (.222, .0075), (.214, .0035), (.158, .0035), (.151, .0095), (.081, .0095), (.074, .0035), (.028, .0035), (.028, 0)], (0, 0, 0), 'X' if s > 0 else '-X', "PaintDark", .0008, 56), loop_wire(circle(.222, n=56), .0055, "PaintDark", 'X', (s*.004, 0, 0), 8)]
        fl += rot([poly(slot(.105, .020), .0030, 'X', (s*.0085-.0015, .115, 0), "PaintDark", .0014, 1)], x=0) if False else []
        for k in range(6): fl.append(poly([(.088, -.012), (.145, -.018), (.145, .018), (.088, .012)], .005, 'X', (s*.0085-.0025, 0, 0), "PaintDark", .002).rot(x=60*k)); fl.append(bolt((s*.0040, .052*math.cos(math.pi/3*k), .052*math.sin(math.pi/3*k)), 'X' if s > 0 else '-X', .0052))
        ps += move(fl, s*w/2, 0, zc)
    for y in (-.235, .235): ps.append(sweep([(-(w/2+.052), y, .014), (w/2+.052, y, .014)], .0115, a, 14))
    ps += [sweep([(-(w/2+.052), 0, zc+.235), (w/2+.052, 0, zc+.235)], .0125, a, 14), place([tube(.0165, .0122, .150, (0, 0, -.075), 'Z', "Rubber", .003, 18)], (0, 0, zc+.235), (1, 0, 0)), cyl(.0130, w+.13, (-(w+.13)/2, 0, zc), 'X', "SteelRaw", .001, 16), cyl(.095, w, (-w/2, 0, zc), 'X', "PaintDark", 0, 36)]
    r = .0078; nr = int(w/(2*r*1.04)); step = w/nr                                                                                      # wound cable: helix layers, partly run out
    for lay, cnt in ((0, nr), (1, nr), (2, nr), (3, nr), (4, nr), (5, int(nr*.55))):
        R_ = .095+r+lay*r*1.84; P = []
        for i in range(cnt*28+1): t = i/28; x = -w/2+step*(.5+min(cnt-1, int(t)+min(1, max(0, (t % 1)-.85)/.15))); a_ = 2*math.pi*t; P.append((x, R_*math.cos(a_), zc+R_*math.sin(a_)))
        if lay >= 3: ps.append(sweep(P, r, "Rubber", 8))
    x = -w/2+step*int(nr*.55); R_ = .095+r+5*r*1.84; tail = fcurve([(x, -R_*.2, zc+R_*.98), (x, -R_, zc+.02), (x+.004, -R_-.012, zc-.10), (x-.02, -.245, .10), (x-.05, -.33, r), (x-.02, -.43, r), (x+.10, -.44, r), (x+.17, -.36, r)], r, 10); ps.append(sweep(tail, r, "Rubber", 10)); d = tail[-1]-tail[-2]
    ps += move(place([lathe([(0, 0), (.012, 0), (.015, .014), (.027, .034), (.029, .040), (.029, .088), (0, .088)], mat="PaintBlue", bv=.002, n=24), tube(.0265, .0235, .032, (0, 0, .086), 'Z', "PaintBlue", .001, 24)]+[cyl(.0028, .028, (.013*math.cos(q), .013*math.sin(q), .088), 'Z', "Brass", .0005, 8) for q in (0, 1.57, 3.14, 4.71)], tail[-1]-d*.4, d), z=.0225)
    # crank (+X) and socket plate (-X, fixed to the stand)
    x = w/2+.082; ps += [poly([(-.016, -.016), (.016, -.016), (.012, .150), (-.012, .150)], .008, 'X', (x, 0, zc), "SteelRaw", .002).rot(x=-38, about=(x, 0, zc))]; cc = Vector((0, 0, .138)); cc.rotate(Euler((math.radians(-38), 0, 0))); ps += [cyl(.0065, .030, (x+.004, cc.y, zc+cc.z), 'X', "SteelRaw", .001, 12), place([lathe([(0, 0), (.014, 0), (.0165, .02), (.0165, .06), (.013, .084), (0, .086)], mat="PlasticBlack", bv=.002, n=18)], (x+.020, cc.y, zc+cc.z), (1, 0, 0))]
    ps += [box(.060, .170, .130, (-(w/2+.088), 0, zc-.02), "PaintDark", .006, 3)]
    for y in (-.040, .040): ps += [cyl(.0300, .010, (-(w/2+.118), y, zc-.035), '-X', "PaintBlue", .002, 28), box(.007, .060, .062, (-(w/2+.131), y, zc-.030), "PaintBlue", .004, 3, rot=(0, 0, 0)), cyl(.0045, .056, (-(w/2+.129), y, zc+.002), 'Y', "SteelRaw", .0008, 10).move(0, -.028, 0)]
    ps += [cyl(.0105, .008, (-(w/2+.118), 0, zc+.022), '-X', "PaintRed", .001, 16), box(.0006, .070, .020, (-(w/2+.1183), 0, zc+.036), "SteelRaw", 0)] ; return ps, [((0, 0, .29), (.46, .50, .58))]

@asset("SM_Prop_Shelf", (1.35, -3.0, 1.55), (0, 0, 1.06), 54, lod=.55, close=((.35, -1.10, 1.45), (.05, -.05, 1.18), 58))
def shelf():
    """Slotted-angle rack 1.2 x 0.45 x 2.0 with maintenance stock."""
    g = "PaintGrey"; W, D, H = 1.2, .45, 2.0; ps = []; hs_ = [rect(.011, .019, (0, .06+.065*i), ch=.003) for i in range(29)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            ps.append(poly(rect(.042, H, (0, H/2)), .0024, 'Y', (sx*(W/2-.021), sy*(D/2)-(.0024 if sy > 0 else 0), 0), g, 0, holes=hs_)); ps.append(poly(rect(.042, H, (0, H/2)), .0024, 'X', (sx*W/2-(.0024 if sx > 0 else 0), sy*(D/2-.021), 0), g, 0, holes=hs_))
            ps += [box(.070, .070, .004, (sx*(W/2-.024), sy*(D/2-.024), .002), "SteelDark", .001), box(.048, .048, .012, (sx*(W/2-.0225), sy*(D/2-.0225), H), "PlasticBlack", .003)]
    zs = (.110, .630, 1.075, 1.490, 1.930); 
    for z in zs:
        ps.append(calm(poly([(-D/2+.004, z-.036), (-D/2+.004, z), (D/2-.004, z), (D/2-.004, z-.036), (D/2-.016, z-.036), (D/2-.016, z-.0335), (D/2-.0065, z-.0335), (D/2-.0065, z-.0024), (-D/2+.0065, z-.0024), (-D/2+.0065, z-.0335), (-D/2+.016, z-.0335), (-D/2+.016, z-.036)][::-1], W-.008, 'X', (-(W-.008)/2, 0, 0), g, .0007, 1), .60)); ps.append(box(W-.02, .050, .012, (0, 0, z-.008), g, .002))
        for sx in (-1, 1):
            ps.append(box(.0024, D-.012, .034, (sx*(W/2-.0052), 0, z-.018), g, .0006, 1))
            for sy in (-1, 1): ps.append(bolt((sx*(W/2-.022), sy*D/2, z-.018), 'Y' if sy > 0 else '-Y', .0062, "SteelGalv")); ps.append(poly([(0, 0), (sx*.060, 0), (sx*.060, -.060)] if sx > 0 else [(0, 0), (-.060, -.060), (-.060, 0)], .0022, 'Y', (sx*(W/2-.066), sy*(D/2-.0036)-.0011, z-.036), g, .0004, 1))
    a = math.degrees(math.atan2(.90, 1.13)); L = math.hypot(.90, 1.13)
    for s in (-1, 1): ps.append(poly(rect(L, .024), .0024, 'Y', (0, D/2+.0005+(.0030 if s > 0 else 0), 0), g, .0005, 1).rot(y=-s*a).move(0, 0, 1.08))
    ps.append(bolt((0, D/2+.0059, 1.08), 'Y', .0058, "SteelGalv")); t = .0005
    # floor level: jerrycans, bucket-size tins
    ps += move(rot(jerrycan()[0], z=88), -.44, .0, zs[0]+t)+move(rot(jerrycan("PaintRed")[0], z=93), -.235, .01, zs[0]+t)+move(t_tin(.095, .20, "SteelGalv", "PaintGreen"), .02, .06, zs[0]+t)+move(t_tin(.095, .20, "SteelGalv", "PaintRed"), .06, -.125, zs[0]+t)+move(t_tin(.095, .20, "SteelGalv", "PaintGreen"), .03, .055, zs[0]+.2008+t)
    for i in range(3): ps += move(_filter(.062, .34), .235+.135*i, .06-.05*(i % 2), zs[0]+t)
    # instrument case, spare filters lying down
    ps += move(rot(crate_small()[0], z=3), -.30, .02, zs[1]+t); f = [rot(_filter(.055, .30), x=90, z=0) for _ in range(3)]
    ps += move(ground(f[0]), .10, .14, zs[1]+t)+move(ground(f[1]), .212, .15, zs[1]+t)+move(ground(f[2]), .156, .145, zs[1]+t+.0955)+move(rot(_carton(.27, .30, .19), z=-4), .425, .02, zs[1]+t)
    # picking bins and boxes
    for i, (m, n) in enumerate((("PaintBlue", 26), ("PaintBlue", 20), ("PaintRed", 24), ("PaintBlue", 0), ("PaintAccent", 18))): ps += move(rot(_bin(m=m, fill=n), z=(0, 0, 1.5, -3, 0)[i]), -.45+.2235*i, -.035, zs[2]+t)
    # coil, sprays, tape, carton with an open flap
    ps += move(_coil(.135, .0105, 8, "Rubber", 2), -.36, -.02, zs[3]+t)+move(rot(_carton(.32, .26, .21), z=5), .02, .03, zs[3]+t)
    for i, (x, y) in enumerate(((.27, -.12), (.35, -.10), (.43, -.13), (.31, -.03), (.40, .0))): ps += move(t_can(.033, .20, ("PaintRed", "PaintBlue", "PaintRed", "PaintAccent", "PaintBlue")[i]), x, y, zs[3]+t)
    ps += move(t_tape(.05, .025), .50, .06, zs[3]+t)+move(t_tape(.05, .025), .503, .058, zs[3]+t+.0255)
    rl = [cyl(.095, .62, (-.31, 0, 0), 'X', "Foil", .004, 40)]+[tube(.0965, .090, .020, (x, 0, 0), 'X', "PlasticBlack", .001, 40) for x in (-.18, .16)]+[loop_wire([(q*math.cos(q*160), q*math.sin(q*160)) for q in np.linspace(.02, .088, 60)], .0022, "Fabric", 'X', (.3105, 0, 0), 6)]
    ps += move(ground(rl), -.20, .02, zs[4]+t)+move(rot(_carton(.36, .28, .16), z=-6), .36, -.01, zs[4]+t)
    ps += [box(.32, .002, .075, (0, -D/2-.004, zs[4]-.004+.012), "SteelRaw", .0008, 1)]+move(sign("PUMP", .290, (0, 0, 0), backing=False), 0, -D/2-.0045, zs[4]+.008)
    return ps, [((0, 0, 1.0), (W, D, 2.0))]
def _filter(r, h):
    """Pleated filter cartridge."""
    n = 28*2; o = [((r*.93 if i % 2 else r*.80)*math.cos(2*math.pi*i/n), (r*.93 if i % 2 else r*.80)*math.sin(2*math.pi*i/n)) for i in range(n)]
    return [poly(o, h-.05, 'Z', (0, 0, .025), "Paper", 0, 1, slice=9), lathe([(0, 0), (r, 0), (r, .026), (0, .026)], mat="PaintDark", bv=.002, n=32), lathe([(0, h-.026), (r, h-.026), (r, h-.004), (r*.6, h), (r*.30, h), (r*.28, h-.010), (0, h-.010)], mat="PaintDark", bv=.002, n=32), tube(r*.955, r*.90, .004, (0, 0, h*.5), 'Z', "SteelGalv", .0005, 32)]

@asset("SM_Prop_PalletJack", (1.75, -2.2, 1.55), (0, .02, .56), 50, close=((.75, -.10, .95), (0, .46, .38), 46))
def pallet_jack():
    """Hand pallet truck, forks towards -Y (lowered), tiller towards +Y. Origin under the middle of the footprint."""
    a, d = "PaintAccent", "PaintDark"; ps = []
    for s in (-1, 1):
        x = s*.190; pr = [(.315, .046), (.315, .086), (-.690, .086), (-.760, .066), (-.775, .050), (-.765, .040), (-.700, .046)]
        ps.append(poly(pr[::-1], .160, 'X', (x-.080, 0, 0), a, .006, 3)); ps += [box(.010, .92, .030, (x+q*.072, -.14, .036), a, .002) for q in (-1, 1)]
        ps += [cyl(.036, .088, (x-.044, -.595, .036), 'X', "PlasticGrey", .004, 28), cyl(.0070, .140, (x-.070, -.595, .036), 'X', "SteelRaw", .001, 12), poly([(-.62, .022), (-.50, .018), (-.40, .034), (-.40, .046), (-.62, .046)], .010, 'X', (x+.048, 0, 0), "SteelRaw", .002), poly([(-.62, .022), (-.50, .018), (-.40, .034), (-.40, .046), (-.62, .046)], .010, 'X', (x-.058, 0, 0), "SteelRaw", .002)]
        ps.append(poly([(.300, .046), (.340, .046), (.420, .160), (.420, .345), (.392, .345), (.330, .170), (.300, .100)], .012, 'X', (s*.262-.006, 0, 0), a, .004)); ps.append(weld((s*.255, .318, .088), (s*.120, .318, .088), .004, a))
    ps += [box(.540, .012, .200, (0, .352, .150), a, .004, rot=(-22, 0, 0)), box(.400, .100, .014, (0, .398, .342), a, .004), poly(rr(.300, .160, .02, (0, .215)), .010, 'Y', (0, .408, 0), a, .003)]+move(sign("MAXLOAD", .230, (0, 0, 0)), 0, .352-.030, .175)[:0]
    # pump block, ram, steering head and wheels
    y = .470; ps += [zloft([(.130, .120, .150, .020), (.180, .140, .170, .024), (.262, .140, .170, .024), (.272, .124, .154, .020)], d, .005, cxy=None) if False else move([zloft([(.130, .120, .150, .020), (.180, .140, .170, .024), (.262, .140, .170, .024), (.272, .124, .154, .020)], d, .005)], 0, y, 0)]
    ps += [cyl(.0360, .085, (0, y-.030, .262), 'Z', d, .003, 28), cyl(.0220, .070, (0, y-.030, .290), 'Z', "SteelRaw", .001, 24), cyl(.0300, .018, (0, y-.030, .352), 'Z', "SteelRaw", .003, 24), cyl(.0230, .080, (0, y+.055, .255), 'Z', d, .002, 24), cyl(.0130, .062, (0, y+.055, .320), 'Z', "SteelRaw", .001, 18), poly(circle(.013, n=6), .012, 'X', (.070, y+.02, .215), "SteelRaw", .001, 1), cyl(.008, .030, (-.070, y-.03, .200), '-X', "Brass", .001, 12)]
    ps += [cyl(.040, .050, (0, y, .088), 'Z', "SteelRaw", .003, 28), box(.170, .056, .030, (0, y, .100), d, .005, 3), cyl(.0100, .236, (-.118, y, .090), 'X', "SteelRaw", .001, 14)]
    for s in (-1, 1): ps += [lathe([(0, -.024), (.058, -.024), (.062, -.018), (.062, .018), (.058, .024), (0, .024)], (s*.082, y, .090), 'X', "PlasticGrey", .003, 32), lathe([(.060, -.025), (.086, -.025), (.090, -.018), (.090, .018), (.086, .025), (.060, .025), (.060, -.025)], (s*.082, y, .090), 'X', "Rubber", .003, 40), cyl(.018, .008, (s*.106-(0 if s > 0 else .008), y, .090), 'X', "SteelRaw", .0015, 18)]
    ps += [sweep(curve([(-.092, y-.03, .200), (-.125, y-.05, .195), (-.110, y-.02, .262), (-.040, y+.045, .280)], 8), .0055, "Rubber", 10)]
    # tiller: yoke, tube, loop handle with release lever
    A = Vector((0, y+.050, .215)); u = Vector((0, .26, .97)).normalized(); T = A+u*1.0; k = math.degrees(math.atan2(.26, .97))
    for s in (-1, 1): ps.append(rot([box(.010, .050, .190, (s*.080, 0, .080), d, .003)], x=-k)[0].move(*A)); ps.append(cyl(.012, .010, (s*.085-(0 if s > 0 else .010), A.y, A.z), 'X', "SteelRaw", .002, 16))
    ps += [rot([box(.170, .046, .016, (0, 0, .176), d, .003)], x=-k)[0].move(*A), sweep([A+u*.170, T], .0190, a, 18), cyl(.0100, .190, (-.095, A.y, A.z), 'X', "SteelRaw", .001, 14)]
    lp = [(0, 0, 0), (-.055, 0, .030), (-.110, 0, .085), (-.110, 0, .185), (-.070, 0, .215), (.070, 0, .215), (.110, 0, .185), (.110, 0, .085), (.055, 0, .030), (0, 0, 0)]; h = [sweep(fillet(lp, .030), .0125, a, 14), place([tube(.0170, .0120, .110, (0, 0, -.055), 'Z', "Rubber", .003, 18)], (0, 0, .215), (1, 0, 0))]
    h += [box(.040, .030, .060, (0, 0, .010), d, .005, 3), poly([(-.012, .02), (.012, .02), (.016, .120), (.040, .150), (.040, .164), (-.040, .164), (-.040, .150), (-.016, .120)], .008, 'Y', (0, -.004, 0), "SteelRaw", .002)]; ps += move(rot(h, x=-k), *T)
    ps.append(sweep([A+u*.19+Vector((0, .026, 0)), T+Vector((0, .010, -.02))], .0028, "SteelRaw", 6)); ps += [tube(.0245, .0186, .012, (0, 0, 0), 'Z', d, .001, 20)] and place([tube(.0245, .0186, .014, (0, 0, .50), 'Z', d, .001, 20)], A, u)
    ps += move(rot(sign("MAXLOAD", .240, (0, 0, 0)), z=180), 0, .4195, .235)+move(rot(sign("w_general", .085, (0, 0, 0)), x=-22), .175, .3445, .158)
    ps += [poly(slot(.300, .024), .006, 'Y', (0, -.006, 0), a, .0022, 2).rot(x=-22).move(-.060, .3445, .158+q) for q in (-.032, .032)]
    return ps, [((0, -.23, .043), (.54, 1.10, .086)), ((0, .44, .20), (.54, .22, .36)), ((0, .68, .75), (.24, .20, .95))]

@asset("SM_Prop_Barrier", (1.15, -2.0, 1.25), (0, 0, .50), 44)
def barrier():
    """Expanding trellis barrier, 1.7 m wide and 1.0 m high, on two weighted posts."""
    a, k = "PaintAccent", "PaintDark"; ps = []; W, H = 1.62, 1.0
    for s in (-1, 1):
        x = s*W/2; ps += [box(.042, .042, H-.03, (x, 0, (H-.03)/2+.02), k, .004, 3), box(.050, .050, .018, (x, 0, H-.004), "PlasticBlack", .005, 3)]
        ps += [box(.060, .440, .034, (x, 0, .040), k, .005, 3), poly([(-.080, .055), (-.022, .055), (-.022, .150)], .008, 'X', (x-.004, 0, 0), k, .002, 1), poly([(.080, .055), (.022, .150), (.022, .055)][::1], .008, 'X', (x-.004, 0, 0), k, .002, 1)]+[cyl(.020, .024, (x, y, 0), 'Z', "Rubber", .004, 18) for y in (-.190, .190)]
        ps += [tube(.0145, .0052, .010, (x+s*0, -.024, z), '-Y', "SteelRaw", .001, 14) for z in (.23,)]+[box(.010, .012, .56, (x, -.026, .60), "PlasticBlack", .002)]
    n = 7; pitch = (W-.0)/n; za, zb = .20, .90; zm = (za+zb)/2; ang = math.atan2((zb-za), pitch*2); L = math.hypot(zb-za, pitch*2)+.040
    for i in range(-1, n):                                                                                # two layers of flat bars, riveted at every crossing
        for lay, dr in ((0, 1), (1, -1)):
            x0, x1 = -W/2+pitch*i, -W/2+pitch*(i+2); z0, z1 = (za, zb) if dr > 0 else (zb, za)
            c0, c1 = max(x0, -W/2), min(x1, W/2); f0, f1 = (c0-x0)/(x1-x0), (c1-x0)/(x1-x0); p, q = Vector((c0, 0, z0+(z1-z0)*f0)), Vector((c1, 0, z0+(z1-z0)*f1))
            m = (p+q)/2; ln = (q-p).length+.034; an = math.degrees(math.atan2(q.z-p.z, q.x-p.x)); y = -.0305-.0050*lay
            ps.append(poly(slot(ln, .030), .0042, 'Y', (0, y, 0), a, .0012, 1).rot(y=-an).move(m.x, 0, m.z))
            for j in range(5):
                if (j+i) % 2 == 0 and f0 < .1+j*.2 < f1: t_ = .1+j*.2; c = Vector((x0, 0, z0)).lerp(Vector((x1, 0, z1)), t_); ps.append(poly([(-.040, -.0142), (.022, -.0142), (.040, .0142), (-.022, .0142)], .0006, 'Y', (0, y-.0006, 0), k, 0).rot(y=-an).move(c.x, 0, c.z)) if lay else None
    for i in range(n+1):
        x = -W/2+pitch*i
        for z in (za, zm, zb): ps += [lathe([(0, 0), (.0100, 0), (.0085, .0035), (.004, .0050), (0, .0052)], (x, -.0355, z), '-Y', "SteelRaw", 0, 14)]
    for s in (-1, 1): ps += [box(.036, .012, .036, (s*W/2, -.0250, z), "SteelRaw", .002) for z in (za, zm, zb)]
    ps = [p for p in ps if p]; ps += move(sign("NO_ENTRY", .480, (0, 0, 0)), 0, -.0465, .55); ps += [box(.500, .004, .140, (0, -.0440, .55), "SteelRaw", .001)]+[box(.016, .010, .016, (x, -.0400, z), "SteelRaw", .001) for x in (-.2314, .0) for z in (.55,)]
    ps += catenary_chain(); return ps, [((0, 0, .5), (W+.08, .16, 1.0))]
def catenary_chain(): return chain(catenary((-.785, -.052, .955), (-.40, -.052, .905), .09, 14), .0024, "SteelRaw")[:0]
@asset("SM_Prop_Ladder", (1.45, -3.1, 1.45), (0, -.35, 1.22), 64, wall=True, close=((.45, -1.25, .55), (.05, -.62, .22), 50))
def ladder():
    """2.6 m site ladder leaning on a wall. Wall plane y = 0, origin on the floor at the wall, feet 0.68 m out."""
    L = 2.60; g = "SteelGalv"; ps = []; w = .40; hm = [(-.013, -.034), (.013, -.034), (.013, -.026), (-.005, -.026), (-.005, .026), (.013, .026), (.013, .034), (-.013, .034)]
    for s in (-1, 1):
        o = [(x*-s, y) for x, y in hm]; o = o if s < 0 else o[::-1]; ps.append(poly(o, L-.06, 'Z', (s*w/2, 0, .05), g, .0018, 2))
        ps += [box(.042, .086, .085, (s*w/2, 0, .046), "PaintDark", .005, 3), box(.046, .100, .024, (s*w/2, 0, .012), "Rubber", .005, 3), box(.036, .076, .070, (s*w/2, 0, L-.030), "Rubber", .008, 3)]+[bolt((s*(w/2+.021), y, .060), 'X' if s > 0 else '-X', .0060) for y in (-.022, .022)]
        ps += [box(.0012, .046, .30, (s*(w/2+.0136), 0, 1.35), "PaintAccent", .0003, 1)]
    n = 9; rung = [(-.0155, -.012), (.0155, -.012), (.0175, -.004), (.0175, .006), (.0155, .012), (-.0155, .012), (-.0175, .006), (-.0175, -.004)]
    for i in range(n):
        z = .26+.28*i; ps.append(poly(rung, w-.004, 'X', (-(w-.004)/2, 0, z), g, .0018, 2)); ps += [box(w-.05, .0032, .0022, (0, -.012+.006*k, z+.0126), g, .0006, 1, slice=9) for k in range(5)]
        for s in (-1, 1): ps += [lathe([(0, 0), (.0215, 0), (.0235, .003), (.0215, .006), (0, .006)], (s*(w/2-.006), 0, z), '-X' if s > 0 else 'X', g, .001, 18), lathe([(0, 0), (.0165, 0), (.0150, .004), (0, .005)], (s*(w/2+.0128), 0, z), 'X' if s > 0 else '-X', g, .0008, 16)]
    th = math.asin(.68/L)-.0; rot(ps, x=-math.degrees(th)); lo, hi = bounds(ps); ps = move(ps, 0, -hi.y-.0005, -lo.z)
    return ps, None

# ================================================================== debris (scatter patches, flat on z = 0, no collision)
class Pile:
    """Height map used to settle loose pieces on the floor and on each other (lowest centre of mass that clears everything)."""
    def __init__(s, cell=.02): s.c, s.n = cell, int(2.4/cell); s.H = np.zeros((s.n, s.n), np.float32)
    def _pts(s, ps):
        o = []
        for p in flat(ps):
            c = np.empty(len(p.me.vertices)*3, np.float32); p.me.vertices.foreach_get("co", c); c = c.reshape(-1, 3)
            if len(p.me.polygons) < 3000: f = np.empty(len(p.me.polygons)*3, np.float32); p.me.polygons.foreach_get("center", f); c = np.vstack([c, f.reshape(-1, 3)])
            M = np.array(p.M); o.append(c @ M[:3, :3].T+M[:3, 3])
        return np.vstack(o)
    def _ix(s, q): return np.clip(((q[:, :2]+1.2)/s.c).astype(int), 0, s.n-1)
    def drop(s, ps, x, y, tilts=0, amp=10, sink=.0, free=0):
        """Settle a piece at x, y. tilts: number of trial tilts within +-amp degrees. free: number of nearby spots to try for a clear landing."""
        ps = flat(ps); P = s._pts(ps); best = None
        def trial(ax, ay, az, dx, dy):
            Q = P @ np.array(Euler((math.radians(ax), math.radians(ay), math.radians(az))).to_matrix()).T+np.array((x+dx, y+dy, 0)); i = s._ix(Q); l = float((s.H[i[:, 0], i[:, 1]]-Q[:, 2]).max()); return Q[:, 2].mean()+l, l
        e, l = trial(0, 0, 0, 0, 0); best = (e, l, 0, 0, 0, 0, 0)
        for k in range(free):
            c = (0, 0, R(-180, 180), R(-.05, .05), R(-.05, .05)); e, l = trial(*c)
            if e < best[0]-.0004: best = (e, l, *c)
        for k in range(tilts*5):
            w = amp*(1-.8*k/(tilts*5)); c = (max(-amp, min(amp, best[2]+R(-w, w))), max(-amp, min(amp, best[3]+R(-w, w))), *best[4:]); e, l = trial(*c)
            if e < best[0]: best = (e, l, *c)
        _, l, ax, ay, az, dx, dy = best; q = move(rot(ps, ax, ay, az), x+dx, y+dy, l-sink); Q = s._pts(q); i = s._ix(Q); np.maximum.at(s.H, (i[:, 0], i[:, 1]), Q[:, 2]); return q
def scatter(n, rx, ry, rmin, focus=1.0, tries=60, taken=None):
    """Blue-noise-like points in an ellipse, denser towards the middle."""
    o = [] if taken is None else taken; out = []
    for _ in range(n):
        for _ in range(tries):
            a, k = R(0, 2*math.pi), R(0, 1)**(.5*focus); x, y = rx*k*math.cos(a), ry*k*math.sin(a)
            if all((x-u)**2+(y-v)**2 > (rmin+w)**2 for u, v, w in o): o.append((x, y, rmin)); out.append((x, y)); break
    return out
def loose_bolt(r, L, mat="SteelGalv"):
    """Hex bolt with a threaded shank, lying on its side along X."""
    pr = [(0, 0), (r, 0), (r, L*.42)]; k = 7
    for i in range(k): z = L*(.42+.55*i/k); pr += [(r*.80, z+L*.02), (r, z+L*.55/k)]
    pr += [(r*.8, L), (0, L)]
    ps = [lathe(pr, mat=mat, bv=0, n=10, slice=9), poly(circle(r*1.85, n=6), r*1.3, 'Z', (0, 0, -r*1.3), mat, r*.16, 1)]
    ps = place(ps, (0, 0, 0), (1, 0, 0)); lo, hi = bounds(ps); a = math.degrees(math.asin(min(.9, .82*r/(L*.98)))); return ground(rot(ps, y=a))
def loose_nut(r, mat="SteelGalv"): return [poly(circle(r*1.85, n=6), r*1.6, 'Z', (0, 0, 0), mat, r*.16, 1, holes=[circle(r, n=10)])]
def loose_washer(r, mat="SteelGalv"): return [tube(r*2.1, r*1.08, r*.30, mat=mat, bv=r*.05, n=16)]
@asset("SM_Debris_Bolts", (.55, -.95, .75), (0, 0, 0), 60, close=((.10, -.42, .22), (0, 0, 0), 50))
def debris_bolts():
    P = Pile(.006); ps = []; tk = []; k = 0; ms = ("SteelGalv", "SteelDark", "SteelGalv", "Rust", "SteelRaw")
    for r, L, n in ((.010, .085, 7), (.008, .060, 15), (.006, .038, 18)):
        for x, y in scatter(n, .62, .42, .024 if r > .007 else .016, 1.5, taken=tk): ps += P.drop(rot(loose_bolt(r, L*R(.8, 1.15), ms[k % 5]), z=R(0, 360)), x, y, free=14); k += 1
    for r, n in ((.010, 8), (.008, 13), (.006, 12)):
        for x, y in scatter(n, .66, .46, .015, 1.4, taken=tk): q = loose_nut(r, ms[(k*3) % 5]); (rot(q, x=90) and ground(q)) if k % 6 == 0 else None; ps += P.drop(rot(q, z=R(0, 360)), x, y, free=10); k += 1
    for r, n in ((.010, 9), (.008, 14), (.006, 12)):
        for x, y in scatter(n, .70, .48, .014, 1.3, taken=tk): ps += P.drop(rot(loose_washer(r, ms[(k*2) % 5]), z=R(0, 360)), x, y, 2, 14, free=6); k += 1
    for x, y in scatter(5, .5, .35, .03, 1.2, taken=tk):                                                   # sheared studs and split pins
        ps += P.drop(rot(ground(rot([lathe([(0, 0), (.0095, .002), (.0098, .006), (.0082, .010), (.0098, .016), (.0082, .021), (.0098, .027), (.0082, .032), (.0098, .038), (.0085, .046), (.0060, .049), (.0078, .054), (0, .050)], mat="SteelDark", bv=0, n=12)], y=90)), z=R(0, 360)), x, y)
    for x, y in scatter(6, .6, .4, .02, 1.0, taken=tk): ps += P.drop(rot([sweep(curve([(-.020, 0, .0014), (.010, .001, .0014), (.020, .0045, .0014), (.0225, 0, .0014), (.018, -.0045, .0014), (.008, -.001, .0014), (-.022, -.006, .0014)], 5), .0013, "SteelRaw", 6)], z=R(0, 360)), x, y)
    return ps, None

def bent_plate(w, h, mat="PaintGrey", fold=(.3, 55), curl=.05, torn=(0, 0, 1, 1), t=.0032, bead=0, sd=0, cell=.030):
    """Torn sheet: fold = (position 0..1, degrees), curl = buckle height, torn = ragged edges (-x, +x, -y, +y)."""
    nu, nv = max(8, int(w/cell)), max(8, int(h/cell)); f0, fa = fold; a = math.radians(fa); R_ = .05
    def f(u, v):
        x, y = (u-.5)*w, (v-.5)*h; e = lambda k: .75*noise.noise(Vector((k*3.2, sd*3.1, 1)))+.22*noise.noise(Vector((k*15, sd, 5)))
        x += torn[0]*w*.17*(e(v)+.35)*(1-u)**5+torn[1]*w*.17*(e(v+9)-.35)*u**5; y += torn[2]*h*.17*(e(u+3)+.35)*(1-v)**5+torn[3]*h*.17*(e(u+7)-.35)*v**5
        z = curl*(noise.noise(Vector((u*1.5+sd, v*1.5, sd)))+.10*noise.noise(Vector((u*5+sd, v*5, 2))))
        if bead:
            for b in range(bead): z += .010*max(0, 1-abs(v-(.28+.44*b/max(1, bead-1)))/.035)*(1 if .14 < u < .86 else 0)
        s = x-(f0-.5)*w-.10*y; L = R_*abs(a)                                                              # smooth fold around a slightly skewed line
        if s > 0 and a:
            sg = math.copysign(1, a); q = min(s, L)/R_; ox, oz = R_*math.sin(q), R_*(1-math.cos(q)); r = max(0, s-L); x = x-s+ox+r*math.cos(q)-z*math.sin(q)*sg*sg; z = sg*(oz+r*math.sin(q))+z*math.cos(q)
        return Vector((x, y, z))
    return [sheet(f, nu, nv, t, mat)]
@asset("SM_Debris_Plates", (1.1, -1.9, 1.35), (0, 0, .06), 48, key=.24)
def debris_plates():
    P = Pile(.018); ps = []; k = "SteelGalv"
    big = bent_plate(.84, .56, "PaintGrey", (.66, 42), .022, (0, 1, 0, 0), .0035, 3, 1, .024)+bolts([(-.37, y, .004+.022*noise.noise(Vector((.06*1.5+1, (y/.56+.5)*1.5, 1)))) for y in (-.22, .22)], 'Z', .0095); ps += P.drop(rot(big, z=14), -.12, .10, 6, 5)
    ps += P.drop(rot(bent_plate(.56, .40, "PaintDark", (.42, -30), .020, (0, 1, 0, 0), .004, 0, 2, .024), z=-32), .40, -.22, 24, 22)
    ps += P.drop(rot(bent_plate(.60, .26, k, (.58, 64), .012, (1, 0, 0, 0), .0018, 0, 3, .022), z=112), -.60, -.18, 24, 22)
    ps += P.drop(rot(bent_plate(.38, .26, "PaintGrey", (.5, 26), .016, (0, 1, 0, 1), .0035, 0, 4, .020), z=50), -.16, -.36, 24, 22)
    ps += P.drop(rot(bent_plate(.32, .13, "PaintAccent", (.35, 38), .006, (0, 1, 0, 0), .006, 0, 5, .018), z=-14), .22, .44, 24, 16)
    ps += P.drop(rot(bent_plate(.24, .19, k, (.6, 85), .010, (1, 0, 0, 1), .0016, 0, 6, .016), z=200), .66, .20, 24, 20)
    an = [cut(beam(.66, .06, .06, .006, .006, 'X', (0, 0, 0), "PaintDark", 'L'), [cyl(.008, .2, (x, .02, -.1), 'Z', "PaintDark", 0, 12) for x in (-.26, -.09, .09, .26)]), beam(.42, .045, .045, .005, .005, 'X', (0, 0, 0), "PaintAccent", 'L')]                                      # torn stiffener angles
    ps += P.drop(rot([an[0]], z=-24), .10, -.40, 24, 24)+P.drop(rot([an[1]], z=63), -.46, .38, 24, 24)
    tk = []
    for i, (x, y) in enumerate(scatter(13, .80, .56, .04, .6, taken=tk)): q = R(.03, .075); ps += P.drop(rot(bent_plate(q*1.7, q, ("PaintGrey", k, "PaintDark")[i % 3], (R(.3, .7), R(-45, 45)), q*.06, (1, 1, 0, 1), .0025, 0, 10+i, q/7), z=R(0, 360)), x, y, 6, 14, free=6)
    for x, y in scatter(12, .78, .54, .02, .7, taken=tk): ps += P.drop(rot(loose_bolt(.007, .045), z=R(0, 360)), x, y, free=12)
    return ps, None

@asset("SM_Debris_Glass", (.70, -1.2, .85), (0, 0, 0), 52, close=((.10, -.52, .28), (0, .02, 0), 52))
def debris_glass():
    P = Pile(.010); ps = []; tk = []; t = .006
    def shard(s, k):
        n = 3+int(R(0, 3)); a = sorted(2*math.pi*(i+R(-.32, .32))/n for i in range(n)); e = R(.45, 1); o = [(s*math.cos(q)*R(.75, 1.15), s*e*math.sin(q)*R(.75, 1.15)) for q in a]
        p = poly(o, t, 'Z', (0, 0, 0), "Glass", 0); p.raw = True; p.smooth = 30; return [p]
    for s0, s1, n, tl in ((.085, .14, 7, 0), (.045, .080, 24, 6), (.020, .040, 60, 5), (.007, .016, 150, 2)):
        for x, y in scatter(n, .68, .46, s0*.55, 1.25, 25, tk): ps += P.drop(rot(shard(R(s0, s1), n), z=R(0, 360)), x, y, tl if R(0, 1) < .6 else 0, 26)
    g = curve([(-.55, .30, .009), (-.20, .37, .010), (.10, .33, .009), (.42, .36, .012), (.60, .20, .009)], 9); gp = sheet(lambda u, v: g[min(len(g)-1, int(u*(len(g)-1)+.5))]+Vector((0, 0, (v-.5)*.017)), len(g)-1, 2, .007, "Rubber")                # torn glazing gasket
    ps += [gp]; ps += P.drop(rot([box(.30, .022, .012, (0, 0, .006), "SteelRaw", .002)], z=-21), .33, -.30, 8, 10); return ps, None

@asset("SM_Debris_Insulation", (.85, -1.45, .95), (0, 0, .03), 50, key=.24)
def debris_insulation():
    P = Pile(.03); ps = []
    def batt(w, d, h, sd, foil_=True):
        """Mineral-wool slab: one soft lofted body, combed strata on the broken sides, crushed corner, crinkled foil facing peeling off."""
        N = lambda a, b, c: noise.noise(Vector((a, b, c))); s0 = min(1, min(w, d)/.20); nx, ny, nz = max(6, int(w/.0165)), max(5, int(d/.0165)), max(5, int(h/.0072)); ta = sd*2.4; bm = bmesh.new(); V = {}
        def body(fx, fy, t):
            a_, b_ = 2*fx-1, 2*fy-1; m_ = max(abs(a_), abs(b_)); l_ = math.hypot(a_, b_) or 1; rn = m_/max(1e-6, (abs(a_)**5+abs(b_)**5)**.2)*(1+(.16+.34*(1-s0))*m_*(N(a_/l_*1.5+sd, b_/l_*1.5, 2)+.5*N(a_/l_*4+sd, b_/l_*4, 5)))
            x, y = a_*w/2*rn, b_*d/2*rn; ex, ey = min(fx, 1-fx)*w, min(fy, 1-fy)*d; e = min(ex, ey); c = max(0, min(1, (x*math.cos(ta)/w+y*math.sin(ta)/d-.18)/.40)); c = c*c*(3-2*c)
            hh = h*(.90+.42*N(x*5+sd, y*5, 0)+.16*N(x*17, y*17, sd))*(1-(.12+.22*s0)*math.exp(-e/(.016*s0+.002)))*(1-.62*c); z = t*hh+(.0042*N(x*48, y*48, sd)+.0024*N(x*120, y*120, sd))*t*(.45+.55*s0)
            q = math.exp(-e/(.030*s0+.004)); st = .0100*N(x*4+sd, y*4, t*h*150)+.0065*N(x*34, y*34, t*h*190)-.010*abs(2*t-1)**5; rg = -.035*abs(N(x*4.2, y*4.2, sd+3))-.018*abs(N(x*13, y*13, sd+7)); g = (st*1.35+rg*(.45+.55*t))*q*(.35+.65*s0)
            kx, ky = math.exp(-ex/(.03*s0+.004)), math.exp(-ey/(.03*s0+.004)); return Vector((x+(1 if x > 0 else -1)*g*kx, y+(1 if y > 0 else -1)*g*ky, max(0, z)))
        def v(i, j, l):
            if (i, j, l) not in V: V[i, j, l] = bm.verts.new(body(i/nx, j/ny, l/nz))
            return V[i, j, l]
        for i in range(nx):
            for j in range(ny): bm.faces.new((v(i, j, nz), v(i+1, j, nz), v(i+1, j+1, nz), v(i, j+1, nz)))
        for l in range(nz):
            for i in range(nx): bm.faces.new((v(i, 0, l), v(i+1, 0, l), v(i+1, 0, l+1), v(i, 0, l+1))); bm.faces.new((v(i+1, ny, l), v(i, ny, l), v(i, ny, l+1), v(i+1, ny, l+1)))
            for j in range(ny): bm.faces.new((v(0, j+1, l), v(0, j, l), v(0, j, l+1), v(0, j+1, l+1))); bm.faces.new((v(nx, j, l), v(nx, j+1, l), v(nx, j+1, l+1), v(nx, j, l+1)))
        bm.faces.new([v(i, 0, 0) for i in range(nx, 0, -1)]+[v(0, j, 0) for j in range(ny)]+[v(i, ny, 0) for i in range(nx)]+[v(nx, j, 0) for j in range(ny, 0, -1)]); out = [Part(hs._me(bm), "Paper", 0, raw=True, smooth=75)]
        if not foil_: return out
        def foil(u, v_):
            U_ = .02+u*(.62+.24*N(v_*3, sd, 8)+.06*N(v_*17, sd, 8)); c = body(U_, .02+.96*v_, 1); b = max(0, u-.80)/.20
            cr = .0032*abs(N(c.x*34+sd, c.y*34, 3))+.0016*abs(N(c.x*80, c.y*80, sd)); return c+Vector((-.030*b*b, 0, .0045+cr+.040*b**1.7*(.6+.7*N(v_*4, sd, 2))))
        out.append(sheet(foil, max(8, int(w/.021)), max(7, int(d/.021)), .0007, "Foil")); return out
    for i, (w, d, h, x, y, a) in enumerate(((.62, .40, .060, -.22, .10, 12), (.44, .34, .055, .36, -.12, -38), (.34, .24, .050, -.32, -.30, 74), (.28, .22, .050, .22, .32, 130), (.20, .16, .045, -.62, .22, 210))):
        ps += P.drop(rot(batt(w, d, h, i*2.3+.7), z=a), x, y, 8 if i else 0, 8, .004)
    tk = [(-.22, .10, .26), (.36, -.12, .2)]
    for i, (x, y) in enumerate(scatter(15, .75, .52, .045, .7, taken=tk)):                                   # torn tufts: small scraps of the same felt
        q = R(.05, .12); t_ = batt(q, q*R(.6, .95), R(.020, .036), 20+i*1.9, i % 4 == 0); ps += P.drop(rot(t_, z=R(0, 360)), x, y, 4, 20, .001, free=5)
    for i, (x, y) in enumerate(scatter(7, .72, .50, .05, .7, taken=tk)):
        s = R(.05, .11); sd = i*1.7; ps += P.drop(rot([sheet(lambda u, v: Vector(((u-.5)*s*2+.010*noise.noise(Vector((v*9, sd, 0))), (v-.5)*s+.010*noise.noise(Vector((u*9, sd, 2))), .014*noise.noise(Vector((u*2+sd, v*2, 1)))+.005*abs(noise.noise(Vector((u*9, v*9, sd)))))), 18, 12, .0007, "Foil")], z=R(0, 360)), x, y)
    for x, y, a in ((.05, -.42, 20), (.55, .22, -60)): ps += P.drop(rot([sweep(curve([(-.22, 0, .002), (-.05, .02, .030), (.10, -.01, .018), (.24, .02, .002)], 7), .0016, "SteelRaw", 6)], z=a), x, y)
    return ps, None

@asset("SM_Debris_Conduit", (.95, -1.55, 1.0), (0, 0, .03), 50, close=((-.15, -.70, .36), (-.15, 0, .02), 48))
def debris_conduit():
    P = Pile(.012); ps = []; g = "SteelGalv"
    def pipe_bit(pts, r, crush=(1, 1)):
        c = fcurve(pts, r, 8); p = sweep(c, r, g, 12, caps=False); a, b = c[0], c[-1]; da, db = (c[1]-c[0]).normalized(), (c[-1]-c[-2]).normalized()
        def f(v):                                                                                         # flattened, slightly opened ends
            for e, d, k in ((a, da, crush[0]), (b, -db, crush[1])):
                s = (v-e).dot(d)
                if k and s < r*4: q = (1-max(0, s)/(r*4))**1.5; z0 = e.z; v = Vector((v.x, v.y, z0+(v.z-z0)*(1-.55*q))); sd = d.cross(Vector((0, 0, 1))).normalized(); v += sd*((v-e).dot(sd)*.38*q)
            return v
        deform(p, f); q = sweep(c, r*.86, "SteelDark", 12, caps=True); deform(q, lambda v: f(v)); return [p, q]
    L = (([(-.62, 0, .012), (-.2, .01, .012), (.10, .0, .030), (.44, .09, .050)], .0125, -.10, .12, 8), ([(-.38, 0, .012), (0, -.01, .012), (.30, .05, .012)], .0125, .28, -.22, -34), ([(-.30, 0, .010), (.02, .0, .010), (.06, .05, .014), (.06, .26, .030)], .0100, -.40, -.34, 24), ([(-.17, 0, .012), (.17, .01, .012)], .0125, .52, .20, 77), ([(-.12, 0, .010), (.13, .02, .022)], .0100, .02, -.44, 160))
    for pts, r, x, y, a in L: ps += P.drop(rot(pipe_bit(pts, r), z=a), x, y, 5, 8)
    ps += P.drop(rot([hose([(-.30, 0, .014), (-.10, .07, .014), (.10, -.02, .014), (.26, .10, .022)], .0125, "PlasticBlack", .0075, .13, n=10)], z=-15), -.10, .38)
    jb = [box(.110, .110, .003, (0, 0, .0015), g, .0008, 1)]+[box(.110, .003, .055, (0, s*.0535, .0275), g, .0008, 1) for s in (-1, 1)]+[box(.003, .110, .055, (s*.0535, 0, .0275), g, .0008, 1) for s in (-1, 1)]+[tube(.0185, .0125, .012, (s*.055-(0 if s > 0 else .012), 0, .028), 'X', "SteelRaw", .001, 16) for s in (-1, 1)]
    for i in range(5): jb.append(sweep(curve([(R(-.03, .03), R(-.03, .03), .010), (R(-.04, .04), R(-.04, .04), .050), (R(-.02, .10), R(-.10, .10), .085), (.12+R(-.02, .03), R(-.12, .12), .035)], 6), .0022, ("PaintRed", "Rubber", "PaintBlue")[i % 3], 6))
    ps += P.drop(rot(jb, z=33), .20, .10, 10, 25)+P.drop(rot([box(.114, .114, .0025, (0, 0, .00125), g, .0007, 1)], z=-20), .36, .40, 4, 6)
    tk = [(-.10, .12, .2)]
    for i, (x, y) in enumerate(scatter(12, .72, .50, .03, .7, taken=tk)):                                    # saddles, couplings
        if i % 2: q = [wire([(-.030, 0, .0015), (-.0165, 0, .0015), (-.0150, 0, .016), (0, 0, .026), (.0150, 0, .016), (.0165, 0, .0015), (.030, 0, .0015)], .0028, g, .008, 6)]
        else: q = ground(rot([tube(.0160, .0128, .042, mat=g, bv=.001, n=18)], y=90))
        ps += P.drop(rot(q, z=R(0, 360)), x, y, free=14)
    for i, (x, y) in enumerate(scatter(9, .70, .48, .02, .7, taken=tk)): ps += P.drop(rot([sweep(fcurve([(-R(.06, .13), 0, .003), (-.02, R(-.03, .03), .003), (.03, R(-.03, .03), .006), (R(.06, .13), R(-.05, .05), .003)], .0025, 6), .0025, ("Rubber", "PaintRed", "Copper", "PaintBlue")[i % 4], 6)], z=R(0, 360)), x, y)
    return ps, None

CLEANCUT = {}                  # asset name -> f(world position, normals, baked occlusion) -> occlusion written to the mesh
_ao0 = hs._bake_ao
def _bake_ao(ob, dist):
    g = _ao0(ob, dist)
    if ob.name not in CLEANCUT: return g
    n = len(ob.data.vertices); c = np.empty(n*3, np.float32); ob.data.vertices.foreach_get("co", c); q = np.empty(n*3, np.float32); ob.data.vertex_normals.foreach_get("vector", q)
    return CLEANCUT[ob.name](c.reshape(-1, 3), q.reshape(-1, 3), g).astype(np.float32)
hs._bake_ao = _bake_ao
def fracture(pts, h, facets=9, size=.013, rough=.0045, cast=(True, True), keep=(), tilt=.42):
    """Piece of a broken slab: outline pts (convex, metres) x thickness h. Sides split into flat fracture facets with sharp ridges and a sandy grain; cast = (bottom, top) stay as poured.
    keep: outline edges that are still formwork faces."""
    bm = bmesh.new(); m = len(pts); lo = [bm.verts.new((x, y, 0)) for x, y in pts]; hi = [bm.verts.new((x, y, h)) for x, y in pts]
    bm.faces.new(lo[::-1]); bm.faces.new(hi); [bm.faces.new((lo[i], lo[(i+1) % m], hi[(i+1) % m], hi[i])) for i in range(m)]; ctr = Vector((sum(p[0] for p in pts)/m, sum(p[1] for p in pts)/m, h/2)); ex = [i for i in range(m) if i not in keep]
    for k in range(facets):                                                                               # planes that bite into the free edges
        i = ex[k % len(ex)]; p, q = Vector((*pts[i], 0)), Vector((*pts[(i+1) % m], 0)); d = (q-p).normalized(); no = Vector((d.y, -d.x, 0)); no = no if no.dot(p-ctr) > 0 else -no; t = R(.12, .88)
        no = (no+d*R(-.55, .55)+Vector((0, 0, R(-tilt, tilt*1.5)))).normalized(); co = p.lerp(q, t)+Vector((0, 0, h*R(.25, .75)))-no*R(.004, .16)*(q-p).length*.5
        r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], plane_co=co, plane_no=no, clear_outer=True); e = [g for g in r["geom_cut"] if isinstance(g, bmesh.types.BMEdge)]
        if e: bmesh.ops.edgeloop_fill(bm, edges=e)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=.002); bm.normal_update(); K = [Vector((*pts[i], 0)) for i in keep]; N = [(Vector((*pts[(i+1) % m], 0))-Vector((*pts[i], 0))).normalized() for i in keep]
    form = lambda f: (cast[1] and f.normal.z > .995) or (cast[0] and f.normal.z < -.995) or any(abs(Vector((d.y, -d.x, 0)).dot(f.normal)) > .995 for d in N)
    lay = bm.faces.layers.int.new("form"); vn = bm.verts.layers.int.new("fv")
    for f in bm.faces: f[lay] = 1 if form(f) else 0
    for _ in range(9):
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3]); E = [e for e in bm.edges if e.calc_length() > size and any(not f[lay] for f in e.link_faces)]
        if not E: break
        bmesh.ops.subdivide_edges(bm, edges=E, cuts=1)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 3]); bm.normal_update(); o = Vector((R(0, 50), R(0, 50), R(0, 50))); mv = []
    for v in bm.verts:
        on = [f for f in v.link_faces if f[lay]]; fr = [f for f in v.link_faces if not f[lay]]
        if not fr: continue
        n = sum((f.normal for f in fr), Vector()).normalized(); q = v.co+o; d = 1.5*noise.noise(q*34)+.9*(noise.voronoi(q*46)[0][0]-.35)+.55*noise.noise(q*150); w = n*d*rough
        for f in on: w -= f.normal*w.dot(f.normal)                                                        # rims crumble inside the cast face
        mv.append((v, w))
    for v, w in mv: v.co += w
    F = [f for f in bm.faces if f[lay]]
    if F: bmesh.ops.dissolve_limit(bm, angle_limit=.03, verts=list({v for f in F for v in f.verts}), edges=list({e for f in F for e in f.edges if all(g[lay] for g in e.link_faces)})); bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    p = Part(hs._me(bm), "Concrete", 0, raw=True, smooth=24); return p.move(-ctr.x, -ctr.y, 0)
def aggregate(p, n, r=(.006, .013), up=.75):
    """Stones that stand out of the broken faces of p."""
    me = p.me; F = [f for f in me.polygons if f.area < 4e-4 and abs(f.normal.z) < up]; out = []
    for _ in range(n if F else 0):
        f = F[int(R(0, len(F)-.01))]; g = bmesh.new(); q = R(*r); bmesh.ops.create_icosphere(g, subdivisions=1, radius=q); st = Vector((R(.75, 1.2), R(.75, 1.2), R(.6, 1)))
        for v in g.verts: v.co = Vector((v.co.x*st.x, v.co.y*st.y, v.co.z*st.z))*R(.86, 1.08)
        out.append(Part(hs._me(g), "Rock", 0, raw=True, smooth=50).rot(R(0, 360), R(0, 360), R(0, 360)).move(*(f.center-f.normal*q*R(.25, .6)))); out[-1].M = p.M @ out[-1].M
    return out
def blob(r, sx=1.0, n=7, j=.22):
    """Irregular convex outline."""
    a0 = R(0, 6.28); return [(r*sx*(1+R(-j, j))*math.cos(a0+6.2832*(i+R(-.22, .22))/n), r*(1+R(-j, j))*math.sin(a0+6.2832*(i+R(-.22, .22))/n)) for i in range(n)]
@asset("SM_Debris_Chunks", (1.0, -1.6, 1.05), (0, 0, .05), 50, close=((.20, -.78, .40), (0, 0, .05), 50), key=.24)
def debris_chunks():
    """Machine footing that was torn out of the floor: the stump with its grout bed and anchor bolts is still in place, its front has broken away and lies in front of it on a fan of crushed concrete."""
    P = Pile(.022); ps = []; X0, X1, Y0, Y1, H = -.60, -.02, .06, .52, .165
    st = fracture([(X0, Y1), (X0, Y0+.06), (X0+.13, Y0-.02), (X1-.16, Y0+.02), (X1, Y0+.17), (X1, Y1)], H, 13, .0125, .0060, (True, True), (0, 4, 5), .30); st.M = Matrix.Identity(4); lo, hi = bounds(st); st.move((X0+X1)/2-(lo.x+hi.x)/2, (Y0+Y1)/2-(lo.y+hi.y)/2, -.004); ps += [st, *aggregate(st, 34)]; P.drop([st.copy()], 0, 0); st.move(z=0)
    ps.append(poly([(X0+.035, Y1-.035), (X0+.035, Y0+.19), (X0+.16, Y0+.14), (X1-.20, Y0+.20), (X1-.035, Y0+.30), (X1-.035, Y1-.035)], .020, 'Z', (0, 0, H-.005), "PlasticGrey", .006, 2, slice=9))        # grout pad the baseplate stood on
    for x, y, L, bend in ((X0+.09, Y1-.10, .085, 0), (X1-.10, Y1-.10, .115, 14), (X0+.10, Y0+.27, .070, -22)):         # anchor bolts: one still straight, one bent, one stripped of its nut
        k = 9; pr = [(0, -.05), (.0100, -.05)]+[(.0100 if i % 2 else .0086, L*i/(2*k)) for i in range(2*k)]+[(.0078, L), (0, L)]; q = [lathe(pr, mat="Rust", bv=0, n=12, slice=9)]
        if bend >= 0: q += [poly(circle(.0185, n=6), .016, 'Z', (0, 0, .022), "SteelDark", .0016, 1), tube(.021, .0100, .0035, (0, 0, .018), 'Z', "SteelDark", 0, 16)]
        ps += rot(q, y=bend) and move(q, x, y, H+.012)
    for x, z, L, h, v in ((X0+.10, .060, .17, .05, -.03), (X0+.24, .115, .12, .06, .05), (X1-.17, .058, .20, .10, .03), (X1-.07, .112, .15, -.055, -.02)):        # reinforcement torn off in the break
        c = curve([(x, Y0+.20, z), (x, Y0+.05, z), (x+h*.3, Y0+.02-L*.45, z+v*.5), (x+h, Y0+.02-L, max(.012, z+v))], 9); ps.append(sweep(c, .0062, "Rust", 8, radii=[.0062*(1.10 if i % 3 == 0 else .95) for i in range(len(c)-1)]+[.0040]))
    tk = [((X0+X1)/2, Y0+.24, .30), (X0+.10, Y1-.12, .2), (X1-.10, Y1-.12, .2)]
    big = ((.165, 1.35, .105, -.24, -.17, 5, 14), (.140, 1.25, .110, .19, -.06, 8, 18), (.115, 1.2, .085, .02, -.36, 8, 20), (.100, 1.3, .075, .33, .18, 7, 16), (.095, 1.1, .070, -.52, -.24, 9, 22), (.080, 1.2, .060, .44, -.24, 8, 22), (.075, 1.1, .055, .25, -.42, 7, 24))
    for r, sx, h, x, y, nf, tl in big:
        c = fracture(blob(r, sx, 6 if r > .12 else 5), h, nf, .0125, .0048, (r > .1, True), (0,) if r > .12 else ()); ps += P.drop(rot([c, *aggregate(c, int(150*r))], z=R(0, 360)), x, y, 10, tl, .004); tk.append((x, y, r*.85))
    for i, (x, y) in enumerate(scatter(30, .74, .50, .030, .8, 40, tk)):
        r = R(.022, .050); c = fracture(blob(r, R(1, 1.4), 5, .16), r*R(.8, 1.2), 7, .0135, .0032, (False, i % 3 == 0)); ps += P.drop(rot([c, *aggregate(c, 1 if r > .035 else 0)], R(-25, 25), R(-25, 25), R(0, 360)), x, y, 5, 25, .004, free=5)
    # crushed concrete between the pieces: one closed skin, its rim dives under the floor
    U, V = 118, 84; sx, sy = 1.70, 1.21; hf = np.zeros((U+1, V+1)); piles = [(x, y, r*1.55, .55) for r, _, _, x, y, _, _ in big]+[((X0+X1)/2, Y0-.03, .30, .9), (X0+.14, Y0-.02, .20, .7), (X1+.05, Y0+.22, .16, .6)]
    for i in range(U+1):
        for j in range(V+1):
            x, y = -sx/2+sx*i/U, -sy/2+sy*j/V; q = Vector((x, y, 0)); m = max(k*math.exp(-((x-a)**2+(y-b)**2)/(w*w)) for a, b, w, k in piles); a = noise.fractal(q*7+Vector((3, 9, 1)), .8, 2, 4); c1, c2 = noise.voronoi(q*34)[0][:2]; g1, g2 = noise.voronoi(q*78+Vector((5, 2, 0)))[0][:2]
            hf[i, j] = .030*(m+.30*a-.34)+(.0105*min(1, max(0, c2-c1)*2.2)*(.4+.6*max(0, a+.4))+.0045*min(1, (g2-g1)*2.0))*min(1, max(0, m*2.4-.25))-.004
            if min(x+sx/2, sx/2-x, y+sy/2, sy/2-y) < .03: hf[i, j] = -.008
    bm = bmesh.new(); G = {}
    def v(i, j):
        if (i, j) not in G: G[i, j] = bm.verts.new((-sx/2+sx*i/U, -sy/2+sy*j/V, max(-.007, hf[i, j])))
        return G[i, j]
    for i in range(U):
        for j in range(V):
            if max(hf[i, j], hf[i+1, j], hf[i, j+1], hf[i+1, j+1]) > 0: bm.faces.new((v(i, j), v(i+1, j), v(i+1, j+1), v(i, j+1)))
    me = bpy.data.meshes.new("dust"); bm.to_mesh(me); bm.free(); ps.append(Part(me, "Concrete", 0, raw=True, smooth=60))
    # fresh fracture stays clean and pale, weathered cast faces carry the dirt of the hall; only real contact stays dark
    def look(c, n, g):
        k = np.clip(.62+.55*g, 0, 1); top = (n[:, 2] > .97) & (c[:, 2] > .03); return np.where(top, np.minimum(k, .80), k)
    CLEANCUT["SM_Debris_Chunks"] = look
    return ps, None

def knots(L, edge=.030, step=.045, extra=()):
    """Sample positions: tight rows at both rims, regular pitch between, plus extra positions."""
    k = [0, .003, .010, .020, edge, L-edge, L-.020, L-.010, L-.003, L]+list(np.arange(edge+step, L-edge, step))+[e for e in extra]
    k = sorted(set(round(float(x), 4) for x in k)); o = [k[0]]
    for x in k[1:]:
        if x-o[-1] > .0025: o.append(x)
    return o
@asset("SM_Debris_PanelLeaning", (1.35, -1.75, 1.15), (0, -.20, .42), 50, wall=True)
def panel_leaning():
    """Service panel taken off a corridor wall and left standing against it, 26 degrees off the vertical: its foot stands .46 m out on the
    floor, its upper back edge rests on the wall. Origin on the floor under that contact line (y = 0, z = .93); front faces -Y.
    Real sheet metal like the fixed panels (spine.pressed): rolled rim, recessed field, three bevelled bars, quarter-turn fasteners; open at the
    back with hat stiffeners and rests of the lagging. Everything is modelled flat; _pried bends the corner and leans it after bevels and slicing."""
    W, H = 1.04, 1.02; zc = H/2; CH = (.10, .012, .012, .15); g, dk = "PaintGrey", "PaintDark"; N = lambda *c: noise.noise(Vector(c))
    o = lambda d, y: [(x, y, z) for x, z in rect(W-2*d, H-2*d, (0, zc), ch4=[max(.0015, c-.586*d) for c in CH])]
    arc = lambda cx, cy, r, a0, a1, n: [(cx+r*math.cos(math.radians(a0+(a1-a0)*i/n)), cy+r*math.sin(math.radians(a0+(a1-a0)*i/n))) for i in range(n+1)]
    prof = [(.088, -.0185), (.0660, -.0185), (.0635, -.0200), (.0585, -.0305), (.0560, -.0318), (.0085, -.0318), (.0028, -.0260), (.0028, -.0028), (.0170, -.0028), (.0170, 0), (.0016, 0), (0, -.0016)]      # inner skin and return lip
    prof += arc(.0075, -.0265, .0075, 180, 270, 4)+arc(.0545, -.0300, .0040, 270, 335, 3)+arc(.0668, -.0245, .0035, 150, 90, 2)[0:]+[(.088, -.0210)]                                                              # rim, fold, field
    sk = loft([o(d, y) for d, y in prof], g, 0, 1, smooth=20); ps = [calm(sk, .80)]
    for z in (.15, .225, .30): ps.append(calm(poly(rect(.70, .034, (-.02, z), ch=.0125), .010, 'Y', (0, -.029, 0), g, .0045, 2), .74))
    def fast(x, z, gone):                                                                                 # fastener of the fixed panels; where it is gone its hole shows bare metal and the dark behind
        if gone: return [tube(.0170, .0095, .0011, (x, -.0345, z), '-Y', "SteelRaw", .0003, 20), cyl(.0098, .0010, (x, -.0342, z), '-Y', "PlasticBlack", 0, 16)]
        a = [lathe([(0, 0), (.0208, 0), (.0208, .0018), (.0169, .0036), (.0146, .0012), (0, .0012)], mat="SteelRaw", bv=0, n=20)]; A = hs._axis('-Y'); a[0].M = A @ a[0].M
        a.append(poly(circle(.013, n=16), .0032, 'Y', (0, -.0044, 0), "SteelDark", .0005, 1, holes=[rect(.0175, .0039)]).rot(y=R(0, 180))); return move(a, x, -.0338, z)
    for x, z, gone in ((-1, .143, 1), (-1, .51, 0), (-1, .845, 1), (1, .143, 0), (1, .51, 1), (1, .877, 1)): ps += fast(x*(W/2-.0325), z, gone)
    # inner side: two hat stiffeners and a strut between them, spot welds, clip nuts on the return lip
    hat = lambda c, h=.0150, w=.024, f=.016, t=.0018: [(c-w-f, 0), (c-w-f, t), (c-w, t), (c-w+.006, h), (c+w-.006, h), (c+w, t), (c+w+f, t), (c+w+f, 0), (c+w-.0015, 0), (c+w-.0075, h-t), (c-w+.0075, h-t), (c-w+.0015, 0)]
    for z in (.235, .765): ps.append(poly([(-.0187+b, a) for a, b in hat(z)], .85, 'X', (-.425, 0, 0), dk, .0007, 1)); ps += [cyl(.0042, .0006, (x, -.0171, z+q*.032), 'Y', "SteelDark", 0, 10) for x in np.linspace(-.39, .39, 8) for q in (-1, 1)]
    ps.append(poly([(a, -.0187+b) for a, b in hat(-.16)], .43, 'Z', (0, 0, .285), dk, .0007, 1))
    ps += [q for x, z in ((-.5115, .33), (.5115, .70), (-.5115, .62)) for q in (box(.020, .0022, .030, (x*.985, .0008, z), "SteelRaw", .0006, 1), cyl(.0045, .005, (x*.985, .0016, z), 'Y', "SteelRaw", .0005, 6))]
    # lagging: what the glue held, torn along the stiffeners; crinkled facing on part of it
    for i, (x0, x1, z0, z1, m, h) in enumerate(((-.40, -.20, .30, .70, "Paper", .0135), (-.115, .25, .30, .53, "Paper", .0120), (.16, .40, .47, .70, "Paper", .0125), (-.37, .06, .815, .935, "Paper", .0110), (-.31, .10, .085, .175, "Paper", .0115), (-.385, -.215, .47, .68, "Foil", .0155))):
        nu, nv = max(8, int((x1-x0)/.018)), max(6, int((z1-z0)/.018)); w, l = x1-x0, z1-z0
        def f(u, v, i=i, x0=x0, z0=z0, w=w, l=l, h=h, m=m):
            e = min(u*w, (1-u)*w, v*l, (1-v)*l); k = math.exp(-e/.022); x, z = x0+u*w, z0+v*l; q = .030*k*N(x*13+i, z*13, i)+.012*k*N(x*41, z*41, i)
            return Vector((x+q*(1 if u < .5 else -1), -.0187+(h if m == "Foil" else h*(1-.75*k))*(1+.45*N(x*9, z*9, i+3)+.22*N(x*31, z*31, i))-.001*(m != "Foil"), z+q*(1 if v < .5 else -1)))
        ps.append(sheet(f, nu, nv, .0007 if m == "Foil" else .0060, m))
    ps += [box(.0090, .0060, L, (x, .0024, z), "Rubber", .002, 1) for x, z, L in ((-W/2+.0095, .56, .50), (W/2-.0095, .34, .40))]                                                                  # rests of the gasket on the return lip, one end hanging loose
    ps.append(sweep(curve([(-.05, .0028, .0105), (-.20, .0030, .0110), (-.30, .010, .016), (-.36, .022, .060), (-.33, .026, .110)], 6), .0042, "Rubber", 7))
    for p in flat(ps): p.me = p.me.copy(); p.me["post"] = "pried"; p.slice = min(p.slice, .055) if p in (ps[0], *ps[1:4]) else .12
    return ps, [((0, -.238, .468), (1.04, .040, 1.02), (-26, 0, 0))]
def _pried(V):
    """Finished vertices of the flat panel -> bent and leaning. One upper corner was levered out: the sheet rolls round a fold line across it, the flange buckles there."""
    a, b = np.array((.52, .60)), np.array((.15, 1.02)); t = (b-a)/np.linalg.norm(b-a); n = np.array((t[1], -t[0])); th, ln = math.radians(34), .11; rh = ln/th
    X, Y, Z = V[:, 0].copy(), V[:, 1].copy(), V[:, 2].copy(); nz = np.array([noise.noise(Vector((x*2.2, z*2.2, 4))) for x, z in zip(X, Z)]); st = lambda q: np.clip(q, 0, 1)**2*(3-2*np.clip(q, 0, 1))
    s = (X-a[0])*n[0]+(Z-a[1])*n[1]; r = (X-a[0])*t[0]+(Z-a[1])*t[1]; f = np.clip(s/ln, 0, 1)*th; m = s > 0
    s2 = np.where(s > ln, rh*np.sin(th)+(s-ln)*np.cos(th), rh*np.sin(f)); d = np.where(s > ln, rh*(1-np.cos(th))+(s-ln)*np.sin(th), rh*(1-np.cos(f)))
    S = np.where(m, s2+(Y*np.sin(f)), s); D = np.where(m, -d+Y*np.cos(f), Y); X, Z = a[0]+n[0]*S+t[0]*r, a[1]+n[1]*S+t[1]*r; Y = D
    e = np.minimum(np.minimum(V[:, 0]+.52, .52-V[:, 0]), np.minimum(V[:, 2], 1.02-V[:, 2])); bk = np.exp(-((s-ln*.5)/.030)**2)*np.exp(-e/.030); X -= n[0]*bk*.006; Z -= n[1]*bk*.006; Y += bk*.007*np.sin(s*170)      # the flange cannot follow the bend: it folds
    Y += .006*nz*st((V[:, 2]-.04)/.26)*st((.98-V[:, 2])/.28); c, q = math.cos(math.radians(26)), math.sin(math.radians(26)); return np.stack([X, Y*c+Z*q-1.02*q-.0005, -Y*q+Z*c+.0005], 1)
POST["pried"] = _pried

# ================================================================== loose cables
@asset("SM_Cable_Droop25", (1.1, -2.1, -.95), (0, 0, -.22), 72, floor=False)
def cable_droop():
    """Ceiling bundle, 2.5 m between spans. z = 0 is the support plane; cross-section at both ends is identical so spans chain."""
    ps = []; rs = (.017, .013, .013, .010, .010, .008, .008, .006, .006); off = ((0, 0), (-.030, .003), (.030, .002), (-.012, .027), (.013, .028), (-.036, .024), (.036, .023), (.004, -.022), (-.018, -.019)); mats = ["Rubber"]*9; mats[4] = "PlasticGrey"; mats[7] = "PaintRed"; N = 40; zc = -.060
    for i, (r, (oy, oz)) in enumerate(zip(rs, off)):
        sg = (.30, .315, .29, .33, .31, .30, .325, .46, .40)[i]; ph = R(0, 6); P = []
        for k in range(N+1):
            t = k/N; c = 4*t*(1-t); tie = min(abs(t-.27), abs(t-.73))/.23; sp = 1+min(1, tie)*c*.55*(1 if .27 < t < .73 else .4); w = c*.018*math.sin(t*9+ph)*min(1, tie)
            sag = sg if i < 7 else (.31+(sg-.31)*(.5+.5*math.cos(math.pi*(t-.5)/.23)) if .27 < t < .73 else .31); P.append((-1.25+2.5*t, oy*sp+w, zc+oz*sp-sag*c))
        ps.append(sweep(P, r, mats[i], 8 if r < .009 else 10))
    for t in (.27, .73):                                                                                  # cable ties follow the bundle
        c = 4*t*(1-t); m = Vector((-1.25+2.5*t, 0, zc+.004-.305*c)); sl = (1 if t < .5 else -1)*math.degrees(math.atan(.305*4*abs(1-2*t)/2.5)); ps += move(rot([poly(rr(.106, .072, .030, n=5), .008, 'X', (-.004, 0, 0), "PlasticBlack", .001, 1, holes=[rr(.102, .068, .028, n=5)]), box(.011, .012, .009, (0, -.030, .038), "PlasticBlack", .002)], y=sl), *m)
    for s in (-1, 1):
        x = s*1.195; ps += [box(.046, .150, .006, (x, 0, -.003), "SteelGalv", .0012), poly([(-.062, -.006), (-.056, -.006), (-.056, -.088), (.056, -.088), (.056, -.006), (.062, -.006), (.062, -.094), (-.062, -.094)][::-1], .040, 'X', (x-.020, 0, 0), "SteelGalv", .0012, 1), box(.036, .112, .010, (x, 0, -.088), "Rubber", .002)]+bolts([(x, y, -.006) for y in (-.068, .068)], '-Z', .0055)
    return ps, None

def lay_cables(paths, step=.02):
    """Lay cables on the floor one after another; later ones climb over earlier ones. paths = [(points, r, mat)]."""
    done, ps = [], []
    for pts, r, mat in paths:
        C = curve([(x, y, 0) for x, y in pts], 14); L = [0]
        for a, b in zip(C, C[1:]): L.append(L[-1]+(b-a).length)
        n = max(8, int(L[-1]/step)); s = np.linspace(0, L[-1], n); X = np.interp(s, L, [p.x for p in C]); Y = np.interp(s, L, [p.y for p in C]); Z = np.full(n, r)
        for qx, qy, qz, qr in done:
            d2 = (X[:, None]-qx[None])**2+(Y[:, None]-qy[None])**2; rr2 = (r+qr)**2; Z = np.maximum(Z, np.where(d2 < rr2, qz[None]+np.sqrt(np.maximum(rr2-d2, 0)), 0).max(1))
        W = int(.15/step); M = Z.copy()                                                                    # cables are stiff: spread each hump along the run
        for k in range(1, W+1): e = .5+.5*math.cos(math.pi*k/(W+1)); M[k:] = np.maximum(M[k:], r+(Z[:-k]-r)*e); M[:-k] = np.maximum(M[:-k], r+(Z[k:]-r)*e)
        for _ in range(4): M[1:-1] = np.maximum(M[1:-1], (M[:-2]+2*M[1:-1]+M[2:])/4)
        done.append((X, Y, M, r)); ps.append(sweep([Vector(p) for p in zip(X, Y, M)], r, mat, 10 if r > .009 else 8))
    return ps, done
@asset("SM_Cable_Floor", (1.1, -2.1, 1.35), (0, 0, 0), 70, close=((.30, -.75, .42), (.10, 0, .02), 50))
def cable_floor():
    """3 m floor run along X, -1.5 .. +1.5. Both ends leave as a tidy bundle and are clipped by floor saddles."""
    A = [(.013, "Rubber", 0), (.013, "Rubber", .028), (.010, "Rubber", -.026), (.0085, "PaintAccent", .053), (.0065, "Rubber", -.046)]; paths = []
    mid = ([(-.95, .02), (-.45, .16), (.05, .10), (.45, -.12), (.95, -.02)], [(-.95, .05), (-.55, .02), (-.10, -.14), (.40, -.05), (.95, .03)], [(-1.0, -.04), (-.60, -.18), (-.05, -.03), (.40, .17), (.95, .0)], [(-.95, .09), (-.50, .27), (.05, .31), (.55, .16), (1.0, .08)], [(-1.0, -.08), (-.65, -.30), (-.20, -.34), (.02, -.18), (-.12, -.06), (-.28, -.16), (-.10, -.36), (.45, -.27), (1.0, -.075)])
    for (r, m, y), q in zip(A, mid): paths.append(([(-1.5, y), (-1.28, y)]+q+[(1.28, y), (1.5, y)], r, m))
    ps, d = lay_cables(paths)
    for s in (-1, 1):
        x = s*1.36; ps += [poly([(-.105, 0), (-.066, 0), (-.060, .0265), (.066, .0265), (.074, 0), (.112, 0), (.112, .003), (.077, .003), (.069, .0300), (-.063, .0300), (-.069, .003), (-.105, .003)], .036, 'X', (x-.018, 0, 0), "SteelGalv", .0008, 1)]+[bolt((x, y, .003), 'Z', .0060) for y in (-.086, .094)]
    x, y, z, r = d[2]; i = len(x)//2-6                                                                       # taped repair on one cable
    ps.append(sweep([Vector((x[k], y[k], z[k])) for k in range(i, i+7)], r*1.22, "PlasticGrey", 10)); return ps, None
@asset("SM_Cable_Torn", (.55, -1.2, -.45), (0, 0, -.58), 68, floor=False, close=((.16, -.42, -.92), (.0, 0, -1.02), 42))
def cable_torn():
    """Severed riser bundle hanging from a wrenched saddle. z = 0 is the ceiling plane; longest strand ends 1.2 m below."""
    ps = [box(.050, .190, .006, (0, 0, -.003), "SteelGalv", .0012), poly([(-.078, -.006), (-.072, -.006), (-.072, -.078), (.040, -.088), (.040, -.094), (-.078, -.084)][::-1], .040, 'X', (-.020, 0, 0), "SteelGalv", .0010, 1), bolt((0, -.086, -.006), '-Z', .0060), sheet(lambda u, v: (-.020+.040*u, .040+.030*v*v, -.091-.055*v-.004*math.sin(u*3)), 4, 8, .0040, "SteelGalv"), box(.034, .100, .010, (0, -.018, -.078), "Rubber", .002)]
    cs = ((.014, -.050, 1.02, "Rubber"), (.014, -.018, .86, "Rubber"), (.011, .010, 1.12, "Rubber"), (.0095, -.034, .66, "PlasticGrey"), (.0085, -.002, .94, "PaintRed"), (.0075, -.060, .78, "Rubber"), (.006, .020, .52, "Rubber")); cu = "Copper"
    for i, (r, y, L, m) in enumerate(cs):
        a = R(0, 6.28); b = R(.03, .10); x0 = (-.012, .013, 0, .010, -.013, .012, -.006)[i]
        P = curve([(x0, y, -.004), (x0, y, -.085), (x0+b*.35*math.cos(a), y+b*.3*math.sin(a), -.085-(L-.085)*.35), (x0+b*math.cos(a), y+b*math.sin(a), -.085-(L-.085)*.72), (x0+b*1.5*math.cos(a+.5), y+b*1.4*math.sin(a+.5), -L)], 9); ps.append(sweep(P, r, m, 10))
        d = (P[-1]-P[-2]).normalized(); sd = d.cross(Vector((0, 1, 0))).normalized(); s2 = d.cross(sd); e = P[-1]; nc = 3 if r > .008 else 1
        ps.append(sweep([e-d*.006, e+d*.010, e+d*.014], r*1.08, m, 10, radii=[r, r*1.10, r*.80]))              # stretched sheath lip
        for k in range(nc):                                                                               # cores: coloured insulation, then frayed strands
            q = 2*math.pi*k/nc+i; c = (sd*math.cos(q)+s2*math.sin(q)); rc = r*(.42 if nc > 1 else .62); o = e+c*r*(.48 if nc > 1 else 0); l = R(.02, .06); g = o+d*l+c*l*R(.15, .5); ps.append(sweep(curve([o-d*.004, o+d*l*.5+c*l*.08, g], 5), rc, ("PaintBlue", "PaintAccent", "PlasticBlack")[k] if nc > 1 else "PlasticGrey", 8)); dd = (g-o).normalized()
            for j in range(9):
                w = 2*math.pi*j/9; n1 = dd.cross(sd).normalized(); n2 = dd.cross(n1); v = (n1*math.cos(w)+n2*math.sin(w)); f = R(.018, .045); h = R(.1, .55); ps.append(sweep(curve([g+v*rc*.55-dd*.003, g+v*rc*.75+dd*f*.5, g+v*(rc+f*h)+dd*f*(1-h*.4)], 4), .00075, cu, 4))
    ps += [poly(rr(.090, .056, .022, n=5), .007, 'Z', (0, -.020, -.150), "PlasticBlack", .001, 1, holes=[rr(.086, .052, .020, n=5)])] if False else []
    return ps, None

# ================================================================== assembled views
def _put(n, x, y, z=0, r=0):
    o = REG[n].copy(); o.location = (x, y, z); o.rotation_euler.z = math.radians(r); bpy.context.scene.collection.objects.link(o); return o
def _slab(sx, sy, sz, x, y, z, m):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z)); o = bpy.context.object; o.scale = (sx, sy, sz); o.data.materials.append(material(m)); return o
def _need(names):
    for n in names:
        if n not in REG: make(n, False)
    for o in list(REG.values()): o.hide_render = True
def _lay(rows): return [_put("SM_"+n, *a) for n, *a in rows]
def view_workshop():
    """Everything that lives in a maintenance bay, with 1.75 m scale figures."""
    W = 1.5; rows = [("Prop_Shelf", -4.35, W-.24), ("Prop_Workbench", -2.55, W-.40), ("Prop_ToolCart", -1.00, W-.55, 0, -12), ("Prop_FuseBoxOpen", -.95, W, 1.75), ("Prop_Ladder", 4.35, W), ("Prop_FireCabinet", 1.55, W, 1.30), ("Prop_Extinguisher", .85, W, 1.05), ("Prop_FuseBox", 3.45, W, 1.60),
        ("Prop_Intercom", .30, W, 1.50), ("Prop_GasBottle", .10, W-.30), ("Prop_Drum", 2.40, W-.42), ("Prop_Drum", 3.05, W-.50, 0, 130), ("Prop_DrumTipped", 2.75, -.25, 0, 14), ("Prop_Crate", 1.30, W-.55, 0, 7), ("Prop_CrateSmall", 1.42, W-.52, .5, -14), ("Prop_PalletJack", .85, -.75, 0, 58), ("Prop_CableReel", .22, .30, 0, 25),
        ("Prop_HoseRun", -.6, -1.75, 0, 8), ("Prop_HoseCoil", -3.55, -.35), ("Prop_Barrier", 3.6, -1.6, 0, -28), ("Prop_Bucket", -1.75, .25, 0, 40), ("Prop_Toolbox", -2.7, -.35, 0, 18), ("Prop_Jerrycan", -3.75, .55, 0, 35), ("Prop_GrinderSet", -1.75, -.65), ("Prop_Wrench", -.72, -.95, 0, 24), ("Light_Work", -3.95, -1.35, 0, 40),
        ("Light_Tube", -2.5, .2, 3.40), ("Light_TubeBroken", 1.6, .2, 3.40), ("Light_Caged", 2.65, W, 2.25), ("Light_Foot", 3.75, W, .28), ("Light_Beacon", 1.42, W-.13, 1.722), ("Light_Pendant", -.35, -.6, 3.40), ("Prop_Camera", -.15, W, 2.75), ("Cable_Droop25", -.25, W-.45, 3.40), ("Cable_Droop25", 2.25, W-.45, 3.40), ("Cable_Torn", 3.62, W-.45, 3.40),
        ("Debris_PanelLeaning", 5.20, W)]
    _need(["SM_"+r[0] for r in rows]); O = [_slab(12, .2, 3.4, 0, W+.1, 1.7, "PaintGrey"), _slab(12, 7, .1, 0, -1.8, 3.45, "PaintDark"), _slab(12, 7, .1, 0, -1.8, -.05, "Epoxy")]+_lay(rows)+figure(-.38, 1.12)+figure(3.92, .95)
    L = [((-2.5, .1, 3.1), 90, (.85, .93, 1), 1.0), ((1.6, -.8, 3.2), 110, (1, .93, .84), 1.2), ((-.5, -4.8, 2.8), 300, (1, .96, .9), 2.0), ((4.8, -1.2, 2.6), 60, (.7, .82, 1), 1.0)]
    shot("props_assembled", (.10, -5.1, 1.75), (0, 1.2, 1.35), O, 84, (1600, 900), 72, lights=L, ambient=.14, floor=False)
def view_debris():
    """All floor debris, droops and floor cable around one figure."""
    rows = [("Debris_Insulation", -1.75, .55, 0, 10), ("Debris_Plates", .0, .75, 0, -12), ("Debris_Chunks", 1.85, .55, 0, 20), ("Debris_Conduit", -1.55, -.70), ("Debris_Bolts", .05, -.55), ("Debris_Glass", 1.60, -.75), ("Cable_Floor", -.1, -1.32, 0, 3), ("Debris_PanelLeaning", -2.6, 1.8), ("Cable_Droop25", -1.25, 1.5, 2.6), ("Cable_Droop25", 1.25, 1.5, 2.6), ("Cable_Torn", 2.72, 1.5, 2.6)]
    _need(["SM_"+r[0] for r in rows]); O = [_slab(8, .2, 2.6, 0, 1.9, 1.3, "PaintGrey"), _slab(8, 6, .1, 0, -1.2, -.05, "Epoxy")]+_lay(rows)+figure(.95, 1.45)
    L = [((-2.2, -.4, 2.5), 90, (.85, .93, 1), .8), ((2.2, -.8, 2.5), 90, (1, .93, .84), .8), ((0, -3.8, 2.2), 90, (1, .96, .9), 1.6)]
    shot("props_assembled_debris", (.0, -3.7, 1.75), (0, .45, .80), O, 76, (1600, 900), 72, lights=L, ambient=.14, floor=False)
VIEWS["debris"] = view_debris
VIEWS["workshop"] = view_workshop

# ===NEXT===
# ------------------------------------------------------------------ driver
def make(name, preview=True, res=(1000, 750)):
    global LOD
    f, v = ASSETS[name]; v = dict(v); LOD = v.pop("lod", 1.0); seed(zlib.crc32(name.encode()) % 99991)
    parts, col = f(); ob = export(name, parts, col=col, ao_dist=v.pop("ao_dist", .12))
    if preview:
        cam, tg, fov = v.pop("cam"), v.pop("target"), v.pop("fov"); ex = []; fl = v.pop("floor", True)
        if v.pop("wall", False):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(0, .06, 1.6)); w = bpy.context.object; w.scale = (3.2, .1, 3.2); w.data.materials.append(material("Concrete")); ex.append(w)
        shot("props_"+name[3:], cam, tg, [ob, *ex], fov, v.pop("res", res), 40, v.pop("key", .42), fl, ambient=v.pop("ambient", .22))
        if CLOSE:
            for k in ("close", "close2"):
                c = v.get(k)
                if c: shot("props_"+name[3:]+"_"+k, c[0], c[1], [ob, *ex], c[2], res, 40, .42, fl, ambient=.22)
        for w in ex: bpy.data.objects.remove(w)
    return ob

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
    CLOSE = "noclose" not in args; pv = "nopreview" not in args; views = [a[5:] for a in args if a.startswith("view=")]; names = [a for a in args if a in ASSETS]
    names += [n for a in args if a.endswith("*") for n in ASSETS if n.startswith(a[:-1])]
    unknown = [a for a in args if a not in ASSETS and a not in ("nopreview", "noclose") and not a.startswith("view=") and not a.endswith("*")]
    if unknown: raise SystemExit(f"unknown assets {unknown}")
    if not args: names = list(ASSETS)
    for n in dict.fromkeys(names): make(n, pv)
    for v in views: VIEWS[v]()
