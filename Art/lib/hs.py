"""NB-7 hard-surface toolkit (Blender 5.2, headless).

Conventions
  * metres, Z up. Assets are authored in UE axes already mirrored by the FBX path:
    Blender +X -> UE +X, Blender +Y -> UE -Y. "Front" (the side a player sees) faces Blender -Y = UE +Y.
  * Every part is a separate solid with its own bevel, material and random id. Parts may intersect.
  * Vertex colour "Col" (linear): R = convex edge wear, G = contact occlusion (1 open .. 0 closed),
    B = random per part, A = 1.
  * UV0 is metric: 1 UV unit = 1 m, projected in part-local space so grain follows the part.
"""
import bpy, bmesh, math, random, os, json, time
import numpy as np
from mathutils import Vector, Matrix, Euler, Quaternion

ROOT = os.environ.get("NB7_ROOT") or os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUT = os.path.join(ROOT, "Art", "out")
PREVIEW = os.path.join(ROOT, "Art", "preview")

# slot name -> (preview colour, metallic, roughness, emission)
MATS = {
    "PaintGrey":   ((0.30, 0.30, 0.28), 0, .50, 0), "PaintDark":  ((0.055, 0.058, 0.06), 0, .48, 0),
    "PaintAccent": ((0.52, 0.27, 0.035), 0, .45, 0), "PaintGreen": ((0.09, 0.17, 0.145), 0, .48, 0),
    "PaintWhite":  ((0.62, 0.63, 0.60), 0, .35, 0), "PaintRed":   ((0.36, 0.035, 0.025), 0, .42, 0),
    "PaintBlue":   ((0.06, 0.12, 0.22), 0, .45, 0),
    "SteelRaw":    ((0.55, 0.54, 0.52), 1, .38, 0), "SteelGalv":  ((0.50, 0.52, 0.53), 1, .45, 0),
    "SteelDark":   ((0.16, 0.155, 0.15), 1, .45, 0), "Stainless":  ((0.62, 0.61, 0.59), 1, .24, 0),
    "Brass":       ((0.60, 0.43, 0.18), 1, .35, 0), "Copper":     ((0.62, 0.32, 0.20), 1, .35, 0),
    "Rust":        ((0.20, 0.085, 0.035), 0, .85, 0),
    "Rubber":      ((0.022, 0.022, 0.022), 0, .70, 0), "PlasticBlack": ((0.03, 0.03, 0.032), 0, .45, 0),
    "PlasticGrey": ((0.25, 0.25, 0.24), 0, .50, 0), "Foil":       ((0.60, 0.60, 0.60), 1, .30, 0),
    "Concrete":    ((0.24, 0.23, 0.21), 0, .85, 0), "FloorPlate": ((0.20, 0.20, 0.195), 1, .45, 0),
    "FloorRubber": ((0.035, 0.036, 0.036), 0, .60, 0), "Epoxy":   ((0.34, 0.38, 0.35), 0, .25, 0),
    "Fabric":      ((0.10, 0.10, 0.09), 0, .90, 0), "Paper":      ((0.68, 0.64, 0.54), 0, .80, 0),
    "Growth":      ((0.55, 0.46, 0.34), 0, .60, 0), "Rock":       ((0.12, 0.12, 0.13), 0, .85, 0),
    "Glass":       ((0.75, 0.85, 0.83), 0, .06, 0), "Lens":       ((0.60, 0.62, 0.60), 0, .15, 0),
    "EmisWhite":   ((0.85, 0.93, 1.0), 0, .4, 9), "EmisWarm":    ((1.0, 0.60, 0.25), 0, .4, 9),
    "EmisRed":     ((1.0, 0.05, 0.03), 0, .4, 7), "EmisGreen":   ((0.10, 1.0, 0.45), 0, .4, 6),
    "EmisAmber":   ((1.0, 0.42, 0.05), 0, .4, 7), "EmisCyan":    ((0.30, 0.85, 1.0), 0, .4, 6),
    "Screen":      ((0.05, 0.25, 0.25), 0, .2, 1.5), "Sign":        ((0.55, 0.45, 0.15), 0, .45, 0),
}
_rng = random.Random(7)
_mat_cache = {}

def seed(n): _rng.seed(n)
def R(a, b): return _rng.uniform(a, b)

def reset(s=7):
    bpy.ops.wm.read_factory_settings(use_empty=True); _mat_cache.clear(); seed(s)

def material(slot):
    if slot in _mat_cache: return _mat_cache[slot]
    if slot not in MATS: raise KeyError(f"unknown material slot {slot!r}; use one of {sorted(MATS)}")
    c, metal, rough, emi = MATS[slot]
    m = bpy.data.materials.new(slot); m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs["Metallic"].default_value = metal; b.inputs["Roughness"].default_value = rough
    b.inputs["Base Color"].default_value = (*c, 1)
    if slot == "Glass":
        b.inputs["Transmission Weight"].default_value = .92; b.inputs["Roughness"].default_value = .04
    elif emi:
        b.inputs["Emission Color"].default_value = (*c, 1); b.inputs["Emission Strength"].default_value = emi
    else:   # preview only: show the wear mask the way the engine material will read it
        vc = nt.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"
        sep = nt.nodes.new("ShaderNodeSeparateColor"); nt.links.new(vc.outputs[0], sep.inputs[0])
        noi = nt.nodes.new("ShaderNodeTexNoise"); noi.inputs["Scale"].default_value = 28; noi.inputs["Detail"].default_value = 8
        geo = nt.nodes.new("ShaderNodeNewGeometry"); nt.links.new(geo.outputs["Position"], noi.inputs["Vector"])
        mul = nt.nodes.new("ShaderNodeMath"); mul.operation = 'MULTIPLY_ADD'; mul.inputs[1].default_value = .55; mul.inputs[2].default_value = -.80
        pw = nt.nodes.new("ShaderNodeMath"); pw.operation = 'POWER'; pw.inputs[1].default_value = 3.0
        nt.links.new(sep.outputs[0], pw.inputs[0]); nt.links.new(pw.outputs[0], mul.inputs[0])
        add = nt.nodes.new("ShaderNodeMath"); nt.links.new(mul.outputs[0], add.inputs[0]); nt.links.new(noi.outputs[0], add.inputs[1])
        g = nt.nodes.new("ShaderNodeMath"); g.operation = 'MULTIPLY'; g.inputs[1].default_value = 25; g.use_clamp = True
        nt.links.new(add.outputs[0], g.inputs[0])
        ao = nt.nodes.new("ShaderNodeMix"); ao.data_type = 'RGBA'; ao.blend_type = 'MULTIPLY'; ao.inputs[0].default_value = .75
        ao.inputs[6].default_value = (*c, 1); nt.links.new(sep.outputs[1], ao.inputs[7])
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = 'RGBA'; nt.links.new(g.outputs[0], mx.inputs[0])
        nt.links.new(ao.outputs[2], mx.inputs[6]); mx.inputs[7].default_value = (.42, .40, .37, 1) if not metal else (*[min(1, x*1.5) for x in c], 1)
        nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    _mat_cache[slot] = m; return m

