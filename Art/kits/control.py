"""Control room kit (zone E, 8.5 x 10 m, height 3.5). Late-1980s plant control room: mosaic board, hard-wired instruments,
putty-grey steel furniture on a raised floor. Everything faces Blender -Y.
Run: python Tools/bl.py Art/kits/control.py [asset names | asm] [noshot]"""
import sys
from hs import *
import hs
reset(23)

# ====================================================================== kit-local overrides of toolkit behaviour (hs.py itself is untouched)
def fillet(pts, r, n=8):
    """hs.fillet uses Vector.slerp, which returns unit vectors, so its arcs always get a 1 m radius. Same signature, real radius."""
    P = [Vector(p) for p in pts]; out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a-b), (c-b); lu, lv = u.length, v.length; u.normalize(); v.normalize(); ang = u.angle(v, math.pi)
        if ang > math.pi-.01 or ang < .01: out.append(b); continue
        d = min(r/math.tan(ang/2), lu*.49, lv*.49); rr = d*math.tan(ang/2); ctr = b+(u+v).normalized()*(rr/math.sin(ang/2))
        s, e = b+u*d-ctr, b+v*d-ctr; w = s.angle(e, 0)
        for i in range(n+1): t = i/n; out.append(ctr+(s*math.sin((1-t)*w)+e*math.sin(t*w))/math.sin(w))
    out.append(P[-1]); return out
hs.fillet = fillet

_fp0, _ao0, STAT = hs._finish_part, hs._bake_ao, {}
def _fp(p, slot_i, pid):
    """The control room is a clean zone: keep edge wear to a narrow band."""
    if not p.raw: p.slice = max(p.slice, .19)                                        # rim rows carry the wear mask, the interior only needs AO density
    me = _fp0(p, slot_i, pid); n = len(me.vertices); w = np.empty(n, np.float32); at = me.attributes["wear"].data; at.foreach_get("value", w)
    d = sorted(max(v.co[k] for v in p.me.vertices)-min(v.co[k] for v in p.me.vertices) for k in range(3)); thin = .45 if d[1] < .05 or d[2] < .12 else 1
    at.foreach_set("value", np.clip((w-.45)/.55, 0, 1)*.93*thin if not p.raw else np.minimum(w, .30))          # raw = cables, rods, knobs: no chipped edges
    k = f"{p.mat} {'raw' if p.raw else 'bev'} {tuple(round(v, 3) for v in p.me.vertices[-1].co)}"; a = STAT.setdefault(k, [0, 0]); a[0] += 1; a[1] += sum(len(f.vertices)-2 for f in me.polygons)
    return me
def _ao(ob, dist):
    """Per-vertex AO breaks into black triangles on finger-size parts; blend each small part towards its own open value."""
    g = _ao0(ob, dist); me = ob.data; n = len(g); pid = np.empty(n, np.float32); me.attributes["pid"].data.foreach_get("value", pid)
    co = np.empty(n*3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3); o = np.argsort(pid, kind="stable"); b = np.flatnonzero(np.diff(pid[o]))+1
    pi = [i for i, m in enumerate(me.materials) if m.name in ("Paper", "Sign")]; vm = np.zeros(n, bool)
    for f in me.polygons:
        if f.material_index in pi: vm[list(f.vertices)] = True
    for ix in np.split(o, b):
        d = (co[ix].max(0)-co[ix].min(0)).max()
        if d < .10 or (d < .45 and vm[ix[0]]): q = np.percentile(g[ix], 90); g[ix] = .25*g[ix]+.75*q
    ed = np.empty(len(me.edges)*2, np.int32); me.edges.foreach_get("vertices", ed); ed = ed.reshape(-1, 2)          # lone dark vertices (under a bolt) would smear over a whole panel cell
    for _ in range(2):
        c = np.bincount(ed.ravel(), minlength=n); m = (np.bincount(ed[:, 0], g[ed[:, 1]], n)+np.bincount(ed[:, 1], g[ed[:, 0]], n))/np.maximum(c, 1); g = np.where(g < m-.30, m-.08, g)
    return np.maximum(g, .06)
hs._finish_part, hs._bake_ao = _fp, _ao

# ====================================================================== small-part helpers
_pc = {}
def pre(key, make):
    """Small repeated part: bevel once, then share the mesh. Skips the modifier stack and the edge-wear mask (wear is meant
    for hand-size edges and larger; on a 10 mm knob it would cover the whole part)."""
    if key not in _pc:
        p = make(); ob = bpy.data.objects.new("t", p.me); bpy.context.scene.collection.objects.link(ob)
        if p.bv > 0:
            m = ob.modifiers.new("bv", 'BEVEL'); m.width = p.bv; m.segments = 1 if p.bv < .0025 else 2; m.limit_method = 'ANGLE'
            m.angle_limit = math.radians(p.smooth); m.use_clamp_overlap = True; m.miter_outer = 'MITER_ARC'
        bpy.context.view_layer.update(); me = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        bpy.data.objects.remove(ob); _pc[key] = (me, p.M.copy())
    return _pc[key]
def _raw(key, make, mat):
    me, M = pre(key, make); p = Part(me, mat, 0, raw=True, smooth=181); p.M = M.copy(); return p
def sbox(sx, sy, sz, at=(0, 0, 0), mat="PlasticBlack", bv=.0015, rot=None):
    k = ("b", round(sx, 5), round(sy, 5), round(sz, 5), bv)
    p = _raw(k, lambda: box(sx, sy, sz, mat=mat, bv=bv), mat)
    if rot: p.rot(*rot)
    return p.move(*at)
def slathe(prof, at=(0, 0, 0), axis='-Y', mat="PlasticBlack", bv=.0008, n=0):
    n = n or (20 if max(a for a, _ in prof) > .012 else 14)
    k = ("l", tuple((round(a, 5), round(b, 5)) for a, b in prof), axis, bv, n)
    return _raw(k, lambda: lathe(prof, axis=axis, mat=mat, bv=bv, n=n), mat).move(*at)
def scyl(r, h, at=(0, 0, 0), axis='-Y', mat="PlasticBlack", bv=.0008, n=0): return slathe([(0, 0), (r, 0), (r, h), (0, h)], at, axis, mat, bv, n)
def spoly(pts, d, axis='Y', at=(0, 0, 0), mat="PlasticBlack", bv=.0012, holes=()):
    k = ("p", tuple((round(a, 5), round(b, 5)) for a, b in pts), tuple(tuple(h) for h in holes), d, axis, bv)
    return _raw(k, lambda: poly(pts, d, axis, mat=mat, bv=bv, holes=holes), mat).move(*at)

def multi(items, mat, at=(0, 0, 0)):
    """Many tiny unbevelled blocks as one part: items = (centre, size[, rot about Y in deg])."""
    bm = bmesh.new()
    for it in items:
        M = Matrix.Translation(it[0])
        if len(it) > 2: M = Matrix.Rotation(math.radians(it[2]), 4, 'Y') @ M
        bmesh.ops.create_cube(bm, size=1, matrix=M @ Matrix.Diagonal((*it[1], 1)))
    return Part(hs._me(bm), mat, 0, raw=True, smooth=181).move(*at)

def loft(a, b, d, at=(0, 0, 0), mat="PaintGrey", bv=.004, seg=2, off=(0, 0)):
    """Solid between outline a (x, z at y = 0) and outline b (same point count, at y = d)."""
    bm = bmesh.new(); A = [bm.verts.new((x, 0, z)) for x, z in a]; B = [bm.verts.new((x+off[0], d, z+off[1])) for x, z in b]; n = len(a)
    bm.faces.new(A); bm.faces.new(B[::-1])
    for i in range(n): bm.faces.new((A[i], B[i], B[(i+1) % n], A[(i+1) % n]))
    return Part(hs._me(bm), mat, bv, seg).move(*at)

def tiles(w, h, nx, ny, gap=.0014, t=.004, at=(0, 0, 0), mat="PaintGrey", skip=None):
    """Mosaic field facing -Y as one mesh: every tile is a separate chamfered cushion, back at at.y."""
    bm = bmesh.new(); a, b = w/nx, h/ny; c = min(.0012, t*.4)
    for i in range(nx):
        for j in range(ny):
            if skip and skip(i, j): continue
            x0, x1, z0, z1 = -w/2+a*i+gap/2, -w/2+a*(i+1)-gap/2, -h/2+b*j+gap/2, -h/2+b*(j+1)-gap/2
            r = [[bm.verts.new((x, y, z)) for x, z in ((x0+e, z0+e), (x1-e, z0+e), (x1-e, z1-e), (x0+e, z1-e))] for y, e in ((0, 0), (-t+c, 0), (-t, c))]
            for p, q in ((r[0], r[1]), (r[1], r[2])):
                for k in range(4): bm.faces.new((p[k], p[(k+1) % 4], q[(k+1) % 4], q[k]))
            bm.faces.new(r[2])
    me = bpy.data.meshes.new("tiles"); bm.to_mesh(me); bm.free(); return Part(me, mat, 0, raw=True, smooth=181).move(*at)

def pad(w, d, h, r=.03, crown=.02, mat="Fabric", at=(0, 0, 0), dent=0.0, wr=.0015, cuts=16, wave=0.0):
    """Upholstered cushion centred on `at`: rounded box with crown, sitting dent and small wrinkles."""
    from mathutils import noise
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=2); bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=cuts, use_grid_fill=True)
    H = Vector((w/2, d/2, h/2)); r = min(r, .49*h, .49*w, .49*d); sd = Vector((R(0, 50), R(0, 50), 0))
    for v in bm.verts:
        u = v.co.copy(); q = Vector((math.sin(u.x*math.pi/2)*.35+u.x*.65, math.sin(u.y*math.pi/2)*.35+u.y*.65, u.z)); f = Vector((q.x*H.x, q.y*H.y, q.z*H.z))
        i = Vector([max(-H[k]+r, min(H[k]-r, f[k])) for k in range(3)]); n = (f-i); n = n.normalized()*r if n.length > 1e-6 else n
        # corners of the clamped box must project outwards
        p = i+n; c = (1-u.x**2)*(1-u.y**2)
        p.z += (crown*c**.6 if u.z > 0 else -crown*.25*c)-(dent*math.exp(-(u.x**2*2.2+(u.y+.1)**2*2.2)) if u.z > 0 else 0)
        p += (n.normalized() if n.length else Vector((0, 0, 1)))*noise.fractal(p*18+sd, 1.0, 2.0, 3)*wr
        if wave: p.z += wave*math.sin(p.x*9+1)
        v.co = p
    return Part(hs._me(bm), mat, 0, raw=True, smooth=181).move(*at)

def sheet(w, h, fn, mat="Paper", t=.0007, sign_id=None, at=(0, 0, 0), rz=0, n=12):
    """Paper sheet lying in XY; fn(u, v) -> height for u, v in -1..1. sign_id prints an atlas sheet on top."""
    def grid(z0, uv):
        bm = bmesh.new(); l = bm.loops.layers.uv.new("UVMap"); V = [[None]*(n+1) for _ in range(n+1)]; k = .5 if not uv else .47
        for i in range(n+1):
            for j in range(n+1): u, v = 2*i/n-1, 2*j/n-1; q = 1 if not uv else .94; V[i][j] = bm.verts.new((u*w*k, v*h*k, fn(u*q, v*q)+z0))
        for i in range(n):
            for j in range(n):
                f = bm.faces.new((V[i][j], V[i+1][j], V[i+1][j+1], V[i][j+1]))
                if uv:
                    for lp, (a, b) in zip(f.loops, ((i, j), (i+1, j), (i+1, j+1), (i, j+1))): lp[l].uv = (uv[0]+(uv[2]-uv[0])*a/n, uv[1]+(uv[3]-uv[1])*b/n)
        return bm
    bm = grid(0, None); e = bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=t); ps = [Part(hs._me(bm), mat, 0, raw=True, smooth=181)]
    if sign_id:
        sign(sign_id, .1); x, y, sw, sh = hs._signs[sign_id]["rect"]; S = 4096
        bm = grid(.0016, (x/S, 1-(y+sh)/S, (x+sw)/S, 1-y/S)); me = bpy.data.meshes.new("q"); bm.to_mesh(me); bm.free(); ps.append(Part(me, "Sign", 0, raw=True, uv="keep", smooth=181))
    rot(ps, z=rz); return move(ps, *at)

def orient(parts, c, d):
    """Local +Z -> direction d, origin -> c."""
    m = Matrix.Translation(Vector(c)) @ Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4()
    ps = flat(parts)
    for p in ps: p.M = m @ p.M
    return ps

LOOM = ("Rubber",)*5+("PlasticGrey", "PaintBlue", "PaintAccent", "PlasticBlack")
def loom(pts, n=9, r=.0045, spread=None, mats=LOOM, ties=.14, sides=6, res=6, twist=1.2):
    """Laced cable loom following control points: n strands that wander inside the bundle, tied at intervals."""
    P = curve(pts, res) if len(pts) > 2 else [Vector(pts[0]).lerp(Vector(pts[1]), i/10) for i in range(11)]
    spread = spread or r*1.05*math.sqrt(n); L = [0]
    for a, b in zip(P, P[1:]): L.append(L[-1]+(b-a).length)
    T = [(P[min(i+1, len(P)-1)]-P[max(i-1, 0)]).normalized() for i in range(len(P))]
    up = Vector((0, 0, 1)) if abs(T[0].z) < .9 else Vector((1, 0, 0)); nr = T[0].cross(up).normalized(); F = []
    for i in range(len(P)):
        if i: nr = (T[i-1].rotation_difference(T[i]) @ nr).normalized()
        F.append((nr.copy(), T[i].cross(nr)))
    out = []
    for k in range(n):
        a0 = k*2.399963; rho = (spread-r)*math.sqrt((k+.5)/n); w = R(-1, 1)*twist; rr = r*R(.8, 1.25)
        q = [p+(f[0]*math.cos(a0+w*l/.4)+f[1]*math.sin(a0+w*l/.4))*rho for p, f, l in zip(P, F, L)]
        out.append(sweep(q, rr, _rng_choice(mats), sides))
    if ties:
        for j in range(1, max(2, int(L[-1]/ties))):
            s = j*ties; i = min(range(len(L)), key=lambda k: abs(L[k]-s)); out += orient(tube(spread*1.12+.001, spread*.98, .005, (0, 0, -.0025), 'Z', "PlasticBlack", 0, 14), P[i], T[i])
    return out
def _rng_choice(s): return s[int(R(0, len(s)-1e-6))]

# ====================================================================== instruments (back at y = 0, facing -Y)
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
def label(w, h, at=(0, 0, 0), t="", mat="PlasticBlack", ink="Paper"):
    """Engraved legend plate with real words; "|" starts a new line."""
    L = t.split("|"); n = len(L); rh = h/(n+.35); ps = [sbox(w, .0027, h, (0, -.00135, 0), mat, .0006)]
    ps += [text(k, rh*(.80 if n == 1 else .70), (0, -.0063, h/2-rh*(j+.675)), ink, w*.90) for j, k in enumerate(L) if k]
    return move(ps, *at)
def screw(at, r=.0035, mat="SteelRaw"):
    return [scyl(r, r*.5, at, '-Y', mat, r*.15, 12), multi([((0, -r*.52, 0), (r*1.5, r*.12, r*.28))], "SteelDark", at).rot(y=R(0, 180), about=at)]
def lamp(at, r=.0075, mat="EmisGreen"):
    return move([slathe([(0, 0), (r*1.55, 0), (r*1.55, .003), (r*1.25, .006), (0, .006)], mat="SteelRaw", bv=0), slathe([(0, .004), (r, .004), (r*.98, .010), (r*.7, .0135), (0, .015)], mat=mat, bv=0)], *at)
def pbtn(at, r=.0115, mat="PaintRed", h=.010):
    return move([slathe([(r*1.02, 0), (r*1.5, 0), (r*1.5, .004), (r*1.3, .0075), (r*1.02, .0075), (r*1.02, 0)], mat="SteelRaw", bv=0), slathe([(0, 0), (r*.96, 0), (r*.96, h), (r*.8, h+.002), (0, h+.0015)], mat=mat, bv=0)], *at)
def selector(at, ang=30, r=.017, mat="PlasticBlack"):
    k = [slathe([(0, 0), (r*1.35, 0), (r*1.35, .0025), (r*1.05, .004), (r, .012), (r*.9, .014), (0, .014)], mat=mat, bv=0), sbox(r*.55, .013, r*2.3, (0, -.0195, 0), mat, .0025), sbox(r*.14, .002, r*.8, (0, -.0265, r*.62), "Paper", .0004)]
    rot(k, y=ang); return move(k+[multi([((0, -.0006, r*1.62), (.0014, .0012, .005), a) for a in (-45, 0, 45)], "Paper")], *at)
def keysw(at, ang=0, key=True):
    p = [slathe([(0, 0), (.0165, 0), (.0165, .003), (.0135, .0055), (.0125, .012), (0, .012)], mat="SteelRaw", bv=0)]
    c = [slathe([(0, .010), (.0085, .010), (.0085, .0135), (0, .0135)], mat="Brass"), sbox(.0018, .001, .009, (0, -.0137, 0), "PlasticBlack", .0002)]
    if key: c += [sbox(.0022, .020, .008, (0, -.022, 0), "SteelRaw", .0005), spoly(circle(.0125, n=16), .0032, 'X', (-.0016, -.041, 0), "SteelRaw", .0008, holes=[circle(.0045, (-.003, 0), 10)]), *_ring3((0, -.050, -.008), .010, .0009)]
    return move(p+rot(c, y=ang), *at)
def _ring3(c, r, w):
    p = sweep([(0, r*math.cos(a), r*math.sin(a)) for a in np.linspace(0, 2*math.pi, 21)], w, "SteelRaw", 6, caps=False); return [p.rot(z=18).move(*c)]
def toggle(at, up=True):
    b = [scyl(.0032, .017, (0, -.004, 0), '-Y', "SteelRaw", .001, 10), slathe([(0, .019), (.0030, .019), (.0046, .026), (.0032, .0285), (0, .029)], mat="SteelRaw", bv=0, n=10)]
    rot(b, x=(-24 if up else 24)); return move([slathe([(0, 0), (.0085, 0), (.0085, .004), (0, .004)], mat="SteelDark", n=6, bv=.0006), scyl(.0055, .0065, mat="SteelRaw", n=14), *b], *at)
def estop(at, w=.062):
    return move([sbox(w, .030, w, (0, -.015, 0), "PaintAccent", .004), slathe([(0, .028), (.013, .028), (.013, .040), (.021, .044), (.0225, .050), (.020, .056), (.010, .0595), (0, .060)], mat="PaintRed", bv=.0015, n=32)]
                +flat([screw((a*w*.38, -.030, b*w*.38), .003) for a in (-1, 1) for b in (-1, 1)]), *at)
def gauge(r, at, val=.42, zone=(.78, 1.0), face="Paper", bez="PlasticBlack", rim_bolts=0, unit="bar", nums=("0", "4", "8", "12", "16"), tag=""):
    """Round dial: flanged bezel, recessed dial with raised scale, coloured limit arc, needle."""
    n = 40; a0, a1 = -132, 132; deep = .5*r**.5*.09
    ps = [slathe([(r*.80, .001), (r*1.0, .001), (r*1.0, .005), (r*.965, .0065), (r*.94, .006+r*.17), (r*.90, .008+r*.19), (r*.83, .006+r*.17), (r*.80, .003), (r*.80, .001)], mat=bez, bv=.0012, n=n), slathe([(0, 0), (r*.84, 0), (r*.84, .003), (0, .003)], mat=face, bv=0, n=n)]
    it = [((0, -.0034, r*(.64 if i % 5 == 0 else .68)), (r*.022 if i % 5 else r*.036, .0012, r*(.14 if i % 5 == 0 else .07)), a0+(a1-a0)*i/40) for i in range(41)]
    ps.append(multi(it, "PlasticBlack")); k = 9
    ps.append(multi([((0, -.0033, r*.745), (r*.745*math.radians((a1-a0)*(zone[1]-zone[0]))/k*1.03, .0009, r*.045), a0+(a1-a0)*(zone[0]+(zone[1]-zone[0])*(i+.5)/k)) for i in range(k)], "PaintRed"))
    ps.append(text(unit, r*.14, (0, -.0056, -r*.50), "PlasticBlack", r*.60))
    if tag: ps.append(text(tag, r*.085, (0, -.0056, -r*.68), "PlasticBlack", r*.56))
    ps += [text(n_, r*.145, (r*.47*math.sin(math.radians(a0+(a1-a0)*i/4)), -.0056, r*.47*math.cos(math.radians(a0+(a1-a0)*i/4))), "PlasticBlack") for i, n_ in enumerate(nums)]
    nd = [spoly([(-r*.026, -r*.16), (r*.026, -r*.16), (r*.020, r*.30), (r*.005, r*.70), (-r*.005, r*.70), (-r*.020, r*.30)], .0012, 'Y', (0, -.0092, 0), "PaintRed" if r < .05 else "PlasticBlack", .0002), slathe([(0, .003), (r*.085, .003), (r*.075, .0110), (0, .0115)], mat="SteelRaw", n=16, bv=.0004)]
    ps += rot(nd, y=a0+(a1-a0)*val)
    if rim_bolts: ps += [bolt((r*1.0*math.cos(a), 0, r*1.0*math.sin(a)), '-Y', r*.06) for a in np.linspace(.785, .785+2*math.pi, rim_bolts, endpoint=False)]
    return move(ps, *at)
def pmeter(w, at, val=.5, h=None, unit="V", top="800"):
    """Square switchboard meter with a quarter-arc scale and a moulded lower cover."""
    h = h or w; ps = [spoly(rect(w, h, ch=w*.04), .016, 'Y', (0, -.016, 0), "PlasticBlack", .002, holes=[rect(w*.86, h*.56, (0, h*.135), ch=w*.03)]), sbox(w*.9, .004, h*.62, (0, -.002, h*.12), "Paper", 0), spoly(rect(w*.86, h*.24, (0, -h*.32), ch=w*.04), .004, 'Y', (0, -.0195, 0), "PlasticBlack", .0012)]
    pv = -h*.13; L = h*.42; sp = 46
    it = [((0, -.0046, L), (w*.012 if i % 5 else w*.02, .0012, h*(.075 if i % 5 == 0 else .045)), -sp+2*sp*i/20) for i in range(21)]
    ps.append(multi(it, "PlasticBlack", (0, 0, pv))); ps.append(multi([((0, -.0046, L*1.07), (w*.07, .0008, h*.02), -sp+2*sp*(16.4+i*.9)/20) for i in range(5)], "PaintRed", (0, 0, pv)))
    nd = [sbox(w*.014, .0012, L*1.02, (0, -.0098, L*.5), "PlasticBlack", 0)]; ps += move(rot(nd, y=-sp+2*sp*val), 0, 0, pv)
    ps += [text(unit, h*.095, (w*.30, -.0064, -h*.055), "PlasticBlack"), text("0", h*.060, (-w*.235, -.0064, h*.085), "PlasticBlack"), text(top, h*.060, (w*.215, -.0064, h*.085), "PlasticBlack"), *screw((0, -.0195, -h*.32), w*.04)]
    return move(ps, *at)
def emeter(at, val=.5, h=.13, w=.034, tag="TI-1"):
    """Edgewise vertical indicator."""
    ps = [spoly(rect(w, h, ch=.003), .012, 'Y', (0, -.012, 0), "PlasticBlack", .0014, holes=[rect(w*.55, h*.72, (0, h*.03), ch=.001)]), sbox(w*.62, .003, h*.76, (0, -.0015, h*.03), "Paper", 0)]
    ps.append(multi([((-w*.13 if i % 5 else -w*.09, -.0034, h*.03-h*.33+h*.66*i/20), (w*.16 if i % 5 else w*.26, .001, .0009)) for i in range(21)], "PlasticBlack"))
    z = h*.03-h*.33+h*.66*val; ps.append(spoly([(w*.24, z-.004), (w*.24, z+.004), (-w*.02, z)], .003, 'Y', (0, -.0065, 0), "PaintRed", .0003)); ps.append(text(tag, h*.055, (0, -.0145, -h*.42), "Paper", w*.80))
    return move(ps, *at)
def annunciator(w, h, nx, ny, at, lit=None, words=()):
    """Alarm window field: steel egg-crate frame, individually removable legend tiles. lit: {(col, row from below): slot}; words: rows from the top, "line 1|line 2"."""
    lit = lit or {}; a, b = w/nx, h/ny; ps = [sbox(w+.016, .006, h+.016, (0, -.003, 0), "PlasticBlack", .001)]
    ps.append(spoly(rect(w+.022, h+.022, ch=.004), .016, 'Y', (0, -.016, 0), "SteelDark", .0016, holes=[rect(w-.005, h-.005)]))
    ps += [sbox(.005, .013, h, (-w/2+a*i, -.0091, 0), "SteelDark", .0010) for i in range(1, nx)]+[sbox(w, .012, .005, (0, -.0092, -h/2+b*j), "SteelDark", .0010) for j in range(1, ny)]
    for i in range(nx):
        for j in range(ny):
            m = lit.get((i, j), "Lens"); c = (-w/2+a*(i+.5), 0, -h/2+b*(j+.5)); ps.append(sbox(a-.0065, .010, b-.0065, (c[0], -.0075, c[2]), m, .001)); q = words[ny-1-j][i].split("|"); n = len(q)
            ps += [text(k, b*(.225 if n > 1 else .27), (c[0], -.0150, c[2]+b*(.175-.35*o if n > 1 else 0)), "PlasticBlack", a*.78) for o, k in enumerate(q)]
    return move(ps, *at)

# ====================================================================== hardware
def pull(L, at, out=.032, r=.0055, vert=False, mat="SteelRaw"):
    """D-handle on two rosettes."""
    q = [(-L/2, 0, 0), (-L/2, -out, 0), (L/2, -out, 0), (L/2, 0, 0)]; ps = [sweep(fillet(q, out*.45, 5), r, mat, 10)]+[scyl(r*1.9, .003, (s*L/2, 0, 0), '-Y', mat, .0008, 14) for s in (-1, 1)]
    if vert: rot(ps, y=90)
    return move(ps, *at)
def qlatch(at, r=.013):
    return move([slathe([(0, 0), (r, 0), (r, .003), (r*.8, .0045), (0, .0045)], mat="SteelRaw"), sbox(r*1.25, .004, r*.3, (0, -.005, 0), "SteelDark", .0008).rot(y=R(-8, 8))], *at)
def hinge(at, h=.07, r=.006, mat="SteelRaw"):
    return move([scyl(r, h/3-.001, (0, 0, -h/2+h/3*i+.0005), 'Z', mat, .0008, 12) for i in range(3)]+[scyl(r*.45, h+.008, (0, 0, -h/2-.004), 'Z', "SteelDark", .0006, 8)], *at)
