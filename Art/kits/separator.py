"""Separation column C-01. Every asset shares one origin: column axis, z = 0 = hall floor (level -4).
Local authoring frame for things that sit around the column: outward = -Y, tangential = X; pol()/wrap() take them round.
Shared interfaces: base/drum flange z 4.2, drum/head flange z 9.0, head/drive flange z 14.0 (all butt with a gasket gap),
four downcomers (DCA) and a conduit riser (RSA) run through base, drum and head at fixed angles."""
import sys
import hs
from hs import *
def fillet(pts, r, n=8):
    """Round the corners of a 3D polyline (Vector.slerp returns unit vectors in Blender 5.2, so scale by the radius)."""
    P = [Vector(p) for p in pts]; out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a-b), (c-b); lu, lv = u.length, v.length; u.normalize(); v.normalize(); ang = u.angle(v, math.pi)
        if ang > math.pi-.01: out.append(b); continue
        d = min(r/math.tan(ang/2), lu*.49, lv*.49); rr = d*math.tan(ang/2)
        ctr = b+(u+v).normalized()*(rr/math.sin(ang/2)); s, e = b+u*d-ctr, b+v*d-ctr
        for i in range(n+1): out.append(ctr+s.slerp(e, i/n)*rr)
    out.append(P[-1]); return out
hs.fillet = fillet          # hs.pipe() looks the name up in its own module
_bc = {}
def bolt(at, axis='-Y', r=.009, mat="SteelDark", washer=True):
    """Lighter hex bolt than hs.bolt (this column carries thousands): washer only from M16 up."""
    big = r >= .0165; k = 'b' if big else 's'
    if k not in _bc or _bc[k].name not in bpy.data.meshes:
        bm = bmesh.new(); rv = lambda rad, z, n: [bm.verts.new((rad*math.cos(2*math.pi*i/n), rad*math.sin(2*math.pi*i/n), z)) for i in range(n)]
        def bridge(a, b): [bm.faces.new((a[i], a[(i+1) % len(a)], b[(i+1) % len(b)], b[i])) for i in range(len(a))]
        if big: w = [rv(1.42, 0, 10), rv(1.36, .20, 10)]; bridge(*w); bm.faces.new(w[1])
        h = [rv(1.0, .18 if big else 0, 6), rv(1.0, .76, 6), rv(.84, .9, 6)]; bridge(h[0], h[1]); bridge(h[1], h[2]); bm.faces.new(h[2]); _bc[k] = hs._me(bm, "bolt_"+k)
    p = Part(_bc[k], mat, 0, raw=True, smooth=28); p.M = hs._axis(axis) @ Matrix.Rotation(R(0, 1), 4, 'Z') @ Matrix.Scale(r, 4); return p.move(*at)
hs.bolt = bolt
def flange(r, at=(0, 0, 0), axis='X', mat="SteelRaw", t=.022, n_bolts=8, pair=True, bolt_mat="SteelDark"):
    """Bolted flange pair with raised hub; lighter than hs.flange."""
    t = max(t, r*.17); R0 = r+max(.035, r*.55); br = max(.006, r*.07); n = 32 if r > .15 else 24 if r > .08 else 16; ps = []
    for s in ((-1, 1) if pair else (1,)):
        q = lathe([(r*.97, .0015), (R0, .0015), (R0, t), (r+.10*r, t), (r+.005*r, t+.16*r), (r*.97, .0015)], (0, 0, 0), 'Z', mat, .003, n, 1, 9); ps.append(q if s > 0 else q.rot(x=180))
    if pair: ps.append(lathe([(r*.96, -.002), (R0*.88, -.002), (R0*.88, .002), (r*.96, .002), (r*.96, -.002)], (0, 0, 0), 'Z', "Rubber", 0, 24, 1, 9))
    pc = (r*1.1+R0)/2+.002
    for i in range(n_bolts):
        a = 2*math.pi*(i+.5)/n_bolts; x, y = pc*math.cos(a), pc*math.sin(a); ps.append(bolt((x, y, t), 'Z', br, bolt_mat))
        if pair: ps.append(bolt((x, y, -t), '-Z', br, bolt_mat))
    A = hs._axis(axis)
    for p in ps: p.M = A @ p.M
    return move(ps, *at)
hs.flange = flange
def hose(pts, r, mat="Rubber", pitch=None, depth=.16, n=8):
    """Corrugated conduit, one ridge per 1.3 r."""
    P = curve(pts, 16); L = [0]
    for a, b in zip(P, P[1:]): L.append(L[-1]+(b-a).length)
    m = int(L[-1]/(pitch or r*1.3)*2)|1; s = np.linspace(0, L[-1], m); A = np.array([p[:] for p in P]); Q = np.stack([np.interp(s, L, A[:, k]) for k in range(3)], 1)
    return sweep([Vector(q) for q in Q], r, mat, n, radii=[r*(1 if i % 2 else 1-depth) for i in range(m)])
_lathe0 = hs.lathe
def lathe(profile, at=(0, 0, 0), axis='Z', mat="PaintGrey", bv=.004, n=48, seg=2, slice=9, smooth=None, smin=32):
    """hs.lathe without the bisect grid: painted parts get support loops beside sharp corners instead (same wear mask, far fewer triangles)."""
    P = list(profile); closed = P[0] == P[-1]
    if mat.startswith("Paint") or mat in ("Concrete",):
        o = [P[0]]
        for a, b in zip(P, P[1:]):
            L = math.dist(a, b)
            if L > .075 and max(a[0], b[0]) > 1e-6: e = min(.032, L*.3); o += [(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t) for t in (e/L, 1-e/L)]
            o.append(b)
        P = o
    return _lathe0(P, at, axis, mat, bv, min(n, 14 if max(q[0] for q in P) < .03 else 20 if max(q[0] for q in P) < .10 else 28 if max(q[0] for q in P) < .30 else 36), 1 if max(q[0] for q in P) < .05 else seg, 9)
hs.lathe = lathe
def _room(f, t):
    """Largest inset up to t that leaves face f without a folded border (narrow flanges, short chamfers): a folded border lies in the plane of the face and flickers."""
    n = f.normal; u = (f.loops[0].vert.co-f.loops[-1].vert.co).normalized(); w = n.cross(u); P = [(v.co.dot(u), v.co.dot(w)) for v in f.verts]; m = len(P); E = []
    for i in range(m):
        x, y = P[(i+1) % m][0]-P[i][0], P[(i+1) % m][1]-P[i][1]; l = math.hypot(x, y) or 1e-9; E.append((x/l, y/l))
    def side(a, b, c): return (b[0]-a[0])*(c[1]-a[1])-(b[1]-a[1])*(c[0]-a[0])
    def cross(a, b, c, d): return side(a, b, c)*side(a, b, d) < 0 and side(c, d, a)*side(c, d, b) < 0
    while t > .005:
        k = t*1.25; Q = []                     # 25 % spare, so a strip stays open between the borders
        for i in range(m):
            (ax, ay), (bx, by) = E[i-1], E[i]; q = max(.05, 1+ax*bx+ay*by); Q.append((P[i][0]-k*(ay+by)/q, P[i][1]+k*(ax+bx)/q))
        ok = all((Q[(i+1) % m][0]-Q[i][0])*E[i][0]+(Q[(i+1) % m][1]-Q[i][1])*E[i][1] > 1e-4 for i in range(m))
        if ok and not any(cross(Q[i], Q[(i+1) % m], Q[j], Q[(j+1) % m]) for i in range(m) for j in range(i+2, m) if (j+1) % m != i): return t
        t *= .8
    return 0
def lean(ps):
    """last pass before export: fewer bevel segments, support loops that follow each plate outline (tight wear mask), coarse slicing"""
    done = {}
    for p in flat(ps):
        if p.raw:
            if p.uv is True: p.smooth = 179        # tubes and cables: the end caps must not count as worn edges
            continue
        c = [v.co for v in p.me.vertices]; d = sorted(max(q[k] for q in c)-min(q[k] for q in c) for k in range(3))
        p.seg = 2 if p.seg == 3 and d[2] > .14 else 1        # castings keep two segments; weighted normals carry the round elsewhere
        if d[1] < .035 and not p.mat.startswith("Paint"): p.bv = 0; p.slice = 9; continue
        if p.slice >= 5: continue
        if not p.mat.startswith("Paint") or d[1] < .05: p.slice = 9 if d[2] < .5 else .5; continue
        if len(p.me.polygons) < 34:
            if p.me.name not in done:
                bm = bmesh.new(); bm.from_mesh(p.me); fs = [f for f in bm.faces if f.calc_area() > .006 and 4*f.calc_area()/max(1e-6, f.calc_perimeter()) > .075]
                t = {}; [t.setdefault(round(_room(f, min(.030, .012+p.bv*1.5+.012)), 5), []).append(f) for f in fs]
                for k, q in t.items():
                    if k: bmesh.ops.inset_individual(bm, faces=q, thickness=k, depth=0, use_even_offset=True)
                me = p.me.copy(); bm.to_mesh(me); bm.free(); done[p.me.name] = me
            p.me = done[p.me.name]; p.slice = 9 if d[2] < .6 else .55
        else: p.slice = max(p.slice, .45)
    return ps
def gasket(r0, r1, z0, z1): return _lathe0(rz(r0, r1, z0, z1)+[(r0, z0)], (0, 0, 0), 'Z', "Rubber", 0, 72, 1, 9)
def loops(p, x=(), y=(), z=()):
    """extra edge loops in part-local space so the wear mask stays close to pockets and ends"""
    bm = bmesh.new(); bm.from_mesh(p.me)
    for ax, vs in ((0, x), (1, y), (2, z)):
        for v in vs: no = Vector((ax == 0, ax == 1, ax == 2)); bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], dist=1e-5, plane_co=no*v, plane_no=no)
    p.me = p.me.copy(); bm.to_mesh(p.me); bm.free(); return p
def keepclean(p): p.raw = True; p.smooth = 179; return p      # keep small printed faces free of edge wear
_fp0 = hs._finish_part
VWEAR = {}                     # mesh name -> f(world vertices, wear) for plates with a walked line
VPID = {}                      # mesh name -> per vertex value for the blue channel (deposits: height above the host, 0 at the rim)
def _worn(p, i, pid):
    """Paint wears where hands, boots and hooks reach (pool floor, hall floor, ring walkway); elsewhere, and on slim parts, only the crests chip."""
    m = _fp0(p, i, pid)
    if p.me.name in VPID: m.attributes["pid"].data.foreach_set("value", VPID[p.me.name])
    if p.me.name in VWEAR:         # chequer plate: the caller knows where boots go
        c = np.empty(len(m.vertices)*3, np.float32); m.vertices.foreach_get("co", c); q = np.empty(len(m.vertices), np.float32); m.attributes["wear"].data.foreach_get("value", q)
        m.attributes["wear"].data.foreach_set("value", VWEAR[p.me.name](c.reshape(-1, 3), q).astype(np.float32)); return m
    if p.raw or not len(m.vertices): return m
    n = len(m.vertices); w = np.empty(n, np.float32); m.attributes["wear"].data.foreach_get("value", w); c = np.empty(n*3, np.float32); m.vertices.foreach_get("co", c); z = c[2::3]
    reach = np.maximum.reduce([np.clip(1.4-np.abs(z-f-1.0)/1.2, 0, 1) for f in (-1.0, 0.0, 4.0)]); k = .70+.19*reach-min(.13, max(0, p.bv-.007)*12)
    slim = (w > .85).mean() > .6
    if slim: k = .62+.06*reach        # slim sections: a few chips, no zebra
    if not p.mat.startswith("Paint"): k = (.74 if p.mat == "SteelGalv" and p.bv == 0 else .45) if slim else .72
    m.attributes["wear"].data.foreach_set("value", (w*k).astype(np.float32)); return m
hs._finish_part = _worn
_ao0 = hs._bake_ao
def _ao(ob, dist):
    """Grating bars only have vertices at their ends, inside the frame: lift their baked occlusion so whole panels do not go black."""
    g = _ao0(ob, dist)
    if ob.name.startswith("SM_Sep_Ring"):
        i = [m.name for m in ob.data.materials].index("SteelGalv")
        for f in ob.data.polygons:
            if f.material_index == i:
                for v in f.vertices: g[v] = max(g[v], .72)
        V = np.empty(len(g)*3, np.float32); ob.data.vertices.foreach_get("co", V); V = V.reshape(-1, 3); a = math.radians(SOLID*22.5); o, t = V[:, 0]*math.cos(a)+V[:, 1]*math.sin(a), -V[:, 0]*math.sin(a)+V[:, 1]*math.cos(a)
        on = (o > 2.93) & (o < 4.47) & (np.abs(t) < o*.1989-.034) & (np.abs(V[:, 2]-3.9955) < .0012)      # the plate between the lugs: grime packed into the walked line and along the rim, lugs keep it from the soles
        g[on] = np.minimum(g[on], .90-.70*_walk(o[on], t[on])-.35*np.clip(1-np.minimum.reduce([o[on]-2.93, 4.47-o[on], (o[on]*.1989-.034-np.abs(t[on]))])/.07, 0, 1))
    return g
SOLID = 11                      # ring bay with the solid replacement plate
def _walk(o, t):
    """1 on the line people walk (radius o, tangent t), 0 beside it"""
    return np.exp(-((o-3.74-.05*np.sin(t*3.1+.8))/.25)**2)
hs._bake_ao = _ao
_build0 = hs.build
def build(name, parts, ao=True, ao_dist=.22, wn=True, clean=False):
    """hs.build, then drop triangles buried inside other parts (parts intersect freely, so about a third of the surface can never be seen).
    A face goes only when its vertices are fully occluded and every test ray from four points on it is blocked within 0.6 m."""
    from mathutils.bvhtree import BVHTree
    ob = _build0(name, parts, ao, ao_dist, wn, clean); me = ob.data
    if not ao or "nocull" in sys.argv: return ob
    n = len(me.vertices); c = np.empty(n*4, np.float32); me.color_attributes["Col"].data.foreach_get("color", c); g = c[1::4] < .03
    cn = np.empty(len(me.loops)*3, np.float32); me.corner_normals.foreach_get("vector", cn); me.attributes.new("cn", 'FLOAT_VECTOR', 'CORNER').data.foreach_set("vector", cn)
    bm = bmesh.new(); bm.from_mesh(me); tree = BVHTree.FromBMesh(bm); dead = []
    D = [(.0, .0, 1.0)]+[(math.sin(t)*math.cos(a+t), math.sin(t)*math.sin(a+t), math.cos(t)) for t, k in ((.45, 5), (.95, 7), (1.35, 8)) for a in [2*math.pi*i/k for i in range(k)]]
    for f in bm.faces:
        if not all(g[v.index] for v in f.verts): continue
        nr = f.normal; u = nr.orthogonal().normalized(); w = nr.cross(u); ctr = f.calc_center_median(); vis = False; R3 = [u*a+w*b+nr*h for a, b, h in D]
        for q in [ctr]+[ctr.lerp(v.co, .75) for v in f.verts]:
            o = q+nr*.0004
            if any(tree.ray_cast(o, d, .6)[0] is None for d in R3): vis = True; break
        if not vis: dead.append(f)
    t0 = len(bm.faces); bmesh.ops.delete(bm, geom=dead, context='FACES'); bm.to_mesh(me); bm.free()
    cn = np.empty(len(me.loops)*3, np.float32); me.attributes["cn"].data.foreach_get("vector", cn); me.attributes.remove(me.attributes["cn"]); me.normals_split_custom_set(cn.reshape(-1, 3).tolist())
    me.color_attributes.active_color = me.color_attributes["Col"]; print(f"  culled {t0-len(me.polygons)} of {t0} faces"); return ob
hs.build = build
STATS = {}
if "stats" in sys.argv:     # triangle count by part type, to spend the budget where it shows
    _fp = hs._finish_part
    def _count(p, i, pid):
        m = _fp(p, i, pid); m.calc_loop_triangles(); d = [max(c)-min(c) for c in zip(*[v.co[:] for v in m.vertices])]
        k = (p.mat, len(p.me.vertices), p.seg, "raw" if p.raw else "", tuple(round(x, 1) for x in sorted(d))); a = STATS.setdefault(k, [0, 0]); a[0] += 1; a[1] += len(m.loop_triangles); return m
    hs._finish_part = _count
reset(41)
D2R = math.pi/180
COL_A = [22.5+45*k for k in range(8)]            # ochre columns
DCA = [29.5+90*k for k in range(4)]; DCR, DCr = 2.755, .118   # downcomers: angles, radial position, pipe radius
RSA, RSR = 150.5, 2.70                          # conduit riser

# ------------------------------------------------------------------ kit helpers
def pol(parts, ang, r=0, z=0):
    """take parts authored facing -Y to radius r, height z, direction ang (deg from +X)"""
    return rot(move(parts, 0, -r, z), z=ang+90)
def around(parts, angs, r=0, z=0):
    o = []
    for a in angs: o += pol(dup(parts), a, r, z)
    return o
def turn(prof, mat="PaintGrey", bv=.006, n=72, seg=1, step=.55, sup=.035, at=(0, 0, 0), axis='Z', closed=True):
    """Large lathe with support loops beside each corner, so wear stays on the rims and AO has vertices."""
    P = list(prof)
    if closed and P[0] != P[-1]: P.append(P[0])
    o = [P[0]]
    for a, b in zip(P, P[1:]):
        L = math.dist(a, b)
        if L < 1e-6: continue
        if sup <= 0: o.append(b); continue
        if a[0] < 1e-6 and b[0] < 1e-6: o.append(b); continue
        e = min(sup, L*.3); ts = [e/L, 1-e/L] if L > .02 and sup > 0 else []
        k = int((L-2*e)/step); ts += [e/L+(1-2*e/L)*(i+1)/(k+1) for i in range(k)]
        o += [(a[0]+(b[0]-a[0])*t, a[1]+(b[1]-a[1])*t) for t in sorted(ts)]+[b]
    return _lathe0(o, at, axis, mat, bv, n, seg, 9)
def rz(r0, r1, z0, z1, ch=0.0):
    """rectangular ring section, outer corners chamfered"""
    return [(r0, z0), (r1-ch, z0), (r1, z0+ch), (r1, z1-ch), (r1-ch, z1), (r0, z1)] if ch else [(r0, z0), (r1, z0), (r1, z1), (r0, z1)]
def bcirc(n, r, z, axis='Z', br=.014, start=0, mat="SteelDark", skip=()):
    o = []
    for i in range(n):
        a = start+360*i/n
        if any(abs((a-s+180) % 360-180) < w for s, w in skip): continue
        o.append(bolt((r*math.cos(a*D2R), r*math.sin(a*D2R), z), axis, br, mat))
    return o
def stud(at, br=.03, h=.10, axis='Z', mat="SteelDark"):
    """Anchor stud: washer, nut, lock nut, threaded end."""
    ps = [bolt((0, 0, 0), 'Z', max(br, .0166), mat), bolt((0, 0, br*.78), 'Z', br*.92, mat), lathe([(0, 0), (br*.58, 0), (br*.58, h-.006), (br*.46, h), (0, h)], mat="SteelRaw", bv=0, n=12, slice=9)]
    A = _axis_(axis)
    for p in ps: p.M = A @ p.M
    return move(ps, *at)
def _axis_(axis):
    return {'Z': Matrix.Identity(4), '-Z': Matrix.Rotation(math.pi, 4, 'X'), '-Y': Matrix.Rotation(math.pi/2, 4, 'X'), 'X': Matrix.Rotation(math.pi/2, 4, 'Y'), '-X': Matrix.Rotation(-math.pi/2, 4, 'Y'), 'Y': Matrix.Rotation(-math.pi/2, 4, 'X')}[axis]
def wrap(parts, R0, Rf=None, step=3.75):
    """Wrap flat -Y facing parts round a cylinder (or cone Rf(z)); small raw parts are placed rigidly. Result faces -Y."""
    Rf = Rf or (lambda z: R0); out = []; w = R0*step*D2R
    for p in flat(parts):
        me = p.me.copy(); me.transform(p.M)
        if p.M.determinant() < 0: me.flip_normals()
        xs = [v.co.x for v in me.vertices]; zs = [v.co.z for v in me.vertices]; lo, hi = min(xs), max(xs)
        if hi-lo < w*1.3:
            c = (lo+hi)/2; zc = (min(zs)+max(zs))/2; q = Part(me, p.mat, p.bv, p.seg, p.raw, p.uv, p.slice, p.smooth)
            t = math.atan(Rf(zc+.01)-Rf(zc-.01))/.02 if False else math.atan((Rf(zc+.01)-Rf(zc-.01))/.02)
            q.M = Matrix.Rotation(c/R0, 4, 'Z') @ Matrix.Translation((0, -Rf(zc), zc)) @ Matrix.Rotation(t, 4, 'X') @ Matrix.Translation((-c, 0, -zc)); out.append(q); continue
        bm = bmesh.new(); bm.from_mesh(me)
        if not p.raw: bm.normal_update(); bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.normal.y > .95], context='FACES')
        k0, k1 = math.ceil(lo/w+1e-4), math.floor(hi/w-1e-4)
        for k in range(k0, k1+1): bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], dist=1e-5, plane_co=(k*w, 0, 0), plane_no=(1, 0, 0))
        for v in bm.verts:
            f = v.co.x/R0; r = Rf(v.co.z)-v.co.y; v.co = Vector((r*math.sin(f), -r*math.cos(f), v.co.z))
        bm.to_mesh(me); bm.free(); out.append(Part(me, p.mat, p.bv, p.seg, p.raw, p.uv, max(p.slice, .45) if p.slice < 5 else p.slice, p.smooth))
    return out
def _sheet(F, nu, nv, su, sv, mat, both=False):
    """raw surface from F(i, j) -> point, outward winding given by u x v"""
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); V = [[bm.verts.new(F(i, j)) for j in range(nv+1)] for i in range(nu+1)]
    for i in range(nu):
        for j in range(nv):
            f = bm.faces.new((V[i][j], V[i+1][j], V[i+1][j+1], V[i][j+1]))
            for l, (a, b) in zip(f.loops, ((i, j), (i+1, j), (i+1, j+1), (i, j+1))): l[uvl].uv = (a*su, b*sv)
    me = bpy.data.meshes.new("s"); bm.to_mesh(me); bm.free(); return Part(me, mat, 0, raw=True, uv=True, smooth=60)
def quilt(R0, a0, a1, z0, z1, cu, cv, puff=.030, sub=7, mat="Foil", base=.014):
    """Quilted insulation jacket on a vertical cylinder: slack pillows between stitch lines, creased cloth, edges tied down to the shell."""
    from mathutils import noise
    nu, nv = cu*sub, cv*sub; amp = [[R(.55, 1.2) for _ in range(cv)] for _ in range(cu)]; o = Vector((R(0, 50), R(0, 50), 0)); W = R0*(a1-a0)*D2R; H = z1-z0
    def F(i, j):
        u, v = i/sub, j/sub; ci, cj = min(cu-1, int(u)), min(cv-1, int(v)); fu, fv = u-ci, v-cj
        s = min(1, 3.2*min(fu, 1-fu))**.45*min(1, 3.2*min(fv, 1-fv))**.45; edge = i in (0, nu) or j in (0, nv)
        x, z = W*i/nu, H*j/nv; q = noise.fractal(Vector((x*9, z*5, 0))+o, .8, 2, 3)*.011+abs(noise.noise(Vector((x*4+z*13, z*4-x*7, 3))+o))*.012
        r = R0-.004 if edge else R0+base+puff*amp[ci][cj]*s*(.75+.25*math.sin(math.pi*fv))+q*(.25+s)
        a = (a0+(a1-a0)*i/nu+(0 if i in (0, nu) else noise.noise(Vector((z*6, u*2, 9))+o)*.25))*D2R; return (r*math.cos(a), r*math.sin(a), z0+H*j/nv+(0 if j in (0, nv) else noise.noise(Vector((x*5, v*2, 5))+o)*.010))
    return _sheet(F, nu, nv, W/nu, H/nv, mat)