# ------------------------------------------------------------------ parts
class Part:
    """One solid. `me` is an un-bevelled mesh in part-local space, `M` its transform."""
    __slots__ = ("me", "M", "mat", "bv", "seg", "raw", "uv", "slice", "smooth", "face_mats")
    def __init__(s, me, mat, bv, seg=2, raw=False, uv=False, slice=.12, smooth=32):
        s.me, s.mat, s.bv, s.seg, s.raw, s.uv, s.slice, s.smooth = me, mat, bv, seg, raw, uv, slice, smooth
        s.M = Matrix.Identity(4); material(mat)
    def copy(s):
        p = Part(s.me, s.mat, s.bv, s.seg, s.raw, s.uv, s.slice, s.smooth); p.M = s.M.copy(); return p
    def move(s, x=0, y=0, z=0): s.M = Matrix.Translation((x, y, z)) @ s.M; return s
    def rot(s, x=0, y=0, z=0, about=(0, 0, 0)):
        a = Vector(about); q = Euler([math.radians(v) for v in (x, y, z)]).to_matrix().to_4x4()
        s.M = Matrix.Translation(a) @ q @ Matrix.Translation(-a) @ s.M; return s

def flat(*items):
    out = []
    for i in items:
        if i is None: continue
        if isinstance(i, Part): out.append(i)
        else: out.extend(flat(*i))
    return out
def move(parts, x=0, y=0, z=0):
    ps = flat(parts); [p.move(x, y, z) for p in ps]; return ps
def rot(parts, x=0, y=0, z=0, about=(0, 0, 0)):
    ps = flat(parts); [p.rot(x, y, z, about) for p in ps]; return ps
def dup(parts, x=0, y=0, z=0): return move([p.copy() for p in flat(parts)], x, y, z)
def array(parts, n, dx=0, dy=0, dz=0):
    out = []
    for i in range(n): out += dup(parts, dx*i, dy*i, dz*i)
    return out
def ring(parts, n, axis='Z', about=(0, 0, 0), start=0, span=360):
    out = []
    for i in range(n):
        a = start + span*i/(n if span == 360 else max(1, n-1))
        out += rot([p.copy() for p in flat(parts)], **{axis.lower(): a}, about=about)
    return out
def mirror(parts, axis='X', at=0.0):
    """Mirrored duplicates about plane axis = at."""
    i = 'XYZ'.index(axis); S = Matrix.Identity(4); S[i][i] = -1; T = Matrix.Identity(4); T[i][3] = 2*at
    out = []
    for p in flat(parts): q = p.copy(); q.M = T @ S @ q.M; out.append(q)
    return out

def _me(bm, name="p"):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free(); return me

def _axis(axis):
    """matrix that maps local +Z to the given axis"""
    return {'Z': Matrix.Identity(4), 'X': Matrix.Rotation(math.pi/2, 4, 'Y'), 'Y': Matrix.Rotation(-math.pi/2, 4, 'X'),
            '-Z': Matrix.Rotation(math.pi, 4, 'X'), '-X': Matrix.Rotation(-math.pi/2, 4, 'Y'), '-Y': Matrix.Rotation(math.pi/2, 4, 'X')}[axis]

def box(sx, sy, sz, at=(0, 0, 0), mat="PaintGrey", bv=.006, seg=2, rot=None, slice=.12):
    """Centred box."""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1)
    for v in bm.verts: v.co = Vector((v.co.x*sx, v.co.y*sy, v.co.z*sz))
    p = Part(_me(bm), mat, min(bv, .45*min(sx, sy, sz)), seg, slice=slice)
    if rot: p.rot(*rot)
    return p.move(*at)

def poly(pts, depth, axis='Y', at=(0, 0, 0), mat="PaintGrey", bv=.006, seg=2, holes=(), slice=.12, smooth=32):
    """Extrude a 2D outline (with optional holes). Outline coordinates by axis:
    'Y' -> (x, z) extruded along +Y; 'X' -> (y, z) along +X; 'Z' -> (x, y) along +Z. `at` = origin of the outline plane."""
    mp = {'Y': lambda a, b, d: (a, d, b), 'X': lambda a, b, d: (d, a, b), 'Z': lambda a, b, d: (a, b, d)}[axis]
    bm = bmesh.new(); edges = []
    for loop in (pts, *holes):
        vs = [bm.verts.new(mp(a, b, 0)) for a, b in loop]
        edges += [bm.edges.new((vs[i], vs[(i+1) % len(vs)])) for i in range(len(vs))]
    if holes:
        bmesh.ops.triangle_fill(bm, use_beauty=True, use_dissolve=False, edges=edges)
        ins = [f for f in bm.faces if any(_inside(_unmap(f.calc_center_median(), axis), h) for h in holes)]
        if ins: bmesh.ops.delete(bm, geom=ins, context='FACES_ONLY')
        bmesh.ops.dissolve_limit(bm, angle_limit=.01, verts=bm.verts, edges=bm.edges)
    else: bm.faces.new([v for v in bm.verts])
    r = bmesh.ops.extrude_face_region(bm, geom=list(bm.faces))
    d = Vector(mp(0, 0, depth))
    for v in (g for g in r["geom"] if isinstance(g, bmesh.types.BMVert)): v.co += d
    return Part(_me(bm), mat, bv, seg, slice=slice, smooth=smooth).move(*at)
