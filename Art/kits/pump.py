"""Pump gallery kit (zone C). Hero: horizontal split-case booster pump, DN200 pipe kit, manifold, exchanger, gallery shell, stair.
Castings (pump casing, valve bodies, bearing housings) are fused from primitives with a voxel remesh so the fillets read as
foundry work; machined faces, studs and sheet metal are separate hard-surface parts.
Run: python Tools/bl.py Art/kits/pump.py [asset names | assembly | noshot]"""
import sys
from hs import *
from mathutils import noise
import hs
reset(23)
V3 = Vector

# ================================================================== local fixes on top of the toolkit
def fillet(pts, r, n=8):
    """hs.fillet uses Vector.slerp, which returns unit vectors (every bend becomes a 1 m arc). Same contract, correct radius."""
    P = [V3(p) for p in pts]; out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a-b), (c-b); lu, lv = u.length, v.length; u.normalize(); v.normalize(); ang = u.angle(v, math.pi)
        if ang > math.pi-.01: out.append(b); continue
        d = min(r/math.tan(ang/2), lu*.49, lv*.49); rr = d*math.tan(ang/2); ctr = b+(u+v).normalized()*(rr/math.sin(ang/2))
        s, e = b+u*d-ctr, b+v*d-ctr; w = math.pi-ang
        for i in range(n+1): t = i/n; out.append(ctr+(s*math.sin((1-t)*w)+e*math.sin(t*w))/math.sin(w))
    out.append(P[-1]); return out
hs.fillet = fillet

# wear control: the mask is scaled per part so paint chips stay patchy instead of outlining every edge
WEAR = .84
hs.MATS["Brine"] = ((.010, .018, .015), 0, .06, 0)                              # the liquid of the sump pool, also standing in the floor trench
_fin0, _copy0 = hs._finish_part, Part.copy
def _fin(p, i, pid):
    me = _fin0(p, i, pid); k = getattr(p, "face_mats", None); k = WEAR if k is None else k
    a = me.attributes["wear"]; w = np.empty(len(me.vertices), np.float32); a.data.foreach_get("value", w)
    n = len(me.polygons); ar = np.empty(n, np.float32); me.polygons.foreach_get("area", ar); mean = sum(x*sum(w[v] for v in q.vertices)/len(q.vertices) for x, q in zip(ar, me.polygons))/max(1e-9, float(ar.sum())) if n < 4000 else .3
    if mean > .35: k *= 1-.30*min(1, (mean-.35)/.4)        # slim sections have no quiet middle: thin the mask out or they turn camouflage
    if k < 0:                                              # negative = patchy: metres of folded edge: runs of 20-40 cm keep their paint, or the rim reads as a drawn line
        for i, v in enumerate(me.vertices):
            if w[i] > .05: c = v.co*3.3+V3((pid*37, 5.5, pid*11)); w[i] *= -k*(.35+.65*min(1, max(0, (noise.noise(c)+.45*noise.noise(c*3.1)+.12)/.42)))
    a.data.foreach_set("value", w*k if k >= 0 else w)
    return me
def _copy(s): q = _copy0(s); q.face_mats = getattr(s, "face_mats", None); return q
hs._finish_part, Part.copy = _fin, _copy
def wear(parts, k):
    for p in flat(parts): p.face_mats = k
    return parts

# ================================================================== kit helpers
def place(parts, at=(0, 0, 0), d=(0, 0, 1), roll=0):
    """Local +Z -> direction d, then translate. roll = degrees about the local axis first."""
    ps = flat(parts); q = V3((0, 0, 1)).rotation_difference(V3(d).normalized()).to_matrix().to_4x4()
    M = Matrix.Translation(at) @ q @ Matrix.Rotation(math.radians(roll), 4, 'Z')
    for p in ps: p.M = M @ p.M
    return ps
def scl(p, s): p.M = p.M @ Matrix.Diagonal((*s, 1)) if hasattr(s, '__len__') else p.M @ Matrix.Scale(s, 4); return p

_raw = {}
def raw_mesh(key, fn):
    if key not in _raw or _raw[key][0] not in bpy.data.meshes:
        bm = bmesh.new(); fn(bm); me = _me2(bm, key); _raw[key] = (me.name, me)
    return _raw[key][1]
def _me2(bm, name): bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); return me
def _rings(bm, prof, n, off=0, cap0=True, cap1=True):
    rs = [[bm.verts.new((r*math.cos(2*math.pi*i/n+off), r*math.sin(2*math.pi*i/n+off), z)) for i in range(n)] for r, z in prof]
    for a, b in zip(rs, rs[1:]):
        for i in range(n): bm.faces.new((a[i], a[(i+1) % n], b[(i+1) % n], b[i]))
    if cap0: bm.faces.new(rs[0][::-1])
    if cap1: bm.faces.new(rs[-1])
def stud(at, d, r=.012, stub=1.1, mat="SteelDark"):
    """Hex nut on washer with a threaded stud end. r = nut circumradius; d = direction vector."""
    big = r >= .0078
    def f(bm):
        _rings(bm, [(1.5, 0), (1.5, .16), (1.4, .22)], 20 if big else 12, cap0=False); _rings(bm, [(1., .2), (1., .95), (.86, 1.1)], 6, cap0=False)
        _rings(bm, [(.52, 1.0), (.52, 1.9), (.42, 2.0)], 12 if big else 8, cap0=False)
    p = Part(raw_mesh("stud" if big else "studS", f), mat, 0, raw=True, smooth=28); p.M = Matrix.Diagonal((r, r, r*(.6+.4*stub), 1)); p.face_mats = .5; return place(p, at, d, R(0, 60))[0]
def rod(a, b, r, mat="SteelDark", n=10):
    a, b = V3(a), V3(b)
    p = Part(raw_mesh(f"rod{n}", lambda bm: _rings(bm, [(1, 0), (1, 1)], n)), mat, 0, raw=True, smooth=50)
    p.M = Matrix.Diagonal((r, r, (b-a).length, 1)); p.face_mats = .35; return place(p, a, b-a)[0]

def halve(part, z, keep=1):
    """Cut a part (world space) at height z and cap it. keep = 1 upper, -1 lower."""
    me = part.me.copy(); me.transform(part.M); bm = bmesh.new(); bm.from_mesh(me)
    r = bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], dist=1e-5, plane_co=(0, 0, z), plane_no=(0, 0, 1), clear_outer=keep < 0, clear_inner=keep > 0)
    ed = [e for e in bm.edges if e.is_boundary]; bmesh.ops.holes_fill(bm, edges=ed, sides=0); bm.to_mesh(me); bm.free()
    q = part.copy(); q.me = me; q.M = Matrix.Identity(4); return q

def cast(parts, mat="PaintGreen", voxel=.006, it=8, ratio=.22, lump=0.0, smooth=42, tex=.05):
    """Foundry casting: fuse solids with a voxel remesh, relax the joints into fillets, then thin the mesh."""
    bm = bmesh.new()
    for p in flat(parts):
        if p.raw: me = p.me.copy()
        else:
            o = bpy.data.objects.new("t", p.me); bpy.context.scene.collection.objects.link(o)
            if p.bv > 0: m = o.modifiers.new("b", 'BEVEL'); m.width = p.bv; m.segments = 2; m.limit_method = 'ANGLE'; m.angle_limit = math.radians(p.smooth)
            bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o)
        me.transform(p.M)
        if p.M.determinant() < 0: me.flip_normals()
        bm.from_mesh(me); bpy.data.meshes.remove(me)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    me = bpy.data.meshes.new("cast"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("cast", me); bpy.context.scene.collection.objects.link(o)
    m = o.modifiers.new("r", 'REMESH'); m.mode = 'VOXEL'; m.voxel_size = voxel; m.adaptivity = 0
    m = o.modifiers.new("s", 'SMOOTH'); m.factor = .5; m.iterations = it
    if lump:
        t = bpy.data.textures.new("l", 'CLOUDS'); t.noise_scale = tex; m = o.modifiers.new("d", 'DISPLACE'); m.texture = t; m.strength = lump; m.mid_level = .5
    m = o.modifiers.new("d", 'DECIMATE'); m.ratio = ratio
    bpy.context.view_layer.update(); r = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o)
    return Part(r, mat, 0, raw=True, smooth=smooth)

def hollow(pts, r, t=.008, mat="SteelGalv", n=36):
    """Open pipe shell along a filleted path (outer wall, inner wall, annular ends)."""
    P = [V3(p) for p in pts]; T = [(P[min(i+1, len(P)-1)]-P[max(i-1, 0)]).normalized() for i in range(len(P))]
    up = V3((0, 0, 1)) if abs(T[0].z) < .9 else V3((1, 0, 0)); nrm = T[0].cross(up).normalized(); bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); L = [0]; out, inn = [], []
    for i, p in enumerate(P):
        if i: nrm = (T[i-1].rotation_difference(T[i]) @ nrm).normalized(); L.append(L[-1]+(p-P[i-1]).length)
        bi = T[i].cross(nrm)
        for lst, rr in ((out, r), (inn, r-t)): lst.append([bm.verts.new(p+(nrm*math.cos(2*math.pi*k/n)+bi*math.sin(2*math.pi*k/n))*rr) for k in range(n)])
    c = 2*math.pi*r
    for lst, s in ((out, 1), (inn, -1)):
        for i in range(len(P)-1):
            for k in range(n):
                j = (k+1) % n; q = [(lst[i][k], (L[i], k/n*c)), (lst[i][j], (L[i], (k+1)/n*c)), (lst[i+1][j], (L[i+1], (k+1)/n*c)), (lst[i+1][k], (L[i+1], k/n*c))]
                if s < 0: q = q[::-1]
                f = bm.faces.new([v for v, _ in q])
                for l, (_, uv) in zip(f.loops, q): l[uvl].uv = uv
    for i, s in ((0, -1), (-1, 1)):
        for k in range(n):
            j = (k+1) % n; q = (out[i][k], out[i][j], inn[i][j], inn[i][k]); bm.faces.new(q if s < 0 else q[::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("h"); bm.to_mesh(me); bm.free(); return Part(me, mat, 0, raw=True, uv=True, smooth=60)

def bead(r, at, d, mat="SteelGalv", w=.007, h=.0035, n=36):
    """Circumferential weld bead: a rounded cap that runs out flat into the pipe, faint chevron ripples, slightly uneven in width."""
    bm = bmesh.new(); m = n*4; rs = []; ph = [R(0, 6.28) for _ in range(4)]; S = ((-.5, -1.05), (.30, -.74), (.72, -.30), (.72, .30), (.30, .74), (-.5, 1.05))
    for i in range(m):
        a = 2*math.pi*i/m; ww = w*(1+.06*math.sin(5*a+ph[0])+.05*math.sin(11*a+ph[1])); hh = h*(1+.10*math.sin(7*a+ph[2])); g = lambda z: 1+.13*math.sin(math.pi/2*(i+1.2*abs(z)))
        rs.append([bm.verts.new(((r+(q*hh*g(z) if q > 0 else q*h))*math.cos(a), (r+(q*hh*g(z) if q > 0 else q*h))*math.sin(a), z*ww)) for q, z in S])
    for i in range(m):
        a, b = rs[i], rs[(i+1) % m]; c = len(S)
        for j in range(c): bm.faces.new((a[j], b[j], b[(j+1) % c], a[(j+1) % c]))
    return place(Part(_me2(bm, "bead"), mat, 0, raw=True, smooth=70), at, d)[0]

def hexfit(at, d, r=.010, l=.02, mat="Stainless"):
    """Compression / union nut."""
    def f(bm): _rings(bm, [(.8, 0), (1, .08), (1, .72), (.82, .8), (.7, .8), (.7, 1.0)], 6)
    p = Part(raw_mesh("hexfit", f), mat, 0, raw=True, smooth=28); p.M = Matrix.Diagonal((r, r, l, 1)); return place(p, at, d, R(0, 60))[0]
def tubing(pts, r=.006, mat="Stainless", bend=.03, fit=True, n=8):
    P = [V3(p) for p in pts]; ps = [sweep(fillet(P, bend, 5), r, mat, n)]
    if fit: ps += [hexfit(P[0], P[1]-P[0], r*1.9, r*3.6, mat), hexfit(P[-1], P[-2]-P[-1], r*1.9, r*3.6, mat)]
    return ps
def gland(at, d, r=.016, mat="Brass"):
    """Cable gland: hex body and dome nut."""
    return place([hexfit((0, 0, 0), (0, 0, 1), r*1.35, r*.9, mat), cyl(r*1.05, r*1.1, (0, 0, r*.7), 'Z', mat, r*.25, 14, r2=r*.8, slice=9)], at, d)
def saddle(at, d, wall, r, mat="SteelGalv", w=.02):
    """Conduit strap: half clamp with two screwed ears. d = pipe direction, wall = vector pointing to the wall."""
    d, w0 = V3(d).normalized(), V3(wall).normalized(); s = w0.cross(d); t = .0022
    o = [(-(r+.018), r), (-(r+.018), r-t), (-r-t*0, r-t)]+[(-r*math.cos(a), -r*math.sin(a)) for a in np.linspace(0, math.pi, 11)]+[(r, r-t), (r+.018, r-t), (r+.018, r), (r+t, r)]+[((r+t)*math.cos(a), -(r+t)*math.sin(a)) for a in np.linspace(0, math.pi, 11)]+[(-(r+t), r)]
    p = poly(o, w, 'Z', (0, 0, -w/2), mat, .0006, 1); q = [p, bolt((-(r+.010), r-t, 0), '-Y', .0045), bolt((r+.010, r-t, 0), '-Y', .0045)]
    M = Matrix((( *s, 0), (*w0, 0), (*d, 0), (0, 0, 0, 1))).transposed(); M[3][:] = (0, 0, 0, 1)
    for k in flat(q): k.M = Matrix.Translation(at) @ M @ k.M
    return flat(q)

def wrap(outline, r, t=.0012, mat="PaintWhite", step=.012):
    """Thin decal solid bent onto a cylinder of radius r whose axis is X; outline (x along the axis, s around). s = 0 faces -Y."""
    bm = bmesh.new(); bm.faces.new([bm.verts.new((x, y, 0)) for x, y in outline]); ys = [p[1] for p in outline]
    for y in np.arange(min(ys)+step, max(ys), step): bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], dist=1e-6, plane_co=(0, y, 0), plane_no=(0, 1, 0))
    e = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
    for v in e["geom"]:
        if isinstance(v, bmesh.types.BMVert): v.co.z = 1
    for v in bm.verts: rr = r+(t if v.co.z > .5 else -.001); a = v.co.y/r; v.co = (v.co.x, -rr*math.cos(a), rr*math.sin(a))
    return Part(_me2(bm, "wrap"), mat, 0, raw=True, smooth=60)

PN = 64                                                                         # sides of every pipe a player can stand next to
def skin(x0, x1, r, mat="SteelGalv", at=(0, 0, 0), n=PN, step=.07, k=2.0):
    """Outer surface of a pipe along X. The texture runs round the pipe without a break (seam on the wall side); k = texture repeats per metre."""
    m = max(1, int(round((x1-x0)/step))); X = [x0]+([x0+.012] if x1-x0 > .10 else [])+[x0+(x1-x0)*i/m for i in range(1, m)]+([x1-.012] if x1-x0 > .10 else [])+[x1]; bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    A = [math.pi*(2*j/n-1) for j in range(n)]; rows = [[bm.verts.new((x, -r*math.cos(a), r*math.sin(a))) for a in A] for x in X]
    for i in range(len(X)-1):
        for j in range(n):
            q = (j+1) % n; f = bm.faces.new((rows[i][j], rows[i+1][j], rows[i+1][q], rows[i][q]))
            for l, (u, v) in zip(f.loops, ((X[i], j), (X[i+1], j), (X[i+1], j+1), (X[i], j+1))): l[uvl].uv = (u*k, v/n*2*math.pi*r*k+u*k*.29)          # slight helix, so repeats never line up along the pipe
    bm.normal_update(); f = next(iter(bm.faces)); c = f.calc_center_median()
    if f.normal.y*c.y+f.normal.z*c.z < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
    me = bpy.data.meshes.new("skin"); bm.to_mesh(me); bm.free(); return Part(me, mat, 0, raw=True, uv=True, smooth=75).move(*at)
def arrow2(xc, L, w, s=1):
    """Flow arrow outline (x along the pipe, y round it), pointing to +X for s = 1."""
    a = [(-.5*L, -.17*w), (.12*L, -.17*w), (.12*L, -.5*w), (.5*L, 0), (.12*L, .5*w), (.12*L, .17*w), (-.5*L, .17*w)]; o = [(xc+s*x, y) for x, y in a]; return o if s > 0 else o[::-1]
def painted(x0, x1, r, mat="PaintGreen", at=(0, 0, 0), arrow=1, ang=0, size=(.085, .040), ink="PaintWhite", n=PN, k=2.0):
    """Painted length of pipe that carries a stencilled flow arrow. Arrow and band are cut from ONE surface, so nothing is stacked. ang: degrees above the front line."""
    c0 = math.pi*r; o = arrow2((x0+x1)/2, *size, arrow) if arrow else None; st = 2*c0/n; t = math.radians(ang); out = []
    cuts = [-c0+st*(i+(ang/360*n) % 1) for i in range(n+1)]+(list(np.arange(-size[1]/2, size[1]/2+.001, size[1]/8)) if o else [])
    for loops, m in (([[(x0, -c0), (x1, -c0), (x1, c0), (x0, c0)]]+([o] if o else []), mat), ([o] if o else [], ink)):
        if not loops: continue
        bm = bmesh.new(); E = []
        for q in loops: v = [bm.verts.new((a, b, 0)) for a, b in q]; E += [bm.edges.new((v[i], v[(i+1) % len(v)])) for i in range(len(v))]
        bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=E)
        for y in cuts:
            if abs(y) < c0-1e-5: bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], dist=1e-6, plane_co=(0, y, 0), plane_no=(0, 1, 0))
        for x in np.linspace(x0, x1, max(2, int((x1-x0)/.05)+1))[1:-1]: bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], dist=1e-6, plane_co=(x, 0, 0), plane_no=(1, 0, 0))
        uvl = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            for l in f.loops: l[uvl].uv = (l.vert.co.x*k, l.vert.co.y*k+l.vert.co.x*k*.29)
        for v in bm.verts: a = v.co.y/r+t; v.co = (v.co.x, -r*math.cos(a), r*math.sin(a))
        bm.normal_update()
        for f in bm.faces:
            c = f.calc_center_median()
            if f.normal.y*c.y+f.normal.z*c.z < 0: f.normal_flip()
        me = bpy.data.meshes.new("mark"); bm.to_mesh(me); bm.free(); out.append(Part(me, m, 0, raw=True, uv=True, smooth=75).move(*at))
    return out
def line(x0, x1, r, mat="SteelGalv", marks=(), gaps=(), at=(0, 0, 0), n=PN, k=2.0):
    """Straight pipe from x0 to x1 made of bare skins and painted lengths. marks: (centre, length, colour, dict(...)); gaps: (a, b) left open for fittings."""
    ps = []; cur = x0
    for a, b, m in sorted([(c-L/2, c+L/2, (col, kw)) for c, L, col, kw in marks]+[(a, b, None) for a, b in gaps], key=lambda q: q[0]):
        if a-cur > .002: ps.append(skin(cur, a, r, mat, at, n, k=k))
        if m: ps += painted(a, b, r, m[0], at, n=n, k=k, **m[1])
        cur = b
    return ps+([skin(cur, x1, r, mat, at, n, k=k)] if x1-cur > .002 else [])

def inlay(shapes, y, at=(0, 0, 0)):
    """Flat printed face looking towards -Y: every colour is cut out of ONE surface. shapes: [(material, [loops])], the first entry carries the outline, the others are let into it. Points are (x, z)."""
    out = []; rest = [q for _, L in shapes[1:] for q in L]
    for k, (m, L) in enumerate(shapes):
        for loops in ([L+rest] if k == 0 else [[q] for q in L]):
            bm = bmesh.new(); E = []
            for q in loops: v = [bm.verts.new((a, 0, b)) for a, b in q]; E += [bm.edges.new((v[i], v[(i+1) % len(v)])) for i in range(len(v))]
            bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=E); uvl = bm.loops.layers.uv.new("UVMap"); bm.normal_update()
            for f in bm.faces:
                if f.normal.y > 0: f.normal_flip()
                for l in f.loops: l[uvl].uv = (l.vert.co.x*3, l.vert.co.z*3)
            me = bpy.data.meshes.new("inlay"); bm.to_mesh(me); bm.free(); out.append(Part(me, m, 0, raw=True, uv=True, smooth=30).move(0, y, 0).move(*at))
    return out
def dial(r, y):
    """Scale of a gauge: 270 degrees, 11 numbered strokes, 40 fine strokes, red sector for the last fifth."""
    P = lambda q, a: (q*math.cos(a), q*math.sin(a)); A = lambda t: math.radians(225-270*t); T = []
    for i in range(51):
        a = A(i/50); k, w = (.60, .020) if i % 25 == 0 else (.65, .015) if i % 5 == 0 else (.71, .009); c, d = P(1, a+math.pi/2), P(1, a); T.append([(d[0]*r*q+c[0]*r*w*s, d[1]*r*q+c[1]*r*w*s) for q, s in ((k, -1), (.77, -1), (.77, 1), (k, 1))])
    red = [P(r*.785, A(t)) for t in np.linspace(.8, 1, 9)]+[P(r*.835, A(t)) for t in np.linspace(1, .8, 9)]
    return inlay([("PaintWhite", [[P(r*.935, 2*math.pi*i/48) for i in range(48)]]), ("PlasticBlack", T), ("PaintRed", [red])], y)
def gauge(r=.05, val=.55, mat="PlasticBlack", needle="PaintRed"):
    """Bourdon gauge facing -Y, dial centre at origin, 1/2-inch stem pointing down to z = -(r + 0.045)."""
    y = r*.5-r*.42
    ps = [lathe([(0, 0), (r*.80, 0), (r, r*.16), (r, r*.570), (r*.955, r*.570), (r*.955, r*.35), (0, r*.35)], (0, r*.5, 0), '-Y', mat, .0008, 48, 1, 9),
          lathe([(r*.92, r*.58), (r*1.07, r*.58), (r*1.07, r*.70), (r*.98, r*.76), (r*.92, r*.70), (r*.92, r*.58)], (0, r*.5, 0), '-Y', "Stainless", .0008, 48, 1, 9), *dial(r, y)]
    n = poly([(-r*.035, -r*.2), (r*.035, -r*.2), (r*.012, r*.70), (-r*.012, r*.70)], .0012, 'Y', (0, y-.0043, 0), needle, 0).rot(y=-135+270*val)
    ps += [n, cyl(r*.07, .0062, (0, y+.0005, 0), '-Y', "SteelDark", .0006, 16, slice=9), box(r*.42, r*.40, r*.26, (0, r*.24, -r*1.10), mat, .002, 1, slice=9),
           hexfit((0, r*.24, -r*1.2), (0, 0, -1), r*.24, r*.32, "Brass"), rod((0, r*.24, -r*1.4), (0, r*.24, -r-.045), r*.12, "Brass")]
    return wear(ps, .35)
def needle_valve(at, d=(0, 0, 1), handle=(0, -1, 0), s=1.0, mat="Stainless"):
    """Instrument valve block with a T-bar handle."""
    ps = [box(.022, .022, .044, (0, 0, .022), mat, .002, 1, slice=9), hexfit((0, 0, -.012), (0, 0, 1), .012, .014, mat), hexfit((0, 0, .056), (0, 0, -1), .012, .014, mat)]
    for p in ps: p.M = Matrix.Scale(s, 4) @ p.M
    ps = place(ps, at, d); c = V3(at)+V3(d).normalized()*.022*s; h = V3(handle).normalized(); t = h.cross(V3(d)).normalized()
    ps += [hexfit(c+h*.010*s, h, .009*s, .018*s, mat), rod(c+h*.02*s, c+h*.046*s, .0035*s, "SteelRaw"), rod(c+h*.043*s-t*.02*s, c+h*.043*s+t*.02*s, .0035*s, "PlasticBlack")]
    return ps
def handrail_bend(pts, r, mat): return sweep(fillet(pts, .1, 8), r, mat, 16)

# ------------------------------------------------------------------ DN200 standard
RP, RF, TF, PCD, GAP = .11, .1705, .023, .1475, .0025
def dn200(at, d, mat="SteelGalv", neck=.045, bore=None, nuts=12, skip=(), weld=True, blind=False, paint=None):
    """One weld-neck flange DN200. Mating plane at `at`, d points out of the pipe end. Two of them bolt up face to face."""
    ri = RP-.008
    pr = [(ri, 0), (.134, 0), (.134, -GAP), (RF, -GAP), (RF, -GAP-TF), (.134, -GAP-TF), (RP+.004, -GAP-TF-.022), (RP, -neck-.002), (ri, -neck-.002), (ri, 0)]
    if blind: pr = [(0, 0), (.134, 0), (.134, -GAP), (RF, -GAP), (RF, -GAP-TF-.004), (0, -GAP-TF-.004)]
    ps = [lathe(pr, mat=paint or mat, bv=.0025, n=72, seg=2, slice=9)]
    if weld and not blind: ps.append(bead(RP, (0, 0, -neck-.002), (0, 0, 1), mat))
    for i in range(nuts):
        if i in skip: continue
        a = 2*math.pi*(i+.5)/nuts; x, y = PCD*math.cos(a), PCD*math.sin(a)
        ps += [stud((x, y, -GAP-TF-(.004 if blind else 0)), (0, 0, -1), .0125), rod((x, y, -GAP-TF), (x, y, 0), .0085, "SteelDark", 8)]
    return place(ps, at, d)
def band(x, L=.16, r=RP, mat="PaintGreen", arrow=True):
    """Snap-on marker sleeve, 3 mm proud of the pipe, for pipes that are built in one piece."""
    q = r+.0034; return painted(x-L/2, x+L/2, q, mat, arrow=1 if arrow else 0, size=(min(.10, L*.72), .046))+[lathe([(r-.002, 0), (q, 0), (q, .0008), (r-.002, .0008), (r-.002, 0)], (x+e*(L/2)-(.0008 if e > 0 else 0), 0, 0), 'X', mat, 0, PN, slice=9) for e in (-1, 1)]

# ================================================================== SM_Pump_Unit
SH, PX = .80, -.62                     # shaft height, impeller plane
DIS, SUC = (-.40, -.31), (-.84, .31)   # nozzle axes (x, y)
DECK = .327
PUMPMAT = "PaintGreen"