def scab(S, H, nu, nv, mat="Growth", su=.02, sv=.02, bury=.012):
    """Deposit or rust scale that grows out of a host surface. S(u, v) -> (point, outward normal), H(u, v) -> height in metres; where H is negative the sheet lies
    inside the host, so its outline is the line where it breaks through (no cut edge, no layer lying parallel to the host)."""
    P = [[S(i/nu, j/nv) for j in range(nv+1)] for i in range(nu+1)]; h = np.array([[max(-bury, H(i/nu, j/nv)) for j in range(nv+1)] for i in range(nu+1)]); q = np.pad(h, 1, mode="edge"); hi = h-(q[:-2, 1:-1]+q[2:, 1:-1]+q[1:-1, :-2]+q[1:-1, 2:])/4
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); V = {}; B, W = [], []
    def vert(i, j):
        if (i, j) not in V: V[i, j] = bm.verts.new(Vector(P[i][j][0])+Vector(P[i][j][1]).normalized()*h[i, j]); B.append(min(1, max(0, h[i, j]/.022))); W.append(min(1, max(0, .30+hi[i, j]*70)))
        return V[i, j]
    for i in range(nu):
        for j in range(nv):
            c = ((i, j), (i+1, j), (i+1, j+1), (i, j+1))
            if max(h[a] for a in c) < -.0035: continue      # facets of a round host lie up to 2 mm inside the true circle
            n = (Vector(P[i+1][j][0])-Vector(P[i][j][0])).cross(Vector(P[i][j+1][0])-Vector(P[i][j][0])); c = c if n.dot(Vector(P[i][j][1])) > 0 else c[::-1]; f = bm.faces.new([vert(*a) for a in c])
            for l, a in zip(f.loops, c): l[uvl].uv = (a[0]*su, a[1]*sv)
    me = bpy.data.meshes.new("scab"); bm.to_mesh(me); bm.free(); VPID[me.name] = np.array(B, np.float32); VWEAR[me.name] = lambda c, q, W=np.array(W, np.float32): W; return Part(me, mat, 0, raw=True, uv=True, smooth=75)
def nz3(x, y, z=0, o=0): from mathutils import noise; return noise.fractal(Vector((x, y, z+o*7.3)), .9, 2.1, 4)*.9       # about -1 .. 1
def spike(at, L, r, d=(0, 0, -1), mat="Growth", n=7):
    """Hanging salt tube, knotted, slightly crooked."""
    a = Vector(at); d = Vector(d); k = 6; o = R(0, 90); P = [a-d*r*.8]+[a+d*L*t+Vector((nz3(t*2, o), nz3(o, t*2), 0))*r*.7*t for t in np.linspace(0, 1, k)]; p = sweep(P, r, mat, n, radii=[r*1.25]+[max(.0022, r*(1.12-t)**.8*(1+.35*nz3(t*5, o, 3))) for t in np.linspace(0, 1, k)])
    VPID[p.me.name] = np.full(len(p.me.vertices), .75, np.float32); return p
def gauge(r=.07, at=(0, 0, 0), ang=-40, face="PaintWhite", back=.05):
    """Dial gauge facing -Y, back at y = 0."""
    ps = [lathe([(0, 0), (r*.92, 0), (r, .008), (r, back-.012), (r*.985, back), (r*.86, back), (r*.86, back-.012), (0, back-.012)], (0, 0, 0), '-Y', "SteelDark", .002, 28, 2, 9),
          keepclean(cyl(r*.86, .002, (0, -back+.0125, 0), '-Y', face, 0, 24, slice=9))]
    for i in range(11):
        a = (225-27*i)*D2R; ps.append(box(r*.03, .0015, r*(.17 if i % 5 == 0 else .10), (0, 0, r*.72), "PlasticBlack", 0, slice=9).rot(y=90-a/D2R).move(0, -back+.0098, 0))
    nd = [poly([(-r*.035, -r*.2), (r*.035, -r*.2), (r*.012, r*.68), (-r*.012, r*.68)], .002, 'Y', (0, 0, 0), "PaintRed", 0, slice=9), cyl(r*.09, .006, (0, .002, 0), '-Y', "SteelRaw", 0, 12, slice=9)]
    ps += move(rot(nd, y=ang), 0, -back+.0075, 0)
    return move(ps, *at)