def _unmap(c, axis): return {'Y': (c.x, c.z), 'X': (c.y, c.z), 'Z': (c.x, c.y)}[axis]
def _inside(p, loop):
    x, y = p; ins = False
    for i in range(len(loop)):
        (x1, y1), (x2, y2) = loop[i], loop[i-1]
        if (y1 > y) != (y2 > y) and x < (x2-x1)*(y-y1)/(y2-y1)+x1: ins = not ins
    return ins

# 2D outline helpers
def rect(w, h, c=(0, 0), ch=0.0, ch4=None):
    """Rectangle outline centred at c; ch = corner chamfer (scalar) or ch4 = (bl, br, tr, tl)."""
    a, b, d, e = ch4 if ch4 else (ch,)*4; x0, x1, y0, y1 = c[0]-w/2, c[0]+w/2, c[1]-h/2, c[1]+h/2; o = []
    o += [(x0, y0+a), (x0+a, y0)] if a else [(x0, y0)]
    o += [(x1-b, y0), (x1, y0+b)] if b else [(x1, y0)]
    o += [(x1, y1-d), (x1-d, y1)] if d else [(x1, y1)]
    o += [(x0+e, y1), (x0, y1-e)] if e else [(x0, y1)]
    return o
def slot(w, h, c=(0, 0), n=5):
    """Stadium outline: w long, h wide."""
    r = h/2; L = w/2-r; o = []
    for i in range(n+1): a = -math.pi/2+math.pi*i/n; o.append((c[0]+L+r*math.cos(a), c[1]+r*math.sin(a)))
    for i in range(n+1): a = math.pi/2+math.pi*i/n; o.append((c[0]-L+r*math.cos(a), c[1]+r*math.sin(a)))
    return o
def circle(r, c=(0, 0), n=24, a0=0): return [(c[0]+r*math.cos(a0+2*math.pi*i/n), c[1]+r*math.sin(a0+2*math.pi*i/n)) for i in range(n)]

def plate(w, h, t=.012, at=(0, 0, 0), mat="PaintGrey", bv=.003, ch=0.0, ch4=None, holes=(), bolts=0, bolt_r=.009, inset=.035):
    """Wall plate facing -Y (its back sits at y = at.y). Optional corner/edge bolts: number per long side."""
    ps = [poly(rect(w, h, ch=ch, ch4=ch4), t, 'Y', (0, -t, 0), mat, bv, holes=holes)]
    if bolts:
        xs = np.linspace(-w/2+inset, w/2-inset, bolts) if w >= h else (-w/2+inset, w/2-inset)
        zs = np.linspace(-h/2+inset, h/2-inset, bolts) if h > w else (-h/2+inset, h/2-inset)
        c = (ch or max(ch4 or (0,)))
        for x in xs:
            for z in zs:
                if abs(x)+abs(z) > w/2+h/2-c-inset*.6: x2 = x-math.copysign(c*.5, x); z2 = z-math.copysign(c*.5, z)
                else: x2, z2 = x, z
                ps.append(bolt((x2, -t, z2), '-Y', bolt_r))
    return move(ps, *at)

def cyl(r, h, at=(0, 0, 0), axis='Z', mat="PaintGrey", bv=.004, n=32, r2=None, seg=2, slice=.2):
    """Cylinder/cone starting at `at`, extending h along axis."""
    return lathe([(0, 0), (r, 0), (r if r2 is None else r2, h), (0, h)], at, axis, mat, bv, n, seg, slice)

def lathe(profile, at=(0, 0, 0), axis='Z', mat="PaintGrey", bv=.004, n=48, seg=2, slice=.2, smooth=None):
    """Revolve (radius, height) pairs. Closed solid when the ends touch the axis or the profile is closed (first == last)."""
    bm = bmesh.new(); rings = []; closed = profile[0] == profile[-1]
    pr = profile[:-1] if closed else profile
    for r, z in pr:
        if r < 1e-6: rings.append([bm.verts.new((0, 0, z))])
        else: rings.append([bm.verts.new((r*math.cos(2*math.pi*i/n), r*math.sin(2*math.pi*i/n), z)) for i in range(n)])
    for a, b in list(zip(rings, rings[1:])) + ([(rings[-1], rings[0])] if closed else []):
        for i in range(n):
            j = (i+1) % n
            q = [a[0]] if len(a) == 1 else [a[i], a[j]]; q += [b[0]] if len(b) == 1 else [b[j], b[i]]
            if len(q) >= 3: bm.faces.new(q)
    p = Part(_me(bm), mat, bv, seg, slice=slice, smooth=max(32, 360/n+6)); p.M = _axis(axis); return p.move(*at)

def tube(ro, ri, h, at=(0, 0, 0), axis='Z', mat="PaintGrey", bv=.003, n=40):
    return lathe([(ri, 0), (ro, 0), (ro, h), (ri, h), (ri, 0)], at, axis, mat, bv, n)

def fillet(pts, r, n=8):
    """Round the corners of a 3D polyline."""
    P = [Vector(p) for p in pts]; out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a-b), (c-b); lu, lv = u.length, v.length; u.normalize(); v.normalize(); ang = u.angle(v, math.pi)
        if ang > math.pi-.01: out.append(b); continue
        d = min(r/math.tan(ang/2), lu*.49, lv*.49); rr = d*math.tan(ang/2)
        ctr = b+(u+v).normalized()*(rr/math.sin(ang/2)); s, e = b+u*d-ctr, b+v*d-ctr
        for i in range(n+1): out.append(ctr+s.slerp(e, i/n) if s.angle(e, 0) > 1e-4 else b)
    out.append(P[-1]); return out