def pump_base():
    """Concrete plinth, grout bed, channel-section baseplate, drip pan, pedestals, tundish and drains."""
    ps = [poly(rect(2.4, 1.0, ch=.05), .15, 'Z', (0, 0, 0), "Concrete", .016, 3),
          poly(rect(2.26, .88, ch=.05), .032, 'Z', (0, 0, .146), "Concrete", .013, 2)]
    for s in (-1, 1):
        c = beam(2.18, .14, .075, .009, .012, 'X', (0, 0, 0), "PaintDark", 'C'); c.slice = .24
        if s < 0: c.rot(z=180)
        ps.append(c.move(0, s*.365, .175+.07))
        for x in (-1.06, -.70, -.30, .12, .50, .88, 1.06):                      # web stiffeners
            ps.append(box(.010, .056, .116, (x, s*.369, .245), "PaintDark", .002, 1))
        for x in (-.88, .02, .70):                                             # foundation bolts through the bottom flange
            ps += [box(.06, .055, .012, (x, s*.376, .193), "SteelDark", .002, 1), stud((x, s*.376, .199), (0, 0, 1), .0155, 2.0)]
    for s in (-1, 1): ps.append(box(.012, .66, .14, (s*1.084, 0, .245), "PaintDark", .004))
    for s in (-1, 1): ps += tube_lug(s)
    ps.append(poly(rect(2.18, .80, ch=.02), .012, 'Z', (0, 0, .315), "PaintDark", .003))
    # drip pan under the pump end: folded rim, dished floor, drain to the tundish cast in the plinth
    pan = rect(.98, .66, (-.60, 0), ch=.03)
    ps += [poly(pan, .026, 'Z', (0, 0, .327), "Stainless", .002, 1, holes=[rect(.968, .648, (-.60, 0), ch=.029)]), poly(rect(.97, .65, (-.60, 0), ch=.03), .003, 'Z', (0, 0, .327), "Stainless", 0)]
    ps += [cyl(.024, .004, (-1.02, -.24, .330), 'Z', "SteelDark", .001, 20)]+[box(.004, .036, .003, (-1.02+d, -.24, .335), "Stainless", 0, 1, slice=9) for d in (-.012, 0, .012)]
    ps += pipe([(-1.02, -.24, .30), (-1.02, -.24, .27), (-1.02, -.445, .27), (-1.02, -.445, .19)], .014, "SteelGalv", weld=False)
    ps += [hexfit((-1.02, -.402, .27), (0, -1, 0), .021, .022, "SteelGalv")]
    tun = [(.0, .004), (.030, .004), (.034, .006), (.052, .040), (.056, .040), (.040, .0), (0, .0)]
    ps += [lathe(tun, (-1.02, -.445, .15), 'Z', "SteelDark", .001, 28, 1, 9), tube(.050, .040, .006, (-1.02, -.445, .149), 'Z', "SteelDark", .001, 28)]
    # pump pedestals: transverse box stools with gussets and machined pads
    for x in (-.86, -.38):
        ps += [poly([(-.24, DECK), (.24, DECK), (.215, .553), (-.215, .553)], .010, 'X', (x-.045, 0, 0), PUMPMAT, .003), poly([(-.24, DECK), (.24, DECK), (.215, .553), (-.215, .553)], .010, 'X', (x+.035, 0, 0), PUMPMAT, .003, holes=[rect(.20, .10, (0, .44), ch=.03)]),
               box(.11, .50, .016, (x, 0, .560), PUMPMAT, .003), box(.12, .52, .010, (x, 0, DECK+.005), PUMPMAT, .003)]
        for s in (-1, 1):
            ps += [box(.07, .010, .222, (x-.005, s*.205, .441), PUMPMAT, .003).rot(x=s*6, about=(x, s*.205, .441)), stud((x-.0, s*.178, .600), (0, 0, 1), .016, 1.6), stud((x-.046*0, s*.178, .552), (0, 0, -1), .015, .6)]
            ps.append(weld((x-.055, s*.243, DECK+.012), (x+.055, s*.243, DECK+.012), .004, PUMPMAT))
    # motor rails with jacking screws
    for s in (-1, 1):
        ps += [box(.80, .10, .172, (.64, s*.19, DECK+.086), PUMPMAT, .005), box(.84, .125, .016, (.64, s*.19, DECK+.180), "SteelRaw", .002), box(.84, .13, .010, (.64, s*.19, DECK+.005), PUMPMAT, .002)]
        for x in (.27, .46, .82, 1.01): ps.append(poly([(s*.235, DECK+.01), (s*.33, DECK+.01), (s*.33, DECK+.035), (s*.235, DECK+.15)][::s], .010, 'X', (x-.005, 0, 0), PUMPMAT, .002))
        for x in (.265, 1.015):
            sx = 1 if x > .6 else -1
            ps += [box(.022, .05, .055, (x, s*.19, DECK+.205), PUMPMAT, .003), rod((x+sx*.045, s*.19, DECK+.212), (x-sx*.03, s*.19, DECK+.212), .007, "SteelDark"), bolt((x+sx*.035, s*.19, DECK+.212), 'X' if sx > 0 else '-X', .011)]
    return ps
def tube_lug(s):
    """Lifting pad-eye on the baseplate end."""
    return [poly([(-.05, .19), (.05, .19), (.05, .25), (.022, .295), (-.022, .295), (-.05, .25)], .018, 'X', (s*1.099-.009, y, 0), "PaintAccent", .003, holes=[circle(.017, (0, .262), 16)]) for y in (-.24, .24)]

def pump_casing():
    ps = []
    barrel = [(0, 0), (.098, 0), (.108, .02), (.132, .075), (.146, .15), (.140, .26), (.150, .36), (.140, .46), (.146, .57), (.132, .645), (.108, .70), (.098, .72), (0, .72)]
    def body(): return lathe(barrel, (-.98, 0, SH), 'X', PUMPMAT, 0, 48)
    A = np.linspace(-90+345, -90, 40); t = [(345-(a+90))/345 for a in A]
    vol = sweep([(PX, (.098+.034*k)*math.cos(math.radians(a)), SH+(.098+.034*k)*math.sin(math.radians(a))) for a, k in zip(A, t)], .1, PUMPMAT, 24, radii=[.066+.034*k for k in t])
    disc = lathe([(0, 0), (.15, 0), (.185, .03), (.185, .09), (.15, .12), (0, .12)], (PX-.06, 0, SH), 'X', PUMPMAT, 0, 48)
    fr = [(-.98, -.165), (-.905, -.212), (-.745, -.220), (-.712, -.266), (-.535, -.266), (-.512, -.185), (-.30, -.185), (-.26, -.15)]
    outl = fr+[(2*PX-x, -y) for x, y in fr]
    noz = lambda q, s: sweep(fillet([(PX, 0, SH-.128 if s < 0 else .705), (q[0], q[1], .70), (q[0], q[1], 1.024)], .16, 10), .1, PUMPMAT, 28, radii=None)
    def grow(q, s):
        P = fillet([(PX, 0, SH-.128 if s < 0 else .705), (q[0], q[1], .70), (q[0], q[1], 1.024)], .17, 10); n = len(P)
        return sweep(P, .1, PUMPMAT, 28, radii=[.100+.016*min(1, i/(n-2)) for i in range(n)])
    lower = [halve(body(), SH-.0015, -1), halve(vol, SH-.0015, -1), halve(disc, SH-.0015, -1), poly(outl, .036, 'Z', (0, 0, SH-.0375), PUMPMAT, .003), grow(DIS, -1), grow(SUC, 1)]
    for q in (DIS, SUC): lower.append(lathe([(0, 0), (.116, 0), (.136, .035), (.136, .045), (0, .045)], (*q, .965), 'Z', PUMPMAT, 0, 36))
    for x in (-.86, -.38):
        lower += [poly([(-.215, .572), (.215, .572), (.215, .600), (.150, .625), (.128, .74), (-.128, .74), (-.150, .625), (-.215, .600)], .085, 'X', (x-.0425, 0, 0), PUMPMAT, .004)]
    lower += [cyl(.030, .05, (PX, 0, .548), 'Z', PUMPMAT, .004, 20)]                                    # drain boss
    upper = [halve(body(), SH+.0015), halve(vol, SH+.0015), halve(disc, SH+.0015), poly(outl, .036, 'Z', (0, 0, SH+.0015), PUMPMAT, .003)]
    upper += [box(.60, .022, .07, (PX, 0, SH+.135), PUMPMAT, .004), cyl(.030, .06, (PX, 0, SH+.18), 'Z', PUMPMAT, .004, 20)]
    for x in (-.86, -.38): upper += [poly(rect(.075, .06, (x, SH+.185), ch=.02), .028, 'Y', (0, -.014, 0), PUMPMAT, .004, holes=[circle(.0165, (x, SH+.190), 16)])]
    upper += [box(.16, .05, .075, (-.86+.0, -.128, SH+.085), PUMPMAT, .008).rot(x=-22, about=(-.86, -.128, SH+.085))]   # nameplate pad
    ps += [cast(lower, PUMPMAT, .006, 7, .13), cast(upper, PUMPMAT, .0055, 6, .16)]
    ps.append(poly([(PX+(x-PX)*.985, y*.97) for x, y in outl], .006, 'Z', (0, 0, SH-.003), "Rubber", 0))    # split-line gasket
    top = [(-.945, -.158), (-.880, -.190), (-.795, -.194), (-.684, -.240), (-.624, -.243), (-.564, -.240), (-.300, -.156)]
    for x, y in top+[(2*PX-x, -y) for x, y in top]:
        ps += [cyl(.025, .005, (x, y, SH+.036), 'Z', "SteelRaw", .001, 18, slice=9), stud((x, y, SH+.041), (0, 0, 1), .0165, 1.7), stud((x, y, SH-.037), (0, 0, -1), .0155, .5)]
    # nozzle flanges (cast, face machined) that take the spools
    for q in (DIS, SUC):
        ps.append(lathe([(.10, 0), (.134, 0), (RF, .004), (RF, .032), (.134, .032), (.134, .0345), (.10, .0345), (.10, 0)], (*q, 1.0055), 'Z', PUMPMAT, .003, 48, slice=9))
        for i in range(12):
            a = 2*math.pi*(i+.5)/12; x, y = q[0]+PCD*math.cos(a), q[1]+PCD*math.sin(a); ps += [stud((x, y, 1.0075), (0, 0, -1), .0125), rod((x, y, 1.03), (x, y, 1.045), .0085, "SteelDark", 8)]
    # vent cock, drain plug, nameplate
    ps += [hexfit((PX, 0, SH+.238), (0, 0, 1), .016, .02, "Brass"), *needle_valve((PX, 0, SH+.262), (0, 0, 1), (0, -1, 0), 1.0, "Brass"), hexfit((PX, 0, .550), (0, 0, -1), .020, .022, "SteelDark")]
    n = [box(.115, .0018, .048, (0, 0, 0), "Stainless", .0005, 1, slice=9), box(.095, .0006, .006, (0, -.0012, .012), "PlasticBlack", 0, 1, slice=9)]+[box(.07, .0006, .003, (-.012, -.0012, z), "PlasticBlack", 0, 1, slice=9) for z in (0, -.007, -.014)]
    n += [bolt((x, -.0009, z), '-Y', .0028) for x in (-.05, .05) for z in (-.018, .018)]
    wear(n, .3); rot(n, x=-22); ps += move(n, -.86, -.158, SH+.098)
    return ps

def bearing_end(s):
    """Seal gland, cradle and bearing housing. Built for the drive end (+X), mirrored for the free end."""
    x0 = -.26; ps = []
    arc = lambda r, a0, a1, n=14: [(r*math.cos(math.radians(a)), SH+r*math.sin(math.radians(a))) for a in np.linspace(a0, a1, n)]
    cr = [poly(arc(.098, 180, 360)+arc(.074, 360, 180), .17, 'X', (x0-.02, 0, 0), PUMPMAT, .003), cyl(.074, .115, (x0+.075, 0, SH), 'X', PUMPMAT, .006, 32),
          box(.12, .022, .07, (x0+.055, 0, SH-.105), PUMPMAT, .004), cyl(.024, .05, (x0+.13, 0, SH+.052), 'Z', PUMPMAT, .003, 18), cyl(.018, .03, (x0+.13, 0, SH-.095), 'Z', PUMPMAT, .003, 18)]
    cr += [box(.05, .16, .022, (x0+.13, 0, SH), PUMPMAT, .004)]
    ps.append(cast(cr, PUMPMAT, .0045, 5, .2))
    ps += [lathe([(.026, 0), (.062, 0), (.066, .004), (.066, .012), (.050, .020), (.026, .020), (.026, 0)], (x0+.187, 0, SH), 'X', PUMPMAT, .0015, 32, slice=9)]
    ps += ring([bolt((x0+.200, 0, SH+.056), 'X', .0055)], 6, 'X', (0, 0, SH))
    ps += [stud((x0+.13, y, SH+.011), (0, 0, 1), .010, .9) for y in (-.064, .064)]
    # gland plate, shaft, slinger
    ps += [poly([(y, z+SH) for y, z in slot(.150, .088, (0, 0), 8)], .013, 'X', (x0+.006, 0, 0), "Stainless", .002, 2, slice=9), cyl(.040, .030, (x0+.010, 0, SH), 'X', "Stainless", .003, 28, slice=9),
           cyl(.0275, .20, (x0-.02, 0, SH), 'X', "SteelRaw", .001, 24, slice=9), lathe([(.0275, 0), (.045, .002), (.045, .008), (.0275, .010), (.0275, 0)], (x0+.052, 0, SH), 'X', "Rubber", .001, 28, slice=9)]
    ps += [stud((x0+.019, y, SH), (1, 0, 0), .009, 1.6) for y in (-.058, .058)]
    # constant-level oiler with glass bulb, filler breather, drain plug
    ps += [*tubing([(x0+.13, -.070, SH-.03), (x0+.13, -.105, SH-.03)], .006, "Brass"), cyl(.014, .03, (x0+.13, -.112, SH-.044), 'Z', "Brass", .002, 16, slice=9),
           lathe([(0, 0), (.021, 0), (.023, .006), (.023, .040), (.014, .056), (0, .058)], (x0+.13, -.112, SH-.014), 'Z', "Lens", .001, 20, 1, 9), lathe([(.019, 0), (.0245, 0), (.0245, .010), (.019, .010), (.019, 0)], (x0+.13, -.112, SH-.018), 'Z', "SteelDark", .0008, 20, 1, 9)]
    ps += [lathe([(0, 0), (.017, 0), (.017, .010), (.024, .014), (.024, .032), (.018, .038), (0, .040)], (x0+.13, 0, SH+.100), 'Z', "SteelDark", .0015, 20, 1, 9), hexfit((x0+.13, 0, SH-.094), (0, 0, -1), .012, .012, "SteelDark")]
    if s < 0:
        ps = mirror(ps, 'X', PX); ps = [q for q in ps]
    return ps

def coupling():
    x0 = -.035; ps = []
    hub = [(.02, 0), (.040, 0), (.043, .004), (.043, .036), (.072, .040), (.072, .058), (.02, .058), (.02, 0)]
    ps += [lathe(hub, (x0, 0, SH), 'X', "SteelDark", .0015, 36, slice=9), lathe(hub, (x0+.170, 0, SH), '-X', "SteelDark", .0015, 36, slice=9), lathe([(.02, 0), (.066, 0), (.070, .010), (.070, .042), (.066, .052), (.02, .052), (.02, 0)], (x0+.059, 0, SH), 'X', "Rubber", .004, 36, slice=9)]
    ps += ring([stud((x0+.040, 0, SH+.057), (-1, 0, 0), .008, .5), stud((x0+.130, 0, SH+.057), (1, 0, 0), .008, .5)], 6, 'X', (0, 0, SH))
    ps.append(cyl(.0275, .30, (-.085, 0, SH), 'X', "SteelRaw", .001, 24, slice=9))
    # guard: folded ochre sheet on angle feet, slotted so the coupling can be inspected
    gx0, gx1 = -.052, .168; L = gx1-gx0; t = .0032
    def pr(o): return [(-.128+o, .60), (-.128+o, .868-o*.3), (-.080+o*.6, .922-o), (.080-o*.6, .922-o), (.128-o, .868-o*.3), (.128-o, .60)]
    sh = poly(pr(0)+pr(t)[::-1], L, 'X', (gx0, 0, 0), "PaintAccent", .001, 1); cu = []
    for i in range(7):
        x = gx0+.032+i*(L-.064)/6
        cu += [box(.012, .5, .085, (x, 0, .797), "SteelDark", 0), box(.012, .055, .09, (x, 0, 0), "SteelDark", 0).move(0, 0, .905)]
    ps.append(cut(sh, *cu))
    end = pr(0)
    for x in (gx0-.001, gx1-.003): ps.append(poly(end, .004, 'X', (x, 0, 0), "PaintAccent", .0012, 1, holes=[circle(.060, (0, SH), 28)]))
    for s in (-1, 1):
        for x in (gx0+.018, gx1-.018):
            ps += [box(.030, .005, .33, (x, s*.1245, .492), "PaintAccent", .0015, 1), box(.030, .045, .005, (x, s*.146, DECK+.0025), "PaintAccent", .0015, 1), bolt((x, s*.152, DECK+.005), 'Z', .009), bolt((x, s*.128, .635), '-Y' if s < 0 else 'Y', .007)]
    q = sign("ROTATING", .150); ps += move(q, (gx0+gx1)/2, -.1285, .700)
    return ps

def motor():
    ps = []; c = (0, 0, SH); x0, x1 = .285, .985; m = "PaintBlue"
    ps.append(cyl(.200, x1-x0, (x0, 0, SH), 'X', m, .003, 64))
    fin = [poly([(x0+.012, .190), (x1-.006, .190), (x1-.006, .234), (x1-.012, .240), (x0+.050, .240), (x0+.012, .216)], .0062, 'Y', (0, -.0031, SH), m, .0014, 1, slice=.2)]
    short = [poly([(.80, .190), (x1-.006, .190), (x1-.006, .234), (x1-.012, .240), (.815, .240), (.80, .232)], .0062, 'Y', (0, -.0031, SH), m, .0014, 1, slice=.2)]
    for i in range(48):
        a = i*7.5
        if 150 <= a <= 210: continue                          # belly
        if a <= 22.5 or a >= 337.5: ps += rot(dup(short), x=a, about=c); continue    # terminal box pad
        if 62 < a < 82: ps += rot([poly([(x0+.012, .190), (.42, .190), (.42, .236), (x0+.050, .240), (x0+.012, .216)], .0062, 'Y', (0, -.0031, SH), m, .0014, 1), *dup(short)], x=a, about=c); continue   # nameplate gap, -Y side
        ps += rot(dup(fin), x=a, about=c)
    # end shields
    ps.append(lathe([(0, 0), (.060, 0), (.066, .006), (.066, .016), (.090, .022), (.165, .040), (.214, .046), (.222, .052), (.222, .078), (.200, .086), (0, .086)], (.205, 0, SH), 'X', m, .003, 56, slice=9))
    rib = poly([(.226, .062), (.246, .160), (.252, .205), (.262, .205), (.262, .062)], .012, 'Y', (0, -.006, SH), m, .002, 1)
    ps += ring([rib], 8, 'X', c, 22.5); ps += ring([bolt((.250, 0, SH+.204), '-X', .0085)], 8, 'X', c); ps += ring([bolt((.2195, 0, SH+.052), '-X', .006)], 6, 'X', c)
    ps.append(lathe([(.200, 0), (.224, 0), (.228, .004), (.228, .026), (.20, .030), (.200, 0)], (.980, 0, SH), 'X', m, .002, 56, slice=9))
    # fan cowl, guard wires, fan
    ps.append(lathe([(.2315, 0), (.2360, 0), (.2360, .130), (.222, .160), (.176, .172), (.168, .172), (.168, .168), (.175, .168), (.220, .156), (.2315, .129), (.2315, 0)], (1.000, 0, SH), 'X', m, .0012, 56, 2, 9))
    for r in (.165, .135, .105, .075, .045): ps.append(sweep([(1.170, r*math.cos(a), SH+r*math.sin(a)) for a in np.linspace(0, 2*math.pi, 49)], .0026, "SteelGalv", 6, caps=False))
    ps += ring([rod((1.167, 0, SH+.035), (1.167, 0, SH+.176), .003, "SteelGalv", 6)], 6, 'X', c); ps.append(cyl(.045, .003, (1.168, 0, SH), 'X', "SteelGalv", .001, 24, slice=9))
    ps += [cyl(.20, .01, (1.02, 0, SH), 'X', "PlasticBlack", .002, 32, slice=9), cyl(.05, .08, (1.05, 0, SH), 'X', "PlasticBlack", .004, 24, slice=9)]
    ps += ring([poly([(-.03, .04), (.03, .04), (.045, .155), (-.045, .155)], .006, 'Y', (0, -.003, 0), "PlasticBlack", .001, 1).rot(z=62).move(1.10, 0, SH)], 7, 'X', c)
    ps += ring([bolt((1.020, 0, SH+.236), 'Z', .006)], 4, 'X', c, 45)
    # feet
    for x in (.40, .88):
        for s in (-1, 1):
            o = [(s*.250, .523), (s*.250, .546), (s*.205, .556), (s*.185, .70), (s*.110, .70), (s*.120, .60), (s*.125, .523)]
            ps += [poly(o[::s], .105, 'X', (x-.0525, 0, 0), m, .005, 3), stud((x, s*.218, .549), (0, 0, 1), .015, 1.5)]
    # nameplate on its pad, lifting eyes
    pad = [box(.20, .030, .115, (.56, -.205, 0), m, .004), box(.17, .002, .088, (.56, -.221, 0), "Stainless", .0006, 1, slice=9), box(.10, .0006, .010, (.53, -.2223, .028), "PlasticBlack", 0, 1, slice=9)]
    pad += [box(w, .0006, .0035, (.56-.075+w/2, -.2223, z), "PlasticBlack", 0, 1, slice=9) for w, z in ((.14, .012), (.12, .002), (.145, -.008), (.09, -.018), (.13, -.028))]+[bolt((.56+a, -.222, b), '-Y', .003) for a in (-.078, .078) for b in (-.037, .037)]
    ps += rot(move(wear(pad, .3), 0, 0, SH), x=-18, about=c)
    for x in (.335, .935): ps += [cyl(.022, .030, (x, 0, SH+.196), 'Z', m, .003, 20), sweep([(x, .026*math.cos(a), SH+.254+.026*math.sin(a)) for a in np.linspace(0, 2*math.pi, 25)], .008, "SteelDark", 10, caps=False)]
    # terminal box: cast box on a neck, gasketed lid, glands feeding a cable down to the baseplate
    bz = SH+.300; bx = .640
    ps += [box(.20, .20, .075, (bx, 0, SH+.222), m, .008, 3), poly(rect(.30, .27, (bx, 0), ch=.025), .105, 'Z', (0, 0, bz-.052), m, .008, 3), poly(rect(.286, .256, (bx, 0), ch=.02), .003, 'Z', (0, 0, bz+.053), "Rubber", 0), poly(rect(.312, .282, (bx, 0), ch=.027), .020, 'Z', (0, 0, bz+.056), m, .007, 3)]
    ps += [poly(rect(.20, .17, (bx, 0), ch=.02), .005, 'Z', (0, 0, bz+.0755), m, .002)]
    ps += [cyl(.014, .008, (bx+a, b, bz+.074), 'Z', m, .001, 14, slice=9) for a in (-.132, .132) for b in (-.117, .117)]+[bolt((bx+a, b, bz+.082), 'Z', .0075) for a in (-.132, .132) for b in (-.117, .117)]
    ps += move(sign("w_electric", .062), bx-.075, -.1355, bz)
    for i, x in enumerate((bx+.015, bx+.085)):
        r = .017 if i == 0 else .011; ps += gland((x, -.135, bz-.004), (0, -1, 0), r)
        ps.append(sweep(curve([(x, -.155, bz-.004), (x, -.205, bz-.010), (x+.03, -.283, bz-.09), (x+.055, -.315, bz-.26), (x+.045, -.325, .60), (x+.02+.05*i, -.335, .46), (x+.0+.05*i, -.345, DECK+.055)], 8), r*.82, "Rubber", 12))
        ps += gland((x+.05*i, -.345, DECK+.012), (0, 0, 1), r)
    ps += [box(.17, .075, .014, (bx+.075, -.350, DECK+.005), "SteelGalv", .002)]
    # grease nipple + earth strap
    ps += [hexfit((.245, -.06, SH+.150), (-.3, -.3, 1), .007, .02, "Brass"), box(.05, .018, .004, (.98, -.262, .545), "Copper", .001, 1)]
    return ps

def discharge_spool(top=1.45):
    x, y = DIS; ps = [lathe([(RP, 0), (RP, .29), (RP-.008, .29), (RP-.008, 0), (RP, 0)], (x, y, 1.10), 'Z', "SteelGalv", 0, 48)]
    ps += dn200((x, y, 1.0425), (0, 0, -1), nuts=0, neck=.045)+dn200((x, y, top), (0, 0, 1), neck=.045)
    for i in range(12): a = 2*math.pi*(i+.5)/12; ps.append(stud((x+PCD*math.cos(a), y+PCD*math.sin(a), 1.0425+GAP+TF), (0, 0, 1), .0125))
    b = band(0, .10, arrow=False); [p.M.__init__ if 0 else None for p in b]; ps += place(rot(b, y=-90), (x, y, 1.29))
    return ps
def suction_bellows(top=1.45):
    """Rubber expansion joint between flanges with limit rods."""
    x, y = SUC; prof = [(RP-.01, 0)]; ps = []
    prof = [(.100, 0), (.158, 0), (.158, .012), (.122, .022), (.118, .05), (.126, .075), (.156, .105), (.166, .140), (.156, .175), (.126, .205), (.118, .23), (.122, .258), (.158, .268), (.158, .280), (.100, .280), (.100, 0)]
    ps.append(lathe(prof, (x, y, 1.066), 'Z', "Rubber", .003, 48, 2, 9))
    for z, s in ((1.0425, 1), (1.346, -1)):                # split backing flanges with ears
        ps.append(tube(RF, .122, .024, (x, y, z if s > 0 else z-.024), 'Z', "SteelGalv", .003, 48))
    ps += dn200((x, y, top), (0, 0, 1), neck=.045); ps.append(tube(RP, RP-.008, .035, (x, y, 1.372), 'Z', "SteelGalv", .001, 40)); ps += [tube(RF, RP-.006, .023, (x, y, 1.3485), 'Z', "SteelGalv", .003, 48)]
    for i in range(12):
        a = 2*math.pi*(i+.5)/12; q = (x+PCD*math.cos(a), y+PCD*math.sin(a))
        ps += [stud((*q, 1.3715), (0, 0, 1), .0125), stud((*q, 1.322), (0, 0, -1), .0115, .5), stud((*q, 1.0665), (0, 0, 1), .0115, .5)]
    for i in range(3):
        a = math.radians(-90+120*i+15); d = V3((math.cos(a), math.sin(a), 0)); c = V3((x, y, 0))+d*.188
        for z in (1.0545, 1.36): ps.append(poly([(-.034, .150), (.034, .150), (.022, .205), (-.022, .205)], .016, 'Z', (0, 0, z-.008), "SteelGalv", .002).rot(z=math.degrees(a)-90).move(x, y))
        ps += [rod((c.x, c.y, 1.018), (c.x, c.y, 1.40), .008, "SteelRaw"), stud((c.x, c.y, 1.368), (0, 0, 1), .014, 1), stud((c.x, c.y, 1.0465), (0, 0, -1), .014, 1), stud((c.x, c.y, 1.352), (0, 0, -1), .013, .2), stud((c.x, c.y, 1.0625), (0, 0, 1), .013, .2)]
    return ps