def jbox(w, h, d, at=(0, 0, 0), mat="PaintGrey", glands=2, gdir='-Z', lamp=None):
    """Cast junction box facing -Y, back at y = 0: body, gasketed lid, screws, cable glands."""
    ps = [poly(rect(w, h, ch=min(w, h)*.08), d*.72, 'Y', (0, -d*.72, 0), mat, .006, 3), poly(rect(w*.97, h*.97, ch=min(w, h)*.08), .004, 'Y', (0, -d*.72-.004, 0), "Rubber", 0),
          poly(rect(w, h, ch=min(w, h)*.08), d*.26, 'Y', (0, -d, 0), mat, .007, 3)]
    ps += bolts([(sx*(w/2-.022), -d, sz*(h/2-.022)) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .006)
    for i in range(glands):
        x = (i-(glands-1)/2)*min(.055, w/(glands+.5)); s = -1 if gdir == '-Z' else 1
        ps += [cyl(.018, .022, (x, -d*.38, s*h/2), gdir, "Brass", .002, 6, slice=9), cyl(.013, .018, (x, -d*.38, s*(h/2+.022)), gdir, "PlasticBlack", .002, 12, slice=9)]
    if lamp: ps += [cyl(.014, .008, (w*.25, -d, h*.2), '-Y', "SteelDark", .001, 16, slice=9), cyl(.010, .012, (w*.25, -d, h*.2), '-Y', lamp, .002, 14, slice=9)]
    return move(ps, *at)
def ptag(name, w, at=(0, 0, 0)):
    """Sign on two stand-off bolts."""
    return move(sign(name, w), *at)
def plug(r, at, d=.02, axis='-Y', mat="SteelDark"): return cyl(r, d, at, axis, mat, .003, 20, slice=9)
def arc(r, a0, a1, z, step=4): n = max(2, int(abs(a1-a0)/step)); return [(r*math.cos((a0+(a1-a0)*i/n)*D2R), r*math.sin((a0+(a1-a0)*i/n)*D2R), z) for i in range(n+1)]
def rp(r, a, z): return (r*math.cos(a*D2R), r*math.sin(a*D2R), z)
def cylcol(r, z0, z1, n=8):
    """16-gon column collision from n crossed boxes"""
    return [((0, 0, (z0+z1)/2), (2*r, 2*r*math.tan(math.pi/16), z1-z0), (0, 0, 22.5*k)) for k in range(n)]
def pcol(r, a, z, size): return ((r*math.cos(a*D2R), r*math.sin(a*D2R), z), size, (0, 0, a+90))
def figure(x, y, z):
    """1.75 m scale figure for previews only"""
    ps = [lathe([(0, 0), (.16, 0), (.20, .9), (.24, 1.35), (.10, 1.5), (0, 1.5)], (x, y, z), 'Z', "PaintWhite", .02, 20), lathe([(0, 0), (.08, .02), (.11, .12), (.08, .23), (0, .25)], (x, y, z+1.5), 'Z', "PaintWhite", 0, 20)]
    return build("fig", ps, ao=False)

# ------------------------------------------------------------------ BASE
def Rs(z): return 2.42-(z-.10)*.148        # conical skirt surface

def gate_valve(z=1.25, y0=2.80, y1=3.40, wheel=True, r=.203):
    """DN400 gate valve in the local frame, bore along -Y between y0 and y1."""
    yc = (y0+y1)/2; L = y1-y0
    ps = [lathe([(0, 0), (r+.012, 0), (r+.012, .07), (r+.055, .17), (r+.055, L-.17), (r+.012, L-.07), (r+.012, L), (0, L)], (0, -y0, z), '-Y', "PaintGrey", .012, 40, 3, 9)]
    # gate chamber: flat oval casting standing across the bore, with ribs
    ps.append(poly(rect(.62, .27, ch=.095), .84, 'Z', (0, -yc, z-.31), "PaintGrey", .018, 3, slice=.16))
    ps.append(poly(rect(.50, .20, ch=.07), .06, 'Z', (0, -yc, z-.355), "PaintGrey", .012, 3))
    for zz in (-.10, .10, .30): ps.append(poly(rect(.665, .315, ch=.11), .028, 'Z', (0, -yc, z+zz-.014), "PaintGrey", .008, 2))
    ps.append(cyl(.03, .05, (0, -yc, z-.385), 'Z', "SteelDark", .003, 6, slice=9))
    # bonnet joint
    zb = z+.53
    ps += [poly(rect(.72, .38, ch=.12), .034, 'Z', (0, -yc, zb), "PaintGrey", .006, 2), poly(rect(.70, .36, ch=.115), .004, 'Z', (0, -yc, zb+.034), "Rubber", 0), poly(rect(.72, .38, ch=.12), .034, 'Z', (0, -yc, zb+.038), "PaintGrey", .006, 2)]
    for x, y in [(sx*a, sy*b) for sx in (-1, 1) for sy in (-1, 1) for a, b in ((.32, .06), (.245, .152), (.09, .152))]:
        ps += [bolt((x, -yc+y, zb+.072), 'Z', .016), bolt((x, -yc+y, zb), '-Z', .016)]
    ps.append(poly([(-.24, 0), (.24, 0), (.13, .20), (.095, .24), (-.095, .24), (-.13, .20)], .22, 'Y', (0, -yc-.11, zb+.072), "PaintGrey", .014, 3))
    ps.append(poly([(-.10, 0), (.10, 0), (.075, .22), (-.075, .22)], .30, 'X', (-.15, -yc, zb+.072), "PaintGrey", .010, 2))
    zt = zb+.31
    ps += [cyl(.085, .03, (0, -yc, zt), 'Z', "SteelRaw", .004, 24, slice=9)]+move(bcirc(4, .062, 0, br=.010, start=45), 0, -yc, zt+.03)
    for s in (-1, 1):       # yoke arms and bridge
        ps.append(poly([(s*.075, 0), (s*.13, 0), (s*.13, .26), (s*.06, .34), (s*.03, .34), (s*.03, .30), (s*.075, .24)][::s], .06, 'Y', (0, -yc-.03, zt+.02), "PaintGrey", .008, 3))
    ps += [cyl(.055, .06, (0, -yc, zt+.32), 'Z', "Brass", .005, 20, slice=9), cyl(.021, .62 if wheel else .34, (0, -yc, zt), 'Z', "SteelRaw", .002, 14, slice=9)]
    for i in range(9): ps.append(cyl(.0235, .006, (0, -yc, zt+.40+i*.021), 'Z', "SteelRaw", .001, 14, slice=9)) if wheel else None
    if wheel: ps += handwheel(.27, (0, -yc, zt+.375), 'Z', "PaintRed", 6)
    else:                   # electric actuator with hand override
        q = [poly(rect(.30, .26, ch=.05), .26, 'Z', (0, 0, 0), "PaintAccent", .012, 3), cyl(.12, .05, (0, 0, .26), 'Z', "PaintAccent", .008, 28), cyl(.035, .05, (0, 0, .31), 'Z', "Glass", .004, 16, slice=9),
             lathe([(0, 0), (.095, 0), (.095, .24), (.08, .26), (0, .26)], (.15, 0, .13), 'X', "PaintAccent", .008, 28)]
        q += [box(.20, .006, .03, (.29, .096*math.cos(a), .13+.096*math.sin(a)), "PaintAccent", .002, 1, rot=(math.degrees(a)+90, 0, 0)) for a in np.linspace(0, 2*math.pi, 17)[:-1]]
        q += handwheel(.15, (-.21, 0, .13), '-X', "PaintDark", 4)+jbox(.20, .18, .09, (0, -.13, .14), "PaintAccent", 2)+[cyl(.05, .06, (-.15, 0, .13), '-X', "PaintAccent", .005, 20)]
        ps += move(q, 0, -yc, zt+.35)
    return ps

def nozzle_set(wheel):
    """One DN400 bottom nozzle: boss, stub, isolation valve, elbow into the pool floor."""
    z, r = 1.25, .203
    ps = [lathe([(0, 0), (.40, 0), (.40, .19), (.36, .23), (.27, .25), (r+.012, .33), (r+.012, .40), (0, .40)], (0, -2.08, z), '-Y', "PaintDark", .010, 44, 3, 9)]
    ps += pipe([(0, -2.2, z), (0, -2.80, z)], r, "SteelGalv")+flange(r, (0, -2.79, z), 'Y', n_bolts=16)+flange(r, (0, -3.41, z), 'Y', n_bolts=16)
    for s in (-1, 1): ps.append(poly([(-2.20, z-.60), (-2.20, z-.20), (-2.70, z-.20), (-2.70, z-.26)], .022, 'X', (s*.12-.011, 0, 0), "PaintDark", .005))
    ps += gate_valve(z, 2.815, 3.385, wheel)
    ps += pipe([(0, -3.43, z), (0, -4.15, z), (0, -4.15, -1.08)], r, "SteelGalv", bend=1.45)
    ps += flange(r, (0, -4.15, .20), 'Z', n_bolts=16)
    ps += [tube(r+.004, r-.01, .16, (0, -4.15, -.14), 'Z', "PaintGreen", .001, 36), tube(r+.0045, r-.01, .025, (0, -4.15, -.20), 'Z', "PaintWhite", .001, 36)]
    ps += [tube(r+.09, r+.03, .16, (0, -4.15, -1.02), 'Z', "SteelDark", .006, 36), poly(rect(.86, .86, ch=.18), .03, 'Z', (0, -4.15, -1.02), "PaintDark", .006), tube(r+.031, r-.004, .02, (0, -4.15, -.885), 'Z', "Rubber", .004, 36)]
    ps += [stud((sx*.33, -4.15+sy*.33, -.99), .020, .06) for sx, sy in ((-.6, 1), (.6, 1), (-.6, -1), (.6, -1), (1, .6), (1, -.6), (-1, .6), (-1, -.6))]
    # bleed point on the elbow
    ps += pipe([(0, -4.15, .52), (.31, -4.15, .52), (.31, -4.15, .40)], .017, "Stainless", weld=False)+[cyl(.030, .05, (.21, -4.15, .52), 'X', "Brass", .004, 8, slice=9), box(.012, .11, .02, (.235, -4.19, .555), "PaintRed", .003)]
    return ps

def manway():
    """Front manway on the skirt with davit and hinged blind cover."""
    z = 1.42; ps = []
    ps.append(wrap(poly([(p[0], p[1]+z) for p in circle(.54, n=40)], .03, 'Y', (0, -.03, 0), "PaintDark", .006, holes=[[(p[0], p[1]+z) for p in circle(.33, n=32)]]), 2.225, Rs))
    ps.append(lathe([(.335, 0), (.365, 0), (.365, .30), (.335, .30), (.335, 0)], (0, -2.15, z), '-Y', "PaintDark", .003, 48, 2, 9))
    ps.append(lathe([(.335, 0), (.455, 0), (.455, .040), (.335, .040), (.335, 0)], (0, -2.41, z), '-Y', "SteelRaw", .004, 48, 2, 9))
    ps.append(lathe([(0, 0), (.44, 0), (.44, .004), (0, .004)], (0, -2.45, z), '-Y', "Rubber", 0, 48, 2, 9))
    ps.append(lathe([(0, 0), (.455, 0), (.455, .038), (.33, .038), (.31, .058), (.10, .072), (0, .072)], (0, -2.454, z), '-Y', "PaintGrey", .005, 48, 3, 9))
    for i in range(20):
        a = (i+.5)*18*D2R; ps += stud((.405*math.cos(a), -2.492, z+.405*math.sin(a)), .017, .045, '-Y')
        ps.append(bolt((.405*math.cos(a), -2.41, z+.405*math.sin(a)), 'Y', .017))
    for s in (-1, 1): ps.append(sweep(fillet([(s*.16-.07, -2.52, z-.02), (s*.16-.07, -2.585, z-.02), (s*.16+.07, -2.585, z-.02), (s*.16+.07, -2.52, z-.02)], .02, 5), .010, "SteelRaw", 10))
    # davit: socket on the neck, arm over the cover, eye bolt
    ps += [tube(.040, .024, .16, (.47, -2.40, z+.06), 'Z', "PaintAccent", .004, 24), box(.10, .05, .12, (.42, -2.38, z+.14), "PaintAccent", .006), tube(.040, .024, .10, (.47, -2.40, z-.22), 'Z', "PaintAccent", .004, 24), box(.09, .05, .08, (.43, -2.38, z-.17), "PaintAccent", .006)]
    ps.append(sweep(fillet([(.47, -2.40, z-.28), (.47, -2.40, z+.66), (0, -2.56, z+.66), (0, -2.56, z+.62)], .12, 8), .023, "PaintAccent", 16))
    ps += [cyl(.012, .15, (0, -2.56, z+.49), 'Z', "SteelRaw", .001, 10, slice=9), bolt((0, -2.56, z+.655), 'Z', .018), box(.05, .045, .10, (0, -2.53, z+.45), "PaintAccent", .006)]
    return ps

def drain_header():
    """DN100 ring header under the nozzles collecting eight skirt drains, discharging to the pool."""
    r, Rh, z = .054, 2.80, .72; ps = [sweep(arc(Rh, 0, 360, z, 3), r, "SteelGalv", 16, caps=False)]
    for a in (0, 90, 180, 268):
        ps += pol(flange(r, (0, 0, 0), 'X', n_bolts=8), a, Rh, z)
    for a in COL_A:         # branches
        z1 = 1.02; q = pipe([(0, -Rs(z1)+.02, z1), (0, -Rh, z1), (0, -Rh, z+.02)], .030, "SteelGalv", bend=1.0, weld=False)
        q += [lathe([(0, 0), (.055, 0), (.055, .05), (.032, .075), (0, .075)], (0, -Rs(z1)-.005, z1), '-Y', "PaintDark", .005, 20, 2, 9),
              poly(circle(.052, n=8, a0=math.pi/8), .085, 'Z', (0, -Rh, z+.135), "Brass", .006), cyl(.040, .018, (0, -Rh, z+.225), 'Z', "SteelDark", .003, 6, slice=9), cyl(.040, .018, (0, -Rh, z+.112), 'Z', "SteelDark", .003, 6, slice=9),
              cyl(.014, .03, (0, -Rh-.045, z+.178), '-Y', "SteelRaw", .002, 10, slice=9)]
        q.append(poly([(-.016, -.012), (.03, -.014), (.17, -.010), (.18, 0), (.17, .010), (.03, .014), (-.016, .012)], .006, 'Y', (0, -Rh-.080, z+.178), "PaintRed", .002).rot(y=(90 if a in (67.5, 292.5) else 0), about=(0, 0, z+.178)))
        q.append(lathe([(r*.7, -.02), (.045, .0), (.036, .035), (0, .035), (0, -.02), (r*.7, -.02)], (0, -Rh, z+.045), 'Z', "SteelGalv", .003, 18, 2, 9)); ps += pol(q, a)
    for a in [k*45+7.5 for k in range(8)]:      # cradles standing on the plinth rim
        q = [box(.14, .10, .012, (0, -2.84, .006), "SteelGalv", .002), box(.05, .010, .64, (0, -2.868, .33), "SteelGalv", .002), box(.05, .07, .010, (0, -2.835, .655), "SteelGalv", .002), sweep([(0, -Rh+(r+.006)*math.cos(t), z+(r+.006)*math.sin(t)) for t in np.linspace(-.35, math.pi+.35, 15)], .006, "SteelRaw", 8)]
        q += [stud((sx*.05, -2.84, .012), .010, .035) for sx in (-1, 1)]; ps += pol(q, a)
    # discharge leg with DN100 valve and open end over the pool
    q = pipe([(0, -Rh, z), (0, -3.12, z), (0, -3.12, -.80)], r, "SteelGalv", bend=1.0)+flange(r, (0, -3.12, .42), 'Z', n_bolts=8)+flange(r, (0, -3.12, .16), 'Z', n_bolts=8)
    q += [poly(rect(.19, .15, ch=.04), .20, 'Z', (0, -3.12, .19), "PaintGrey", .012, 3), cyl(.05, .07, (0, -3.19, .29), '-Y', "PaintGrey", .006, 20)]+handwheel(.10, (0, -3.33, .29), '-Y', "PaintBlue", 5)
    q += [box(.05, .17, .05, (0, -3.02, -.45), "PaintDark", .005), tube(r+.012, r-.002, .05, (0, -3.12, -.475), 'Z', "SteelDark", .003, 24), box(.16, .014, .18, (0, -2.985, -.45), "PaintDark", .003)]+bolts([(sx*.055, -2.993, -.45+sz*.06) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .010)
    ps += pol(q, 246); return ps

def instrument_stand(kind=0):
    """Pipe stand on the plinth rim, panel facing outward. Local: base at (0, -2.875, 0)."""
    y = -2.885; q = [box(.18, .12, .014, (0, y, .007), "PaintDark", .003), cyl(.026, 1.42, (0, y, .01), 'Z', "PaintDark", .003, 18), *[poly([(0, 0), (.075, 0), (0, .10)], .008, 'Y', (.024, y-.004, .014), "PaintDark", .002).rot(z=a, about=(0, y, 0)) for a in (0, 180)]]
    q += [stud((sx*.07, y, .014), .010, .035) for sx in (-1, 1)]
    if kind == 0:
        q += [poly(rect(.50, .42, ch=.05), .010, 'Y', (0, y-.036, 1.32), "PaintGrey", .003), poly([(-.27, 0), (.27, 0), (.27, .012), (-.27, .012)], .16, 'Y', (0, y-.15, 1.56), "PaintGrey", .003).rot(x=8, about=(0, y, 1.56)), box(.50, .03, .035, (0, y-.018, 1.40), "PaintDark", .004), box(.50, .03, .035, (0, y-.018, 1.22), "PaintDark", .004)]
        q += gauge(.075, (-.135, y-.036, 1.40), -60)+gauge(.075, (.045, y-.036, 1.40), 25)+gauge(.05, (.18, y-.036, 1.43), 70)
        q += jbox(.13, .10, .08, (-.13, y-.036, 1.21), "PaintBlue", 1, lamp="EmisGreen")+[ptag("tag_maint", .075, (.18, y-.040, 1.235))]
        for i, x in enumerate((-.135, .045, .18)):       # impulse lines behind the panel back to the skirt
            zz = 1.40 if i < 2 else 1.43
            q += [cyl(.012, .05, (x, y-.026, zz), 'Y', "Brass", .001, 6, slice=9), sweep(fillet([(x, y+.02, zz), (x, y+.055, zz), (x, y+.055, .98-.05*i), (x*.4, y+.055, .98-.05*i), (x*.4, -Rs(.9)+.02, .98-.05*i)], .03, 5), .0065, "Stainless", 8), lathe([(0, 0), (.026, 0), (.026, .02), (.012, .035), (0, .035)], (x*.4, -Rs(.98-.05*i)-.002, .98-.05*i), '-Y', "Brass", .002, 6, 2, 9)]
    else:                       # differential-pressure transmitter pair on a cross arm
        q += [box(.50, .05, .05, (0, y, 1.38), "PaintDark", .005)]
        for x in (-.16, .16):
            q += [lathe([(0, 0), (.055, 0), (.062, .01), (.062, .055), (.055, .065), (0, .065)], (x, y-.02, 1.52), '-Y', "PaintBlue", .004, 28, 2, 9), lathe([(0, 0), (.055, 0), (.062, .01), (.062, .055), (.055, .065), (0, .065)], (x, y+.02, 1.52), 'Y', "PaintBlue", .004, 28, 2, 9), box(.075, .10, .08, (x, y, 1.52), "PaintBlue", .010, 3),
                  cyl(.040, .003, (x, y-.0855, 1.52), '-Y', "PlasticBlack", 0, 24, slice=9), cyl(.022, .07, (x, y, 1.41), 'Z', "SteelRaw", .003, 16, slice=9), box(.09, .07, .09, (x, y-.03, 1.38), "Stainless", .006), *bolts([(x+a, y-.065, 1.38+b) for a in (-.03, .03) for b in (-.03, .03)], '-Y', .007)]
            for s in (-1, 1): q += [sweep(fillet([(x+s*.028, y-.03, 1.34), (x+s*.028, y-.03, 1.12+.03*s), (x+s*.028, -Rs(1.1)+.02, 1.12+.03*s)], .035, 5), .0065, "Stainless", 8), cyl(.018, .025, (x+s*.028, -Rs(1.12+.03*s)-.001, 1.12+.03*s), '-Y', "Brass", .002, 6, slice=9)]
            q += [cyl(.012, .03, (x, y+.03, 1.585), 'Z', "Brass", .001, 6, slice=9), hose([(x, y+.03, 1.61), (x*.9, y+.05, 1.70), (x*.45, y+.06, 1.62), (x*.2, y+.055, 1.30), (0, y+.05, .85)], .010)]
        q += [box(.06, .10, .05, (0, y+.02, .85), "SteelDark", .004)]
    return q

def base():
    ps = []; noz = (45, 135, 225, 315)
    # -- plinth standing in the sump (z -1.05 .. 0): concrete cast in panels, steel edge angle, grout bed
    ps.append(turn([(1.9, -1.05), (2.935, -1.05), (2.935, -.02), (2.92, 0), (1.9, 0)], "Concrete", .008))
    pn = poly(rect(2.95*30*D2R-.014, .80, (0, -.52), ch=.02), .03, 'Y', (0, -.03, 0), "Concrete", .006, 2, slice=.4)
    pn = [pn]+[keepclean(cyl(.020, .004, (x, -.029, z), '-Y', "Rubber", 0, 10)) for x in (-.52, .52) for z in (-.74, -.30)]
    ps += around(wrap(pn, 2.935), [15+30*k for k in range(12)])
    ps.append(turn(rz(2.86, 2.972, -.012, 0.0)+[], "SteelDark", .003)); ps.append(turn(rz(2.955, 2.972, -.10, -.0121), "SteelDark", .003))
    ps.append(turn([(2.0, 0), (2.795, 0), (2.765, .045), (2.0, .045)], "Concrete", .006))
    # -- foundation ring with anchor chairs
    ps.append(turn(rz(2.12, 2.735, .045, .10), "PaintDark", .006))
    ch = [*[poly([(-Rs(.1)+.03, .10), (-2.70, .10), (-2.70, .15), (-2.665, .40), (-Rs(.4)+.03, .40)], .024, 'X', (s*.085-.012, 0, 0), "PaintDark", .005) for s in (-1, 1)], poly(rect(.25, .33, (0, -2.53), ch=.03), .045, 'Z', (0, 0, .40), "PaintDark", .007, 2), cyl(.027, .34, (0, -2.585, .10), 'Z', "SteelRaw", .001, 14, slice=9), box(.09, .09, .018, (0, -2.585, .454), "SteelDark", .004)]
    ps += around(ch, [7.5+15*k for k in range(24)])+[q for k in range(24) for q in pol(stud((0, 0, 0), .042, .13), 7.5+15*k, 2.585, .463)]
    # -- conical skirt shell, dark, with grey pressed panels between T-ribs
    ps.append(turn([(2.0, .10), (Rs(.10), .10), (Rs(2.42), 2.42), (1.9, 2.42)], "PaintDark", .006))
    ps += [turn([(Rs(.10)-.02, .10), (Rs(.10)+.018, .10), (Rs(.10)+.004, .125), (Rs(.10)-.02, .125)], "SteelDark", .003, seg=1)]
    ribs = [15*k for k in range(24) if 15*k not in (*noz, 270)]; r2 = Rs(2.40)+.105
    rib = [poly([(-Rs(.1)+.03, .10), (-2.665, .10), (-2.665, .50), (-r2, 2.40), (-Rs(2.4)+.03, 2.40)], .020, 'X', (-.010, 0, 0), "PaintDark", .004, slice=.3)]
    L = math.hypot(2.665-r2, 1.90); rib.append(box(.115, .018, L, (0, -(2.665+r2)/2-.008, 1.45), "PaintDark", .005, slice=.3).rot(x=-math.degrees(math.atan2(2.665-r2, 1.90)), about=(0, -(2.665+r2)/2-.008, 1.45)))
    rib += [box(.115, .018, .40, (0, -2.673, .30), "PaintDark", .005), box(.15, .06, .02, (0, -2.66, .11), "PaintDark", .004)]
    ps += around(rib, ribs)
    def panel(kind):
        w = .41; q = [poly(rect(w, 1.42, (0, 1.44), ch=.06), .022, 'Y', (0, -.030, 0), "PaintGrey", .006, 3, slice=.3)]
        if kind == 'plain': q += [poly(rect(w-.10, .62, (0, 1.72), ch=.05), .012, 'Y', (0, -.041, 0), "PaintGrey", .005, 2)]+[poly(rect(w-.10, .045, (0, z), ch=.018), .012, 'Y', (0, -.041, 0), "PaintGrey", .005, 2) for z in (.98, 1.08, 1.18)]
        if kind == 'hand':       # hand hole with bolted cover and lifting handle
            q += [poly(circle(.155, (0, 1.72), 32), .020, 'Y', (0, -.050, 0), "PaintDark", .004), poly(circle(.125, (0, 1.72), 32), .014, 'Y', (0, -.063, 0), "PaintGrey", .004)]+[bolt((.14*math.cos(a), -.050, 1.72+.14*math.sin(a)), '-Y', .009) for a in np.linspace(0, 2*math.pi, 9)[:-1]]
            q += [sweep(fillet([(-.05, -.06, 1.72), (-.05, -.10, 1.72), (.05, -.10, 1.72), (.05, -.06, 1.72)], .015, 4), .007, "SteelRaw", 8)]+[poly(rect(w-.10, .045, (0, z), ch=.018), .012, 'Y', (0, -.041, 0), "PaintGrey", .005, 2) for z in (.98, 1.08, 1.18)]
        if kind == 'vent': q = [poly(rect(w, 1.42, (0, 1.44), ch=.06), .022, 'Y', (0, -.030, 0), "PaintGrey", .006, 3, holes=[rect(.27, .62, (0, 1.62), ch=.03)], slice=.3)]+louver(.26, .61, 11, (0, -.003, 1.62), "PaintDark", .030, frame=False)+[poly(rect(.33, .68, (0, 1.62), ch=.05), .010, 'Y', (0, -.038, 0), "PaintGrey", .004, holes=[rect(.27, .62, (0, 1.62), ch=.03)])]
        q += [bolt((sx*(w/2-.035), -.030, z), '-Y', .010) for sx in (-1, 1) for z in (.86, 1.29, 2.02)]
        if kind == 'sign': q += [ptag("PRESSURE", .34, (0, -.031, 1.78)), ptag("w_pressure", .16, (-.08, -.031, 1.60)), ptag("w_hot", .16, (.09, -.031, 1.60))]
        return wrap(q, 2.23, Rs)
    kinds = {7.5: 'plain', 22.5: 'hand', 67.5: 'plain', 82.5: 'vent', 97.5: 'plain', 112.5: 'hand', 157.5: 'plain', 172.5: 'vent', 187.5: 'plain', 202.5: 'plain', 247.5: 'sign', 292.5: 'plain', 337.5: 'hand', 352.5: 'vent'}
    for a, k in kinds.items(): ps += pol(panel(k), a)
    for a in noz: ps += pol(nozzle_set(a != 135), a)
    ps += pol(manway(), 270)+drain_header()+pol(instrument_stand(0), 296)+pol(instrument_stand(1), 200)
    # -- bearing girdle that takes the walkway braces
    ps.append(turn([(1.95, 2.42), (2.36, 2.42), (2.42, 2.46), (2.42, 2.60), (2.36, 2.64), (1.95, 2.64)], "PaintDark", .010, seg=3))
    ps += around([bolt((x, 0, 2.53), '-Y', .020) for x in (-.09, .09)], [22.5*k for k in range(16)], 2.42)
    # -- vessel bottom: stainless shell under quilted jackets; one jacket is off at the front right
    ps.append(turn([(1.8, 2.64), (2.06, 2.64), (2.06, 3.32), (1.8, 3.32)], "Stainless", .004))
    for k in range(12):
        a0 = 30*k
        if a0 == 300: continue
        ps.append(quilt(2.06, a0+.5, a0+29.5, 2.665, 3.295, 4, 3, .024))
        for z in (2.72, 3.24): ps += pol([box(.10, .02, .05, (0, -.02, 0), "SteelRaw", .003), box(.03, .03, .035, (.02, -.03, 0), "SteelDark", .003)], a0+29.9, 2.085, z)
    for z in (2.822, 3.137): ps.append(turn(rz(2.045, 2.083, z-.014, z+.014), "SteelRaw", .002, seg=1))
    # bare bay: weld seam, insulation pins, thermocouple, torn edge of foil
    ps += [sweep(arc(2.062, 301, 329, 2.98, 1), .006, "SteelRaw", 6)]+[q for a in (304, 309.5, 315, 320.5, 326) for z in (2.74, 2.90, 3.06, 3.22) for q in pol([cyl(.0035, .06, (0, 0, 0), '-Y', "SteelRaw", 0, 6, slice=9), cyl(.014, .002, (0, -.045, 0), '-Y', "SteelRaw", 0, 10, slice=9)], a, 2.058, z)]
    ps += pol([lathe([(0, 0), (.035, 0), (.035, .03), (.018, .04), (.018, .10), (0, .10)], (0, 0, 0), '-Y', "SteelRaw", .003, 6, 2, 9), lathe([(0, 0), (.036, 0), (.04, .01), (.04, .06), (0, .06)], (0, -.10, 0), '-Y', "PaintDark", .004, 20, 2, 9), hose([(0, -.13, -.035), (0, -.14, -.12), (.02, -.17, -.28), (.05, -.30, -.42)], .009)], 312, 2.06, 2.98)
    # -- flare and top flange
    ps.append(turn([(1.8, 3.32), (2.10, 3.32), (2.14, 3.34), (2.56, 3.62), (2.56, 4.03), (2.50, 4.05), (2.50, 4.07), (2.62, 4.07), (2.62, 4.1985), (1.8, 4.1985)], "PaintDark", .008, seg=3))
    for k in range(16):     # stiffening cheeks under the flare, clear of the walkway beams at 11.25 + 22.5 k
        ps += pol([poly([(-2.10, 3.33), (-2.16, 3.33), (-2.60, 3.60), (-2.60, 3.98), (-2.55, 4.0), (-2.50, 3.62)], .10, 'X', (-.05, 0, 0), "PaintGrey", .008, 3)], 22.5*k) if k % 2 == 0 else pol([poly(rect(.34, .24, (0, 3.83), ch=.05), .02, 'Y', (0, -2.572, 0), "PaintGrey", .005)]+[bolt((x, -2.573, 3.83), '-Y', .012) for x in (-.13, .13)], 22.5*k)
    ps += bcirc(48, 2.565, 4.07, '-Z', .021, 3.75)
    # -- downcomers return into the vessel; conduit riser to the junction cabinet
    dc = pipe([(0, -DCR, 4.2), (0, -DCR, 2.96), (0, -2.0, 2.96)], DCr, "SteelGalv", bend=1.3)+[tube(DCr+.05, DCr-.005, .05, (0, -2.09, 2.96), '-Y', "SteelRaw", .005, 32), tube(DCr+.004, DCr-.01, .12, (0, -DCR, 3.55), 'Z', "PaintBlue", .001, 28)]
    dc += [box(.10, .16, .05, (0, -2.62, 3.86), "PaintDark", .006), tube(DCr+.012, DCr-.004, .06, (0, -DCR, 3.83), 'Z', "SteelDark", .003, 28)]
    ps += around(dc, DCA)
    rs = []
    for i in range(3): rs += [cyl(.027, 2.33, ((i-1)*.075, -RSR, 1.87), 'Z', "SteelGalv", .002, 14, slice=9), cyl(.036, .04, ((i-1)*.075, -RSR, 1.85), 'Z', "SteelDark", .003, 6, slice=9)]
    for z in (2.53, 3.10, 3.80): rs += [box(.26, .012, .035, (0, -RSR+.034, z), "SteelGalv", .002), box(.26, .008, .035, (0, -RSR-.030, z), "SteelGalv", .002), box(.05, RSR-.03-(2.08 if z == 3.10 else 2.42 if z < 3 else 2.55), .035, (0, -(RSR-.03+(2.08 if z == 3.10 else 2.42 if z < 3 else 2.55))/2, z), "SteelGalv", .002)]+bolts([(x, -RSR-.034, z) for x in (-.038, .038)], '-Y', .007)
    ps += pol(rs, RSA)
    cab = [poly(rect(.56, .78, ch=.03), .20, 'Y', (0, -.20, 0), "PaintGreen", .006, 3), poly(rect(.51, .73, ch=.03), .004, 'Y', (0, -.204, 0), "Rubber", 0), poly(rect(.53, .75, ch=.03), .022, 'Y', (0, -.226, 0), "PaintGreen", .005, 3), poly(rect(.40, .40, (0, .10), ch=.03), .006, 'Y', (0, -.231, 0), "PaintGreen", .003), ptag("HV", .30, (0, -.232, .14)), cyl(.022, .03, (.21, -.226, -.18), '-Y', "SteelRaw", .003, 20, slice=9), box(.016, .02, .09, (.21, -.262, -.18), "SteelRaw", .004)]
    cab += [cyl(.012, .11, (-.268, -.222, z), 'Z', "SteelDark", .002, 12, slice=9) for z in (-.28, .17)]+[box(.10, .10, .60, (s*.20, .05, 0), "PaintDark", .006) for s in (-1, 1)]+[box(.62, .26, .014, (0, -.12, .398), "PaintGreen", .003)]
    ps += pol(cab, RSA-1.5, 2.62, 1.44)
    ps += pol([hose([(-.16+.11*i, -2.74, 1.04), (-.16+.11*i, -2.76, .86), (-.14+.09*i, -2.90, .55), (-.12+.08*i, -3.0, .10), (-.12+.08*i, -3.0, -.40)], .022) for i in range(3)]+[box(.34, .05, .05, (-.03, -2.985, z), "SteelGalv", .003) for z in (-.12, -.36)]+[poly(rect(.36, .20, ch=.02), .10, 'Y', (-.03, -3.055, -.48), "SteelGalv", .004)], RSA-1.5)
    col = cylcol(2.74, -1.05, 4.2)+cylcol(2.96, -1.05, .0)
    for a in noz: col += [pcol(3.12, a, 1.62, (.74, .86, 1.36)), pcol(4.15, a, .18, (.50, .50, 2.46))]
    col += [pcol(2.86, 296, .8, (.52, .30, 1.6)), pcol(2.86, 200, .8, (.52, .20, 1.6)), pcol(3.12, 246, -.05, (.2, .45, 1.7))]
    return export("SM_Sep_Base", lean(ps), col=col, ao_dist=.35)

# ------------------------------------------------------------------ DRUM
def coupling(r, at, axis='Z'):
    """Grooved pipe coupling: two-part housing with lugs and bolts."""
    q = [lathe([(r-.004, -.045), (r+.020, -.045), (r+.028, -.030), (r+.028, .030), (r+.020, .045), (r-.004, .045), (r-.004, -.045)], (0, 0, 0), 'Z', "SteelDark", .004, 28)]
    for s in (-1, 1): q += [box(.055, .050, .055, (s*(r+.045), 0, 0), "SteelDark", .008), bolt((s*(r+.048), -.025, 0), '-Y', .013), bolt((s*(r+.048), .025, 0), 'Y', .011)]
    A = hs._axis(axis)
    for p in q: p.M = A @ p.M
    return move(q, *at)

def drum_column():
    """One ochre column in the local frame: box section with a machined front pocket and bolted dark knuckles."""
    w = .30; o = [(-2.14, 4.337), (-2.60, 4.337), (-2.60, 4.66), (-2.50, 4.96), (-2.50, 8.24), (-2.60, 8.54), (-2.60, 8.863), (-2.14, 8.863)]
    c = poly(o, w, 'X', (-w/2, 0, 0), "PaintAccent", .012, 3, slice=.35)
    c = cut(c, poly(rect(.15, 1.55, (0, 6.55), ch=.035), .11, 'Y', (0, -2.55, 0), "PaintAccent", 0), poly(rect(.15, .42, (0, 5.32), ch=.035), .09, 'Y', (0, -2.54, 0), "PaintAccent", 0), poly(rect(.15, .42, (0, 7.80), ch=.035), .09, 'Y', (0, -2.54, 0), "PaintAccent", 0))
    ps = [loops(c, x=(-.115, .115), y=(-2.46,), z=(4.70, 5.06, 5.14, 5.50, 5.57, 5.72, 7.38, 7.55, 7.62, 7.98, 8.06, 8.50))]
    ps.append(poly(rect(.150, 1.55, (0, 6.55), ch=.035), .012, 'Y', (0, -2.452, 0), "PaintDark", .002, slice=.4))
    for z in (6.0, 6.35, 6.70, 7.05): ps.append(poly(rect(.146, .035, (0, z), ch=.0), .040, 'Y', (0, -2.488, 0), "PaintAccent", .004))
    for z in (5.32, 7.80): ps += [poly(rect(.115, .37, (0, z), ch=.025), .022, 'Y', (0, -2.470, 0), "PaintDark", .003)]+[bolt((0, -2.470, z+d), '-Y', .017) for d in (-.13, 0, .13)]
    for s in (-1, 1):
        for zs in (1, -1):       # knuckle plates at foot and head
            f = lambda z: 4.337+z if zs > 0 else 8.863-z
            k = [(-2.18, f(0)), (-2.625, f(0)), (-2.625, f(.36)), (-2.535, f(.66)), (-2.44, f(.80)), (-2.18, f(.80))]
            ps.append(poly(k if zs > 0 else k[::-1], .026, 'X', (s*(w/2+.013)-.013, 0, 0), "PaintDark", .006))
            ps += [bolt((s*(w/2+.026), y, f(z)), 'X' if s > 0 else '-X', .021) for y, z in ((-2.53, .10), (-2.53, .30), (-2.40, .10), (-2.40, .30), (-2.44, .50), (-2.35, .66), (-2.48, .66))]
    for zs, z in ((1, 4.337), (-1, 8.863)):      # foot plate and studs through the flange
        ps.append(poly(rect(.52, .33, (0, -2.445), ch=.05), .035*zs, 'Z', (0, 0, z), "PaintDark", .006))
        ps += [stud((x, -2.565, z+.035*zs), .024, .075, 'Z' if zs > 0 else '-Z') for x in (-.215, .215)]
    # splice collar at the transom and glazing back plate
    ps.append(poly(rect(.40, 2.52, (0, 6.65), ch=.03), .14, 'Y', (0, -2.155, 0), "PaintDark", .006, slice=.4))
    for s in (-1, 1): ps += [bolt((s*.176, -2.155, z), '-Y', .012) for z in np.linspace(5.6, 7.7, 9)]
    return ps

def drum():
    ps = []
    ps.append(turn([(2.10, 4.2015), (2.62, 4.2015), (2.62, 4.335), (2.36, 4.335), (2.28, 4.41), (2.28, 5.13), (2.42, 5.21), (2.42, 5.33), (2.17, 5.41), (2.10, 5.41)], "PaintGrey", .008, seg=2))
    ps.append(turn([(2.10, 7.89), (2.17, 7.89), (2.42, 7.97), (2.42, 8.09), (2.28, 8.17), (2.28, 8.79), (2.36, 8.865), (2.62, 8.865), (2.62, 8.9985), (2.10, 8.9985)], "PaintGrey", .008, seg=2))
    ps += [gasket(2.02, 2.60, 4.1985, 4.2015), gasket(2.02, 2.60, 8.9985, 9.0012)]
    sk = [(a, 4.6) for a in COL_A]
    ps += bcirc(48, 2.565, 4.335, 'Z', .021, 3.75, skip=sk)+bcirc(48, 2.565, 8.865, '-Z', .021, 3.75, skip=sk)
    # chamber floor and ceiling with the bearing pedestals the rotor runs in
    ps.append(turn([(.30, 4.40), (2.105, 4.40), (2.105, 4.52), (1.70, 4.50), (.72, 4.50), (.62, 4.54), (.60, 4.66), (.44, 4.68), (.30, 4.68)], "PaintDark", .008, 72))
    ps.append(turn([(.30, 8.94), (2.105, 8.94), (2.105, 8.84), (1.70, 8.87), (.72, 8.87), (.62, 8.84), (.60, 8.75), (.44, 8.73), (.30, 8.73)], "PaintDark", .008, 72))
    for z, ax in ((4.665, 'Z'), (8.745, '-Z')): ps += bcirc(12, .52, z, ax, .018)
    # fixed swirl vanes on the chamber floor, sloped wash gutter
    vane = poly([(-2.09, 4.50), (-1.62, 4.50), (-1.66, 4.62), (-1.80, 4.92), (-2.09, 4.98)], .012, 'X', (-.006, 0, 0), "Stainless", .003).rot(z=26, about=(0, -1.85, 0))
    ps += around([vane], [15*k for k in range(24)])
    # glazing clamps, transom
    for z in (5.41, 7.82): ps.append(turn(rz(2.02, 2.115, z, z+.07), "PaintDark", .005))
    ps.append(turn([(2.02, 7.02), (2.13, 7.02), (2.16, 7.05), (2.16, 7.10), (2.13, 7.13), (2.02, 7.13)], "PaintDark", .006))
    for z in (5.445, 7.855): ps += bcirc(80, 2.115, z, 'X', .009, 0, skip=[(a, 5.6) for a in COL_A]) if False else [q for i in range(80) if all(abs((4.5*i+2.25-a+180) % 360-180) > 5.4 for a in COL_A) for q in pol([bolt((0, 0, 0), '-Y', .010)], 4.5*i+2.25, 2.115, z)]
    ps += around([bolt((x, 0, 7.075), '-Y', .013) for x in (-.55, 0, .55)], [45*k for k in range(8)], 2.158)
    # inspection lamps under the upper rim (light the rotor)
    lamp = [lathe([(0, 0), (.075, 0), (.085, .02), (.085, .15), (.07, .17), (0, .17)], (0, 0, 0), 'Z', "PaintDark", .005, 24), keepclean(lathe([(0, 0), (.062, 0), (.050, -.012), (0, -.016)], (0, 0, -.001), 'Z', "EmisWarm", 0, 20)), tube(.080, .062, .025, (0, 0, -.022), 'Z', "SteelRaw", .002, 24)]
    lamp += [box(.012, .10, .012, (0, 0, -.026), "SteelRaw", .002).rot(z=a) for a in (45, 135)]; rot(lamp, x=-28); lamp += [box(.05, .16, .05, (0, -.09, .16), "SteelDark", .005), hose([(0, .03, .15), (.03, .04, .24), (.04, -.02, .34), (.02, -.06, .42)], .012)]
    ps += around(lamp, [45*k for k in range(8)], 1.90, 7.70)
    for a in COL_A: ps += pol(drum_column(), a)
    # casing panels, one per bay; each bay has its own job
    def lower(kind):
        q = [poly(rect(1.30, .60, (0, 4.79), ch=.07), .018, 'Y', (0, -.030, 0), "PaintGrey", .006, 3)]
        q += [bolt((x, -.030, z), '-Y', .011) for x in (-.60, -.2, .2, .60) for z in (4.535, 5.045)]
        if kind == 'id': q += [ptag("C01", .86, (0, -.031, 4.80))]
        if kind == 'warn': q += [ptag("ROTATING", .72, (.12, -.031, 4.80)), ptag("w_rotating", .20, (-.42, -.031, 4.80))]
        if kind == 'swage': q += [poly(rect(1.02, .06, (0, z), ch=.025), .014, 'Y', (0, -.042, 0), "PaintGrey", .006) for z in (4.67, 4.79, 4.91)]
        if kind == 'door':
            q += [poly(rect(.62, .44, (-.22, 4.79), ch=.05), .016, 'Y', (0, -.045, 0), "PaintGrey", .004)]+[poly(rect(.07, .12, (x, 4.79+z), ch=.015), .030, 'Y', (0, -.056, 0), "SteelDark", .004) for x in (.10,) for z in (-.13, .13)]+[cyl(.011, .10, (-.54, -.052, 4.74+z), 'Z', "SteelDark", .002, 10) for z in (-.13, .13)]
            q += [ptag("tag_danger", .10, (.34, -.031, 4.80))]
        if kind == 'port':       # oil sampling point and drain
            for x in (-.30, 0, .30): q += [lathe([(0, 0), (.065, 0), (.065, .02), (.035, .035), (.035, .07), (.022, .075), (.022, .11), (0, .11)], (x, -.030, 4.84), '-Y', "Stainless", .003, 22), *[bolt((x+.05*math.cos(a), -.050, 4.84+.05*math.sin(a)), '-Y', .008) for a in (.8, 2.36, 3.93, 5.5)], box(.012, .02, .09, (x, -.135, 4.80), "PaintBlue", .003)]
        return wrap(q, 2.28)
    for a, k in zip([45*k for k in range(8)], ('warn', 'swage', 'id', 'door', 'warn', 'port', 'id', 'swage')): ps += pol(lower(k), a)
    def upper(sg):
        q = [poly(rect(1.30, .42, (0, 8.48), ch=.06), .018, 'Y', (0, -.030, 0), "PaintGrey", .006, 3)]+[bolt((x, -.030, z), '-Y', .011) for x in (-.60, .60) for z in (8.32, 8.64)]
        return wrap(q+([ptag("C01", 1.10, (0, -.031, 8.48))] if sg else [poly(rect(1.0, .06, (0, z), ch=.025), .014, 'Y', (0, -.042, 0), "PaintGrey", .006) for z in (8.42, 8.54)]), 2.28)
    for k in range(8): ps += pol(upper(k % 2 == 0), 45*k)
    # downcomers and conduit riser with their brackets
    dc = pipe([(0, -DCR, 4.2), (0, -DCR, 9.0)], DCr, "SteelGalv")+coupling(DCr, (0, -DCR, 5.55))+coupling(DCr, (0, -DCR, 8.25))+[tube(DCr+.004, DCr-.01, .16, (0, -DCR, 6.6), 'Z', "PaintBlue", .001, 28)]
    for z in (4.86, 7.62): dc += [tube(DCr+.012, DCr-.004, .055, (0, -DCR, z-.0275), 'Z', "SteelDark", .003, 28), box(.09, .40 if z < 5 else .16, .045, (0, -2.47 if z < 5 else -2.60, z), "PaintDark", .006), poly(rect(.15, .15, (0, z), ch=.03), .016, 'Y', (0, -2.322 if z < 5 else 0, 0), "PaintDark", .003) if z < 5 else box(.30, .045, .045, (-.17, -2.53, z), "PaintDark", .006)]
    ps += around(dc, DCA)
    rs = [cyl(.027, 4.8, ((i-1)*.075, -RSR, 4.2), 'Z', "SteelGalv", .002, 14) for i in range(3)]
    for z in (4.66, 5.60, 6.65, 7.70, 8.60): rs += [box(.26, .012, .035, (0, -RSR+.034, z), "SteelGalv", .002), box(.26, .008, .035, (0, -RSR-.030, z), "SteelGalv", .002)]+bolts([(x, -RSR-.034, z) for x in (-.038, .038)], '-Y', .007)+([box(.05, .40, .035, (0, -2.47, z), "SteelGalv", .002)] if z in (4.66, 8.60) else [box(.22, .035, .035, (.17, -2.64, z), "SteelGalv", .002), box(.035, .16, .035, (.27, -2.57, z), "SteelGalv", .002)])
    ps += pol(rs, RSA)
    # local control station and emergency stop on two columns, eye height from the ring walkway (z 5.5)
    st = [box(.05, .05, .50, (0, .005, 0), "PaintDark", .005)]+jbox(.24, .36, .11, (0, -.025, 0), "PaintGrey", 2)+gauge(.048, (-.052, -.134, .10), 35)+gauge(.048, (.055, -.134, .10), -70)
    st += [q for x, m in ((-.07, "EmisAmber"), (0, "EmisGreen"), (.07, "Lens")) for q in (cyl(.017, .010, (x, -.135, .0), '-Y', "SteelRaw", .002, 16), cyl(.012, .016, (x, -.135, .0), '-Y', m, .003, 14))]+[q for x in (-.055, .055) for q in (cyl(.024, .012, (x, -.135, -.075), '-Y', "SteelDark", .002, 18), box(.012, .024, .036, (x, -.152, -.075), "PlasticBlack", .003).rot(y=30 if x < 0 else -35, about=(x, -.152, -.075)))]+[box(.17, .003, .022, (0, -.1355, -.128), "SteelRaw", .001)]
    st += [hose([(-.03, -.07, -.21), (-.03, -.075, -.40), (0, -.080, -.66), (0, -.065, -.82), (0, -.03, -.86)], .012), cyl(.024, .040, (0, .02, -.86), '-Y', "Brass", .003, 6)]; ps += pol(st, 247.5, 2.525, 5.72)
    es = [box(.05, .05, .20, (0, .005, 0), "PaintDark", .005)]+jbox(.13, .16, .08, (0, -.025, 0), "PaintAccent", 1)+[lathe([(0, 0), (.028, 0), (.028, .025), (.042, .030), (.042, .045), (.034, .054), (0, .056)], (0, -.105, .01), '-Y', "PaintRed", .003, 24), tube(.052, .044, .02, (0, -.105, .01), '-Y', "PaintAccent", .002, 24), hose([(0, -.055, -.115), (0, -.07, -.30), (.01, -.075, -.56), (0, -.060, -.72), (0, -.03, -.76)], .010), cyl(.022, .040, (0, .02, -.76), '-Y', "Brass", .003, 6)]
    ps += pol(dup(es), 67.5, 2.525, 5.62)+pol(es, 337.5, 2.525, 5.62)
    return export("SM_Sep_Drum", lean(ps), col=cylcol(2.62, 4.2, 9.0)+[pcol(2.76, a, 6.6, (.26, .26, 4.8)) for a in DCA], ao_dist=.35)

def drum_glass():
    """Eight curved panes between the columns; separate mesh, translucent."""
    ps = []
    for k in range(8):
        for z0, z1 in ((5.44, 7.03), (7.12, 7.86)):
            o = [(2.075*math.sin(t*D2R), -2.075*math.cos(t*D2R)) for t in np.linspace(-19.5, 19.5, 13)]+[(2.050*math.sin(t*D2R), -2.050*math.cos(t*D2R)) for t in np.linspace(19.5, -19.5, 13)]
            p = poly(o, z1-z0, 'Z', (0, 0, z0), "Glass", .002, 1, slice=9); ps += pol([p], 45*k)
    return export("SM_Sep_DrumGlass", ps, col=None, nanite=False)

# ------------------------------------------------------------------ ROTOR
def rotor():
    """Three-stage centrifuge rotor: shaft, end discs, two web discs, staggered swept vanes with bolted feet, disc pack, trim weights, tie rods."""
    ps = [turn([(0, 4.60), (.27, 4.60), (.27, 4.72), (.40, 4.74), (.40, 4.90), (.22, 4.93), (.22, 8.44), (.40, 8.47), (.40, 8.63), (.27, 8.65), (.27, 8.80), (0, 8.80)], "SteelRaw", .006, 40, closed=False)]
    ps.append(turn([(.30, 4.92), (.62, 4.92), (.95, 4.99), (1.42, 5.15), (1.54, 5.17), (1.54, 5.33), (1.42, 5.35), (.92, 5.20), (.30, 5.17)], "SteelRaw", .008, 72))
    ps.append(turn([(.30, 8.44), (.62, 8.44), (.95, 8.37), (1.42, 8.21), (1.54, 8.19), (1.54, 8.03), (1.42, 8.01), (.92, 8.16), (.30, 8.19)], "SteelRaw", .008, 72))
    rb = [poly([(-.42, 4.925), (-.60, 4.90), (-1.36, 5.115), (-1.36, 5.14), (-.95, 5.0), (-.42, 4.94)][::-1], .030, 'X', (-.015, 0, 0), "SteelDark", .004), poly([(-.38, 8.42), (-.38, 8.52), (-.62, 8.50), (-1.36, 8.265), (-1.36, 8.22), (-.95, 8.36)], .030, 'X', (-.015, 0, 0), "SteelDark", .004)]
    ps += around(rb, [30*k for k in range(12)])
    # web discs between the stages: thin plate, heavy rim
    for z in (6.24, 7.14):
        ps.append(turn([(.55, z-.010), (1.36, z-.010), (1.40, z-.05), (1.52, z-.05), (1.54, z-.035), (1.54, z+.035), (1.52, z+.05), (1.40, z+.05), (1.36, z+.010), (.55, z+.010)], "SteelRaw", .004, 72))
        ps.append(turn([(.80, z-.022), (.93, z-.022), (.93, z+.022), (.80, z+.022)], "SteelDark", .003, 48))
    # vanes: swept outwards, eaten away along the tip, hard-faced edge bead, feet bolted to the discs
    def VP(t, z, off=0.0):      # point on a vane at t (0 root .. 1 tip), off metres in front of the face that looks outwards
        q = lambda t: ((.86+.59*t)*math.sin(-46*D2R*max(t, 0)**1.15), -(.86+.59*t)*math.cos(-46*D2R*max(t, 0)**1.15)); a, b, c = q(t), q(t-.02), q(t+.02); d = Vector((c[0]-b[0], c[1]-b[1], 0)).normalized(); n = Vector((d.y, -d.x, 0)); n = n if n.dot(Vector((a[0], a[1], 0))) > 0 else -n
        return Vector((a[0], a[1], z))+n*off, n
    def vane(z0, z1, k, deep):
        nu, nv = 5, 7; tip = [min(1, .985-.040*max(0, nz3(k*3.7, j*.9, z0))**.8*(1 if 0 < j < nv else .2)-(.022 if j in (0, nv) else 0)) for j in range(nv+1)]; U = [0, .30, .55, .74, .88, 1]; bm = bmesh.new()
        G = [[[bm.verts.new(VP(U[i]*tip[j] if i < nu else tip[j], z0+(z1-z0)*j/nv+(.05 if j == 0 else -.05 if j == nv else 0)*(i == nu), s_*(.0075-.0025*U[i]))[0]) for j in range(nv+1)] for i in range(nu+1)] for s_ in (1, -1)]
        for i in range(nu):
            for j in range(nv): [bm.faces.new((g[i][j], g[i+1][j], g[i+1][j+1], g[i][j+1])) for g in G]
            for j in (0, nv): bm.faces.new((G[0][i][j], G[0][i+1][j], G[1][i+1][j], G[1][i][j]))
        for i in (0, nu):
            for j in range(nv): bm.faces.new((G[0][i][j], G[0][i][j+1], G[1][i][j+1], G[1][i][j]))
        q = [Part(hs._me(bm, "vane"), "SteelRaw", 0, raw=True, smooth=50)]
        bead = [VP(tip[j]+.004, z0+(z1-z0)*j/nv)[0] for j in range(1, nv)]; q.append(sweep(bead, .011, "SteelDark", 6, radii=[.0118*(1 if nz3(k*2.1, j*1.7, 4) > -.35 else .55) for j in range(1, nv)]))
        c, n = VP(.80, z0+.006); q.append(box(.16, .070, .012, (0, 0, 0), "SteelDark", .002).rot(z=math.degrees(math.atan2(n.x, -n.y))).move(*(c+n*.028)))
        for s_ in (-1, 1): p, _ = VP(.80+.075*s_, z0+.012, .045); q.append(bolt(p, 'Z', .012))
        if deep:                 # salt left where the brine stood when the machine stopped: thick on the web disc, thinning out up the face, with a few long runs
            H = (z1-z0)*deep; amp = R(.75, 1.25)
            def S(u, v): p, n = VP(.54+.45*u, z0+H*v, .0068); return p, (n+Vector((0, 0, .55*max(0, 1-v*7)))).normalized()
            q.append(scab(S, lambda u, v: amp*(.052*max(0, 1-v*4.2)**2+.013*(.9*nz3(u*3+k*1.3, v*3.5, z0)+.85*max(0, 1-v*1.25)-.42+.9*max(0, nz3(u*9+k*2.3, v*.45, z0+5))**2)) if u < .97 else -.01, 9, 10))
        return q
    seg = {"0": "abcdef", "1": "bc", "2": "abged", "3": "abgcd", "4": "fgbc", "5": "afgcd", "6": "afgecd", "7": "abc", "8": "abcdefg", "9": "abcdfg", "C": "afed", "R": "abefgx", "-": "g"}
    def strokes(text, H):       # stencil figures as thin tabs: (centre x, centre z, width, height) in the plane of the text, x from the left end
        o = []; w, s_ = H*.52, H*.17; b = H*.09; x = 0
        for c in text:
            for q in seg.get(c, ""): o.append(dict(a=(x+w/2, H-s_/2, w-2*b, s_), d=(x+w/2, s_/2, w-2*b, s_), g=(x+w/2, H/2, w-2*s_-b*.6, s_*.9), b=(x+w-s_/2, H*.75-b*.2, s_, H/2-b*1.6), c=(x+w-s_/2, H*.25+b*.2, s_, H/2-b*1.6), f=(x+s_/2, H*.75-b*.2, s_, H/2-b*1.6), e=(x+s_/2, H*.25+b*.2, s_, H/2-b*1.6), x=(x+w-s_*.8, H*.24, s_*1.1, H/2-b*1.4))[q])
            x += H*.52+H*.20
        return o, x-H*.20
    for i, (z0, z1) in enumerate(((5.275, 6.225), (6.255, 7.125), (7.155, 8.085))):
        for k in range(30):
            q = vane(z0, z1, k+31*i, (R(.50, .85) if k % 5 != 3 else 0) if i == 0 else (R(.30, .55) if k % 3 == 0 else 0) if i == 1 else 0)
            if (i == 0 and k % 2 == 0) or (i == 1 and k % 3 == 1):       # vane number, stencilled on the outer face near the tip
                o, w = strokes(f"{k+1:02d}", .115 if i == 0 else .10)
                for x, z, a, b in o: p, n = VP(.945-x/1.40, z0+(z1-z0)*.70+z, .0088); q.append(box(a, .0020, b, (0, 0, 0), "PlasticBlack", 0, slice=9).rot(z=math.degrees(math.atan2(n.x, -n.y))).move(*p))
            ps += rot(q, z=12*k+4*i)
    # conical disc pack behind the vanes
    pr = [(.30, 5.18)]
    for i in range(20): z = 5.22+i*.146; pr += [(.70, z), (.80, z+.045), (.80, z+.063), (.70, z+.105)]
    ps.append(_lathe0(pr+[(.30, 8.18), pr[0]], (0, 0, 0), 'Z', "SteelGalv", 0, 32, 1, 9))
    for z in (5.25, 6.24, 7.14, 8.11): ps += [q for k in range(36) for q in pol([keepclean(cyl(.012, .003, (0, 0, 0), '-Y', "PlasticBlack", 0, 8))], 10*k+5, 1.5385, z)]
    for a, z, w in ((14, 5.25, .16), (31, 5.25, .10), (203, 6.24, .14), (118, 7.14, .18), (142, 7.14, .10), (301, 8.11, .16), (77, 6.24, .09)): ps += pol([box(w, .012, .05, (0, 0, 0), "Brass", .003), *bolts([(s*w*.3, -.004, 0) for s in (-1, 1)], '-Y', .010)], a, 1.5355, z)
    for a0, a1, z in ((-9, 9, 6.24), (-9, 9, 5.25), (-9, 9, 8.11)):       # painted phase mark: makes the rotation readable
        o = [(1.5445*math.cos(t*D2R), 1.5445*math.sin(t*D2R)) for t in np.linspace(a0, a1, 6)]+[(1.52*math.cos(t*D2R), 1.52*math.sin(t*D2R)) for t in np.linspace(a1, a0, 6)]; ps.append(poly(o, .066, 'Z', (0, 0, z-.033), "PaintAccent", 0, slice=9))
    for z, txt in ((5.25, "C-01 R1"), (6.24, "C-01 R2"), (8.11, "C-01 R4")):      # rotor plane number on the painted mark, index line at its centre, degree ticks beside it
        o, w = strokes(txt, .044)
        for x, zz, a, b in o: ps += pol([box(a, .0022, b, (0, 0, 0), "PlasticBlack", 0, slice=9)], math.degrees((x-w-.016)/1.548), 1.5480, z-.022+zz)
        ps += pol([box(.007, .0022, .060, (0, 0, 0), "PlasticBlack", 0, slice=9)], .30, 1.5480, z)+[q for k in range(1, 6) for q in pol([box(.0035, .0022, .046 if k == 5 else .022, (0, 0, 0), "PlasticBlack", 0, slice=9)], 1.5*k, 1.5480, z-(.010 if k == 5 else .022))]
    for a, z, n in ((23, 5.25, 3), (209, 6.24, 2), (-14, 6.24, 3), (126, 7.14, 4), (-21, 5.25, 2), (12.5, 7.14, 2)):       # balance corrections drilled into the rims, chamfer still bright
        ps += [q for k in range(n) for q in pol([tube(.0165, .0120, .004, (0, 0, 0), '-Y', "SteelRaw", .0008, 14), keepclean(cyl(.0122, .0030, (0, 0, 0), '-Y', "PlasticBlack", 0, 12))], a+1.55*k, 1.5385, z+(.012 if k % 2 else -.010))]
    for z in (6.19, 7.09):      # crust that ran over the web rims and set in teeth
        def lip(u, v, z=z): a = 360*u*D2R; b = [(1.541, z+.082), (1.541, z+.016), (1.520, z), (1.46, z)]; k = min(2, int(v*3)); w = v*3-k; return (((b[k][0]+(b[k+1][0]-b[k][0])*w)*math.cos(a), (b[k][0]+(b[k+1][0]-b[k][0])*w)*math.sin(a), b[k][1]+(b[k+1][1]-b[k][1])*w), Vector((math.cos(a)*(1-v), math.sin(a)*(1-v), -v)))
        ps.append(scab(lip, lambda u, v, z=z: .014*(1.1*nz3(math.cos(u*6.2832)*5, math.sin(u*6.2832)*5, z)-.10-.9*max(0, .45-v))+.010*max(0, nz3(math.cos(u*6.2832)*24, math.sin(u*6.2832)*24, z+3))*(v > .3), 200, 6))
    rod = [cyl(.024, 2.98, (0, -1.468, 5.19), 'Z', "SteelRaw", .002, 12)]+[bolt((0, -1.468, 8.195), 'Z', .036), bolt((0, -1.468, 5.165), '-Z', .036)]+[cyl(.038, .05, (0, -1.468, z), 'Z', "SteelDark", .004, 6) for z in (5.345, 6.14, 6.295, 7.04, 7.195, 7.965)]
    ps += around(rod, [30*k+9 for k in range(12)]); ps += bcirc(16, .345, 8.63, 'Z', .017)
    return export("SM_Sep_Rotor", lean(ps), col=None, ao_dist=.25)

# ------------------------------------------------------------------ HEAD
def bull(r0, r1, z0, z1, e=.42, n=6):
    """rounded (cast) outer profile from (r0, z0) to (r0, z1) bulging to r1"""
    zm, h = (z0+z1)/2, (z1-z0)/2; return [(r0+(r1-r0)*max(0, math.cos(t))**e, zm+h*math.sin(t)) for t in np.linspace(-math.pi/2, math.pi/2, n*2+1)]

def lube_skid():
    """Lube-oil skid in the local frame: standing on the manifold shoulder at 45 deg, y -1.36 .. -2.56, deck top z = 12.24."""
    z = 12.24; ps = []
    for x in (-.62, .62):
        ps += [beam(1.30, .12, .07, .007, .010, 'Y', (x, -1.93, z-.07), "PaintDark", 'C'), box(.12, .12, .20, (x, -1.70, z-.22), "PaintDark", .006), box(.20, .18, .016, (x, -1.70, z-.125), "PaintDark", .003)]
        ps.append(poly([(-2.42, z-.13), (-1.96, z-.13), (-1.86, z-.36), (-1.86, z-.60), (-1.96, z-.60), (-2.04, z-.42)], .05, 'X', (x-.025, 0, 0), "PaintAccent", .007, 3))
    for y in (-1.32, -2.54): ps.append(beam(1.31, .12, .07, .007, .010, 'X', (0, y, z-.07), "PaintDark", 'C').rot(z=0))
    ps.append(poly(rect(1.36, 1.28, (0, -1.93), ch=.03), .010, 'Z', (0, 0, z-.010), "FloorPlate", .003))
    for a, b in ((-1, 0), (1, 0)): ps.append(box(.010, 1.28, .05, (a*.675, -1.93, z+.02), "PaintDark", .002))
    ps += [box(1.36, .010, .05, (0, -2.565, z+.02), "PaintDark", .002)]
    # reservoir with sloped bottom, inspection lid, level glass, breather
    t = [poly([(-.27, .10), (-.20, .03), (.20, .03), (.27, .10), (.27, .56), (-.27, .56)], .74, 'Y', (0, 0, 0), "PaintGreen", .010, 3), *[box(.58, .03, .035, (0, y, .34), "PaintGreen", .005) for y in (.10, .37, .64)], poly(rect(.42, .60, (0, .37), ch=.04), .018, 'Z', (0, 0, .56), "PaintGreen", .005)]
    t += [bolt((sx*.18, .37+sy*.25, .578), 'Z', .012) for sx in (-1, 1) for sy in (-1, 0, 1)]+[cyl(.03, .05, (.10, .20, .578), 'Z', "SteelRaw", .003, 16), lathe([(0, 0), (.05, 0), (.055, .01), (.055, .07), (.045, .085), (0, .085)], (.10, .20, .628), 'Z', "SteelDark", .004, 20)]
    t += [cyl(.012, .30, (-.12, -.022, .17), 'Z', "Glass", .001, 10), box(.045, .035, .03, (-.12, -.016, .16), "Brass", .003), box(.045, .035, .03, (-.12, -.016, .48), "Brass", .003), ptag("tag_maint", .10, (.10, -.001, .34))]
    ps += move(t, -.33, -2.42, z)
    # duplex pump sets: vertical motors on a common block
    for x in (.18, .48):
        ps += [poly(rect(.20, .22, ch=.04), .16, 'Z', (x, -2.20, z), "PaintGrey", .008, 3), cyl(.075, .05, (x, -2.20, z+.16), 'Z', "SteelDark", .004, 20), lathe([(0, 0), (.098, 0), (.098, .03), (.088, .04), (.088, .26), (.098, .27), (.098, .30), (.09, .31), (.09, .36), (.07, .38), (0, .38)], (x, -2.20, z+.21), 'Z', "PaintBlue", .004, 28)]
        ps += [box(.008, .022, .21, (x+.094*math.cos(k*math.pi/8), -2.20+.094*math.sin(k*math.pi/8), z+.355), "PaintBlue", .002, rot=(0, 0, math.degrees(k*math.pi/8)-90)) for k in range(16)]
        ps += [box(.09, .06, .08, (x, -2.315, z+.36), "PaintBlue", .006), hose([(x, -2.33, z+.32), (x, -2.35, z+.20), (x-.03, -2.44, z+.08), (x-.10, -2.50, z+.045), (x-.10, -2.50, z+.02)], .010), cyl(.020, .03, (x-.10, -2.50, z), 'Z', "Brass", .002, 6)]
        ps += pipe([(x, -2.12, z+.08), (x, -1.92, z+.08), (x, -1.92, z+.30)], .018, "Stainless", weld=False)
    # duplex filters and a change-over valve
    for x in (.18, .48): ps += [lathe([(0, 0), (.05, 0), (.068, .02), (.068, .26), (.080, .265), (.080, .30), (.068, .31), (.05, .34), (0, .35)], (x, -1.92, z+.30), 'Z', "PaintGrey", .004, 24), bolt((x, -1.92, z+.65), 'Z', .02), *[bolt((x+.074*math.cos(a), -1.92+.074*math.sin(a), z+.60), 'Z', .009) for a in np.linspace(0, 5.24, 6)]]
    ps += pipe([(.18, -1.92, z+.54), (.18, -1.72, z+.54), (.48, -1.72, z+.54), (.48, -1.92, z+.54)], .018, "Stainless", weld=False)+[box(.07, .06, .07, (.33, -1.72, z+.54), "Brass", .006), box(.015, .012, .15, (.33, -1.765, z+.60), "PaintRed", .003), cyl(.012, .05, (.33, -1.745, z+.54), '-Y', "SteelRaw", .001, 10)]
    ps += gauge(.045, (.33, -1.93, z+.66), 20)+[cyl(.008, .16, (.33, -1.93, z+.50), 'Z', "Brass", .001, 8)]
    # cooler lying behind, supply to the gear case
    ps += [cyl(.10, .74, (-.62+.03, -1.52, z+.72), 'X', "PaintGrey", .005, 28), *[lathe([(0, 0), (.135, 0), (.135, .02), (.11, .025), (.10, .05), (0, .06)], (x, -1.52, z+.72), a, "PaintGrey", .004, 28) for x, a in ((.15, 'X'), (-.59, '-X'))], *[box(.05, .16, .66, (x, -1.52, z+.33), "PaintDark", .006) for x in (-.42, -.02)]]
    ps += pipe([(.33, -1.70, z+.56), (.33, -1.52, z+.56), (.33, -1.52, z+.72), (.20, -1.52, z+.72)], .018, "Stainless", weld=False)+pipe([(-.40, -1.52, z+.80), (-.40, -1.52, z+.95), (-.40, -1.10, z+.95)], .022, "Stainless", weld=False)+pipe([(-.10, -1.60, z+.68), (-.10, -1.76, z+.68), (-.10, -1.76, z+.40)], .018, "Stainless", weld=False)
    return ps

def split_flange():
    """South nozzle (facing -Y): the head side flange has cracked through at one bolt hole and peeled back over 100 degrees, gasket blown out, one bolt gone, one sheared, one bent.
    Mouth of the leak: (.21, -2.35, 11.29), blowing radially outwards and down, 35 degrees below the horizontal on the +X side. The mating flange belongs to SM_Sep_ArcPipe."""
    r, t, yc, zc, TC, SP, PV = .203, .0345, -2.4, 11.5, -12.0, 100.0, .226; Ro = r+.1117; pc = (r*1.1+Ro)/2+.002
    def T(s, q, h):           # s: degrees clockwise from the crack, q: radius, h: distance from the joint face towards the head
        k = max(0, 1-s/SP) if s >= 0 else 0; ph = 44*D2R*k**1.35*min(1, max(0, (q-.208)/.018)); u = q-PV; a = (TC-s)*D2R; q2, h2 = PV+u*math.cos(ph)-h*math.sin(ph), h*math.cos(ph)+u*math.sin(ph)+.018*k**1.2
        return Vector((q2*math.cos(a), yc+h2, zc+q2*math.sin(a)))
    pr = [(.197, .0015), (PV, .0015), (.255, .0015), (.285, .0015), (Ro-.003, .0015), (Ro, .0045), (Ro, t-.003), (Ro-.003, t), (.285, t), (.255, t), (r*1.1, t), (r*1.005, .067)]; m = len(pr); jag = [1.6+1.5*nz3(q*40, h*60, 3) for q, h in pr]
    S = list(np.linspace(5, SP, 20))+list(np.linspace(SP+10, 352, 25)); first, last = [T(jag[k], *pr[k]) for k in range(m)], [T(359.6+jag[k], *pr[k]) for k in range(m)]
    bm = bmesh.new(); rows = [[bm.verts.new(v) for v in w] for w in [first, *[[T(q, *p) for p in pr] for q in S], last]]
    for a, b in zip(rows, rows[1:]):
        for k in range(m): bm.faces.new((a[k], a[(k+1) % m], b[(k+1) % m], b[k]))
    me = hs._me(bm, "split"); ps = [Part(me, "SteelRaw", 0, raw=True, smooth=40)]
    for V, sg in ((first, 1), (last, -1)):         # fracture faces: coarse grain, already rusting
        want = Vector((-math.sin(TC*D2R), 0, math.cos(TC*D2R)))*sg; bm = bmesh.new(); bmesh.ops.triangulate(bm, faces=[bm.faces.new([bm.verts.new(v+want*.0006) for v in V])]); bm.normal_update()
        if sum((g.normal*g.calc_area() for g in bm.faces), Vector()).dot(want) < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        me = bpy.data.meshes.new("frac"); bm.to_mesh(me); bm.free(); ps.append(Part(me, "Rust", 0, raw=True, smooth=20))
    def on(q, s, qr, h):       # part authored along +Z, seated on the bent flange
        n = (T(s, qr, h+.01)-T(s, qr, h)).normalized(); M = Matrix.Translation(T(s, qr, h)) @ Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4()
        for p in flat(q): p.M = M @ p.M
        return flat(q)
    for i in range(16):
        s = (TC-(11.25+22.5*i)) % 360
        if s > 350: ps += on([cyl(.0155, .0045, (0, 0, -.0025), 'Z', "PlasticBlack", 0, 12)], .8, pc, t); continue      # torn hole
        if 15 < s < 30:        # sheared: empty hole in the lip, stub left in the mating flange
            ps += on([cyl(.0155, .0045, (0, 0, -.0025), 'Z', "PlasticBlack", 0, 12)], s, pc, t); a = (TC-s)*D2R; b = Vector((pc*math.cos(a), yc-.002, zc+pc*math.sin(a))); ps.append(sweep([b, b+Vector((0, .022, 0)), b+Vector((.004, .036, -.003)), b+Vector((.007, .045, -.005))], .0125, "Rust", 10, radii=[.0125, .0125, .0112, .007])); continue
        ps += on([bolt((0, 0, 0), 'Z', .0142)], s, pc, t)
        if s < SP-5: a = (TC-s)*D2R; ps.append(sweep([Vector((pc*math.cos(a), yc-.001, zc+pc*math.sin(a))), T(s, pc, 0)*.5+Vector((pc*math.cos(a), yc+.012, zc+pc*math.sin(a)))*.5, T(s, pc, t)], .0120, "SteelDark", 8))
    ps.append(cyl(.1995, .030, (0, yc+.0015, zc), 'Y', "PlasticBlack", 0, 28))          # dark bore behind the mouth
    # blown gasket: a torn piece of the flat ring hangs out of the joint, the thin steel winding has sprung off it
    def ribbon(pts, w, th, mat, t0, t1):      # flat strip; t0..t1: twist from lying in the joint plane, in radians; the free end is torn to a point
        P = curve(pts, 6); N = len(P)-1; bm = bmesh.new(); L = []
        for i, p in enumerate(P):
            d = (P[min(i+1, N)]-P[max(i-1, 0)]).normalized(); y = Vector((0, 1, 0)); n = (y-d*y.dot(d)).normalized(); n.rotate(Quaternion(d, t0+(t1-t0)*i/N)); e = n.cross(d); k = w*(1 if i < N-2 else (.80, .62, .22)[i-N+2])
            o = w*.10*nz3(i*.9, 1, 4); L.append([bm.verts.new(p+e*(a*k/2+o*(1 if a > 0 else .4))+n*b*th/2) for a, b in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
        for a, b in zip(L, L[1:]):
            for k in range(4): bm.faces.new((a[k], b[k], b[(k+1) % 4], a[(k+1) % 4]))
        bm.faces.new(L[0]); bm.faces.new(L[-1][::-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:]); return Part(hs._me(bm, "rib"), mat, 0, raw=True, smooth=40)
    g = lambda a, q, h: Vector((q*math.cos(a*D2R), yc+h, zc+q*math.sin(a*D2R)))
    ps.append(ribbon([g(-84, .243, .004), g(-70, .246, .008), g(-58, .256, .016), g(-49, .283, .026), g(-46, .325, .030), g(-49, .368, .024), g(-55, .402, .020)], .034, .0040, "Rubber", 0, 1.1))
    for pts, r_ in (([g(-78, .262, .006), g(-60, .272, .018), g(-44, .310, .036), g(-37, .372, .040), g(-41, .428, .030), g(-50, .440, .022), g(-55, .412, .026), g(-52, .384, .036), g(-46, .392, .046)], .0024), ([g(-66, .236, .008), g(-50, .262, .024), g(-38, .306, .044), g(-34, .350, .050), g(-38, .384, .046), g(-45, .378, .042)], .0019)): ps.append(sweep(curve(pts, 5), r_, "SteelRaw", 5))
    # rust and salt on the neck: scabs that break through the paint, thickest at the joint and on the underside
    def Rn(h): return float(np.interp(h, [0, .18, .20, .30, .37, .42], [.215, .215, .225, .330, .370, .372]))
    def neck(a0, a1, h0, h1):
        def S(u, v): a = (a0+(a1-a0)*u)*D2R; h = h0+(h1-h0)*v; k = (Rn(h+.004)-Rn(h-.004))/.008; q = Rn(h); return (q*math.cos(a), yc+h, zc+q*math.sin(a)), Vector((math.cos(a), -k, math.sin(a)))
        return S
    ps.append(scab(neck(-205, 48, .022, .40), lambda u, v: .0085*(.85*nz3(u*9, v*2.2, 1)+.72-1.5*v-1.8*max(0, abs(u-.55)-.33))+.0022*nz3(u*38, v*10, 2), 92, 20, "Rust", .011, .019))
    low = lambda u: math.exp(-((u-.52)/.26)**2)
    ps.append(scab(neck(-172, 8, .030, .36), lambda u, v: .030*(.8*nz3(u*7, v*2.6, 5)+1.25*low(u)-.55-1.05*v)+.006*nz3(u*30, v*9, 6), 58, 20))
    def rim(u, v):             # across both flange rims on the underside
        a = (-168+100*u)*D2R; A, B, C, E = (.262, t), (Ro, t), (Ro, -t), (.250, -t); q = [(A, B, (0, 1)), (B, C, (1, 0)), (C, E, (0, -1))]; k = min(2, int(v*3)); w = v*3-k; p0, p1, n = q[k]; o = q[max(0, min(2, k+(1 if w > .5 else -1)))][2]; b = abs(w-.5); n = (n[0]*(1-b)+o[0]*b, n[1]*(1-b)+o[1]*b); r_, h = p0[0]+(p1[0]-p0[0])*w, p0[1]+(p1[1]-p0[1])*w
        return (r_*math.cos(a), yc+h, zc+r_*math.sin(a)), Vector((n[0]*math.cos(a), n[1], n[0]*math.sin(a)))
    ps.append(scab(rim, lambda u, v: .026*(.9*nz3(u*8, v*2.2, 8)+1.5*math.exp(-((u-.62)/.34)**2)-.62-.5*abs(v-.5))+.005*nz3(u*34, v*8, 9), 46, 12))
    for x, y, L, q in ((-.118, -.018, .07, .008), (-.082, .022, .13, .010), (-.046, -.024, .10, .008), (-.022, .012, .21, .013), (.018, -.012, .16, .010), (.041, .026, .27, .014), (.074, -.006, .12, .009), (.098, .030, .18, .011), (.126, .012, .08, .008)): ps.append(spike((x, yc+y, zc-math.sqrt(Ro*Ro-x*x)-.002), L, q))
    # what drips off collects on the bearing flange below, runs over its rim and down the drum flange
    def ledge(u, v):
        L = [(2.31, 9.13), (2.612, 9.13), (2.62, 9.122), (2.62, 8.875), (2.612, 8.866)]; D = [math.dist(a, b) for a, b in zip(L, L[1:])]; s = v*sum(D); k = 0
        while k < 3 and s > D[k]: s -= D[k]; k += 1
        w = s/D[k]; q, z = L[k][0]+(L[k+1][0]-L[k][0])*w, L[k][1]+(L[k+1][1]-L[k][1])*w; b = min(1, max(0, (v*sum(D)-D[0]+.05)/.10)); a = (270.6+(u-.5)*21)*D2R
        return (q*math.cos(a), q*math.sin(a), z), Vector((b*math.cos(a), b*math.sin(a), 1-b))
    ps.append(scab(ledge, lambda u, v: .062*math.exp(-((u-.52)/.13)**2-((v-.17)/.12)**2)+.030*(.8*nz3(u*6, v*2.0, 11)+1.15*math.exp(-((u-.52)/.27)**2)-.42-.75*max(0, v-.35)/.65*(1.2+nz3(u*13, 0, 12)))+.004*nz3(u*30, v*12, 13), 48, 26))
    for x, y, L, q in ((-.10, -2.622, .10, .008), (-.02, -2.626, .17, .010), (.05, -2.626, .12, .009), (.14, -2.62, .08, .008)): ps.append(spike((x, y, 8.876), L, q))
    return ps
def head():
    ps = []
    ps.append(turn([(1.1, 9.0015), (2.62, 9.0015), (2.62, 9.13), (2.31, 9.13), (2.30, 9.15), (2.30, 9.42), (2.24, 9.50), (1.66, 10.44), (1.66, 10.63), (1.1, 10.63)], "PaintGrey", .008))
    ps += bcirc(48, 2.565, 9.13, 'Z', .021, 3.75)
    web = [poly([(-2.28, 9.13), (-2.54, 9.13), (-2.54, 9.30), (-1.90, 10.42), (-1.90, 10.62), (-1.64, 10.62), (-1.64, 10.42), (-2.22, 9.48), (-2.28, 9.40)], .035, 'X', (-.0175, 0, 0), "PaintDark", .006, slice=.4)]
    ps += around(web, [11.25+22.5*k for k in range(16)])
    Rc = lambda z: 2.24-(z-9.50)*.617
    def cone(kind):
        q = [poly([(-.31, 9.62), (.31, 9.62), (.31, 9.72), (.25, 10.28), (.19, 10.34), (-.19, 10.34), (-.25, 10.28), (-.31, 9.72)], .02, 'Y', (0, -.03, 0), "PaintGrey", .006, 3)]
        if kind == 0: q += [poly(circle(.16, (0, 9.95), 28), .022, 'Y', (0, -.050, 0), "PaintDark", .004), poly(circle(.12, (0, 9.95), 24), .012, 'Y', (0, -.060, 0), "PaintGrey", .004), *[bolt((.14*math.cos(a), -.050, 9.95+.14*math.sin(a)), '-Y', .010) for a in np.linspace(0, 5.5, 8)]]
        if kind == 1: q += [poly(rect(.36-.10*(z-9.8), .05, (0, z), ch=.02), .014, 'Y', (0, -.042, 0), "PaintGrey", .006) for z in (9.80, 9.95, 10.10)]
        return wrap(q+[bolt((x, -.03, 9.67), '-Y', .011) for x in (-.27, .27)]+[bolt((x, -.03, 10.30), '-Y', .011) for x in (-.17, .17)], 2.0, Rc)
    for k in range(16):
        a = 22.5*k
        if any(abs(a-d) < 12 for d in DCA): continue
        ps += pol(cone(k//2 % 2), a)
    # bearing housing joint: heavy flange pair and through studs
    ps.append(turn([(1.1, 10.63), (1.88, 10.63), (1.90, 10.66), (1.90, 10.77), (1.1, 10.77)], "PaintDark", .008)); ps.append(turn([(1.1, 10.776), (1.90, 10.776), (1.90, 10.89), (1.86, 10.92), (1.1, 10.92)], "PaintDark", .008))
    ps += [gasket(1.2, 1.885, 10.769, 10.777)]+[q for k in range(28) for q in pol(stud((0, 0, 0), .030, .10), k*360/28+6.4, 1.79, 10.92)]
    # distribution manifold: cast ring with ribs, four nozzles on the axes at z 11.5, r 2.4
    b = bull(1.58, 2.02, 10.98, 12.02, .55, 7); ps.append(turn([(1.1, 10.92), (1.60, 10.92), (1.58, 10.96)]+b+[(1.60, 12.06), (1.1, 12.06)], "PaintGrey", .006, sup=.0))
    rb = [poly([(-r+.01, z) for r, z in b]+[(-r-.045, z) for r, z in b[::-1]], .05, 'X', (-.025, 0, 0), "PaintGrey", .008, 2, slice=9)]
    ps += around(rb, [22.5*k for k in range(16) if k % 4]+[45*k+90*0 for k in ()])
    for z in (11.18, 11.82): ps.append(sweep([(c[0], c[1], z) for c in arc(1.937, 0, 360, 0, 2)], .007, "SteelDark", 6, caps=False))
    nz = [lathe([(0, 0), (.37, 0), (.37, .05), (.33, .12), (.225, .22), (.215, .24), (.215, .40), (0, .40)], (0, -1.98, 11.5), '-Y', "PaintGrey", .008, 36, 3)]+[None]; fl = flange(.203, (0, -2.4, 11.5), 'Y', n_bolts=16, pair=False); nz = nz[:-1]
    nz += [poly([(-1.98, 11.82), (-1.98, 11.70), (-2.30, 11.70), (-2.30, 11.73)], .03, 'X', (-.015, 0, 0), "PaintGrey", .006), poly([(-1.98, 11.18), (-2.30, 11.27), (-2.30, 11.30), (-1.98, 11.30)], .03, 'X', (-.015, 0, 0), "PaintGrey", .006)]
    ps += around(nz, [0, 90, 180, 270])+around(fl, [0, 90, 180])+split_flange()
    pt = [lathe([(0, 0), (.13, 0), (.13, .03), (.075, .07), (.066, .08), (.066, .16), (0, .16)], (0, -1.99, 11.5), '-Y', "PaintGrey", .005, 28, 3)]+flange(.057, (0, -2.17, 11.5), 'Y', n_bolts=8)+[cyl(.060, .012, (0, -2.186, 11.5), '-Y', "SteelRaw", .003, 20), sweep(fillet([(-.03, -2.19, 11.5), (-.03, -2.225, 11.5), (.03, -2.225, 11.5), (.03, -2.19, 11.5)], .012, 3), .006, "SteelRaw", 8)]
    ps += around(pt, [123.75, 236.25, 326.25])
    ps += pol([ptag("w_pressure", .20, (0, -.04, 0)), box(.10, .05, .10, (0, -.02, 0), "PaintDark", .004)], 250, 2.0, 11.5)
    # gear case: split cast housing on a base ring
    ps.append(turn([(.8, 12.06), (1.56, 12.06), (1.58, 12.08), (1.58, 12.16), (.8, 12.16)], "SteelDark", .008)); ps += bcirc(24, 1.50, 12.16, 'Z', .020, 4)
    W, D, C = 2.46, 2.06, .52
    ps.append(poly(rect(W-.12, D-.12, ch=C-.04), .62, 'Z', (0, 0, 12.16), "PaintGreen", .020, 3)); ps.append(poly(rect(W+.12, D+.12, ch=C+.04), .055, 'Z', (0, 0, 12.78), "PaintGreen", .008)); ps.append(poly(rect(W+.12, D+.12, ch=C+.04), .055, 'Z', (0, 0, 12.839), "PaintGreen", .008))
    ps.append(poly(rect(W-.10, D-.10, ch=C-.03), .40, 'Z', (0, 0, 12.894), "PaintGreen", .020, 3)); ps.append(poly(rect(W-.34, D-.34, ch=C-.10), .20, 'Z', (0, 0, 13.294), "PaintGreen", .030, 3))
    jo = rect(W+.03, D+.03, ch=C+.01)
    for p, q in zip(jo, jo[1:]+jo[:1]):
        L = math.dist(p, q); k = max(2, round(L/.19))
        for i in range(k): t = (i+.5)/k; x, y = p[0]+(q[0]-p[0])*t, p[1]+(q[1]-p[1])*t; ps += stud((x, y, 12.894), .021, .06)[:2]+[bolt((x, y, 12.78), '-Z', .021)]
    for sx, sy, ax in ((0, -1, 'Y'), (0, 1, 'Y'), (1, 0, 'X'), (-1, 0, 'X')):         # stiffening ribs on the four long faces
        a = {(0, -1): 270, (0, 1): 90, (1, 0): 0, (-1, 0): 180}[(sx, sy)]; d = (D-.12)/2 if ax == 'Y' else (W-.12)/2; sp = ((W if ax == 'Y' else D)-2*C)/2
        for x in (-sp*.92, -sp*.40, sp*.40, sp*.92):
            ps += pol([poly([(-d+.02, 12.17), (-d-.10, 12.17), (-d-.10, 12.22), (-d-.055, 12.60), (-d-.055, 12.78), (-d+.02, 12.78)], .035, 'X', (x-.0175, 0, 0), "PaintGreen", .008, 3), poly([(-d+.02, 12.894), (-d-.05, 12.894), (-d-.02, 13.26), (-d+.02, 13.29)], .035, 'X', (x-.0175, 0, 0), "PaintGreen", .008, 3)], a)
    # inspection cover, sight glass, plate and drain on the faces; breather and lifting lugs on top
    cv = [lathe([(0, 0), (.21, 0), (.21, .03), (.17, .035), (.16, .05), (0, .055)], (0, 0, 0), '-Y', "PaintGreen", .005, 36)]+[bolt((.188*math.cos(t), -.03, .188*math.sin(t)), '-Y', .013) for t in np.linspace(0, 5.71, 11)]
    ps += pol(dup(cv), 270, .97, 12.46)+pol(dup(cv), 180, 1.17, 12.46)+pol([lathe([(0, 0), (.055, 0), (.055, .02), (.04, .022), (.04, .012), (0, .012)], (0, 0, 0), '-Y', "Brass", .003, 24), keepclean(cyl(.04, .003, (0, -.012, 0), '-Y', "Glass", 0, 20))], 0, 1.17, 12.36)
    ps += pol([ptag("ROTATING", .50, (0, 0, 0))], 90, .98, 13.09)+pol([ptag("ROTATING", .35, (0, 0, 0))], 0, 1.18, 13.09)+pol([ptag("C01", .50, (0, 0, 0))], 270, .98, 13.09)
    for sx in (-1, 1):
        for sy in (-1, 1):
            ps += rot(move([poly([(-.15, 0), (.15, 0), (.15, .06), (.075, .20), (.045, .235), (-.045, .235), (-.075, .20), (-.15, .06)], .05, 'Y', (0, -.025, 0), "PaintAccent", .008, 3, holes=[circle(.042, (0, .155), 16)]), box(.36, .16, .025, (0, 0, .0125), "PaintAccent", .005)], sx*.93, sy*.73, 13.294), z=0)
    ps += [cyl(.035, .10, (.72, -.40, 13.49), 'Z', "SteelRaw", .003, 16), lathe([(0, 0), (.075, 0), (.085, .015), (.085, .09), (.06, .12), (0, .125)], (.72, -.40, 13.59), 'Z', "PaintDark", .005, 24), cyl(.012, .24, (-.72, -.42, 13.48), 'Z', "SteelRaw", .002, 10), cyl(.022, .02, (-.72, -.42, 13.72), 'Z', "PaintRed", .003, 12)]
    # lantern to the motor: base ring, eight posts, coupling behind a guard
    ps.append(turn([(.50, 13.49), (1.02, 13.49), (1.02, 13.56), (.98, 13.58), (.50, 13.58)], "PaintDark", .006, 56)); ps.append(turn([(.50, 13.85), (1.10, 13.85), (1.15, 13.88), (1.15, 13.9985), (.50, 13.9985)], "PaintDark", .006, 56))
    ps += around([poly([(-.86, 13.57), (-1.00, 13.57), (-.96, 13.66), (-.96, 13.76), (-1.04, 13.86), (-.86, 13.86)], .13, 'X', (-.065, 0, 0), "PaintDark", .010, 3)], [22.5+45*k for k in range(8)])
    ps += [turn([(0, 13.50), (.30, 13.50), (.30, 13.60), (.56, 13.61), (.56, 13.70), (.30, 13.71), (.30, 13.86), (0, 13.86)], "SteelRaw", .005, 40, closed=False), turn(rz(.56, .575, 13.625, 13.685), "PaintAccent", .002, 40)]+bcirc(10, .47, 13.70, 'Z', .018)+bcirc(24, 1.09, 13.85, '-Z', .017, 7.5)
    # lube skid, cable cabinet at the head of the riser, stubs for a service platform
    ps += pol(lube_skid(), 45)
    rs = []
    for i in range(3): x = (i-1)*.075; rs += [sweep(fillet([(x, -RSR, 9.0), (x, -RSR, 9.72), (x, -2.14, 10.85), (x, -2.14, 12.05), (x, -1.60, 12.40)], .16, 6), .027, "SteelGalv", 14)]
    for z, r in ((9.30, RSR), (11.05, 2.14), (11.70, 2.14)): rs += [box(.26, .012, .035, (0, -r+.034, z), "SteelGalv", .002), box(.26, .008, .035, (0, -r-.030, z), "SteelGalv", .002), *bolts([(x, -r-.034, z) for x in (-.038, .038)], '-Y', .007), box(.05, .30 if r > 2.5 else .20, .03, (0, -r+.04+(.15 if r > 2.5 else .10), z), "SteelGalv", .002)]
    ps += pol(rs, RSA)
    cb = [poly(rect(.62, .86, (0, 12.80), ch=.03), .26, 'Y', (0, -1.62, 0), "PaintGrey", .006, 3), poly(rect(.58, .82, (0, 12.80), ch=.03), .022, 'Y', (0, -1.644, 0), "PaintGrey", .005, 3), ptag("HV", .36, (0, -1.646, 12.98)), box(.020, .03, .11, (.235, -1.655, 12.72), "SteelRaw", .004), *[box(.10, .20, .06, (x, -1.40, z), "PaintDark", .006) for x in (-.18, .18) for z in (12.50, 13.05)], *[cyl(.036, .05, (x, -1.49, 13.23), 'Z', "Brass", .003, 6) for x in (-.16, 0, .16)], *[box(.10, .004, .012, (-.12+.12*i, -1.6455, 12.58), "SteelDark", .001) for i in range(3)]]
    ps += pol(cb, RSA)
    st = [poly([(-2.29, 9.16), (-2.29, 9.40), (-2.40, 9.40), (-2.84, 9.32), (-2.84, 9.20), (-2.60, 9.16)], .045, 'X', (-.0225, 0, 0), "PaintAccent", .007, 3), box(.20, .025, .19, (0, -2.85, 9.26), "PaintAccent", .005), *[bolt((x, -2.8625, 9.26+z), '-Y', .014) for x in (-.06, .06) for z in (-.055, .055)], box(.16, .020, .27, (0, -2.305, 9.285), "PaintAccent", .005)]
    ps += around(st, COL_A)
    # downcomers leave the bearing housing, arc outwards and drop past the drum
    dc = [lathe([(0, 0), (.24, 0), (.24, .06), (.20, .10), (DCr+.01, .14), (DCr+.01, .40), (0, .40)], (0, -1.80, 10.06), '-Y', "PaintGrey", .006, 32, 3)]+flange(DCr, (0, -2.26, 10.06), 'Y', n_bolts=12)+pipe([(0, -2.29, 10.06), (0, -DCR, 10.06), (0, -DCR, 9.0)], DCr, "SteelGalv", bend=1.5)
    dc += [tube(DCr+.012, DCr-.004, .055, (0, -DCR, 9.24), 'Z', "SteelDark", .003, 28), box(.05, .24, .045, (.10, -2.50, 9.267), "PaintDark", .005)]
    ps += around(dc, DCA)
    return export("SM_Sep_Head", lean(ps), col=cylcol(2.62, 9.0, 10.6)+cylcol(1.95, 10.6, 12.1)+[((0, 0, 12.8), (2.6, 2.2, 1.4)), ((0, 0, 13.75), (2.0, 2.0, .5)), pcol(1.95, 45, 12.6, (1.4, 1.3, 1.0))], ao_dist=.35)

# ------------------------------------------------------------------ DRIVE
def drive():
    """Vertical canned motor: finned frame, four water jackets, terminal boxes, fan cowl, cable crown with slip-ring turret."""
    ps = [turn([(.45, 14.0015), (1.15, 14.0015), (1.15, 14.11), (1.10, 14.13), (.45, 14.13)], "PaintDark", .007, 56)]+bcirc(24, 1.09, 14.12, 'Z', .017, 7.5)
    ps.append(turn([(.3, 14.13), (.90, 14.13), (1.03, 14.20), (1.03, 14.36), (.98, 14.41), (.87, 14.43), (.87, 16.27), (.98, 16.29), (1.03, 16.34), (1.03, 16.50), (.98, 16.55), (.3, 16.55)], "PaintBlue", .010, 64, seg=2))
    ps += bcirc(16, 1.03, 0, 'X', .014) if False else [q for k in range(16) for z in (14.28, 16.42) for q in pol([bolt((0, 0, 0), '-Y', .016)], 22.5*k, 1.03, z)]
    ps += [turn(rz(.86, 1.005, z-.02, z+.02), "PaintBlue", .005, 64) for z in (14.92, 15.80)]
    A0, A1 = RSA, RSA+180; J = [RSA+90*k+45 for k in range(4)]
    fin = [poly(rect(.13, 1.80, (-.93, 15.35), ch4=(0, 0, 0, 0)), .012, 'X', (-.006, 0, 0), "PaintBlue", .003, 1, slice=.45)]
    fa = [4.5*k for k in range(80) if all(abs((4.5*k-j+180) % 360-180) > 23 for j in J) and all(abs((4.5*k-j+180) % 360-180) > 17 for j in (A0, A1))]; ps += around(fin, fa)
    def jacket():            # dimpled water jacket with rolled edge, inlet below, outlet above
        o = [(1.045*math.sin(t*D2R), -1.045*math.cos(t*D2R)) for t in np.linspace(-20, 20, 11)]+[(.86*math.sin(t*D2R), -.86*math.cos(t*D2R)) for t in np.linspace(20, -20, 11)]
        q = [poly(o, 1.56, 'Z', (0, 0, 14.57), "PaintBlue", .014, 3, slice=.4)]
        N = 8; pts = []
        for j in range(N):
            zz = 14.72+(15.98-14.72)*j/(N-1); t0, t1 = (-16, 16) if j % 2 == 0 else (16, -16); pts += [(t0, zz), (t1, zz)]
        path = [Vector((0, -1.045, 14.66))]+[Vector((1.045*math.sin(t*D2R), -1.045*math.cos(t*D2R), z)) for (ta, za), (tb, zb) in zip(pts, pts[1:]) for u in ((0, .33, .66) if za == zb else (0,)) for t, z in ((ta+(tb-ta)*u, za+(zb-za)*u),)]+[Vector((1.045*math.sin(pts[-1][0]*D2R), -1.045*math.cos(pts[-1][0]*D2R), pts[-1][1]))]
        q.append(sweep(fillet(path[1:], .055, 4), .032, "PaintBlue", 10))
        for t in (-18.6, 18.6): q += pol([bolt((0, 0, z), '-Y', .010) for z in np.linspace(14.66, 16.04, 8)], 270+t, 1.043)
        for z, s in ((14.66, 1), (16.04, -1)):
            q += [cyl(.045, .05, (0, -1.03, z), '-Y', "PaintBlue", .004, 20)]+pipe([(0, -1.07, z), (0, -1.20, z), (0, -1.20, z-s*.36 if s > 0 else z+.30)], .026, "Stainless", weld=False)+[cyl(.040, .03, (0, -1.10, z), '-Y', "Brass", .003, 6)]
        return q
    ps += around(jacket(), J)
    for z in (14.30, 16.34): ps += [sweep(arc(1.20, 0, 360, z, 4), .034, "PaintBlue", 12, caps=False)]+around([box(.05, .16, .04, (0, -1.10, z), "PaintDark", .005), tube(.045, .033, .04, (0, -1.20, z), 'X', "SteelDark", .003, 16).move(-.02, 0, 0)], [RSA+45*k+22 for k in range(8)])
    ps += pol(pipe([(0, -1.20, 14.30), (0, -1.36, 14.30), (0, -1.36, 13.70), (0, -1.02, 13.70)], .034, "PaintBlue")+flange(.034, (0, -1.36, 14.02), 'Z', n_bolts=6), 262)      # cooling supply / return into the lantern
    ps += pol(pipe([(0, -1.20, 16.34), (0, -1.40, 16.34), (0, -1.40, 13.66), (0, -1.02, 13.66)], .034, "PaintBlue")+flange(.034, (0, -1.40, 15.1), 'Z', n_bolts=6)+[box(.05, .36, .04, (0, -1.22, z), "PaintDark", .005) for z in (14.92, 15.80)], 278)
    # terminal boxes
    def tbox(main):
        w, h, d, y = (.86, .92, .40, -1.42) if main else (.62, .70, .32, -1.34); z = 15.30
        q = [box(w*.5, .54, h*.5, (0, -1.08, z), "PaintDark", .010), poly(rect(w, h, (0, z), ch=.04), d, 'Y', (0, y, 0), "PaintGrey", .010, 3), poly(rect(w-.05, h-.05, (0, z), ch=.04), .005, 'Y', (0, y-.005, 0), "Rubber", 0), poly(rect(w-.02, h-.02, (0, z), ch=.04), .030, 'Y', (0, y-.035, 0), "PaintGrey", .006, 3), poly(rect(w-.24, h-.26, (0, z), ch=.04), .012, 'Y', (0, y-.047, 0), "PaintGrey", .005)]
        q += [bolt((sx*(w/2-.045), y-.035, z+sz*(h/2-.045)), '-Y', .014) for sx in (-1, 0, 1) for sz in (-1, 0, 1) if sx or sz]+[ptag("HV", w*.6, (0, y-.048, z+.08)), box(w+.06, d+.08, .018, (0, y+d/2-.02, z+h/2+.012), "PaintGrey", .004)]
        n = 5 if main else 3
        for i in range(n): x = (i-(n-1)/2)*.15; q += [cyl(.050, .05, (x, y+d*.45, z+h/2+.02), 'Z', "Brass", .004, 8), cyl(.040, .05, (x, y+d*.45, z+h/2+.07), 'Z', "PlasticBlack", .006, 14)]
        if main:
            for x in (-.16, 0, .16): q += [cyl(.045, .05, (x, y+d*.5, z-h/2), '-Z', "Brass", .003, 8), hose([(x, y+d*.5, z-h/2-.04), (x*1.05, y+d*.5-.03, 14.45), (x*1.1, -1.50, 13.85), (x, -1.49, 13.50), (x, -1.49, 13.27)], .038, n=10)]
            q += [q2 for x in (-.28, .28) for q2 in (box(.05, .60, .05, (x, -1.10, z-h/2+.06), "PaintDark", .005),)]
        return q
    ps += pol(tbox(True), A0)+pol(tbox(False), A1)
    # fan cowl with slotted intake, dome
    ps.append(turn([(.3, 16.55), (.96, 16.55), (.96, 16.92), (.3, 16.92)], "PlasticBlack", 0, 48)); ps.append(turn([(.5, 16.55), (1.09, 16.55), (1.11, 16.58), (1.11, 16.63), (.5, 16.63)], "PaintDark", .006, 64)); ps.append(turn([(.0, 17.06), (.0, 16.86), (1.11, 16.86), (1.11, 16.92), (1.04, 16.98), (.55, 17.05), (.40, 17.06)], "PaintDark", .008, 64, closed=False))
    ps += around([box(.050, .12, .26, (0, -1.03, 16.745), "PaintDark", .004, slice=9)], [6*k for k in range(60)]); ps.append(turn(rz(1.055, 1.10, 16.735, 16.755), "PaintDark", .003, 64))
    # crown: turret, gland ring, claw arms and rolled ring over which the cables hang
    ps.append(turn([(0, 17.04), (.42, 17.04), (.42, 17.08), (.33, 17.10), (.33, 17.30), (.36, 17.31), (.36, 17.36), (.28, 17.40), (0, 17.42)], "PaintGrey", .008, 40, seg=2, closed=False)); ps += bcirc(12, .385, 17.08, 'Z', .013)
    ps += [cyl(.05, .035, (0, 0, 17.42), 'Z', "SteelDark", .005, 20), cyl(.034, .03, (0, 0, 17.455), 'Z', "EmisRed", .006, 18)]
    claw = [poly([(-.92, 16.96), (-1.08, 16.93), (-1.30, 17.10), (-1.36, 17.26), (-1.36, 17.36), (-1.29, 17.36), (-1.27, 17.27), (-1.20, 17.15), (-1.06, 17.04), (-.92, 17.04)], .06, 'X', (-.03, 0, 0), "PaintAccent", .009, 3), box(.12, .20, .02, (0, -.98, 16.985), "PaintAccent", .004).rot(x=-8, about=(0, -.98, 16.985)), bolt((0, -.94, 17.04), 'Z', .018)]
    ps += around(claw, [RSA+45*k+22.5 for k in range(8)]); ps.append(sweep(arc(1.325, 0, 360, 17.37, 4), .030, "PaintAccent", 12, caps=False))
    def crown(a0, a1, x1, y1, zend, r):       # cable from turret gland a0 over the ring to a box gland at local (x1, y1)
        e = Vector((x1, y1, 0)); e.rotate(Euler((0, 0, (a1+90)*D2R))); m = a0+((math.degrees(math.atan2(e.y, e.x))-a0+180) % 360-180); am = a0+(m-a0)*.55
        p = [rp(.33, a0, 17.20), rp(.42, a0, 17.215), rp(.78, a0+(am-a0)*.4, 17.33+R(-.03, .03)), rp(1.325, am, 17.40+r+.003), rp(1.50+R(-.04, .04), am+(m-am)*.35, 17.16+R(-.05, .05)), rp(1.50+R(-.04, .04), am+(m-am)*.8, 16.62+R(-.10, .08)), (e.x*1.07, e.y*1.07, zend+.42), (e.x, e.y, zend+.10), (e.x, e.y, zend)]
        return [sweep(curve(p, 7), r, "Rubber", 10), cyl(.042, .05, (0, 0, 0), '-Y', "Brass", .003, 8).move(0, -.32, 17.20).rot(z=a0+90)]
    for i in range(5): ps += crown(A0-34+17*i, A0, (i-2)*.15, -1.42+.40*.45, 15.30+.46+.10, .030)
    for i in range(3): ps += crown(A1-24+24*i, A1, (i-1)*.15, -1.34+.32*.45, 15.30+.35+.10, .028)
    # four instrument leads over the ring to sockets on the upper bell
    for a, s in ((RSA+70, 1), (RSA+112, 1), (RSA-66, -1), (RSA-104, -1)):
        ps += [sweep(curve([rp(.33, a, 17.20), rp(.45, a, 17.22), rp(.85, a+4*s, 17.34), rp(1.325, a+12*s, 17.425), rp(1.47, a+15*s, 17.20), rp(1.43, a+17*s, 16.80), rp(1.27, a+18*s, 16.50), rp(1.12, a+18*s, 16.43), rp(1.05, a+18*s, 16.425)], 6), .024, "Rubber", 10), cyl(.036, .05, (0, 0, 0), '-Y', "Brass", .003, 8).move(0, -.32, 17.20).rot(z=a+90)]
        ps += pol([box(.13, .06, .11, (0, -1.045, 16.425), "PaintDark", .006), cyl(.040, .05, (0, -1.07, 16.425), '-Y', "Brass", .003, 8), cyl(.032, .05, (0, -1.115, 16.427), '-Y', "PlasticBlack", .004, 12)], a+18*s)
    ps += pol([ptag("C01", .50, (0, -.055, 15.32)), box(.36, .06, .10, (0, -.025, 15.32), "PaintDark", .004)], J[1]+0, 1.045, 0)
    # lifting eyes on the upper bell
    ps += around([box(.12, .09, .05, (0, -1.05, 16.53), "PaintBlue", .008), sweep([(.055*math.cos(t), -1.06, 16.60+.055*math.sin(t)) for t in np.linspace(-.5, math.pi+.5, 13)], .014, "SteelRaw", 8)], [J[0], J[2]])
    return export("SM_Sep_Drive", lean(ps), col=cylcol(1.15, 14.0, 17.0, 4)+[pcol(1.3, A0, 15.3, (.9, .5, 1.0)), pcol(1.25, A1, 15.3, (.65, .45, .8))], ao_dist=.3)

# ------------------------------------------------------------------ ARC PIPE
def arc_path(ze=6.7):
    """centre line (radius, z): horizontal off the head, long bend, 45 deg run, reverse bend, horizontal into the wall"""
    P = [(2.4, 11.5), (2.70, 11.5)]; s = math.pi/4; R1, R2 = 7.0, 2.0
    P += [(2.70+R1*math.sin(t), 11.5-R1*(1-math.cos(t))) for t in np.linspace(0, s, 25)[1:]]; x, z = P[-1]; drop = z-(ze+R2*(1-math.cos(s)))
    x, z = x+drop, z-drop; P.append((x, z)); P += [(x+R2*(math.sin(s)-math.sin(s-t)), z-R2*(math.cos(s-t)-math.cos(s))) for t in np.linspace(0, s, 11)[1:]]; P.append((12.4, ze)); return P
def arcpipe(ze=6.7, name="SM_Sep_ArcPipe", pl=1.00, path=None):
    """DN400 transfer line from the head nozzle to the wall, authored along +X in world position."""
    r = .203; P = [Vector((x, 0, z)) for x, z in (path or arc_path(ze))]; ps = [sweep(P, r, "SteelGalv", 36)]; L = [0]
    for a, b in zip(P, P[1:]): L.append(L[-1]+(b-a).length)
    def at(d):
        i = max(0, min(len(P)-2, next((k for k in range(len(L)-1) if L[k+1] >= d), len(P)-2))); t = (d-L[i])/(L[i+1]-L[i]); return P[i].lerp(P[i+1], t), (P[i+1]-P[i]).normalized()
    def put(q, d, roll=0):      # local +Z = flow direction, local +Y = up side of the pipe
        c, dr = at(d); y = Vector((0, 1, 0)); up = dr.cross(y)*-1 if dr.cross(y).z < 0 else dr.cross(y); M = Matrix((( -y).cross(up)*0+up.cross(dr), up, dr)).transposed().to_4x4()
        for p in flat(q): p.M = Matrix.Translation(c) @ M @ Matrix.Rotation(roll*D2R, 4, 'Z') @ p.M
        return flat(q)
    f0 = flange(r, (0, 0, 0), 'Z', n_bolts=16, pair=False); ps += put(f0, 0)+put([lathe([(r*.96, -.002), (r+.09, -.002), (r+.09, .001), (r*.96, .001), (r*.96, -.002)], (0, 0, 0), 'Z', "Rubber", 0, 32)], 0)
    T = L[-1]
    for d in (q for q in (3.05, 6.35, 9.35) if q < T-.5): ps += put(flange(r, (0, 0, 0), 'Z', n_bolts=16), d)
    for d in (q for q in (.62, 1.45, 2.25, 3.85, 4.65, 5.5, 7.2, 8.1, 8.75) if q < T-.4): ps += put([lathe([(r*.98, -.010), (r+.0045, -.004), (r+.0045, .004), (r*.98, .010), (r*.98, -.010)], (0, 0, 0), 'Z', "SteelGalv", 0, 32)], d)        # girth welds between spools
    for d in (1.0, 5.9): ps += put([tube(r+.004, r-.01, .20, (0, 0, -.10), 'Z', "PaintGreen", .001, 36), tube(r+.0042, r-.01, .03, (0, 0, .13), 'Z', "PaintWhite", .001, 36), tube(r+.0042, r-.01, .03, (0, 0, -.16), 'Z', "PaintWhite", .001, 36)], d)
    # insulated middle spool: quilted jackets with straps, one jacket slipped open at its seam
    from mathutils import noise
    def jacket(d0, d1, open_=False):
        cu, cv, sub = 8, max(2, round((d1-d0)/.20)), 6; nu, nv = cu*sub, cv*sub; o = Vector((R(0, 50), R(0, 50), 0)); am = [[R(.6, 1.2) for _ in range(cv)] for _ in range(cu)]; g = 24 if open_ else 3; F = []
        for i in range(nu+1):
            row = []
            for j in range(nv+1):
                c, dr = at(d0+(d1-d0)*j/nv); y = Vector((0, 1, 0)); up = dr.cross(y); up = -up if up.z < 0 else up; a = (-90+g+(360-2*g)*i/nu)*D2R; u, v = i/sub, j/sub; ci, cj = min(cu-1, int(u)), min(cv-1, int(v)); fu, fv = u-ci, v-cj
                s = (min(1, 3*min(fu, 1-fu))*min(1, 3*min(fv, 1-fv)))**.5; e = j in (0, nv) or (i in (0, nu) and not open_)
                rr = r-.002 if e else r+.024+.019*am[ci][cj]*s+(noise.fractal(Vector((i*.55, j*.35, 0))+o, .8, 2, 3)*.005)*(.4+s)+(.05*(1-min(i, nu-i)/4) if open_ and min(i, nu-i) < 4 else 0); n = y*math.cos(a)+up*math.sin(a); row.append(c+n*rr)
            F.append(row)
        q = _sheet(lambda i, j: F[i][j], nu, nv, 2*math.pi*r/nu, (d1-d0)/nv, "Foil")
        if (F[1][1]-F[0][1]).cross(F[0][2]-F[0][1]).dot(F[0][1]-at(d0)[0]) < 0: q.me.flip_normals()
        return [q]
    js = [(3.20, 4.12), (4.14, 5.08), (5.10, 5.60)]
    for k, (a, b) in enumerate(js):
        ps += jacket(a, b, k == 1)
        for d in (a+.03, (a+b)/2, b-.03): ps += put([tube(r+.031, r+.018, .022, (0, 0, -.011), 'Z', "SteelRaw", .001, 32), box(.05, .03, .035, (0, -(r+.034), 0), "SteelDark", .003)], d, 30*k)
    # vent at the high point, drain ahead of the wall, thermowell
    ps += put([cyl(.040, .07, (0, r-.01, 0), 'Y', "SteelGalv", .004, 16), poly(circle(.045, n=8), .08, 'Y', (0, r+.06, 0), "Brass", .005), cyl(.016, .06, (0, r+.14, 0), 'Y', "Brass", .002, 6), box(.012, .014, .14, (.045, r+.10, .05), "PaintRed", .003)], .42)
    ps += put([lathe([(0, 0), (.05, 0), (.05, .03), (.028, .05), (.028, .09), (0, .09)], (r-.01, 0, 0), 'X', "SteelRaw", .003, 20), cyl(.045, .075, (r+.08, 0, 0), 'X', "PaintBlue", .006, 20), hose([(r+.12, -.045, 0), (r+.12, -.12, .02), (r+.09, -.20, .10), (r+.04, -.16, .30), (r+.012, -.06, .50)], .010)], 2.75)
    # expansion bellows before the wall
    bl = [(r*.97, -.16)]+[(r+(.055 if i % 2 else .012), -.16+.02*i) for i in range(1, 16)]+[(r*.97, .16)]; ps += put([_lathe0(bl+[bl[0]], (0, 0, 0), 'Z', "Stainless", .003, 36, 1, 9), *[tube(r+.075, r-.004, .024, (0, 0, z), 'Z', "SteelDark", .003, 36) for z in (-.20, .176)], *[cyl(.013, .46, (((r+.055)*math.cos(t)), (r+.055)*math.sin(t), -.23), 'Z', "SteelRaw", .001, 10) for t in (.785, 2.356, 3.927, 5.498)], *[bolt(((r+.055)*math.cos(t), (r+.055)*math.sin(t), z), a, .020) for t in (.785, 2.356, 3.927, 5.498) for z, a in ((.20, 'Z'), (-.20, '-Z'))]], T-.98)
    if path:                                             # riser: collar and hanger rods under the roof deck
        x1, z1 = path[-1]; ps += [tube(r+.16, r+.004, .05, (x1, 0, z1-.10), 'Z', "PaintDark", .006, 40), tube(r+.07, r-.004, .10, (x1, 0, z1-.20), 'Z', "SteelRaw", .004, 36), tube(r+.035, r+.002, .09, (x1, 0, z1-2.05), 'Z', "PaintAccent", .004, 36)]+[bolt((x1+(r+.11)*math.cos(t), (r+.11)*math.sin(t), z1-.10), '-Z', .016) for t in np.linspace(0, 2*math.pi, 8, endpoint=False)]
        ps += [cyl(.011, 1.95, (x1+sx*(r+.06), sy*.10, z1-2.0), 'Z', "SteelRaw", .001, 10) for sx in (-1, 1) for sy in (-1, 1)]
    else:
        # wall plate, sleeve, and a knee bracket carrying the horizontal run
        ps += [poly(rect(pl, pl, (0, ze), ch=.16*pl), .035, 'X', (12.365, 0, 0), "PaintDark", .006), tube(r+.075, r-.004, .06, (12.31, 0, ze), 'X', "SteelRaw", .004, 36), tube(r+.02, r-.004, .16, (12.36, 0, ze), 'X', "SteelDark", 0, 24), poly(rect(.34, 1.15, (0, ze-0.680), ch=.05), .03, 'X', (12.37, 0, 0), "PaintDark", .006)]
        ps += [q for sy in (-1, 1) for sz in (-1, 1) for q in stud((12.365, sy*.40*pl, ze+sz*.28*pl), .024, .06, '-X')+stud((12.365, sy*.28*pl, ze+sz*.40*pl), .024, .06, '-X')]
        ps += [poly([(12.38, ze-0.260), (11.62, ze-0.260), (11.62, ze-0.330), (11.70, ze-0.370), (12.30, ze-1.080), (12.38, ze-1.140)], .05, 'Y', (0, y-.025, 0), "PaintAccent", .008, 3) for y in (-.11, .11)]+[box(.30, .34, .020, (11.79, 0, ze-0.248), "PaintAccent", .005)]
        ps += [poly([(-.17, ze-0.240), (.17, ze-0.240), (.17, ze-0.140), (.14, ze-0.080)]+[((r+.004)*math.cos(t), ze+(r+.004)*math.sin(t)) for t in np.linspace(-.45, -math.pi+.45, 13)]+[(-.14, ze-0.080), (-.17, ze-0.140)], .14, 'X', (11.72, 0, 0), "PaintDark", .005), sweep([(11.79, (r+.009)*math.cos(t), ze+(r+.009)*math.sin(t)) for t in np.linspace(-.5, math.pi+.5, 25)], .009, "SteelRaw", 8)]
        ps += [bolt((12.37, y, z), '-X', .020) for y in (-.12, .12) for z in (ze-1.15, ze-.80, ze-.50)]
    c = []
    for a, b in zip((0, 2.9, 5.7, 8.6)[:len([1 for q in (0, 2.9, 5.7, 8.6) if q < T-.3])], [q for q in (2.9, 5.7, 8.6) if q < T-.3]+[T]): p, q = at(a)[0], at(b)[0]; m = (p+q)/2; c.append((m[:], ((q-p).length, .5, .5), (0, math.degrees(math.atan2(p.z-q.z, q.x-p.x)), 0)))
    return export(name, lean(ps), col=c, ao_dist=.3)
def arcpipe_up():
    """Vent riser on the east nozzle: the stair to the control room stays clear and the window keeps its view."""
    return arcpipe(name="SM_Sep_ArcPipeUp", path=[(2.4, 11.5), (4.6, 11.5)]+[(4.6+1.0*math.sin(t), 11.5+1.0*(1-math.cos(t))) for t in np.linspace(0, math.pi/2, 13)[1:]]+[(5.6, 18.05)])

# ------------------------------------------------------------------ RING WALKWAY
def lugs(inside, x0, x1, y0, y1, z, wear, L=.029, W=.0108, h=.0017, pitch=.034, mat="PaintDark"):
    """Raised tear drops of a chequer plate, alternating at +-45 degrees, true size. inside(x, y): lug allowed there; wear(x, y): 0 fresh paint .. 1 bare and worn low."""
    o = [(1, 0), (.60, .64), (0, 1), (-.60, .64), (-1, 0), (-.60, -.64), (0, -1), (.60, -.64)]; V, F, K = [], [], []; s = math.sqrt(.5)
    for i in range(int((x1-x0)/pitch)+1):
        for j in range(int((y1-y0)/pitch)+1):
            x, y = x0+(i+.5)*pitch, y0+(j+.5)*pitch
            if not inside(x, y): continue
            w = max(0, min(1, wear(x, y)+R(-.12, .12))); u = (s, s) if (i+j) % 2 else (s, -s); v = (-u[1], u[0]); n = len(V)
            for a, b, c, d in ((1, 1, -.0010, .30+.2*w), (.70, .52, h*(1-.35*w), .34+.62*w)):
                for p, q in o: V.append((x+u[0]*p*a*L/2+v[0]*q*b*W/2, y+u[1]*p*a*L/2+v[1]*q*b*W/2, z+c)); K.append(d)
            F += [(n+k, n+(k+1) % 8, n+8+(k+1) % 8, n+8+k) for k in range(8)]+[tuple(range(n+8, n+16))]
    me = bpy.data.meshes.new("lugs"); me.from_pydata(V, [], F); me.update(); K = np.array(K, np.float32); VWEAR[me.name] = lambda c, q, K=K: K; return Part(me, mat, 0, raw=True, smooth=60)
def frame(parts, c, d):
    """Local frame of an inclined member: local Z runs along d from the point c, X stays tangential, Y points up and inward."""
    z = Vector(d).normalized(); x = Vector((1, 0, 0)); y = z.cross(x); M = Matrix((x, y, z)).transposed().to_4x4(); M.translation = Vector(c)
    for p in flat(parts): p.M = M @ p.M
    return flat(parts)
FP = 2.69                       # radius of the brace foot plates: 27 cm in front of the bearing girdle, so they stand in front of the scale (up to 30 cm thick there)
def footplate(w, h, z, bx, bz, r, stool, m="PaintDark"):
    """Foot plate on a fabricated stool that reaches through the scale to the bearing girdle (face at 2.42). bx, bz: bolt pattern; stool = (half width, z of its lower rear edge)."""
    sx, zb = stool; z0, z1 = z-h/2, z+h/2
    ps = [poly(rect(w, h, (0, z), ch=min(w, h)*.13), .030, 'Y', (0, -FP, 0), m, .006)]+[bolt((s_*bx, -FP, q), '-Y', r) for s_ in (-1, 1) for q in bz]
    ps += [box(sx*2+.06, .022, .24, (0, -2.431, 2.53), m, .005)]+[poly([(-2.43, zb), (-2.43, 2.635), (-FP+.02, z1-.05), (-FP+.02, z0+.03)], .016, 'X', (s_*sx-.008, 0, 0), m, .004) for s_ in (-1, 1)]
    ps += [poly([(-2.43, zb), (-2.43, zb+.014), (-FP+.02, z0+.044), (-FP+.02, z0+.03)], sx*2, 'X', (-sx, 0, 0), m, .003), poly([(-2.43, 2.621), (-2.43, 2.635), (-FP+.02, z1-.05), (-FP+.02, z1-.064)], sx*2, 'X', (-sx, 0, 0), m, .003)]
    return ps
def shoe():
    """Seat of an ochre knee brace: fabricated box horn on a bolted foot plate. The plate reaches past the horn on all sides, so the load path and the bolts can be read from the floor."""
    d = Vector((0, -.7655, .6434)); C = Vector((0, -2.985, 2.914)); m = "PaintDark"; f = lambda t, n: (-(-C.y+.7655*t-.6434*n), C.z+.6434*t+.7655*n)      # (along, across) -> (y, z)
    y = -FP+.006; ps = footplate(.35, .54, 2.515, .134, (2.295, 2.445, 2.585, 2.735), .0195, (.115, 2.44))
    o = [(y, 2.395), (y, 2.700), f(-.24, .120), f(-.026, .120), f(-.026, -.120), f(-.20, -.120), (-2.785, 2.395)]
    ps += [poly(o, .020, 'X', (s*.066-.010, 0, 0), m, .004) for s in (-1, 1)]
    ps += [poly([(y, 2.700), f(-.24, .120), f(-.026, .120), f(-.026, .134), f(-.245, .134), (y, 2.722)], .165, 'X', (-.0825, 0, 0), m, .003), poly([(-2.785, 2.395), f(-.20, -.120), f(-.026, -.120), f(-.026, -.134), f(-.205, -.134), (-2.792, 2.380), (y, 2.380), (y, 2.395)], .165, 'X', (-.0825, 0, 0), m, .003)]
    ps += [poly([(y, 2.275), (y, 2.384), (-2.775, 2.384), (-2.760, 2.350)], .016, 'X', (-.008, 0, 0), m, .003)]      # toe rib under the horn
    ps += frame([poly(rect(.25, .305, ch=.03), .026, 'Z', (0, 0, -.026), m, .005), poly(rect(.235, .285, ch=.028), .024, 'Z', (0, 0, .001), "PaintAccent", .005)], C, d)      # seat plate, brace end plate
    ps += frame([q for sx in (-1, 1) for y_ in (-.105, 0, .105) for q in stud((sx*.088, y_, .025), .019, .050)+[bolt((sx*.088, y_, -.026), '-Z', .019)]], C, d)
    ps += frame([poly([(s*.040, .020), (s*.112, .020), (s*.112, .040), (s*.058, .165), (s*.040, .165)][::s], .014, 'Y', (0, y_-.007, 0), "PaintAccent", .003) for s in (-1, 1) for y_ in (-.052, .052)], C, d)
    # welds: cheeks and toe to the foot plate, brace to its end plate
    ps += [weld((s*.079, -FP-.001, 2.40), (s*.079, -FP-.001, 2.695), .006, m) for s in (-1, 1)]+[weld((-.078, -FP-.001, 2.379), (.078, -FP-.001, 2.379), .006, m)]+frame([weld((s*.044, -.115, .027), (s*.044, .115, .027), .006, "PaintAccent") for s in (-1, 1)], C, d)
    return ps, f
def railplate(name, y, zt, zm):
    """Warning plate hung on the outer rail (centre line y, top rail zt, mid rail zm): two flat straps hook over the top rail, are pinched below it and tied to the mid rail with U-bolts; the plate is bolted to the straps, nuts on the walkway side."""
    ps = []; t = np.linspace(math.pi, 0, 11); L = zt-zm+.040
    hook = [(y-.0290, zt-L), (y-.0290, zt)]+[(y+.0290*math.cos(a), zt+.0290*math.sin(a)) for a in t[1:-1]]+[(y+.0290, zt), (y+.0290, zt-.056), (y+.0246, zt-.056), (y+.0246, zt)]+[(y+.0246*math.cos(a), zt+.0246*math.sin(a)) for a in t[::-1][1:-1]]+[(y-.0246, zt), (y-.0246, zt-L)]
    zc = zt-.300
    for x in (-.165, .165):
        ps += [poly(hook, .032, 'X', (x-.016, 0, 0), "PaintDark", .0008, 1), cyl(.0065, .050, (x, y-.025, zt-.041), 'Y', "SteelDark", 0, 8), bolt((x, y+.0290, zt-.041), 'Y', .0085), bolt((x, y-.0290, zt-.041), '-Y', .0085)]
        a = np.linspace(math.pi/2, -math.pi/2, 9); ps += [sweep([(x, y-.040, zm+.0215)]+[(x, y+.0215*math.cos(q), zm+.0215*math.sin(q)) for q in a]+[(x, y-.040, zm-.0215)], .0038, "SteelGalv", 6), box(.032, .010, .022, (x, y-.0205, zm), "Rubber", .001)]+[bolt((x, y-.0290, zm+s*.0215), '-Y', .0072) for s in (-1, 1)]
        ps += [q for s in (-1, 1) for q in (bolt((x, y-.0326, zc+s*.0735), '-Y', .0085), bolt((x, y-.0246, zc+s*.0735), 'Y', .0085))]
    return ps+[poly(rect(.50, .190, (0, zc), ch=.018), .0034, 'Y', (0, y-.0326, 0), "PaintAccent", .0008, 1, slice=.07), ptag(name, .42, (0, y-.0326, zc))]
def clevis(s=1):
    """Forked rod end in the member frame: pin axis X at the origin, member along +Z."""
    c = [(-.052, -.02)]+[(.052*math.cos(t), .052*math.sin(t)) for t in np.linspace(math.pi*1.12, math.pi*1.88, 9)]+[(.052, -.02), (.052, .085), (.030, .115), (-.030, .115), (-.052, .085)]
    ps = [poly(c, .016, 'X', (x-.008, 0, 0), "SteelDark", .004, 3) for x in (-.034, .034)]+[poly(rect(.084, .100, ch=.018), .050, 'Z', (0, 0, .080), "SteelDark", .006, 3), lathe([(0, .125), (.044, .125), (.052, .135), (.052, .165), (.045, .180), (0, .180)], mat="SteelDark", bv=.004, n=28)]
    ps += [cyl(.0215, .118, (-.057, 0, 0), 'X', "SteelRaw", .003, 24), cyl(.034, .012, (.042, 0, 0), 'X', "SteelRaw", .003, 24), cyl(.032, .005, (-.047, 0, 0), 'X', "SteelRaw", .001, 24), sweep([(-.0525, 0, .034), (-.0525, 0, -.030), (-.0525, .010, -.040)], .0035, "SteelRaw", 6)]
    return ps
def corner_post():
    """Post on the edge channel of the adjoining catwalk; its cast nodes swallow the rail ends of both (same pattern as SM_Rail_Post)."""
    m = "PaintDark"; ps = [cyl(.027, 1.05, (0, 0, .01), 'Z', m, .001, 24), poly(rect(.084, .084, ch=.014), .018, 'Z', (0, 0, 0), m, .004), lathe([(.026, 0), (.036, 0), (.036, .02), (.029, .055), (.026, .055), (.026, 0)], (0, 0, .016), mat=m, bv=.002, n=24)]+[bolt((x, y, .018), 'Z', .0065) for x in (-.031, .031) for y in (-.031, .031)]
    for h, z, w, r in ((.104, 1.074, .122, .0075), (.066, .560, .108, .006)): ps += [poly(rect(w, w, ch=w*.20), h, 'Z', (0, 0, z-h/2), "PaintAccent", h*.11, 3)]+[q for a in (45, 135, 225, 315) for q in rot([bolt((w*.5*1.131, 0, z), 'X', r)], z=a)]
    return ps+[lathe([(0, 0), (.040, 0), (.034, .010), (.014, .012), (0, .012)], (0, 0, 1.123), mat="PaintAccent", bv=.002, n=24)]+[lathe([(.026, 0), (.034, 0), (.034, .018), (.026, .018), (.026, 0)], (0, 0, z), mat=m, bv=.002, n=24) for z in (1.002, .505, .596)]
def walk():
    """Circular walkway, 16 straight-sided segments; flats 1.79 m wide face +-X so a 1.8 m catwalk butts on at x = +-4.5."""
    Z, AI, AO, T16 = 4.0, 2.90, 4.50, math.tan(math.pi/16); ps = []; VR = 1/math.cos(math.pi/16); gap = (0, 8)
    def trap(a0, a1, z0, h, mat, g=0.0, bv=.003): return poly([(-a0*T16+g, -a0), (a0*T16-g, -a0), (a1*T16-g, -a1), (-a1*T16+g, -a1)], h, 'Z', (0, 0, z0), mat, bv, slice=.6)
    def grate():
        q = []; y = AI+.030
        while y < AO-.02: hw = y*T16-.030; q.append(box(2*hw, .004, .030, (0, -y, Z-.015), "SteelGalv", .0006, 1, slice=9)); y += .034
        for i in range(-8, 9):
            x = i*.10; y0 = max(AI+.022, (abs(x)+.030)/T16)
            if y0 < AO-.10: q.append(box(.006, AO-.022-y0, .006, (x, -(y0+AO-.022)/2, Z-.004), "SteelGalv", .001, 1, slice=9))
        for s in (-1, 1): L = math.hypot(AO-AI-.044, (AO-AI-.044)*T16); q.append(box(.005, L, .034, (s*((AI+AO)/2*T16-.026), -(AI+AO)/2, Z-.017), "SteelGalv", .001, 1, slice=9).rot(z=s*11.25, about=(s*((AI+AO)/2*T16-.026), -(AI+AO)/2, 0)))
        for y in (AI+.020, AO-.020): q.append(box(2*(y*T16-.028), .005, .034, (0, -y, Z-.017), "SteelGalv", .001, 1, slice=9))
        q += [box(.05, .035, .004, (s*(y*T16-.055), -y, Z-.030), "SteelDark", .001, 1, slice=9) for s in (-1, 1) for y in (3.2, 4.2)]
        return q
    # edge channels, kick plates, gratings
    seg = [trap(AI, AI+.008, Z-.18, .18, "PaintDark"), trap(AI, AI+.070, Z-.18, .012, "PaintDark"), trap(AI, AI+.018, Z-.012, .012, "PaintDark"), trap(AO-.008, AO, Z-.18, .18, "PaintDark"), trap(AO-.075, AO, Z-.18, .012, "PaintDark"), trap(AO-.018, AO, Z-.012, .012, "PaintDark"),
           box(1.40, .06, .05, (0, -3.70, Z-.062), "PaintDark", .003), trap(AI+.020, AI+.027, Z-.034, .134, "PaintAccent")]
    g = grate(); solid = SOLID
    for k in range(16):
        a = 22.5*k; ps += pol(dup(seg), a)
        if k not in gap: ps += pol([trap(AO-.012, AO-.005, Z-.02, .12, "PaintAccent")], a)
        else:                     # landing edge: anti-slip nosing, splice plate and bolts for the adjoining catwalk
            ps += pol([box(1.62, .10, .006, (0, -4.445, Z-.003), "FloorPlate", .001), box(1.50, .014, .11, (0, -4.507+.014, Z-.095), "PaintDark", .003)]+bolt_line((-.70, -4.496, Z-.095), (.70, -4.496, Z-.095), 8, 'Y', .012), a)
        if k != solid: ps += pol(dup(g), a)
    # one replaced panel: chequer plate in a flat-bar rim (5 mm lip), button-head fixings on bare pads, two lifting slots; paint gone from the lugs on the walked line
    zp = Z-.0045; e0, e1 = AI+.020, AO-.020; fx = [(s*(y*T16-.066), -y) for s in (-1, 1) for y in (AI+.070, 3.32, 3.70, 4.08, AO-.070)]+[(x, -AO+.050) for x in (-.42, 0, .42)]+[(x, -AI-.052) for x in (-.22, .22)]; sl = [(s*.34, -3.70) for s in (-1, 1)]
    hw_ = lambda y: -y*T16-.034
    def room(x, y): return -y > e0+.022 and -y < e1-.022 and abs(x) < hw_(y)-.016 and all((x-a)**2+(y-b)**2 > .030**2 for a, b in fx) and all(abs(x-a) > .098 or abs(y-b) > .044 for a, b in sl)
    wk = lambda x, y: float(_walk(-y, x))
    pl = [poly([(-hw_(-e0), -e0), (hw_(-e0), -e0), (hw_(-e1), -e1), (-hw_(-e1), -e1)], .008, 'Z', (0, 0, zp-.008), "FloorRubber", .0008, 1, holes=[slot(.12, .036, c) for c in sl], slice=.065)]
    VWEAR[pl[0].me.name] = lambda c, q: np.maximum(q*.55, .30)
    pl += [lugs(room, -.90, .90, -AO, -AI, zp, wk)]
    rim = [box(2*(e*T16-.026), .010, .024, (0, -e, Z-.0115), "SteelGalv", .0015, 1, slice=9) for e in (e0+.002, e1-.002)]
    for s in (-1, 1): L = math.hypot(e1-e0, (e1-e0)*T16); rim.append(box(.010, L-.004, .024, (s*((AI+AO)/2*T16-.030), -(AI+AO)/2, Z-.0115), "SteelGalv", .0015, 1, slice=9).rot(z=s*11.25, about=(s*((AI+AO)/2*T16-.030), -(AI+AO)/2, 0)))
    pl += rim+[box(1.05 if y < 3.5 else 1.35, .05, .034, (0, -y, Z-.031), "PaintDark", .003) for y in (3.15, 3.70, 4.25)]
    pl += [q for x, y in fx for q in (lathe([(0, 0), (.019, 0), (.019, .0016), (.0135, .0018), (.0115, .0050), (.006, .0062), (0, .0062)], (x, y, zp), 'Z', "SteelRaw", 0, 18), cyl(.0042, .0004, (x, y, zp+.0062), 'Z', "PlasticBlack", 0, 6))]
    pl += [q for x, y in sl for q in (box(.150, .066, .004, (x, y, zp-.024), "PlasticBlack", 0), cyl(.007, .046, (x, y-.023, zp-.007), 'Y', "SteelRaw", 0, 12))]
    pl = pol(pl, solid*22.5)
    # radial beams at the vertices with bolted end plates on the column
    ro = AO*VR-.02; bm = [beam(ro-2.585, .14, .085, .007, .011, 'Y', (0, -(ro+2.585)/2, Z-.034-.07), "PaintDark", 'I'), box(.19, .022, .30, (0, -2.575, Z-.17), "PaintDark", .005)]+[bolt((sx*.07, -2.586, Z-.17+sz), '-Y', .016) for sx in (-1, 1) for sz in (-.115, 0, .115)]
    ps += around(bm, [11.25+22.5*k for k in range(16)])
    zb = Z-.174
    sh, f = shoe()
    knee = sh+[poly([f(.020, -.1195), f(.020, .1195), (-3.86, zb-.02), (-4.26, zb-.02), (-4.26, zb-.09), (-4.10, zb-.13)], .085, 'X', (-.0425, 0, 0), "PaintAccent", .010, 3), box(.17, .52, .020, (0, -4.02, zb-.010), "PaintAccent", .004)]+[bolt((sx*.06, -3.86-.32*i, zb-.020), '-Z', .014) for sx in (-1, 1) for i in (0, 1)]
    for s in (-1, 1): knee += [poly([(-3.62, 3.50), (-3.74, 3.44), (-4.10, zb-.13), (-4.22, zb-.06), (-3.90, zb-.05)], .014, 'X', (s*.0495-.007, 0, 0), "PaintDark", .004)]+[bolt((s*.0565, y, z), 'X' if s > 0 else '-X', .014) for y, z in ((-3.76, 3.53), (-3.95, 3.68))]
    ps += around(knee, [90*k+s*11.25 for k in range(4) for s in (-1, 1)])
    # round tie struts: single-plate horns on the girdle and under the beam, forked ends, pins
    p1, p2 = Vector((0, -2.98, 2.917)), Vector((0, -4.02, 3.700)); dv = (p2-p1).normalized(); ang = [math.radians(t) for t in np.linspace(-150, 60, 10)]
    horn = [(-FP+.006, 2.40), (-FP+.006, 2.68), (p1.y+.052*math.cos(math.radians(60)), p1.z+.052*math.sin(math.radians(60)))]+[(p1.y-.052*math.cos(t), p1.z+.052*math.sin(t)) for t in np.linspace(math.radians(100), math.radians(-60), 9)]
    stt = [*footplate(.19, .42, 2.54, .067, (2.385, 2.695), .0170, (.055, 2.45)), poly(horn, .030, 'X', (-.015, 0, 0), "PaintDark", .005), *[poly([(s*.012, 0), (s*.060, 0), (s*.012, -.062)], .012, 'Z', (0, -FP+.002, z), "PaintDark", .002) for s in (-1, 1) for z in (2.50, 2.60)], *[weld((s*.018, -FP-.002, 2.41), (s*.018, -FP-.002, 2.67), .005, "PaintDark") for s in (-1, 1)], tube(.050, .022, .044, (-.022, p1.y, p1.z), 'X', "PaintDark", .003, 28)]
    stt += frame(clevis(), p1, dv)+frame(clevis(), p2, -dv)+[sweep([p1+dv*.17, p2-dv*.17], .042, "PaintDark", 20)]
    stt += [box(.17, .30, .018, (0, -4.05, zb-.009), "PaintDark", .004), poly([(-3.93, zb-.017), (-4.13, zb-.017), (p2.y-.050, p2.z+.01)]+[(p2.y-.052*math.cos(t), p2.z+.052*math.sin(t)) for t in np.linspace(math.radians(-15), math.radians(-165), 9)]+[(p2.y+.050, p2.z+.01)], .030, 'X', (-.015, 0, 0), "PaintDark", .004), *[bolt((sx*.062, -4.05+sy*.115, zb-.018), '-Z', .013) for sx in (-1, 1) for sy in (-1, 1)]]
    ps += around(stt, [90*k+45+s*11.25 for k in range(4) for s in (-1, 1)])
    # outer rail: side-mounted cast stanchions, two runs with closed D-ends at the +-X landings
    ay = AO+.035; hw = AO*T16; NX, NY = ay*math.cos(math.pi/8)+(ay*T16-.0)*math.sin(math.pi/8)+.0216, .85      # node where the ring rail line meets the rail line of the adjoining catwalk
    post = [poly([(-AO-.002, Z-.165), (-AO-.030, Z-.165), (-AO-.058, Z-.10), (-AO-.058, Z+.06), (-ay-.016, Z+.20), (-ay-.016, Z+1.075), (-ay+.016, Z+1.075), (-ay+.016, Z+.20), (-AO-.010, Z+.05), (-AO-.002, Z+.0)], .040, 'X', (-.020, 0, 0), "PaintDark", .007, 3, slice=.5), box(.11, .012, .15, (0, -AO-.008, Z-.092), "PaintDark", .003)]+[bolt((sx*.038, -AO-.014, Z-.092+sz*.05), '-Y', .011) for sx in (-1, 1) for sz in (-1, 1)]+[tube(.031, .023, .050, (-.025, -ay, Z+1.10), 'X', "PaintDark", .003, 18), tube(.025, .017, .050, (-.025, -ay, Z+.56), 'X', "PaintDark", .003, 16)]
    def P(k, x, h): v = Vector((x, -ay, Z+h)); v.rotate(Euler((0, 0, (22.5*k+90)*D2R))); return v
    for s0 in (1, 9):
        ks = range(s0, s0+7); xe = hw-.10; V = lambda h: [Vector(rp(ay*VR, 22.5*k+11.25, Z+h)) for k in ks][:-1]
        E_ = [Vector((sx*NX, NY*(1 if s0 == 1 else -1), Z+1.072)) for sx in ((1, -1) if s0 == 1 else (-1, 1))]; dz = Vector((0, 0, -.512))
        ps.append(sweep([E_[0]]+fillet([P(ks[0], -xe+.085, 1.10), *V(1.10), P(ks[-1], xe-.085, 1.10)], .11, 7)+[E_[1]], .024, "PaintAccent", 18)); ps.append(sweep([E_[0]+dz]+fillet([P(ks[0], -xe+.085, .56), *V(.56), P(ks[-1], xe-.085, .56)], .08, 4)+[E_[1]+dz], .017, "PaintAccent", 14))
        for e in E_: ps += move(corner_post(), e.x, e.y, Z)
        for k in ks: ps += pol([dup(post, x) for x in (-.447, .447)], 22.5*k)
        ps += pol(dup(post, -xe+.085), 22.5*ks[0])+pol(dup(post, xe-.085), 22.5*ks[-1]); ps += [pol([tube(.030, .022, .09, (-.045, -ay, Z+1.10), 'X', "PaintAccent", .004, 18)], 22.5*k) for k in list(ks)[1::2]]
    # inner rail: rolled rings on short posts, one post per segment
    ri = 2.955; ps += [sweep(arc(ri, 0, 360, Z+1.10, 5), .022, "PaintAccent", 14, caps=False), sweep(arc(ri, 0, 360, Z+.56, 5), .016, "PaintAccent", 10, caps=False)]
    ip = [cyl(.020, 1.08, (0, -ri, Z), 'Z', "PaintDark", .002, 14), box(.10, .10, .012, (0, -ri, Z+.006), "PaintDark", .003), tube(.029, .021, .05, (-.025, -ri, Z+1.10), 'X', "PaintDark", .003, 16), tube(.023, .015, .05, (-.025, -ri, Z+.56), 'X', "PaintDark", .003, 14)]+[bolt((sx*.034, -ri+sy*.034, Z+.012), 'Z', .009) for sx in (-1, 1) for sy in (-1, 1)]
    ps += around(ip, [22.5*k for k in range(16)])
    # deluge ring under the deck with eight heads, fed from the landing side
    rr, zr = 3.55, zb-.085; ps.append(sweep(arc(rr, 0, 360, zr, 5), .030, "PaintRed", 14, caps=False))
    for k in range(16): ps += pol([sweep([(.0, -rr+.034*math.cos(t), zr+.034*math.sin(t)) for t in np.linspace(math.pi, 2*math.pi, 9)], .005, "SteelRaw", 6), *[cyl(.005, .10, (0, -rr+s*.034, zr), 'Z', "SteelRaw", 0, 6) for s in (-1, 1)]], 11.25+22.5*k)
    for k in range(8): ps += pol([cyl(.022, .05, (0, -rr, zr-.075), 'Z', "PaintRed", .003, 12), cyl(.012, .03, (0, -rr, zr-.10), 'Z', "Brass", .002, 6), cyl(.024, .004, (0, -rr, zr-.125), 'Z', "Brass", .001, 14), *[box(.003, .004, .03, (s*.014, -rr, zr-.112), "Brass", 0) for s in (-1, 1)]], 45*k+22.5)
    ps += pol(pipe([(0, -rr, zr), (0, -4.42, zr)], .030, "PaintRed", weld=False)+flange(.030, (0, -4.44, zr), 'Y', n_bolts=4)+[cyl(.060, .015, (0, -4.462, zr), '-Y', "PaintRed", .003, 18), poly(rect(.10, .08, ch=.02), .10, 'Z', (0, -4.10, zr-.05), "PaintRed", .008, 3)]+handwheel(.055, (0, -4.10, zr-.10), '-Z', "PaintRed", 4), 0)
    ps += pol(railplate("ROTATING", -ay, Z+1.10, Z+.56), 270)+pol(railplate("KEEP_CLEAR", -ay, Z+1.10, Z+.56), 90)
    co = []
    for k in range(16):
        a = 22.5*k; co.append(pcol((AI+AO)/2, a, Z-.09, (2*hw, AO-AI, .18)))
        if k not in gap: co.append(pcol(ay+.01, a, Z+.55, (2*hw+.02, .07, 1.14)))
        co.append(pcol(ri-.02, a, Z+.55, (2*(ri)*T16+.02, .06, 1.14)))
    return export("SM_Sep_Ring", lean(ps)+pl, col=co, ao_dist=.25)

# ------------------------------------------------------------------ main
if __name__ == "__main__":
    args = [a for a in (sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])]
    only = [a[3:] for a in args if a.startswith("pv=")]      # pv=ring_sign: render just the previews whose name contains this
    if only:
        _shot = shot
        def shot(n, *a, **k): return _shot(n, *a, **k) if any(q in n for q in only) else None
    flags = {a for a in args if not a.startswith(("SM_", "pv="))}; names = [a for a in args if a.startswith("SM_")]
    B = {k: v for k, v in {"SM_Sep_Base": globals().get("base"), "SM_Sep_Drum": globals().get("drum"), "SM_Sep_DrumGlass": globals().get("drum_glass"), "SM_Sep_Rotor": globals().get("rotor"),
         "SM_Sep_Head": globals().get("head"), "SM_Sep_Drive": globals().get("drive"), "SM_Sep_ArcPipe": globals().get("arcpipe"), "SM_Sep_ArcPipeUp": globals().get("arcpipe_up"), "SM_Sep_Ring": globals().get("walk")}.items() if v}
    O = {n: B[n]() for n in B if not names or n in names}
    if "far" in flags:
        for n, o in O.items():
            V = [v.co for v in o.data.vertices]; print(n, "highest", max(V, key=lambda c: c.z)[:], "lowest", min(V, key=lambda c: c.z)[:])
    for k, v in sorted(STATS.items(), key=lambda t: -t[1][1])[:70]: print("  ", v[1], "tris in", v[0], k)
    def lit(c, s, k=1.0): return [((c[0]+s*.7, c[1]-s, c[2]+s*.9), 60*s*s*k, (1, .95, .88), s*.5), ((c[0]-s, c[1]-s*.5, c[2]+s*.2), 26*s*s*k, (.65, .8, 1), s*.7), ((c[0], c[1]+s, c[2]+s), 40*s*s*k, (1, 1, 1), s*.5)]
    if "asm" in flags: flags.discard("noshot")
    if "SM_Sep_Base" in O and "noshot" not in flags and "asm" not in flags:
        o = [O["SM_Sep_Base"]]
        shot("separator_base", (3.9, -8.6, 2.6), (0, -.4, 1.75), o, 50, lights=lit((0, 0, 2), 6))
        shot("separator_base_back", (-3.6, 6.4, 1.6), (-1.6, 1.2, 1.5), o, 60, lights=lit((-2, 3, 2), 5)+lit((-2, 6, 2), 5))
        shot("separator_base_close", (.9, -5.0, 1.65), (.25, -2.2, 1.35), o, 62, lights=lit((0, -2, 1.5), 5))
        shot("separator_base_valve", (4.2, -4.6, 1.65), (2.2, -2.2, 1.3), o, 55, lights=lit((2, -2, 1.5), 5))
    if ("SM_Sep_Drum" in O or "SM_Sep_Rotor" in O) and "noshot" not in flags and "asm" not in flags:
        o = [O[n] for n in ("SM_Sep_Drum", "SM_Sep_Rotor") if n in O]
        shot("separator_drum", (3.6, -9.9, 7.2), (0, 0, 6.6), o, 46, lights=lit((0, 0, 7), 6)+[((0, 0, 8.4), 60, (1, .8, .6), .8)], floor=False)
        shot("separator_drum_close", (.5, -3.75, 5.65), (-.25, -1.6, 5.75), o, 80, lights=lit((0, -2, 6), 4)+[((0, -1.75, 7.9), 40, (1, .8, .6), .3)], floor=False)
        shot("separator_drum_front", (0, -4.35, 5.65), (0, -2.0, 5.35), o, 88, lights=lit((0, -2, 5.5), 4)+[((1.5, -4.5, 6.5), 60, (1, 1, 1), .8)], floor=False)
        if "SM_Sep_Rotor" in O: shot("separator_rotor_front", (4.1, -.35, 5.75), (0, 0, 6.25), [O["SM_Sep_Rotor"]], 46, lights=[((3.6, -.9, 7.9), 160, (1, .82, .62), .3), ((4.4, 1.6, 6.0), 90, (.9, .95, 1), .5)], floor=False)
        if "SM_Sep_Rotor" in O: shot("separator_rotor", (3.2, -5.6, 8.0), (0, 0, 6.6), [O["SM_Sep_Rotor"]], 50, lights=lit((0, 0, 7), 4), floor=False)
    if len(O) == 9 and "noshot" not in flags:       # assembled views with scale figures
        def inst(n, a=0):
            o = O[n].copy(); o.rotation_euler.z = a*D2R; bpy.context.scene.collection.objects.link(o); return o
        A = [O[n] for n in O if n not in ("SM_Sep_ArcPipe",)]+[inst("SM_Sep_ArcPipe", 90*k) for k in range(4)]; f = [figure(*rp(3.75, 300, 4.0)), figure(6.3, -6.6, 0), figure(*rp(3.55, 262, -1.0))]
        fl = build("fl", [poly(rect(30, 30), .3, 'Z', (0, 0, -.3), "Concrete", 0, holes=[circle(4.6, n=64)], slice=9), lathe([(0, -1.3), (4.7, -1.3), (4.7, -1.0), (0, -1.0)], (0, 0, 0), 'Z', "Concrete", 0, 48), tube(5.4, 4.6, .45, (0, 0, -.05), 'Z', "Concrete", .02, 64)], ao=False)
        L = [((0, 0, 24), 5200, (.80, .90, 1), 6), ((9, -9, 3), 420, (1, .72, .42), 1.2), ((-10, -7, 5), 520, (1, .80, .55), 2), ((10, 4, 13), 900, (.8, .9, 1), 3), ((-7, 9, 9), 700, (.75, .87, 1), 3), ((0, 0, 8.3), 90, (1, .72, .42), .8)]
        shot("separator_assembled", (9.5, -14.5, 1.7), (0, 0, 8.0), A+f+[fl], 70, (1000, 1400), lights=L, floor=False, ambient=.12)
        shot("separator_assembled_ring", (4.1, -1.0, 5.65), (-1.2, -2.2, 6.1), A+f[1:]+[fl], 82, lights=L+[((3.9, -2.6, 7.5), 60, (1, 1, 1), .5)], floor=False, ambient=.15)
        shot("separator_assembled_pool", (1.2, -4.35, .65), (-.9, -2.0, 1.3), A+[fl], 85, lights=L+[((2.5, -5, 3), 90, (1, .9, .8), .6)], floor=False, ambient=.15)
        shot("separator_assembled_high", (11.4, -3.6, 10.15), (0, 0, 10.6), A+f+[fl], 72, lights=L, floor=False, ambient=.12)
        for o in f+[fl]: bpy.data.objects.remove(o)
        for o in [o for o in bpy.context.scene.objects if o.name.startswith("SM_Sep_ArcPipe.")]: bpy.data.objects.remove(o)
    if "SM_Sep_Head" in O and "noshot" not in flags and "asm" not in flags:
        o = [O["SM_Sep_Head"]]
        shot("separator_head", (6.4, -7.4, 12.9), (0, 0, 11.45), o, 44, lights=lit((0, 0, 11.5), 6), floor=False)
        shot("separator_head_split", (1.75, -3.35, 10.85), (.05, -2.36, 11.32), o, 34, lights=lit((.3, -2.6, 11.3), 2)+[((1.6, -2.4, 11.9), 40, (1, 1, 1), .3)], floor=False)
        shot("separator_head_skid", (3.9, 2.6, 13.35), (1.1, 1.2, 12.45), o, 60, lights=lit((2, 2, 12.5), 4)+[((4, 4, 15), 700, (1, 1, 1), 2)], floor=False)
    if "SM_Sep_Drive" in O and "noshot" not in flags and "asm" not in flags:
        o = [O["SM_Sep_Drive"]]
        shot("separator_drive", (-5.6, -4.4, 16.3), (0, 0, 15.55), o, 42, lights=lit((0, 0, 15.5), 5), floor=False)
        shot("separator_drive_top", (-2.6, 2.2, 18.2), (-.3, .2, 16.6), o, 60, lights=lit((0, 0, 16.5), 4)+[((-3, 3, 19), 500, (1, 1, 1), 2)], floor=False)
    if "SM_Sep_ArcPipe" in O and "noshot" not in flags and "asm" not in flags:
        o = [O["SM_Sep_ArcPipe"]]
        shot("separator_arcpipe", (6.5, -11, 9.5), (7.4, 0, 9.1), o, 52, lights=lit((7.4, 0, 9), 8), floor=False)
        shot("separator_arcpipe_close", (10.2, -2.4, 7.6), (11.3, 0, 6.7), o, 62, lights=lit((11, 0, 7), 4), floor=False)
    if "SM_Sep_Ring" in O and "noshot" not in flags and "asm" not in flags:
        o = [O["SM_Sep_Ring"]]
        shot("separator_ring", (6.6, -7.4, 6.8), (0, 0, 3.6), o, 50, lights=lit((0, 0, 4), 7))
        shot("separator_ring_walk", (-3.6, 1.2, 5.65), (-1.8, 3.9, 4.35), o, 78, lights=lit((-2, 2, 4), 5)+[((-3, 2, 8), 500, (1, 1, 1), 1.5)])
        q = lambda r, a, z: rp(r, a, z)
        shot("separator_ring_sign", (.75, 5.75, 5.0), (0, 4.5, 4.83), o, 48, lights=lit((0, 5.0, 4.8), 2)+[((.8, 6, 5.8), 40, (1, 1, 1), .3)], floor=False)
        shot("separator_ring_sign_back", (.45, 3.55, 5.5), (0, 4.5, 4.80), o, 48, lights=lit((0, 4.2, 4.8), 2)+[((.4, 3.6, 5.9), 40, (1, 1, 1), .3)], floor=False)
        shot("separator_ring_foot", q(4.4, 292, .9), q(2.8, 281.25, 2.60), o, 40, lights=lit((1.0, -3.4, 2.4), 3), floor=False)
        shot("separator_ring_plate", q(3.35, 268, 5.35), q(3.75, 247.5, 4.0), o, 60, lights=lit((-1.5, -3.6, 4.6), 3)+[(q(4.2, 225, 5.2), 60, (1, .9, .8), .2)], floor=False)
        shot("separator_ring_plate_near", q(3.65, 254, 4.55), q(3.72, 247, 4.0), o, 45, lights=lit((-1.5, -3.6, 4.4), 2)+[(q(4.2, 235, 4.5), 30, (1, .9, .8), .1)], floor=False)
        shot("separator_ring_shoe", q(4.7, 296, 2.9), q(2.95, 281.25, 2.95), o, 40, lights=lit((1.2, -3.4, 3), 3), floor=False)
        shot("separator_ring_tie", q(4.6, 318, 2.8), q(3.05, 303.75, 3.0), o, 36, lights=lit((2.0, -3.0, 3), 3), floor=False)
        shot("separator_ring_node", (6.3, -2.0, 5.65), (4.5, -.85, 4.75), o, 45, lights=lit((4.6, -.9, 4.9), 3), floor=False)
        shot("separator_ring_under", (4.9, -4.6, 1.7), (2.2, -1.8, 3.6), o, 70, lights=lit((3, -3, 2), 5)+[((5, -5, 1), 300, (1, 1, 1), 1.5)], floor=False)