def sweep(pts, r, mat="SteelRaw", n=16, radii=None, caps=True):
    """Round tube through a polyline (already filleted). radii: optional per-point radius list."""
    P = [Vector(p) for p in pts]; bm = bmesh.new(); uvl = bm.loops.layers.uv.new("UVMap")
    T = [((P[min(i+1, len(P)-1)]-P[max(i-1, 0)]).normalized()) for i in range(len(P))]
    up = Vector((0, 0, 1)) if abs(T[0].z) < .9 else Vector((1, 0, 0)); nrm = T[0].cross(up).normalized(); rings = []; L = [0]
    for i, p in enumerate(P):
        if i: q = T[i-1].rotation_difference(T[i]); nrm = (q @ nrm).normalized(); L.append(L[-1]+(p-P[i-1]).length)
        bi = T[i].cross(nrm); rr = radii[i] if radii else r
        rings.append([bm.verts.new(p+(nrm*math.cos(2*math.pi*k/n)+bi*math.sin(2*math.pi*k/n))*rr) for k in range(n)])
    cir = 2*math.pi*r
    for i in range(len(P)-1):
        for k in range(n):
            j = (k+1) % n; f = bm.faces.new((rings[i][k], rings[i][j], rings[i+1][j], rings[i+1][k]))
            for l, (a, b) in zip(f.loops, ((k, i), (k+1, i), (k+1, i+1), (k, i+1))): l[uvl].uv = (L[b], a/n*cir)
    if caps: bm.faces.new(rings[0][::-1]); bm.faces.new(rings[-1])
    return Part(_me(bm), mat, 0, raw=True, uv=True, smooth=60)

def flange(r, at=(0, 0, 0), axis='X', mat="SteelRaw", t=.022, n_bolts=8, pair=True, bolt_mat="SteelDark"):
    """Bolted flange pair centred at `at` on a pipe of radius r."""
    R0 = r*1.0+max(.035, r*.55); br = max(.006, r*.07); ps = []
    ts = (-t-.0015, .0015) if pair else (0,)
    for z in ts: ps.append(tube(R0, r*.96, t, (0, 0, z), 'Z', mat, .003, max(24, n_bolts*4)))
    if pair: ps.append(tube(R0*.86, r*.96, .003, (0, 0, -.0015), 'Z', "Rubber", 0, 32))
    pc = (r+R0)/2+.003
    for i in range(n_bolts):
        a = 2*math.pi*(i+.5)/n_bolts; x, y = pc*math.cos(a), pc*math.sin(a)
        ps.append(bolt((x, y, t+.0015 if pair else t), 'Z', br, bolt_mat))
        if pair: ps.append(bolt((x, y, -t-.0015), '-Z', br, bolt_mat))
    A = _axis(axis)
    for p in flat(ps): p.M = A @ p.M
    return move(ps, *at)

def pipe(pts, r, mat="SteelGalv", bend=1.5, flanges=(), n=None, clamps=0, clamp_mat="SteelDark", weld=True):
    """Pipe run: filleted sweep + weld beads at bends + optional flanges at fractions of straight runs.
    flanges: iterable of (segment index, fraction 0..1). clamps: spacing in metres of pipe clamps (0 = none)."""
    n = n or (32 if r > .12 else 20 if r > .04 else 12)
    ps = [sweep(fillet(pts, r*bend+r, 8 if r > .03 else 5), r, mat, n)]; V = [Vector(p) for p in pts]
    def place(q, c, d):
        m = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
        for p in flat(q): p.M = Matrix.Translation(c) @ m @ p.M
        return flat(q)
    if weld and r > .035:
        for i in range(1, len(V)-1):
            u, v = (V[i-1]-V[i]), (V[i+1]-V[i]); ang = u.angle(v);
            if ang > math.pi-.05: continue
            d = (r*bend+r)/math.tan(ang/2)
            for w in (u, v):
                if w.length > d*1.05: ps += place(lathe([(r*.98, -.006), (r+.0035, -.002), (r+.0035, .002), (r*.98, .006), (r*.98, -.006)], mat=mat, bv=0, n=n), V[i]+w.normalized()*d, w.normalized())
    for i, f in flanges:
        a, b = V[i], V[i+1]; ps += place(flange(r, axis='Z', mat=mat, n_bolts=12 if r > .15 else 8), a.lerp(b, f), (b-a).normalized())
    if clamps:
        for a, b in zip(V, V[1:]):
            L = (b-a).length; k = int(L/clamps)
            for j in range(k): ps += place(tube(r+.006, r*.98, .035, (0, 0, -.0175), 'Z', clamp_mat, .002, n), a.lerp(b, (j+.5)/k), (b-a).normalized())
    return ps

def hose(pts, r, mat="Rubber", pitch=None, depth=.12, bend=None, n=14, smooth_pts=True):
    """Corrugated flexible conduit through control points (Catmull-Rom)."""
    P = curve(pts, 24) if smooth_pts else [Vector(p) for p in pts]
    pitch = pitch or r*.45; L = [0]
    for a, b in zip(P, P[1:]): L.append(L[-1]+(b-a).length)
    m = int(L[-1]/pitch*4); s = np.linspace(0, L[-1], m); arr = np.array([p[:] for p in P])
    Q = np.stack([np.interp(s, L, arr[:, k]) for k in range(3)], 1)
    wave = (1, 1, 1-depth, 1-depth)
    return sweep([Vector(q) for q in Q], r, mat, n, radii=[r*wave[i % 4] for i in range(m)])

def curve(pts, n=12):
    """Catmull-Rom resample."""
    P = [Vector(p) for p in pts]; P = [P[0]*2-P[1]]+P+[P[-1]*2-P[-2]]; o = []
    for i in range(1, len(P)-2):
        a, b, c, d = P[i-1:i+3]
        for k in range(n):
            t = k/n; o.append(.5*((2*b)+(c-a)*t+(2*a-5*b+4*c-d)*t*t+(3*b-a-3*c+d)*t**3))
    o.append(P[-2]); return o

def cable(a, b, sag=.2, r=.012, mat="Rubber", n=20, jitter=0.0, sides=8):
    """Hanging cable between two points."""
    a, b = Vector(a), Vector(b); o = []; j = Vector((R(-1, 1), R(-1, 1), 0))*jitter
    for i in range(n+1):
        t = i/n; k = 4*t*(1-t); o.append(a.lerp(b, t)+Vector((0, 0, -sag*k))+j*k)
    return sweep(o, r, mat, sides)