def seal_flush():
    """Flush line from the volute to both glands plus gland drains into the pan."""
    ps = [hexfit((PX+.085, -.070, SH+.183), (0, -.2, 1), .012, .02), box(.03, .026, .026, (PX+.085, -.075, SH+.222), "Stainless", .003)]
    c = (PX+.085, -.075, SH+.222)
    for s in (-1, 1):
        gx = PX+s*.366; e = (gx, -.024, SH+.036)
        ps += tubing([(c[0]+s*.015, c[1], c[2]), (gx+(-.005), c[1], c[2]), (gx, c[1], SH+.10), e], .0055, bend=.035)
        o = PX+s*.20
        ps += [cyl(.010, .07, (o-.035, c[1], c[2]), 'X', "Stainless", .003, 14, slice=9), hexfit((o-.035, c[1], c[2]), (-1, 0, 0), .010, .014), hexfit((o+.035, c[1], c[2]), (1, 0, 0), .010, .014)]
        ps += tubing([(gx, .010, SH-.042), (gx, .010, SH-.10), (gx+s*.06, -.09, SH-.17), (gx+s*.06, -.13, .40), (gx+s*.05, -.17, .345)], .0055, "Copper", bend=.03)
    return ps

def gauge_board(bent=False):
    """Local gauge board on its own post, tubed to the suction nozzle and the discharge spool."""
    bx, by, bz = -1.045, -.36, 1.10; ps = []
    post = [beam(.80, .04, .04, .004, .004, 'Z', (bx, by+.035, DECK+.40), "SteelGalv", 'C'), box(.09, .09, .008, (bx, by+.035, DECK+.004), "SteelGalv", .002), bolt((bx-.032, by+.003, DECK+.008), 'Z', .007), bolt((bx+.032, by+.067, DECK+.008), 'Z', .007)]
    b = [poly(rect(.27, .30, (bx, bz-.01), ch=.03), .004, 'Y', (0, by, 0), "PaintGrey", .0012, 1), poly(rect(.27, .30, (bx, bz-.01), ch=.03)+[], .012, 'Y', (0, by-.008, 0), "PaintGrey", .001, 1, holes=[rect(.262, .292, (bx, bz-.01), ch=.028)])]
    b += move(gauge(.052, .72), bx-.062, by-.034, bz+.052)+move(gauge(.052, .30), bx+.066, by-.034, bz+.052)
    for i, x in enumerate((bx-.062, bx+.066)):
        b += needle_valve((x, by-.034+.0125, bz-.115), (0, 0, 1), (0, -1, 0)); b.append(rod((x, by-.0215, bz-.055), (x, by-.0215, bz-.043), .008, "Brass"))
        b += tubing([(x, by-.0215, bz-.128), (x, by-.0215, bz-.168), (x, by+.02, bz-.185)], .0055)
    b += bolts([(bx+a, by, bz-.01+c) for a in (-.012, .012) for c in (-.125, -.035)], '-Y', .006)          # below the gauges, clear of the sign
    b += move(sign("PRESSURE", .11), bx, by-.0005, bz+.120)
    ps += post
    if bent: rot(b, x=0, z=-14, about=(bx, by, bz)); rot(b, y=9, about=(bx, by, bz-.1))
    ps += b
    x1, x2 = bx-.062, bx+.066
    ps += [*tubing([(x1, by+.02, bz-.185), (x1, by+.055, .88), (-1.02, .10, .88), (-.985, SUC[1]-.05, .93), (SUC[0]-.112, SUC[1], .93)], .0055, bend=.04)]
    if not bent: ps += tubing([(x2, by+.02, bz-.185), (x2, by+.05, bz-.215), (-.80, -.33, .915), (DIS[0]-.112, DIS[1], .915)], .0055, bend=.04)
    else: ps.append(sweep(curve([(x2, by+.02, bz-.185), (x2+.02, by+.0, bz-.23), (-.82, -.40, .80), (-.74, -.47, .74), (-.70, -.49, .79)], 8), .0055, "Stainless", 8))
    return ps

def estop(lean=0):
    """Local stop station on a post beside the motor."""
    x, y = 1.02, -.385; z = 1.02; ps = []
    p = [rod((x, y, DECK), (x, y, z-.06), .017, "SteelGalv", 16), cyl(.045, .008, (x, y, DECK-.001), 'Z', "SteelGalv", .002, 24, slice=9), *[bolt((x+.034*math.cos(a), y+.034*math.sin(a), DECK+.007), 'Z', .005) for a in (.8, 2.4, 3.9, 5.5)]]
    p += [box(.105, .075, .165, (x, y, z), "PaintAccent", .008, 3), box(.112, .008, .172, (x, y-.032, z), "PaintAccent", .003), box(.004, .078, .165, (x+.0545, y, z), "PaintAccent", .002, 1)]
    p += [lathe([(0, 0), (.027, 0), (.027, .010), (.017, .012), (.017, .022), (.030, .026), (.031, .036), (.024, .044), (0, .047)], (x, y-.036, z+.035), '-Y', "PaintRed", .0015, 28, slice=9), tube(.036, .027, .003, (x, y-.036, z+.035), '-Y', "PaintWhite", .0006, 28)]
    p += [lathe([(0, 0), (.015, 0), (.015, .008), (.011, .009), (.011, .015), (0, .016)], (x-.022, y-.036, z-.042), '-Y', "SteelDark", .001, 18, slice=9), lathe([(0, 0), (.013, 0), (.013, .008), (.010, .011), (0, .013)], (x+.022, y-.036, z-.042), '-Y', "EmisAmber", .001, 18, slice=9)]
    p += [bolt((x+a, y-.036, z+b), '-Y', .0036) for a in (-.046, .046) for b in (-.076, .076)]
    for s in (-1, 1): p += [sweep(fillet([(x+s*.045, y-.030, z+.085), (x+s*.045, y-.085, z+.105), (x+s*.045, y-.085, z-.005)], .02, 5), .004, "PaintAccent", 8)]
    p.append(sweep(fillet([(x-.045, y-.085, z+.030), (x+.045, y-.085, z+.030)], .02), .004, "PaintAccent", 8))
    if lean: rot(p, x=0, y=lean, about=(x, y, DECK))
    p += gland((x, y, z-.062), (0, 0, -1), .014, "SteelGalv")
    return wear(p, .68)

def pump_unit():
    ps = [pump_base(), pump_casing(), bearing_end(1), bearing_end(-1), coupling(), motor(), discharge_spool(), suction_bellows(), seal_flush(), gauge_board(), estop()]
    return export("SM_Pump_Unit", ps, col=PUMPCOL)
PUMPCOL = [((0, 0, .165), (2.4, 1.0, .33)), ((-.62, 0, .72), (1.10, .66, .80)), ((.68, 0, .78), (1.02, .50, .90)), ((-.40, -.31, 1.23), (.34, .34, .46)), ((-.84, .31, 1.23), (.34, .34, .46)), ((-1.045, -.36, .85), (.28, .14, .85)), ((1.02, -.39, .75), (.13, .16, .80))]

# ================================================================== SM_Pump_UnitBurst
def noise1(x, s=0): return noise.noise(V3((x, s*7.31, s*3.17)))
HINGE, CURL = (84, 76), (1.0, .60)
def tear_path(r, side, z, o, na, trim=0.0, sd=0, z0=0):
    """Plan curve of the plate from the plastic hinge to the tear (side 0 = right, 1 = left). o = 0 closed .. 1 fully open."""
    th = math.radians(HINGE[side]); L = th*r*(1+.22*o)-trim; x, y, f = r*math.sin(th), -r*math.cos(th), th; out = [(x, y, f, 0.)]; ds = L/na
    for i in range(na):
        s = (i+.5)/na; k1 = CURL[side]*(-15*math.exp(-(s/.28)**2)-4.5-5*s*s)*(1+.18*noise1(z*9, sd+side*3)); f -= ((1-o)/r+o*k1)*ds
        x -= math.cos(f)*ds; y -= math.sin(f)*ds; out.append((x, y, f, -o*CURL[side]*.075*((i+1)/na)**2))
    return [((-1 if side else 1)*a, b, c, d) for a, b, c, d in out]
def torn_shell(r, H, z0, t=.008, mat="SteelGalv", sd=0):
    """Pipe wall split along -Y above z0, plate on both sides peeled outward in ragged petals. Local z 0..H."""
    nz, na = 64, 36; bm = bmesh.new(); grid = []
    for iz in range(nz+1):
        z = H*iz/nz; o = max(0., min(1., (z-z0)/(H*.86-z0))); o = o*o*(3-2*o); row = []
        for side in (0, 1):
            saw = abs(((z*(15+5*side)+1.1*noise1(z*13, sd+side*4)) % 1)-.35); trim = min(1, o*5)*(.004+.045*saw*(.5+.5*noise1(z*15, sd+9+side)+.4)+.010*noise1(z*150, sd+5+side))
            row.append([(x, y, z+dz+.005*o*noise1(i*.22+z*22, sd+2)) for i, (x, y, f, dz) in enumerate(tear_path(r, side, z, o, na, trim, sd))])
        a0, a1 = math.radians(HINGE[0]), 2*math.pi-math.radians(HINGE[1]); back = [(r*math.sin(a), -r*math.cos(a), z) for a in np.linspace(a0, a1, 44)][1:-1]
        grid.append([bm.verts.new(c) for c in row[0][::-1]+back+row[1]])
    for a, b in zip(grid, grid[1:]):
        for i in range(len(a)-1): bm.faces.new((a[i], a[i+1], b[i+1], b[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("torn"); bm.to_mesh(me); bm.free()
    o = bpy.data.objects.new("t", me); bpy.context.scene.collection.objects.link(o); m = o.modifiers.new("s", 'SOLIDIFY'); m.thickness = t; m.offset = 0
    bpy.context.view_layer.update(); r2 = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o)
    return Part(r2, mat, 0, raw=True, smooth=50)
def section_sweep(path, prof, sub=4, frac=(.010, .010), mat="SteelGalv", sd=0):
    """Sweep a (outward offset, z) section along plan points (x, y, nx, ny, dz); both ends are broken like brittle steel."""
    pr = []
    for (a, b), (c, d) in zip(prof, prof[1:]+prof[:1]):
        m = max(1, int(math.hypot(c-a, d-b)/.006)); pr += [(a+(c-a)*i/m, b+(d-b)*i/m) for i in range(m)]
    bm = bmesh.new(); rs = []; n = len(path)
    for i, (x, y, nx, ny, dz) in enumerate(path):
        e = min(i, n-1-i); q = []
        for u, z in pr:
            j = frac[0 if i < n/2 else 1]*(1.2*noise1(u*38+z*30, sd+(i > n/2))+.35*noise1(u*150-z*120, sd+3)) if e == 0 else 0
            q.append(bm.verts.new((x+nx*u-ny*j, y+ny*u+nx*j, z+dz)))
        rs.append(q)
    for a, b in zip(rs, rs[1:]):
        for j in range(len(pr)): bm.faces.new((a[j], a[(j+1) % len(pr)], b[(j+1) % len(pr)], b[j]))
    for r_ in (rs[0], rs[-1]):          # rough fracture face: fan around a displaced centre
        c = sum((v.co for v in r_), V3())/len(r_); v0 = bm.verts.new(c)
        for j in range(len(pr)): bm.faces.new((r_[j], r_[(j+1) % len(pr)], v0))
    return Part(_me2(bm, "sec"), mat, 0, raw=True, smooth=40)
def arc_path(r, a0, a1, n): return [(r*math.sin(math.radians(a)), -r*math.cos(math.radians(a)), math.sin(math.radians(a)), -math.cos(math.radians(a)), 0) for a in np.linspace(a0, a1, n)]
FPROF = [(-.008, 0), (.024, 0), (.024, -GAP), (RF-RP, -GAP), (RF-RP, -GAP-TF), (.024, -GAP-TF), (.004, -GAP-TF-.022), (0, -.047), (-.008, -.047)]

def crust(blobs, voxel=.005, ratio=.3, lump=.008, sd=3):
    ps = []
    for i, (c, r, k) in enumerate(blobs):
        bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1)
        for v in bm.verts: v.co *= 1+.55*noise.noise(v.co*1.3+V3((i*1.37, sd, 0)))
        p = Part(_me2(bm, "blob"), "Growth", 0, raw=True); p.M = Matrix.Translation(c) @ Matrix.Rotation(i*1.9, 4, 'Z') @ Matrix.Diagonal((r, r, r*k, 1)); ps.append(p)
    return cast(ps, "Growth", voxel, 1, ratio, lump, smooth=60, tex=.022)

def burst_spool(top=1.45):
    x, y = DIS; ps = []; z1 = 1.10; H = top-.047-z1; rng = random.Random(5)
    ps += dn200((x, y, 1.0425), (0, 0, -1), nuts=0, neck=.045)          # lower stub flange still bolted to the casing
    for i in range(12): a = 2*math.pi*(i+.5)/12; ps.append(stud((x+PCD*math.cos(a), y+PCD*math.sin(a), 1.0425+GAP+TF), (0, 0, 1), .0125))
    ps.append(torn_shell(RP-.004, H+.01, .045).move(x, y, z1-.012))
    ps += [section_sweep([(a, b, c, d, 0) for a, b, c, d, _ in arc_path(RP, 92, 268, 30)], [(-.004, .12), (.0013, .12), (.0013, .22), (-.004, .22)], frac=(.012, .015), mat="PaintGreen", sd=4).move(x, y, z1)]
    # top flange: rear arc still on the pipe above, both ends opened with the plate, front third gone
    rt, lt = tear_path(RP, 0, H, 1, 30), tear_path(RP, 1, H, 1, 30)
    nrm = lambda P, i, s: (lambda t: (t[1]*s, -t[0]*s))((V3((P[min(i+1, 30)][0]-P[max(i-1, 0)][0], P[min(i+1, 30)][1]-P[max(i-1, 0)][1], 0))).normalized())
    R_ = [(P[0], P[1], *nrm(rt, i, -1), P[3]) for i, P in enumerate(rt)][:17]; L_ = [(P[0], P[1], *nrm(lt, i, 1), P[3]) for i, P in enumerate(lt)][:13]
    path = R_[::-1]+arc_path(RP, HINGE[0], 360-HINGE[1], 34)[1:-1]+L_; ps.append(section_sweep(path, FPROF, frac=(.030, .024), sd=2).move(x, y, top))
    for i in range(12):
        a = 2*math.pi*(i+.5)/12; fr = math.degrees(math.atan2(math.cos(a), -math.sin(a))) % 360     # angle from -Y towards +X
        if 84 < fr < 280:
            q = (x+PCD*math.cos(a), y+PCD*math.sin(a))
            if i in (1, 5): ps.append(stud((*q, top-GAP-TF-.004), (.25, .1, -1), .0125, 1.8)); continue
            ps += [stud((*q, top-GAP-TF), (0, 0, -1), .0125), rod((*q, top-.03), (*q, top), .0085, "SteelDark", 8)]
    for P in (R_[9], L_[7]):                                            # stretched studs left in the opened ends
        q = V3((x+P[0]+P[2]*.0375, y+P[1]+P[3]*.0375, top+P[4])); ps += [stud(q-V3((0, 0, GAP+TF)), (.06, 0, -1), .0125, 1.2), rod(q-V3((0, 0, .02)), q+V3((.004, -.003, .018)), .0078, "SteelRaw", 8)]
    fl = [section_sweep(arc_path(RP, -58, 14, 20), FPROF, frac=(.026, .026), sd=11)]; rot(fl, x=180, z=205); ps += move(fl, -.02, -.215, DECK+.002)
    # blown gasket: a flat rag still caught on the left end
    g = curve([(x-.135, y+.03, top-.004), (x-.150, y-.045, top-.010), (x-.165, y-.085, top-.075), (x-.158, y-.092, top-.150), (x-.172, y-.080, top-.215)], 8)
    ps += [sweep([p+V3((0, s*.004, 0)) for p in g], .0035, "Rubber", 6) for s in (-1, 0, 1)]
    for p in ((-.20, -.34, DECK+.012), (-.08, -.37, DECK+.012), (.17, -.385, DECK+.012), (.30, -.36, DECK+.012), (-.52, -.462, .166), (.24, -.468, .166), (.62, -.455, .166)):
        d = V3((rng.uniform(-1, 1), rng.uniform(-1, 1), .08)); ps += [stud(p, d, .0125, rng.uniform(.6, 2.6)), rod(V3(p), V3(p)-d.normalized()*rng.uniform(.02, .05), .0085, "SteelDark", 8)]
    # scale grows only where the leak ran: split -> flange joint -> down the nozzle -> pan edge -> plinth face
    U, G = rng.uniform, rng.gauss; B = []
    on = lambda rad, a, z, sz, k=.8: B.append(((x+rad*math.sin(a), y-rad*math.cos(a), z), sz, k))
    for _ in range(150): d = abs(G(0, 1)); on(RP-.001, G(0, .30), 1.093+.034*min(d, 1.1), U(.006, .013)*(1.25-.3*min(d, 1.5)))                   # below the split
    for _ in range(170): a = G(-.05, .42); on(U(.115, RF), a, 1.071, U(.006, .014)*(1.2-abs(a)*.7), .6)                        # on the flange
    for _ in range(190): a = G(-.05, .36); on(RF+.001, a, U(1.004, 1.068), U(.007, .014)*(1.2-abs(a)*.7), 1.1)                 # over the rim
    for a0, z1_, w in ((-.52, .90, .7), (-.24, .74, 1.0), (.06, .83, .8), (.33, .72, 1.1)):                                    # runs down the nozzle
        for q in np.arange(1.0, z1_, -.0042):
            t = (1.0-q)/(1.0-z1_); aa = a0+.09*math.sin(q*23+a0*9)
            for _ in range(2 if t < .5 else 1): on(.117+.006*(1-t), aa+G(0, .055)*(1.3-t), q, w*U(.007, .012)*(1.15-.6*t), 1.2)
    ps.append(crust(B, .0042, .26, .007))
    B = [((x+G(.02, .105), -.335+max(-.065, min(.09, G(0, .040))), DECK+.002), U(.008, .022), .5) for _ in range(230)]
    for a0, w in ((-.10, 1), (-.02, 1.3), (.07, .9), (.13, .7)):
        for q in np.arange(.325, .165, -.005): B.append(((x+a0+.012*math.sin(q*40)+G(0, .008), -.405-.004*U(0, 1), q), w*U(.008, .014), 1.2))
    B += [((x+G(.02, .13), -.452+max(-.045, min(.04, G(0, .025))), .151), U(.008, .022), .5) for _ in range(190)]
    ps.append(crust(B, .005, .26, .009))
    return ps

def pump_unit_burst():
    ps = [pump_base(), pump_casing(), bearing_end(1), bearing_end(-1), coupling(), motor(), burst_spool(), suction_bellows(), seal_flush(), gauge_board(True), estop(7)]
    ps.append(move(sign("P102", .40), .62, -.5, .075))
    return export("SM_Pump_UnitBurst", ps, col=PUMPCOL)

# ================================================================== DN200 pipe kit
def pipe200(L, name):
    long = L > 2; tail = [(.500, .020, "PaintGreen", dict(arrow=0))] if long else [(.655, .016, "PaintGreen", dict(arrow=0))]
    ps = [*line(.045, L-.045, RP, "SteelGalv", ([(.60, .15, "PaintGreen", dict(ang=-28, size=(.105, .052))), (2.10, .06, "PaintGreen", dict(arrow=0))] if long else [(.575, .115, "PaintGreen", dict(size=(.082, .044)))])+tail, k=1.35), *dn200((0, 0, 0), (-1, 0, 0)), *dn200((L, 0, 0), (1, 0, 0))]
    if long:
        ps += [bead(RP, (1.42, 0, 0), (1, 0, 0))]
        # sampling point: weldolet, ball valve with lever, capped spout; maker's plate
        x = 1.86; y0 = -RP
        ps += [lathe([(.012, 0), (.030, 0), (.022, .018), (.012, .022), (.012, 0)], (x, y0+.004, 0), '-Y', "SteelGalv", .002, 20, slice=9), hexfit((x, y0-.016, 0), (0, -1, 0), .016, .02, "SteelRaw"), box(.034, .046, .034, (x, y0-.056, 0), "Brass", .006, 2),
               hexfit((x, y0-.078, 0), (0, -1, 0), .017, .014, "Brass"), cyl(.007, .018, (x, y0-.056, .014), 'Z', "SteelRaw", .001, 12), poly([(-.009, -.008), (.07, -.008), (.105, .0), (.105, .014), (.07, .010), (-.009, .008)], .004, 'Z', (x, y0-.056, .031), "PaintAccent", .001),
               *pipe([(x, y0-.088, 0), (x, y0-.115, 0), (x, y0-.115, -.045)], .009, "Brass", weld=False), hexfit((x, y0-.115, -.040), (0, 0, -1), .013, .020, "Brass")]
        ps += rot([wear(wrap([(1.16, -.024), (1.26, -.024), (1.26, .024), (1.16, .024)], RP+.001, .0015, "Stainless"), .2)], x=-22)
    return export(name, ps, col=[((L/2, 0, 0), (L, .23, .23))])
def elbow200():
    r = .30; arc = [(r*math.sin(a), 0, r-r*math.cos(a)) for a in np.linspace(.13, math.pi/2-.13, 28)]
    P = [(.028, 0, 0)]+arc+[(r, 0, r-.028)]
    ps = [hollow(P, RP, .008, n=PN), *dn200((0, 0, 0), (-1, 0, 0), neck=.036), *dn200((r, 0, r), (0, 0, 1), neck=.036)]
    q = V3((r*math.sin(.785), 0, r-r*math.cos(.785))); n = V3((1, 0, -1)).normalized()   # drain boss with plug on the outside of the bend
    ps += place([lathe([(0, 0), (.026, 0), (.019, .020), (0, .020)], (0, 0, 0), 'Z', "SteelGalv", .002, 20, slice=9), hexfit((0, 0, .018), (0, 0, 1), .014, .018, "SteelDark")], q+n*(RP-.004), n)
    return export("SM_Pipe200_Elbow", ps, col=[((.10, 0, .03), (.22, .23, .23)), ((.27, 0, .20), (.23, .23, .22))])
def tee200():
    L = .60; h = .30
    c = L/2; bm = bmesh.new(); n = 96; f0, br = [], []            # structured forged tee: clean run, clean branch, blended crotch
    for i in range(n):
        a = 2*math.pi*i/n; ca, sa = math.cos(a), math.sin(a); k = ca*ca; z0 = RP*abs(ca)
        A = V3((c+(RP+.045*k)*ca, (RP+.045*k)*sa, math.sqrt(max(0, RP**2-((RP+.045*k)*sa)**2)))); A.y *= .9965; A.z *= .9965; C = V3((c+RP*ca, RP*sa, z0)); B_ = V3((c+RP*ca, RP*sa, z0+.045*k+.002))
        f0.append([bm.verts.new(A*(1-t)**2+C*2*t*(1-t)+B_*t*t) for t in np.linspace(0, 1, 7)]+[bm.verts.new((c+RP*ca, RP*sa, q)) for q in (z0+(h-.045-z0)*.55 if z0 < .2 else .2, h-.045)])
    for a, b in zip(f0, f0[1:]+f0[:1]):
        for j in range(len(a)-1): bm.faces.new((a[j], b[j], b[j+1], a[j+1]))
    ps = [Part(_me2(bm, "tee"), "SteelGalv", 0, raw=True, smooth=75), skin(.045, L-.045, RP, k=1.35),
          *dn200((0, 0, 0), (-1, 0, 0)), *dn200((L, 0, 0), (1, 0, 0)), *dn200((L/2, 0, h), (0, 0, 1))]
    ps += [lathe([(0, 0), (.034, 0), (.024, .022), (0, .022)], (L/2, -RP+.004, 0), '-Y', "SteelGalv", .002, 24, slice=9), hexfit((L/2, -RP-.016, 0), (0, -1, 0), .022, .024, "SteelRaw"), rod((L/2, -RP-.034, 0), (L/2, -RP-.060, 0), .011, "SteelRaw", 12)]
    return export("SM_Pipe200_Tee", ps, col=[((L/2, 0, 0), (L, .23, .23)), ((L/2, 0, .20), (.23, .23, .2))])

def valve200():
    """Wedge gate valve, stem horizontal towards -Y. Wheel hub mounts at (0.30, -0.560, 0)."""
    L = .60; c = L/2; m = "PaintGrey"
    prof = [(0, .03), (.112, .03), (.112, .10), (.128, .15), (.150, .205), (.155, .25), (.155, .35), (.150, .395), (.128, .45), (.112, .50), (.112, .57), (0, .57)]
    body = [lathe(prof, (0, 0, 0), 'X', m, 0, 72)]
    ov = lambda w, h, n=28: [(c+w/2*math.copysign(abs(math.cos(a))**.8, math.cos(a)), h/2*math.copysign(abs(math.sin(a))**.8, math.sin(a))) for a in np.linspace(0, 2*math.pi, n, endpoint=False)]
    body += [poly(ov(.185, .300), .215, 'Y', (0, -.215, 0), m, .003), poly(ov(.250, .345), .030, 'Y', (0, -.236, 0), m, .003), cyl(.05, .06, (c, .14, 0), 'Y', m, .006, 24)]
    body += [box(.026, .17, .030, (c, -.10, t*.162), m, .004) for t in (-1, 1)]
    bon = [poly(ov(.250, .345), .028, 'Y', (0, -.268, 0), m, .003), lathe([(0, 0), (.100, 0), (.088, .03), (.052, .062), (.040, .085), (.040, .115), (0, .115)], (c, -.262, 0), '-Y', m, 0, 36)]
    for s in (-1, 1): bon.append(sweep(fillet([(c+s*.062, -.285, 0), (c+s*.072, -.40, 0), (c+s*.045, -.490, 0), (c, -.505, 0)], .05, 6), .0165, m, 12))
    bon += [cyl(.036, .050, (c, -.475, 0), '-Y', m, .004, 28)]
    ps = [cast(body, m, .0055, 6, .16), cast(bon, m, .0045, 5, .2), poly([(c+(x-c)*.98, z*.985) for x, z in ov(.250, .345)], .008, 'Y', (0, -.243, 0), "Rubber", 0)]
    for a in np.linspace(0, 2*math.pi, 12, endpoint=False):
        a += math.pi/12; x, z = c+.108*math.copysign(abs(math.cos(a))**.8, math.cos(a)), .155*math.copysign(abs(math.sin(a))**.8, math.sin(a))
        ps += [stud((x, -.268, z), (0, -1, 0), .0115, 1.5), stud((x, -.204, z), (0, 1, 0), .0105, .4)]
    # gland follower, stem, stem nut, position plate
    ps += [poly([(c+x, z) for x, z in slot(.105, .058)], .012, 'Y', (0, -.392, 0), "SteelRaw", .002), cyl(.022, .02, (c, -.390, 0), '-Y', "SteelRaw", .002, 20)]
    ps += [stud((c+s*.038, -.392, 0), (0, -1, 0), .008, 1.8) for s in (-1, 1)]+[rod((c+s*.038, -.36, 0), (c+s*.038, -.392, 0), .0045) for s in (-1, 1)]
    st = [(.0135, -.36)]; 
    ps.append(lathe([(0, 0)]+[(.0135 if i % 2 else .0118, .004*i) for i in range(1, 46)]+[(.012, .185), (0, .185)], (c, -.365, 0), '-Y', "SteelRaw", 0, 16, slice=9))
    ps += [lathe([(.0135, 0), (.030, 0), (.030, .012), (.022, .016), (.022, .026), (.0135, .026), (.0135, 0)], (c, -.523, 0), '-Y', "Brass", .0015, 24, slice=9)]
    q = [box(.0025, .115, .020, (c+.0855, -.372, 0), "Stainless", .0006, 1, slice=9)]+[box(.0008, .0010, .008, (c+.0871, -.332-.01*i, .004), "PlasticBlack", 0, 1, slice=9) for i in range(9)]+[bolt((c+.0867, y, 0), 'X', .004) for y in (-.323, -.421)]
    ps += wear(q, .3); ps += [cyl(.019, .012, (c, -.440, 0), '-Y', "PaintRed", .002, 20, slice=9)]
    for d, q in (((-1, 0, 0), 0), ((1, 0, 0), L)): ps += dn200((q, 0, 0), d, paint=m, weld=False, neck=.05)
    # cast-in rating marks: DN disc and flow arrow pads on the body side facing the player
    ps += [cyl(.030, .0035, (c-.0, .198, 0), 'Y', m, .001, 24), stud((c, .2005, 0), (0, 1, 0), .013, .2)]
    return export("SM_Pipe200_Valve", ps, col=[((c, 0, 0), (L, .30, .34)), ((c, -.33, 0), (.24, .40, .30))])

def valve_wheel():
    """Cast handwheel, spin axis -Y, hub bore centred on the origin (stem nut side at y = +0.02)."""
    r = .185; m = "PaintRed"; n = 180; bm = bmesh.new(); rs = []
    for i in range(n):
        a = 2*math.pi*i/n; g = .5+.5*math.cos(a*18); row = []          # 18 finger grips on the back of the rim
        for j in range(14):
            b = 2*math.pi*j/14; kr = .0140+.0024*g*max(0, math.sin(b+.5))**1.5; row.append(bm.verts.new(((r+math.cos(b)*kr)*math.cos(a), math.sin(b)*kr-.030, (r+math.cos(b)*kr)*math.sin(a))))
        rs.append(row)
    for i in range(n):
        a, b = rs[i], rs[(i+1) % n]
        for j in range(14): bm.faces.new((a[j], a[(j+1) % 14], b[(j+1) % 14], b[j]))
    rimp = Part(_me2(bm, "rim"), m, 0, raw=True, smooth=60); q = [lathe([(0, 0), (.036, 0), (.036, .008), (.030, .014), (.028, .034), (0, .034)], (0, .018, 0), '-Y', m, 0, 32)]
    for i in range(5):
        a = 90+72*i; sp = poly([(.018, -.013), (.09, -.0095), (r, -.013), (r, .013), (.09, .0095), (.018, .013)], .013, 'Y', (0, -.0065, 0), m, .003, 2); sp2 = poly([(.02, -.0035), (r, -.0035), (r, .0035), (.02, .0035)], .022, 'Y', (0, -.006, 0), m, .001)
        for p in (sp, sp2): p.M = Matrix(((1, 0, 0, 0), (-.150, 1, 0, .002), (0, 0, 1, 0), (0, 0, 0, 1))) @ p.M; p.rot(y=-a); q.append(p)
    ps = [rimp, cast(q, m, .0032, 4, .34)]
    ps += [box(.021, .020, .021, (0, -.018, 0), "SteelRaw", .002), stud((0, -.0165, 0), (0, -1, 0), .0155, 1.4, "SteelRaw"), cyl(.024, .003, (0, -.0145, 0), '-Y', "SteelRaw", .0008, 24)]
    # direction arrows on two spokes' web: open / shut plate riveted to the hub shoulder
    ring_pl = [wear(box(.040, .0016, .013, (0, -.0275, .098), "Stainless", .0005, 1, slice=9), .2), bolt((-.016, -.028, .098), '-Y', .0022), bolt((.016, -.028, .098), '-Y', .0022), box(.018, .0006, .0022, (0, -.0286, .098), "PlasticBlack", 0, 1, slice=9)]
    ps += ring_pl
    return export("SM_Valve_Wheel", ps, col=None)

def jacket_shell(L, r0, r1, sd=0, pitch=.125, puff=.014, straps=(), lap=None, mat="Foil", res=.0125, r_end=None):
    """Quilted insulation jacket along X from 0 to L. r0 = pipe radius closed by the end cuffs, r1 = nominal outer radius."""
    rr = random.Random(sd); nx = max(10, int(L/res)); C = 2*math.pi*r1; nt = int(C/res); nc = max(4, round(C/pitch)); pu = L/max(1, round(L/pitch)); cell = {}
    bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); rows = []
    X = [0]+[L*i/nx for i in range(nx+1)]+[L]
    for i, u in enumerate(X):
        end = min(u, L-u); cuff = min(1, max(0, end)/.045)**.5; row = []
        for j in range(nt):
            a = 2*math.pi*j/nt; if_ = (i == 0 or i == len(X)-1)
            cu, cv = u/pu, (j/nt)*nc; ku, kv = int(cu), int(cv) % nc; fu, fv = abs((cu % 1)-.5)*2, abs((cv % 1)-.5)*2
            amp = cell.setdefault((ku, kv), rr.uniform(.65, 1.25)); q = puff*amp*(1-fu**5)*(1-fv**5)
            n = V3((u*9, math.cos(a)*2.6+sd, math.sin(a)*2.6)); w = .0045*noise.noise(n)+.0022*noise.noise(n*3.1)
            crease = .0022*math.sin((fu*5+cv*2+amp*9)*2.2)*(max(fu, fv)**3)*(1-max(fu, fv)**12)*4*rr.uniform(.6, 1.)
            cin = sum(math.exp(-((u-s)/.017)**2) for s in straps); pl = .0025*math.sin(j*.9+sd)*sum(math.exp(-((u-s)/.05)**2) for s in straps)
            sag = .007*max(0, -math.sin(a))
            rad = (r0-(.004) if if_ else r0+(r1-r0)*(.45+.55*cuff)+(q+w+crease+sag)*cuff*(1-.9*min(1, cin))-.012*min(1, cin)+pl*cuff)
            row.append(bm.verts.new((u, rad*math.cos(a), rad*math.sin(a))))
        rows.append(row)
    for i in range(len(rows)-1):
        for j in range(nt):
            k = (j+1) % nt; f = bm.faces.new((rows[i][j], rows[i][k], rows[i+1][k], rows[i+1][j]))
            for l, (a, b) in zip(f.loops, ((j, i), (j+1, i), (j+1, i+1), (j, i+1))): l[uvl].uv = (X[b], a/nt*C)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces); me = bpy.data.meshes.new("jk"); bm.to_mesh(me); bm.free()
    return Part(me, mat, 0, raw=True, uv=True, smooth=80)