def swing_handle(at, L=.15):
    """Flush swing-lever door lock with cylinder."""
    return move([spoly(rect(.034, L+.045, ch=.008), .008, 'Y', (0, -.008, 0), "SteelDark", .002), sbox(.019, .014, L, (0, -.016, -.008), "SteelRaw", .004), scyl(.010, .012, (0, -.008, L/2+.002), mat="SteelRaw"), slathe([(0, .02), (.006, .02), (.006, .0215), (0, .0215)], (0, 0, L/2+.002), mat="Brass"), sbox(.0014, .001, .006, (0, -.0222, L/2+.002), "PlasticBlack", 0)], *at)
def gland(at, r=.012, axis='Z', mat="Brass"):
    A = [slathe([(0, 0), (r*1.7, 0), (r*1.7, r*.7), (0, r*.7)], (0, 0, 0), 'Z', mat, .0008, 6), slathe([(0, r*.7), (r*1.4, r*.7), (r*1.4, r*1.5), (r*1.05, r*2.0), (0, r*2.0)], (0, 0, 0), 'Z', mat, .0008, 16)]
    M = hs._axis(axis)
    for p in A: p.M = M @ p.M
    return move(A, *at)
def vents(w, h, n, at, mat="PlasticBlack", vert=False):
    """Slot field sitting just proud: dark slots with a pressed lip above each."""
    p = h/n; ps = []
    for i in range(n):
        z = -h/2+p*(i+.5); ps += [spoly(slot_(w, p*.42), .002, 'Y', (0, -.0016, z), "PlasticBlack", 0)]
    if vert: rot(ps, y=90)
    return move(ps, *at)
def slot_(w, h): return slot(w, h, n=3)
def lip_louver(w, h, n, at, mat="PaintGrey"):
    """Pressed door louvre: rows of hooded slits that stand 9 mm off the sheet."""
    p = h/n; ps = [sbox(w, .003, h, (0, -.0005, 0), "PlasticBlack", 0)]; W = w/2
    for i in range(n):
        z = -h/2+p*(i+.5); o = [(0, p*.42), (-.003, p*.42), (-.012, -p*.20), (-.012, -p*.28), (-.0095, -p*.28), (0, p*.22)]
        ps.append(_raw(("lv", round(w, 4), round(p, 4)), lambda: poly(o, w, 'X', (-W, 0, 0), mat, .0008), mat).move(0, 0, z))
    f = .010; ps.append(spoly(rect(w+2*f, h+2*f, ch=.006), .004, 'Y', (0, -.004, 0), mat, .0012, holes=[rect(w, h)])); return move(ps, *at)
def castor(at, r=.028):
    x = [slathe([(0, -.011), (r*.93, -.011), (r, -.008), (r, .008), (r*.93, .011), (0, .011)], (0, 0, r), 'X', "PlasticBlack", .0012, 24), sbox(.034, r*1.5, .010, (0, .004, r*2.02), "PlasticBlack", .003), scyl(.0055, .03, (0, .006, r*2.0), 'Z', "SteelRaw")]
    x += [spoly([(-r*.7, r*.95), (-r*.2, r*.72), (r*.35, r*.8), (r*.95, r*2.05), (-r*.55, r*2.05)], .003, 'X', (s*.0155-.0015, 0, 0), "PlasticBlack", .0008) for s in (-1, 1)]
    return move(x, *at)

# ====================================================================== monitor, keyboard (shared by console and props)
def monitor(ui, w=.42, h=.31, visor=True, on=True):
    """CRT-depth plant monitor. Origin = centre of the bezel front, body goes to y = +0.22."""
    sw, sh = w-.076, h-.082; sz = .014
    ps = [poly(rect(w, h, ch=.016), .042, 'Y', (0, 0, 0), "PlasticGrey", .005, 3, holes=[rect(sw+.022, sh+.022, (0, sz), ch=.010)])]
    ps.append(loft(rect(sw+.026, sh+.026, (0, sz)), rect(sw+.026, sh+.026, (0, sz)), .006, (0, .034, 0), "PlasticBlack", 0))                            # tube seat
    r = [(0, .003), (0, .020)]                                                                                                                # inner mask, sloping to the glass
    for a, b, ln, ry in ((0, sz+sh/2+.0115, sw+.022, 0), (0, sz-sh/2-.0115, sw+.022, 180), (-sw/2-.0115, sz, sh+.022, 270), (sw/2+.0115, sz, sh+.022, 90)):
        q = _raw(("msk", round(ln, 4)), lambda: poly([(.006, 0), (.030, -.014), (.034, -.014), (.034, .002), (.006, .002)], ln, 'X', (-ln/2, 0, 0), "PlasticBlack", .0006), "PlasticBlack"); q.rot(y=ry); ps.append(q.move(a, 0, b))
    ps.append(screen(sw, sh, (0, .0275, sz), ui))
    ps.append(loft(rect(w-.012, h-.012, ch=.014), rect(w*.62, h*.60, (0, -.012), ch=.02), .165, (0, .042, 0), "PlasticGrey", .006, 3))                  # tube housing
    ps.append(box(w*.50, .030, h*.44, (0, .216, -.012), "PlasticBlack", .006))
    for s in (-1, 1):
        q = [multi([((0, 0, -.045+.013*i), (.003, .075, .005)) for i in range(8)], "PlasticBlack")]; rot(q, z=s*24.2); ps += move(q, s*(w*.5-.043), .125, -.006)
    zf = -h/2+.021
    ps += [lamp((w/2-.045, 0, zf), .0035, "EmisGreen" if on else "Lens"), *[slathe([(0, 0), (.0085, 0), (.0085, .010), (.007, .012), (0, .012)], (w/2-.075-.024*i, 0, zf), mat="PlasticBlack", n=18) for i in range(2)], label(.066, .012, (-w/2+.066, 0, zf), "NB-7  VDU")]
    if visor:
        v = [(0, 0), (-.050, .006), (-.050, .0085), (0, .0045), (.10, .0045), (.10, 0)]
        ps.append(poly(v, w-.03, 'X', (-(w-.03)/2, .004, h/2+.0005), "SteelDark", .0008)); ps += [bolt((x, .07, h/2+.005), 'Z', .004) for x in (-w*.35, w*.35)]
    return ps

def keyboard(w=.45, d=.155, brk=()):
    """Full-travel keyboard on its own wedge case; origin at centre on the desk surface, front edge towards -Y."""
    prof = [(-d/2, 0), (d/2, 0), (d/2, .034), (d/2-.012, .036), (-d/2+.012, .017), (-d/2, .013)]; tilt = math.degrees(math.atan2(.019, d-.024))
    ps = [poly(prof, w, 'X', (-w/2, 0, 0), "PlasticGrey", .0035, 3)]
    ps.append(sbox(w-.030, d-.034, .004, (0, -.001, .0262), "PlasticBlack", .001).rot(x=tilt, about=(0, -.001, .0262)))
    u = .0187; K = []
    def key(x, y, kw, mat="PlasticGrey", miss=False):
        m = .0165; ww = kw*u-(u-m)
        if miss: K.append(sbox(.005, .005, .004, (x+kw*u/2, y, .005), "PaintAccent", .0005)); return
        k = _raw(("key", round(ww, 4)), lambda: loft([(-ww/2, -m/2), (ww/2, -m/2), (ww/2, m/2), (-ww/2, m/2)], [(-ww/2+.0022, -m/2+.0028), (ww/2-.0022, -m/2+.0028), (ww/2-.0022, m/2-.0012), (-ww/2+.0022, m/2-.0012)], .0085, bv=.0011).rot(x=90, about=(0, 0, 0)), mat)
        K.append(k.move(x+kw*u/2, y, .0022+R(-.0004, .0002)))
    rows = [[(1, 0), (.6, 9)]+[(1, 1)]*4+[(.35, 9)]+[(1, 1)]*4+[(.35, 9)]+[(1, 1)]*4, [(1, 0)]*13+[(2, 1)], [(1.5, 1)]+[(1, 0)]*12+[(1.5, 1)], [(1.8, 1)]+[(1, 0)]*11+[(2.2, 1)], [(2.3, 1)]+[(1, 0)]*10+[(2.7, 1)], [(1.5, 1), (1.2, 1), (1.3, 1), (6.2, 0), (1.3, 1), (1.2, 1), (2.3, 1)]]
    y0 = d/2-.030; tot = 0; ki = 0
    for j, rw in enumerate(rows):
        x = -w/2+.020; y = y0-u*j-(.004 if j else 0)
        for kw, t in rw:
            if t != 9: key(x, y, kw, ("PlasticGrey", "PlasticBlack")[t] if j else ("PaintAccent" if t == 0 else "PlasticBlack"), ki in brk); ki += 1
            x += kw*u
    if w > .40:
        xk = -w/2+.020+15.6*u
        for j in range(6):
            for i in range(int((w/2-.016-xk)/u)): key(xk+i*u, y0-u*j-(.004 if j else 0), 1, "PlasticBlack" if j == 0 or i == 3 else "PlasticGrey")
    rot(K, x=tilt); ps += move(K, 0, 0, .0265+math.sin(math.radians(tilt))*.0)
    return ps

# ====================================================================== console
ENDP = [(-.33, 0), (.47, 0), (.49, .03), (.49, 1.015), (.445, 1.07), (.272, 1.07), (-.070, .832), (-.455, .802), (-.495, .772), (-.495, .705), (-.462, .662), (-.27, .555), (-.27, .15), (-.33, .10)]
SL = math.degrees(math.atan2(1.07-.832, .272+.070)); SC = ((.272-.070)/2, (1.07+.832)/2)
def slope(parts, x=0, d=-.030):
    """Panel-local (x, z, facing -Y) -> console instrument slope. d = offset along the outward normal from the end-frame edge."""
    a = math.radians(SL); ps = rot(parts, x=-(90-SL)); return move(ps, x, SC[0]-math.sin(a)*d, SC[1]+math.cos(a)*d)

def end_frame(x, s):
    """Load-bearing side frame: 45 mm flame-cut plate box with a pressed cover, bolted feet."""
    T = .045; ps = [poly(ENDP, T, 'X', (x-T/2, 0, 0), "PaintDark", .007, 3)]
    inn = [(-.225, .20), (.435, .20), (.435, .985), (.415, 1.015), (.30, 1.015), (-.035, .782), (-.40, .752), (-.40, .715), (-.225, .615)]
    ps.append(poly(inn, .010, 'X', (x+(T/2 if s > 0 else -T/2-.010), 0, 0), "PaintGrey", .0035))
    sw = [(-.13, .30), (.34, .30), (.34, .58), (.29, .63), (-.13, .63)]; ps.append(poly(sw, .007, 'X', (x+(T/2+.009 if s > 0 else -T/2-.016), 0, 0), "PaintGrey", .0035))
    ps += [bolt((x+s*(T/2+.010), y, z), 'X' if s > 0 else '-X', .008) for y, z in ((-.19, .235), (.40, .235), (.40, .96), (.28, .96), (-.19, .66), (.40, .60), (-.02, .745))]
    for y in (-.25, .38): ps += [box(T+.05, .10, .014, (x, y, .007), "SteelDark", .003), bolt((x-s*.034, y, .014), 'Z', .009)]
    return ps

def drawer_ped(x0, x1):
    w = x1-x0; c = (x0+x1)/2; ps = [box(w, .315, .60, (c, -.1275, .395), "PaintDark", .004)]; z = .108
    ps += [box(w-.02, .26, .10, (c, -.11, .05), "SteelRaw", .003)]+[bolt((c+a, -.24, .055), '-Y', .005) for a in (-w*.4, w*.4)]
    for i, h in enumerate((.255, .175, .125)):
        o = -.055 if i == 1 else 0; q = [poly(rect(w-.012, h-.008, ch=.006), .018, 'Y', (0, -.018, 0), "PaintGrey", .003, 3), poly(rect(w-.075, h*.36, (0, -h*.18), ch=.012), .005, 'Y', (0, -.0225, 0), "PaintGrey", .002)]
        q += [pull(.11, (0, -.018, h*.22), .026, .005), label(.092, .020, (0, -.018, h*.02), ("DRAWINGS", "LOG BOOKS", "FUSES")[i], "Paper", "PlasticBlack")]
        if i == 2: q += [slathe([(0, 0), (.0095, 0), (.0095, .003), (0, .003)], (w*.36, -.018, 0), mat="Brass"), sbox(.0014, .001, .008, (w*.36, -.0215, 0), "PlasticBlack", 0)]
        if o: q += [box(w-.045, .16, h-.05, (0, .075, -.006), "SteelGalv", .002, slice=9)]
        ps += move(q, c, -.285+o, z+h/2); z += h+.004
    return ps

def console_body(w, knee):
    """Common body: end frames, worktop, instrument bed, hood, rear service doors. knee = (x0, x1) clear leg space."""
    X = w/2-.045; ps = end_frame(-w/2+.048, -1)+end_frame(w/2-.048, 1); iw = w-.13
    ps.append(poly([(.045, .0), (.43, .0), (.43, 1.0), (.405, 1.035), (.285, 1.035), (-.045, .800), (-.045, .69), (.045, .69)], iw, 'X', (-iw/2, 0, 0), "PaintDark", .003))
    ps.append(poly([(-.462, .713), (-.040, .713), (-.040, .748), (-.462, .748)], iw, 'X', (-iw/2, 0, 0), "PlasticGrey", .003, slice=.10))                                        # worktop
    ps.append(poly([(-.497, .718), (-.485, .706), (-.4625, .706), (-.4625, .754), (-.482, .754), (-.497, .742)], iw, 'X', (-iw/2, 0, 0), "Rubber", .005, 3))                    # nosing
    ps.append(poly([(-.44, .660), (-.40, .660), (-.40, .668), (-.432, .668), (-.432, .7135), (-.44, .7135)], iw, 'X', (-iw/2, 0, 0), "PaintDark", .002))                          # front stiffener
    ps.append(box(iw, .012, .042, (0, -.050, .772), "SteelRaw", .002))                                                                                                       # splash rail
    ps.append(poly([(.268, 1.018), (.455, 1.018), (.455, 1.036), (.428, 1.060), (.288, 1.060), (.262, 1.042)], iw, 'X', (-iw/2, 0, 0), "PaintGrey", .004, 3))                     # hood
    # rear service side: doors, hinges, latches, louvres, central cable duct from hood to floor
    n = 2 if w < 1.8 else 4; dw = (iw-.02)/n
    for i in range(n):
        c = -iw/2+.01+dw*(i+.5); q = [poly(rect(dw-.012, .86, ch=.012), .016, 'Y', (0, -.016, 0), "PaintGrey", .0035)]
        q += lip_louver(dw*.55, .17, 7, (0, -.016, .27)); q += [poly(rect(dw*.62, .30, (0, -.17), ch=.03), .005, 'Y', (0, -.0205, 0), "PaintGrey", .002)]
        q += [qlatch((dw/2-.045, -.016, z)) for z in (-.32, .02, .36)]+flat([hinge((-dw/2+.006, -.016, z)) for z in (-.33, .33)])
        ps += move(rot(q, z=180), c, .430, .56)
    ps.append(box(iw, .05, .10, (0, .413, .055), "SteelRaw", .003))
    ps += [box(.14, .046, .98, (0, .462, .52), "PaintDark", .004)]+[box(.15, .010, .03, (0, .4875, z), "SteelRaw", .002) for z in (.12, .52, .92)]+bolts([(a, .492, z) for a in (-.055, .055) for z in (.12, .52, .92)], 'Y', .006)
    # leg space: modesty panel, foot rail, cable tray under the top
    k0, k1 = knee; kw = k1-k0; kc = (k0+k1)/2
    ps += [poly(rect(kw-.03, .38, ch=.03), .008, 'Y', (kc, .037, .33), "PaintGrey", .003), box(kw, .02, .10, (kc, .036, .06), "SteelRaw", .002)]
    ps += [sweep([(k0-.005, -.085, .155), (k1+.005, -.085, .155)], .016, "SteelRaw", 16)]
    if kw > .9: ps += [sweep(fillet([(kc, -.085, .155), (kc, .04, .155)], .01), .011, "SteelRaw", 12), scyl(.022, .006, (kc, .040, .155), '-Y', "SteelRaw")]
    ps.append(poly([(-.13, .555), (.042, .555), (.042, .66), (.038, .66), (.038, .559), (-.126, .559), (-.126, .60), (-.13, .60)], kw, 'X', (k0, 0, 0), "SteelGalv", .0008, slice=.3))
    for x in np.linspace(k0+.10, k1-.10, 3 if kw > .8 else 2): ps.append(poly([(-.135, .60), (-.135, .55), (.04, .55), (.04, .554), (-.131, .554), (-.131, .713), (-.135, .713)], .025, 'X', (x, 0, 0), "SteelGalv", .0008))
    return ps

def arm(x, y=.365, z=1.060, reach=(.0, .235, 1.115), yaw=0):
    """Monitor arm: bolted foot on the hood, post, parallel link and rear knuckle."""
    a, b = Vector((x, y, z)), Vector((x+reach[0], reach[1], reach[2])); m = Vector((x, y, z+.075))
    ps = [box(.10, .09, .010, (x, y, z+.005), "SteelDark", .0025)]+[bolt((x+i*.038, y+j*.033, z+.010), 'Z', .0055) for i in (-1, 1) for j in (-1, 1)]
    ps += [cyl(.021, .058, (x, y, z+.010), 'Z', "PaintDark", .003, 24), cyl(.026, .022, (x, y, z+.066), 'Z', "SteelRaw", .003, 24)]
    d = b-m; L = d.length
    link = [box(L, .030, .036, (0, 0, 0), "PaintDark", .006), box(L*.55, .034, .014, (0, 0, 0), "PaintAccent", .003)]
    yawa = math.degrees(math.atan2(d.y, d.x)); pit = math.degrees(math.asin(d.z/L)); rot(link, y=-pit); rot(link, z=yawa); ps += move(link, *((a_+b_)/2 for a_, b_ in zip(m, b)))
    ps += [cyl(.022, .05, (b.x, b.y, b.z-.025), 'Z', "SteelRaw", .003, 20)]
    return ps

ALARMS = (("BRINE IN|LOW FLOW", "V-12|STEAM LEAK", "C-01|WASH FAIL", "E-201|OUTLET HOT", "SPINE|B-22 STRAIN", "HALL|VIBRATION", "FAN 2|TRIP", "FAN 3|TRIP"),       # matches the alarm list on the screens
          ("C-01|DELTA P HH", "C-01|TEMP HH", "P-101|TRIP", "P-103|NO REPLY", "STEAM|PRESS HH", "P-102|TRIP", "LOCK A|NOT SHUT", "MB-1|OPEN"),
          ("TK-1|LOW", "TK-2|LOW", "TK-4|LOW", "TK-3|LEVEL LL", "UPS|FAULT", "FIRE|ZONE C", "SUMP|LEVEL HI", "LAB T-07|PRESS LOW"))
def console():
    W = 2.4; ps = console_body(W, (-.80, .60)); ps += drawer_ped(-1.130, -.80)
    # --- right pedestal: marshalling cabinet with louvred door and conduits into the raised floor
    x0, x1 = .60, 1.130; c = (x0+x1)/2; w = x1-x0
    ps += [box(w, .315, .60, (c, -.1275, .395), "PaintDark", .004), box(w-.02, .26, .10, (c, -.11, .05), "SteelRaw", .003)]
    d = [poly(rect(w-.014, .56, ch=.010), .018, 'Y', (0, -.018, 0), "PaintGrey", .0035, 3), *lip_louver(w*.60, .16, 6, (-.03, -.018, .14)), poly(rect(w*.66, .17, (-.03, -.15), ch=.025), .005, 'Y', (0, -.0225, 0), "PaintGrey", .002),
         swing_handle((w/2-.045, -.018, .02), .13), *hinge((-w/2+.008, -.018, .20)), *hinge((-w/2+.008, -.018, -.20)), *sign("w_electric", .065, (-.03, -.0225, -.15))]
    ps += move(d, c, -.285, .398)
    # --- instrument bed: three independent plates with a shadow gap, each lifts out on corner screws
    mods = ((-.775, .73), (-.030, .73), (.735, .77))
    for cx, w in mods:
        p = [poly(rect(w, .395, ch=.008), .013, 'Y', (0, -.013, 0), "PaintGreen", .0025, 3)]
        p += flat([screw((a*(w/2-.016), -.013, b*.180), .0055) for a in (-1, 1) for b in (-1, 1)]); ps += slope(p, cx, -.030)
    s = -.013
    # module A: recorder switches under monitor 1
    A = [label(.30, .018, (-.18, s, .166), "C-01  TEMPERATURE PROFILE"), *[emeter((-.32+.045*i, s, .075), v, tag=f"TI-{i+1}") for i, v in enumerate((.62, .58, .66, .31))]]
    A += flat([[toggle((-.30+.055*i, s-.0028, -.095), i not in (3, 7)), label(.051, .016, (-.30+.055*i, s-.0028, -.133), ("TOP", "MID", "BASE", "SCALE", "FEED", "WASH", "STEAM", "DRAIN", "LOG")[i]), lamp((-.30+.055*i, s-.0028, -.052), .0045, "EmisGreen" if i not in (3, 7) else "EmisAmber")] for i in range(9)])
    A += [spoly(rect(.56, .125, (-.08, -.092), ch=.01), .008, 'Y', (0, s-.0028, 0), "PaintGrey", .0008), *[selector((.235+.058*i, s, -.092), a) for i, a in enumerate((-45, 45))], *[label(.053, .016, (.235+.058*i, s-(.0028 if i == 0 else 0), -.139), ("SPEED", "RANGE")[i]) for i in range(2)]]
    ps += slope(A, mods[0][0], -.030)
    # module B: pump start / stop columns
    Bm = [spoly(rect(.66, .150, (0, -.105), ch=.01), .008, 'Y', (0, s-.0028, 0), "PaintGrey", .0008)]
    for i in range(6):
        x = -.275+.11*i; Bm += [pbtn((x-.018, s-.0028, -.115), .0105, "PaintGreen"), pbtn((x+.022, s-.0028, -.115), .0105, "PaintRed"), lamp((x-.018, s-.0028, -.072), .0055, "EmisGreen" if i in (0, 2, 5) else "Lens"), lamp((x+.022, s-.0028, -.072), .0055, "EmisRed" if i in (1, 3) else "Lens"), label(.098, .021, (x+.002, s-.0028, -.157), ("P-101", "P-102", "P-103", "WASH A", "WASH B", "DRAIN")[i])]
        if i: Bm.append(sbox(.0012, .0012, .13, (x-.055, s-.0032, -.107), "PlasticBlack", 0))
    Bm += [*[gauge(.044, (.02+.105*i, s, .072), v, bez="PlasticBlack", unit=u, nums=n_) for i, (v, u, n_) in enumerate(((.35, "bar", "02468"), (.52, "bar", "02468"), (.81, "C", ("0", "25", "50", "75", "100"))))], *[label(.090, .018, (.02+.105*i, s, .014), ("SEAL OIL", "LUBE OIL", "BEARING")[i]) for i in range(3)], label(.235, .020, (-.200, s, .130), "PUMP GROUP P-100")]
    ps += slope(Bm, mods[1][0], -.030)
    # module C: hard-wired reactor of the console - two master gauges, key switches, emergency stop
    C = [spoly(rect(.50, .245, (-.10, .062), ch=.018), .008, 'Y', (0, s-.0028, 0), "PaintGrey", .0008)]; g = s-.0028
    C += [gauge(.074, (-.255, g, .080), .71, unit="kg/s", nums=("0", "5", "10", "15", "20"), tag="FI-101"), gauge(.074, (-.085, g, .080), .85, zone=(.625, 1), nums="02468", tag="PDI-01"), label(.145, .023, (-.255, g, -.0155), "BRINE IN"), label(.145, .023, (-.085, g, -.0155), "C-01  DELTA P"), *[emeter((.040+.044*i, g, .082), v, .155, .038, f"TK-{i+1}") for i, v in enumerate((.82, .74, .12))], label(.128, .020, (.084, g, -.017), "LEVEL  %")]
    C += [*[keysw((-.315+.085*i, s, -.112), a, k) for i, (a, k) in enumerate(((0, False), (90, True), (0, False), (0, True)))], *[label(.080, .020, (-.315+.085*i, s, -.158), ("BRINE IN", "STM V-12", "HEATER", "MANUAL")[i]) for i in range(4)], *[lamp((-.315+.085*i, s, -.073), .005, m) for i, m in enumerate(("EmisGreen", "EmisAmber", "Lens", "Lens"))]]
    C += [selector((.065, s, -.112), 45, .021), label(.076, .020, (.065, s, -.158), "AUTO  MAN"), estop((.225, s, .078), .078), label(.104, .038, (.225, s, .016), "E-STOP|ALL PUMPS", "PaintAccent", "PlasticBlack")]
    C += flat([[pbtn((.155+.052*i, s, -.112), .013, m), label(.049, .017, (.155+.052*i, s, -.149), ("ACK", "RESET", "TEST", "HORN")[i])] for i, m in enumerate(("PlasticGrey", "PaintBlue", "PaintAccent", "PlasticBlack"))])
    C += [pull(.10, (.325, s, .075), .030, .006, True)]
    ps += slope(C, mods[2][0], -.030)
    # --- annunciator turret on the hood above module C
    tx, tw = .735, .77; T = [poly([(.285, 1.055), (.448, 1.055), (.448, 1.205), (.410, 1.246), (.262, 1.246), (.246, 1.228), (.266, 1.055)], tw, 'X', (tx-tw/2, 0, 0), "PaintGrey", .005, 3)]
    f = [*annunciator(.60, .108, 8, 3, (-.058, 0, 0), {(1, 2): "EmisAmber", (2, 2): "EmisAmber", (4, 2): "EmisRed", (5, 2): "EmisAmber", (0, 1): "EmisRed", (3, 1): "EmisAmber", (5, 1): "EmisRed", (7, 1): "EmisAmber", (3, 0): "EmisRed", (6, 0): "EmisAmber", (7, 0): "EmisRed"}, ALARMS), pbtn((.300, 0, .034), .010, "PlasticBlack"), pbtn((.300, 0, 0), .010, "PaintAccent"), pbtn((.300, 0, -.034), .010, "PlasticGrey"), *label(.058, .017, (.350, 0, .034), "TEST"), *label(.058, .017, (.350, 0, 0), "ACK"), *label(.058, .017, (.350, 0, -.034), "RESET")]
    rot(f, x=-6.6); ps += T+move(f, tx, .2555, 1.140)
    ps += [bolt((tx+s_*(tw/2-.05), .43, 1.226), 'Z', .006).rot(x=-45, about=(tx+s_*(tw/2-.05), .43, 1.226)) for s_ in (-1, 1)]+[box(.03, .19, .012, (tx+s_*(tw/2+.012), .355, 1.064), "SteelDark", .002) for s_ in (-1, 1)]
    ps += move(rot(lip_louver(.34, .08, 4, (0, 0, 0)), z=180), tx, .448, 1.13)
    # --- monitors on arms; the left one is turned to the operator
    for x, ui, yaw, px in ((-.800, "mimic", -9, -.80), (-.255, "trend", 6, -.23)):
        m = monitor(ui); rot(m, x=-11, about=(0, 0, 0)); rot(m, z=yaw); ps += move(m, x, .020, 1.098)
        ps += arm(px, reach=(x-px-math.sin(math.radians(yaw))*.235*-1*-1, .262, 1.13))
        ps += [hose([(x+.06, .245, 1.105), (x+.09, .31, 1.135), (x+.10, .355, 1.12), (x+.10, .365, 1.062)], .0055, "Rubber", n=8, pitch=.006), *gland((x+.10, .365, 1.060), .007, 'Z', "PlasticBlack")]
    # --- traces of use: notes stuck on the bezel, a log sheet taped to the bed, a maintenance tag on the second key switch
    fl = lambda k: (lambda u, v: k*(max(0, -v)**2))
    for x, z, a, yaw, c in ((-.255+.005, 1.098-.142, 4, 6, "Paper"), (-.800-.165, 1.098+.118, -6, -9, "PaintAccent")):
        q = sheet(.050, .050, fl(.012), c, n=5)+[multi([((-.004, .0014, .010-.009*i), (.034-.006*(i % 2), .0006, .0012)) for i in range(3)], "PlasticBlack").rot(x=-90)]
        rot(q, x=90); rot(q, y=a); move(q, 0, -.0015, 0); rot(q, x=-11, about=(0, 0, 0))
        rot(q, z=yaw); ps += move(q, x, .020-(z-1.098)*-.19-.0015+(x-(-.255 if x > -.5 else -.800))*math.tan(math.radians(yaw)), z)
    q = sheet(.150, .150*724/512, lambda u, v: .004*u*u+.010*max(0, -v)**3, sign_id="sheet_log"); rot(q, x=90); rot(q, y=2.5); q += [sbox(.034, .0006, .013, (a, -.0050, .104), "PlasticGrey", 0, rot=(0, b, 0)) for a, b in ((-.055, 28), (.058, -32))]
    ps += slope(move(q, .215, -.0145, .070), mods[0][0], -.030)
    q = sheet(.042, .062, lambda u, v: .003*v*v, sign_id="tag_maint", n=6); rot(q, x=90); q = move(q, 0, 0, -.046)+[sweep(fillet([(0, .0, -.016), (0, -.004, .006), (.004, .004, .012)], .004, 3), .0007, "SteelRaw", 5)]
    rot(q, x=22); a_ = math.radians(SL); ps += move(q, mods[2][0]-.23, SC[0]-.050*math.cos(a_)*0-.112*math.cos(a_)-math.sin(a_)*.022, SC[1]-.112*math.sin(a_)+math.cos(a_)*.022)
    # --- desk surface: keyboard in its well, trackball and keypad block, calm writing space on the right
    ps += [spoly(rect(.50, .185, (0, 0), ch=.01), .003, 'Z', (-.775, -.245, .7475), "PlasticBlack", .001)]+move(keyboard(.45), -.775, -.245, .7505)
    tb = [poly([(-.075, 0), (.075, 0), (.075, .030), (.060, .034), (-.062, .018), (-.075, .012)], .20, 'X', (-.10, 0, 0), "PlasticGrey", .004, 3), slathe([(.0265, 0), (.034, 0), (.034, .006), (.029, .009), (.0265, .008), (.0265, 0)], (-.045, .005, .0255), 'Z', "SteelRaw", .0008, 28)]
    ball = lathe([(0, -.026)]+[(.026*math.cos(a), .026*math.sin(a)) for a in np.linspace(-1.4, 1.4, 14)]+[(0, .026)], (-.045, .005, .0205), 'Z', "PaintAccent", 0, 32, smooth=181); tb += [ball]
    tb += [sbox(.017, .017, .008, (.028+.021*i, -.036+.024*j, .0225+.0032*j), ("PlasticBlack", "PlasticGrey", "PaintAccent")[(j == 3)+(i == 2 and j < 3)*1], .0015, rot=(6.5, 0, 0)) for i in range(3) for j in range(4)]
    ps += move(tb, -.30, -.25, .7478)
    ps += loom([(-.30, -.175, .757), (-.32, -.11, .752), (-.35, -.06, .756)], 1, .0035, ties=0)
    # --- under the desk: looms from the tray to the floor gland, power strip
    ps += loom([(-.70, -.03, .572), (-.35, -.05, .575), (.05, -.04, .572), (.40, -.05, .574), (.58, -.045, .575)], 11, .005, ties=.16)
    ps += loom([(-.42, -.06, .580), (-.44, -.142, .57), (-.45, -.10, .42), (-.43, -.01, .20), (-.42, .005, .03), (-.42, .005, .0)], 6, .0045, ties=.13)+[box(.12, .06, .012, (-.42, .005, .006), "SteelDark", .002)]
    ps += [cable((.10, -.12, .60), (.42, -.10, .585), .16, .0045, sides=8), cable((.16, -.10, .60), (.36, -.12, .60), .09, .0035, "PlasticGrey", sides=8)]
    ps += [box(.36, .045, .045, (-.05, .012, .47), "PlasticBlack", .004), *[scyl(.013, .004, (-.18+.055*i, -.0095, .47), mat="PlasticGrey") for i in range(5)], lamp((.105, -.0105, .47), .004, "EmisAmber")]
    ps += [*sign("MB1", .16, (.30, .029, .37)), box(.09, .02, .13, (.44, .02, .38), "PaintGrey", .004)]
    return export("SM_Ctrl_Console", ps, col=[((0, .20, .52), (2.4, .56, 1.04)), ((0, -.27, .735), (2.4, .46, .08)), ((-.97, -.14, .35), (.40, .34, .70)), ((.87, -.14, .35), (.58, .34, .70)), ((.735, .36, 1.15), (.77, .2, .2)), ((-.52, .10, 1.13), (1.0, .28, .30))],
                  meta=dict(pivot="floor centre", desk_z=.748, seat_centres=[[-.55, -.75, 0], [.25, -.75, 0]]))