def bundle(a, b, count=6, sag=.25, r=(.008, .02), spread=.06, mat="Rubber"):
    out = []
    for _ in range(count):
        d = Vector((R(-1, 1), R(-1, 1), R(-1, 1)))*spread
        out.append(cable(Vector(a)+d, Vector(b)+d.yzx, sag*R(.6, 1.35), R(*r), mat, jitter=spread*2))
    return out

_bolt_cache = {}
def bolt(at, axis='-Y', r=.009, mat="SteelDark", washer=True):
    """Hex bolt with chamfered head and washer; head points along axis."""
    if 'b' not in _bolt_cache or _bolt_cache['b'].name not in bpy.data.meshes:
        bm = bmesh.new()
        def ringv(rad, z, n, off=0): return [bm.verts.new((rad*math.cos(2*math.pi*i/n+off), rad*math.sin(2*math.pi*i/n+off), z)) for i in range(n)]
        def bridge(a, b):
            for i in range(len(a)): bm.faces.new((a[i], a[(i+1) % len(a)], b[(i+1) % len(b)], b[i]))
        w = [ringv(1.45, 0, 12), ringv(1.45, .16, 12), ringv(1.32, .22, 12)]; bridge(w[0], w[1]); bridge(w[1], w[2]); bm.faces.new(w[2])
        h = [ringv(1.0, .2, 6), ringv(1.0, .75, 6), ringv(.86, .9, 6)]; bridge(h[0], h[1]); bridge(h[1], h[2]); bm.faces.new(h[2])
        _bolt_cache['b'] = _me(bm, "bolt")
    p = Part(_bolt_cache['b'], mat, 0, raw=True, smooth=28); p.M = _axis(axis) @ Matrix.Rotation(R(0, 1), 4, 'Z') @ Matrix.Scale(r, 4); return p.move(*at)
def bolts(pts, axis='-Y', r=.009, mat="SteelDark"): return [bolt(p, axis, r, mat) for p in pts]
def bolt_line(a, b, n, axis='-Y', r=.009, mat="SteelDark"):
    a, b = Vector(a), Vector(b); return [bolt(a.lerp(b, i/max(1, n-1)), axis, r, mat) for i in range(n)]

def cut(part, *cutters):
    """Boolean difference; cutters are Parts (consumed). Returns the part."""
    def ob(me, M):
        o = bpy.data.objects.new("t", me); bpy.context.scene.collection.objects.link(o); o.matrix_world = M; return o
    part.me = part.me.copy(); a = ob(part.me, part.M); tmp = [a]
    for c in flat(cutters):
        b = ob(c.me, c.M); tmp.append(b); m = a.modifiers.new("b", 'BOOLEAN'); m.object = b; m.operation = 'DIFFERENCE'; m.solver = 'EXACT'
    bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(a.evaluated_get(bpy.context.evaluated_depsgraph_get()))
    for o in tmp: bpy.data.objects.remove(o)
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
    bmesh.ops.dissolve_limit(bm, angle_limit=.005, verts=bm.verts, edges=bm.edges); bm.to_mesh(me); bm.free()
    if len(me.polygons) == 0: raise RuntimeError("boolean removed everything")
    part.me = me; return part

# ------------------------------------------------------------------ composite building blocks
def beam(length, h=.2, w=.1, tw=.008, tf=.012, axis='X', at=(0, 0, 0), mat="PaintDark", kind='I'):
    """Rolled steel section, centred on `at`, running along axis. kind: I, C (channel, open to +side), L, BOX."""
    H, W = h/2, w/2
    if kind == 'I': o = [(-W, -H), (W, -H), (W, -H+tf), (tw/2, -H+tf), (tw/2, H-tf), (W, H-tf), (W, H), (-W, H), (-W, H-tf), (-tw/2, H-tf), (-tw/2, -H+tf), (-W, -H+tf)]
    elif kind == 'C': o = [(-W, -H), (W, -H), (W, -H+tf), (-W+tw, -H+tf), (-W+tw, H-tf), (W, H-tf), (W, H), (-W, H)]
    elif kind == 'L': o = [(-W, -H), (W, -H), (W, -H+tf), (-W+tw, -H+tf), (-W+tw, H), (-W, H)]
    else: o = rect(w, h)
    if axis == 'Z': p = poly(o, length, 'Z', (0, 0, -length/2), mat, min(.003, tw*.35))
    else: p = poly(o, length, axis, (0, 0, 0), mat, min(.003, tw*.35)); p.move(**{axis.lower(): -length/2})
    return p.move(*at)

def louver(w, h, n, at=(0, 0, 0), mat="PaintDark", depth=.03, frame=True, ang=35):
    """Louvred vent facing -Y with a dark box behind, back at at.y."""
    ps = [box(w, .004, h, (0, -.002, 0), "PlasticBlack", 0)]; p = h/n
    for i in range(n): ps.append(box(w-.01, .003, p*1.05, (0, -depth*.5, -h/2+p*(i+.5)), mat, .001, 1, rot=(-ang, 0, 0)))
    if frame:
        f = .018; ps.append(poly(rect(w+2*f, h+2*f, ch=.008), depth, 'Y', (0, -depth, 0), mat, .003, holes=[rect(w, h)]))
    return move(ps, *at)

def grating(w, l, at=(0, 0, 0), mat="SteelGalv", pitch=.034, bar=(.004, .030), cross=.10, frame=True):
    """Open bar grating in XY, top surface at at.z; bearing bars run along Y."""
    t, d = bar; ps = []; n = max(2, int(round(w/pitch)))
    for i in range(n+1): ps.append(box(t, l, d, (-w/2+w*i/n, 0, -d/2), mat, .0006, 1, slice=9))
    m = max(1, int(round(l/cross)))
    for j in range(m+1): ps.append(box(w, .006, .006, (0, -l/2+l*j/m, -.0075), mat, .001, 1, slice=9))      # rods sit 4.5 mm below the bars, so the two never share a plane
    if frame:
        for s in (-1, 1): ps += [box(.006, l+.01, d+.004, (s*w/2, 0, -d/2), mat, .001, 1), box(w+.01, .006, d+.004, (0, s*l/2, -d/2), mat, .001, 1)]
    return move(ps, *at)