def strap(x, r, ang=-60, w=.022, mat="Stainless", tail=True):
    """Tensioned band with a buckle and loose tail."""
    ps = [tube(r+.0014, r-.001, w, (x-w/2, 0, 0), 'X', mat, .0004, 48)]; b = [box(w*1.7, .010, .028, (x, -r-.004, 0), "SteelDark", .002, 1), rod((x-w*.95, -r-.010, .006), (x+w*.95, -r-.010, .006), .0032, "SteelRaw", 8)]
    if tail: b.append(sweep(curve([(x, -r-.008, -.012), (x+.002, -r-.013, -.030), (x-.003, -r-.022, -.048)], 5), .003, mat, 6, radii=None))
    return ps+rot(b, x=ang)
def lacing(x0, x1, r, ang, sd=0, pitch=.052):
    """Closing flap with lacing hooks and zig-zag wire along a jacket seam."""
    n = int((x1-x0)/pitch); ps = []; rr = random.Random(sd)
    ps.append(rot([wrap([(x0+.01, -.030), (x1-.01, -.030), (x1-.01, .022), (x0+.01, .022)], r+.0015, .004, "Foil", .008)], x=ang)[0]); hk = []; P = []
    for i in range(n+1):
        x = x0+.02+(x1-x0-.04)*i/n
        for s in (-1, 1): hk.append(lathe([(0, 0), (.0065, 0), (.0065, .003), (.0028, .004), (.0028, .0095), (.0055, .010), (.0055, .0115), (0, .012)], (x, -r-.005, s*.018), '-Y', "Stainless", 0, 10, slice=9))
        P.append((x, -r-.0115+rr.uniform(-.001, .001), (.018 if i % 2 else -.018)))
    hk.append(sweep(P, .0013, "Stainless", 5)); return ps+rot(hk, x=ang)

def foil250():
    L = 2.5; ps = [tube(RP, RP-.008, L-.09, (.045, 0, 0), 'X', "SteelGalv", 0, 32), *dn200((0, 0, 0), (-1, 0, 0)), *dn200((L, 0, 0), (1, 0, 0))]; ps[0].slice = .3
    J = [(.13, .86, 1), (.862, 1.60, 2), (1.602, 2.37, 3)]
    for a, b, sd in J:
        l = b-a; st = (.10, l/2+.02*(sd-2), l-.10); ps.append(jacket_shell(l, RP, .168, sd, straps=st, res=.0145).move(a)); ps += [strap(a+s, .1665, -48-18*((sd+i) % 3)) for i, s in enumerate(st)]
        ps += lacing(a+.02, b-.02, .186, 34)
    tag = [box(.10, .0016, .055, (0, 0, 0), "Stainless", .0006, 1, slice=9), box(.07, .0006, .008, (0, -.0011, .010), "PlasticBlack", 0, 1, slice=9), box(.05, .0006, .004, (-.01, -.0011, -.008), "PlasticBlack", 0, 1, slice=9)]; rot(wear(tag, .3), x=-3)
    ps += move(tag, 1.30, -.200, -.03)+[rod((1.265, -.200, -.005), (1.262, -.182, .055), .0011, "Stainless", 5), rod((1.335, -.200, -.005), (1.338, -.182, .055), .0011, "Stainless", 5)]
    return export("SM_Pipe200_Foil250", ps, col=[((L/2, 0, 0), (L, .36, .36))])

def clamp200(m="SteelGalv", ears='Z'):
    """Two-piece pipe clamp around the X axis, 50 mm wide, ears up/down."""
    t = .007; w = .050; ps = []
    for s in (-1, 1):
        arc = [(s*(RP+.0025)*math.cos(a), (RP+.0025)*math.sin(a)) for a in np.linspace(-1.44, 1.44, 45)]; arc2 = [(s*(RP+.0025+t)*math.cos(a), (RP+.0025+t)*math.sin(a)) for a in np.linspace(1.40, -1.40, 45)]
        e = .046; o = [(s*.0065, -RP-e)]+[(s*.0065, -RP+.0010)]+arc+[(s*.0065, RP-.001), (s*.0065, RP+e), (s*(.0065+t), RP+e), (s*(.0065+t), RP+.009)]+arc2+[(s*(.0065+t), -RP-.009), (s*(.0065+t), -RP-e)]
        ps.append(poly(o if s > 0 else o[::-1], w, 'X', (-w/2, 0, 0), m, .0014, 1))
    for z in (-1, 1): ps += [stud((0, .0135, z*(RP+.030)), (0, 1, 0), .012, 1), stud((0, -.0135, z*(RP+.030)), (0, -1, 0), .012, .2), rod((0, -.014, z*(RP+.030)), (0, .014, z*(RP+.030)), .0065)]
    ps.append(tube(RP+.0026, RP+.0002, .060, (-.030, 0, 0), 'X', "Rubber", 0, PN)); return ps
def hanger200():
    """Clevis clamp, eye nut, turnbuckle, rod and beam clamp. Rod top at z = 0.90."""
    ps = clamp200(); z0 = RP+.030
    ps += [poly([(-.016, z0-.022), (.016, z0-.022), (.020, z0+.03), (.012, z0+.062), (-.012, z0+.062), (-.020, z0+.03)], .0115, 'X', (-.00575, 0, 0), "SteelDark", .003).rot(z=90), cyl(.017, .04, (0, 0, z0+.052), 'Z', "SteelDark", .003, 18)]
    ps += [rod((0, 0, z0+.08), (0, 0, .905), .0080, "SteelGalv", 12)]
    tb = z0+.19; ps += [cyl(.015, .026, (0, 0, tb), 'Z', "SteelDark", .002, 6), cyl(.015, .026, (0, 0, tb+.13), 'Z', "SteelDark", .002, 6), *[box(.007, .012, .13, (s*.0145, 0, tb+.078), "SteelDark", .002) for s in (-1, 1)], stud((0, 0, tb-.0), (0, 0, -1), .013, .1), stud((0, 0, tb+.156), (0, 0, 1), .013, .1)]
    # beam clamp: jaw hooked over a flange, set screw, retaining strap
    ps += [poly([(-.055, .845), (.030, .845), (.030, .872), (-.030, .872), (-.030, .902), (.030, .902), (.030, .925), (-.055, .925)], .045, 'X', (-.0225, 0, 0), "SteelDark", .004), stud((0, 0, .845), (0, 0, -1), .0135, .2), stud((0, .016, .925), (0, 0, 1), .010, 1.4), rod((0, .016, .90), (0, .016, .93), .006)]
    return export("SM_Pipe200_Hanger", ps, col=None)
def stand200(H=.80, name="SM_Pipe200_Stand"):
    """Adjustable floor stand: rolled saddle with strap, screw jack, box post, gusseted base. Floor at z = -H."""
    m = "PaintDark"; t = .010
    arc = lambda r, a0, a1, n=33: [(r*math.cos(math.radians(a)), r*math.sin(math.radians(a))) for a in np.linspace(a0, a1, n)]
    ps = [poly(arc(RP+.002+t, 200, 340)+arc(RP+.002, 340, 200), .13, 'X', (-.065, 0, 0), m, .002), tube(RP+.0018, RP+.0002, .14, (-.07, 0, 0), 'X', "Rubber", 0, PN)]
    ps += [poly([(-.085, -.155), (.085, -.155), (.106, -.075), (.0, -RP-.004), (-.106, -.075)][::1], .010, 'X', (x-.005, 0, 0), m, .002) for x in (-.038, .038)] if False else []
    for x in (-.040, .040): ps.append(poly([(-.075, -.168), (.075, -.168)]+[(q[0], q[1]) for q in arc(RP+.006, 318, 222, 13)], .010, 'X', (x-.005, 0, 0), m, .0025))
    ps += [box(.13, .17, .012, (0, 0, -.172), m, .003), cyl(.021, .17, (0, 0, -.330), 'Z', "SteelRaw", .001, 20)]
    ps += [lathe([(.0212, .0045*i) if i % 2 else (.0235, .0045*i) for i in range(28)]+[(0, .1215), (0, 0), (.0235, 0)], (0, 0, -.310), 'Z', "SteelRaw", 0, 16, slice=9)]
    ps += [cyl(.040, .028, (0, 0, -.318), 'Z', "SteelDark", .003, 6), cyl(.034, .018, (0, 0, -.196), 'Z', "SteelDark", .003, 6)]
    ps += [poly(rect(.080, .080, ch=.010), H-.345, 'Z', (0, 0, -H+.012), m, .003), box(.100, .100, .012, (0, 0, -.326), m, .003), poly(rect(.23, .23, ch=.025), .014, 'Z', (0, 0, -H), m, .003)]
    for a in (0, 90, 180, 270): ps += rot([poly([(.038, -H+.013), (.100, -H+.013), (.100, -H+.030), (.045, -H+.14), (.038, -H+.14)], .009, 'Y', (0, -.0045, 0), m, .002)], z=a)
    ps += [stud((x, y, -H+.014), (0, 0, 1), .014, 1.8) for x in (-.085, .085) for y in (-.085, .085)]
    # hold-down strap
    ps += [poly([(RP+.030, -.022), (RP+.030, -.016), (RP+.0085, -.016)]+arc(RP+.0075, 0, 180, 45)+[(-RP-.0085, -.016), (-RP-.030, -.016), (-RP-.030, -.022), (-RP-.0025, -.022)]+arc(RP+.0022, 180, 0, 45)+[(RP+.0025, -.022)], .040, 'X', (-.020, 0, 0), "SteelGalv", .001, 1)]
    for s in (-1, 1): ps += [box(.05, .036, .010, (0, s*(RP+.016), -.030), m, .002), stud((0, s*(RP+.020), -.016), (0, 0, 1), .010, 1.2), stud((0, s*(RP+.020), -.035), (0, 0, -1), .009, .2)]
    return export(name, ps, col=[((0, 0, -(H+.10)/2), (.14, .16, H-.10))])

# ------------------------------------------------------------------ DN80 rack
R8 = .0445
Z8 = (-.33, -.165, 0, .165, .33)                                               # brine supply, brine return, coolant, fire water, hot line
M8 = ("SteelGalv", "SteelGalv", "SteelGalv", "PaintRed", "SteelGalv")
J8 = (0, 3)                                                                    # lines whose bolted joint sits on the module boundary; the others are welded there, so no two neighbours carry a flange at one station
def dn80(at, d, m="SteelGalv", nuts=8):
    ps = [lathe([(R8-.006, 0), (.060, 0), (.060, -.002), (.085, -.002), (.085, -.018), (.060, -.018), (.0545, -.022), (R8+.001, -.034), (R8-.006, -.034), (R8-.006, 0)], mat=m, bv=.0016, n=64, seg=1, slice=9), bead(R8, (0, 0, -.034), (0, 0, 1), m, .004, .0022, 18)]
    for i in range(nuts): a = 2*math.pi*(i+.5)/nuts; ps += [stud((.0725*math.cos(a), .0725*math.sin(a), -.018), (0, 0, -1), .0085), rod((.0725*math.cos(a), .0725*math.sin(a), -.018), (.0725*math.cos(a), .0725*math.sin(a), 0), .006, "SteelDark", 10)]
    return place(ps, at, d)
def pair80(x, y, z, m="SteelGalv"):
    """Bolted joint inside a module: two weld-neck flanges face to face."""
    return dn80((x-.0012, y, z), (1, 0, 0), m)+dn80((x+.0012, y, z), (-1, 0, 0), m)
def strut(L, at, axis='Z', open_='-Y', mat="SteelGalv", w=.041):
    """Slotted unistrut channel, lips and slots modelled; back plate on the wall side."""
    h = w; t = .0027; o = [(-w/2, h), (-w/2, 0), (-w/2+.0095, 0), (-w/2+.0095, .007), (-w/2+.0068, .007), (-w/2+.0068, t), (-w/2+t, t), (-w/2+t, h-t), (w/2-t, h-t), (w/2-t, t), (w/2-.0068, t), (w/2-.0068, .007), (w/2-.0095, .007), (w/2-.0095, 0), (w/2, 0), (w/2, h)]
    p = poly(o, L, 'Z', (0, -h, -L/2), mat, .0006, 1); p.slice = .3
    if axis == 'X': p.rot(y=90)
    return p.move(*at)
def ball80(x, y, z, m="PaintGreen", turn=0):
    """Two-piece flanged ball valve, 0.19 face to face, lever towards -Y. turn: lever angle, 0 = open (along the pipe)."""
    ps = [cast([lathe([(0, -.070), (.050, -.070), (.053, -.055), (.064, -.036), (.069, -.012), (.069, .012), (.064, .036), (.053, .055), (.050, .070), (0, .070)], (0, 0, 0), 'X', m, 0, 64), cyl(.027, .086, (0, 0, 0), '-Y', m, .002, 32)], m, .0036, 4, .32)]
    for s in (-1, 1):
        ps += [lathe([(.040, 0), (.060, 0), (.060, .002), (.085, .002), (.085, .018), (.056, .020), (.050, .030), (.040, .030), (.040, 0)], (s*.095, 0, 0), '-X' if s > 0 else 'X', m, .0018, 72, slice=9)]
        ps += [k for i in range(8) for a in (2*math.pi*(i+.5)/8,) for k in (stud((s*.077, .0725*math.cos(a), .0725*math.sin(a)), (-s, 0, 0), .0085, .3),)]
    ps += [tube(.077, .058, .010, (.022, 0, 0), 'X', m, .002, 72), tube(.077, .058, .010, (.0345, 0, 0), 'X', m, .002, 72)]+[stud((.0445, .068*math.cos(a), .068*math.sin(a)), (1, 0, 0), .0072, .8) for a in np.linspace(.26, .26+2*math.pi, 8, endpoint=False)]
    ps += [poly(rect(.066, .066, ch=.014), .010, 'Y', (0, -.095, 0), m, .0025), *[bolt((e*.023, -.095, f*.023), '-Y', .0052) for e in (-1, 1) for f in (-1, 1)], cyl(.0165, .010, (0, -.095, 0), '-Y', "SteelRaw", .0015, 32), box(.011, .018, .011, (0, -.110, 0), "SteelRaw", .001)]
    lev = [poly([(-.022, -.015), (.018, -.015), (.060, -.011), (.205, -.011), (.205, .011), (.060, .011), (.018, .015), (-.022, .015)], .006, 'Y', (0, -.1165, 0), "PaintAccent", .0016), poly(slot(.118, .027, (.154, 0), 8), .014, 'Y', (0, -.1205, 0), "Rubber", .004, 3), poly([(-.022, .010), (-.004, .010), (-.004, .030), (-.022, .030)], .006, 'Y', (0, -.1165, 0), "PaintAccent", .0015), stud((0, -.1165, 0), (0, -1, 0), .0085, .5)]
    ps += rot(lev, y=turn)+[cyl(.0042, .016, (-.030, -.095, .004), '-Y', "SteelRaw", .0008, 14)]
    return move(ps, x, y, z)+dn80((x-.0975, y, z), (1, 0, 0))+dn80((x+.0975, y, z), (-1, 0, 0))
def coupling80(x, y, z, m="PaintDark", tilt=30):
    """Grooved-pipe coupling: two cast half shells drawn together by two track bolts."""
    ps = [lathe([(R8-.002, -.026), (.0565, -.026), (.061, -.021), (.061, -.009), (.0640, -.006), (.0640, .006), (.061, .009), (.061, .021), (.0565, .026), (R8-.002, .026), (R8-.002, -.026)], (0, 0, 0), 'X', m, .0012, 72, 1, 9)]
    for s in (-1, 1):
        ps += [poly([(-.020, .054), (.020, .054), (.020, .080), (.013, .092), (-.013, .092), (-.020, .080)], .019, 'Y', (0, .0025 if t > 0 else -.0215, 0), m, .003).rot(x=0 if s > 0 else 180) for t in (-1, 1)]
        ps += [rod((0, -.026, s*.077), (0, .026, s*.077), .0058, "SteelRaw", 14), stud((0, -.0215, s*.077), (0, -1, 0), .0098, .9), lathe([(0, 0), (.0105, 0), (.0105, .005), (.007, .009), (0, .009)], (0, .0215, s*.077), 'Y', "SteelDark", .001, 24, slice=9)]
    return move(rot(ps, x=tilt), x, y, z)
def strainer80(x, y, z, m="PaintGreen"):
    """Y strainer: cast body, basket leg pointing down and forward, bolted cover with a blow-off plug."""
    d = V3((.52, -.26, -.80)).normalized(); leg = place([cyl(.040, .132, (0, 0, 0), 'Z', m, 0, 40), cyl(.056, .012, (0, 0, .120), 'Z', m, .002, 40)], (-.030, 0, .006), d)
    ps = [cast([lathe([(0, -.112), (.050, -.112), (.052, -.080), (.060, -.040), (.060, .040), (.052, .080), (.050, .112), (0, .112)], (0, 0, 0), 'X', m, 0, 56), *leg], m, .0036, 4, .32)]
    cap = [cyl(.056, .003, (0, 0, .1325), 'Z', "Rubber", 0, 56, slice=9), cyl(.056, .013, (0, 0, .1360), 'Z', m, .002, 72, slice=9), hexfit((0, 0, .1490), (0, 0, 1), .017, .018, "SteelRaw")]+[k for i in range(4) for a in (math.pi/2*(i+.5),) for k in (stud((.0465*math.cos(a), .0465*math.sin(a), .1490), (0, 0, 1), .0078, 1), stud((.0465*math.cos(a), .0465*math.sin(a), .1195), (0, 0, -1), .0072, .2))]
    ps += place(cap, (-.030, 0, .006), d)
    for s in (-1, 1): ps += [lathe([(.040, 0), (.060, 0), (.060, .002), (.085, .002), (.085, .018), (.056, .020), (.050, .032), (.040, .032), (.040, 0)], (s*.130, 0, 0), '-X' if s > 0 else 'X', m, .0018, 72, slice=9)]+[stud((s*.112, .0725*math.cos(a), .0725*math.sin(a)), (-s, 0, 0), .0085, .3) for i in range(8) for a in (2*math.pi*(i+.5)/8,)]
    a = [(.092, -.0618), (.128-.0, -.0618)]; ps += [wear(poly([(-.030, -.012), (.030, -.012), (.030, .012), (-.030, .012)], .0016, 'Y', (0, -.0622, .012), "Brass", .0004, 1), .2)]
    return move(ps, x, y, z)+dn80((x-.1325, y, z), (1, 0, 0))+dn80((x+.1325, y, z), (-1, 0, 0))
def clampfix80(x, y, z, L=.20, ang=24):
    """Emergency leak clamp: stainless shell over a rubber sleeve, closed by a row of bolts."""
    r = R8+.0075; ps = [lathe([(R8-.001, 0), (r, 0), (r, L), (R8-.001, L), (R8-.001, 0)], (-L/2, 0, 0), 'X', "Stainless", .0012, 72, 1, .05), *[tube(r+.0035, r-.002, .012, (q, 0, 0), 'X', "Stainless", .0012, 72) for q in (-L/2+.018, L/2-.030)], tube(R8+.0045, R8-.001, L+.016, (-L/2-.008, 0, 0), 'X', "Rubber", .001, 64)]
    b = [box(L-.012, .026, .012, (0, -r-.012, s*.0155), "SteelRaw", .003, 2) for s in (-1, 1)]+[k for q in (-.066, 0, .066) for k in (rod((q, -r-.014, -.024), (q, -r-.014, .034), .0058, "SteelRaw", 14), stud((q, -r-.014, .0215), (0, 0, 1), .0098, 1.1), stud((q, -r-.014, -.0215), (0, 0, -1), .0098, .1))]
    return move(ps+rot(b, x=-ang), x, y, z)