# ====================================================================== main bus breaker MB-1
PIV = (0, -.375, 1.16)            # lever pivot in breaker space
def breaker():
    ps = []
    # base: two channels with fork pockets, anchored through clips
    for y in (-.215, .235):
        ps.append(cut(beam(1.56, .10, .06, .007, .010, 'X', (0, y, .05), "PaintDark", 'C'), box(.17, .2, .055, (-.40, y, .05), bv=0), box(.17, .2, .055, (.40, y, .05), bv=0)) if y < 0 else beam(1.56, .10, .06, .007, .010, 'X', (0, y, .05), "PaintDark", 'C'))
    for x in (-.68, 0, .68): ps += [box(.10, .05, .012, (x, -.262, .006), "SteelDark", .003), box(.10, .008, .06, (x, -.249, .036), "SteelDark", .002), bolt((x, -.268, .012), 'Z', .010)]
    ps.append(box(1.50, .40, .06, (0, .01, .06), "PlasticBlack", 0))
    # carcass with a deep bus chamber on the left (open front), corner posts and rails
    ps.append(cut(box(1.52, .50, 1.90, (0, .035, 1.05), "PaintDark", .004), box(.44, .30, .92, (-.525, -.17, 1.44), bv=0)))
    for x in (-.772, -.268, .268, .772): ps.append(box(.050 if abs(x) > .5 else .036, .060, 1.92, (x, -.228, 1.06), "PaintDark", .006, 3))
    for z in (.125, 1.995): ps.append(box(1.594, .060, .05, (0, -.228, z), "PaintDark", .006, 3))
    f = -.232                                                                       # door backs
    # ------------------------------------------------ left bay: bus window over cable-end door
    cx, w = -.520, .455
    d = [poly(rect(w, .985, ch=.012), .024, 'Y', (0, -.024, 0), "PaintGreen", .005, 3, holes=[rect(.330, .800, (0, .035), ch=.045)])]
    d += [poly(rect(.405, .875, (0, .035), ch=.060), .016, 'Y', (0, -.040, 0), "PaintDark", .005, 3, holes=[rect(.322, .792, (0, .035), ch=.043)])]
    d += bolts([(a*.183, -.040, .035+b) for a in (-1, 1) for b in (-.36, -.18, 0, .18, .36)], '-Y', .008)+bolts([(a, -.040, .035+b*.418) for a in (-.08, .08) for b in (-1, 1)], '-Y', .008)
    d += [sweep([(x, -.018, -.38), (x, -.018, .45)], .0045, "SteelRaw", 8) for x in (-.11, -.055, 0, .055, .11)]+[box(.34, .008, .014, (0, -.018, z), "SteelRaw", .002) for z in (-.10, .17)]
    d += [label(.10, .018, (-.13, -.024, -.452)), *flat([lamp((.02+.035*i, -.024, -.452), .006, "EmisAmber") for i in range(3)]), *sign("HV", .15, (.0, -.040, -.400), False)][:0]+[*lamp((-.06, -.024, -.452), .0065, "EmisAmber"), *lamp((0, -.024, -.452), .0065, "EmisAmber"), *lamp((.06, -.024, -.452), .0065, "EmisAmber")]
    d += flat([hinge((-w/2+.004, -.022, z), .09, .008) for z in (-.38, 0, .38)]); ps += move(d, cx, f, 1.475)
    # three phase bars on ribbed insulators, bolted cross-links to the breaker, earth bar; chamber is 0.28 deep
    ins = [(0, 0), (.026, 0), (.026, .008), (.017, .014), (.024, .020), (.024, .026), (.016, .032), (.024, .038), (.024, .044), (.016, .050), (.021, .056), (.021, .066), (0, .066)]
    ps.append(box(.42, .012, .90, (cx, -.028, 1.44), "PlasticGrey", .003))
    for i in range(3):
        x = cx-.115+.115*i; zc = 1.30+.13*i; b = [box(.052, .011, .86, (x, -.106, 1.445), "Copper", .002)]
        for z in (1.12, 1.76): b += [slathe(ins, (x, -.034, z), '-Y', "PaintRed" if False else "PlasticBlack", 0, 24), bolt((x, -.1115, z), '-Y', .010, "SteelRaw")]
        L = (cx+.225)-x; b += [box(L+.03, .011, .050, (x+L/2, -.118, zc), "Copper", .002)]+bolts([(x+a, -.1235, zc+c) for a in (-.012, .012) for c in (-.013, .013)], '-Y', .006, "SteelRaw")
        b += [box(.060, .018, .11, (x, -.106, 1.93-.06), ("PaintAccent", "PaintGreen", "PaintBlue")[i], .004)]; ps += b
    ps += [box(.40, .010, .034, (cx, -.055, 1.035), "Copper", .002)]+bolts([(cx-.16+.08*i, -.060, 1.035) for i in range(5)], '-Y', .007, "Brass")
    ps += [sweep(fillet([(cx-.16+.08*i, -.070, 1.030), (cx-.16+.08*i, -.085, 1.005), (cx-.16+.08*i, -.05, .985)], .012, 3), .005, "PaintGreen", 8) for i in (0, 1, 3)]
    d = [poly(rect(w, .775, ch=.012), .024, 'Y', (0, -.024, 0), "PaintGreen", .005, 3), poly(rect(w-.12, .46, (0, .07), ch=.045), .008, 'Y', (0, -.031, 0), "PaintGreen", .003), *sign("HV", .24, (0, -.031, .16)), *lip_louver(.26, .13, 5, (0, -.024, -.26), "PaintGreen")]
    d += swing_handle((w/2-.045, -.024, .03), .17)+flat([hinge((-w/2+.004, -.022, z), .09, .008) for z in (-.28, .28)]); ps += move(d, cx, f, .575)
    # ------------------------------------------------ centre bay: operating mechanism
    w = .490
    d = [poly(rect(w, .300, ch=.012), .024, 'Y', (0, -.024, 0), "PaintGreen", .005, 3), *sign("MB1", .30, (0, -.024, .070))]
    for i, (m, x) in enumerate((("EmisRed", -.12), ("EmisGreen", -.04), ("EmisAmber", .04), ("Lens", .12))): d += [slathe([(0, 0), (.021, 0), (.021, .006), (.017, .012), (0, .012)], (x, -.024, -.055), mat="SteelRaw", n=24), slathe([(0, .01), (.0125, .01), (.0125, .018), (.009, .025), (0, .0275)], (x, -.024, -.055), mat=m, n=20), label(.072, .020, (x, -.024, -.097), ("LINE ON", "OPEN", "SPRING", "FAULT")[i])]
    d += flat([screw((a*.225, -.024, b*.13), .006) for a in (-1, 1) for b in (-1, 1)]); ps += move(d, 0, f, 1.825)
    d = [poly(rect(w, .855, ch=.012), .024, 'Y', (0, -.024, 0), "PaintGreen", .005, 3), poly(rect(.400, .790, ch=.060), .014, 'Y', (0, -.038, 0), "PaintDark", .005, 3)]
    d += bolts([(a*.175, -.038, b) for a in (-1, 1) for b in (-.30, -.10, .10, .30)], '-Y', .010)
    d += [spoly(rect(.10, .055, ch=.008), .004, 'Y', (0, -.042, .335), "PaintRed", .001), box(.009, .003, .036, (0, -.043, .335), "Paper", .0005), spoly(rect(.10, .055, ch=.008), .004, 'Y', (0, -.042, -.350), "PaintGreen", .001), _raw(("o",), lambda: tube(.019, .0115, .003, (0, 0, 0), '-Y', "Paper", .0004, 28), "Paper").move(0, -.0415, -.350)]
    ps += move(d, 0, f, 1.235)
    py, pz = PIV[1], PIV[2]; y0 = f-.038
    # cast mechanism housing: split along the pivot, ears, quadrant plates with stops and padlock holes
    prof = [(y0, -.215), (y0-.035, -.205), (py-.020, -.125), (py-.052, -.050), (py-.056, 0), (py-.052, .050), (py-.020, .125), (y0-.035, .205), (y0, .215)]
    ps.append(poly([(a, b+pz) for a, b in prof], .150, 'X', (-.075, 0, 0), "PaintAccent", .012, 3))
    ps += [box(.034, .020, .30, (0, py-.052, pz), "PlasticBlack", .003)][:0]+[poly(rect(.070, .120, (0, 0), ch=.010), .006, 'Y', (0, py-.0605, pz), "SteelDark", .002)]+[screw((a*.026, py-.0605, pz+b*.048), .0045) for a in (-1, 1) for b in (-1, 1)]
    ps += [label(.056, .036, (0, py-.0605, pz+.014), "MB-1|690 V|3200 A"), *lamp((0, py-.0605, pz-.026), .005, "EmisAmber")]
    for s_ in (-1, 1):
        q = [(math.cos(a)*-.108, math.sin(a)*.108) for a in np.linspace(-1.95, 1.95, 25)]; q = [(a, b) for a, b in q if a+py < y0+.03]; q = [(y0+.012-py, q[0][1])]+q+[(y0+.012-py, q[-1][1])]
        hs_ = [circle(.0055, (-.093*math.cos(a), .093*math.sin(a)), 10) for a in np.linspace(-1.1, 1.1, 7)]
        ps.append(poly(q, .008, 'X', (s_*.084-.004, py, pz), "SteelRaw", .0015, holes=hs_)); ps += [cyl(.040, .016, (s_*.074, py, pz), 'X' if s_ > 0 else '-X', "SteelDark", .003, 28)]
        ps += [box(.012, .030, .070, (s_*.112, y0-.012, pz+c), "SteelDark", .003) for c in (-.225, .225)]+[box(.014, .020, .040, (s_*.112, y0-.030, pz+c), "Rubber", .004) for c in (-.225, .225)]
    # trapped-key interlock: solenoid bolt, link rod to the housing, key box
    ps += [box(.072, .040, .125, (.150, y0-.019, pz-.030), "PaintGrey", .005, 3)]+move(keysw((0, 0, 0), 0, True), .150, y0-.039, pz-.005)+[label(.062, .015, (.150, y0-.039, pz+.026), "INTERLOCK"), *screw((.176, y0-.039, pz-.082), .004), *screw((.124, y0-.039, pz-.082), .004), *lamp((.150, y0-.039, pz-.055), .005, "EmisRed")]
    ps += [cyl(.009, .062, (.128, y0-.018, pz-.055), '-X', "SteelRaw", .0015, 14)]
    d = [poly(rect(w, .580, ch=.012), .024, 'Y', (0, -.024, 0), "PaintGreen", .005, 3), *lip_louver(.34, .30, 9, (0, -.024, -.085), "PaintGreen"), *flat([qlatch((a, -.024, .235), .016) for a in (-.19, .19)]), pull(.16, (0, -.024, .19), .04, .007), *sign("KEEP_CLEAR", .22, (0, -.024, .125))]
    ps += move(d, 0, f, .485)
    # ------------------------------------------------ right bay: metering and protection
    cx, w = .520, .455
    d = [poly(rect(w, 1.250, ch=.012), .024, 'Y', (0, -.024, 0), "PaintGreen", .005, 3)]
    d += flat([[pmeter(.135, (-.085+.170*(i % 2), -.024, .505-.185*(i//2)), v, unit=("V", "A", "Hz", "kW")[i], top=("900", "4000", "55", "3000")[i]), label(.110, .020, (-.085+.170*(i % 2), -.024, .425-.185*(i//2)), ("LINE VOLTS", "BUS AMPS", "FREQUENCY", "LOAD")[i])] for i, v in enumerate((.77, .0, .5, .0))])
    for i in range(3):                                                              # protection relays in draw-out cases
        x = -.135+.135*i; q = [spoly(rect(.112, .190, ch=.010), .042, 'Y', (0, -.042, 0), "PlasticBlack", .004, holes=[rect(.084, .128, (0, .016), ch=.004)]), sbox(.09, .006, .134, (0, -.004, .016), "PlasticGrey", .001)]
        q += [slathe([(0, 0), (.026, 0), (.026, .010), (.022, .013), (0, .013)], (0, -.006, .036), mat="Copper" if i != 1 else "SteelRaw", n=24), multi([((0, -.0085, -.018-.008*k), (.060, .002, .0025)) for k in range(4)], "PlasticBlack"), sbox(.012, .008, .012, (.026, -.010, .068), "PaintAccent" if i == 1 else "PlasticBlack", .001), label(.084, .017, (0, -.042, -.068), ("OVERCURR", "EARTH", "UNDERVOLT")[i]), *scyl_pair(.036, -.042, -.080)]
        d += move(q, x, -.024, .085)
    d += [selector((-.135, -.024, -.105), -45, .021), label(.084, .018, (-.135, -.024, -.152), "LOCAL"), selector((-.045, -.024, -.105), 0, .021), label(.084, .018, (-.045, -.024, -.152), "SYNC"), *keysw((.045, -.024, -.105), 90, False), label(.084, .018, (.045, -.024, -.152), "BYPASS"), *pbtn((.135, -.024, -.105), .015, "PaintRed"), label(.084, .018, (.135, -.024, -.152), "TRIP")]
    d += [poly(rect(w-.12, .30, (0, -.40), ch=.045), .008, 'Y', (0, -.031, 0), "PaintGreen", .003)]+move([sheet(.115, .163, lambda u, v: .003*u*u, sign_id="poster_lockout")[k].rot(x=90) for k in ()], 0, 0, 0)
    d += flat([[box(.128, .006, .178, (.07, -.034, -.395), "SteelRaw", .0015)], sign("poster_lockout", .115, (.07, -.0365, -.395), False), label(.100, .052, (-.095, -.031, -.335), "NB-7|TYPE B 3200|TEST 02.23", "Paper", "PlasticBlack")])
    d += swing_handle((-w/2+.045, -.024, -.235), .17)+flat([hinge((w/2-.004, -.022, z), .09, .008) for z in (-.5, 0, .5)]); ps += move(d, cx, f, 1.342)
    d = [poly(rect(w, .510, ch=.012), .024, 'Y', (0, -.024, 0), "PaintGreen", .005, 3), *lip_louver(.30, .24, 8, (0, -.024, -.06), "PaintGreen"), *flat([qlatch((a, -.024, .195), .016) for a in (-.17, .17)])]; ps += move(d, cx, f, .448)
    # ------------------------------------------------ sides, back, top
    for s_ in (-1, 1):
        q = [poly(rect(.46, 1.80, ch=.02), .014, 'Y', (0, -.014, 0), "PaintGreen", .004, 3), *lip_louver(.28, .22, 7, (0, -.014, .66), "PaintGreen"), *lip_louver(.28, .22, 7, (0, -.014, -.66), "PaintGreen"), poly(rect(.34, .80, ch=.06), .008, 'Y', (0, -.021, 0), "PaintGreen", .003)]
        q += bolts([(a*.205, -.014, b) for a in (-1, 1) for b in (-.84, -.42, 0, .42, .84)], '-Y', .007); rot(q, z=90*s_); ps += move(q, s_*.760, .045, 1.06)
    q = [poly(rect(.72, 1.80, ch=.02), .010, 'Y', (0, -.010, 0), "PaintGreen", .003)]+bolts([(a*.335, -.010, b) for a in (-1, 1) for b in (-.84, -.42, 0, .42, .84)], '-Y', .007); rot(q, z=180); ps += dup(q, -.375, .285, 1.06)+dup(q, .375, .285, 1.06)
    ps.append(poly([(-.268, 2.015), (.288, 2.015), (.288, 2.075), (.250, 2.110), (-.190, 2.110), (-.268, 2.060)], 1.600, 'X', (-.800, 0, 0), "PaintDark", .007, 3))
    for x in (-.52, 0, .52): ps += [box(.40, .30, .010, (x, .055, 2.116), "PaintGreen", .003), *flat([rot(hinge((0, 0, 0), .07, .006), y=90)+[] for _ in ()]), *bolts([(x+a, .055+b, 2.121) for a in (-.17, .17) for b in (-.12, .12)], 'Z', .007), box(.12, .016, .014, (x, -.10, 2.122), "SteelRaw", .003)]
    for x in (-.70, .70):
        for y in (-.13, .225): ps += [poly(rect(.075, .09, (0, .045), ch4=(0, 0, .025, .025)), .014, 'Y', (x, y-.007, 2.108), "SteelRaw", .003, holes=[circle(.017, (0, .052), 16)]), box(.10, .05, .010, (x, y, 2.113), "SteelRaw", .003)]
    # caution tag wired to the housing, paint-marker inspection note
    q = sheet(.055, .080, lambda u, v: .004*v*v, sign_id="tag_danger", n=6); rot(q, x=90); q = move(q, 0, 0, -.060)+[sweep(fillet([(0, 0, -.022), (0, -.004, .004), (.006, .012, .018)], .005, 3), .0008, "SteelRaw", 5)]
    rot(q, x=-4, z=8); ps += move(q, .088, py-.075, pz-.105)
    return export("SM_Ctrl_Breaker", ps, col=[((0, 0, 1.06), (1.6, .56, 2.12))], meta=dict(pivot="floor centre", lever_pivot=list(PIV), lever_deg_on=12, lever_deg_off=160, lever_axis="Blender +X, swings through the front (-Y)"))
def scyl_pair(x, y, z): return [scyl(.0045, .010, (s*x, y, z), mat="Brass", n=12) for s in (-1, 1)]

def lever():
    """Bail handle: two forged arms on the outside of the mechanism housing joined by the grip. Rest pose points up (+Z) = CLOSED."""
    ps = []; a = .108
    for s in (-1, 1):
        o = [(-.030, -.036), (.030, -.036), (.040, 0), (.030, .040), (.017, .13), (.014, .44), (.020, .485), (.020, .535), (-.020, .535), (-.020, .485), (-.014, .44), (-.017, .13), (-.030, .040), (-.040, 0)]
        ps += [poly(o, .013, 'X', (s*a-.0065, 0, 0), "PaintDark", .003, 3), cyl(.034, .010, (s*(a+.0065), 0, 0), 'X' if s > 0 else '-X', "SteelRaw", .0025, 28), bolt((s*(a+.0165), 0, 0), 'X' if s > 0 else '-X', .015)]
        ps += [poly([(-.007, .15), (.007, .15), (.006, .42), (-.006, .42)], .004, 'X', (s*(a+.0065) if s > 0 else -(a+.0065)-.004, 0, 0), "PaintDark", .0015)]
        ps += [cyl(.0215, .011, (s*.088, 0, .512), 'X' if s > 0 else '-X', "SteelDark", .0025, 24)]
    ps += [cyl(.0125, 2*a+.012, (-a-.006, 0, .512), 'X', "SteelRaw", .002, 20), bolt((a+.0065, 0, .512), 'X', .010), bolt((-a-.0065, 0, .512), '-X', .010)]
    g = [(0, -.088), (.0205, -.088), (.0215, -.082)]; 
    for i in range(9): z = -.072+.018*i; g += [(.0215, z-.0065), (.0195, z-.0045), (.0195, z-.0015), (.0215, z+.0005)] if i else []
    g += [(.0215, .082), (.0205, .088), (0, .088)]; ps.append(lathe(g, (0, 0, .512), 'X', "PaintRed", .0008, 28))
    ps += [cyl(.009, 2*a, (-a, 0, .275), 'X', "SteelRaw", .0015, 16), *[cyl(.014, .008, (s*(a-.0065), 0, .275), '-X' if s > 0 else 'X', "SteelDark", .002, 18) for s in (-1, 1)]]
    return export("SM_Ctrl_BreakerLever", ps, col=None, meta=dict(pivot="lever pivot axis (X)", attach=list(PIV)))

# ====================================================================== relay racks
def sub_cards(w, h, n, miss=(), out=()):
    """Card frame: rails and n plug-in cards with ejectors, test points and lamps. miss: empty slots, out: half withdrawn cards."""
    ps = [sbox(w, .02, .010, (0, -.004, s*(h/2-.005)), "SteelRaw", .0015) for s in (-1, 1)]+[box(w, .004, h-.02, (0, .20, 0), "PaintDark", 0)]; p = w/n
    for i in range(n):
        x = -w/2+p*(i+.5); k = i % 5
        if i in miss: ps += [multi([((x, .10, s*(h/2-.012)), (.004, .20, .004)) for s in (-1, 1)], "PlasticGrey"), sbox(.012, .012, h*.55, (x, .19, 0), "PlasticBlack", .001), multi([((x, .183, -h*.24+h*.024*j), (.006, .002, h*.010)) for j in range(20)], "Brass")]; continue
        c = [sbox(p-.0018, .0025, h-.024, (0, -.0045, 0), "PlasticGrey" if k != 2 else "SteelRaw", .0006), sbox(p*.52, .014, .012, (0, -.012, h/2-.021), "PaintAccent" if k == 3 else "PlasticBlack", .002), sbox(p*.52, .014, .012, (0, -.012, -h/2+.021), "PaintAccent" if k == 3 else "PlasticBlack", .002)]
        c += lamp((0, -.0055, h/2-.040), .0025, _rng_choice(("EmisGreen", "EmisGreen", "Lens", "EmisAmber", "Lens")))+[label(p*.80, .011, (0, -.0055, h/2-.055), f"{n//4}{chr(65+i)}")]
        c += [multi([((0, -.0062, h*.10-.012*j), (p*.34, .001, .0055)) for j in range(4 if k != 2 else 0)], "PlasticBlack")] if k != 2 else [scyl(.0045, .006, (0, -.0055, h*.06-.018*j), mat=("PaintAccent", "PlasticBlack", "SteelRaw")[j], n=10) for j in range(3)]
        if i in out: c += [box(.0016, .19, h-.030, (0, .095, 0), "PaintGreen", 0, slice=9), *[sbox(.007, .022*R(.6, 1.3), .012*R(.7, 1.4), (.0042, R(.03, .17), R(-.35, .35)*h), _rng_choice(("PlasticBlack", "PlasticBlack", "PaintAccent", "SteelRaw")), .0006) for _ in range(16)]]; c = move(c, 0, -.105, 0)
        ps += move(c, x, 0, 0)
    return ps
def sub_relays(w, h, nx, ny):
    """Plug-in relay cans with spring clips on a black base plate."""
    ps = [box(w, .006, h, (0, .002, 0), "PlasticBlack", .001)]; a, b = w/nx, h/ny
    for i in range(nx):
        for j in range(ny):
            if R(0, 1) < .06: ps.append(move([sbox(a*.7, .010, b*.8, (0, -.006, 0), "PlasticBlack", .001), multi([((q*.006, -.0115, r*.008), (.0022, .001, .0045)) for q in (-1, 1) for r in (-1, 0, 1)], "Brass")], -w/2+a*(i+.5), 0, -h/2+b*(j+.5))); continue
            ps += move([sbox(a*.74, .044, b*.76, (0, -.024, 0), "PlasticGrey" if (i+j) % 5 else "Lens", .002), multi([((0, -.0465, b*.30), (a*.52, .001, .0025)), ((0, -.0465, b*.20), (a*.36, .001, .0018)), ((0, -.0468, -b*.40), (a*.16, .0025, b*.12))], "PlasticBlack")], -w/2+a*(i+.5), 0, -h/2+b*(j+.5))
    return ps
def panel19(w, h, mat="PaintGrey"): return [poly(rect(w, h-.003, ch=.0), .004, 'Y', (0, -.004, 0), mat, .001)]+flat([screw((a*(w/2-.012), -.004, b*(h/2-.012) if h > .06 else 0), .0045) for a in (-1, 1) for b in ((-1, 1) if h > .06 else (0,))])
def rack_shell():
    ps = [box(.78, .56, .08, (0, .01, .045), "PlasticBlack", .003)]+[box(.06, .06, .03, (x, y, .015), "SteelDark", .004) for x in (-.34, .34) for y in (-.23, .25)]
    ps.append(cut(box(.780, .540, 1.980, (0, .020, 1.075), "PaintGreen", .005, 3), box(.640, .40, 1.760, (0, -.10, 1.080), bv=0)))
    ps += [box(.036, .012, 1.76, (s*.302, -.200, 1.08), "SteelRaw", .002) for s in (-1, 1)]+[multi([((s*.302, -.2065, .22+.0445*i), (.009, .002, .009)) for i in range(39)], "PlasticBlack") for s in (-1, 1)]
    ps.append(poly([(-.262, 2.065), (.292, 2.065), (.292, 2.090), (.26, 2.112), (-.225, 2.112), (-.262, 2.090)], .800, 'X', (-.400, 0, 0), "PaintDark", .005, 3))
    ps += lip_louver(.52, .05, 2, (0, -.262, 2.087), "PaintGreen")[:0]
    for s in (-1, 1):
        q = [poly(rect(.42, 1.70, ch=.03), .007, 'Y', (0, -.007, 0), "PaintGreen", .003), *lip_louver(.26, .15, 5, (0, -.007, .70), "PaintGreen"), *lip_louver(.26, .15, 5, (0, -.007, -.70), "PaintGreen")]; rot(q, z=90*s); ps += move(q, s*.389, .02, 1.08)
    q = [poly(rect(.70, 1.84, ch=.02), .008, 'Y', (0, -.008, 0), "PaintGreen", .003), *flat([qlatch((a, -.008, b)) for a in (-.32, .32) for b in (-.85, 0, .85)])]; rot(q, z=180); ps += move(q, 0, .289, 1.08)
    return ps
def rack_door():
    """Door in its own space: hinge axis at x = 0, leaf runs to +X, front faces -Y."""
    w = .756; c = w/2; q = [poly(rect(w, 1.920, ch=.010), .022, 'Y', (c, -.022, 0), "PaintGreen", .005, 3, holes=[rect(.520, .990, (0, .330), ch=.035)])]
    q += [poly(rect(.590, 1.060, (0, .330), ch=.048), .010, 'Y', (c, -.032, 0), "PaintDark", .003, 3, holes=[rect(.514, .984, (0, .330), ch=.033)])]+bolts([(c+a*.276, -.032, .330+b) for a in (-1, 1) for b in (-.40, -.13, .13, .40)], '-Y', .006)
    q += [multi([((c-.26+.026*i, -.010, .330), (.0025, .0025, .99)) for i in range(1, 20)], "SteelRaw"), multi([((c, -.0125, .330-.495+.026*i), (.52, .0025, .0025)) for i in range(1, 38)], "SteelRaw")]
    q += [poly(rect(.590, .52, (0, -.560), ch=.045), .007, 'Y', (c, -.028, 0), "PaintGreen", .003), *lip_louver(.40, .18, 6, (c, -.028, -.660), "PaintGreen"), label(.17, .044, (c-.17, -.028, -.375), "RELAY RACK R-2|C-01 INTERLOCKS", "Paper", "PlasticBlack"), *sign("w_electric", .075, (c+.16, -.028, -.400)), *swing_handle((w-.040, -.022, -.10), .17)]
    return q+flat([hinge((.002, -.012, z), .10, .008) for z in (-.75, 0, .75)])
def rack_guts(opened):
    """Equipment from the top: fan tray, two card frames, relay field, test-jack strip, power supply, terminal field."""
    ps = []; w = .570; y = -.206; z = 1.945
    def put(h, parts):
        nonlocal z
        r = move(parts, 0, y, z-h/2); z -= h+.002; ps.extend(flat(r))
    put(.088, panel19(.64, .088)+flat([[scyl(.032, .003, (x, -.004, 0), mat="PlasticBlack", n=28), slathe([(.031, .003), (.036, .003), (.036, .008), (.031, .008), (.031, .003)], (x, -.001, 0), mat="SteelRaw", n=28), *[slathe([(r-.0012, .006), (r+.0012, .006), (r+.0012, .009), (r-.0012, .009), (r-.0012, .006)], (x, 0, 0), mat="SteelRaw", bv=0, n=24) for r in (.010, .020)], multi([((x, -.008, 0), (.066, .002, .002)), ((x, -.008, 0), (.002, .002, .066))], "SteelRaw")] for x in (-.20, -.10, .10, .20)])+lamp((0, -.004, 0), .004, "EmisGreen"))
    put(.265, sub_cards(w, .262, 16, miss=(5, 11) if opened else (12,), out=(8,) if opened else ()))
    put(.044, panel19(.64, .044)+[label(.17, .022, (-.17, -.004, 0), "C-01  LOGIC"), label(.17, .022, (.13, -.004, 0), "P-100  TRIPS", "Paper", "PlasticBlack")])
    put(.265, sub_cards(w, .262, 12, miss=(3,) if opened else ()))
    put(.300, sub_relays(w, .290, 11, 5))
    jk = [multi([((-.26+.0208*i, -.0045, -.022+.022*j), (.008, .002, .008)) for i in range(26) for j in range(3)], "PlasticBlack")]
    for a, b, m, sg in ((-7, 3, "PaintAccent", .07), (1, 9, "PlasticBlack", .10), (4, 6, "PaintBlue", .045)):
        jk += [cable((.0208*a, -.020, .0), (.0208*b, -.020, -.022), sg, .0022, m, sides=6), *[scyl(.0036, .020, (.0208*k, -.003, zz), mat=m, n=10) for k, zz in ((a, 0), (b, -.022))]]
    put(.088, panel19(.64, .088)+jk)
    ps_ = panel19(.64, .178)+[pmeter(.095, (-.21, -.004, .02), .48, unit="V", top="50"), pmeter(.095, (-.10, -.004, .02), .66, unit="A", top="60"), label(.092, .018, (-.21, -.004, -.054), "24 V BUS"), label(.092, .018, (-.10, -.004, -.054), "LOAD"), toggle((.02, -.004, .0), True), *lamp((.02, -.004, .045), .005, "EmisGreen"), label(.064, .017, (.02, -.004, -.042), "SUPPLY"), *vents(.16, .10, 7, (.17, -.004, 0)), pull(.12, (-.285, -.004, 0), .03, .005, True), pull(.12, (.285, -.004, 0), .03, .005, True)]
    put(.178, ps_)
    # terminal field: DIN rails with numbered blocks and a wiring comb of real conductors
    h = z-.215; tb = [box(.62, .004, h, (0, .06, 0), "SteelGalv", .001)]
    for k in range(2):
        zr = h*.22-k*h*.46; tb += [box(.56, .012, .035, (0, .050, zr), "SteelRaw", .001)]
        for i in range(34):
            m = "PaintAccent" if i in (9, 22) else ("PaintGreen" if i == 33 else "PlasticGrey"); tb.append(sbox(.0145, .036, .050, (-.264+.016*i, .028, zr), m, .001))
        tb += [multi([((-.264+.016*i, .0095, zr+s*.015), (.007, .002, .007)) for i in range(34) for s in (-1, 1)], "SteelRaw")]
        for i in range(34):
            if R(0, 1) < .72: a = -.264+.016*i; e = zr-h*.20; tb.append(sweep(fillet([(a, .024, zr-.022), (a, .010, zr-.040), (a+R(-.004, .004), .030, e)], .012, 3), .0017, _rng_choice(LOOM), 5))
        tb.append(box(.60, .040, .030, (0, .030, zr-h*.20-.018), "PlasticGrey", .002))
    ps += move(tb, 0, y, .215+h/2)
    if opened:                                                                      # looms pulled out of the wiring channel, card cable hanging
        ps += loom([(-.27, y+.02, .50), (-.31, y-.05, .47), (-.32, y-.10, .30), (-.29, y-.15, .10), (-.18, y-.21, .024), (.02, y-.25, .020)], 13, .0042, ties=.11)
        ps += loom([(.10, y+.01, 1.60), (.13, y-.07, 1.52), (.17, y-.09, 1.30), (.22, y-.06, 1.02), (.25, y-.03, .84), (.27, y+.01, .76)], 7, .0032, ties=.12)
        for i in range(9):
            b_ = y-.25+R(-.012, .012); e_ = Vector((.02+R(.05, .15), b_+R(-.09, .07), .0035)); ps.append(sweep(curve([(-.01, b_, .012+R(0, .014)), (.03, b_, .013+R(0, .02)), (.02+R(.03, .05), (b_+e_.y)/2, .008+R(0, .012)), e_], 4), .0026, _rng_choice(LOOM), 6)); ps += orient(scyl(.0024, .012, (0, 0, 0), 'Z', "Brass", n=8), e_, (R(.6, 1), R(-.6, .6), 0))
    return ps
def rack(opened=False):
    ps = rack_shell()+rack_guts(opened); d = rack_door()
    if opened:                                                                      # inside of the door: seal, stiffeners, latch rods, drawing pocket
        rp = [(.030, .008, -.935), (.726, .008, -.935), (.726, .008, .935), (.030, .008, .935), (.030, .008, -.935)]; d.append(sweep(fillet(rp, .02, 3), .0065, "Rubber", 8))
        d += [box(.60, .020, .040, (.378, .010, z), "PaintGreen", .003) for z in (-.24, -.86)]+[box(.035, .018, 1.80, (.075, .009, 0), "PaintGreen", .003)]
        d += [sweep([(.695, .016, -.90), (.695, .016, .90)], .0055, "SteelRaw", 8), box(.040, .016, .07, (.695, .010, -.10), "SteelRaw", .003), *[box(.030, .018, .020, (.695, .010, z), "SteelDark", .003) for z in (-.70, -.35, .35, .70)], *[scyl(.010, .012, (.695, .010, z), 'Y', "PlasticBlack") for z in (-.90, .90)]]
        k = [spoly([(0, -.15), (.045, -.13), (.060, .075), (.057, .075), (.042, -.127), (0, -.147)], .27, 'X', (.265, 0, -.545), "PaintGreen", .0008), *[spoly([(0, -.15), (.045, -.13), (.060, .075), (0, .075)], .0015, 'X', (x, 0, -.545), "PaintGreen", 0) for x in (.265, .5335)]]
        for i, (a, h) in enumerate(((-1.5, .010), (2.0, -.012), (-3.5, .028))): q = sheet(.210, .297, lambda u, v: .003*u*u+.004*v, sign_id="sheet_log" if i == 0 else None); rot(q, x=90, z=180); rot(q, y=a); k += move(q, .40, .036-.012*i, -.525+h)
        d += k
    if opened: rot(d, z=-118)
    ps += move(d, -.378, -.254 if not opened else -.262, 1.080)
    c = [((0, .02, 1.05), (.80, .56, 2.1))]
    if opened: a = math.radians(-118); c.append(((-.378+.378*math.cos(a), -.262+.378*math.sin(a), 1.08), (.76, .05, 1.92), (0, 0, -118)))
    return export("SM_Ctrl_RackOpen" if opened else "SM_Ctrl_Rack", ps, col=c, meta=dict(pivot="floor centre"))

# ====================================================================== console end module (printer / chart recorder)
def console_end():
    W = 1.2; ps = console_body(W, (-.20, .53)); ps += drawer_ped(-.530, -.20)
    # left half of the bed: strip-chart recorder drawn out of its case; right half: start panel for the logger
    p = [poly(rect(.50, .395, ch=.008), .013, 'Y', (0, -.013, 0), "PaintGreen", .0025, 3, holes=[rect(.330, .235, (-.02, .045), ch=.006)])]+flat([screw((a*.234, -.013, b*.180), .0055) for a in (-1, 1) for b in (-1, 1)])
    p += [poly(rect(.375, .280, (-.02, .045), ch=.012), .020, 'Y', (0, -.030, 0), "PlasticBlack", .004, 3, holes=[rect(.318, .223, (-.02, .045), ch=.005)]), box(.33, .004, .235, (-.02, .012, .045), "PlasticBlack", 0)]
    ch = [(-.004, .112), (-.010, .100), (-.0135, .06), (-.0135, -.05), (-.009, -.085), (.004, -.108), (.006, -.108), (-.007, -.084), (-.0115, -.05), (-.0115, .06), (-.008, .100), (-.002, .112)]
    p += [_raw(("cht",), lambda: poly(ch, .255, 'X', (-.1275, 0, 0), "Paper", 0), "Paper").move(-.045, 0, .045), cyl(.011, .28, (-.185, .002, .150), 'X', "SteelRaw", .001, 16), cyl(.011, .28, (-.185, .002, -.062), 'X', "SteelRaw", .001, 16)]
    rgx = [(-.16+.0100*i, z) for i in range(24) for z in (0,)]
    p += [multi([((-.045-.12+.024*i, -.0137, .045), (.0006, .0006, .108)) for i in range(11)]+[((-.045, -.0137, .045-.05+.0125*j), (.24, .0006, .0006)) for j in range(9)], "PaintGreen")]
    for k, (m, bx) in enumerate((("PaintRed", -.10), ("PaintBlue", -.02))):
        tr = [(bx+.022*math.sin(i*.9+k)+.010*math.sin(i*2.3+1), -.0140, .045+.054-.0052*i) for i in range(21)]; p.append(sweep([Vector(t) for t in tr], .0011, m, 6)); x, _, z = tr[0]; p += [sbox(.012, .008, .016, (x, -.020, z+.008), m, .001), sbox(.002, .004, .05, (x, -.019, z+.036), "SteelRaw", 0)]
    p += [box(.30, .006, .008, (-.02, -.022, .045+.066), "SteelRaw", .001), *[slathe([(0, 0), (.012, 0), (.012, .012), (.010, .014), (0, .014)], (.125, .010, .045+.05-.045*i), mat="PlasticBlack") for i in range(3)], *[toggle((-.185+.050*i, -.013, -.120), i != 2) for i in range(4)], *[label(.047, .016, (-.185+.050*i, -.013, -.158), ("CHART", "FAST", "MARK", "ZERO")[i]) for i in range(4)], *lamp((.05, -.013, -.115), .006, "EmisAmber"), *pbtn((.10, -.013, -.115), .012, "PlasticBlack"), *pbtn((.15, -.013, -.115), .012, "PaintAccent"), label(.115, .016, (.115, -.013, -.158), "PRINT   FEED")]
    ps += slope(p, -.275, -.030)
    p = [poly(rect(.52, .395, ch=.008), .013, 'Y', (0, -.013, 0), "PaintGreen", .0025, 3)]+flat([screw((a*.244, -.013, b*.180), .0055) for a in (-1, 1) for b in (-1, 1)])
    ps += slope(p, .260, -.030)
    # wide-carriage line printer standing on the bed: case, platen, tractor feed, fan-fold paper falling behind
    cx = .260; pr = [poly([(.02, .905), (.445, 1.066), (.445, 1.150), (.380, 1.205), (.265, 1.215), (.235, 1.160), (.110, 1.130), (.020, 1.040)], .46, 'X', (cx-.23, 0, 0), "PlasticGrey", .008, 3, holes=[])]
    pr = [cut(pr[0], box(.40, .10, .10, (cx, .185, 1.17), bv=0))]
    pr += [cyl(.022, .43, (cx-.215, .192, 1.146), 'X', "Rubber", .002, 28), *[cyl(.017, .020, (cx+s*.232, .192, 1.146), 'X' if s > 0 else '-X', "PlasticBlack", .003, 24) for s in (-1, 1)], cyl(.005, .40, (cx-.20, .150, 1.152), 'X', "SteelRaw", 0, 12), box(.052, .045, .035, (cx-.07, .150, 1.160), "PlasticBlack", .004), *[sbox(.018, .030, .030, (cx+s*.165, .205, 1.176), "PlasticBlack", .003) for s in (-1, 1)]]
    path = [(.172, 1.150), (.168, 1.175), (.180, 1.215), (.215, 1.262), (.270, 1.285), (.335, 1.262), (.400, 1.215), (.452, 1.135), (.468, 1.04)]; C = curve([(0, a, b) for a, b in path], 6); L = [(v.y, v.z) for v in C]
    nr = [(-(L[min(i+1, len(L)-1)][1]-L[max(i-1, 0)][1]), L[min(i+1, len(L)-1)][0]-L[max(i-1, 0)][0]) for i in range(len(L))]; T = [(a+n[0]/math.hypot(*n)*.0008, b+n[1]/math.hypot(*n)*.0008) for (a, b), n in zip(L, nr)]
    def ribbon(o, x0, x1, mat):
        bm = bmesh.new(); A = [[bm.verts.new((x, a, b)) for a, b in o] for x in (x0, x1)]; n = len(o)
        for i in range(n): bm.faces.new((A[0][i], A[0][(i+1) % n], A[1][(i+1) % n], A[1][i]))
        for i in range(n//2-1):
            for q in A: bm.faces.new((q[i], q[i+1], q[n-2-i], q[n-1-i]))
        return Part(hs._me(bm), mat, 0, raw=True, smooth=181)
    pr.append(ribbon(L+T[::-1], cx-.170, cx+.170, "Paper"))
    # printed rows and sprocket holes follow the sheet
    it = []
    for i in range(3, len(L)-14, 1):
        a, b = L[i]; n = nr[i]; l = math.hypot(*n); 
        x = cx-.135+(.02 if i % 7 > 3 else 0); end = cx+(.13 if i % 7 != 3 else -.06)
        if i % 11 == 5: continue
        while x < end:
            q = R(.006, .026); it.append(((min(x+q/2, cx+.135), a-n[0]/l*-.0012, b-n[1]/l*-.0012), (q*.9, .0012, .0022))); x += q+R(.006, .03)
    pr.append(multi(it, "PlasticBlack"))
    pr += [lip_louver(.20, .05, 3, (0, 0, 0))[0:0], label(.110, .017, (cx-.14, .0195, .985), "LINE PRINTER"), *lamp((cx+.13, .0195, .985), .004, "EmisGreen"), *lamp((cx+.155, .0195, .985), .004, "EmisRed"), *[sbox(.022, .010, .014, (cx+.02+.028*i, .018, .985), ("PlasticBlack", "PlasticBlack", "PaintAccent")[i], .002) for i in range(3)]]
    ps += pr
    # receiving basket on the rear face with the folded stack
    st = [sbox(.34, .0016, .20, (cx, .455+0*i, .60), "Paper", 0) for i in range(0)]; bk = []
    for i in range(16): bk.append(sbox(.342, .034+R(-.001, .001), .0013, (cx+R(-.0015, .0015), .470, .640+.0036*i), "Paper", 0, rot=(R(-3, 3), 0, 0)))
    bk += [sweep(fillet([(cx-.18, .432, .76), (cx-.18, .432, .630), (cx-.18, .494, .630), (cx-.18, .494, .70), (cx+.18, .494, .70), (cx+.18, .494, .630), (cx+.18, .432, .630), (cx+.18, .432, .76)], .01, 3), .003, "SteelRaw", 8), *[sweep([(cx+a, .432, .630), (cx+a, .494, .630)], .0022, "SteelRaw", 6) for a in (-.12, -.06, 0, .06, .12)]]
    ps += bk+[ribbon([(.468, 1.045), (.474, .90), (.478, .78), (.470, .700), (.4708, .700), (.4788, .78), (.4748, .90), (.4688, 1.045)], cx-.170, cx+.170, "Paper")]
    ps += loom([(-.12, -.03, .572), (.15, -.05, .575), (.45, -.04, .572)], 7, .005, ties=.16)
    return export("SM_Ctrl_ConsoleEnd", ps, col=[((0, .20, .52), (1.2, .56, 1.04)), ((0, -.27, .735), (1.2, .46, .08)), ((-.365, -.14, .35), (.36, .34, .70)), ((cx, .23, 1.10), (.48, .42, .30))], meta=dict(pivot="floor centre", desk_z=.748))

# ====================================================================== operator chair
def chair():
    ps = [cyl(.040, .055, (0, 0, .072), 'Z', "SteelRaw", .005, 28, r2=.034)]
    for i in range(5):                                                              # cast five-star base
        l = [loft([(-.026, -.022), (.026, -.022), (.026, .014), (.016, .024), (-.016, .024), (-.026, .014)], [(-.017, -.010), (.017, -.010), (.017, .008), (.011, .013), (-.011, .013), (-.017, .008)], .262, (0, .025, .100), "SteelRaw", .004, 3, off=(0, -.026))]
        l += [cyl(.017, .026, (0, .278, .062), 'Z', "SteelRaw", .004, 20), box(.020, .10, .005, (0, .20, .0965), "PlasticBlack", .002, rot=None).rot(x=-5.7, about=(0, .20, .0965))]; c = castor((0, 0, 0)); rot(c, z=R(0, 360)); l += move(c, 0, .278, 0); ps += rot(l, z=90-18+72*i)
    ps += [cyl(.030, .085, (0, 0, .125), 'Z', "PlasticBlack", .003, 28), cyl(.026, .080, (0, 0, .205), 'Z', "PlasticBlack", .003, 28), cyl(.0225, .070, (0, 0, .280), 'Z', "PlasticBlack", .003, 28), cyl(.014, .07, (0, 0, .345), 'Z', "SteelRaw", .001, 20)]
    ps += [poly([(-.13, .400), (.10, .400), (.13, .425), (.13, .448), (-.13, .448)], .13, 'X', (-.065, 0, 0), "PaintDark", .005, 3), cyl(.024, .055, (0, -.10, .357), 'Z', "PlasticBlack", .004, 12), cyl(.006, .02, (0, -.10, .40), 'Z', "SteelRaw", 0, 10)]
    ps += [sweep(fillet([(.05, .02, .425), (.215, .02, .425), (.245, .02, .412)], .02), .0055, "SteelRaw", 8), box(.055, .022, .010, (.262, .02, .407), "PlasticBlack", .004, 3)]
    ps += [box(.045, .40, .018, (s*.115, 0, .452), "SteelDark", .003) for s in (-1, 1)]+[bolt((s*.115, y, .443), '-Z', .007) for s in (-1, 1) for y in (-.16, .16)]
    # seat: moulded shell and a flattened, creased cushion with piping
    ps += [pad(.500, .490, .040, .018, -.004, "PlasticBlack", (0, 0, .478), wr=0, cuts=10), *[pad(.505-.006*(i == 2), .170, .088-(0, .010, .004)[i], .040, .010, "Fabric", (0, -.163+.163*i, .528-(0, .006, .001)[i]), dent=(.004, .012, .008)[i], wr=.0035, cuts=15) for i in range(3)]]
    pr = [(.243*math.copysign(abs(math.cos(a))**.42, math.cos(a)), .238*math.copysign(abs(math.sin(a))**.42, math.sin(a)), .5155+.0015*math.sin(5*a)) for a in np.linspace(0, 2*math.pi, 73)]; ps.append(sweep(pr, .0055, "Rubber", 8, caps=False))
    # back: spring-steel upright, shell and lumbar cushion, leaning 11 degrees
    up = [(.09, .440), (.225, .440), (.262, .470), (.292, .62), (.318, .80), (.311, .80), (.284, .62), (.255, .476), (.222, .448), (.09, .448)]; ps.append(poly(up, .070, 'X', (-.035, 0, 0), "PaintDark", .0025, 2, slice=.06))
    ps += [box(.012, .10, .012, (s*.020, .30, .62), "SteelDark", .002).rot(x=80, about=(s*.020, .30, .62)) for s in (-1, 1)]+[cyl(.018, .035, (0, .322, .70), 'Y', "PlasticBlack", .003, 10)]
    b = [pad(.430, .400, .030, .014, 0, "PlasticBlack", (0, 0, -.034), wr=0, cuts=10), *[pad(.435, .140, .070, .032, .009, "Fabric", (0, -.1335+.1335*i, 0), dent=(.002, .008, .004)[i], wr=.003, cuts=14) for i in range(3)]]
    pr = [(.210*math.copysign(abs(math.cos(a))**.45, math.cos(a)), .195*math.copysign(abs(math.sin(a))**.45, math.sin(a)), -.014) for a in np.linspace(0, 2*math.pi, 65)]; b.append(sweep(pr, .005, "Rubber", 8, caps=False))
    rot(b, x=90-9); ps += move(b, 0, .262, .800)
    # arms: left complete, right pad lost - bare bracket with two empty screw holes
    for s_ in (-1, 1):
        q = fillet([(s_*.10, .045, .455), (s_*.285, .045, .455), (s_*.300, .055, .700), (s_*.300, .115, .716), (s_*.300, -.120, .716)][:3], .05); ps.append(sweep(q, .0115, "SteelRaw", 14))
        ps += [box(.050, .215, .006, (s_*.300, .01, .704), "SteelDark", .002)]+[box(.03, .05, .006, (s_*.12, .045, .4665), "SteelRaw", .002)]
        if s_ < 0: ps += [pad(.066, .285, .034, .014, .004, "PlasticBlack", (s_*.300, 0, .724), wr=.0008, cuts=10)]
        else: ps += [scyl(.0045, .002, (s_*.300, y, .707), 'Z', "PlasticBlack", 0) for y in (-.06, .08)]+[pad(.050, .040, .010, .004, 0, "PlasticBlack", (s_*.300, -.082, .711), wr=.002, cuts=5)]
    return export("SM_Ctrl_Chair", ps, col=[((0, 0, .28), (.52, .52, .56)), ((0, .28, .80), (.44, .12, .46))], meta=dict(pivot="floor centre", note="sitter faces -Y"))

# ====================================================================== mimic board
def track(pts, w, mat, y=-.004, t=.0075):
    """Raised flow line with mitred corners."""
    P = [Vector((a, b)) for a, b in pts]; L, Rr = [], []
    for i, p in enumerate(P):
        d0 = (P[i]-P[i-1]).normalized() if i else (P[1]-P[0]).normalized(); d1 = (P[i+1]-P[i]).normalized() if i < len(P)-1 else d0
        n0, n1 = Vector((-d0.y, d0.x)), Vector((-d1.y, d1.x)); m = (n0+n1).normalized(); k = w/2/max(.3, m.dot(n0)); L.append(p+m*k); Rr.append(p-m*k)
    return spoly([tuple(v) for v in L]+[tuple(v) for v in Rr[::-1]], t, 'Y', (0, y-t, 0), mat, .0012)
def arrow(x, z, ang, s=.018, y=-.0115, mat="Paper"): return spoly([(-s*.5, -s*.45), (s*.5, -s*.45), (0, s*.55)], .003, 'Y', (0, -.003, 0), mat, .0004).rot(y=ang).move(x, y, z)
SEGS = {'0': "abcdef", '1': "bc", '2': "abged", '3': "abgcd", '4': "fgbc", '5': "afgcd", '6': "afgedc", '7': "abc", '8': "abcdefg", '9': "abcdfg", '-': "g", ' ': ""}
def digits(txt, h, at, mat="EmisAmber", frame=True):
    """Seven-segment readout in a black window."""
    w = h*.55; t = h*.13; adv = h*.78; it = []; n = sum(c != '.' for c in txt); W = adv*n; x = -W/2+adv/2
    for c in txt:
        if c == '.': it.append(((x-adv/2, 0, -h/2+t/2), (t, .002, t))); continue
        for g in SEGS[c]:
            cx, cz, a, b = {'a': (0, h/2-t/2, w-t*1.2, t), 'g': (0, 0, w-t*1.2, t), 'd': (0, -h/2+t/2, w-t*1.2, t), 'f': (-w/2+t/2, h/4, t, h/2-t*.9), 'b': (w/2-t/2, h/4, t, h/2-t*.9), 'e': (-w/2+t/2, -h/4, t, h/2-t*.9), 'c': (w/2-t/2, -h/4, t, h/2-t*.9)}[g]; it.append(((x+cx, 0, cz), (a, .002, b)))
        x += adv
    ps = [multi(it, mat, (0, -.0055, 0))]
    if frame: ps += [sbox(W+h*.5, .005, h*1.6, (0, -.0025, 0), "PlasticBlack", .001), spoly(rect(W+h*.8, h*1.95, ch=h*.12), .012, 'Y', (0, -.012, 0), "PlasticBlack", .0016, holes=[rect(W+h*.4, h*1.5)])]
    return move(ps, *at)
def inset(ui, w, h, at):
    """Screen set behind a bolted steel bezel."""
    return move([poly(rect(w+.060, h+.060, ch=.016), .026, 'Y', (0, -.026, 0), "PaintDark", .004, 3, holes=[rect(w, h, ch=.006)]), hs._quad(w+.002, h+.002, (.877, .002, .998, .123), "Screen", (0, -.008, 0)) if ui == "mains" else screen(w+.002, h+.002, (0, -.008, 0), ui), *flat([screw((a*(w/2+.017), -.026, b*(h/2+.017)), .0045) for a in (-1, 1) for b in (-1, 1)])], *at)
def mvalve(x, z, vert=False, m="EmisGreen"):
    v = [spoly([(-.030, -.020), (0, 0), (-.030, .020)], .012, 'Y', (0, -.012, 0), "SteelRaw", .0012), spoly([(.030, -.020), (.030, .020), (0, 0)], .012, 'Y', (0, -.012, 0), "SteelRaw", .0012), *lamp((0, -.006, 0), .0065, m)]
    if vert: rot(v, y=90)
    return move(v, x, -.004, z)
def mpump(x, z, state, name):
    q = [slathe([(0, 0), (.046, 0), (.046, .010), (.043, .013), (.038, .013), (.036, .008), (0, .008)], mat="SteelRaw", n=36), spoly([(-.016, -.024), (-.016, .024), (.027, 0)], .004, 'Y', (0, -.0125, 0), "Paper", .0006), *lamp((0, -.008, .062), .007, state)]
    return move(q, x, -.004, z)+sign(name, .118, (x, -.004, z-.070))
def mimic(on=False):
    ps = [box(2.44, .07, 1.54, (0, -.035, 0), "PaintDark", .004)]; W, H = 2.5, 1.6; fw, fh, fc = 2.322, 1.242, .045
    ps.append(poly(rect(W, H, ch=.055), .060, 'Y', (0, -.115, 0), "PaintDark", .007, 3, holes=[rect(2.340, 1.260, (0, fc), ch=.018), rect(2.340, .150, (0, -.690), ch=.012)]))
    for s in (-1, 1): ps += [poly(rect(.026, .50, ch=.006), .010, 'Y', (s*1.210, -.125, z), "PaintGrey", .002) for z in (-.33, .42)]+bolts([(s*1.210, -.125, z+a) for z in (-.33, .42) for a in (-.21, 0, .21)], '-Y', .008)
    for x in (-.95, .95): ps += [box(.12, .05, .045, (x, -.025, .792), "SteelRaw", .004)]
    y0 = -.076                                                                      # tile seat plane
    hole = [(-.700, -.170, .430, .330), (.860, .390, .470, .355)]; nx, ny = 46, 25; a, b = fw/nx, fh/ny
    def skip(i, j): x, z = -fw/2+a*(i+.5), fc-fh/2+b*(j+.5); return (i, j) in ((36, 4), (37, 4), (37, 3), (21, 21)) or any(abs(x-hx) < w/2-a*.45 and abs(z-hz) < h/2-b*.45 for hx, hz, w, h in hole)
    ps.append(tiles(fw, fh, nx, ny, .0016, .004, (0, y0, fc), "PaintGrey", skip))
    B = []
    # flow lines: green = brine, ochre = heat, blue = coolant
    G, O, C = "PaintGreen", "PaintAccent", "PaintBlue"
    B += [track([(-1.020, -.400), (-1.020, .200), (-.960, .260), (-.395, .260)], .026, G), track([(-.280, -.270), (-.280, -.410), (-.240, -.450), (.010, -.450), (.050, -.410), (.050, -.130)], .026, G)]
    B += [track([(.063, z), (.214, z)], .020, G) for z in (-.140, -.310)]+[track([(.306, z), (.447, z)], .020, G) for z in (-.140, -.310, -.480)]+[track([(.050, -.440), (.090, -.480), (.214, -.480)], .020, G)]
    B += [track([(.460, -.480), (.460, -.130)], .026, G), track([(.473, -.310), (.668, -.310)], .026, G), track([(.892, -.310), (1.030, -.310), (1.070, -.270), (1.070, .060), (1.030, .100), (.560, .100)], .026, G)]
    B += [track([(-.280, .470), (-.280, .560), (-.240, .600), (.120, .600), (.160, .560), (.160, .440)], .020, O), track([(.160, .300), (.160, .140), (.200, .100), (.420, .100)], .020, O)]
    B += [track([(1.100, -.520), (.860, -.520), (.820, -.480), (.820, -.392)], .018, C), track([(.740, -.392), (.740, -.480), (.700, -.520), (.580, -.520)], .018, C)]
    B += [arrow(-1.020, .02, 0), arrow(-.85, .260, 90), arrow(-.12, -.450, 90), arrow(.460, -.230, 0), arrow(.555, -.310, 90), arrow(1.070, -.10, 0), arrow(.84, .100, 270), arrow(-.06, .600, 90), arrow(.160, .20, 180), arrow(1.00, -.520, 270, .014), arrow(.62, -.520, 270, .014)]
    # wellhead, column, condenser, exchanger, sample point
    B += [spoly([(-.055, 0), (.055, 0), (.040, .045), (.020, .060), (-.020, .060), (-.040, .045)], .014, 'Y', (-1.020, -.018, -.460), "SteelRaw", .002), *lamp((-1.020, -.018, -.432), .007, "EmisGreen")]
    col = [(-.055, -.360), (.055, -.360), (.075, -.300), (.105, -.250), (.105, .230), (.080, .290), (.080, .330), (.050, .360), (-.050, .360), (-.080, .330), (-.080, .290), (-.105, .230), (-.105, -.250), (-.075, -.300)]
    B += [spoly(col, .016, 'Y', (-.280, -.020, .100), "SteelRaw", .003), spoly([(a_*.86, b_*.93) for a_, b_ in col], .006, 'Y', (-.280, -.025, .100), "PaintDark", .0015)]
    B += [spoly(rect(.110, .014, ch=.003), .006, 'Y', (-.306, -.030, .100-.21+.052*i), "SteelRaw", .001) for i in range(9)]+[sbox(.030, .004, .470, (-.215, -.0265, .10), "PlasticBlack", .001), multi([((-.215, -.030, .10-.214+.0225*i), (.018, .004, .015)) for i in range(13)], "EmisGreen"), multi([((-.215, -.030, .10-.214+.0225*i), (.018, .004, .015)) for i in range(13, 16)], "EmisAmber"), multi([((-.215, -.030, .10-.214+.0225*i), (.018, .004, .015)) for i in range(16, 20)], "Lens")]
    B += move(sign("C01", .190), -.280, -.004, -.325+.0)[0:0]+sign("C01", .180, (-.480, -.004, .420))
    B += [spoly(rect(.150, .130, ch=.030), .012, 'Y', (.160, -.016, .370), "SteelRaw", .002), track([(.105, .345), (.130, .395), (.155, .345), (.180, .395), (.205, .345), (.215, .365)], .007, "PlasticBlack", -.016, .003), label(.135, .024, (.005, -.004, .370), "CONDENSER")]
    B += [spoly(rect(.230, .150, ch=.035), .014, 'Y', (.780, -.018, -.315), "SteelRaw", .0025), track([(.675, -.315), (.700, -.275), (.730, -.355), (.760, -.275), (.790, -.355), (.820, -.275), (.850, -.355), (.885, -.315)], .010, "PlasticBlack", -.018, .004), *sign("E201", .150, (.780, -.004, -.215))]
    B += [slathe([(0, 0), (.034, 0), (.034, .010), (.030, .013), (0, .013)], (.505, -.004, .100), mat="SteelRaw", n=28), *lamp((.505, -.017, .100), .009, "EmisAmber"), label(.125, .024, (.505, -.004, .046), "SAMPLE S-1", "Paper", "PlasticBlack")]
    for x, z, v, m in ((-1.020, -.200, True, "EmisGreen"), (-.560, .260, False, "EmisGreen"), (-.280, -.340, True, "EmisGreen"), (.140, -.140, False, "EmisGreen"), (.140, -.310, False, "EmisRed"), (.140, -.480, False, "EmisGreen"), (.390, -.140, False, "EmisGreen"), (.390, -.310, False, "EmisRed"), (.390, -.480, False, "EmisGreen"), (1.070, -.200, True, "EmisAmber"), (.700, .100, False, "Lens")): B += mvalve(x, z, v, m)
    for z, st, nm in ((-.140, "EmisGreen", "P101"), (-.310, "EmisRed", "P102"), (-.480, "EmisGreen", "P103")): B += mpump(.260, z+.0, st, nm)[:-2]+sign(nm, .070, (.350-.012, -.0045, z+.050))[0:0]+sign(nm, .092, (.268, -.004, z-.068))
    for txt, x, z, m, t_ in (("142.0", -.700, .340, "EmisAmber", "STEAM  C"), ("14.2", -1.045+.12, .115, "EmisGreen", "BRINE  kg/s"), ("06.8", .580, -.215, "EmisRed", "DELTA P  bar"), ("38.0", .950, -.030, "EmisAmber", "SCALE  mm"), ("690", .480, .440, "EmisGreen", "LINE  V"), ("386" if on else "000", .480, .340, "EmisGreen" if on else "EmisRed", "LOAD  A"), ("214", .480, .240, "EmisGreen", "BATTERY  V")): B += digits(txt, .034, (x, -.004, z), m)+[label(.112, .021, (x, -.004, z-.046), t_)]
    B += sign("MB1", .150, (.480, -.004, .515))
    for hx, hz, w, h in hole: B += inset("levels" if hx < 0 else "mains" if on else "power", w-.060-.02, h-.060-.02, (hx, .0, hz))
    tx, tz = -fw/2+a*37.3, fc-fh/2+b*4.4
    B += [sweep(curve([(tx-.02, .004, tz), (tx-.015, -.018, tz-.010), (tx-.03, -.026, tz-.05), (tx-.022, -.020, tz-.085)], 6), .0022, "PaintAccent", 6), sweep(curve([(tx+.01, .004, tz), (tx+.012, -.020, tz-.012), (tx+.004, -.024, tz-.045), (tx+.018, -.018, tz-.070)], 6), .0022, "PlasticBlack", 6), sbox(.014, .008, .020, (tx-.022, -.020, tz-.092), "PaintAccent", .002)]
    q = sheet(.062, .088, lambda u, v: .004*v*v+.002*u, sign_id="tag_maint", n=6); rot(q, x=90, y=-4); B += move(q, .396, -.022, -.388)+[sweep(curve([(.390, -.016, -.312), (.394, -.024, -.328), (.396, -.021, -.346)], 5), .0008, "SteelRaw", 5)]
    for x, z, a_, m_ in ((-.40, .545, 5, "Paper"), (.62, -.02, -7, "Paper")): q = sheet(.055, .055, lambda u, v: .010*max(0, -v)**2, m_, n=5)+[multi([((-.004, .0002, .012-.010*i), (.036-.008*(i % 2), .0014, .0014)) for i in range(3)], "PlasticBlack").rot(x=-90)]; rot(q, x=90); rot(q, y=a_); B += move(q, x, -.0048, z)
    ps += move(B, 0, y0, 0)
    # lower strip: isolating selectors and lamp test, on a tilted steel plate
    q = [poly(rect(2.325, .138, ch=.006), .006, 'Y', (0, -.006, 0), "PaintGreen", .002)]
    for i in range(14): x = -1.08+.115*i; q += [selector((x, -.006, .012), (-45, 45, 45, -45, 45, 45, -45)[i % 7], .016), label(.090, .023, (x, -.006, -.040), f"V-{i+1:02d}"), *lamp((x, -.006, .053), .0045, "EmisGreen" if i % 7 in (1, 2, 4, 5) else "Lens")]
    q += flat([[*pbtn((.60+.060*i, -.006, .010), .013, m), label(.056, .019, (.60+.060*i, -.006, -.037), ("LAMPS", "ACK", "HORN")[i])] for i, m in enumerate(("PlasticBlack", "PlasticGrey", "PaintAccent"))])+[*keysw((.80, -.006, .010), 0, False), label(.074, .019, (.80, -.006, -.037), "ENABLE"), *vents(.20, .085, 6, (.985, -.006, 0))]
    ps += move(q, 0, -.076, -.690)
    # hood with a tube that washes the board
    hd = [(0, .770), (0, .800), (-.160, .840), (-.235, .815), (-.240, .790), (-.228, .790), (-.222, .806), (-.160, .826), (-.020, .790), (-.020, .770)]
    ps += [poly(hd, 2.38, 'X', (-1.19, -.050, 0), "PaintDark", .003), *[poly([(-.050, .770), (-.050, .800), (-.210, .840), (-.285, .815), (-.290, .790), (-.20, .770)], .010, 'X', (x, 0, 0), "PaintDark", .003) for x in (-1.200, -.005, 1.190)]]
    for s in (-1, 1): ps += [cyl(.0125, 1.12, (s*.60-.56, -.232, .796), 'X', "EmisWhite", .002, 16), *[box(.030, .036, .036, (s*.60+t*.560, -.232, .800), "PlasticBlack", .004) for t in (-1, 1)]]
    return export("SM_Ctrl_MimicOn" if on else "SM_Ctrl_Mimic", ps, col=[((0, -.06, 0), (2.5, .12, 1.6))], meta=dict(pivot="centre of the back plane (y = 0); hang with centre at z = 1.55-1.75", lamp_line=[0, -.23, .79]))

# ====================================================================== glazing
GL = dict(y0=.060, z0=.800, y1=.400, z1=3.020); LEAN = math.degrees(math.atan2(GL["y1"]-GL["y0"], GL["z1"]-GL["z0"])); GLH = math.hypot(GL["y1"]-GL["y0"], GL["z1"]-GL["z0"]); GC = ((GL["y0"]+GL["y1"])/2, (GL["z0"]+GL["z1"])/2)
def lean(parts, x=0): return move(rot(parts, x=-LEAN), x, GC[0], GC[1])
def glazing():
    ps = []
    # mullions: split at the module joint, slim one in the middle; flame-cut plate webs with a bolted pressure cap
    def mull(x, w, cap):
        q = [poly([(-.075, -.03+.78), (.060, .76), (.185, .76), (.200, .82), (.520-.02, 3.02), (.500, 3.10), (.300, 3.10), (.290, 3.0)], w, 'X', (x-w/2, 0, 0), "PaintDark", .007, 3)]
        h = GLH-.10; c = [poly(rect(cap, h, ch=min(.012, cap*.2)), .014, 'Y', (0, -.125, 0), "PaintDark", .003, 3)]+[bolt((0, -.125, -h/2+.08+(h-.16)*i/8), '-Y', .008) for i in range(9)]; q += lean(c, x); return q
    ps += mull(-1.2125, .075, .060)+mull(1.2125, .075, .060)+mull(0, .070, .056)
    for s in (-1, 1):                                                               # pane frames: rails, gasket, corner blocks
        c = s*.605; w = 1.140
        f = [poly(rect(w, GLH+.02), .080, 'Y', (0, -.050, 0), "PaintDark", .005, 3, holes=[rect(w-.090, GLH-.090, ch=.050)]), poly(rect(w-.060, GLH-.060, ch=.055), .012, 'Y', (0, -.064, 0), "PaintDark", .003, 3, holes=[rect(w-.110, GLH-.110, ch=.045)]), poly(rect(w-.086, GLH-.086, ch=.050), .044, 'Y', (0, -.030, 0), "Rubber", .004, 2, holes=[rect(w-.118, GLH-.118, ch=.042)])]
        n = 5
        f += bolts([(a*(w/2-.043), -.064, b) for a in (-1, 1) for b in np.linspace(-GLH/2+.18, GLH/2-.18, 7)], '-Y', .007)+bolts([(a, -.064, b*(GLH/2-.043)) for b in (-1, 1) for a in np.linspace(-w/2+.17, w/2-.17, n)], '-Y', .007)
        ps += lean(f, c)
    # ochre knuckles tying the mullions into the header beam
    for x, w in ((-1.2125, .052), (1.2125, .052), (0, .052)):
        ps += [poly([(.215, 2.62), (.330, 3.06), (.10, 3.06), (-.02, 3.06), (-.02, 3.00), (.110, 2.94), (.165, 2.62)], w, 'X', (x-w/2, 0, 0), "PaintAccent", .007, 3)]
        ps += [bolt((x+a, .040, 3.0005), '-Z', .009) for a in ((0,) if w < .06 else (-.015, .015))]
    # header beam, blind cassette with pull chain, services hidden behind
    ps += [poly([(-.060, 3.060), (.500, 3.060), (.500, 3.500), (-.110, 3.500), (-.110, 3.130)], 2.5, 'X', (-1.25, 0, 0), "PaintDark", .006, 3), box(2.42, .012, .24, (0, -.115, 3.335), "PaintGrey", .005, 3)]+bolts([(x, -.121, z) for x in np.linspace(-1.15, 1.15, 6) for z in (3.250, 3.420)], '-Y', .009)
    for s in (-1, 1):
        c = s*.605; ps += [poly([(-.055, 2.985), (.050, 2.985), (.070, 3.005), (.070, 3.0605), (-.070, 3.0605), (-.070, 3.000)], 1.110, 'X', (c-.555, 0, 0), "PlasticGrey", .004, 3), box(1.05, .010, .022, (c, .010, 2.972), "SteelRaw", .003)]
        ps += [multi([((c+.50, -.030+.0012*(i % 2), 2.98-.0125*i), (.004, .004, .008)) for i in range(52)], "SteelRaw"), scyl(.007, .030, (c+.50, -.030, 2.300), 'Z', "PlasticBlack")]
    # sill desk: steel top on knee brackets, raised back edge, cable slot; lower wall with convector
    ps += [poly([(-.300, .728), (.110, .728), (.110, .800), (.085, .800), (.070, .765), (-.292, .765), (-.300, .757)], 2.5, 'X', (-1.25, 0, 0), "PlasticGrey", .004, 3), poly([(-.314, .722), (-.300, .716), (-.300, .770), (-.310, .768), (-.314, .760)], 2.5, 'X', (-1.25, 0, 0), "Rubber", .003, 3)]
    for x in (-1.20, -.42, .42, 1.20): ps += [poly([(-.260, .727), (.020, .727), (.020, .420), (-.010, .420), (-.050, .520), (-.255, .690)], .012, 'X', (x-.006, 0, 0), "PaintDark", .003), box(.060, .012, .10, (x, .012, .47), "PaintDark", .003), bolt((x+.018, .006, .455), '-Y', .007), bolt((x-.018, .006, .455), '-Y', .007)]
    ps += [box(2.5, .030, .80, (0, .285, .40), "PaintDark", .002), box(2.5, .20, .03, (0, .19, .7125), "PaintDark", .002)]
    ps += [poly([(-.010, 0), (.27, 0), (.27, .13), (.020, .13), (-.010, .10)], 2.5, 'X', (-1.25, 0, 0), "PaintDark", .005, 3), box(2.5, .012, .060, (0, -.012, .050), "SteelRaw", .002)]
    ps += [poly(rect(2.46, .56, (0, 0), ch=.0), .018, 'Y', (0, .020, .415), "PaintGrey", .004, 3, holes=[rect(.74, .20, (-.80, -.10), ch=.02), rect(.74, .20, (0, -.10), ch=.02), rect(.74, .20, (.80, -.10), ch=.02)])]
    for x in (-.80, 0, .80): ps += louver(.74, .20, 7, (x, .062, .315), "PaintDark", .040, frame=False)+[poly(rect(.78, .24, ch=.03), .006, 'Y', (x, .014, .315), "PaintGrey", .002, holes=[rect(.725, .185, ch=.018)])]
    ps += bolts([(x, .020, z) for x in (-1.19, -.40, .40, 1.19) for z in (.170,)], '-Y', .007)
    ps += [cyl(.026, 2.5, (-1.25, .150, z), 'X', "PaintDark", 0, 14) for z in (.24, .36)][0:0]
    # outside: weather flashing seen from the hall
    ps += [poly([(.110, .745), (.300, .700), (.300, .728), (.175, .800), (.110, .800)], 2.5, 'X', (-1.25, 0, 0), "PaintDark", .003)]
    a = LEAN; c = [((0, 0, .385), (2.5, .60, .77)), ((0, GC[0], GC[1]), (2.5, .12, GLH), (-LEAN, 0, 0)), ((0, .20, 3.28), (2.5, .62, .44))]
    return export("SM_Ctrl_Glazing", ps, col=c, meta=dict(pivot="bottom centre, y = 0", lean_deg=round(LEAN, 2), sill_z=.765))
def glazing_cheek():
    """End closure of a glazing run: fills the wedge between the leaning panes and a side wall. 60 mm thick from x = 0 to +0.06, finished on both faces."""
    o = [(-.300, 0), (.500, 0), (.500, 3.500), (-.110, 3.500), (-.110, 3.060), (-.030, 2.98), (-.060, .800), (-.300, .800)]; ps = [poly(o, .060, 'X', (0, 0, 0), "PaintDark", .006, 3)]
    up = [(.075, .92), (.420, .92), (.420, 2.86), (.350, 2.93), (.075, 2.93), (.030, 2.88), (.030, .965)]; lo = [(-.230, .14), (.400, .14), (.400, .66), (-.170, .66), (-.230, .60)]
    for x, d in ((-.007, 1), (.060, -1)):
        ps += [poly(up, .007, 'X', (x, 0, 0), "PaintGrey", .003), poly(lo, .007, 'X', (x, 0, 0), "PaintGrey", .003)]; f = x if d > 0 else x+.007; ax = '-X' if d > 0 else 'X'
        ps += [bolt((f, y, z), ax, .008) for y, z in ((.075, .97), (.385, .97), (.075, 1.60), (.385, 1.60), (.075, 2.24), (.385, 2.24), (.085, 2.88), (.355, 2.88), (-.195, .18), (.365, .18), (-.150, .625), (.365, .625))]
    return export("SM_Ctrl_GlazingCheek", ps, col=[((.03, .10, .40), (.06, .80, .80)), ((.03, .20, 2.15), (.06, .60, 2.70))], meta=dict(pivot="bottom, inner face x = 0, same y/z frame as SM_Ctrl_Glazing", note="extra asset; use at x = +1.25 of the last module, or at x = -1.31 of the first"))
def glazing_glass():
    ps = flat([lean([poly(rect(1.140-.100, GLH-.100, ch=.045), .018, 'Y', (0, -.018, 0), "Glass", .002)], s*.605) for s in (-1, 1)])
    return export("SM_Ctrl_GlazingGlass", ps, col=None, ao=False, nanite=False, meta=dict(pivot="same origin as SM_Ctrl_Glazing"))

# ====================================================================== walls
def wall_shell(ps, droop=True):
    """Common to both walls: hull skin, trunking plinth, half posts at the joints, cable raceway and leaning soffit."""
    W = 2.5; ps.append(box(W, .04, 3.5, (0, .300, 1.75), "PaintDark", .001, slice=.5))
    ps += [poly([(-.040, 0), (.281, 0), (.281, .235), (.030, .235), (.030, .222), (-.010, .205), (-.010, .115), (-.040, .095)], W, 'X', (-W/2, 0, 0), "PaintDark", .006, 3)]
    for x0, x1 in ((-1.245, -.36), (-.355, .43), (.435, 1.245)): ps += [box(x1-x0-.004, .012, .082, ((x0+x1)/2, -.013, .160), "PlasticGrey", .003, 3)]
    ps += bolts([(x, -.040, .050) for x in np.linspace(-1.1, 1.1, 5)], '-Y', .007)
    for s in (-1, 1):                                                               # half posts: two modules make one bolted H-post
        x = s*1.250; o = [(0, .030), (-s*.055, .030), (-s*.055, .042), (-s*.010, .042), (-s*.010, .281), (0, .281)]; ps.append(poly(o if s < 0 else o[::-1], 3.262, 'Z', (x, 0, .236), "PaintDark", .003))
        ps += [bolt((x-s*.034, .030, z), '-Y', .008) for z in (.34, .90, 1.50, 2.08, 2.70)]
    # raceway 2.18-2.64: ladder tray, conduits, sprinkler main
    ps += [box(W, .245, .010, (0, .158, 2.165), "PaintDark", .002), box(W, .012, .050, (0, .036, 2.150), "PaintDark", .003)]
    for y, r, z, m in ((.150, .021, 2.560, "PaintRed"), (.215, .016, 2.575, "SteelGalv"), (.215, .016, 2.530, "SteelGalv")): ps += [sweep([(-W/2, y, z), (W/2, y, z)], r, m, 16)]
    ps += [cyl(.0265, .030, (x, .150, 2.560), 'X', "PaintRed", .003, 20) for x in (-.95, .88)]
    for s in (0, 1): ps.append(box(W, .0035, (.034, .080)[s], (0, .070+.160*s, (2.262, 2.285)[s]), "SteelGalv", .0008))
    ps += [box(.024, .160, .010, (x, .150, 2.252), "SteelGalv", .002) for x in np.arange(-1.125, 1.2, .25)]
    for x in (-.80, .45): ps += [box(.036, .250, .036, (x, .155, 2.225), "SteelGalv", .002), box(.036, .030, .42, (x, .268, 2.42), "SteelGalv", .002), box(.030, .16, .006, (x, .20, 2.605), "SteelGalv", .001)]
    ks = [(.090, .0105), (.114, .009), (.134, .0125), (.158, .008), (.176, .010), (.196, .0115), (.104, .008), (.146, .010), (.185, .008)]
    for i, (y, r) in enumerate(ks):
        z = 2.258+r+(0 if i < 6 else .021); w = [(-W/2, y, z)]+[(-W/2+W*k/10, y+.007*math.sin(k*1.7+i), z+.002*math.sin(k*2.3+i)) for k in range(1, 10)]+[(W/2, y, z)]; ps.append(sweep(curve(w, 3), r, "Rubber" if i not in (3, 7) else "PlasticGrey", 8))
    for i in range(11):                                                             # later additions simply laid on top of the original cables
        y, r, z = .092+.0115*i, (.0095, .0125, .008)[i % 3], 2.292+.012*(i % 2); ps.append(sweep(curve([(-W/2, y, z)]+[(-W/2+W*k/8, y+.012*math.sin(k*1.3+i*2), z+.010*math.sin(k*1.1+i)+.004) for k in range(1, 8)]+[(W/2, y, z)], 3), r, ("Rubber", "Rubber", "PlasticGrey", "Rubber", "PaintBlue")[i % 5], 8))
    if droop: ps += [cable((-.52, .066, 2.300), (.02, .064, 2.296), .115, .0085, "Rubber", 18), cable((-.40, .062, 2.302), (.10, .062, 2.298), .070, .0065, "PlasticGrey", 18)]
    # soffit leaning into the room, three cassettes, slot diffuser, edge channel
    a = math.degrees(math.atan2(.27, .80)); q = [poly(rect(2.496, .850), .030, 'Y', (0, -.030, 0), "PaintDark", .004)]
    for i, x in enumerate((-.822, 0, .822)):
        q += [poly(rect(.800, .740, (0, .02), ch=.03), .016, 'Y', (x, -.046, 0), "PaintGrey", .0045, 3)]
        if i == 1: q += [poly(rect(.700, .150, (0, .02), ch=.012), .012, 'Y', (x, -.058, 0), "PaintDark", .003, holes=[rect(.660, .034, (0, .062)), rect(.660, .034, (0, .020)), rect(.660, .034, (0, -.022))]), box(.67, .004, .13, (x, -.0475, .02), "PlasticBlack", 0), *[box(.664, .010, .004, (x, -.053, z), "SteelGalv", .001, 1, rot=(35, 0, 0)) for z in (.076, .062, .048, .034, .020, .006, -.008, -.022, -.036)]]
        else: q += [poly(rect(.560, .034, (0, .02+c), ch=.012), .006, 'Y', (x, -.0515, 0), "PaintGrey", .0025) for c in (-.10, 0, .10)]
        q += bolts([(x+a_*.365, -.046, .02+b_*.335) for a_ in (-1, 1) for b_ in (-1, 1)], '-Y', .007)
    rot(q, x=a); ps += move(q, 0, -.060, 3.060)
    ps += [poly([(-.170, 3.440), (.281, 3.440), (.281, 3.500), (-.215, 3.500), (-.215, 3.455)], W, 'X', (-W/2, 0, 0), "PaintDark", .004), poly([(.055, 2.640), (.281, 2.640), (.281, 2.690), (.062, 2.690), (.040, 2.664)], W, 'X', (-W/2, 0, 0), "PaintDark", .004)]
    return ps
def socket(x, z, y=-.019): return move([poly(rect(.075, .060, ch=.006), .006, 'Y', (0, -.006, 0), "PlasticBlack", .0015), slathe([(.019, .004), (.022, .004), (.022, .009), (.019, .009), (.019, .004)], mat="PlasticGrey", n=24), multi([((s*.008, -.0065, 0), (.004, .002, .004)) for s in (-1, 1)], "Brass")], x, y, z)
WALLCOL = [((0, .13, 1.75), (2.5, .34, 3.5))]

def wall_a():
    """Acoustic bay: two channel-stitched absorber cassettes and a service riser with distribution board."""
    ps = wall_shell([])
    for cx in (-.785, .035):
        w, h, zc = .800, 1.840, 1.185
        ps += [poly(rect(w, h, (0, 0), ch=.045), .060, 'Y', (cx, .030, zc), "PaintDark", .006, 3, holes=[rect(w-.080, h-.080, ch=.032)]), box(w-.06, .025, h-.06, (cx, .0835, zc), "PaintDark", 0)]
        for i in range(5): q = pad((w-.086)/5+.002, h-.088, .062, .028, .006, "Fabric", (0, 0, 0), wr=.0022, cuts=11); rot([q], x=90); ps.append(q.move(cx-(w-.086)/2+(w-.086)/5*(i+.5), .052, zc))
        ps += bolts([(cx+a*(w/2-.020), .030, zc+b*(h/2-.24)) for a in (-1, 1) for b in (-1, 0, 1)], '-Y', .0065)
        for zz in (-1, 1): ps += [box(.10, .012, .016, (cx, .026, zc+zz*(h/2-.020)), "SteelRaw", .003)]
    # riser panel
    cx, w, zc, h = .815, .710, 1.185, 1.840
    ps += [poly(rect(w, h, ch=.045), .022, 'Y', (cx, .030, zc), "PaintGrey", .0045, 3, holes=[rect(.400, .560, (-.080, .240), ch=.030)])]+bolts([(cx+a*(w/2-.030), .030, zc+b) for a in (-1, 1) for b in (-.80, -.30, .30, .80)], '-Y', .007)
    n = [cut(box(.420, .110, .580, (0, .056, 0), "PaintDark", .002), box(.392, .20, .552, (0, -.056, 0), bv=0)), poly(rect(.450, .610, ch=.038), .012, 'Y', (0, -.012, 0), "PaintDark", .003, 3, holes=[rect(.392, .552, ch=.028)])]
    for r in range(2):
        z = .130-.250*r; n += [box(.360, .010, .035, (0, .086, z), "SteelRaw", .001), poly(rect(.380, .180, ch=.004), .004, 'Y', (0, .030, z), "PaintGrey", .001, holes=[rect(.330, .052)])]
        for i in range(9):
            if r and i in (6, 7): n.append(spoly(rect(.034, .050), .004, 'Y', (-.146+.0365*i, .034, z), "PlasticGrey", .0006)); continue
            up = not (r == 0 and i == 5); n += [sbox(.0345, .060, .080, (-.146+.0365*i, .056, z), "PlasticBlack", .002), sbox(.016, .026, .013, (-.146+.0365*i, .020, z+(.009 if up else -.011)), "PlasticGrey" if i else "PaintAccent", .002, rot=(20 if up else -20, 0, 0))]
        n += [label(.032, .015, (-.146+.0365*i, .030, z-.052), f"Q{9*r+i+1}", "Paper", "PlasticBlack") for i in range(9)]
    n += loom([(.17, .075, .27), (.182, .070, .10), (.180, .072, -.06), (.17, .078, -.27)], 6, .003, ties=.10)
    ps += move(n, cx-.080, .030, zc+.240)
    dr = [poly(rect(.400, .560, ch=.030), .014, 'Y', (.200, -.014, 0), "PaintGrey", .003, 3), *sign("w_electric", .090, (.200, -.014, .14)), *qlatch((.370, -.014, 0)), poly(rect(.28, .20, (0, 0), ch=.02), .004, 'Y', (.200, -.0175, -.12), "PaintGrey", .0015)]
    dr += move(rot(sheet(.180, .255, lambda u, v: .002*u*u, sign_id="sheet_log"), x=90, z=180), .20, .0020, .03)+[sbox(.030, .0012, .012, (.20+a, .0045, .150), "PlasticGrey", 0) for a in (-.07, .07)]; rot(dr, z=-167); ps += move(dr, cx-.080-.206, .006, zc+.240)+flat([hinge((cx-.080-.204, .012, zc+.240+a), .07, .006) for a in (-.19, .19)])
    # conduits: trunking -> board -> raceway, intercom and thermostat beside it
    for i, x in enumerate((cx-.200, cx-.150, cx+.030)): ps += [sweep(fillet([(x, .022, zc+.540), (x, .006, zc+.600), (x, .006, 2.090), (x, .060, 2.150), (x, .110, 2.250)], .03), .0125, "SteelGalv", 14), *gland((x, .018, zc+.544), .0125, 'Z', "SteelGalv"), box(.050, .020, .018, (x, .020, 1.90), "SteelGalv", .002)]
    ps += [sweep(fillet([(cx+.235, .0, .236), (cx+.235, .010, 1.010)], .02), .0125, "SteelGalv", 14), *gland((cx+.235, .010, 1.000), .0125, 'Z', "SteelGalv"), *[box(.050, .024, .018, (cx+.235, .020, z), "SteelGalv", .002) for z in (.45, .80)]]
    ic = [poly(rect(.130, .230, ch=.014), .042, 'Y', (0, -.042, 0), "PaintGreen", .005, 3), slathe([(0, 0), (.040, 0), (.040, .004), (.037, .006), (0, .006)], (0, -.042, .050), mat="PlasticBlack", n=28), multi([((0, -.049, .050+.010*i), (.062-abs(i)*.010, .002, .003)) for i in range(-2, 3)], "SteelRaw"), *pbtn((-.028, -.042, -.050), .012, "PaintAccent"), *pbtn((.028, -.042, -.050), .012, "PlasticBlack"), *lamp((0, -.042, -.018), .004, "EmisGreen"), label(.098, .020, (0, -.042, -.088), "INTERCOM")]
    ps += move(ic, cx+.235, .030, 1.150)
    ps += [*move([poly(rect(.085, .110, ch=.008), .026, 'Y', (0, -.026, 0), "PlasticGrey", .004, 3), slathe([(0, 0), (.022, 0), (.021, .010), (0, .010)], (0, -.026, -.012), mat="PlasticGrey", n=28), label(.062, .020, (0, -.026, .034), "21 C", "Paper", "PlasticBlack")], cx+.235, .030, 1.420)]
    ps += [poly(rect(.46, .42, ch=.045), .008, 'Y', (cx-.050, .022, .590), "PaintGrey", .003), *sign("poster_lockout", .24, (cx-.060, .022, .600), False)][:1]
    ps += [*sign("poster_shift", .26, (cx-.075, .0215, .590)), *socket(.62, .160), *socket(.74, .160), *socket(-.95, .160)]
    return export("SM_Ctrl_WallA", ps, col=WALLCOL, meta=dict(pivot="bottom centre, y = 0"))

BCOL = ("PaintBlue", "PlasticBlack", "PlasticGrey", "PaintGreen", "PaintAccent", "PaintGrey", "PlasticBlack", "PaintBlue")
SPINES = ("C-01|OPS", "C-01|LOG", "P-100|MAINT", "V-12|STEAM", "E-201|OPS", "MB-1|TEST", "HALL|ROUNDS", "LAB F|ASSAY", "NB-7|PERMITS", "TK 1-4|LEVEL", "UPS|BATTERY", "LOCK A|DIVES")
def spine_text(w, h):
    """Spine label print: plant number and volume, turned to read upwards."""
    a, b = SPINES[int(R(0, len(SPINES)-1e-6))].split("|"); return [text(a, w*.24, (-w*.13, -.0034, h*.68), "PlasticBlack", h*.31, -90), text(b, w*.15, (w*.17, -.0034, h*.68), "PlasticBlack", h*.29, -90)]
def binder(w=.060, h=.310, d=.265, mat=None, lab=True):
    """Lever-arch file standing on its lower edge; spine faces -Y at y = 0; origin bottom centre of the spine."""
    mat = mat or _rng_choice(BCOL); q = [sbox(w, .003, h, (0, .0015, h/2), mat, .001), *[sbox(.0028, d, h, (s*(w/2-.0014), d/2, h/2), mat, .001) for s in (-1, 1)], sbox(w-.012, d*.80, h*.93, (0, .022+d*.40, h*.48), "Paper", .002)]
    if lab: q += [sbox(w*.72, .0012, h*.36, (0, -.0004, h*.68), "Paper", .0003), *spine_text(w, h), _raw(("rg", round(w, 3)), lambda: tube(.0125, .0088, .002, (0, 0, 0), '-Y', "SteelRaw", 0, 16), "SteelRaw").move(0, .0005, h*.26)]
    return q
def shelf_row(x0, x1, z, y=0.0, plan="", dmax=.30):
    """Fill a shelf from left to right. plan letters: b binder, t thin file, x box file, _ gap, l leaning binder, s flat stack."""
    x = x0+.004; ps = []
    for c in plan:
        if c == '_': x += R(.03, .10); continue
        if c == 'b': w = _rng_choice((.050, .072, .072, .060)); q = binder(w, .300+R(-.012, .006), min(.255, dmax)); adv = w+.0015
        elif c == 't': w = .022; q = binder(w, .285, min(.245, dmax), lab=False)+[sbox(w*.6, .0012, .09, (0, -.0004, .18), "Paper", 0)]; adv = w+.001
        elif c == 'x':
            w = .100; hh = .255; q = [sbox(w, min(.25, dmax), hh, (0, min(.25, dmax)/2, hh/2), "PlasticGrey", .002), sbox(w*.7, .0012, .060, (0, -.0004, hh*.72), "Paper", 0), multi([((0, -.0014, hh*.72+.012-.012*i), (w*.5, .0014, .004)) for i in range(3)], "PlasticBlack"), _raw(("bx",), lambda: tube(.013, .009, .002, (0, 0, 0), '-Y', "SteelRaw", 0, 16), "SteelRaw").move(0, .0005, hh*.25)]; adv = w+.002
        elif c == 'l': w = .060; q = binder(w, .300, min(.255, dmax)); a = 15; rot(q, y=-a, about=(-w/2, 0, 0)); q = move(q, w*.0+.3*math.sin(math.radians(a))+.002, 0, .0); adv = .300*math.sin(math.radians(a))+w*math.cos(math.radians(a))+.004
        else:
            q = []; zz = 0; w = .300
            for i in range(4): t = R(.018, .045); g = [sbox(.285, .21, t-.004, (0, 0, t/2), "Paper", .001), *[sbox(.292, .216, .002, (0, 0, k), "PlasticGrey" if i % 2 else "PaintBlue", .0005) for k in (.001, t-.001)]]; rot(g, z=R(-6, 6)); q += move(g, R(-.008, .008), .125, zz); zz += t+.0005
            adv = w+.02
        if x+adv > x1: break
        ps += move(q, x+(adv/2 if c != 'l' else .030), y+R(0, .012), z); x += adv
    return ps
def wall_b():
    """Records bay: steel shelving over cabinets, built into the same frame."""
    ps = wall_shell([], False); x0, x1 = -1.190, 1.190; W = x1-x0; yb = .272
    ps += [box(W, .006, 1.16, (0, yb+.002, 1.555), "PaintGrey", .001)]
    # lower cabinets with a counter; one door has dropped open
    ps += [box(W, .230, .650, (0, .155, .565), "PaintDark", .003), poly([(-.105, .905), (yb, .905), (yb, .940), (-.095, .940), (-.105, .930)], W, 'X', (x0, 0, 0), "PlasticGrey", .004, 3), box(W-.02, .10, .014, (0, -.03, .898), "PaintDark", .003)]
    n = 4; dw = W/n
    for i in range(n):
        c = x0+dw*(i+.5); q = [poly(rect(dw-.010, .640, ch=.008), .020, 'Y', (0, -.020, 0), "PaintGrey", .0035, 3), poly(rect(dw-.120, .420, (0, -.060), ch=.035), .006, 'Y', (0, -.025, 0), "PaintGrey", .0025), pull(.14, (0, -.020, .245), .030, .0055), label(.130, .030, (0, -.020, .190), ("DRAWINGS", "PROCEDURES", "PERMITS", "SPARES")[i], "Paper", "PlasticBlack")]
        s = -1 if i % 2 else 1; q += flat([hinge((-s*(dw/2-.006), -.016, z), .06, .006) for z in (-.24, .24)])+qlatch((s*(dw/2-.040), -.020, .245))
        if i == 2:
            ps += [cut(box(.001, .001, .001), box(0.1, 0.1, 0.1, (1, 1, 1), bv=0))][:0]; rot(q, z=-10, about=(-s*(dw/2-.006), 0, 0))
        ps += move(q, c, .040, .570)
    # uprights, shelves with turned lips, label strips
    zs = (1.300, 1.690); ups = (x0+.012, -.390, .400, x1-.012)
    for x in ups: ps += [box(.022, .270, 1.175, (x, .136, 1.540), "PaintGrey", .003, 3), multi([((x, .0002, .985+.040*i), (.007, .004, .014)) for i in range(28)], "PlasticBlack")]
    ps += [box(W, .275, .022, (0, .134, 2.118), "PaintGrey", .003, 3)]
    for z in zs:
        for a, b in zip(ups, ups[1:]): L = b-a-.024; ps += [poly([(.004, -.032), (.008, -.032), (.008, -.004), (yb-.003, -.004), (yb-.003, 0), (.004, 0)], L, 'X', (a+.012, 0, z), "PaintGrey", .0012), sbox(min(.13, L*.4), .002, .018, (a+.12, .0030, z-.017), "Paper", .0004)]
    dm = .245; seed(41); B = lambda a, b, z, plan: shelf_row(ups[a]+.012, ups[b]-.012, z, .020, plan, dm)
    ps += B(0, 1, 1.692, "bbtbbbbxxl_")+B(1, 2, 1.692, "xxxttbb_s")+B(2, 3, 1.692, "bbbtttbbbbbb")
    ps += B(0, 1, 1.302, "bbbbbbl__")+B(1, 2, 1.302, "bbbttbbbxbbb")+B(2, 3, 1.302, "_sxxtl")
    # counter: rolled drawings in an open tube rack, card index, fallen binder
    for i, (x, z, r, L) in enumerate(((-1.10, .975, .032, .24), (-1.030, .972, .030, .245), (-.965, .974, .031, .23), (-1.065, 1.030, .031, .24), (-.995, 1.028, .032, .235))):
        ps += [_raw(("dt", i), lambda: tube(r, r*.93, L, (0, 0, 0), 'Y', "PlasticGrey" if i % 2 else "PaintGreen", .0008, 24), "PlasticGrey" if i % 2 else "PaintGreen").move(x, .020, z)]
        if i != 2: ps += [_raw(("dr", i), lambda: lathe([(r*.42, 0), (r*.60, 0), (r*.60, .20), (r*.42, .20), (r*.42, 0)], (0, 0, 0), 'Y', "Paper", 0, 18), "Paper").move(x+R(-.004, .004), .020-R(.02, .07), z-r*.30)]
    ps += [box(.012, .24, .13, (-1.145, .14, 1.003), "PaintDark", .002), box(.012, .24, .13, (-.920, .14, 1.003), "PaintDark", .002)]
    q = binder(.072, .310, .255, "PaintAccent"); rot(q, y=90); rot(q, z=-20); ps += move(q, -.860, .020, .978)
    ci = [box(.300, .235, .190, (0, .1175, .095), "PaintGreen", .004, 3)]+flat([[poly(rect(.136, .078, ch=.004), .008, 'Y', (a, -.008, b), "PaintGreen", .002), pull(.040, (a, -.008, b-.012), .016, .003), label(.072, .018, (a, -.008, b+.020), ("A - D", "E - K", "L - R", "S - Z")[(a > 0)+2*(b < .1)], "Paper", "PlasticBlack")] for a in (-.072, .072) for b in (.050, .138)]); ps += move(ci, .66, .025, .941)
    ps += shelf_row(-.28, .36, .941, .030, "bbttb_", .235)
    # cable drop from the raceway into the plinth behind the right-hand upright
    ps += [*socket(-.62, .160), *socket(.98, .160)]
    return export("SM_Ctrl_WallB", ps, col=WALLCOL+[((0, -.03, .47), (2.4, .16, .94))], meta=dict(pivot="bottom centre, y = 0", counter_z=.940))

# ====================================================================== ceiling
def pan(w, l, mat="PaintGrey", perf=True):
    """Pressed metal ceiling pan seen from below: visible face at z = 0, turned-up edges, perforated field."""
    ps = [box(w, l, .004, (0, 0, .002), mat, .0012), *[box(.003, l-.004, .034, (s*(w/2-.002), 0, .019), mat, .0008) for s in (-1, 1)], *[box(w-.004, .003, .034, (0, s*(l/2-.002), .019), mat, .0008) for s in (-1, 1)]]
    if perf:
        p = .0310; nx, ny = int((w-.10)/p), int((l-.10)/p); bm = bmesh.new(); r = .0066
        for i in range(nx+1):
            for j in range(ny+1):
                x, y = (i-nx/2)*p, (j-ny/2)*p; v = [bm.verts.new((x+r*math.cos(a), y+r*math.sin(a), -.0012)) for a in (0, 1.0472, 2.0944, 3.1416, 4.1888, 5.236)]; bm.faces.new(v[::-1])
        me = bpy.data.meshes.new("pf"); bm.to_mesh(me); bm.free(); ps.append(Part(me, "PlasticBlack", 0, raw=True, smooth=181))
    return ps
def _specks(R, w, d, n):
    bm = bmesh.new()
    for _ in range(n):
        x, y, r_ = (R(0, 1)**2.2*w/2)*(1 if R(0, 1) < .5 else -1), R(-.5, .5)*d, R(.0016, .0050); a0 = R(0, 6); bm.faces.new([bm.verts.new((x+r_*R(.6, 1.2)*math.cos(a0-a), y+r_*R(.4, 1)*math.sin(a0-a), 0)) for a in np.linspace(0, 2*math.pi, 8)[:-1]])
    return hs._me(bm)
def ceil(opened=False):
    """2.5 x 2.5 m: louvred light trough along X, 0.9375 deep metal pans both sides, exposed tee grid, plenum deck above."""
    ps = [box(2.5, 2.5, .02, (0, 0, .490), "PaintDark", .001, slice=.5)]
    # tees between pans (webs up), wide troffer rails
    for y in (-.3125, .3125): ps += [poly([(-.016, 0), (.016, 0), (.016, .004), (.003, .004), (.003, .050), (-.003, .050), (-.003, .004), (-.016, .004)], 2.5, 'X', (-1.25, y, 0), "PaintGrey", .0008)]
    for s in (-1, 1):
        ps += [box(2.5, .0135, .004, (0, s*1.24325, .002), "PaintGrey", .0008)]
        for x in (-.625, 0, .625): ps += [poly([(-.012, 0), (.012, 0), (.012, .004), (.002, .004), (.002, .046), (-.002, .046), (-.002, .004), (-.012, .004)], .9035, 'Y', (x, s*.7815-.45175, 0), "PaintGrey", .0008)]
        for x in (-1.244, 1.244): ps += [box(.012, .9035, .004, (x, s*.7815, .002), "PaintGrey", .0008)]
    ps_pan = {}
    for i, x in enumerate((-.9375, -.3125, .3125, .9375)):
        for s in (-1, 1): ps_pan[(i, s)] = move(pan(.605, .905, perf=(i, s) not in ((1, 1), (2, -1))), x, s*.7815, .007)
    gone = {(0, 1), (1, 1)} if opened else set()
    for k, v in ps_pan.items():
        if k not in gone: ps += v
    def diffuser(x, y, z=.005):
        q = [poly(rect(.50, .50, ch=.0), .010, 'Z', (0, 0, -.008), "PaintGrey", .003, holes=[rect(.43, .43)]), box(.44, .44, .02, (0, 0, .030), "PlasticBlack", 0)]
        for r, z_ in ((.205, -.004), (.150, -.009), (.095, -.014)):
            for a in range(4): t = [(-r, -r), (r, -r), (r-.045, -r+.045), (-r+.045, -r+.045)]; bm = bmesh.new(); lo = [bm.verts.new((c[0], c[1], z_+(0 if k < 2 else .030))) for k, c in enumerate(t)]; hi = [bm.verts.new((v.co.x, v.co.y, v.co.z+.0022)) for v in lo]; bm.faces.new(lo); bm.faces.new(hi[::-1]); [bm.faces.new((lo[k], hi[k], hi[(k+1) % 4], lo[(k+1) % 4])) for k in range(4)]; q.append(Part(hs._me(bm), "PaintGrey", .0006, 1).rot(z=90*a))
        return move(q+[box(.105, .105, .004, (0, 0, -.012), "PaintGrey", .001)], x, y, z)
    ps += diffuser(.3125, -.7815)
    if not opened: ps += move([poly(rect(.54, .84), .008, 'Z', (0, 0, -.006), "PaintGrey", .0025, holes=[rect(.48, .78)]), box(.49, .79, .004, (0, 0, .004), "PlasticBlack", 0), *[box(.004, .78, .020, (-.23+.0307*i, 0, .000), "PaintGrey", .0008, 1, rot=(0, 38, 0), slice=9) for i in range(16)]], -.3125, .7815, .004)
    # sprinkler, smoke detector, speaker, access lock
    def spr(x, y): return move([slathe([(0, .004), (.030, .004), (.030, .001), (.016, -.004), (0, -.004)], axis='Z', mat="SteelRaw", n=24), scyl(.0075, .040, (0, 0, -.040), 'Z', "Brass"), slathe([(0, 0), (.0135, 0), (.0135, .0015), (0, .0015)], (0, 0, -.055), 'Z', "Brass"), *[sbox(.0022, .0045, .020, (s*.0085, 0, -.046), "Brass", .0005) for s in (-1, 1)], scyl(.0022, .013, (0, 0, -.053), 'Z', "PaintRed", 0, 8)], x, y, .005)
    ps += spr(.9375, .7815)+spr(-.9375, -.7815)
    ps += move([slathe([(0, .004), (.052, .004), (.052, -.012), (.047, -.016), (.040, -.016), (.036, -.034), (.028, -.040), (0, -.040)], axis='Z', mat="PlasticGrey", bv=.0015, n=32), *[sbox(.004, .012, .014, (.0405, 0, -.026), "PlasticBlack", .0005).rot(z=30*i) for i in range(12)], *flat([lamp((0, 0, 0), .0025, "EmisRed")])[:0]], .3125, .7815, .006)
    ps += move([slathe([(0, .004), (.085, .004), (.085, -.004), (.078, -.007), (0, -.007)], axis='Z', mat="PaintGrey", bv=.0008, n=36), multi([((0, .012*k, -.0076), (2*math.sqrt(max(0, .068**2-(.012*k)**2)), .0045, .0022)) for k in range(-5, 6)], "PlasticBlack")], -.9375, .7815 if not opened else -.40, .006)
    # troffer: reflector sides, back, opal diffuser that glows as a whole, open steel blades 30 mm deep below it (blades 0.154 m apart hide only half of it at a 25 degree view)
    pr = [(-.2965, .001), (-.265, .001), (-.215, .115), (.215, .115), (.265, .001), (.2965, .001), (.2965, .009), (.271, .009), (.222, .123), (-.222, .123), (-.271, .009), (-.2965, .009)]
    ps += [poly(pr, 2.5, 'X', (-1.25, 0, 0), "PaintWhite", .0012)]
    for i, x in enumerate((-.625, .625)):
        dead = opened and i == 0
        if dead:                                                                        # tubes only show where the diffuser is gone
            for y in (-.085, .085): ps += [cyl(.0135, 1.16, (x-.58, y, .078), 'X', "Lens", .002, 14), *[box(.022, .034, .046, (x+t*.588, y, .092), "PlasticGrey", .003) for t in (-1, 1)]]
            ps += [box(1.12, .070, .022, (x, 0, .104), "PaintWhite", .003)]
        q = [box(.004, .496, .030, (x-.6125+.153125*k, 0, .020), "SteelGalv", .0008, 1, slice=9) for k in range(9)]+[box(1.236, .004, .030, (x, 0, .020), "SteelGalv", .0008, 1, slice=9)]
        q += [poly([(s*.2505, .003), (s*.2505, .046), (s*.2465, .046), (s*.2465, .0075), (s*.2300, .0075), (s*.2300, .003)], 1.240, 'X', (x-.620, 0, 0), "SteelGalv", .0008) for s in (-1, 1)]+[box(.016, .460, .004, (x+t*.612, 0, .005), "SteelGalv", .0008) for t in (-1, 1)]
        lens = [box(1.232, .488, .005, (x, 0, .0420), "PlasticGrey" if dead else "EmisWhite", .0008, 1, slice=.15)]
        if not dead: lens += [Part(_specks(R, 1.18, .44, 16), "PlasticBlack", 0, raw=True, smooth=181).move(x, 0, .0368)]                     # dust and dead insects in the diffuser
        if dead: rot(q, x=-36, about=(x, .2485, .022))                                  # louvre has dropped from its clips on one side, its diffuser is gone
        ps += q+([] if dead else lens)
    for x in (-1.2485, 0, 1.2485): ps.append(box(.003, .44, .10, (x, 0, .066), "PaintWhite", 0, 1))
    if opened:
        # plenum: duct, tray, hangers, disconnected flex duct, loose cables
        ps += [box(2.47, .34, .22, (0, 1.02, .345), "SteelGalv", .004)]+flat([[poly(rect(.38, .26), .022, 'X', (x, 1.02, .345), "SteelGalv", .002, holes=[rect(.336, .216)])] for x in (-1.0, -.10, .80)])
        ps += [box(2.5, .003, .060, (0, y, .300), "SteelGalv", .0008) for y in (.50, .70)]+[box(.022, .20, .008, (x, .60, .278), "SteelGalv", .0015) for x in np.arange(-1.125, 1.2, .25)]
        for k in range(7): y = .53+.024*k; ps.append(sweep(curve([(-1.25+2.5*i/8, y+.006*math.sin(i*1.9+k), .294+.003*math.sin(2*i+k)) for i in range(9)], 3), R(.007, .011), "Rubber" if k != 3 else "PlasticGrey", 8))
        ps += [sweep([(x, y, .046), (x, y, .481)], .0035, "SteelGalv", 6) for x in (-.625, 0, .625) for y in (.3125, 1.10)]+[sweep([(-1.25, .40, .42), (1.25, .40, .42)], .020, "PaintRed", 14), sweep(fillet([(.9375, .40, .42), (.9375, .40, .30), (.9375, .7815, .30), (.9375, .7815, .01)], .05), .0125, "PaintRed", 12)]
        ps += [cyl(.105, .040, (-.35, .87, .345), '-Y', "SteelGalv", .002, 32)]+[hose([(-.35, .86, .345), (-.36, .74, .325), (-.42, .66, .20), (-.50, .64, .02), (-.54, .66, -.16), (-.50, .70, -.30)], .098, "Foil", pitch=.030, depth=.10, n=22)]
        ps += [tube(.104, .099, .016, (-.35, .842, .345), '-Y', "SteelRaw", .001, 32), *orient([cyl(.092, .004, (0, 0, .001), 'Z', "PlasticBlack", 0, 28), tube(.103, .092, .022, (0, 0, -.014), 'Z', "SteelRaw", .002, 32), tube(.106, .1025, .009, (0, 0, -.030), 'Z', "SteelGalv", .001, 32), box(.022, .012, .012, (.108, 0, -.026), "SteelGalv", .002)], (-.50, .70, -.300), (.05, .055, -.14))]
        ps += [box(2.496, .006, .430, (0, s*1.240, .265), "PlasticGrey", .001) for s in (-1, 1)]+[box(.006, 2.47, .350, (s*1.240, 0, .305), "PlasticGrey", .001) for s in (-1, 1)]
        for a, b, sg, m in (((-.98, .60, .30), (-.62, .70, .28), .72, "Rubber"), ((-.90, .56, .30), (-.20, .62, .29), .55, "Rubber"), ((-.80, .64, .30), (-.55, .55, .29), .46, "PlasticGrey")): ps.append(cable(a, b, sg, R(.006, .009), m, 26, .04))
        e = [(-.72, .92, .30), (-.76, .90, .10), (-.74, .86, -.18), (-.78, .88, -.42)]; ps += loom(e, 5, .0045, ties=.12)+[sweep(curve([(-.78+R(-.008, .008), .88+R(-.008, .008), -.40), (-.78+R(-.03, .03), .88+R(-.03, .03), -.46), (-.78+R(-.06, .06), .88+R(-.06, .06), -.50-R(0, .03))], 5), .0026, _rng_choice(LOOM), 6) for _ in range(7)]
        # pan hanging from its safety lanyards on the long edge
        q = pan(.605, .905); rot(q, x=-78); rot(q, y=6); ps += move(q, -.3125, 1.115, -.440)
        ps += [sweep([(-.56, 1.215, .010), (-.578, 1.232, .02)], .0016, "SteelRaw", 5), sweep([(-.05, 1.23, .045), (-.055, 1.20, .010)], .0016, "SteelRaw", 5)]
    return export("SM_Ctrl_CeilOpen" if opened else "SM_Ctrl_Ceil", ps, col=[((0, 0, .25), (2.5, 2.5, .5))], meta=dict(pivot="centre, z = 0 is the ceiling plane", lamp_lines=[[-.625, 0, .078], [.625, 0, .078]], lamp_dead=[0] if opened else []))

# ====================================================================== raised floor
def ftile(kind="plain", sz=.625):
    """Access floor tile: die-cast tray with a rubber wear layer; walking surface z = 0."""
    g = .0035; w = sz-g; ps = []; lm = w-.022
    if kind == "vent":                                                                  # heavy air grate: angle frame, bearing bars 5 mm below the walking surface, open shaft below
        o = w-.056; ps += [poly(rect(w, w, ch=.004), .036, 'Z', (0, 0, -.0362), "SteelDark", .0026, 2, holes=[rect(o, o, ch=.006)], slice=.12)]
        ps += [box(.0055, o, .030, (-o/2+o*(k+.5)/19, 0, -.0205), "SteelDark", .0012, 1, slice=.14) for k in range(19)]+[box(o, .007, .012, (0, -o/2+o*k/5, -.0165), "SteelRaw", .0012, 1, slice=.14) for k in range(1, 5)]
        ps += [bolt((a*(w/2-.014), b*(w/2-.014), -.0032), 'Z', .0045) for a in (-1, 1) for b in (-1, 1)]
        ps += [box(.004, o+.012, .250, (t*(o/2+.007), 0, -.165), "PaintDark", 0, 1, slice=.3) for t in (-1, 1)]+[box(o+.018, .004, .250, (0, t*(o/2+.007), -.165), "PaintDark", 0, 1, slice=.3) for t in (-1, 1)]
        ps += [box(.012, o, .003, (-o/2+o*(k+.5)/5, 0, -.215), "SteelGalv", 0, 1, rot=(0, 52, 0)) for k in range(5)]      # damper blades deep in the shaft
    else:
        ps += [poly(rect(w, w, ch=.004), .034, 'Z', (0, 0, -.0355), "PaintDark", .0022, 2), poly(rect(lm, lm, ch=.016), .0045, 'Z', (0, 0, -.0045), "FloorRubber", .0010, 1)]
        for a in (-1, 1):
            for b in (-1, 1): ps += [slathe([(0, -.0045), (.0105, -.0045), (.0105, -.0004), (.0085, -.0004), (.0055, -.0022), (0, -.0022)], (a*(w/2-.030), b*(w/2-.030), 0), 'Z', "SteelRaw", 0, 12)]
    if kind == "grommet": ps += [slathe([(.034, -.004), (.056, -.004), (.056, .0025), (.052, .0045), (.038, .0045), (.034, .001), (.034, -.004)], (.10, .12, 0), 'Z', "PlasticBlack", .0008, 32), multi([((.10+.018*math.cos(a), .12+.018*math.sin(a), .0005), (.0385, .0016, .003)) for a in ()], "Rubber")][:1]+[scyl(.0345, .002, (.10, .12, -.0005), 'Z', "Rubber", 0, 28), multi([((.10, .12, .0018), (.060, .0018, .0014))], "PlasticBlack")]
    return ps
def tile_back():
    """Underside of a tile: stamped steel pan with a field of domes, edges welded."""
    w = .6215; ps = [poly(rect(w, w, ch=.004), .012, 'Z', (0, 0, 0), "PaintDark", .002), box(w-.03, w-.03, .010, (0, 0, .015), "SteelGalv", .003)]
    ps += [slathe([(0, 0), (.036, 0), (.030, .010), (.020, .015), (0, .015)], (-.24+.096*i, -.24+.096*j, .019), 'Z', "SteelGalv", 0, 18) for i in range(6) for j in range(6)]
    return ps
def pedestal(x, y, h=.30): return move([box(.110, .110, .005, (0, 0, .0025), "SteelGalv", .0015), cyl(.0125, h-.070, (0, 0, .005), 'Z', "SteelGalv", 0, 14), scyl(.0085, .06, (0, 0, h-.068), 'Z', "SteelRaw", 0, 12), scyl(.017, .012, (0, 0, h-.050), 'Z', "SteelRaw", .001, 6), box(.080, .080, .012, (0, 0, h-.008), "SteelGalv", .003)]+[bolt((a*.040, b*.040, .005), 'Z', .0055) for a, b in ((-1, -1), (1, 1))], x, y, -.340)
def floor(opened=False):
    ps = [box(2.5, 2.5, .040, (0, 0, -.360), "PaintDark", .001, slice=.4)]; C = [-.9375, -.3125, .3125, .9375]; miss = (1, 2)
    kinds = {(3, 0): "vent", (0, 3): "grommet", (2, 2): "grommet"} if not opened else {(3, 3): "vent", (2, 0): "grommet"}
    for i, x in enumerate(C):
        for j, y in enumerate(C):
            if opened and (i, j) == miss: continue
            t = ftile(kinds.get((i, j), "plain")); rot(t, z=90*((i*3+j) % 4)); ps += move(t, x, y, 0)
            if kinds.get((i, j)) == "vent": ps.append(box(.59, .59, .004, (x, y, -.296), "PlasticBlack", 0))
    if opened:
        ps += [box(2.496, .006, .300, (0, s*1.245, -.190), "PaintDark", .001) for s in (-1, 1)]+[box(.006, 2.480, .300, (s*1.245, 0, -.190), "PaintDark", .001) for s in (-1, 1)]
        for x in (-1.0, -.625, 0, .625): ps += [pedestal(x, y) for y in (-.625, 0, .625, 1.18) if x > -.9]
        for y in (0, .625): ps += [box(1.17, .030, .026, (-.3125+.625*k, y, -.0495), "SteelGalv", .002).move(0, 0, 0) if False else box(.540, .030, .024, (-.3125+.625*k, y, -.0500), "SteelGalv", .002) for k in (-1, 0, 1)]
        for x in (-.625, 0): ps += [box(.030, .540, .024, (x, .3125+.625*k, -.0500), "SteelGalv", .002) for k in (-1, 0, 1)]
        z = -.318
        for y, n, r, m in ((.10, 14, .0062, LOOM), (.235, 9, .0080, ("Rubber",)), (.500, 12, .0055, LOOM)): ps += loom([(-1.05, y+.03, z), (-.80, y-.02, z), (-.40, y+.03, z+.004), (0, y-.01, z), (.45, y+.03, z)], n, r, mats=m, ties=.17)
        ps += [box(.10, 2.48, .003, (-.500, 0, -.3385), "SteelGalv", .0008), *[box(.003, 2.48, .040, (-.500+s*.05, 0, -.320), "SteelGalv", .0008) for s in (-1, 1)]]+loom([(-.50, -.45, -.296), (-.505, -.10, -.292), (-.495, .30, -.262), (-.505, .60, -.290), (-.50, 1.05, -.296)], 11, .0065, ties=.15)
        ps += [hose([(-1.05, .345, -.302), (-.7, .37, -.302), (-.2, .355, -.302), (.45, .37, -.302)], .030, "PlasticGrey", pitch=.020, n=10)]
        jb = [box(.170, .120, .070, (0, 0, .035), "PaintGrey", .004, 3), poly(rect(.150, .100, ch=.006), .004, 'Z', (0, 0, .070), "PaintGrey", .001), *flat([rot(screw((a*.066, 0, 0), .0035), x=-90) and [] for a in ()]), *[bolt((a*.066, b*.041, .074), 'Z', .0035) for a in (-1, 1) for b in (-1, 1)], *sign("w_electric", .045, (0, 0, 0))[0:0]]; ps += move(jb, -.130, .200, -.262)
        ps += [box(.02, .16, .076, (-.130+a, .200, -.300), "SteelGalv", .002) for a in (-.06, .06)]
        for k in range(3): ps += [*gland((-.217, .175+.028*k, -.232), .0075, '-X', "PlasticBlack"), sweep(curve([(-.228, .175+.028*k, -.232), (-.29, .17+.03*k, -.235), (-.36, .13+.06*k, -.275), (-.44, .09+.09*k, -.272)], 6), .0055, "Rubber", 8)]
        # the lifted tile lies face down on its neighbour with the suction lifter still on the next one
        q = tile_back(); rot(q, z=19); ps += move(q, .455, .395, .0005)
        l = [box(.240, .034, .018, (0, 0, .062), "PaintAccent", .005, 3), *[slathe([(0, 0), (.052, 0), (.053, .006), (.040, .020), (.020, .026), (.016, .052), (0, .052)], (s*.095, 0, 0), 'Z', "Rubber", .0015, 28) for s in (-1, 1)], sweep(fillet([(-.080, 0, .068), (-.080, 0, .112), (.080, 0, .112), (.080, 0, .068)], .025), .010, "PaintAccent", 12), *[box(.012, .050, .006, (s*.095, -.026, .078), "SteelRaw", .0015, rot=(18, 0, 0)) for s in (-1, 1)]]
        rot(l, z=-24); ps += move(l, -.98, .10, .0005)
    return export("SM_Ctrl_FloorOpen" if opened else "SM_Ctrl_Floor", ps, col=[((0, 0, -.05), (2.5, 2.5, .10))]+([((.455, .395, .02), (.62, .62, .04), (0, 0, 19))] if opened and False else []), meta=dict(pivot="centre, walking surface z = 0", hole=[-.3125, .3125, .625] if opened else None))

# ====================================================================== desk props (origin = centre of the contact patch, z = 0)
def helix(P, R0, r, pitch, mat="PlasticBlack", sides=5, k=8, stretch=None):
    """Coiled cord along a polyline."""
    L = [0]
    for a, b in zip(P, P[1:]): L.append(L[-1]+(b-a).length)
    n = max(8, int(L[-1]/pitch*k)); arr = np.array([p[:] for p in P]); s = np.linspace(0, L[-1], n); Q = [Vector([np.interp(t, L, arr[:, c]) for c in range(3)]) for t in s]
    T = [(Q[min(i+1, n-1)]-Q[max(i-1, 0)]).normalized() for i in range(n)]; up = Vector((0, 0, 1)) if abs(T[0].z) < .9 else Vector((1, 0, 0)); nr = T[0].cross(up).normalized(); o = []
    for i in range(n):
        if i: nr = (T[i-1].rotation_difference(T[i]) @ nr).normalized()
        a = 2*math.pi*i/k; f = min(1, i/k, (n-1-i)/k); o.append(Q[i]+(nr*math.cos(a)+T[i].cross(nr)*math.sin(a))*R0*f)
    return sweep(o, r, mat, sides)

def p_mug():
    ps = [lathe([(0, 0), (.033, 0), (.0385, .004), (.0410, .012), (.0415, .088), (.0428, .0935), (.0412, .0945), (.0392, .088), (.0386, .012), (.034, .0065), (0, .0065)], mat="PaintWhite", bv=.0007, n=40)]
    ps += [lathe([(.0412, .068), (.0420, .0685), (.0420, .0775), (.0412, .078), (.0405, .073), (.0412, .068)], mat="PaintBlue", bv=0, n=40), lathe([(.0408, .0915), (.0433, .0925), (.0428, .0955), (.0412, .0958), (.0402, .094), (.0408, .0915)], mat="SteelDark", bv=0, n=40)]
    ps += [lathe([(0, .036), (.0383, .036), (.0391, .0372), (.0383, .0368), (0, .0368)], mat="Rust", bv=0, n=32), lathe([(.0383, .044), (.0390, .0445), (.0390, .0455), (.0383, .046), (.0383, .044)], mat="Rust", bv=0, n=32)]
    q = fillet([(.0405, 0, .080), (.068, 0, .080), (.070, 0, .030), (.0400, 0, .018)], .016, 6); ps.append(sweep(q, .0045, "PaintWhite", 10, radii=[.0052 if i < 2 or i > len(q)-3 else .0043 for i in range(len(q))]))
    return export("SM_Prop_Mug", ps, col=None)
def p_binders():
    seed(5); ps = []; x = -.185
    for w, m, h in ((.072, "PaintBlue", .312), (.072, "PlasticBlack", .312), (.050, "PlasticGrey", .305), (.072, "PaintGreen", .312)): ps += move(binder(w, h, .262, m), x+w/2, -.131+R(-.006, .008), 0); x += w+.0015
    q = binder(.060, .312, .262, "PaintAccent"); rot(q, y=-17, about=(-.030, 0, 0)); ps += move(q, x+.030+.312*math.sin(math.radians(17))+.001, -.128, .0002)
    # loose pages pushed on top of the row
    for i in range(5): t = sheet(.21, .297, lambda u, v, i=i: .0022*i+.004*u*u+.012*max(0, u-.4)**2, sign_id="sheet_log" if i == 4 else None, n=8); rot(t, z=88+R(-9, 9)); ps += move(t, -.06+R(-.01, .01), .0, .3135)
    return export("SM_Prop_Binders", ps, col='box')
def p_clipboard():
    ps = [box(.232, .322, .0032, (0, 0, .0016), "PlasticBlack", .0012, 2)]
    for i in range(4): ps += move(sheet(.210, .297, lambda u, v, i=i: .0011*i+.0045*max(0, -v-.2+.05*i)**2*(1+u*.7), sign_id="sheet_log" if i == 3 else None, rz=(-.8, .7, -.3, .2)[i]), 0, -.012, .0036)
    ps += [poly([(.118, .0030), (.160, .0030), (.160, .0045), (.150, .0105), (.140, .0120), (.128, .0085), (.118, .0052)], .125, 'X', (-.0625, 0, 0), "SteelRaw", .0008, 2), sweep([(-.066, .1485, .0125), (.066, .1485, .0125)], .0034, "SteelRaw", 10), sweep(fillet([(-.030, .150, .008), (-.030, .172, .010), (.030, .172, .010), (.030, .150, .008)], .012, 5), .0022, "SteelRaw", 8)]
    pen = [cyl(.0042, .118, (0, 0, 0), 'Z', "PlasticBlack", .0006, 12), lathe([(0, -.014), (.0010, -.014), (.0042, 0), (0, 0)], mat="SteelRaw", bv=0, n=12), cyl(.0046, .035, (0, 0, .088), 'Z', "PaintBlue", .0008, 12), sbox(.0016, .0030, .034, (0, .0058, .100), "SteelRaw", .0004)]
    orient(pen, (.072, -.070, .0118), (.12, 1, 0)); ps += pen+[sweep(curve([(.086, .048, .012), (.112, .085, .006), (.092, .125, .010), (.040, .150, .012)], 8), .0011, "PaintAccent", 5)]
    return export("SM_Prop_Clipboard", ps, col=None)
def p_papers():
    seed(12); ps = []; S = [("sheet_log", 1), (None, 0), ("poster_descale", 1), ("form_assay", 1), ("sheet_log", 1), (None, 0), ("poster_valve", 1), ("form_check", 0), ("sheet_log", 1), (None, 0), ("form_assay", 0)]
    pos = [(0, .02, 12), (-.20, .10, -31), (.19, -.06, 47), (.06, .24, -8), (-.12, -.20, 71), (.33, .16, 18), (-.36, -.07, 100), (.27, -.27, -52), (-.33, .27, 33), (.02, -.05, 60), (-.02, -.33, 5)]
    for i, ((sid, _), (x, y, a)) in enumerate(zip(S, pos)):
        c, d, e, f = R(.002, .012), R(-1, 1), R(.0, .030), R(.4, 1.6); z0 = .0006+.0016*i
        ps += move(sheet(.210, .297, lambda u, v, c=c, d=d, e=e, f=f, z0=z0: z0+c*(max(0, u*d+v*(1-abs(d))))**2+e*max(0, u+v-f)**2+.0008*(1+math.sin(3*u+2*v)), sign_id=sid, rz=a+R(-5, 5)), x, y, 0)
    # one balled up sheet
    from mathutils import noise
    bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=4, radius=1)
    for v in bm.verts: v.co *= .030*(1+.42*(noise.noise(v.co*2.6)+.6*abs(noise.noise(v.co*6.1))-.2))
    lo = min(v.co.z for v in bm.verts); ps.append(Part(hs._me(bm), "Paper", 0, raw=True, smooth=181).move(-.44, .10, -lo))
    return export("SM_Prop_Papers", ps, col=None)
def _page(w=.210, h=.297, sid=None, z0=.0006, curl=.008, d=.6, lift=0.0, f=.9, crease=0.0):
    """One loose sheet with its own curl; crease: folded once across the middle and opened again."""
    return sheet(w, h, lambda u, v: z0+curl*max(0, u*d+v*(1-abs(d)))**2+lift*max(0, u*(1 if d > 0 else -1)+v-f)**2+.0007*(1+math.sin(3*u+2*v+d*5))+crease*abs(v), sign_id=sid, n=14)
def p_papers_b():
    """Loose singles: sheets that slid across the floor one by one, one folded, one torn in half, one trodden on."""
    seed(31); ps = []
    L = [("form_assay", -.46, .16, 24, dict(curl=.016, d=.8)), (None, .08, .30, -63, dict(curl=.006, d=-.4)), ("form_check", .47, .02, 158, dict(curl=.020, d=-.7, lift=.02)), ("sheet_log", -.05, -.24, 97, dict(crease=.034, curl=.002)), (None, .33, -.36, 12, dict(curl=.012, d=.3))]
    for i, (sid, x, y, a, k) in enumerate(L): ps += move(rot(_page(sid=sid, **k), z=a), x, y, 0)
    ps += move(rot(_page(sid="form_assay", z0=.0030, curl=.010, d=-.5), z=71), -.37, .245, 0)                                # overlaps the first one
    # torn half: strip with a ragged edge
    n = 26; e = [(-.105+.210*i/n, .030+.018*math.sin(i*.55)+R(-.006, .006)) for i in range(n+1)]; ps.append(poly([(-.105, -.075), (.105, -.075)]+e[::-1], .0007, 'Z', mat="Paper", bv=0).rot(z=-38).move(-.28, -.20, .0010))
    return export("SM_Prop_PapersB", ps, col=None)
def p_papers_c():
    """A stack that slid off a desk: fanned pile with its folder, the last sheets shot ahead."""
    seed(47); ps = []; ids = ("form_check", None, "sheet_log", None, "form_assay", None, "form_check", None, "form_assay"); x = y = 0; a = 14
    f = [box(.235, .320, .0014, (0, 0, .0009), "PaintGreen", .0004, 1, slice=.08), poly([(-.030, 0), (.030, 0), (.024, .012), (-.024, .012)], .0014, 'Z', (.055, .1595, .0002), "PaintGreen", 0)]; ps += move(rot(f, z=a-3), -.17, .035, 0)
    for i, sid in enumerate(ids):
        t = i/(len(ids)-1); x, y = -.17+.46*t**1.5+R(-.006, .006), .035-.13*t**1.8+R(-.006, .006); a = 14+58*t**1.3+R(-3, 3)
        ps += move(rot(_page(sid=sid, z0=.0036+.0027*(len(ids)-1-i), curl=.005+.008*t, d=.5), z=a), x, y, 0)
    ps += move(rot(_page(sid=None, curl=.018, d=-.8), z=-24), .52, -.02, 0)
    clip = [box(.032, .010, .0012, (0, 0, .0006), "SteelDark", .0003, 1), sweep(fillet([(-.010, .004, .001), (-.014, .024, .003), (.014, .024, .003), (.010, .004, .001)], .004, 4), .0009, "SteelRaw", 6)]; ps += move(rot(clip, z=63), -.02, .27, 0)
    return export("SM_Prop_PapersC", ps, col=None)
def handset_part():
    """Receiver lying along X, cups facing down, z = 0 at the cup rims."""
    P = [(-.082, 0, .032), (-.070, 0, .044), (-.045, 0, .053), (0, 0, .056), (.045, 0, .053), (.070, 0, .044), (.082, 0, .032)]; q = [sweep(curve(P, 6), .013, "PlasticBlack", 14, radii=None)]
    cup = [(0, 0), (.0225, 0), (.0270, .003), (.0275, .014), (.0225, .030), (.0150, .042), (0, .045)]
    for s, a in ((-1, 10), (1, -10)): c = [lathe(cup, mat="PlasticBlack", bv=.0012, n=28), multi([((.010*math.cos(t), .010*math.sin(t), -.0002), (.003, .003, .0014)) for t in np.linspace(0, 2*math.pi, 7)[:-1]]+[((0, 0, -.0002), (.003, .003, .0014))], "SteelRaw")]; rot(c, y=a); q += move(c, s*.080, 0, .001)
    return q
def p_handset():
    w = .205; ps = [poly([(-.110, 0), (.105, 0), (.105, .070), (.088, .078), (.040, .070), (-.098, .030), (-.110, .022)], w, 'X', (-w/2, 0, 0), "PlasticGrey", .005, 3), box(w-.02, .19, .006, (0, 0, .0015), "Rubber", .002)]
    t = math.degrees(math.atan2(.040, .138)); f = lambda x, v: (x, -.029+v*math.cos(math.radians(t)), .050+v*math.sin(math.radians(t)))
    def top(parts, x, v, dz=0): rot(parts, x=t-90); a = math.radians(t); return move(parts, x, -.029+v*math.cos(a)-math.sin(a)*dz, .050+v*math.sin(a)+math.cos(a)*dz)
    ps += top([spoly(rect(.080, .100, ch=.006), .002, 'Y', (0, -.0015, 0), "PlasticBlack", .0008)], .040, -.008)
    for i in range(3):
        for j in range(4): ps += top([sbox(.017, .007, .014, (0, -.004, 0), "PlasticGrey", .0014), multi([((0, -.0078, 0), (.0045, .0012, .0060))], "PlasticBlack")], .040+.0225*(i-1), -.008-.0215*(j-1.5))
    for j in range(4): ps += top([sbox(.012, .006, .010, (0, -.003, 0), ("Lens", "EmisRed", "Lens", "Lens")[j], .0012), label(.032, .013, (.026, 0, 0), ("HALL", "PUMPS", "LAB", "LOCK")[j], "Paper", "PlasticBlack")], -.080, .030-.0215*j)
    ps += top([label(.080, .020, (0, 0, 0), "EXT  714", "Paper", "PlasticBlack")], -.050, -.066)
    # cradle and receiver, line cord and coil
    for s in (-1, 1): ps += [poly([(-.034, .062), (.034, .072), (.034, .096), (.026, .096), (.018, .080), (-.018, .078), (-.026, .092), (-.034, .092)], .050, 'X', (s*.080-.025, .066, 0), "PlasticGrey", .003)]
    r = handset_part(); rot(r, x=6); ps += move(r, 0, .066, .083)
    ps += [scyl(.0045, .012, (s*.060, .066, .076), 'Z', "PlasticBlack") for s in (-1, 1)]
    c = curve([(-.095, .062, .098), (-.128, .050, .060), (-.142, .010, .012), (-.150, -.050, .009), (-.138, -.100, .009), (-.112, -.085, .012), (-.100, -.060, .014)], 8); ps += [helix(c, .0062, .0017, .0046, k=8), *orient(scyl(.0042, .018, (0, 0, -.004), 'Z', "PlasticBlack"), (-.1015, -.063, .014), (1, .3, 0))]
    ps += [sweep(curve([(.060, .100, .012), (.064, .130, .004), (.090, .160, .0032), (.150, .165, .0032)], 6), .0026, "PlasticGrey", 6)]
    return export("SM_Prop_Handset", ps, col='box', meta=dict(note="cradle-type desk phone, cord loose to +X/+Y"))
def p_lamp():
    ps = [lathe([(0, 0), (.082, 0), (.085, .004), (.085, .012), (.076, .020), (.030, .027), (.022, .034), (0, .034)], mat="PaintGreen", bv=.002, n=40, seg=3), lathe([(0, -.0), (.080, -.0), (.080, .003), (0, .003)], mat="Rubber", bv=0, n=32), cyl(.012, .040, (0, 0, .030), 'Z', "SteelRaw", .002, 20), *pbtn((0, 0, 0), .007, "PaintRed")[0:0]]
    A, B_, C = Vector((0, 0, .072)), Vector((0, .150, .315)), Vector((0, -.130, .475))
    ps += [box(.030, .030, .040, (0, 0, .072), "PaintGreen", .004, 3)]
    def armp(a, b, off):
        d = (b-a).normalized(); n_ = Vector((0, -d.z, d.y)); q = []
        for x in (-off, off): q.append(sweep([a+Vector((x, 0, 0)), b+Vector((x, 0, 0))], .0042, "PaintGreen", 10))
        q.append(sweep([a+n_*.020, b+n_*.020], .0032, "PaintGreen", 8)); return q, d, n_
    q, d, n_ = armp(A, B_, .0125); ps += q
    for x in (-.021, .021): p0 = A+Vector((x, 0, 0))+d*.02+n_*.010; ps += [helix([p0+d*t for t in (.020, .060, .110)], .0050, .0010, .0026, "SteelRaw", 5), sweep([p0-d*.012, p0+d*.022], .0010, "SteelRaw", 5), sweep([p0+d*.108, p0+d*.185], .0010, "SteelRaw", 5)]
    q, d, n_ = armp(B_, C, .0125); ps += q
    ps += [poly([(.142, .285), (.166, .300), (.172, .325), (.155, .345), (.128, .345), (.122, .318), (.128, .295)], .008, 'X', (x-.004, 0, 0), "PaintGreen", .002) for x in (-.021, .021)]
    for c in (A, B_, C): ps += [cyl(.0095, .054, (c.x-.027, c.y, c.z), 'X', "SteelRaw", .002, 18)]
    # shade: spun steel cone with vented crown, socket and bulb
    sh = [lathe([(.018, .078), (.030, .070), (.040, .045), (.074, -.030), (.0775, -.034), (.0775, -.038), (.0745, -.038), (.0715, -.031), (.0375, .043), (.028, .067), (.018, .074), (.018, .078)], mat="PaintGreen", bv=.0007, n=40), lathe([(0, .110), (.014, .110), (.019, .104), (.021, .060), (0, .060)], mat="PaintGreen", bv=.0015, n=28), lathe([(0, -.022)]+[(.0235*math.cos(a), .002+.0235*math.sin(a)) for a in np.linspace(-1.35, .9, 10)]+[(.0135, .034), (.0135, .060), (0, .060)], mat="EmisWarm", bv=0, n=24)]
    sh += [sbox(.010, .0015, .018, (.0215*math.cos(a), .0215*math.sin(a), .082), "PlasticBlack", 0).rot(z=0) for a in ()]+[box(.024, .012, .05, (0, .026, .080), "PaintGreen", .003), scyl(.005, .012, (0, 0, .110), 'Z', "PlasticBlack")]
    rot(sh, x=-28); ps += move(sh, 0, C.y-.012, C.z-.090)
    ps += [sweep(curve([(0, -.105, .474), (.010, -.05, .460), (.012, .05, .400), (.014, .135, .325), (.012, .10, .20), (.012, .045, .075), (.010, .070, .030), (.030, .120, .0035), (.085, .150, .0035), (.120, .120, .0085)], 7), .0026, "PlasticBlack", 7)]+move(rot([box(.026, .040, .020, (0, 0, .010), "PlasticBlack", .004, 3), *[scyl(.0022, .018, (a, .019, .010), 'Y', "Brass", .0004, 10) for a in (-.0065, .0065)]], z=-131), .133, .108, 0)
    return export("SM_Prop_DeskLamp", ps, col=[((0, 0, .02), (.17, .17, .04))], meta=dict(bulb=[0, round(C.y-.012, 3), round(C.z-.10, 3)], aim="down and slightly towards -Y"))
def p_headset():
    ps = []; r = .074; H = .098
    band = [Vector((r*1.02*math.cos(a), 0, H+r*math.sin(a))) for a in np.linspace(-.25, math.pi+.25, 34)]
    for y in (-.0075, .0075): ps.append(sweep([b+Vector((0, y, 0)) for b in band], .0019, "SteelRaw", 7))
    ps += [pad(.095, .030, .013, .006, .001, "Rubber", (0, 0, 0), wr=.0004, cuts=12)][:0]
    pd = curve([Vector((r*1.0*math.cos(a), 0, H+r*.99*math.sin(a))) for a in np.linspace(.75, math.pi-.75, 12)], 3); ps += [sweep([b+Vector((0, y, 0)) for b in pd], .0068, "Rubber", 10) for y in (-.009, 0, .009)]
    for s in (-1, 1):
        ps += [sbox(.007, .024, .046, (s*(r+.0035), 0, H-.026), "PlasticBlack", .002), *[sweep([(s*(r+.0035), y, H-.045), (s*(r+.0045), y*1.9, H-.075)], .0018, "SteelRaw", 6) for y in (-.0075, .0075)], scyl(.004, .034, (s*(r+.0045), -.017, .030), 'Y', "SteelRaw", 0, 10)]
        ax = 'X' if s > 0 else '-X'; ps += [lathe([(0, 0), (.0335, 0), (.036, .004), (.036, .014), (.028, .024), (.012, .027), (0, .027)], (s*.058, 0, .030), ax, "PlasticBlack", .0014, 32), lathe([(.013, -.016), (.030, -.016), (.0355, -.010), (.0355, -.003), (.030, .002), (.013, .002), (.013, -.016)], (s*.058, 0, .030), ax, "Rubber", .003, 32, 3), lathe([(0, -.004), (.014, -.004), (.014, 0), (0, 0)], (s*.058, 0, .030), ax, "Fabric", 0, 20), scyl(.010, .0015, (s*.0855, 0, .030), ax, "PaintAccent", .0004, 20)]
    boom = curve([(-.084, 0, .030), (-.088, -.030, .010), (-.076, -.070, -.012), (-.045, -.095, -.022)], 8); ps += [sweep(boom, .0021, "SteelRaw", 7), lathe([(0, -.010), (.0055, -.010), (.0075, -.006), (.0075, .008), (.005, .012), (0, .012)], (-.045, -.095, -.022), 'X', "Rubber", .001, 16)]
    rot(ps, x=-101); ps = move(ps, 0, -.060, 0); lo = .0385
    e = Vector((.092, -.045, .012)); CORD = [helix(curve([(.074, -.052, .030), (.110, -.080, .012), (.125, -.040, .008), (.120, .030, .008), (.085, .075, .008)], 7), .0055, .0015, .0044, k=8), scyl(.0045, .030, (.080, .078, .0055), '-X', "PlasticBlack")]+[scyl(.0030, .016, (.050, .078, .0055), '-X', "Brass", .0004, 10)]
    # settle on the desk: lowest vertex of the cups touches z = 0
    lo = min((p.M @ v.co).z for p in ps for v in p.me.vertices); move(ps, 0, 0, -lo)
    ps += CORD
    return export("SM_Prop_Headset", ps, col=None)
def p_keyboard():
    ps = keyboard(.45, brk=(38,)); ps += [helix(curve([(-.12, .078, .014), (-.125, .105, .009), (-.09, .128, .008), (.02, .134, .008), (.10, .150, .008)], 7), .0050, .0016, .0045, k=8), sbox(.022, .016, .010, (-.12, .080, .014), "PlasticBlack", .002)]
    return export("SM_Prop_Keyboard", ps, col=None)
def p_thermos():
    ps = [lathe([(0, 0), (.040, 0), (.043, .003), (.043, .022), (.0415, .024), (.0415, .026), (0, .026)], mat="SteelRaw", bv=.0012, n=44), lathe([(0, .024), (.0425, .024), (.0425, .196), (.0405, .206), (.034, .222), (.0315, .226), (0, .226)], mat="PaintGreen", bv=.0015, n=44, seg=3)]
    ps += [lathe([(.0423, z), (.0437, z+.0015), (.0437, z+.0045), (.0423, z+.006), (.0415, z+.003), (.0423, z)], mat="SteelRaw", bv=0, n=44) for z in (.046, .178)]
    cup = [(0, .222), (.0335, .222), (.0345, .225), (.0355, .275), (.0335, .284), (.028, .288), (0, .288)]; ps.append(lathe(cup, mat="SteelRaw", bv=.0012, n=44)); ps += [lathe([(.0346, .232+.006*i), (.0358, .2335+.006*i), (.0346, .235+.006*i), (.0338, .2335+.006*i), (.0346, .232+.006*i)], mat="SteelRaw", bv=0, n=40) for i in range(3)]
    q = fillet([(.040, 0, .172), (.078, 0, .172), (.078, 0, .070), (.040, 0, .070)], .020, 6); ps += [sweep([p+Vector((0, y, 0)) for p in q], .0042, "PlasticBlack", 8) for y in (-.0055, 0, .0055)]
    ps += [lathe([(.0418, z-.007), (.0436, z-.007), (.0436, z+.007), (.0418, z+.007), (.0418, z-.007)], mat="SteelRaw", bv=.0004, n=44) for z in (.172, .070)]
    # shallow dent and a strip of cloth tape with a name
    ps += [_raw(("tape",), lambda: lathe([(.0424, .110), (.0431, .110), (.0431, .128), (.0424, .128), (.0424, .110)], bv=0, n=44), "Paper")]
    ps += [multi([((0, -.0433, .119), (.0040*R(.7, 1.6), .0010, .0075)) for _ in (0,)], "PlasticBlack").rot(z=-14*i+24) for i in range(4)]
    return export("SM_Prop_Thermos", ps, col=None)

# ====================================================================== previews
def soften():
    """Preview only: quieter wear so that form can be judged."""
    for m in hs._mat_cache.values():
        for n in m.node_tree.nodes:
            if n.type == 'MATH' and n.operation == 'MULTIPLY_ADD': n.inputs[2].default_value = -1.06
def figure(x, y):
    """1.75 m scale figure (preview only)."""
    o = build("scale", [lathe([(0, 0), (.14, 0), (.17, .12), (.17, .80), (.22, .95), (.23, 1.38), (.10, 1.47), (.105, 1.62), (.09, 1.71), (0, 1.75)], (x, y, 0), 'Z', "Lens", .02, 24)], ao=False, wn=False); return o

VIEWS = {
    "SM_Ctrl_Console": [("console", (-1.75, -2.0, 1.72), (.0, 0, .72), 52, None), ("console_desk", (.10, -1.02, 1.42), (-.18, .1, .95), 62, None), ("console_panel", (.86, -.62, 1.36), (.74, .12, .97), 58, None), ("console_rear", (1.7, 2.0, 1.5), (0, 0, .6), 50, None), ("console_knee", (-.1, -1.5, .75), (-.1, 0, .42), 60, None)],
}
VIEWS.update({
    "SM_Ctrl_ConsoleEnd": [("consoleend", (-1.0, -1.55, 1.75), (.02, .05, .82), 50, None), ("consoleend_top", (.05, -.75, 1.62), (.02, .16, 1.05), 60, None), ("consoleend_rear", (1.1, 1.6, 1.4), (.1, .2, .7), 50, None)],
    "SM_Ctrl_Breaker": [("breaker", (-1.35, -2.85, 1.65), (.10, 0, 1.06), 52, (1.15, -.3), (1100, 1100)), ("breaker_mech", (-.50, -1.45, 1.55), (.05, -.3, 1.24), 62, None), ("breaker_bus", (-.72, -1.10, 1.62), (-.50, -.1, 1.45), 66, None), ("breaker_meter", (.40, -1.25, 1.55), (.52, -.2, 1.42), 68, None)],
    "SM_Ctrl_BreakerLever": [("breakerlever", (-.75, -1.1, .62), (0, 0, .28), 42, None)],
    "SM_Ctrl_Rack": [("rack", (-1.1, -2.6, 1.6), (.12, 0, 1.03), 52, (.8, -.1), (1100, 1100))],
    "SM_Ctrl_RackOpen": [("rackopen", (.75, -2.6, 1.6), (-.12, 0, 1.02), 52, None, (1100, 1100)), ("rackopen_close", (.10, -1.0, 1.45), (.02, -.1, 1.30), 62, None), ("rackopen_low", (.25, -1.0, .75), (0, -.2, .45), 60, None)],
})
VIEWS.update({
    "SM_Ctrl_Chair": [("chair", (-.95, -1.35, 1.25), (0, .02, .52), 48, None, (1000, 1000)), ("chair_seat", (-.45, -.75, 1.05), (0, 0, .55), 55, None), ("chair_rear", (.9, 1.2, .9), (0, .05, .5), 48, None, (1000, 1000))],
    "SM_Ctrl_Mimic": [("mimic", (-.5, -2.5, .15), (0, 0, .02), 62, None), ("mimic_close", (.15, -.85, -.12), (.38, 0, -.22), 65, None), ("mimic_left", (-.55, -.9, .1), (-.60, 0, .03), 65, None)],
    "SM_Ctrl_GlazingCheek": [("glazingcheek", (-3.2, -1.6, 1.7), (0, .1, 1.7), 60, None, (900, 1100))],
    "SM_Ctrl_Glazing": [("glazing", (-1.5, -3.3, 1.65), (0, .2, 1.70), 58, (1.0, -.75), (1100, 1100)), ("glazing_close", (-.75, -1.05, 1.55), (-.15, .1, .85), 65, None), ("glazing_top", (.4, -1.2, 1.7), (0, .2, 2.95), 60, None)],
})
VIEWS.update({
    "SM_Ctrl_WallA": [("walla", (-.5, -3.3, 1.65), (0, 0, 1.72), 58, (1.45, -.6), (1100, 1100)), ("walla_close", (.35, -1.05, 1.55), (.72, .05, 1.30), 62, None), ("walla_top", (-.3, -1.4, 1.65), (0, .1, 2.60), 70, None)],
    "SM_Ctrl_WallB": [("wallb", (.5, -3.3, 1.65), (0, 0, 1.72), 58, (-1.45, -.6), (1100, 1100)), ("wallb_close", (-.35, -1.05, 1.55), (-.55, .1, 1.30), 66, None)],
    "SM_Ctrl_Ceil": [("ceil", (-.9, -1.9, -1.75), (.05, .05, 0), 72, None), ("ceil_close", (.1, -1.2, -.75), (.35, -.45, 0), 66, None)],
    "SM_Ctrl_CeilOpen": [("ceilopen", (.75, -1.5, -1.75), (-.25, .45, -.05), 72, None), ("ceilopen_close", (-.1, -.15, -.95), (-.55, .85, .15), 70, None)],
    "SM_Ctrl_Floor": [("floor", (-1.5, -2.0, 1.6), (0, -.05, 0), 60, None)],
    "SM_Ctrl_FloorOpen": [("flooropen", (-1.3, -1.55, 1.55), (-.1, .15, -.05), 58, None), ("flooropen_close", (-.60, -.42, .75), (-.28, .33, -.15), 62, None)],
})
def pv(n, d, h, f=40): return [(n, (-d*.62, -d, h+d*.55), (0, 0, h), f, None)]
VIEWS.update({"SM_Prop_Mug": pv("mug", .30, .045), "SM_Prop_Binders": pv("binders", 1.0, .16), "SM_Prop_Clipboard": pv("clipboard", .50, .005), "SM_Prop_Papers": pv("papers", 1.3, .0, 46), "SM_Prop_PapersB": pv("papersb", 1.3, .0, 50), "SM_Prop_PapersC": pv("papersc", 1.3, .0, 50), "SM_Prop_Handset": pv("handset", .55, .04), "SM_Prop_DeskLamp": [("desklamp", (-1.05, -.85, .55), (0, .02, .23), 40, None)], "SM_Prop_Headset": pv("headset", .46, .02), "SM_Prop_Keyboard": pv("keyboard", .60, .01), "SM_Prop_Thermos": pv("thermos", .62, .14)})
BUILD = {"SM_Ctrl_Console": console, "SM_Ctrl_ConsoleEnd": console_end, "SM_Ctrl_BreakerLever": lever, "SM_Ctrl_Breaker": breaker, "SM_Ctrl_Rack": rack, "SM_Ctrl_RackOpen": lambda: rack(True), "SM_Ctrl_Chair": chair, "SM_Ctrl_Mimic": mimic, "SM_Ctrl_MimicOn": lambda: mimic(True), "SM_Ctrl_GlazingGlass": glazing_glass, "SM_Ctrl_Glazing": glazing, "SM_Ctrl_GlazingCheek": glazing_cheek,
         "SM_Ctrl_WallA": wall_a, "SM_Ctrl_WallB": wall_b, "SM_Ctrl_Ceil": ceil, "SM_Ctrl_CeilOpen": lambda: ceil(True), "SM_Ctrl_Floor": floor, "SM_Ctrl_FloorOpen": lambda: floor(True),
         "SM_Prop_Mug": p_mug, "SM_Prop_Binders": p_binders, "SM_Prop_Clipboard": p_clipboard, "SM_Prop_Papers": p_papers, "SM_Prop_PapersB": p_papers_b, "SM_Prop_PapersC": p_papers_c, "SM_Prop_Handset": p_handset, "SM_Prop_DeskLamp": p_lamp, "SM_Prop_Headset": p_headset, "SM_Prop_Keyboard": p_keyboard, "SM_Prop_Thermos": p_thermos}

def load(name):
    """Re-import an exported FBX (also proves that the file is usable)."""
    if name not in _ld:
        old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, name+".fbx")); new_ = [o for o in bpy.data.objects if o not in old]
        ob = next(o for o in new_ if not o.name.startswith("UCX")); bpy.context.view_layer.update(); me = ob.data; me.transform(ob.matrix_world); me.name = name
        for i, m in enumerate(me.materials): me.materials[i] = material(m.name.split(".")[0])
        for o in new_: bpy.data.objects.remove(o)
        _ld[name] = me
    return _ld[name]
_ld = {}
def put(name, x=0, y=0, z=0, rz=0, rx=0):
    o = bpy.data.objects.new(name, load(name)); bpy.context.scene.collection.objects.link(o); o.location = (x, y, z); o.rotation_euler = (math.radians(rx), 0, math.radians(rz)); return o
def assembled():
    O = []
    for i, x in enumerate((-2.5, 0, 2.5)):
        O += [put("SM_Ctrl_Glazing", x, 2.5), put("SM_Ctrl_GlazingGlass", x, 2.5)]
        for j, y in enumerate((1.25, -1.25, -3.75)): O += [put("SM_Ctrl_FloorOpen" if (i, j) == (1, 1) else "SM_Ctrl_Floor", x, y, 0, 90*((i+j) % 2)), put("SM_Ctrl_CeilOpen" if (i, j) == (1, 1) else "SM_Ctrl_Ceil", x, y, 3.5)]
    O += [put("SM_Ctrl_GlazingCheek", 3.75, 2.5), put("SM_Ctrl_GlazingCheek", -3.81, 2.5)]
    for y, n in ((1.25, "SM_Ctrl_WallA"), (-1.25, "SM_Ctrl_WallB"), (-3.75, "SM_Ctrl_WallA")): O.append(put(n, -3.75, y, 0, 90))
    for y in (1.25, -1.25, -3.75): O.append(put("SM_Ctrl_WallA", 3.75, y, 0, -90))
    O += [put("SM_Ctrl_Mimic", 3.70, .10, 1.70, -90), put("SM_Ctrl_Console", -.20, 1.35), put("SM_Ctrl_ConsoleEnd", 1.62, 1.35), put("SM_Ctrl_Chair", -.62, .32, 0, 196), put("SM_Ctrl_Chair", 1.25, .10, 0, 118)]
    O += [put("SM_Ctrl_Breaker", 3.38, -2.45, 0, -90), put("SM_Ctrl_BreakerLever", 3.38+PIV[1], -2.45, PIV[2], -90)]; O[-1].rotation_euler = (Matrix.Rotation(math.radians(-90), 4, 'Z') @ Matrix.Rotation(math.radians(160), 4, 'X')).to_euler()
    O += [put("SM_Ctrl_Rack", -3.33, 1.90, 0, 90), put("SM_Ctrl_RackOpen", -3.33, 1.06, 0, 90)]
    d = .748; O += [put("SM_Prop_Mug", .42, 1.02, d, 40), put("SM_Prop_Clipboard", .66, 1.10, d, -12), put("SM_Prop_Handset", .08, 1.13, d, 8), put("SM_Prop_Papers", .35, -.35, 0, 30), put("SM_Prop_DeskLamp", 1.92, 1.17, d, -25), put("SM_Prop_Headset", 1.45, 1.10, d, 30), put("SM_Prop_Thermos", 2.35, 2.36, .765, 10), put("SM_Prop_Binders", .2, 2.36, .765)]
    soften(); return O
if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []; flags = {a for a in args if a in ("noshot", "asm", "stat")}; names = [a for a in args if a not in flags and a in BUILD]
    only = {a for a in args if a not in flags and a not in BUILD}                                                     # any other word filters the preview names
    if "asm" in flags:
        O = assembled(); L = [((x, y, 3.40), 26, (.95, .97, 1), 1.1) for x in (-2.5, 0, 2.5) for y in (1.25, -3.75)]+[((0, 6.5, 4.5), 260, (.65, .82, 1), 3)]
        for nm, c, t, f in (("asm", (1.55, -3.6, 1.65), (-.9, 1.6, 1.25), 72), ("asm_right", (-1.9, -1.9, 1.65), (2.6, .3, 1.25), 74), ("asm_desk", (-.15, .10, 1.62), (.05, 1.75, .95), 72)):
            if not only or nm in only: shot("control_"+nm, c, t, O, f, floor=False, lights=[(p, e, col, sz) for p, e, col, sz in L], ambient=.10, samples=96, res=(1600, 900))
    for n in names or ([] if "asm" in flags else list(BUILD)):
        seed(sum(map(ord, n))); o = BUILD[n](); soften()
        if "stat" in flags:
            for k, v in sorted(STAT.items(), key=lambda t: -t[1][1])[:14]: print("   ", v, k)
        STAT.clear()
        if "noshot" in flags: continue
        for v in VIEWS.get(n, []):
            if only and v[0] not in only: continue
            fig = [figure(*v[4])] if v[4] else []
            if n == "SM_Ctrl_Glazing" and "SM_Ctrl_GlazingGlass" in REG: fig.append(REG["SM_Ctrl_GlazingGlass"].copy()); bpy.context.scene.collection.objects.link(fig[-1])
            if n == "SM_Ctrl_Breaker" and "SM_Ctrl_BreakerLever" in REG: l = REG["SM_Ctrl_BreakerLever"].copy(); l.location = PIV; l.rotation_euler.x = math.radians(12 if v[0] == "breaker_mech" else 160); bpy.context.scene.collection.objects.link(l); fig.append(l)
            shot("control_"+v[0], v[1], v[2], [o]+fig, v[3], ambient=.30, samples=40, key=.62, res=v[5] if len(v) > 5 else (1280, 720), floor="Ceil" not in n and "Mimic" not in n,
                 lights=[((-1.2, -1.6, -2.2), 130, (1, .95, .88), .8), ((1.6, .6, -2.0), 60, (.7, .85, 1), .8)] if "Ceil" in n else None)
            for f in fig: bpy.data.objects.remove(f)