def handwheel(r=.12, at=(0, 0, 0), axis='-Y', mat="PaintRed", spokes=5):
    rim = [Vector((r*math.cos(a), r*math.sin(a), 0)) for a in np.linspace(0, 2*math.pi, 41)]
    ps = [sweep(rim, r*.085, mat, 10, caps=False), cyl(r*.2, r*.28, (0, 0, -r*.18), 'Z', mat, .003, 20), bolt((0, 0, r*.1), 'Z', r*.09)]
    for i in range(spokes):
        a = 2*math.pi*i/spokes; ps.append(sweep([(r*.15*math.cos(a), r*.15*math.sin(a), -.1*r), (r*.6*math.cos(a), r*.6*math.sin(a), -.07*r), (r*math.cos(a), r*math.sin(a), 0)], r*.055, mat, 8))
    ps.append(cyl(r*.09, r*.9, (0, 0, -r*1.0), 'Z', "SteelRaw", .001, 14)); A = _axis(axis)
    for p in flat(ps): p.M = A @ p.M
    return move(ps, *at)

def weld(a, b, r=.004, mat="SteelDark"):
    a, b = Vector(a), Vector(b); n = max(3, int((b-a).length/(r*2.2)))
    return sweep([a.lerp(b, i/n) for i in range(n+1)], r, mat, 6, radii=[r*(1 if i % 2 else .72) for i in range(n+1)])

def _quad(w, h, uv, mat, at, off=.0):
    bm = bmesh.new(); l = bm.loops.layers.uv.new("UVMap"); u0, v0, u1, v1 = uv
    f = bm.faces.new([bm.verts.new(c) for c in ((-w/2, -off, -h/2), (w/2, -off, -h/2), (w/2, -off, h/2), (-w/2, -off, h/2))])
    for lp, c in zip(f.loops, ((u0, v0), (u1, v0), (u1, v1), (u0, v1))): lp[l].uv = c
    me = bpy.data.meshes.new("q"); bm.to_mesh(me); bm.free(); p = Part(me, mat, 0, raw=True, uv="keep"); return p.move(*at)
SCREENS = ["mimic", "trend", "pumps", "alarms", "power", "doors", "spectrum", "samples", "camera", "terminal", "nosignal", "levels", "air", "keypad", "clock", "dead"]
def screen(w, h, at=(0, 0, 0), ui="trend"):
    """Emissive display quad facing -Y, showing one 1:1 cell of the UI atlas (author for roughly 4:3..16:9)."""
    i = SCREENS.index(ui); c, r = i % 4, i//4; e = .004
    return _quad(w, h, (c/4+e, 1-(r+1)/4+e, (c+1)/4-e, 1-r/4-e), "Screen", at)
_signs = None
def sign(name, w, at=(0, 0, 0), backing=True):
    """Printed sign facing -Y, width w metres; height follows the artwork. Names: Art/lib/signs.json."""
    global _signs
    if _signs is None: _signs = {k["id"]: k for k in json.load(open(os.path.join(ROOT, "Art", "lib", "signs.json"), encoding="utf-8"))["signs"]}
    k = _signs[name]; x, y, sw, sh = k["rect"]; S = 4096; h = w*sh/sw
    ps = [_quad(w, h, (x/S, 1-(y+sh)/S, (x+sw)/S, 1-y/S), "Sign", (0, 0, 0), .0035)]
    if backing: ps.append(box(w+.006, .003, h+.006, (0, -.0015, 0), "SteelRaw", .001, 1))
    return move(ps, *at)

# ------------------------------------------------------------------ assembly
def _finish_part(p, slot_i, pid):
    """bevel -> slice -> uv + colours (part local) -> transform. Returns a mesh ready to merge."""
    if p.raw: me = p.me.copy()
    else:
        ob = bpy.data.objects.new("t", p.me); bpy.context.scene.collection.objects.link(ob)
        if p.bv > 0:
            m = ob.modifiers.new("bv", 'BEVEL'); m.width = p.bv; m.segments = p.seg; m.limit_method = 'ANGLE'
            m.angle_limit = math.radians(p.smooth); m.use_clamp_overlap = True; m.miter_outer = 'MITER_ARC'
        bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(ob)
    # sharp convex edges of the un-bevelled part drive the wear mask
    bm = bmesh.new(); bm.from_mesh(p.me); th = math.radians(p.smooth); S = []
    for e in bm.edges:
        if len(e.link_faces) == 2:
            a = e.calc_face_angle_signed(0)
            if a > th: S.append((e.verts[0].co[:], e.verts[1].co[:]))
    bm.free()
    bm = bmesh.new(); bm.from_mesh(me)
    if not p.raw and p.slice < 5:
        for ax in range(3):
            c = [v.co[ax] for v in bm.verts]; lo, hi = min(c), max(c); L = hi-lo
            if L < .045: continue
            e = min(.035, L*.3); n = int((L-2*e)/p.slice); no = Vector((ax == 0, ax == 1, ax == 2))
            for q in [lo+e, hi-e]+[lo+e+(L-2*e)*i/(n+1) for i in range(1, n+1)]:   # rows close to the rims keep the wear mask tight
                bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], dist=1e-5, plane_co=no*q, plane_no=no)
    uvl = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap"); off = Vector((R(0, 5), R(0, 5)))
    if not p.uv:
        for f in bm.faces:
            n = f.normal; ax = max(range(3), key=lambda k: abs(n[k])); a, b = ((1, 2), (0, 2), (0, 1))[ax]
            for l in f.loops: l[uvl].uv = (l.vert.co[a]+off.x, l.vert.co[b]+off.y)
    elif p.uv != "keep":
        for f in bm.faces:
            for l in f.loops: l[uvl].uv += off
    for f in bm.faces: f.material_index = slot_i; f.smooth = True
    bm.to_mesh(me); bm.free()
    V = np.empty(len(me.vertices)*3, np.float32); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3); w = np.zeros(len(V), np.float32)
    if S:
        A = np.array([s[0] for s in S], np.float32); B = np.array([s[1] for s in S], np.float32); D = B-A; LL = np.maximum((D*D).sum(1), 1e-12)
        fall = max(.02, p.bv*3)
        for i in range(0, len(V), 4096):
            q = V[i:i+4096, None, :]; t = np.clip(((q-A)*D).sum(2)/LL, 0, 1); d = np.sqrt((((q-A)-t[..., None]*D)**2).sum(2)).min(1); w[i:i+4096] = np.clip(1-np.maximum(d-p.bv*1.5, 0)/fall, 0, 1)
    elif p.raw: w[:] = .35
    me.attributes.new("wear", 'FLOAT', 'POINT').data.foreach_set("value", w)
    me.attributes.new("pid", 'FLOAT', 'POINT').data.foreach_set("value", np.full(len(V), pid, np.float32))
    me.transform(p.M)
    if p.M.determinant() < 0: me.flip_normals()
    return me