def gauge80(x, y, z, val=.4):
    """Pressure tapping: weldolet, isolating valve, gauge standing in front of the pipe."""
    f = y-R8; ps = [lathe([(0, 0), (.020, 0), (.013, .012), (0, .012)], (x, f+.003, z), '-Y', "SteelGalv", .001, 24, slice=9), *needle_valve((x, f-.012, z), (0, -1, 0), (1, 0, 0), 1.0, "Stainless")]
    g = f-.064; ps += [box(.018, .018, .024, (x, g, z+.003), "Stainless", .002, 2, slice=9), hexfit((x, g, z+.013), (0, 0, 1), .011, .012, "Brass"), *move(gauge(.040, val), x, g-.0096, z+.105)]; return ps
def chain(pts, mat="SteelGalv", R0=.0038, rr=.0010):
    """Small link chain along a polyline: oval links, every second one turned by 90 degrees."""
    P = [V3(q) for q in pts]; d = 2*(R0*1.45-rr*.6); out = []; s = 0; k = 0; prof = [(R0+rr*math.cos(t), rr*math.sin(t)) for t in np.linspace(0, 2*math.pi, 7)]
    for a, b in zip(P, P[1:]):
        L = (b-a).length
        while s < L:
            p = lathe(prof, (0, 0, 0), 'Z', mat, 0, 12, slice=9); p.M = Matrix.Rotation(math.pi/2*(k % 2), 4, 'Z') @ Matrix.Rotation(math.pi/2, 4, 'X') @ Matrix.Diagonal((1, 1.45, 1, 1)) @ p.M; out += place([p], a+(b-a)*(s/L), b-a); s += d; k += 1
        s -= L
    return out
def hoseport80(x, y, z):
    """Hose connection on the fire main: weldolet, quarter-turn valve, capped claw coupling on a chain."""
    f = y-R8; ps = [lathe([(0, 0), (.036, 0), (.028, .014), (0, .014)], (x, f+.003, z), '-Y', "PaintRed", .0015, 40, slice=9), lathe([(0, 0), (.024, 0), (.024, .008), (.031, .013), (.0335, .021), (.031, .029), (.024, .034), (0, .034)], (x, f-.012, z), '-Y', "Brass", .0015, 40, 2, slice=9), hexfit((x, f-.010, z), (0, -1, 0), .030, .010, "Brass"), cyl(.012, .014, (x, f-.033, z+.022), 'Z', "Brass", .0015, 28), hexfit((x, f-.044, z), (0, -1, 0), .029, .016, "Brass")]
    ps += [lathe([(0, 0), (.034, 0), (.034, .006), (.031, .008), (.031, .014), (.036, .016), (.036, .024), (.026, .029), (0, .029)], (x, f-.058, z), '-Y', "SteelGalv", .0012, 48, slice=9), *[box(.018, .012, .013, (x+s*.036, f-.076, z), "SteelGalv", .003, 2) for s in (-1, 1)]]
    ps += [cyl(.007, .016, (x, f-.033, z+.034), 'Z', "SteelRaw", .001, 18), poly([(-.010, -.008), (.062, -.007), (.074, 0), (.062, .007), (-.010, .008)], .004, 'Z', (x, f-.033, z+.046), "PaintRed", .001), stud((x, f-.033, z+.050), (0, 0, 1), .0055, .5)]
    c = curve([(x+.020, f-.074, z-.030), (x+.034, f-.060, z-.058), (x+.030, f-.030, z-.062), (x+.012, f-.022, z-.030)], 7); ps += chain(c); return ps
def heattrace(x0, x1, y, z, ang=-52):
    """Heating cable strapped along the underside of a line."""
    r = R8+.0050; f = lambda a, q: (y-q*math.cos(a), z+q*math.sin(a)); a = math.radians(ang); ps = [sweep([(q, *f(a+.05*math.sin(q*5), r)) for q in np.linspace(x0, x1, 40)], .0044, "Rubber", 10)]
    def loop(q, e):
        """Outline round pipe and cable at station q, e = distance from their surfaces."""
        b = a+.05*math.sin(q*5); c0 = V3((-r*math.cos(b), r*math.sin(b), 0)); u = c0.normalized(); v = V3((-u.y, u.x, 0)); R1, R2 = R8+e, .0044+e; t = math.acos((R1-R2)/r); P = []
        for k in np.linspace(t, 2*math.pi-t, 40): P.append(u*R1*math.cos(k)+v*R1*math.sin(k))
        for k in np.linspace(-t, t, 7): P.append(c0+u*R2*math.cos(k)+v*R2*math.sin(k))
        return [(w.x, w.y) for w in P]
    for q in np.arange(x0+.10, x1-.03, .27): ps.append(poly(loop(q, .0032), .0055, 'X', (q-.00275, y, z), "PlasticBlack", .0004, 1, holes=[loop(q, -.0015)], smooth=40))
    return ps
def rack80(kind="A", name="SM_Pipe80_Rack250"):
    """Five DN80 lines on two strut posts, pitch 0.165 m, middle pipe at z = 0. A: ball valve and coupling. B: strainer, gauge, hose port. C: leak clamp, traced line, stripped lagging."""
    L = 2.5; y = -.145; ps = []; E = L/2; F = "PaintGreen"
    mk = lambda x, c, d=1, l=.115, **k: (x, l, c, dict(arrow=d, size=(.074, .034), **k)); tick = lambda x, c: (x, .012, c, dict(arrow=0))
    W = lambda x: (x-.030, x+.030)                                             # space the skin leaves for a bolted joint
    cfg = dict(A=[([mk(.52, F), tick(.595, F)], []), ([mk(-.30, F, -1), tick(-.375, F)], [(.28-.128, .28+.128), W(-1.02)]), ([mk(.86, "PaintBlue"), tick(.935, "PaintBlue")], []), ([mk(-.45, "PaintWhite", ink="PaintRed")], [])],
               B=[([mk(-.42, F), tick(-.345, F)], [(.30-.163, .30+.163)]), ([mk(.98, F, -1), tick(.905, F)], [W(-.40)]), ([mk(.10, "PaintBlue"), tick(.175, "PaintBlue")], [W(.52)]), ([mk(.98, "PaintWhite", ink="PaintRed")], [])],
               C=[([mk(1.02, F), tick(1.095, F)], []), ([mk(.22, F, -1), tick(.145, F)], [W(.98)]), ([mk(-.50, "PaintBlue"), tick(-.425, "PaintBlue")], [W(-.98)]), ([mk(.14, "PaintWhite", ink="PaintRed")], [])])[kind]
    for i, z in enumerate(Z8[:4]):
        e = .030 if i in J8 else 0; marks, gaps = cfg[i]; ps += line(-E+e, E-e, R8, M8[i], marks, gaps, (0, y, z))
        ps += dn80((-E, y, z), (-1, 0, 0), M8[i])+dn80((E, y, z), (1, 0, 0), M8[i]) if e else [bead(R8, (-E+.0046, y, z), (1, 0, 0), M8[i], .004, .0024, 28)]
    # hot line: foil lagging between the brackets
    z = Z8[4]; ps += [skin(-E, E, R8, "SteelGalv" if kind != "C" else "Rust", (0, y, z)), bead(R8, (-E+.0046, y, z), (1, 0, 0), "SteelGalv", .004, .0024, 28)]
    J = [(-1.12, -.80, 5), (-.70, .02, 6), (.03, .70, 7), (.80, 1.12, 8)]; J = J if kind != "C" else [J[0], (-.70, -.10, 9), J[3]]
    for a, b, sd in J: ps.append(jacket_shell(b-a, R8, .064, sd+dict(A=0, B=20, C=40)[kind], pitch=.095, puff=.007, straps=(.06, b-a-.06), res=.0150).move(a, y, z)); ps += [q.move(0, y, z) for s in (.06, b-a-.06) for q in strap(a+s, .060, -30-20*(sd % 3), .014)]
    if kind == "C": ps += [q.move(0, y, z) for q in strap(.44, R8+.002, -64, .014)]+[sweep([(.09+.034*t/(2*math.pi), y-(R8+.0018)*math.sin(t), z+(R8+.0018)*math.cos(t)) for t in np.linspace(-2.2*math.pi, .72*math.pi, 60)]+curve([(.103, y-.0385, z-.0335), (.106, y-.036, z-.062), (.118, y-.042, z-.095), (.140, y-.060, z-.112)], 6)[1:], .0022, "Stainless", 8)]
    for x in (-.75, .75):
        ps += [strut(.86, (x, 0, 0)), box(.10, .008, .12, (x, -.004, .385), "SteelGalv", .002, 1), box(.10, .008, .12, (x, -.004, -.385), "SteelGalv", .002, 1)]+[stud((x+a, -.008, s*(.385+b)), (0, -1, 0), .009, 1.4) for s in (-1, 1) for a in (-.036, .036) for b in (-.03, .03)]
        for z in Z8: ps += [box(.050, .058, .046, (x, -.041-.029, z), "SteelGalv", .004), rot_u(x, y, z)]                      # stand-off cleat and U-bolt per pipe
    if kind == "A":
        ps += ball80(.28, y, Z8[1])+pair80(-1.02, y, Z8[1])+coupling80(-.16, y, Z8[2])
        ps += [lathe([(0, 0), (.020, 0), (.015, .014), (0, .014)], (-.42, y, Z8[0]-R8+.003), '-Z', "SteelGalv", .001, 24, slice=9), *needle_valve((-.42, y, Z8[0]-R8-.018), (0, 0, -1), (0, -1, 0), 1.2, "Brass")]
    if kind == "B":
        ps += strainer80(.30, y, Z8[0])+pair80(-.40, y, Z8[1])+pair80(.52, y, Z8[2])+gauge80(.36, y, Z8[1], .62)+hoseport80(-.12, y, Z8[3])
    if kind == "C":
        ps += pair80(.98, y, Z8[1])+pair80(-.98, y, Z8[2])+clampfix80(-.26, y, Z8[0])+coupling80(.40, y, Z8[2], "PaintDark", -28)+heattrace(-.60, .60, y, Z8[1])
    return export(name, ps, col=[((0, -.115, 0), (2.5, .23, .85))])
def end80():
    """The five lines turn into the wall behind collar plates. Joins the left (local -X) end of the rack at x = 0."""
    y = -.145; ps = []
    for i, (z, m) in enumerate(zip(Z8, M8)):
        x0 = -.030 if i in J8 else 0; a = [(-.17-.095*math.sin(t), y+.095*(1-math.cos(t)), z) for t in np.linspace(0, math.pi/2, 18)]; ps += [sweep([(x0, y, z)]+a+[(-.265, .03, z)], R8, m, PN), bead(R8, (-.165, y, z), (1, 0, 0), m, .004, .0024, 28)]
        if i in J8: ps += dn80((0, y, z), (1, 0, 0), m)
        ps += [tube(.082, R8+.002, .012, (-.265, -.012, z), 'Y', "SteelDark", .002, 64)]+[bolt((-.265+.066*math.cos(t), -.012, z+.066*math.sin(t)), '-Y', .005) for t in (.8, 2.4, 3.9, 5.5)]
    return export("SM_Pipe80_End", ps, col=[((-.17, -.10, 0), (.36, .22, .85))])
def wall80():
    """Collar plates where the welded lines of the rack run into an end wall. The wall face is x = 0, the room lies at -X."""
    y = -.145; ps = []
    for i in range(5):
        if i in J8: continue
        ps += place([lathe([(R8+.0015, 0), (.080, 0), (.080, .010), (R8+.020, .012), (R8+.012, .026), (R8+.0015, .026), (R8+.0015, 0)], mat="SteelDark", bv=.0018, n=72, slice=9), *[bolt((.068*math.cos(t), .068*math.sin(t), .011), 'Z', .0055) for t in np.linspace(.6, .6+2*math.pi, 6, endpoint=False)]], (0, y, Z8[i]), (-1, 0, 0))
    return export("SM_Pipe80_Wall", ps, col=None)
def rot_u(x, y, z):
    """U-bolt around a DN80 pipe, legs through the cleat towards the wall."""
    r = R8+.0045; a = [(x, y-r*math.sin(t), z+r*math.cos(t)) for t in np.linspace(0, math.pi, 31)]
    return [sweep([(x, y+.040, z+r)]+a+[(x, y+.040, z-r)], .0042, "SteelRaw", 14), box(.030, .004, .125, (x, y+R8+.004, z), "SteelGalv", .001, 1), *[stud((x, y+R8+.002, z+s*r), (0, -1, 0), .0072, .1) for s in (-1, 1)]]

# ================================================================== SM_PG_Manifold
def ubolt(x, y, z, r, back, t=.006, w=.05):
    """U-bolt round a horizontal pipe (axis X), saddle plate on the wall side at y = back."""
    a = [(x, y-(r+t)*math.sin(q), z+(r+t)*math.cos(q)) for q in np.linspace(0, math.pi, 17)]
    return [sweep([(x, back-.004, z+r+t)]+a+[(x, back-.004, z-r-t)], t, "SteelRaw", 8), *[stud((x, back-.012, z+s*(r+t)), (0, -1, 0), t*1.75, .3) for s in (-1, 1)]]
def globe40(x, y, z, wheel=True, wmat="PaintDark", turn=0):
    """DN40 globe valve in a vertical line, wheel towards -Y. Face to face 0.20."""
    r = .024; m = "PaintGreen"
    b = [cyl(.030, .17, (0, 0, -.085), 'Z', bv=0, n=24), lathe([(0, -.052), (.030, -.045), (.050, -.018), (.052, .010), (.044, .036), (.028, .05), (0, .052)], bv=0, n=28), cyl(.036, .062, (0, 0, 0), '-Y', bv=0, n=24), cyl(.046, .014, (0, -.054, 0), '-Y', bv=.002, n=24)]
    bn = [cyl(.046, .012, (0, -.071, 0), '-Y', bv=.002, n=24), lathe([(0, 0), (.032, 0), (.022, .022), (.018, .040), (0, .042)], (0, -.080, 0), '-Y', bv=0, n=24)]
    bn += [sweep(fillet([(s*.024, -.080, 0), (s*.030, -.118, 0), (s*.016, -.150, 0), (0, -.152, 0)], .02, 5), .0062, m, 8) for s in (-1, 1)]+[cyl(.0145, .018, (0, -.144, 0), '-Y', bv=.001, n=18)]
    ps = [cast(b, m, .0043, 4, .13), cast(bn, m, .0039, 3, .18), poly([(q[0], q[1]) for q in circle(.0455, n=24)], .004, 'Y', (0, -.0725, 0), "Rubber", 0)]
    for a in np.linspace(.4, .4+2*math.pi, 6, endpoint=False): ps += [stud((.036*math.cos(a), -.0825, .036*math.sin(a)), (0, -1, 0), .0058, 1.1), stud((.036*math.cos(a), -.054, .036*math.sin(a)), (0, 1, 0), .0052, .2)]
    ps += [lathe([(0, 0)]+[(.0062 if i % 2 else .0053, .0055*i) for i in range(1, 18)]+[(0, .096)], (0, -.115, 0), '-Y', "SteelRaw", 0, 10, slice=9), cyl(.013, .008, (0, -.122, 0), '-Y', "Brass", .001, 6, slice=9)]
    for s in (-1, 1):
        ps += [tube(.058, .022, .014, (0, 0, s*.100-(.014 if s > 0 else 0)), 'Z', m, .0014, 28), tube(.058, .022, .014, (0, 0, s*.1025-(0 if s > 0 else .014)), 'Z', "SteelGalv", .0014, 28)]
        for a in np.linspace(.785, .785+2*math.pi, 4, endpoint=False): q = (.0455*math.cos(a), .0455*math.sin(a)); ps += [stud((*q, s*.1165), (0, 0, s), .0082), stud((*q, s*.086), (0, 0, -s), .0082, .3)]
    if wheel: ps += rot(handwheel(.068, (0, -.186, 0), '-Y', wmat, 5), y=turn, about=(0, 0, 0))+[stud((0, -.192, 0), (0, -1, 0), .008, .5)]
    return move(ps, x, y, z)
def sleeve(x, z, r, mat="SteelGalv", y=0.0, ro=None):
    """Wall penetration: bolted escutcheon with a sealing boot."""
    ro = ro or r+.045; ps = [tube(ro, r+.002, .010, (x, y, z), '-Y', mat, .002, 32), lathe([(r, 0), (r+.018, 0), (r+.014, .018), (r+.003, .026), (r, .026), (r, 0)], (x, y-.010, z), '-Y', "Rubber", .002, 28, slice=9)]
    return ps+[bolt((x+(ro-.012)*math.cos(a), y-.010, z+(ro-.012)*math.sin(a)), '-Y', .006) for a in np.linspace(.6, .6+2*math.pi, 6 if r > .03 else 4, endpoint=False)]
def manifold():
    hy, hz, r = -.175, .28, .084; ps = []; X = [-.95+.36*i for i in range(6)]; P = (-.77, -.05, .67); fz = -.42
    # strut posts on wall pads
    for x in P:
        ps.append(strut(1.34, (x, 0, -.06)))
        for z in (.52, -.16, -.70): ps += [box(.115, .008, .09, (x, -.004, z), "SteelGalv", .002, 1)]+[stud((x+s*.040, -.008, z), (0, -1, 0), .0085, 1.4) for s in (-1, 1)]
        ps += [box(.075, .036, .13, (x, -.041-.018, hz), "SteelGalv", .003), box(.09, .006, .24, (x, -.080, hz), "SteelGalv", .002), *ubolt(x, hy, hz, r, -.083, .006)]
    # header: blind flange on the left, elbow through the wall on the right
    ps += [wear(hollow(fillet([(-1.14, hy, hz), (1.075, hy, hz), (1.075, .02, hz)], .125, 10), r, .007, "SteelGalv", 40), .3), *sleeve(1.075, hz, r), bead(r, (.95, hy, hz), (1, 0, 0), n=26)]
    ps += place([tube(.142, r-.006, .022, (0, 0, -.024), 'Z', "SteelGalv", .002, 36), tube(r+.012, r-.002, .03, (0, 0, -.05), 'Z', "SteelGalv", .004, 32), cyl(.142, .022, (0, 0, .001), 'Z', "SteelGalv", .002, 36), hexfit((0, 0, .022), (0, 0, 1), .018, .022, "SteelDark")]+[q for a in np.linspace(.39, .39+2*math.pi, 8, endpoint=False) for q in (stud((.120*math.cos(a), .120*math.sin(a), .023), (0, 0, 1), .0125), stud((.120*math.cos(a), .120*math.sin(a), -.024), (0, 0, -1), .0125, .4))], (-1.115, hy, hz), (-1, 0, 0))
    ps += move(band(-.05+.36, .11, r, "PaintGreen"), 0, hy, hz)
    for i, x in enumerate(X):
        # reinforced branch, valve, tee back into the wall, drain cock over a tundish
        ps += [lathe([(.022, 0), (.046, 0), (.040, .016), (.027, .040), (.022, .040), (.022, 0)], (x, hy, hz-r+.008), '-Z', "SteelGalv", .002, 24, slice=9), tube(.024, .019, .10, (x, hy, .10), 'Z', "SteelGalv", 0, 20), *globe40(x, hy, .0, i != 4, "PaintRed" if i == 1 else "PaintDark", 17*i)]
        ps += [sweep(fillet([(x, hy, -.09), (x, hy, -.205), (x, .02, -.205)], .055, 7), .024, "SteelGalv", 20), *sleeve(x, -.205, .024)]
        ps += [lathe([(0, 0), (.020, 0), (.016, .016), (0, .016)], (x, hy-.012, -.196), '-Z', "SteelGalv", .001, 16, slice=9), *needle_valve((x, hy-.012, -.232), (0, 0, -1), (0, -1, 0), 1.15, "Brass"), *tubing([(x, hy-.012, -.300), (x, hy-.012, fz+.022)], .008, "Copper", fit=False)]
        ps += [lathe([(.016, 0), (.018, 0), (.022, .03), (.058, .075), (.058, .088), (.061, .088), (.061, .073), (.026, .028), (.022, -.05), (.016, -.05), (.016, 0)], (x, hy-.012, fz-.055), 'Z', "SteelGalv", .0008, 28, 1, 9), rod((x, hy-.01, fz-.095), (x, hy-.01, -.575), .020, "SteelGalv", 16)]
        ps += [cyl(.021, .003, (x-.066, hy-.052, .083), '-Y', "Brass", .0006, 20, slice=9), sweep([(x-.066, hy-.052, .10), (x-.060, hy-.045, .118), (x-.040, hy-.02, .125)], .0010, "Stainless", 5)]
    # collector with a slight fall, clamps and wall exit
    ps += [sweep(fillet([(.98, hy-.01, -.578), (-1.10, hy-.01, -.602), (-1.10, .02, -.602)], .07, 7), .034, "SteelGalv", 24), *sleeve(-1.10, -.602, .034), cyl(.040, .03, (.965, hy-.01, -.578), 'X', "SteelDark", .003, 8)]
    for x in P: ps += [box(.05, hy*-1-.041-.034, .05, (x, (hy-.01+.034-.041)/2, -.585), "SteelGalv", .003), *ubolt(x, hy-.01, -.59, .034, -.120, .0042)]
    # drip tray on knee brackets
    ps += [poly([(-.012, -.655), (-.325, -.655), (-.325, -.700), (-.012, -.712), (-.012, -.7145), (-.3275, -.7025), (-.3275, -.6525), (-.012, -.6525)], 2.30, 'X', (-1.15, 0, 0), "Stainless", .0006, 1)]+[poly([(-.012, -.655), (-.325, -.655), (-.325, -.700), (-.012, -.712)], .0025, 'X', (x, 0, 0), "Stainless", .0006, 1) for x in (-1.15, 1.1475)]
    for x in P: ps += [poly([(-.0, -.716), (-.300, -.705), (-.300, -.725), (-.045, -.80), (0, -.80)], .006, 'X', (x-.003, 0, 0), "SteelGalv", .0015), box(.06, .006, .10, (x, -.003, -.765), "SteelGalv", .0015), *[stud((x+s*.02, -.006, -.775), (0, -1, 0), .007) for s in (-1, 1)]]
    # three gauges on siphon loops, an air vent, lock-out tag, maintenance tag on the valve whose wheel is off
    for i, (x, v) in enumerate(((-.77+.18-.0, .78), (.31, .74), (.94, .12))):
        z = hz+r; ps += [hexfit((x, hy, z-.004), (0, 0, 1), .017, .022), *needle_valve((x, hy, z+.034), (0, 0, 1), (0, -1, 0), 1.1)]
        c = [(x+.024*math.sin(a), hy+.006*(a/6.28-.5), z+.120-.024*math.cos(a)) for a in np.linspace(0, 2*math.pi, 20)]; ps.append(sweep([(x, hy-.003, z+.085)]+c+[(x, hy+.003, z+.150)], .0058, "SteelRaw", 8))
        ps += [hexfit((x, hy, z+.145), (0, 0, 1), .013, .018, "Brass"), *move(gauge(.062, v), x, hy-.0149, z+.265), rod((x, hy, z+.155), (x, hy, z+.166), .007, "Brass")]
    a = move(sign("tag_danger", .062, (0, 0, 0)), 0, 0, -.045)+[tube(.006, .0035, .0036, (0, 0, -.006), '-Y', "Brass", .0004, 12)]; rot(wear(a, .2), x=-8, z=7); ps += move(a, X[1]+.045, hy-.205, -.075)+[sweep(curve([(X[1]+.045, hy-.206, -.078), (X[1]+.052, hy-.206, -.055), (X[1]+.040, hy-.190, -.054)], 5), .0012, "Stainless", 5)]
    a = move(sign("tag_maint", .062, (0, 0, 0)), 0, 0, -.045); rot(wear(a, .2), x=-5, z=-9); ps += move(a, X[4]+.012, hy-.180, -.030)+[sweep(curve([(X[4]+.012, hy-.180, -.032), (X[4]+.016, hy-.178, -.004), (X[4], hy-.176, .012), (X[4]-.012, hy-.174, .0)], 6), .0012, "Stainless", 5)]
    ps += move(sign("PRESSURE", .30), -.05, -.085, .545)+[box(.34, .044, .012, (-.05, -.062, .52), "SteelGalv", .002, 1)]
    return export("SM_PG_Manifold", ps, col=[((0, -.17, .25), (2.3, .34, .40)), ((0, -.17, -.40), (2.3, .33, .80))])

# ================================================================== SM_PG_Exchanger (E-201)
def girth(x, R0, ri, n=24, t=.042, mat="PaintDark", cover=False, sx=1):
    """Girth flange pair centred at x on a horizontal vessel."""
    ps = [lathe([(ri, 0), (R0, 0), (R0, t), (ri+.055, t), (ri, t+.055), (ri, 0)], (x+sx*.002, 0, 0), 'X' if sx > 0 else '-X', mat, .004, 64, slice=9)]
    if not cover: ps.append(lathe([(ri, 0), (R0, 0), (R0, t), (ri+.055, t), (ri, t+.055), (ri, 0)], (x-sx*.002, 0, 0), '-X' if sx > 0 else 'X', mat, .004, 64, slice=9))
    ps.append(tube(R0*.93, ri, .004, (x-.002, 0, 0), 'X', "Rubber", 0, 48)); b = []
    a = R0-.030; b = [stud((x+t+.002, 0, a), (1, 0, 0), .0165, 1.5), stud((x-t-.002, 0, a), (-1, 0, 0), .0165, 1.5)]
    return ps+ring(b, n, 'X', (0, 0, 0), 7.5)
def draped(x0, x1, r, a0, a1, sd=4, t=.022):
    """Torn insulation blanket still lying over the shell: foil face on a thick wool mat, ragged at x0 and along both sides. Angles from +Z towards -Y."""
    def layer(ext, ea, rad, th, m, rough):
        bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap"); nu, nv = 48, 84; G = []; b0, b1 = a0-ea, a1+ea
        for j in range(nv+1):
            q = j/nv; a = b0+(b1-b0)*q; row = []; side = min(q, 1-q)
            for i in range(nu+1):
                u = i/nu; xr = x0-ext+.055*noise1(q*11, sd)+.030*noise1(q*37, sd+1)+rough*noise1(q*95, sd+8); x = x1-(x1-xr)*u; hang = max(0, .16-side)/.16
                rr = rad+.010*(1-abs((u*4 % 1)-.5)*2)**.5*(1-abs((q*9 % 1)-.5)*2)**.5+.006*noise.noise(V3((x*14, a*4, sd)))+.085*hang**2*(.4+.8*u)+rough*.5*noise.noise(V3((x*70, a*1.1, sd)))*max(0, (u-.86)/.14)
                aa = math.radians(a+(6*noise1(u*7, sd+2)+3*noise1(u*25, sd+3)+rough*160*noise1(u*60, sd+4))*(1 if side < .02 else 0)); row.append(bm.verts.new((x, -rr*math.sin(aa), rr*math.cos(aa))))
            G.append(row)
        for a, b in zip(G, G[1:]):
            for i in range(nu): bm.faces.new((a[i], a[i+1], b[i+1], b[i]))
        for f in bm.faces:                                                     # unrolled round the shell: a box projection would break up on the crumpled foil
            for l in f.loops: l[uvl].uv = (l.vert.co.x, math.atan2(-l.vert.co.y, l.vert.co.z)*rad)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces); up = sum(f.normal.dot(V3((0, f.calc_center_median().y, f.calc_center_median().z)))*f.calc_area() for f in bm.faces)
        if up < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
        me = bpy.data.meshes.new("dr"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("t", me); bpy.context.scene.collection.objects.link(o); s_ = o.modifiers.new("s", 'SOLIDIFY'); s_.thickness = th; s_.offset = -1
        bpy.context.view_layer.update(); r2 = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o); return wear(Part(r2, m, 0, raw=True, uv=True, smooth=60), .2)
    return [layer(0, 0, r+t+.004, .003, "Foil", 0), layer(.045, 5, r+t-.004, .018, "Fabric", .014)]
def exchanger():
    zc = .92; R0, r = .405, .325; ps = []; v = []; m = "PaintGreen"; sh = "Rust"
    # shell with welded courses
    v += [tube(r, r-.012, 1.94, (-.79, 0, 0), 'X', sh, 0, 72), *[bead(r, (x, 0, 0), (1, 0, 0), sh, .012, .005, 48) for x in (-.18,)]]
    v += [weld((-.74, -r*math.sin(a), r*math.cos(a)), (-.18, -r*math.sin(a), r*math.cos(a)), .0045, sh) for a in (math.radians(38),)]
    v += [box(.05, .006, .030, (x, 0, r+.004), "SteelDark", .002).rot(x=a) for x in (-.62, -.30) for a in (30, 75, 120, 165)]           # insulation clips on the bare part
    # channel, partition stiffening, bolted flat cover with davit
    v += wear(girth(-.84, R0, r, 24, mat=m), .7)+[tube(r, r-.012, .36, (-1.24, 0, 0), 'X', m, 0, 72), bead(r, (-.96, 0, 0), (1, 0, 0), m, .012, .004, 48)]
    v += [lathe([(r-.012, 0), (r, 0), (r+.055, .055), (R0, .055), (R0, .097), (r-.012, .097), (r-.012, 0)], (-1.24, 0, 0), '-X', m, .004, 64, slice=9), cyl(R0, .046, (-1.341, 0, 0), '-X', m, .006, 64, slice=9), cyl(R0*.80, .010, (-1.386, 0, 0), '-X', m, .004, 64, slice=9), tube(R0*.93, r, .005, (-1.3365, 0, 0), '-X', "Rubber", 0, 48)]
    v += ring([stud((-1.387, 0, R0-.030), (-1, 0, 0), .0165, 1.7), stud((-1.294, 0, R0-.030), (1, 0, 0), .0165, 1.3)], 24, 'X', (0, 0, 0), 7.5)
    v += [sweep(fillet([(-1.392, s*.11, -.06), (-1.44, s*.11, -.06), (-1.44, s*.11, .06), (-1.392, s*.11, .06)], .022, 5), .009, "SteelRaw", 10) for s in (-1, 1)]+[hexfit((-1.396, 0, .20), (-1, 0, 0), .022, .024, "SteelDark"), hexfit((-1.396, 0, -.20), (-1, 0, 0), .022, .024, "SteelDark")]
    dv = [cyl(.030, .10, (-1.06, .20, r+.02), 'Z', m, .003, 20), sweep(fillet([(-1.06, .20, r+.06), (-1.06, .20, .60), (-1.365, .06, .66), (-1.365, 0, .60)], .09, 8), .021, "PaintAccent", 14), cyl(.028, .02, (-1.06, .20, r+.12), 'Z', "SteelDark", .002, 6), box(.018, .06, .12, (-1.365, 0, R0+.028), m, .003), rod((-1.365, -.034, R0+.055), (-1.365, .034, R0+.055), .010), sweep([(-1.365, .0+.020*math.sin(a), R0+.105+.052*math.cos(a)) for a in np.linspace(0, 2*math.pi, 21)], .0075, "SteelRaw", 8, caps=False), rod((-1.365, 0, .565), (-1.365, 0, .61), .011, "SteelRaw")]; v += dv
    # rear dished head
    v += wear(girth(1.19, R0, r, 24, mat=m), .7)+[lathe([(r, 0), (r, .02)]+[(r*math.cos(a), .02+.165*math.sin(a)) for a in np.linspace(.12, 1.45, 9)]+[(0, .187), (0, .0), (r, 0)], (1.285, 0, 0), 'X', m, 0, 64), bead(r, (1.29, 0, 0), (1, 0, 0), m, .012, .004, 48), lathe([(0, 0), (.045, 0), (.034, .02), (.034, .035), (0, .035)], (1.462, 0, 0), 'X', m, .002, 24, slice=9)]
    # DN200 nozzles with reinforcement pads: N1 channel top, N3 shell top; N2 and N4 leave through the floor
    zt = 1.55-zc
    for x, s, nm in ((-1.06, 1, "N1"), (-.45, 1, "N3"), (-1.06, -1, "N2"), (.93, -1, "N4")):
        z1 = zt if s > 0 else -.52
        pad = []
        for i in range(48): a = 2*math.pi*i/48; pad.append(a)
        bm = bmesh.new(); rings_ = [[bm.verts.new((x+q*math.cos(a), q*math.sin(a), s*math.sqrt((r+h)**2-(q*math.sin(a))**2))) for a in pad] for q, h in ((RP-.004, .010), (RP+.052, .010), (RP+.056, .006), (RP+.056, -.004))]
        for a, b in zip(rings_, rings_[1:]):
            for i in range(48): bm.faces.new((a[i], a[(i+1) % 48], b[(i+1) % 48], b[i]))
        me = bpy.data.meshes.new("pad"); bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        c0 = sum((f.normal.z for f in bm.faces))*s
        if c0 < 0: bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.to_mesh(me); bm.free(); v.append(Part(me, m, 0, raw=True, smooth=50))
        jb = [(x+(RP+.004)*math.cos(a), (RP+.004)*math.sin(a), s*(math.sqrt((r+.010)**2-((RP+.004)*math.sin(a))**2)+.004)) for a in np.linspace(0, 2*math.pi, 150)]; v.append(sweep(jb, .0065, m, 8, radii=[.0065*(1 if i % 2 else .92)*(1+.05*math.sin(i*.31)) for i in range(150)], caps=False))
        v += [tube(RP, RP-.008, abs(z1)-.047-.25, (x, 0, .25*s if s > 0 else z1+.047), 'Z', m, 0, PN), *dn200((x, 0, z1), (0, 0, s), paint=m, weld=True)]
        if s < 0:
            v += dn200((x, 0, z1), (0, 0, 1), nuts=12)+[tube(RP, RP-.008, zc+z1-.045, (x, 0, -zc-.0), 'Z', "SteelGalv", 0, PN), lathe([(RP, 0), (RP+.075, 0), (RP+.075, .010), (RP+.022, .010), (RP+.012, .035), (RP, .035), (RP, 0)], (x, 0, -zc), 'Z', "SteelGalv", .002, 40, slice=9), *[bolt((x+(RP+.055)*math.cos(a), (RP+.055)*math.sin(a), -zc+.010), 'Z', .010) for a in np.linspace(.3, .3+2*math.pi, 8, endpoint=False)]]
    # lagging: two sound jackets, the third torn back to bare steel
    for a, b, sd in ((.03, .56, 21), (.565, 1.10, 22)):
        l = b-a; v.append(jacket_shell(l, r+.002, .392, sd, pitch=.17, puff=.017, straps=(.07, l-.07), res=.021).move(a)); v += [q for i, u in enumerate((.07, l-.07)) for q in strap(a+u, .381, -35-22*i-9*(sd % 2), .026)]; v += lacing(a+.03, b-.03, .407, 28, sd, .06)
    v += draped(-.36, .05, r+.004, -62, 104, 4)
    v += [sweep(curve([(-.20+.004*math.sin(a*.09), -.372*math.sin(math.radians(a)), .372*math.cos(math.radians(a))) for a in (-36, -10, 15, 40, 62, 76)]+[(-.185, -.415, -.02), (-.20, -.445, -.15), (-.215, -.435, -.29), (-.195, -.405, -.40)], 6), .0045, "Stainless", 6)]      # its strap, sprung loose
    # instruments: relief valve, thermowell, gauge, plate
    rv = [cyl(.034, .10, (.02, 0, r-.01), 'Z', m, .003, 20), tube(.070, .02, .016, (-.0+.02, 0, r+.085), 'Z', m, .002, 28), *[stud((.02+.053*math.cos(a), .053*math.sin(a), r+.085), (0, 0, -1), .0075) for a in np.linspace(.785, 7.07, 4, endpoint=False)]]
    rv = move(rv, -.68, 0, 0); v += rv; q = (-.66, 0, r+.103)
    v += move([cast([cyl(.040, .11, (0, 0, 0), 'Z', bv=0, n=24), cyl(.030, .10, (0, 0, .055), '-Y', bv=0, n=20), cyl(.052, .014, (0, -.088, .055), '-Y', bv=0, n=24), cyl(.055, .014, (0, 0, 0), 'Z', bv=0, n=24)], "PaintRed", .0038, 4, .25), lathe([(0, 0), (.030, 0), (.030, .02), (.024, .03), (.022, .13), (.014, .145), (.014, .165), (0, .17)], (0, 0, .105), 'Z', "PaintRed", .002, 24, slice=9), sweep([(.0, .0, .27), (.03, -.0, .285), (.10, 0, .275)], .005, "SteelRaw", 8)], *q)
    v += [sweep(fillet([(q[0], -.10, q[2]+.055), (q[0], -.44, q[2]+.055), (q[0]+.0, -.44, -zc+.05)], .07, 8), .021, "SteelGalv", 16), *[box(.05, .06, .010, (q[0], -.415, z), "SteelGalv", .002) for z in (-.02,)], lathe([(.021, 0), (.05, 0), (.05, .008), (.030, .012), (.021, .03), (.021, 0)], (q[0], -.44, -zc), 'Z', "SteelGalv", .001, 24, slice=9), rod((q[0], -.44, -zc), (q[0], -.44, -zc+.06), .021, "SteelGalv", 16)]
    v += [box(.05, .10, .008, (q[0], -.375, -.02), m, .002), *[box(.012, .012, .05, (q[0]+s*.0, -.417, -.02), "SteelDark", .002) for s in (1,)]]
    a = math.radians(48); n = V3((0, -math.sin(a), math.cos(a))); c = V3((-1.13, 0, 0))+n*r
    v += place([lathe([(0, 0), (.026, 0), (.020, .02), (0, .02)], (0, 0, 0), 'Z', m, .001, 20, slice=9), hexfit((0, 0, .018), (0, 0, 1), .015, .02), rod((0, 0, .03), (0, 0, .10), .006, "Stainless")], c-n*.003, n)+rot(gauge(.055, .8, "SteelDark"), x=-20, about=(0, 0, 0))[0:0]
    g = gauge(.055, .83, "SteelDark"); t = c+n*.095+V3((0, 0, .045+.055)); v += move(g, t.x, t.y-.0132, t.z)+[box(.024, .024, .024, tuple(c+n*.098), "Brass", .003)]
    pl = [box(.20, .002, .12, (0, 0, 0), "Stainless", .0006, 1, slice=9)]+[box(w, .0006, h, (-.085+w/2, -.0013, z), "PlasticBlack", 0, 1, slice=9) for w, h, z in ((.12, .012, .040), (.15, .004, .020), (.13, .004, .008), (.16, .004, -.004), (.10, .004, -.016), (.14, .004, -.028))]+[bolt((x, -.001, z), '-Y', .004) for x in (-.092, .092) for z in (-.052, .052)]
    wear(pl, .3); pl += [box(.21, .05, .13, (0, .026, 0), m, .003)]; rot(pl, x=8); v += move(pl, -1.06, -.352, -.075)
    ps += move(v, 0, 0, zc)
    # saddles on concrete piers, sliding foot at the rear
    for x in (-.60, .74):
        arc = lambda rr, a0, a1, k=25: [(rr*math.sin(math.radians(a)), zc-rr*math.cos(math.radians(a))) for a in np.linspace(a0, a1, k)]
        ps += [poly(arc(r+.013, -66, 66)+arc(r+.001, 66, -66), .22, 'X', (x-.11, 0, 0), m, .002), poly([(-.31, .465), (.31, .465)]+arc(r+.008, 62, -62), .014, 'X', (x-.007, 0, 0), m, .003), poly(rect(.24, .68, (x, 0), ch=.0), .020, 'Z', (0, 0, .446), m, .004)]
        for y in (-.285, -.10, .10, .285):
            zz = zc-math.sqrt(max(.0, (r+.010)**2-y*y)); ps.append(poly([(-.085, .465), (.085, .465), (.085, .50), (.075, zz+.004), (-.075, zz+.004), (-.085, .50)], .012, 'Y', (x, y-.006, 0), m, .003))
        ps += [poly(rect(.36, .82, (x, 0), ch=.03), .41, 'Z', (0, 0, 0), "Concrete", .014, 3), poly(rect(.27, .71, (x, 0), ch=.02), .040, 'Z', (0, 0, .407), "Concrete", .010, 2)]
        for sx in (-1, 1):
            for y in (-.23, .23):
                ps += [stud((x+sx*.10, y, .467), (0, 0, 1), .015, 2.2)]
                if x > 0: ps.append(poly(slot(.07, .036, (0, 0)), .004, 'Z', (x+sx*.10, y, .464), "SteelRaw", .001))
    ps += move(sign("E201", .30), .74, -.41, .22)
    return export("SM_PG_Exchanger", ps, col=[((0, 0, zc), (2.95, .80, .82)), ((-.60, 0, .23), (.36, .82, .46)), ((.74, 0, .23), (.36, .82, .46)), ((-1.06, 0, .25), (.30, .30, .5))])

# ================================================================== gallery shell
GH, GB = 3.4, 2.5
def kerb_base(W=GB):
    """Cast kerb along the foot of both wall types: top at 0.28, nose 0.10 in front of the wall plane."""
    ps = [poly([(.10, 0), (-.10, 0), (-.10, .205), (-.075, .25), (.10, .285)], W, 'X', (-W/2, 0, 0), "Concrete", .010, 3)]
    ps += [poly([(-.1035, .175), (-.1035, .2055), (-.0765, .2535), (-.052, .2585), (-.052, .2545), (-.074, .2500), (-.0985, .204), (-.0985, .175)], W, 'X', (-W/2, 0, 0), "PaintAccent", .0008, 1)]     # nosing angle
    return ps+[bolt((x, -.1035, .190), '-Y', .006) for x in (-1.0, -.5, 0, .5, 1.0)]
def wall_a():
    """Cast concrete between permanent steel ribs. Two ribs per bay at x = +-0.625 so the 1.25 m rhythm carries across modules."""
    ps = [box(GB, .40, GH, (0, .26, GH/2), "Concrete", .002, 1)]; ps += kerb_base(); ps[0].slice = .3
    cols = [(-1.25, -.705), (-.545, .545), (.705, 1.25)]; rows = [(.262, 1.245), (1.262, 2.245), (2.262, 3.20)]
    for ci, (a, b) in enumerate(cols):
        for ri, (c, d) in enumerate(rows):
            hs_ = []; xs = (a+.13, b-.13) if ci != 1 else (a+.16, 0, b-.16)
            for x in xs:
                for z in (c+.22, d-.20): hs_.append(circle(.019, (x, z), 14))
            chase = ci == 1 and ri == 1
            if chase: hs_ = [circle(.019, (x, z), 14) for x in (a+.16, b-.16) for z in (c+.22, d-.20) if not (x > 0)]+[rect(.44, .66, (.24, 1.74), ch=.03)]
            ps.append(poly(rect(b-a, d-c, ((a+b)/2, (c+d)/2)), .058, 'Y', (0, .010 if ri != 1 else .004, 0), "Concrete", .0075, 2, holes=hs_))
            ps += [cyl(.0185, .012, (sum(q[0] for q in h)/14, .036, sum(q[1] for q in h)/14), '-Y', "Concrete", .003, 14, slice=9) for h in hs_ if len(h) == 14]
    # recessed service chase with a steel lining, bus of three conduits and a junction box
    cx, cz = .24, 1.74; ps += [poly(rect(.452, .672, (cx, cz), ch=.034), .075, 'Y', (0, -.004, 0), "SteelGalv", .002, 1, holes=[rect(.436, .656, (cx, cz), ch=.030)])]
    ps += [poly(rect(.51, .73, (cx, cz), ch=.05), .006, 'Y', (0, -.0035, 0), "PaintDark", .002, 1, holes=[rect(.438, .658, (cx, cz), ch=.030)])]+[bolt((cx+x, -.0035, cz+z), '-Y', .0065) for x in (-.236, .236) for z in (-.27, 0, .27)]
    for i, (x, r) in enumerate(((.10, .017), (.155, .017), (.215, .0125))):
        ps += [rod((x, .030, 1.40), (x, .030, 2.08), r, "SteelGalv", 14)]; ps += saddle((x, .030, 1.55+.0), (0, 0, 1), (0, 1, 0), r)+saddle((x, .030, 1.95), (0, 0, 1), (0, 1, 0), r)
        ps += [hexfit((x, .030, 1.405), (0, 0, 1), r*1.5, .03, "SteelGalv"), hexfit((x, .030, 2.075), (0, 0, -1), r*1.5, .03, "SteelGalv")]
    ps += [box(.15, .062, .21, (.355, .028, 1.78), "PaintGrey", .006), box(.158, .006, .218, (.355, -.004, 1.78), "PaintGrey", .003), *bolts([(.355+a, -.007, 1.78+b) for a in (-.062, .062) for b in (-.09, .09)], '-Y', .005), *gland((.355, .030, 1.675), (0, 0, -1), .013), *gland((.32, .030, 1.885), (0, 0, 1), .010)]
    ps += [sweep(curve([(.355, .030, 1.65), (.356, .028, 1.55), (.335, .024, 1.47), (.33, .026, 1.42)], 6), .0105, "Rubber", 10), sweep(curve([(.32, .030, 1.91), (.318, .028, 1.98), (.335, .026, 2.04), (.34, .028, 2.07)], 6), .0085, "Rubber", 10)]
    # permanent ribs: channel open to the room, diaphragms, foot shoe, anchor flanges
    for x0 in (-.625, .625):
        o = [(-.078, .040), (.078, .040), (.078, .010), (.108, .010), (.108, .000), (.064, .000), (.064, -.066), (.044, -.066), (.044, -.074), (.074, -.074), (.074, .0), (.078, .0)][:0]
        web = [(-.110, -.002), (-.070, -.002), (-.070, -.078), (-.040, -.078), (-.040, -.070), (-.062, -.070), (-.062, .012), (.062, .012), (.062, -.070), (.040, -.070), (.040, -.078), (.070, -.078), (.070, -.002), (.110, -.002), (.110, .006), (.070, .006), (.070, .020), (-.070, .020), (-.070, .006), (-.110, .006)]
        c = poly(web, GH-.262, 'Z', (x0, 0, .262), "PaintDark", .0022, 2); ps.append(c)
        for z in (.62, 1.255, 1.89, 2.52, 3.02): ps.append(poly([(x0-.0625, -.068), (x0-.040, -.068), (x0-.028, -.050), (x0+.028, -.050), (x0+.040, -.068), (x0+.0625, -.068), (x0+.0625, .013), (x0-.0625, .013)], .008, 'Z', (0, 0, z), "PaintDark", .002, 1))
        ps += [bolt((x0+s*.092, -.002, z), '-Y', .0095) for s in (-1, 1) for z in (.42, .94, 1.46, 1.98, 2.50, 3.02)]
        ps += [poly([(x0-.115, -.098), (x0+.115, -.098), (x0+.115, .02), (x0-.115, .02)], .014, 'Z', (0, 0, .262), "PaintDark", .003), *[poly([(-.095, .27), (-.076, .27), (-.076, .40), (-.082, .40)], .008, 'X', (x0+s*.055-.004, 0, 0), "PaintDark", .0015, 1) for s in (-1, 1)], *[stud((x0+s*.092, -.076, .276), (0, 0, 1), .010, 1.5) for s in (-1, 1)]]
    ps += [rod((-.655, -.030, .275), (-.655, -.030, 3.38), .013, "SteelGalv", 12), rod((-.622, -.026, .275), (-.622, -.026, 3.38), .009, "Rubber", 10), rod((-.598, -.024, .275), (-.598, -.024, 3.38), .007, "Rubber", 10)]
    # ledger that carries the ceiling beams
    ps += [poly([(.02, 3.205), (-.008, 3.205), (-.008, 3.385), (-.110, 3.385), (-.110, 3.40), (.02, 3.40)], GB, 'X', (-GB/2, 0, 0), "PaintDark", .003), *[poly([(-.008, 3.225), (-.095, 3.385), (-.008, 3.385)], .010, 'X', (x-.005, 0, 0), "PaintDark", .002) for x in (-1.0, -.35, .35, 1.0)], *bolt_line((-1.12, -.008, 3.25), (1.12, -.008, 3.25), 8, '-Y', .012)]
    # embedded plate with welded pad-eye (left lift), flush studs
    ps += [poly(rect(.26, .26, (-.975, 1.77), ch=.012), .012, 'Y', (0, -.004, 0), "SteelRaw", .002), poly([(-.004, 1.70), (-.004, 1.84), (-.075, 1.80), (-.090, 1.77), (-.075, 1.74)], .014, 'X', (-.982, 0, 0), "SteelRaw", .003, holes=[circle(.013, (-.062, 1.77), 14)]), weld((-.990, -.006, 1.70), (-.990, -.006, 1.84), .005), weld((-.960, -.006, 1.70), (-.960, -.006, 1.84), .005), *bolts([(-.975+a, -.004, 1.77+b) for a in (-.095, .095) for b in (-.095, .095)], '-Y', .010)]
    ps += [poly(rect(.18, .18, (.975, 2.90), ch=.012), .010, 'Y', (0, -.001, 0), "SteelRaw", .002), *bolts([(.975+a, -.001, 2.90+b) for a in (-.06, .06) for b in (-.06, .06)], '-Y', .008)]
    ps += move(sign("w_pressure", .13), .975, -.0, 1.78) if False else []
    return export("SM_PG_WallA", ps, col=[((0, .18, 1.7), (2.5, .52, 3.4)), ((0, -.05, .14), (2.5, .10, .28))])

def wall_plain_fit(yb):
    """What the plain bulkhead carries instead of cabinet and cover (all behind the stiffener flanges, y > -0.01)."""
    ps = []; sw = lambda x, z, h: [poly(slot(h, .050, (0, 0), 6), .012, 'Y', (0, 0, 0), "PaintGrey", .005, 3).rot(y=90).move(x+s*.115, yb-.017, z) for s in (-1, 1)]
    ps += sw(-.625, .78, .50)+sw(.625, .78, .50)+sw(.625, 1.84, .90)
    # left field: the opening of a cabinet that was taken out, closed with a doubler plate, stitch welded, its old bolt holes plugged
    x, z = -.625, 1.86; w, h = .40, .74; ps.append(poly(rect(w, h, (x, z), ch4=(.03, .03, .03, .09)), .010, 'Y', (0, yb-.016, 0), "PaintGreen", .003, 2, slice=.10))
    for a in np.arange(-h/2+.07, h/2-.08, .135): ps += [weld((x+q*(w/2+.002), yb-.007, z+a), (x+q*(w/2+.002), yb-.007, z+a+.07), .0045, "SteelDark") for q in (-1, 1)]
    for a in (-.13, .01): ps += [weld((x+a, yb-.007, z+q*(h/2+.002)), (x+a+.09, yb-.007, z+q*(h/2+.002)), .0045, "SteelDark") for q in (-1, 1)]
    ps += [cyl(.012, .004, (x+a, yb-.008, z+b), '-Y', "SteelDark", .001, 14) for a in (-.235, .235) for b in (-.40, .40)]
    # supply drop for the bench: conduit out of the deck on saddles, isolator box above the shelf, conduit on down to the bench sockets
    cx, cy = .06, .060; ps += [cyl(.0125, 1.10, (cx, cy, 2.18), 'Z', "SteelGalv", .001, 14)]+gland((cx, cy, 3.215), (0, 0, 1), .015, "SteelGalv")
    for z in (2.94, 2.38, 1.78, 1.32): ps += [strut(.12, (cx, .1135, z), 'X')]+saddle((cx, cy, z), (0, 0, 1), (0, 1, 0), .0125)
    ps += [strut(.30, (cx, .110, 2.19), 'X'), strut(.30, (cx, .110, 2.03), 'X'), box(.17, .100, .26, (cx, .038, 2.11), "PaintDark", .005, 2), box(.158, .004, .248, (cx, -.0135, 2.11), "Rubber", 0), poly(rect(.176, .266, (cx, 2.11), ch=.012), .008, 'Y', (0, -.0235, 0), "PaintGrey", .002, 2), *bolts([(cx+a*.074, -.0235, 2.11+b*.118) for a in (-1, 1) for b in (-1, 1)], '-Y', .005)]
    ps += [cyl(.024, .008, (cx, -.0235, 2.07), '-Y', "PlasticBlack", .001, 20), box(.014, .014, .050, (cx, -.038, 2.07), "PaintRed", .003, 2)]+gland((cx, cy, 2.245), (0, 0, 1), .014, "SteelGalv")+gland((cx, cy, 1.978), (0, 0, -1), .014, "SteelGalv")+[cyl(.0125, .97, (cx, cy, 1.02), 'Z', "SteelGalv", .001, 14)]
    ps += [strut(.16, (cx, .110, .95), 'X'), box(.095, .066, .115, (cx, .058, .965), "PaintDark", .004, 2), poly(rect(.100, .120, (cx, .965), ch=.008), .005, 'Y', (0, .018, 0), "PaintGrey", .0015, 2), *bolts([(cx+a*.038, .018, .965+a*.048) for a in (-1, 1)], '-Y', .004)]+gland((cx, cy, 1.030), (0, 0, 1), .014, "SteelGalv")      # pull box behind the bench
    return ps