def part_ids(m, i): m.attributes.new("part", 'INT', 'POINT').data.foreach_set("value", np.full(len(m.vertices), i, np.int32)); return m
def declash(me, mats):
    """No two parts may share a plane (z-fighting): pushes layers apart, drops faces that are fully covered. mats: material per part."""
    import coplanar
    me.calc_loop_triangles(); n = len(me.vertices); m = len(me.loop_triangles); V = np.empty(n*3, np.float32); me.vertices.foreach_get("co", V); F = np.empty(m*3, np.int32); me.loop_triangles.foreach_get("vertices", F); F = F.reshape(-1, 3); q = np.empty(m, np.int32); me.loop_triangles.foreach_get("polygon_index", q)
    pt = np.empty(n, np.int32); me.attributes["part"].data.foreach_get("value", pt); pt = pt[F[:, 0]]; soft = np.array([k == "Growth" for k in mats]); use = ~soft[pt]; me.attributes.remove(me.attributes["part"])
    if not use.any(): return dict(moved=0, hidden=0, left=0)
    W, keep, st = coplanar.declash(V.reshape(-1, 3), F[use], coplanar.loose(F[use], n), np.array([k not in ("Glass", "Growth") for k in mats])[pt[use]]); me.vertices.foreach_set("co", W.astype(np.float32).ravel()); gone = np.ones(len(me.polygons), bool); gone[q[~use]] = False; gone[q[use][keep]] = False
    if gone.any():
        bm = bmesh.new(); bm.from_mesh(me); bm.faces.ensure_lookup_table(); bmesh.ops.delete(bm, geom=[bm.faces[i] for i in np.nonzero(gone)[0]], context='FACES'); bm.to_mesh(me); bm.free()
    me.update(); return st

def build(name, parts, ao=True, ao_dist=.22, wn=True, clean=False):
    """Merge parts into one object with normals, UVs and mask colours."""
    ps = flat(parts); slots = []
    for p in ps:
        if p.mat not in slots: slots.append(p.mat)
    bm = bmesh.new();
    for i, p in enumerate(ps):
        m = part_ids(_finish_part(p, slots.index(p.mat), R(0, 1)), i); bm.from_mesh(m); bpy.data.meshes.remove(m)
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    if clean: t = time.time(); st = declash(me, [p.mat for p in ps]); print(f"  layers {name}: {st['moved']} faces pushed apart, {st['hidden']} hidden faces dropped, {st['left']} samples left, {time.time()-t:.0f}s")
    else: me.attributes.remove(me.attributes["part"])
    for s in slots: me.materials.append(material(s))
    me.set_sharp_from_angle(angle=math.radians(50)); ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob)
    if wn:
        m = ob.modifiers.new("wn", 'WEIGHTED_NORMAL'); m.keep_sharp = True; m.weight = 80; m.mode = 'FACE_AREA'
        bpy.context.view_layer.update(); me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()), preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get())
        ob.modifiers.clear(); ob.data = me2; me2.name = name; bpy.data.meshes.remove(me); me = me2
    N = len(me.vertices); w = np.empty(N, np.float32); pid = np.empty(N, np.float32)
    me.attributes["wear"].data.foreach_get("value", w); me.attributes["pid"].data.foreach_get("value", pid); g = np.ones(N, np.float32)
    if ao: g = _bake_ao(ob, ao_dist)
    col = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT'); a = np.ones((N, 4), np.float32); a[:, 0], a[:, 1], a[:, 2] = w, g, pid
    col.data.foreach_set("color", a.ravel()); me.color_attributes.active_color = col
    for k in ("wear", "pid"): me.attributes.remove(me.attributes[k])
    return ob

def _cycles():
    sc = bpy.context.scene; sc.render.engine = 'CYCLES'; pr = bpy.context.preferences.addons['cycles'].preferences
    for t in ('OPTIX', 'CUDA'):
        try: pr.compute_device_type = t; pr.get_devices(); break
        except Exception: pass
    for d in pr.devices: d.use = d.type in ('OPTIX', 'CUDA')
    sc.cycles.device = 'GPU'; return sc

def _bake_ao(ob, dist):
    sc = _cycles(); sc.cycles.samples = 48; me = ob.data
    if not sc.world: sc.world = bpy.data.worlds.new("w")
    sc.world.light_settings.distance = dist
    c = me.color_attributes.new("ao", 'FLOAT_COLOR', 'POINT'); me.color_attributes.active_color = c; me.color_attributes.render_color_index = me.color_attributes.find("ao")
    for o in bpy.context.view_layer.objects: o.select_set(False)
    hid = [o for o in sc.objects if o is not ob and not o.hide_render]
    for o in hid: o.hide_render = True
    ob.select_set(True); bpy.context.view_layer.objects.active = ob
    bpy.ops.object.bake(type='AO', target='VERTEX_COLORS');
    for o in hid: o.hide_render = False
    a = np.empty(len(me.vertices)*4, np.float32); me.color_attributes["ao"].data.foreach_get("color", a); me.color_attributes.remove(me.color_attributes["ao"])
    return a.reshape(-1, 4)[:, 0]