def corner_post():
    """Closes the corner between an end wall and a bulkhead module: folded steel post standing on the kerb. Origin at the floor in the corner of the end wall
    plane (x = 0, the room is at +x) and the edge of the end wall (y = 0, the bulkhead lies at +y); front faces -Y."""
    z0, z1 = .262, 3.383; o = [(-.050, .118), (-.050, -.012), (-.004, -.012), (-.004, -.180), (.030, -.180), (.044, -.166), (.044, -.118), (.098, -.064), (.152, -.064), (.166, -.050), (.166, .118)]
    ps = [poly(o, z1-z0, 'Z', (0, 0, z0), "PaintDark", .006, 3, slice=.20)]
    ps += [poly([(.002, -.200), (.060, -.200), (.112, -.140), (.200, -.140), (.200, .040), (.002, .040)], .062, 'Z', (0, 0, .196), "Concrete", .010, 2), poly([(.004, -.192), (.056, -.192), (.108, -.131), (.190, -.131), (.190, .030), (.004, .030)], .012, 'Z', (0, 0, .2585), "PaintDark", .003, 2)]
    ps += [stud((x, y, .2705), (0, 0, 1), .0085, 1.6) for x, y in ((.078, -.146), (.172, -.100))]
    # splice at 1.82 m: doubler folded round the nose, bolted through both legs; bolt rows at the panel stiffener pitch
    zs = 1.84; sp = [(.040, -.170), (.0515, -.170), (.0515, -.1210), (.1010, -.0715), (.155, -.0715), (.155, -.060), (.0965, -.060), (.040, -.1165)]; ps.append(poly(sp, .30, 'Z', (0, 0, zs-.15), "PaintDark", .003, 2, slice=.09))
    for z in (zs-.105, zs-.035, zs+.035, zs+.105): ps += [bolt((.0515, -.146, z), 'X', .0095), bolt((.130, -.0715, z), '-Y', .0095)]
    for z in (.42, .84, 1.26, 2.40, 2.80, 3.20): ps += [bolt((.044, -.146, z), 'X', .0088), bolt((.134, -.064, z), '-Y', .0088)]
    for z, u in ((.2705, 1), (z1-.004, -1)):                                      # gussets at foot and head
        ps += [poly([(.044, 0), (.100, 0), (.052, u*.13), (.044, u*.13)][::u], .010, 'Y', (0, -.155, z), "PaintDark", .002, 1)]
    ps += [weld((.046, -.176+.004, .2735), (.046, -.122, .2735), .0045), weld((.102, -.066, .2735), (.150, -.066, .2735), .0045)]
    ps += [poly([(-.004, -.194), (.008, -.194), (.004, -.178), (-.004, -.178)], z1-z0-.01, 'Z', (0, 0, z0+.004), "Rubber", 0, 1, slice=9), poly([(.160, -.052), (.178, -.040), (.178, -.020), (.160, -.020)], z1-z0-.01, 'Z', (0, 0, z0+.004), "Rubber", 0, 1, slice=9)]      # sealant fillets against both walls
    pl = [poly(rect(.066, .030, ch=.004), .002, 'Y', (0, -.002, 0), "SteelRaw", .0006, 1), *[bolt((q*.026, -.002, 0), '-Y', .0035) for q in (-1, 1)]]; ps += move(rot(pl, z=45), .0708, -.0912, 1.52)      # maker's plate on the chamfer
    for p in flat(ps):
        if p.mat == "PaintDark": p.face_mats = -.80      # patchy wear
    return export("SM_PG_CornerPost", ps, col=[((.06, -.03, 1.7), (.22, .30, 3.4))])
def wall_b(plain=False):
    """Stiffened steel bulkhead with a fuse cabinet, a bolted inspection cover and a cable transit.
    plain: same bulkhead with neither (for bays where a bench stands in front): swaged fields, one cut-out blanked with a welded doubler, the supply drop of the bench."""
    yb = .13; ps = [box(GB, .012, GH-.27, (0, yb, (GH+.27)/2), "PaintGrey", .001, 1), box(GB, .10, GH-.27, (0, .22, (GH+.27)/2), "PaintDark", .002, 1)]; ps += kerb_base()
    ps += [poly([(.10, .262), (-.03, .262), (-.03, .274), (.10, .274)], GB, 'X', (-GB/2, 0, 0), "PaintDark", .002, 1), poly([(.14, .27), (.06, .27), (.06, .40), (.14, .40)], GB, 'X', (-GB/2, 0, .0), "Concrete", .004)]
    X = (-.9375, -.3125, .3125, .9375); Z = (1.16, 2.52)
    for x in X:                                                             # T-stiffeners with snipe ends and scallops at the stringers
        ps += [poly([(-.005, 0), (.005, 0), (.005, -.074), (.034, -.074), (.034, -.084), (-.034, -.084), (-.034, -.074), (-.005, -.074)], GH-.41, 'Z', (x, yb-.004, .405), "PaintGrey", .0022)]
        ps += [weld((x+s*.008, yb-.008, .42), (x+s*.008, yb-.008, 3.38), .0045, "PaintGrey") for s in (-1, 1)]
    for z in Z:                                                             # stringers: deep channels passing in front, bolted to clip angles
        ps += [poly([(yb-.002, z-.062), (-.004, z-.062), (-.004, z-.028), (.006, z-.028), (.006, z-.052), (yb-.002, z-.052)], GB, 'X', (-GB/2, 0, 0), "PaintDark", .0022), poly([(yb-.002, z+.062), (-.004, z+.062), (-.004, z+.028), (.006, z+.028), (.006, z+.052), (yb-.002, z+.052)], GB, 'X', (-GB/2, 0, 0), "PaintDark", .0022), box(GB, .008, .106, (0, .030, z), "PaintDark", .001, 1)]
        for x in X: ps += [box(.10, .010, .072, (x, .022, z), "PaintDark", .002), *[stud((x+s*.030, .017, z), (0, -1, 0), .0115, 1.3) for s in (-1, 1)]]
    # pressed swages stiffen the calm plate fields
    for x, z, h in ((0, .78, .50), (0, 1.84, .90), (.625, 2.98, .55), (-.625, 2.98, .55), (0, 2.98, .55)):
        for s in (-1, 1): ps.append(poly(slot(h, .050, (0, 0), 6), .012, 'Y', (0, 0, 0), "PaintGrey", .005, 3).rot(y=90).move(x+s*.115, yb-.017, z))
    for s in (-1, 1): ps.append(poly(slot(.90, .050, (0, 0), 6), .012, 'Y', (0, 0, 0), "PaintGrey", .005, 3).rot(y=90).move(s*1.115, yb-.017, 1.84))
    ledge = [poly([(.12, 3.225), (-.008, 3.225), (-.008, 3.385), (-.110, 3.385), (-.110, 3.40), (.12, 3.40)], GB, 'X', (-GB/2, 0, 0), "PaintDark", .003), *bolt_line((-1.12, -.008, 3.27), (1.12, -.008, 3.27), 8, '-Y', .012)]
    if plain: return export("SM_PG_WallPlain", ps+wall_plain_fit(yb)+ledge, col=[((0, .16, 1.7), (2.5, .32, 3.4)), ((0, -.05, .14), (2.5, .10, .28))])
    # inspection cover (lower right field): oval doubler, dogs, lifting handles
    cx, cz = .625, .775; ov = lambda k, n=36: [(cx+(.185+k)*math.cos(a), cz+(.260+k)*math.sin(a)) for a in np.linspace(0, 2*math.pi, n, endpoint=False)]
    ps += [poly(ov(.032), .016, 'Y', (0, yb-.022, 0), "PaintGrey", .003), poly(ov(.0), .014, 'Y', (0, yb-.038, 0), "PaintGrey", .004, 3), poly(ov(-.066), .008, 'Y', (0, yb-.045, 0), "PaintGrey", .005, 3), poly(ov(.004), .004, 'Y', (0, yb-.0245, 0), "Rubber", 0)]
    ps += [stud((cx+.163*math.cos(a), yb-.038, cz+.238*math.sin(a)), (0, -1, 0), .0105, 1.5) for a in np.linspace(.15, .15+2*math.pi, 16, endpoint=False)]
    ps += [sweep(fillet([(cx-.055, yb-.040, cz+s*.105), (cx-.055, yb-.085, cz+s*.105), (cx+.055, yb-.085, cz+s*.105), (cx+.055, yb-.040, cz+s*.105)], .02, 5), .0075, "SteelRaw", 10) for s in (-1, 1)]
    # fuse cabinet between two stiffeners: carcass, proud door with guarded window, hinges, two quarter-turn latches
    fx, fz, fw, fh = -.625, 1.82, .53, .98; m = "PaintGreen"; yf = -.075
    ps += [poly(rect(fw, fh, (fx, fz), ch=.012), .19, 'Y', (0, yf+.014, 0), m, .005, 3, holes=[rect(fw-.03, fh-.03, (fx, fz), ch=.006)]), box(fw-.02, .012, fh-.02, (fx, .10, fz), "PaintDark", .001, 1)]
    wn = rect(.30, .44, (fx+.02, fz+.14), ch=.03); ps += [poly(rect(fw-.012, fh-.012, (fx, fz), ch=.012), .020, 'Y', (0, yf-.010, 0), m, .005, 3, holes=[wn]), poly(rect(.35, .49, (fx+.02, fz+.14), ch=.045), .010, 'Y', (0, yf-.017, 0), m, .003, 2, holes=[wn]), poly(rect(fw-.03, fh-.03, (fx, fz)), .006, 'Y', (0, yf+.009, 0), "Rubber", 0, holes=[rect(fw-.07, fh-.07, (fx, fz))])]
    ps += [rod((fx+.02-.16+.0, yf-.004, fz+.14+dz), (fx+.02+.16, yf-.004, fz+.14+dz), .0045, "SteelGalv", 8) for dz in (-.13, -.045, .045, .13)]
    ps += [poly(rect(.42, .30, (fx, fz-.29), ch=.03), .007, 'Y', (0, yf-.0155, 0), m, .003)]
    ps += [box(.36, .008, .52, (fx+.02, .055, fz+.14), "PlasticGrey", .002, 1)]
    for r_ in range(3):
        for c in range(6):
            x, z = fx+.02-.125+.05*c, fz+.14+.15-.15*r_
            col = "Brass" if (r_, c) == (1, 4) else "PlasticBlack"; dead = (r_, c) in ((1, 4), (2, 1))
            ps += [box(.036, .024, .110, (x, .042, z), "PlasticBlack", .002, 1, slice=9)]+([] if dead else [cyl(.0125, .062, (x, .020, z-.031), 'Z', "PlasticGrey" if (r_+c) % 3 else "PaintWhite", .002, 14, slice=9), cyl(.0135, .010, (x, .020, z-.034), 'Z', "Copper", .001, 14, slice=9), cyl(.0135, .010, (x, .020, z+.024), 'Z', "Copper", .001, 14, slice=9)])
            ps += [box(.018, .012, .010, (x, .024, z+q), "Copper", .001, 1, slice=9) for q in (-.040, .040)]
    for z in (fz-.34, fz+.36): ps += [cyl(.010, .085, (fx-fw/2-.001, yf-.006, z-.042), 'Z', "SteelDark", .002, 14), box(.040, .006, .060, (fx-fw/2+.022, yf-.013, z), m, .002, 1)]
    for z in (fz-.02, fz-.42+.30*0): ps += [cyl(.020, .012, (fx+fw/2-.040, yf-.010, z), '-Y', "SteelRaw", .002, 24), box(.012, .018, .066, (fx+fw/2-.040, yf-.028, z), "PlasticBlack", .004, 2, rot=None).rot(y=0 if z > 1.7 else 35, about=(fx+fw/2-.040, 0, z))]
    ps += move(sign("HV", .22), fx, yf-.0155, fz-.235)
    for i, (x, e) in enumerate(((-.15, "EmisGreen"), (-.10, "EmisAmber"), (-.05, "Lens"))): ps += [tube(.0135, .009, .008, (fx+x, yf-.0155, fz-.36), '-Y', "Stainless", .001, 20), lathe([(0, 0), (.009, 0), (.009, .004), (.006, .009), (0, .010)], (fx+x, yf-.0155, fz-.36), '-Y', e, 0, 16, slice=9)]
    # conduits: feeders up through the stringer to the transit, outgoing group down into the kerb
    for i, x in enumerate((-.17, -.10, -.03, .06, .15)):
        r = .020 if i < 2 else .014; ps += gland((fx+x, .040, fz+fh/2-.002), (0, 0, 1), r, "SteelGalv"); ps += pipe([(fx+x, .040, fz+fh/2+.01), (fx+x, .040, 2.43), (fx+x, .085, 2.62), (fx+x, .085, 3.12)], r*.86, "SteelGalv", weld=False)
        if i in (0, 2, 4): ps += saddle((fx+x, .085, 2.80), (0, 0, 1), (0, 1, 0), r*.86)
    for i, x in enumerate((-.14, -.05, .04, .13)): ps += gland((fx+x, .040, fz-fh/2+.002), (0, 0, -1), .015, "SteelGalv"); ps += pipe([(fx+x, .040, fz-fh/2-.01), (fx+x, .040, 1.24), (fx+x, .078, 1.08), (fx+x, .078, .39)], .0125, "SteelGalv", weld=False)
    ps += [strut(.42, (fx, .124, .72), 'X'), box(.44, .030, .10, (fx, .078, 3.17), "SteelDark", .004), poly(rect(.50, .16, (fx, 3.17), ch=.02), .02, 'Y', (0, yb-.030, 0), "SteelDark", .003)]
    for i, x in enumerate((-.14, -.05, .04, .13)): ps += [box(.040, .008, .026, (fx+x, .062, .72), "SteelGalv", .001, 1)]
    ps += [cyl(.022, .012, (fx+x, .078, .395), 'Z', "Rubber", .002, 16, slice=9) for x in (-.14, -.05, .04, .13)]
    ps += ledge
    return export("SM_PG_WallB", ps, col=[((0, .16, 1.7), (2.5, .32, 3.4)), ((0, -.05, .14), (2.5, .10, .28)), ((-.625, .02, 1.82), (.55, .24, 1.0))])

def deck(x0, x1, y0, y1, t=.10, pitch=.20, mat="SteelGalv"):
    """Composite floor deck seen from below: trapezoidal troughs along X."""
    n = max(1, round((y1-y0)/pitch)); p = (y1-y0)/n; o = [(y0, t), (y0, .0)]
    for i in range(n): a = y0+i*p; o += [(a+p*.27, 0), (a+p*.36, .052), (a+p*.46, .052), (a+p*.50, .046), (a+p*.54, .052), (a+p*.64, .052), (a+p*.73, 0)]
    o += [(y1, 0), (y1, t)]; o = [o[i] for i in range(len(o)) if i == 0 or o[i] != o[i-1]]
    q = poly(o, x1-x0, 'X', (x0, 0, .002), mat, .0025, 1); q.slice = .25; ps = [q]
    ps += [bolt((x, y0+p*(i+.0)+.022, .002), '-Z', .0055, "SteelGalv") for i in range(1, n) for x in np.arange(x0+.10, x1-.05, .62)]; return ps
def ibeam_y(x, L, y=0, holes=(), h=.25, w=.14, mat="PaintDark"):
    """Main beam along Y, top flange under the deck, optional web penetrations with collars [(y, z, w, h)]."""
    tw, tf = .009, .015; ps = []; b = beam(L, h, w, tw, tf, 'Y', (x, y, -h/2), mat)
    if holes: b = cut(b, *[poly(slot(c, d, (a, z), 7) if c > d else circle(c/2, (a, z), 20), .06, 'X', (x-.03, 0, 0), mat, 0) for a, z, c, d in holes])
    b.slice = .16; ps.append(b)
    for a, z, c, d in holes: ps.append(poly(slot(c+.018, d+.018, (a, z), 7) if c > d else circle(c/2+.009, (a, z), 20), .036, 'X', (x-.018, 0, 0), mat, .002, 1, holes=[slot(c, d, (a, z), 7) if c > d else circle(c/2, (a, z), 20)]))
    return ps
def stiff(x, y, h=.25, w=.14, mat="PaintDark"):
    return [poly([(s*.006, -h+.015), (s*(w/2-.004), -h+.015), (s*(w/2-.004), -.015), (s*.006, -.015)][::s], .010, 'Y', (x, y-.005, 0), mat, .002, 1) for s in (-1, 1)]
def ceil_services(x0, x1, xs, y1=.62, y2=-.74):
    """Conduit group and a DN50 line that run through the beam webs, on deck hangers."""
    ps = []
    for dy, r, m in ((-.085, .017, "SteelGalv"), (-.040, .017, "SteelGalv"), (.004, .0125, "SteelGalv"), (.042, .0125, "SteelGalv"), (.082, .010, "Rubber")): ps.append(rod((x0, y1+dy, -.105), (x1, y1+dy, -.105), r, m, 14))
    ps += [sweep([(x0, y2, -.115), (x1, y2, -.115)], .030, "PaintRed", 20)]
    for x in xs:
        ps += [strut(.26, (x, y1, -.1225-.0405), 'X').rot(z=90, about=(x, y1, 0)).rot(x=0)][:0]+[box(.041, .27, .030, (x, y1, -.139), "SteelGalv", .003), *[rod((x, y1+s*.118, -.165), (x, y1+s*.118, .004), .005, "SteelGalv", 8) for s in (-1, 1)], *[stud((x, y1+s*.118, -.154), (0, 0, -1), .008, .8) for s in (-1, 1)]]
        ps += [tube(.0335, .0295, .030, (x+.12-.015, y2, -.115), 'X', "SteelDark", .001, 20), rod((x+.12, y2, -.084), (x+.12, y2, .004), .0055, "SteelGalv", 8), stud((x+.12, y2, -.074), (0, 0, 1), .009, .4), cyl(.022, .006, (x+.12, y2, -.004), 'Z', "SteelGalv", .001, 16)]
    return ps
def ceil():
    W, D = 2.5, 2.6; ps = deck(-W/2, W/2, -D/2, D/2)+[box(W, D, .09, (0, 0, .142), "Concrete", .001, 1)]; H = [(.62, -.115, .27, .12), (-.74, -.115, .10, .10)]
    for x in (-.625, .625):
        ps += ibeam_y(x, D, 0, H)+[k for y in (-1.02, 0, 1.02) for k in stiff(x, y)]
        for s in (-1, 1): ps += [box(.17, .014, .22, (x, s*(D/2-.045), -.125), "PaintDark", .002)]+[stud((x+a, s*(D/2-.052), z), (0, -s, 0), .013, 1.2) for a in (-.058, .058) for z in (-.06, -.125, -.19)]
    for s in (-1, 1): ps.append(beam(W, .20, .075, .009, .012, 'X', (0, 0, 0), "PaintDark", 'C').rot(z=0 if s < 0 else 180).move(0, s*(D/2-.0385), -.105))
    ps += ceil_services(-W/2, W/2, (-1.05, 0, 1.05-.0)); 
    # sprinkler drop, junction box, flat-bar wind bracing between the beams
    ps += [cast([sweep([(.30, -.74, -.115), (.30, -.74, -.19)], .017, n=14), cyl(.038, .07, (.265, -.74, -.115), 'X', bv=0, n=20)], "PaintRed", .0036, 3, .3), hexfit((.30, -.74, -.188), (0, 0, -1), .017, .022, "Brass"), rod((.30, -.74, -.21), (.30, -.74, -.235), .004, "Brass", 8), cyl(.021, .002, (.30, -.74, -.238), 'Z', "Brass", .0005, 14, slice=9)]
    ps += [box(.20, .16, .10, (.20, .28, -.055), "PaintGrey", .006), box(.21, .17, .006, (.20, .28, -.106), "PaintGrey", .002), *bolts([(.20+a, .28+b, -.109) for a in (-.085, .085) for b in (-.065, .065)], '-Z', .005), *gland((.20, .36, -.055), (0, 1, 0), .012), *tubing([(.20, .37, -.055), (.20, .50, -.055), (.20, .575, -.100)], .010, "SteelGalv", fit=False)]
    for s in (-1, 1):
        a, b = V3((-.57, -s*1.0, -.236)), V3((.57, s*1.0, -.236-.007*(s > 0))); d = b-a; q = box(d.length, .055, .006, (0, 0, 0), "PaintDark", .0015, 1); q.rot(z=math.degrees(math.atan2(d.y, d.x))); ps.append(q.move(*((a+b)/2)))
        ps += [box(.12, .12, .007, (sg*.60, sg*s*1.01, -.2295), "PaintDark", .002, 1) for sg in (-1, 1)]+[bolt((sg*.57, sg*s*1.0, -.2455), '-Z', .010) for sg in (-1, 1)]
    ps += [bolt((0, 0, -.2465), '-Z', .010)]
    return export("SM_PG_Ceil", ps, col=[((0, 0, .09), (W, D, .18)), ((-.625, 0, -.125), (.14, D, .25)), ((.625, 0, -.125), (.14, D, .25))])
def ceil_open():
    W, D = 2.5, 3.2; ox, oy = .75, 1.10; ps = []; bx = ox+.075; C = (.142, .09); H = [(-1.36, -.115, .10, .10), (1.36, -.115, .27, .12)]
    for x0, x1, y0, y1 in ((-W/2, -ox-.012, -D/2, D/2), (ox+.012, W/2, -D/2, D/2), (-ox-.012, ox+.012, -D/2, -oy-.012), (-ox-.012, ox+.012, oy+.012, D/2)):
        ps += deck(x0, x1, y0, y1, pitch=.20 if y1-y0 > 1 else .16)+[box(x1-x0, y1-y0, C[1], ((x0+x1)/2, (y0+y1)/2, C[0]), "Concrete", .001, 1)]
    for x in (-bx, bx):
        ps += ibeam_y(x, D, 0, H)+[k for y in (-oy-.055, -.55, 0, .55, oy+.055) for k in stiff(x, y)]
        for s in (-1, 1): ps += [box(.17, .014, .22, (x, s*(D/2-.045), -.125), "PaintDark", .002)]+[stud((x+a, s*(D/2-.052), z), (0, -s, 0), .013, 1.2) for a in (-.058, .058) for z in (-.06, -.125, -.19)]
    for s in (-1, 1):                                              # trimmers coped between the beams, web cleats
        b = beam(2*bx-.02, .25, .09, .010, .014, 'X', (0, 0, 0), "PaintDark", 'C').rot(z=0 if s > 0 else 180).move(0, s*(oy+.052), -.125); ps.append(b)
        ps += [box(.075, .012, .16, (t*(bx-.055), s*(oy+.052-.045-.006+.0), -.125), "PaintDark", .002) for t in (-1, 1)]+[stud((t*(bx-.055), s*(oy-.005), z), (0, -s, 0), .012, 1) for t in (-1, 1) for z in (-.17, -.08)]
        ps.append(beam(W, .20, .075, .009, .012, 'X', (0, 0, 0), "PaintDark", 'C').rot(z=0 if s < 0 else 180).move(0, s*(D/2-.0385), -.105))
    # coaming: welded plate lining up to the spine floor beams, stiffening bead and a rubbing angle at the lip
    zt = .40
    for s in (-1, 1):
        ps += [box(2*ox+.02, .010, zt+.02, (0, s*(oy+.005), (zt-.02)/2), "PaintDark", .002), box(.010, 2*oy, zt+.02, (s*(ox+.005), 0, (zt-.02)/2), "PaintDark", .002)]
        ps += [box(2*ox-.01, .012, .035, (0, s*(oy-.006), .02), "PaintAccent", .003), box(.012, 2*oy-.02, .035, (s*(ox-.006), 0, .02), "PaintAccent", .003)]
        ps += [box(.008, .030, .30, (x, s*(oy-.015), .21), "PaintDark", .002, 1) for x in (-.375, 0, .375)]+[box(.030, .008, .30, (s*(ox-.015), y, .21), "PaintDark", .002, 1) for y in (-.733, -.366, 0, .366, .733)]
        ps += [bolt((x, s*(oy-.012), .02), '-Y' if s > 0 else 'Y', .008) for x in (-.6, -.2, .2, .6)]+[bolt((s*(ox-.012), y, .02), '-X' if s > 0 else 'X', .008) for y in (-.9, -.45, 0, .45, .9)]
    ps += ceil_services(-W/2, W/2, (-1.08, 0, 1.08), 1.36, -1.36)
    # drip gutter on one side of the opening with a spout, since the grating above is washed down
    ps += [poly([(-ox-.0, -.055), (-ox+.075, -.055), (-ox+.075, -.015), (-ox+.0775, -.015), (-ox+.0775, -.0575), (-ox-.0, -.0575)], 2*oy-.03, 'Y', (0, -oy+.015, 0), "SteelGalv", .0006, 1), rod((-ox+.038, -oy+.10, -.05), (-ox+.038, -oy+.10, -.135), .016, "SteelGalv", 14)]
    b = [((x, 0, .09), (W/2-ox, D, .18)) for x in (-(W/2+ox)/2, (W/2+ox)/2)]+[((0, s*(D/2+oy)/2, .09), (2*ox, D/2-oy, .18)) for s in (-1, 1)]+[((s*bx, 0, -.125), (.15, D, .25)) for s in (-1, 1)]+[((0, s*(oy+.05), -.125), (1.5, .10, .25)) for s in (-1, 1)]
    return export("SM_PG_CeilOpen", ps, col=b)