def collision(name, boxes):
    """Convex collision: list of (centre, size[, rot_deg]) boxes -> UCX_ objects."""
    out = []
    for i, b in enumerate(boxes):
        bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1); M = Matrix.Translation(b[0])
        if len(b) > 2: M = M @ Euler([math.radians(v) for v in b[2]]).to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=M @ Matrix.Diagonal((*b[1], 1)), verts=bm.verts); me = _me(bm, f"UCX_{name}_{i:02d}")
        o = bpy.data.objects.new(me.name, me); bpy.context.scene.collection.objects.link(o); o.hide_render = True; out.append(o)
    return out

REG = {}
def export(name, parts, col=None, ao=True, nanite=True, meta=None, ao_dist=.22, keep=True):
    """Build + write Art/out/<name>.fbx and <name>.json. col: list of collision boxes, 'box' (bounds), or None (no collision)."""
    t = time.time(); ps = flat(parts); gl = [p for p in ps if p.mat == "Glass"]
    if nanite and gl:                                                            # Nanite cannot draw translucent slots: glass goes into a mesh of its own (<name>_Glazing, placed by level.py)
        if len(gl) == len(ps): nanite = False
        else: ps = [p for p in ps if p.mat != "Glass"]; export(name+"_Glazing", gl, None, False, False, dict(glazing_of=name), keep=False)
    ob = build(name, ps, ao, ao_dist, clean=True); me = ob.data
    co = np.empty(len(me.vertices)*3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); lo, hi = co.min(0), co.max(0)
    if col == 'box': col = [(((lo+hi)/2).tolist(), (hi-lo).tolist())]
    cols = collision(name, col or []); os.makedirs(OUT, exist_ok=True)
    for o in bpy.context.view_layer.objects: o.select_set(False)
    for o in (ob, *cols): o.select_set(True)
    bpy.context.view_layer.objects.active = ob
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name+".fbx"), use_selection=True, object_types={'MESH'}, mesh_smooth_type='FACE', use_mesh_modifiers=False,
                             colors_type='LINEAR', use_tspace=False, bake_anim=False, add_leaf_bones=False, axis_forward='-Z', axis_up='Y', apply_scale_options='FBX_SCALE_NONE')
    me.calc_loop_triangles(); nt = len(me.loop_triangles)
    info = dict(name=name, tris=nt, verts=len(me.vertices), min=lo.round(4).tolist(), max=hi.round(4).tolist(), slots=[m.name for m in me.materials], nanite=nanite, collision=len(cols), **(meta or {}))
    json.dump(info, open(os.path.join(OUT, name+".json"), "w"), indent=1)
    for o in cols: bpy.data.objects.remove(o)
    REG[name] = ob
    print(f"{name}: {nt} tris, {len(info['slots'])} slots, size {(hi-lo).round(2).tolist()}, {time.time()-t:.1f}s")
    if not keep: bpy.data.objects.remove(ob)
    return ob

def shot(name, cam, target, objs=None, fov=60, res=(1280, 720), samples=48, key=1.0, floor=True, lights=None, ambient=.05):
    """Preview render to Art/preview/<name>.png. objs: objects to show (default all)."""
    sc = _cycles(); sc.cycles.samples = samples; sc.cycles.use_denoising = True; sc.render.resolution_x, sc.render.resolution_y = res
    sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
    tmp = []
    if objs is not None:
        for o in sc.objects: o.hide_render = o not in objs
    vis = [o for o in sc.objects if o.type == 'MESH' and not o.hide_render]
    P = np.array([(o.matrix_world @ Vector(c))[:] for o in vis for c in o.bound_box]); lo, hi = P.min(0), P.max(0); c = (lo+hi)/2; s = max(hi-lo)
    def add(d): o = bpy.data.objects.new("tmp", d); sc.collection.objects.link(o); tmp.append(o); return o
    cd = bpy.data.cameras.new("c"); cd.angle = math.radians(fov); cd.clip_start = .02; co = add(cd); co.location = cam
    co.rotation_euler = (Vector(target)-Vector(cam)).to_track_quat('-Z', 'Y').to_euler(); sc.camera = co
    if not sc.world: sc.world = bpy.data.worlds.new("w")
    sc.world.use_nodes = True; bg = next((n for n in sc.world.node_tree.nodes if n.type == 'BACKGROUND'), None)
    if bg: bg.inputs[0].default_value = (.5, .6, .7, 1); bg.inputs[1].default_value = ambient
    if lights is None:
        f = (Vector(cam)-Vector(c)).normalized(); side = f.cross(Vector((0, 0, 1))).normalized()
        lights = [(Vector(c)+f*s*.9+side*s*.9+Vector((0, 0, s*.9)), 90*s*s*key, (1, .93, .84), s*.35), (Vector(c)-side*s*1.2+f*s*.2+Vector((0, 0, s*.3)), 40*s*s*key, (.6, .78, 1), s*.6),
                  (Vector(c)-f*s*.9+Vector((0, 0, s*1.1)), 60*s*s*key, (1, 1, 1), s*.4)]
    for loc, e, color, size in lights:
        l = bpy.data.lights.new("l", 'AREA'); l.energy = e; l.color = color; l.size = size; o = add(l); o.location = loc
        o.rotation_euler = (Vector(c)-Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    if floor:
        bpy.ops.mesh.primitive_plane_add(size=s*20, location=(c[0], c[1], lo[2]-.002)); p = bpy.context.object; m = bpy.data.materials.get("_fl") or bpy.data.materials.new("_fl"); m.use_nodes = True
        b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'); b.inputs["Base Color"].default_value = (.08, .08, .08, 1); b.inputs["Roughness"].default_value = .5; p.data.materials.append(m); tmp.append(p)
    os.makedirs(PREVIEW, exist_ok=True); sc.render.filepath = os.path.join(PREVIEW, name+".png"); t = time.time(); bpy.ops.render.render(write_still=True)
    for o in tmp: bpy.data.objects.remove(o)
    for o in sc.objects: o.hide_render = False
    print(f"preview {name}.png {time.time()-t:.1f}s")