def pg_floor():
    """Slab with a grated trench on the -Y side and kerbs on both edges. Clear, flat walkway y = -0.70 .. +1.18."""
    W, D = 2.5, 2.6; t0, t1 = -1.10, -.70; ps = []
    ps += [box(W, D/2-t1-.016, .18, (0, (D/2+t1+.016)/2, -.09), "Concrete", .004, 2), box(W, D/2+t0-.016, .18, (0, (-D/2+t0-.016)/2, -.09), "Concrete", .004, 2)]
    ps += [poly([(t0-.10, -.10), (t0-.10, -.55), (t1+.10, -.55), (t1+.10, -.10), (t1, -.10), (t1, -.40), (t1-.08, -.44), (t0+.08, -.44), (t0, -.40), (t0, -.10)], W, 'X', (-W/2, 0, 0), "Concrete", .006, 2)]
    for s, y in ((-1, t0), (1, t1)):                                 # curb angles with a grating seat, welded anchors hidden in the slab
        a = [(y+s*.016, 0), (y, 0), (y, -.034), (y-s*.030, -.034), (y-s*.030, -.040), (y, -.040), (y, -.10), (y+s*.016, -.10)]; ps.append(poly(a[::-1] if s > 0 else a, W, 'X', (-W/2, 0, 0), "SteelGalv", .0015, 1))
    for i in (-1, 1):
        ps += grating(1.236, .392, (i*.625, (t0+t1)/2, 0), pitch=.0344, bar=(.005, .030), cross=.10)
        ps += [k for x in (-.45, .45) for y in (-.13, .13) for k in (box(.040, .030, .003, (i*.625+x, (t0+t1)/2+y, .000), "SteelGalv", .0008, 1), bolt((i*.625+x, (t0+t1)/2+y, .0005), 'Z', .0055))]
    # in the trench: brine up to the shoulders of the pipes, drain main on chairs, two cable runs
    bm = bmesh.new(); bmesh.ops.create_grid(bm, x_segments=20, y_segments=4, size=.5); bmesh.ops.scale(bm, vec=(W, t1-t0+.004, 1), verts=bm.verts); me = bpy.data.meshes.new("brine"); bm.to_mesh(me); bm.free(); ps.append(Part(me, "Brine", 0, raw=True, smooth=60).move(0, (t0+t1)/2, -.335))
    ps += [sweep([(-W/2, -.83, -.325), (W/2, -.83, -.325)], .055, "SteelGalv", 36), sweep([(-W/2, -.965, -.335), (W/2, -.965, -.335)], .032, "SteelGalv", 24)]
    ps += [k for x in (-.80, .45) for k in (box(.045, .30, .030, (x, -.90, -.408), "SteelGalv", .003), tube(.0585, .0545, .045, (x-.0225, -.83, -.325), 'X', "SteelDark", .001, 36), tube(.0355, .0315, .045, (x-.0225, -.965, -.335), 'X', "SteelDark", .001, 24))]
    for i in range(4): ps.append(sweep(curve([(-W/2, -1.045+.016*i, -.10-.032*(i % 2)), (-.6, -1.040+.014*i, -.115-.03*(i % 2)+R(-.01, .01)), (.5, -1.048+.016*i, -.108-.034*(i % 2)+R(-.01, .01)), (W/2, -1.045+.016*i, -.10-.032*(i % 2))], 6), .0115, "Rubber", 8))
    ps += [box(.030, .075, .006, (x, -1.050, -.160), "SteelGalv", .001, 1) for x in (-1.0, -.25, .5, 1.1)]
    # kerbs: -Y wall kerb and +Y equipment kerb with steel nosing
    ps += [poly([(-D/2, -.01), (-D/2+.085, -.01), (-D/2+.085, .06), (-D/2+.060, .085), (-D/2, .085)], W, 'X', (-W/2, 0, 0), "Concrete", .006, 3), poly([(D/2-.12, -.01), (D/2, -.01), (D/2, .085), (D/2-.095, .085), (D/2-.12, .060)], W, 'X', (-W/2, 0, 0), "Concrete", .006, 3)]
    ps += [poly([(D/2-.1235, .0), (D/2-.1235, .0585), (D/2-.0965, .0885), (D/2-.060, .0885), (D/2-.060, .0845), (D/2-.0945, .0845), (D/2-.1185, .0575), (D/2-.1185, .0)], W, 'X', (-W/2, 0, 0), "PaintAccent", .0008, 1)]
    cx, cy = -.62, .42
    ps += [poly(rect(.66, .56, (cx, cy)), .006, 'Z', (0, 0, -.0045), "SteelGalv", .001, 1, holes=[rect(.60, .50, (cx, cy))]), poly(rect(.592, .492, (cx, cy)), .006, 'Z', (0, 0, -.0045), "FloorPlate", .0012, 1), chequer(.54, .44, (cx, cy, .0014))]
    ps += [cyl(.013, .0015, (cx+x, cy+y, .0012), 'Z', "SteelDark", .0004, 16, slice=9) for x in (-.27, .27) for y in (-.22, .22)]+[poly(slot(.05, .018, (cx+x, cy)), .0006, 'Z', (0, 0, .0014), "PlasticBlack", 0) for x in (-.255, .255)]
    # flush embeds: saw-cut joint filler, lifting socket covers, a tundish floor drain feeding the trench
    ps += [box(.012, D/2-t1-.02, .004, (.0, (D/2+t1)/2-.06+.0, -.0012), "Rubber", 0, 1)]
    ps += [cyl(.048, .006, (x, y, -.0048), 'Z', "SteelDark", .0012, 28, slice=9) for x, y in ((-.98, -.42), (.90, .95))]+[cyl(.012, .002, (x, y, .0004), 'Z', "SteelRaw", .0004, 6, slice=9) for x, y in ((-.98, -.42), (.90, .95))]
    ps += [poly(rect(.24, .24, (.62, -.45), ch=.0), .006, 'Z', (0, 0, -.0048), "SteelDark", .001, 1, holes=[rect(.20, .20, (.62, -.45))]), box(.20, .20, .004, (.62, -.45, -.0035), "PlasticBlack", 0, 1)]+[box(.20, .007, .005, (.62, -.45-.09+.018*i, -.0014), "SteelDark", .0008, 1, slice=9) for i in range(11)]
    return export("SM_PG_Floor", ps, col=[((0, 0, -.10), (W, D, .20)), ((0, -D/2+.0425, .0425), (W, .085, .085)), ((0, D/2-.06, .0425), (W, .12, .085))])

# ------------------------------------------------------------------ stair
def chequer(w, l, at, pitch=.036, mat="FloorPlate"):
    """Raised five-bar-free lozenge pattern (alternating +-45 deg) as light geometry; plate top at at.z."""
    def f(bm):
        a, b, h = .0145, .0044, .0018; v0 = [bm.verts.new(c) for c in ((-a, 0, 0), (0, -b, 0), (a, 0, 0), (0, b, 0))]; v1 = [bm.verts.new(c) for c in ((-a*.55, 0, h), (0, -b*.45, h), (a*.55, 0, h), (0, b*.45, h))]
        for i in range(4): bm.faces.new((v0[i], v0[(i+1) % 4], v1[(i+1) % 4], v1[i]))
        bm.faces.new(v1)
    me = raw_mesh("loz", f); bm = bmesh.new(); nx, ny = int(w/pitch*1.414), int(l/pitch*1.414); p = pitch*.707
    for i in range(nx):
        for j in range(ny):
            if (i+j) % 2: continue
            x, y = -w/2+(i+.5)*w/nx, -l/2+(j+.5)*l/ny; M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(math.radians(45 if i % 2 else -45), 4, 'Z'); q = me.copy(); q.transform(M); bm.from_mesh(q); bpy.data.meshes.remove(q)
    m2 = bpy.data.meshes.new("cq"); bm.to_mesh(m2); bm.free(); return Part(m2, mat, 0, raw=True, smooth=80).move(*at)
def pg_stair():
    """Rise 4.0 m, 20 risers of 0.20, 19 treads of 0.27, going down along +X. Clear width 1.10."""
    N, rz, g = 20, .20, .27; run = (N-1)*g; w = 1.10; ps = []; ang = math.degrees(math.atan2(rz, g)); sy = w/2+.045
    tr = chequer(g-.045, w-.02, (0, 0, 0))
    for i in range(1, N):
        z = 4.0-rz*i; x = g*(i-.5); pr = [(-g/2-.012, 0), (g/2-.004, 0), (g/2, -.004), (g/2, -.038), (g/2-.005, -.038), (g/2-.005, -.007), (-g/2-.007, -.007), (-g/2-.007, .045), (-g/2-.012, .045)]
        t = poly([(a, b) for a, b in pr], w, 'Y', (x, -w/2, z), "FloorPlate", .0014, 1); t.slice = .28; ps += [t, tr.copy().move(x-.0135, 0, z)]
        ps += [box(.030, w-.02, .0035, (x+g/2-.018, 0, z+.0010), "PaintAccent", .0008, 1, slice=.3), beam(g-.05, .045, .045, .005, .005, 'X', (0, 0, 0), "PaintDark", 'L').move(x, -w/2+.0235, z-.0305), beam(g-.05, .045, .045, .005, .005, 'X', (0, 0, 0), "PaintDark", 'L').rot(z=180).move(x, w/2-.0235, z-.0305)]
        for s in (-1, 1): ps += [bolt((x+d, s*(w/2-.006), z-.034), '-Y' if s > 0 else 'Y', .0075) for d in (-.07, .07)]+[bolt((x+d, s*(w/2-.03), z), 'Z', .0055) for d in (-.08, .06)]
    # channel stringers, webs towards the tread, with foot plates and a top fish plate
    L = math.hypot(run+.27, 4.0); d = V3((run+g, 0, -4.0)).normalized(); h = .28
    for s in (-1, 1):
        y0 = s*(w/2+.004); up = .075/math.cos(math.radians(ang)); dn = .235/math.cos(math.radians(ang)); k = rz/g
        o = [(-.0, 4.0+.06), (.02, 4.0+.06), (run+g+.02+(up-.06*0)/k*.0, 0+up-.02*k), (run+g+.02, 0), (run+g-dn/k, 0), (-.0, 4.0-dn)]
        top = lambda x: 4.0+up-k*x
        o = [(-.0, 4.0-dn), (0, 4.0-.004), (.075/k*.0+.0, 4.0-.004), (up/k*0+.10, top(.10)), (run+g+.03, top(run+g+.03)), (run+g+.03, .012), (run+g-(dn-.012)/k*1.0, .012)]
        o = [(0, 4.0-dn), (0, 4.0-.004), (.02, 4.0+.0), (.10, top(.10)), (run+g+.03, top(run+g+.03)), (run+g+.03, .012), ((4.0-dn-.012)/k, .012)]
        web = poly(o if s < 0 else o, .010, 'Y', (0, y0-.005 if s > 0 else y0-.005, 0), "PaintDark", .002, 1); web.slice = .3; web.face_mats = .55; ps.append(web)
        for off, x0, x1 in ((up-.006, .10, run+g+.03), (-dn+.006, .0, (4.0-dn-.012)/k)):       # flanges
            a, b = V3((x0, 0, 4.0+off-k*x0)), V3((x1, 0, 4.0+off-k*x1)); f = box((b-a).length, .070, .012, (0, 0, 0), "PaintDark", .002, 1, slice=.3).rot(y=ang); ps.append(f.move((a.x+b.x)/2, y0+s*.034, (a.z+b.z)/2))
        fx = run+g-.13; ps += [box(.36, .16, .012, (fx+.02, y0+s*.035, .006), "PaintDark", .003), *[stud((fx+.02+e, y0+s*.075, .012), (0, 0, 1), .013, 1.8) for e in (-.13, .13)]]
        ps += [box(.012, .10, .30, (-.006+.012, y0+s*.050, 3.84), "PaintDark", .003), *[stud((.012, y0+s*.070, z), (1, 0, 0), .012, 1.2) for z in (3.75, 3.84, 3.93)]]
        # guard rail: stanchions bolted to the stringer web, sleeved top rail, knee rail
        ry = y0+s*.040; H = 1.0; S = [g*q for q in (.55, 4.5, 8.5, 12.5, 16.5, 19.45)]
        for x in S:
            zb = 4.0-k*x; zf = zb+up; ps += [cyl(.021, H-up, (x, ry, zf-.008), 'Z', "PaintAccent", 0, 20, slice=.14), box(.135, .062, .010, (x, ry, zf+.005), "PaintAccent", .002).rot(y=ang, about=(x, ry, zf)), cyl(.0265, .035, (x, ry, zf-.004), 'Z', "PaintAccent", .004, 20)]
            for e in (-.050, .050): ps.append(stud((x+e*math.cos(math.radians(ang)), ry, zf+.010-e*math.sin(math.radians(ang))+.002), (math.sin(math.radians(ang)), 0, math.cos(math.radians(ang))), .0095, 1.2))
            ps += [cyl(.0285, .05, (x, ry, zb+H-.030), 'Z', "PaintAccent", .004, 18), cyl(.027, .045, (x, ry, zb+H*.5-.022), 'Z', "PaintAccent", .004, 18)]
        zz = lambda x, q: 4.0-k*x+q
        x0, x1 = S[0], S[-1]; T = [(x0-.16, ry, 4.0+H-.02), (x0-.02, ry, zz(x0-.02, H)), (x1+.05, ry, zz(x1+.05, H)), (x1+.17, ry, zz(x1+.17, H)-.02), (x1+.17, ry, zz(x1+.17, H*.5)), (x1, ry, zz(x1, H*.5)), (x0, ry, zz(x0, H*.5)), (x0-.16, ry, 4.0+H*.5-.02+.0), (x0-.16, ry, 4.0+H-.02)]
        ps += [sweep(fillet(T[:5]+[(x1-.0, ry, zz(x1, H*.5))], .07, 7), .0215, "PaintAccent", 18), sweep([(q, ry, zz(q, H*.5)) for q in np.linspace(x1+.06, x0-.03, 24)], .0170, "PaintAccent", 16), rod((x0-.03, ry, zz(x0-.03, H*.5)), (x0-.03+.0, ry, zz(x0-.03, H)), .0170, "PaintAccent", 16)]
        for x in (S[1]+.40, S[3]+.40): c = V3((x, ry, zz(x, H))); ps += [rod(c-d*.055, c+d*.055, .0255, "PaintAccent", 18), bolt(c+V3((0, s*.0255, 0))-d*.03, 'Y' if s > 0 else '-Y', .0045), bolt(c+V3((0, s*.0255, 0))+d*.03, 'Y' if s > 0 else '-Y', .0045)]
    # tie rods and cross struts under the flight, top nosing plate
    for q in (3, 8, 13, 17): x = g*q; z = 4.0-k*x-.20; ps.append(box(.06, w+.0, .06, (x, 0, z), "PaintDark", .004)); ps += [box(.09, .008, .09, (x, s*(w/2-.006), z), "PaintDark", .002, 1) for s in (-1, 1)]
    ps += [box(.012, w-.01, .20, (.006, 0, 3.895), "PaintDark", .002), *[bolt((.012, y, 3.87), 'X', .012) for y in (-.40, -.13, .13, .40)]]
    c = (run+g)/2; col = [((c+.153*math.sin(math.radians(ang))*-1, 0, 2.0-.153*math.cos(math.radians(ang))), (L+.0, w+.16, .306), (0, ang, 0))]
    for s in (-1, 1): col.append(((c, s*(w/2+.055), 2.0+.50), (L, .07, 1.02*math.cos(math.radians(ang))+.0), (0, ang, 0)))
    return export("SM_PG_Stair", ps, col=col)

def tag(name, sid):
    return lambda: export(name, [sign(sid, .40)]+[bolt((x, -.0035, z), '-Y', .005) for x in (-.19, .19) for z in (-.038, .038)], col=None)

# ================================================================== runner
BUILD = {}
def reg(name, fn): BUILD[name] = fn
reg("SM_Pump_Unit", pump_unit); reg("SM_Pump_UnitBurst", pump_unit_burst)
reg("SM_Pipe200_100", lambda: pipe200(1.0, "SM_Pipe200_100")); reg("SM_Pipe200_250", lambda: pipe200(2.5, "SM_Pipe200_250"))
reg("SM_Pipe200_Elbow", elbow200); reg("SM_Pipe200_Tee", tee200); reg("SM_Pipe200_Valve", valve200); reg("SM_Valve_Wheel", valve_wheel)
reg("SM_Pipe200_Foil250", foil250); reg("SM_Pipe200_Hanger", hanger200); reg("SM_Pipe200_Stand", stand200); reg("SM_Pipe200_Stand115", lambda: stand200(1.15, "SM_Pipe200_Stand115")); reg("SM_Pipe80_Rack250", rack80); reg("SM_Pipe80_Rack250B", lambda: rack80("B", "SM_Pipe80_Rack250B")); reg("SM_Pipe80_Rack250C", lambda: rack80("C", "SM_Pipe80_Rack250C")); reg("SM_Pipe80_End", end80); reg("SM_Pipe80_Wall", wall80)
reg("SM_PG_WallA", wall_a); reg("SM_PG_WallB", wall_b); reg("SM_PG_WallPlain", lambda: wall_b(True)); reg("SM_PG_CornerPost", corner_post); reg("SM_PG_Ceil", ceil); reg("SM_PG_CeilOpen", ceil_open); reg("SM_PG_Floor", pg_floor); reg("SM_PG_Stair", pg_stair)
reg("SM_PG_TagP101", tag("SM_PG_TagP101", "P101")); reg("SM_PG_TagP103", tag("SM_PG_TagP103", "P103"))
reg("SM_PG_Manifold", manifold); reg("SM_PG_Exchanger", exchanger)

def man(x=0, y=0, z=0):
    """1.75 m scale figure for previews only."""
    p = [lathe([(0, 0), (.16, 0), (.19, .5), (.22, 1.0), (.23, 1.35), (.09, 1.50), (.11, 1.62), (.09, 1.73), (0, 1.75)], (x, y, z), 'Z', "PlasticGrey", 0, 20)]
    return build("man", p, ao=False)
_lib = {}
def load(name):
    """Exported mesh back from Art/out, preview materials reattached."""
    if name in _lib: return _lib[name]
    old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, name+".fbx")); o = None
    for k in set(bpy.data.objects)-old:
        if k.name.startswith("UCX"): bpy.data.objects.remove(k)
        else: o = k
    me = o.data; me.transform(o.matrix_world); bpy.data.objects.remove(o)
    for i, m in enumerate(me.materials): me.materials[i] = material(m.name.split(".")[0])
    _lib[name] = me; return me
def put(name, x=0, y=0, z=0, r=(0, 0, 0)):
    o = bpy.data.objects.new(name, load(name)); bpy.context.scene.collection.objects.link(o); o.matrix_world = Matrix.Translation((x, y, z)) @ (Matrix.Rotation(math.radians(r[2]), 4, 'Z') @ Matrix.Rotation(math.radians(r[1]), 4, 'Y') @ Matrix.Rotation(math.radians(r[0]), 4, 'X')); return o
def assembly():
    O = []; P = lambda *a, **k: O.append(put(*a, **k)); B = 2.5; hz, py = 2.35, .74
    for i in range(-1, 4):
        P("SM_PG_Floor", i*B); P("SM_PG_WallA" if i % 2 else "SM_PG_WallB", i*B, 1.3); P("SM_PG_WallB" if i == 2 else "SM_PG_WallA", i*B, -1.3, 0, (0, 0, 180))
        if i != 1: P("SM_PG_Ceil", i*B, 0, 3.4)
    P("SM_PG_CeilOpen", B, 0, 3.4)
    for x, n in ((0, "SM_Pump_Unit"), (3.1, "SM_Pump_UnitBurst")):
        P(n, x, py); P("SM_Pipe200_Valve", x-.40, py-.31, 1.45, (0, -90, 0)); P("SM_Valve_Wheel", x-.40, py-.31-.56, 1.75, (0, 20, 0)); P("SM_Pipe200_Tee", x-.70, py-.31, hz, (180, 0, 0))
        P("SM_Pipe200_100", x-.84, py+.31, 1.45, (0, -90, 0)); P("SM_Pipe200_Hanger", x+.45, py-.31, hz)
    P("SM_PG_TagP101", .62, py-.5, .075)
    P("SM_Pipe200_250", -.10, py-.31, hz); P("SM_Pipe200_250", -3.2, py-.31, hz); P("SM_Pipe200_250", 3.0, py-.31, hz); P("SM_Pipe200_Elbow", -.7, py-.31, hz, (0, 0, 180))
    for i in range(-1, 3): P("SM_Pipe200_Foil250", -3.75+B*i+2.5, py+.31, 2.80)
    P("SM_PG_Manifold", 1.7, -1.21, 1.25, (0, 0, 180)); P("SM_Pipe80_Rack250", 0-B, -1.21, 2.2, (0, 0, 180)); P("SM_Pipe80_Rack250", 4.2+.0, -1.21, 2.2, (0, 0, 180)); P("SM_PG_Exchanger", 6.9, .72, 0)
    m = man(4.4, -.35); O.append(m)
    L = [((-.6, -.3, 3.0), 70, (1, .80, .52), .35), ((2.6, .1, 3.9), 80, (.75, .86, 1), .8), ((5.4, -.2, 3.0), 60, (1, .78, .5), .35), ((-3.2, -.2, 2.4), 22, (.7, .82, 1), .6)]
    shot("pump_assembly", (-2.55, -.62, 1.65), (2.4, .10, 1.32), O[:-1], 78, (1600, 900), 96, lights=L, ambient=.10, floor=False)
    shot("pump_assembly_burst", (1.45, -.72, 1.65), (3.0, .5, 1.25), O, 74, (1600, 900), 96, lights=L, ambient=.10, floor=False)
    shot("pump_assembly_back", (6.3, -.65, 1.65), (1.0, .05, 1.35), O[:-1], 78, (1600, 900), 96, lights=L, ambient=.10, floor=False)
SHOTS = {
    "SM_Pipe200_100": lambda o: shot("pump_pipe200_100", (-.25, -1.25, .55), (.5, 0, 0), [o], 48, key=.8, ambient=.35),
    "SM_Pipe200_250": lambda o: shot("pump_pipe200_250", (.75, -1.9, .75), (1.3, 0, 0), [o], 62, key=.35, ambient=.35),
    "SM_Pipe200_Elbow": lambda o: shot("pump_pipe200_elbow", (-.45, -1.05, .75), (.15, 0, .13), [o], 45, key=.7, ambient=.35),
    "SM_Pipe200_Tee": lambda o: shot("pump_pipe200_tee", (-.25, -1.15, .75), (.28, 0, .08), [o], 45, key=.7, ambient=.35),
    "SM_Pipe200_Valve": lambda o: shot("pump_pipe200_valve", (-.35, -1.25, .65), (.30, -.2, 0), [o], 45, key=.55, ambient=.35),
    "SM_Valve_Wheel": lambda o: shot("pump_valve_wheel", (-.25, -.62, .22), (0, 0, 0), [o], 45, key=.7, ambient=.35, floor=False),
    "SM_Pipe200_Foil250": lambda o: shot("pump_pipe200_foil250", (.2, -1.45, .65), (1.05, 0, -.02), [o], 62, key=.3, ambient=.35),
    "SM_Pipe200_Hanger": lambda o: shot("pump_pipe200_hanger", (-.75, -1.35, .75), (0, 0, .38), [o], 50, key=.8, ambient=.4, floor=False),
    "SM_Pipe200_Stand": lambda o: shot("pump_pipe200_stand", (-.75, -1.25, .25), (0, 0, -.36), [o], 48, key=.8, ambient=.4),
    "SM_Pipe80_Rack250": lambda o: (shot("pump_pipe80_rack250", (-.9, -2.0, .55), (.0, 0, 0), [o], 60, key=.35, ambient=.35, floor=False), shot("pump_pipe80_rack250_close", (-.15, -.95, .35), (.35, 0, -.02), [o], 55, key=.25, ambient=.35, floor=False)),
    **{f"SM_Pipe80_Rack250{k}": lambda o, k=k: (shot(f"pump_pipe80_rack250{k.lower()}", (-.9, -2.0, .55), (.0, 0, 0), [o], 60, key=.35, ambient=.35, floor=False), shot(f"pump_pipe80_rack250{k.lower()}_close", (-.25, -.95, .35), (.15, 0, -.02), [o], 58, key=.25, ambient=.35, floor=False)) for k in "BC"},
    "SM_PG_WallA": lambda o: shot("pump_pg_walla", (-.75, -2.6, 1.65), (.05, 0, 1.6), [o], 66, key=.55, ambient=.35),
    "SM_PG_WallPlain": lambda o: shot("pump_pg_wallplain", (.55, -2.6, 1.65), (-.05, 0, 1.6), [o], 66, key=.6, ambient=.35),
    "SM_PG_CornerPost": lambda o: (shot("pump_pg_cornerpost", (1.1, -1.3, 1.75), (.05, 0, 1.65), [o], 74, key=.8, ambient=.35, res=(900, 1200)), shot("pump_pg_cornerpost_foot", (.8, -.9, .75), (.06, -.05, .35), [o], 45, key=.8, ambient=.35, res=(900, 700))),
    "SM_PG_WallB": lambda o: (shot("pump_pg_wallb", (.55, -2.6, 1.65), (-.05, 0, 1.6), [o], 66, key=.6, ambient=.35), shot("pump_pg_wallb_close", (.05, -1.2, 1.75), (-.55, 0, 1.7), [o], 62, key=.45, ambient=.35)),
    "SM_PG_Ceil": lambda o: shot("pump_pg_ceil", (-1.5, -1.9, -1.9), (.1, .1, -.1), [o], 62, floor=False, ambient=.5, lights=[((-1.5, -2, -3), 260, (1, .95, .85), .8), ((2, 1.5, -2), 90, (.7, .8, 1), 1)]),
    "SM_PG_CeilOpen": lambda o: shot("pump_pg_ceilopen", (-1.3, -2.3, -2.2), (.1, .1, .0), [o], 62, floor=False, ambient=.5, lights=[((-1.5, -2, -3), 260, (1, .95, .85), .8), ((2, 1.5, -2), 90, (.7, .8, 1), 1), ((0, 0, 3), 200, (1, 1, 1), 1)]),
    "SM_PG_Floor": lambda o: shot("pump_pg_floor", (-1.5, -2.3, 1.5), (.0, -.35, .0), [o], 55, floor=False, key=.7, ambient=.35),
    "SM_PG_Stair": lambda o: (shot("pump_pg_stair", (7.4, -3.4, 2.6), (2.7, 0, 2.05), [o, man(5.9, 0, 0)], 52, key=.7, ambient=.35), shot("pump_pg_stair_close", (5.0, -.15, 1.95), (3.4, .05, 1.25), [o], 62, key=.35, ambient=.4)),
    "SM_PG_Manifold": lambda o: (shot("pump_pg_manifold", (-.9, -2.5, .45), (.0, 0, -.08), [o], 58, key=.5, ambient=.35, floor=False), shot("pump_pg_manifold_close", (-1.0, -1.0, .35), (-.45, -.1, .02), [o], 55, key=.8, ambient=.35, floor=False)),
    "SM_PG_Exchanger": lambda o: (shot("pump_pg_exchanger", (-1.5, -2.9, 1.75), (-.05, 0, .85), [o], 50, key=1.1, ambient=.35), shot("pump_pg_exchanger_close", (-1.0, -1.5, 1.55), (-.25, 0, 1.0), [o], 58, key=.8, ambient=.35)),
    "SM_Pump_UnitBurst": lambda o: (shot("pump_unitburst", (-.55, -2.35, 1.65), (.0, 0, .78), [o], 50, key=1.25, ambient=.35),
                               shot("pump_unitburst_close", (-.75, -1.25, 1.62), (-.36, -.28, 1.12), [o], 55, key=1.0, ambient=.35)),
    "SM_Pump_Unit": lambda o: (shot("pump_unit", (-.95, -2.45, 1.75), (.0, 0, .74), [o], 52, key=1.25, ambient=.35),
                               shot("pump_unit_close", (-1.25, -1.15, 1.45), (-.55, 0, .82), [o], 55, key=1.0, ambient=.35),
                               shot("pump_unit_motor", (1.55, -1.15, 1.45), (.55, 0, .80), [o], 55, key=1.0, ambient=.35)),
}
if __name__ == "__main__":
    args = [a for a in (sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else [])]
    if "stats" in args:
        for f in (pump_base, pump_casing, lambda: bearing_end(1), coupling, motor, discharge_spool, suction_bellows, seal_flush, gauge_board, estop):
            q = flat(f()); o = build("s", q, ao=False); print("stats", f.__name__, len(q), sum(len(x.vertices)-2 for x in o.data.polygons)); bpy.data.objects.remove(o)
        sys.exit()
    if "assembly" in args: assembly()
    names = [a for a in args if a in BUILD] or ([] if args else list(BUILD))
    for n in names:
        o = BUILD[n]()
        if "noshot" not in args and n in SHOTS: SHOTS[n](o)
        elif "noshot" not in args:
            c = V3([(o.bound_box[0][i]+o.bound_box[6][i])/2 for i in range(3)]); s = max(o.dimensions); shot("pump_"+n[3:].lower(), c+V3((-.55, -1.15, .5))*s, c, [o], 50, key=1.2, ambient=.35)
        o.hide_render = True; bpy.data.objects.remove(o)
