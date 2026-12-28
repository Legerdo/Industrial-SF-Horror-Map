"""SKM_Suit: worn industrial pressure suit of a deep-brine extraction technician, skinned to the UE5 Manny skeleton.
Run:   python Tools/bl.py Art/kits/suit.py [clay] [noshot] [only=<shot,shot>]      (writes Art/out_skel/SKM_Suit.fbx/.json and Art/preview/suit_*.png)
Check: python Tools/bl.py Art/kits/suit.py check                                   (re-imports the exported FBX and compares it with manny_bones.json)

Space: metres, Z up, the suit faces -Y, its left hand is at +X (component space of Manny with Y mirrored, which the FBX path undoes).
How it is made
  body     Manny -> signed distance grid; the garment starts as an offset of it with loose, straight-cut limbs
  cloth    a small position-based cloth solver drapes the garment. Its rest shape is longer than the body along every limb, so the
           fabric has to buckle between belt, straps, boot tops and cuffs; that is where all the folds come from
  sewing   patches, seams and the storm flap are cut out of the draped mesh along exact iso-lines and raised; stitches follow them
  rigid    helmet, pack, harness hardware, belt gear, pads and soles are hs.py parts, one bone each
  skin     weights come from the Manny surface, are smoothed on the garment and limited to four influences"""
import sys, os, time, json, hashlib, inspect
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import openvdb as vdb
import doorlock as dl                                   # suit family: helmet, gauges, straps and small hardware live there
import hs
from hs import *
from hs import _me, _axis
from doorlock import aim, tf, torus, grab, gauge, ribbon, cr, sup, rr, loft, mark, gland, fillet
from mathutils import noise
from mathutils.bvhtree import BVHTree
T0 = time.time()
def T(m): print(f"[{time.time()-T0:5.1f}s] {m}", flush=True)
OUTS = os.path.join(ROOT, "Art", "out_skel"); CACHE = os.path.join(OUTS, "_cache"); MANNY = os.path.join(ROOT, "Game", "Saved", "manny_fit.fbx")
hs.MATS["SuitFabric"] = ((.235, .205, .150), 0, .88, 0)                     # preview colour only
SLOTS = ["SuitFabric", "Fabric", "Rubber", "PaintWhite", "PaintAccent", "PaintDark", "SteelDark", "SteelRaw", "Stainless", "PlasticBlack", "Lens", "Sign"]
A3 = lambda *p: np.array(p, np.float64)
# All cloth shares one material (M_Suit). The blue channel of the vertex colour says which cloth it is: quarter 0 canvas, 1 dark reinforcement, 2 webbing, 3 reflective tape; the rest of the value varies the shade
CANVAS, PATCH, WEB, TAPE = range(4); CLOTH_SLOTS = ("SuitFabric", "Fabric")
def dye(k, r): return (k+.12+.76*np.asarray(r, np.float64))/4

# ================================================================== skeleton landmarks (metres, left side)
HIP, KNEE, ANKLE, BALL = A3(.0997, -.0254, .9354), A3(.1233, -.0260, .5027), A3(.1409, .0099, .0824), A3(.1578, -.1393, .0075)
SHO, ELB, WRI = A3(.1901, .0256, 1.4358), A3(.3501, .0191, 1.2089), A3(.4777, -.1570, 1.0447)
L1 = np.linalg.norm(ELB-SHO); D1 = (ELB-SHO)/L1; L2 = np.linalg.norm(WRI-ELB); D2 = (WRI-ELB)/L2
RING_Z, RING_Y = 1.548, -.012                                               # neck ring plane
BELT_Z = .985
def ss(a, b, x): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
def unit(v): return v/np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)
def smin(a, b, k): h = np.clip(.5+.5*(b-a)/k, 0, 1); return b+(a-b)*h-k*h*(1-h)
def smax(a, b, k): return -smin(-a, -b, k)

class Grid:
    """Scalar field on a regular grid with trilinear sampling and nearest-voxel gradients."""
    def __init__(s, a, h, lo): s.a, s.h, s.lo = a.astype(np.float32), h, np.asarray(lo, np.float64); s.n = np.array(a.shape); s.g = None
    def __call__(s, P):
        q = (P-s.lo)/s.h; i = np.clip(np.floor(q).astype(np.int32), 0, s.n-2); f = q-i; r = 0
        for c in range(8):
            d = [(c >> k) & 1 for k in range(3)]; w = 1
            for k in range(3): w = w*(f[:, k] if d[k] else 1-f[:, k])
            r = r+w*s.a[i[:, 0]+d[0], i[:, 1]+d[1], i[:, 2]+d[2]]
        return r
    def grad(s, P):
        if s.g is None: s.g = np.stack(np.gradient(s.a, s.h), -1).astype(np.float32)
        q = np.clip(np.round((P-s.lo)/s.h).astype(np.int32), 0, s.n-1); return unit(s.g[q[:, 0], q[:, 1], q[:, 2]])
    def project(s, P, level=0., it=6):
        P = np.array(P, float)
        for _ in range(it): P = P-s.grad(P)*(s(P)-level)[:, None]*.9
        return P
    def mesh(s, iso=0., h=None):
        """Quad mesh of an iso-surface, optionally resampled to another voxel size."""
        a, hh = s.a, s.h
        if h and abs(h-s.h) > 1e-6:
            m = (s.n*s.h/h).astype(int)-1; Q = np.stack(np.meshgrid(*[np.arange(k) for k in m], indexing='ij'), -1).reshape(-1, 3)*h+s.lo; a = np.concatenate([s(q) for q in np.array_split(Q, 24)]).reshape(m); hh = h
        g = vdb.FloatGrid(2.0); g.copyFromArray(np.ascontiguousarray(a, np.float32)); g.transform = vdb.createLinearTransform([[hh, 0, 0, 0], [0, hh, 0, 0], [0, 0, hh, 0], [*s.lo, 1]])
        V, t, q = g.convertToPolygons(iso, 0.); V = np.array(V, np.float64); q = np.array(q).astype(np.int64)
        return V, q if (vnormals(V, q)*s.grad(V)).sum() > 0 else q[:, ::-1]      # the outside is where the field grows; inside-out cloth is culled in the game and shades itself black
def blur(a, k):
    for ax in range(3):
        for _ in range(k): a = (np.roll(a, 1, ax)+2*a+np.roll(a, -1, ax))*.25
    return a
def axes(lo, n, h):
    I = np.stack(np.meshgrid(*[np.arange(k, dtype=np.float32) for k in n], indexing='ij'), -1)*np.float32(h)+np.asarray(lo, np.float32); return I[..., 0], I[..., 1], I[..., 2]
def cone_chain(X, Y, Z, P, R, k=0., zs=1.):
    """Distance to a chain of round cones. zs > 1 flattens the section vertically."""
    d = None
    for a, b, ra, rb in zip(P, P[1:], R, R[1:]):
        a, b = np.array(a, np.float32), np.array(b, np.float32); ab = b-a; t = np.clip(((X-a[0])*ab[0]+(Y-a[1])*ab[1]+(Z-a[2])*ab[2])/(ab@ab), 0, 1)
        q = np.sqrt((X-a[0]-t*ab[0])**2+(Y-a[1]-t*ab[1])**2+((Z-a[2]-t*ab[2])*zs)**2)-(ra+(rb-ra)*t); d = q if d is None else (smin(d, q, k) if k else np.minimum(d, q))
    return d

# ================================================================== mesh helpers (numpy)
def edges_of(F):
    n = F.shape[1]; e = np.sort(np.concatenate([F[:, [i, (i+1) % n]] for i in range(n)]), 1); k = e[:, 0]*(1 << 32)+e[:, 1]; u, c = np.unique(k, return_counts=True); return np.stack([u >> 32, u & 0xffffffff], 1), c
def vnormals(V, F):
    a, b, c = V[F[:, 0]], V[F[:, 1]], V[F[:, 2]]; n = np.cross(b-a, c-a)
    if F.shape[1] == 4: n = np.cross(V[F[:, 2]]-V[F[:, 0]], V[F[:, 3]]-V[F[:, 1]])
    N = np.stack([np.bincount(F.ravel(), np.repeat(n[:, k], F.shape[1]), len(V)) for k in range(3)], 1); return unit(N)
def lap(V, e, k, lam=.5, fix=None):
    n = len(V); deg = np.maximum(np.bincount(e.ravel(), minlength=n), 1)
    for _ in range(k):
        s = np.stack([np.bincount(e[:, 0], V[e[:, 1], c], n)+np.bincount(e[:, 1], V[e[:, 0], c], n) for c in range(V.shape[1])], 1); d = (s/deg[:, None]-V)*lam
        if fix is not None: d[fix] = 0
        V = V+d
    return V
def taubin(V, e, k):
    for _ in range(k): V = lap(V, e, 1, .55); V = lap(V, e, 1, -.57)
    return V
def compact(F, *A):
    u = np.unique(F); m = -np.ones(len(A[0]), np.int64); m[u] = np.arange(len(u)); return (m[F], *[a[u] for a in A])
def mesh_of(V, F, name="t"):
    me = bpy.data.meshes.new(name); me.from_pydata(np.asarray(V, float).tolist(), [], [list(f) for f in np.asarray(F).tolist()]); me.update(); return me
def read(me):
    v = np.empty(len(me.vertices)*3, np.float32); me.vertices.foreach_get('co', v); me.calc_loop_triangles(); t = np.empty(len(me.loop_triangles)*3, np.int32); me.loop_triangles.foreach_get('vertices', t); return v.reshape(-1, 3).astype(float), t.reshape(-1, 3).astype(np.int64)
def evaluated(me, *mods):
    """Apply modifiers given as (type, {settings}) to a mesh; returns the new mesh."""
    o = bpy.data.objects.new("t", me); bpy.context.scene.collection.objects.link(o)
    for t, kw in mods:
        m = o.modifiers.new("m", t)
        for k, v in kw.items(): setattr(m, k, v)
    bpy.context.view_layer.update(); r = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(o); return r
class Surf:
    """Triangle surface with nearest-point lookup and barycentric transfer of vertex data."""
    def __init__(s, V, F): s.V, s.F = V, F; s.t = BVHTree.FromPolygons(V.tolist(), F.tolist(), all_triangles=True); s.N = vnormals(V, F)
    def near(s, P):
        idx = np.empty(len(P), np.int64); Q = np.empty((len(P), 3)); f = s.t.find_nearest
        for i, p in enumerate(P.tolist()): q, _, j, _ = f(p); idx[i] = j; Q[i] = q
        A, B, C = (s.V[s.F[idx, k]] for k in range(3)); u, v, w = B-A, C-A, Q-A; d00, d01, d11, d20, d21 = (u*u).sum(1), (u*v).sum(1), (v*v).sum(1), (w*u).sum(1), (w*v).sum(1)
        den = np.maximum(d00*d11-d01*d01, 1e-18); b = np.clip((d11*d20-d01*d21)/den, 0, 1); c = np.clip((d00*d21-d01*d20)/den, 0, 1); a = np.clip(1-b-c, 0, 1); W = np.stack([a, b, c], 1); return idx, W/W.sum(1, keepdims=True), Q
    def take(s, idx, W, A): return (A[s.F[idx]]*W.reshape(*W.shape, *([1]*(A.ndim-1)))).sum(1)
    def ray(s, o, d): h = s.t.ray_cast(Vector(o), Vector(d)); return None if h[0] is None else (np.array(h[0]), np.array(h[1]))

# ================================================================== limb coordinates of the undraped garment
def leg_axis(z): return np.interp(z, [.0, .20, .34, .50, .70, .90], [.150, .139, .133, .123, .114, .105]), np.interp(z, [.0, .20, .34, .50, .70, .90], [.006, .004, -.004, -.028, -.030, -.012])
def leg_uv(P):
    """angle round the leg (0 front, +90 outside, 180 back, -90 inside) and height"""
    x = np.abs(P[:, 0]); ax, ay = leg_axis(P[:, 2]); return np.degrees(np.arctan2(x-ax, -(P[:, 1]-ay))), P[:, 2]
_o = -(D2-D1); _o = _o/np.linalg.norm(_o)
def arm_uv(P):
    """length along the arm from the shoulder joint, angle round it (0 = point of the elbow, 180 = crook), membership 0..1, radius"""
    q = P.copy(); q[:, 0] = np.abs(q[:, 0]); u = (q-SHO)@A3(.817, 0, .577); m = ss(-.115, -.085, u); t1 = (q-SHO)@D1; t2 = (q-ELB)@D2; up = t2 > 0
    t = np.where(up, L1+t2, np.minimum(t1, L1)); D = np.where(up[:, None], D2, D1); C = np.where(up[:, None], ELB+D2*t2[:, None], SHO+D1*np.minimum(t1, L1)[:, None]); r = q-C; r = r-(r*D).sum(1, keepdims=True)*D
    o = unit(_o-(D@_o)[:, None]*D); h = np.cross(D, o); return t, np.degrees(np.arctan2((r*h).sum(1), (r*o).sum(1))), m, np.linalg.norm(r, axis=1)
def arm_tex(P):
    """arm_uv without the jump at the elbow: length and angle that stay continuous through the bend (texture coordinates only)"""
    q = P.copy(); q[:, 0] = np.abs(q[:, 0]); v = q-ELB; n = unit(D1+D2); c = float(D1@n); p = unit(D2-D1); sb = float(D2@p); a = v@n; k = np.tanh(a/.055)
    D = unit(D1*(.5-.5*k)[:, None]+D2*(.5+.5*k)[:, None]); r = v-(v*D).sum(1, keepdims=True)*D; o = unit(_o-(D@_o)[:, None]*D); h = np.cross(D, o); return L1+a*c+k*(v@p)*sb-.85*np.maximum(np.linalg.norm(r, axis=1)-.082, 0)*ss(.12, .04, L1+a*c+k*(v@p)*sb), np.degrees(np.arctan2((r*h).sum(1), (r*o).sum(1)))

# ================================================================== body and garment fields
H = .006; LO = A3(-.66, -.30, .0); NG = (220, 92, 278)
def load_manny():
    bpy.ops.import_scene.fbx(filepath=MANNY); arm = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); ob = bpy.data.objects["SKM_Manny_Simple_LOD1"]
    V, F = read(ob.data); V /= 100; names = [g.name for g in ob.vertex_groups]; W = np.zeros((len(V), len(names)), np.float32)
    for v in ob.data.vertices:
        for g in v.groups: W[v.index, g.group] = g.weight
    W /= np.maximum(W.sum(1, keepdims=True), 1e-9)
    M = arm.matrix_world.copy(); arm.parent = None; arm.matrix_world = M
    for o in [o for o in bpy.data.objects if o is not arm]: bpy.data.objects.remove(o)
    for m in list(bpy.data.materials): bpy.data.materials.remove(m)
    return arm, V, F, names, W
def fields(BV, BF):
    """body distance, garment distance, collider (body + boot tops + glove cuffs)"""
    tr = vdb.createLinearTransform([[H, 0, 0, 0], [0, H, 0, 0], [0, 0, H, 0], [*LO, 1]]); g = vdb.FloatGrid.createLevelSetFromPolygons(BV.astype(np.float32), triangles=BF.astype(np.uint32), transform=tr, exBandWidth=16., inBandWidth=8.)
    sd = np.zeros(NG, np.float32); g.copyToArray(sd); sd = blur(sd, 6); X, Y, Z = axes(LO, NG, H); X = np.abs(X)
    legs = cone_chain(X, Y, Z, [(.105, -.012, .90), (.115, -.030, .70), (.124, -.028, .50), (.133, -.002, .36), (.1355, .003, .30), (.137, .004, .10)], [.108, .103, .090, .091, .071, .062])
    arms = cone_chain(X, Y, Z, [(.19, .020, 1.420), (.272, .021, 1.322), (.350, .017, 1.209), (.414, -.070, 1.126), tuple(ELB+D2*L2*.74), tuple(WRI)], [.078, .073, .068, .064, .052, .046])
    K = np.array([(.80, .10, -.10, .08), (.88, .183, -.150, .132), (.94, .183, -.152, .134), (.985, .174, -.150, .122), (1.04, .178, -.160, .118), (1.12, .181, -.170, .120), (1.2, .184, -.176, .126), (1.28, .190, -.182, .142),
                  (1.36, .190, -.180, .156), (1.43, .168, -.168, .158), (1.48, .148, -.147, .142), (1.52, .131, -.141, .121), (1.56, .125, -.137, .113), (1.6, .12, -.132, .108)])
    a, y0, y1 = (np.interp(Z, K[:, 0], K[:, i]) for i in (1, 2, 3)); b = (y1-y0)/2; cy = (y0+y1)/2; e = 2.4
    tor = (((X/a)**e+(np.abs(Y-cy)/b)**e)**(1/e)-1)*np.minimum(a, b)*.95; tor = np.maximum(tor, np.maximum(.84-Z, Z-1.57))
    off = .020-.012*ss(.07, .02, X)*ss(.88, .80, Z)-.008*ss(1.48, 1.53, Z); body = np.where(Z < .34, 1., sd-off); body = np.where((X > .3) & (((X-ELB[0])*D2[0]+(Y-ELB[1])*D2[1]+(Z-ELB[2])*D2[2]) > L2*.6), 1., body)
    f = smin(body, legs, .03); f = np.where((Z > 1.50) & (X < .13), tor, smin(f, tor, .03)); f = smin(f, arms, .04); f = np.where(Z < .86, smax(f, .0055-X, .010), f); f = blur(f, 2)
    boot = cone_chain(X, Y, Z, [(.1355, .003, .296), (.1355, .003, .20)], [.086, .080]); boot = np.maximum(boot, Z-.304)
    c0, c1 = ELB+D2*L2*.74, ELB+D2*L2; cuff = cone_chain(X, Y, Z, [tuple(c0), tuple(c1)], [.064, .055]); s = (X-c0[0])*D2[0]+(Y-c0[1])*D2[1]+(Z-c0[2])*D2[2]; cuff = np.maximum(cuff, -s)
    return Grid(sd, H, LO), Grid(f, H, LO), Grid(np.minimum(np.minimum(sd, boot), cuff), H, LO), Grid(blur(f, 5), H, LO)

# ------------------------------------------------------------------ webbing that lies on the garment: (way points, width, level against the smoothed garment)
def strap_path(G, pts, level, step=.016, it=20):
    """Shortest-looking path over the smoothed garment through way points."""
    P = np.array([p[:] for p in curve(pts, 16)]); P = G.project(P, level)
    for _ in range(3):
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); m = max(3, int(s[-1]/step)); u = np.linspace(0, s[-1], m); P = np.stack([np.interp(u, s, P[:, k]) for k in range(3)], 1)
        for _ in range(it): Q = P.copy(); Q[1:-1] = (P[:-2]+2*P[1:-1]+P[2:])/4; P = np.concatenate([P[:1], G.project(Q[1:-1], level, 2), P[-1:]])
    return P
def ring_path(G, c, ax, level, r=.12, n=64):
    """Closed loop where a plane (point c, normal ax) cuts the smoothed garment around c."""
    ax = unit(np.asarray(ax, float)); u = unit(np.cross(ax, (0, 1, 0) if abs(ax[1]) < .9 else (1, 0, 0))); v = np.cross(ax, u); o = []
    for t in np.linspace(0, 2*np.pi, n, endpoint=False):
        d = u*np.cos(t)+v*np.sin(t); rr_ = np.linspace(.03, r+.06, 80); f = G(c+d*rr_[:, None])-level; i = np.nonzero((f[:-1] <= 0) & (f[1:] > 0))[0]; k = i[0] if len(i) else np.argmin(np.abs(f)); a, b = f[k], f[min(k+1, 79)]; o.append(c+d*(rr_[k]+(rr_[1]-rr_[0])*(0 if a == b else np.clip(-a/(b-a), 0, 1))))
    return np.array(o)
def side_tail(P):
    """The strap leaves the cloth, runs through the D-ring of the pack frame and is folded back under itself."""
    return np.concatenate([P, curve_np([P[-1], (.1665, .1330, 1.0935), (.1650, .1480, 1.0900), (.1605, .1530, 1.0900)], 4)[1:]])
def curve_np(p, n): return np.array([q[:] for q in curve([Vector(tuple(k)) for k in p], n)])
def straps(G):
    """All webbing. name -> dict(path, width, closed, both sides)"""
    S = {}
    def add(n, P, w, closed=False, mir=True, th=.0032):
        S[n+("_l" if mir else "")] = dict(P=P, w=w, closed=closed, th=th)
        if mir: S[n+"_r"] = dict(P=P*A3(-1, 1, 1), w=w, closed=closed, th=th)
    add("shoulder", strap_path(G, [(.100, .150, 1.440), (.150, .125, 1.520), (.166, .045, 1.560), (.166, -.040, 1.545), (.150, -.120, 1.470), (.118, -.170, 1.360), (.100, -.180, 1.235), (.098, -.165, 1.100), (.100, -.150, 1.010)], -.001), .046)
    add("side", side_tail(strap_path(G, [(.103, -.182, 1.225), (.165, -.130, 1.175), (.186, -.030, 1.140), (.180, .060, 1.112), (.160, .110, 1.098)], -.001)), .026)
    add("sternum", strap_path(G, [(-.120, -.175, 1.365), (0, -.185, 1.372), (.120, -.175, 1.365)], .000), .030, mir=False)
    add("belt", ring_path(G, A3(0, -.012, BELT_Z), (0, .04, 1), -.004, .20, 96), .056, True, mir=False, th=.0045)
    for z, k in ((.560, -.004), (.448, -.004)):
        a = A3(*[float(q) for q in leg_axis(z)], z); add(f"knee{int(z*1000)}", ring_path(G, a, (.03, .10 if z < .5 else -.10, 1), k), .026, True, th=.0026)
    return S

# ================================================================== cloth
HM = .0082
def garment(G):
    V, Q = G.mesh(0., HM); t, ph, m, r = arm_uv(V); kill = ((V[:, 2] > 1.548) & (np.abs(V[:, 0]) < .16)) | (V[:, 2] < .235) | ((t > L1+L2*.92) & (m > .5))
    Q = Q[~kill[Q].any(1)]; Q, V = compact(Q, V)
    e, c = edges_of(Q); lab = np.arange(len(V))                                                     # keep the main shell only
    for _ in range(400):
        l2 = lab.copy(); np.minimum.at(l2, e[:, 0], lab[e[:, 1]]); np.minimum.at(l2, e[:, 1], lab[e[:, 0]]); l2 = l2[l2]
        if (l2 == lab).all(): break
        lab = l2
    k = np.bincount(lab).argmax(); Q = Q[lab[Q[:, 0]] == k]; Q, V = compact(Q, V); e, c = edges_of(Q); return lap(V, e, 6), Q
def integ(z, keys):
    k = np.array(keys); g = np.linspace(k[0, 0], k[-1, 0], 240); s = np.interp(g, k[:, 0], k[:, 1]); c = np.concatenate([[0], np.cumsum((s[1:]+s[:-1])/2*np.diff(g))]); return np.interp(z, g, c)
def rest_shape(P):
    """Cut of the cloth: extra length along the limbs, more of it behind the knee, in the crook of the elbow and above belt and boots."""
    q = P.copy(); q[:, 0] = np.abs(q[:, 0]); sg = np.sign(P[:, 0]); R_ = P.copy(); th, z = leg_uv(P); t, ph, m, r = arm_uv(P); th = np.radians(th); ph = np.radians(ph)
    nz = np.array([noise.noise(Vector(p*6)+Vector((3.1, 1.7, 7.3))) for p in P]); x = .90-np.clip(z, .24, .90); seam = 1-.45*np.exp(-(np.cos(th)/.16)**2)       # the side seams are stiffer than the panels
    base = integ(x, [(0, .05), (.06, .16), (.14, .14), (.24, .14), (.31, .20), (.36, .24), (.44, .17), (.50, .20), (.56, .24), (.60, .22), (.66, .22)]); back = integ(x, [(0, .0), (.25, .0), (.33, .16), (.40, .20), (.47, .06), (.52, 0), (.66, 0)]); hipf = integ(x, [(0, .20), (.07, .16), (.12, 0), (.66, 0)])
    leg = base*seam*(1+.35*nz)+back*np.clip(-np.cos(th), 0, 1)+hipf*np.clip(np.cos(th), 0, 1)
    tor = integ(np.clip(z, 1.0, 1.5), [(1.0, .26), (1.05, .24), (1.12, .13), (1.22, .11), (1.32, .07), (1.42, .02), (1.5, 0)])*(1+.3*nz)
    ta = np.clip(t, 0, L1+L2); base = integ(ta, [(0, 0), (.05, .10), (.12, .17), (.20, .20), (L1, .22), (L1+.06, .17), (L1+.12, .17), (L1+.20, .26), (L1+L2, .26)])*(1-.4*np.exp(-(np.sin(ph)/.2)**2)); crook = integ(ta, [(0, 0), (L1-.10, 0), (L1-.03, .26), (L1+.04, .26), (L1+.11, 0), (L1+L2, 0)])
    a = (base*(1+.35*nz)+crook*np.clip(-np.cos(ph), 0, 1))*m; f1 = np.clip(t/L1, 0, 1); dirn = np.where((t > L1)[:, None], D2, D1); d = a[:, None]*dirn
    R_[:, 2] += tor-leg*(z < .90); R_[:, 0] += sg*d[:, 0]; R_[:, 1:] += d[:, 1:]; return R_
def drape(V, Q, body, coll, GB, S, steps=130, iters=12):
    n = len(V); e, c = edges_of(Q); bnd = np.zeros(n, bool); bnd[e[c == 1].ravel()] = 1; RS = rest_shape(V)
    # bending: springs between opposite neighbours
    vq = [[] for _ in range(n)]
    for f in Q.tolist():
        for i in range(4): vq[f[i]].append((f[i-1], f[(i+1) % 4]))
    bend = []
    for l in vq:
        d = dict(l)
        if len(l) == 4 and len(d) == 4:
            a = l[0][0]; w = [a]
            for _ in range(3): a = d.get(a, -1); w.append(a)
            if -1 not in w: bend += [(w[0], w[2]), (w[1], w[3])]
        elif len(l) == 5 and len(d) == 5:
            a = l[0][0]; w = [a]
            for _ in range(4): a = d.get(a, -1); w.append(a)
            if -1 not in w: bend += [(w[i], w[(i+2) % 5]) for i in range(0, 5, 2)]
    bend = np.array(bend); dg = np.concatenate([Q[:, [0, 2]], Q[:, [1, 3]]]); t, ph, m, r = arm_uv(V); th, z = leg_uv(V)
    pin = ss(1.525, 1.535, z)*(np.abs(V[:, 0]) < .15); pin = np.maximum(pin, ss(.303, .290, z)); pin = np.maximum(pin, ss(L1+L2*.75, L1+L2*.79, t)*(m > .5)); pin[bnd] = 1; free = 1-pin
    # reinforced (double) areas resist folding
    stiff = np.maximum(np.maximum(ss(75, 45, np.abs(th))*ss(.40, .43, z)*ss(.64, .60, z), ss(75, 45, np.abs(ph))*ss(L1-.10, L1-.07, t)*ss(L1+.10, L1+.07, t)*(m > .5)), ss(1.40, 1.47, z)*.8)
    C = np.concatenate([e, dg, bend]); ci, cj = C[:, 0], C[:, 1]; sc = stiff[C].mean(1); kk = np.concatenate([np.ones(len(e)), np.full(len(dg), .35), np.full(len(bend), .34)]); kk = np.where(np.arange(len(C)) >= len(e), np.minimum(1, kk*(1+1.2*sc)), kk)
    Lr = np.linalg.norm(RS[ci]-RS[cj], axis=1); Lv = np.linalg.norm(V[ci]-V[cj], axis=1); L0 = Lr+(Lv*1.01-Lr)*sc*.75
    wi, wj = free[ci], free[cj]; w = np.maximum(wi+wj, 1e-9); wi, wj = (wi/w).astype(np.float32), (wj/w).astype(np.float32); cnt = np.bincount(ci, kk*(wi > 0), n)+np.bincount(cj, kk*(wj > 0), n); inv = (1.5/np.maximum(cnt, 1e-6)).astype(np.float32); kk = kk.astype(np.float32); L0 = L0.astype(np.float32)
    # webbing and the pack press the cloth: upper bound of the distance to the smoothed garment
    lim = np.full(n, 1.)
    for k, s in S.items():
        P = s["P"]; d = np.full(n, 9.); near = np.nonzero((V > P.min(0)-.08).all(1) & (V < P.max(0)+.08).all(1))[0]
        for i in range(0, len(near), 4000): j = near[i:i+4000]; d[j] = np.sqrt(((V[j, None]-P[None])**2).sum(2)).min(1)
        lv = float(np.median(GB(P)))-.0030; lim = np.minimum(lim, np.where(d < s["w"]/2+.045, lv+np.maximum(0, d-s["w"]/2-.009)*.75, 1.))
    x0, y0, z0 = V.T; pack = ss(.185, .165, np.abs(x0))*ss(1.075, 1.095, z0)*ss(1.50, 1.47, z0)*(y0 > .05)
    nz = np.array([[noise.noise(Vector(p*15)+Vector((13.7*k, 5.2, 2.1))) for k in (1, 2)] for p in V]); N = vnormals(V, Q); x = (V+(N*nz[:, :1]*.005)*free[:, None]).astype(np.float32); v = np.zeros_like(x); g = np.array((0, 0, -9.8*.022/7200), np.float32); sgn = np.sign(V[:, 0]); low = V[:, 2] < .80; hem = np.nonzero(V[:, 2] < .42)[0]; slv = np.nonzero((m > .5) & (t > L1+L2*.45) & (free > 0))[0]; into = t[slv] > L1+L2*.725-.016; M_ = np.stack([sgn[slv], np.ones(len(slv)), np.ones(len(slv))], 1)
    for s in range(steps):
        xp = x; x = x+((v*.90+g)*free[:, None]).astype(np.float32)
        for it in range(iters):
            d = x[ci]-x[cj]; l = np.sqrt((d*d).sum(1)); q = (l-L0)/np.maximum(l, 1e-7)*kk; a, b = q*wi, q*wj; x = x+np.stack([np.bincount(cj, d[:, k]*b, n)-np.bincount(ci, d[:, k]*a, n) for k in range(3)], 1).astype(np.float32)*inv[:, None]
            if it % 4 == 3:
                sv = coll(x); h = np.nonzero((sv < .006) & (free > 0))[0]; x[h] += (coll.grad(x[h])*((.006-sv[h])*free[h])[:, None]).astype(np.float32)
                fb = GB(x); h = np.nonzero((fb > lim) & (free > 0))[0]; x[h] -= (GB.grad(x[h])*((fb[h]-lim[h])*free[h])[:, None]).astype(np.float32)
                h = np.nonzero((pack > .5) & (x[:, 1] > .158))[0]; x[h, 1] = .158
                h = low & (x[:, 0]*sgn < .004); x[h, 0] = (.004*sgn)[h]
                h = hem[free[hem] > 0]; cx = .1355*sgn[h]; dx, dy = x[h, 0]-cx, x[h, 1]-.003; q = np.maximum(np.hypot(dx, dy), 1e-5); low_ = V[h, 2] < .318; k = np.where(low_, np.minimum(1, .0880/q), 1); x[h, 0] = cx+dx*k; x[h, 1] = .003+dy*k      # the blouse rests on the boot ring instead of folding under it
                x[h, 2] = np.where(low_, np.minimum(x[h, 2], .320), np.maximum(x[h, 2], np.minimum(.3095+(V[h, 2]-.318)*.18, V[h, 2])))
                q = x[slv]*M_-ELB; a = q@D2; r_ = q-a[:, None]*D2; k = np.where(into, np.minimum(1, .0520/np.maximum(np.linalg.norm(r_, axis=1), 1e-5)), 1); a = np.where(into, a, np.minimum(a, L2*.725-.0145)); x[slv] = ((ELB+a[:, None]*D2+r_*k[:, None])*M_).astype(np.float32)      # the sleeve ends inside the cuff ring and blouses in front of it
        v = x-xp
    print("  cloth residual speed mm/step", round(float(np.abs(v).max()*1000), 2), "strain 1..99 %", np.percentile(np.linalg.norm(x[e[:, 0]]-x[e[:, 1]], axis=1)/L0[:len(e)], [1, 50, 99]).round(3).tolist())
    return x.astype(float), RS
def cloth(BV, BF):
    """Draped garment, cached on the hash of everything that shapes it."""
    src = "".join(inspect.getsource(f) for f in (Grid, fields, straps, strap_path, ring_path, garment, rest_shape, drape, leg_uv, arm_uv))+repr((HM, H, L1, L2))+str(os.path.getsize(MANNY)); key = hashlib.sha1(src.encode()).hexdigest()[:16]; os.makedirs(CACHE, exist_ok=True); fn = os.path.join(CACHE, "cloth.npz")
    body, G, coll, GB = fields(BV, BF); S = straps(GB); T("fields")
    if os.path.exists(fn) and "fresh" not in ARGS:
        z = np.load(fn)
        if str(z["key"]) == key: return z["V0"], z["V"], z["R"], z["Q"], S, GB, body
    V0, Q = garment(G); T(f"garment {len(V0)} verts"); V, R_ = drape(V0, Q, body, coll, GB, S); T("draped"); np.savez(fn, key=key, V0=V0, V=V, R=R_, Q=Q); return V0, V, R_, Q, S, GB, body

ARGS = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []

# ================================================================== skin weights
class Skin:
    """Bone list plus weights of the garment; everything soft that sits on the garment copies its weights from here."""
    def __init__(s, arm, BV, BF, BN, BW):
        s.bones = [b.name for b in arm.data.bones]; s.i = {b: k for k, b in enumerate(s.bones)}; s.man = Surf(BV, BF); s.mw = np.zeros((len(BV), len(s.bones)), np.float32); s.mw[:, [s.i[n] for n in BN]] = BW; s.cloth = None
    def manny(s, P): i, w, _ = s.man.near(P); return s.take(s.man, i, w, s.mw)
    @staticmethod
    def take(S, i, w, A): return (A[S.F[i]]*w[:, :, None].astype(np.float32)).sum(1)
    def shift(s, W, a, b, k):
        """Move the share k (per vertex) of bone a (None: everything) to bone b."""
        k = np.asarray(k, np.float32)
        if a is None: W *= (1-k)[:, None]; W[:, s.i[b]] += k
        else: m = W[:, s.i[a]]*k; W[:, s.i[a]] -= m; W[:, s.i[b]] += m
        return W
    def garment(s, V, Q):
        W = s.manny(V); e, _ = edges_of(Q); n = len(V); deg = np.maximum(np.bincount(e.ravel(), minlength=n), 1); use = np.nonzero(W.any(0))[0]; w = W[:, use]
        for _ in range(9): w = .4*w+.6*np.stack([(np.bincount(e[:, 0], w[e[:, 1], k], n)+np.bincount(e[:, 1], w[e[:, 0], k], n))/deg for k in range(len(use))], 1).astype(np.float32)
        W[:, use] = w; z = V[:, 2]; x = np.abs(V[:, 0]); m = arm_uv(V)[2]
        s.shift(W, "spine_04", "spine_05", ss(1.33, 1.46, z)*ss(.0, .06, V[:, 1]+.10*ss(1.42, 1.50, z)))                 # the upper back follows the bone that carries the pack
        s.shift(W, None, "spine_05", ss(.200, .155, np.hypot(V[:, 0], V[:, 1]-RING_Y))*ss(1.47, 1.52, z))                # collar follows the neck ring
        s.shift(W, None, "pelvis", ss(.075, .030, np.abs(z-BELT_Z))*(m < .5))                                            # belt zone
        th, _ = leg_uv(V); fr = ss(95, 40, np.abs(th))*(m < .5); kn = fr*ss(.665, .548, z)*ss(.36, .42, z)                # front of the knee: the bend starts above the pad, so the cloth under the pad stays with the shin
        for a in ("_l", "_r"):
            for b in [q for q in s.bones if q.startswith("thigh") and q.endswith(a)]: s.shift(W, b, "calf"+a, kn)
        s.surf = Surf(V, np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])); s.cloth = s.norm(W)
    def on_cloth(s, P): i, w, _ = s.surf.near(P); return s.norm(s.take(s.surf, i, w, s.cloth))
    @staticmethod
    def norm(W, k=4):
        """keep the k strongest influences, drop crumbs, normalise"""
        W = np.array(W, np.float32); o = np.argpartition(-W, k-1, axis=1)[:, k:]; np.put_along_axis(W, o, 0, 1); W[W < .012] = 0; return W/np.maximum(W.sum(1, keepdims=True), 1e-9)
    def one(s, b, n): W = np.zeros((n, len(s.bones)), np.float32); W[:, s.i[b]] = 1; return W

# ================================================================== sewing: panels cut out of the draped mesh
PIECES = []
def piece(V, F, mat, N=None, UV=None, wear=0., pid=None, W=None, name="", kind=None):
    """Register finished geometry. F: triangles; mat: slot name or per-face indices into SLOTS; N, UV per corner."""
    F = np.asarray(F, np.int64); V = np.asarray(V, float); m = np.full(len(F), SLOTS.index(mat)) if isinstance(mat, str) else np.asarray(mat)
    if N is None: N = vnormals(V, F)[F]
    pid = np.broadcast_to(np.asarray(R(0, 1) if pid is None else pid, np.float32), (len(V),)).copy()
    for k, d in zip(CLOTH_SLOTS, (CANVAS, PATCH) if kind is None else (CANVAS if kind == WEB else kind, kind)): i = np.unique(F[m == SLOTS.index(k)]); pid[i] = dye(d, pid[i] % 1)
    PIECES.append(dict(V=V, F=F, m=m, N=N, UV=UV, wear=np.broadcast_to(np.asarray(wear, np.float32), (len(V),)), pid=pid, W=W, name=name)); return PIECES[-1]
def rrect(u, v, cu, cv, hu, hv, r):
    """signed distance inside a rounded rectangle (positive inside)"""
    a, b = np.abs(u-cu)-hu+r, np.abs(v-cv)-hv+r; return -(np.hypot(np.maximum(a, 0), np.maximum(b, 0))+np.minimum(np.maximum(a, b), 0)-r)
def face_pid(s): vp = np.zeros(len(s.V)); [vp.__setitem__(s.F[k].ravel(), np.repeat(s.pid[k], 3)) for k in (s.wall, ~s.wall)]; return vp
class Shell:
    """Triangle mesh with per-vertex data; supports cutting along s = 0 and raising the inside."""
    def __init__(s, V, F, mat, **A): s.V, s.F, s.A = V, F, A; s.m = np.full(len(F), SLOTS.index(mat)); s.wall = np.zeros(len(F), bool); s.pid = np.zeros(len(F))
    def split(s, f, snap=.05):
        d = f(s); F = s.F; e, _ = edges_of(F); L = np.linalg.norm(s.V[e[:, 0]]-s.V[e[:, 1]], axis=1); g = np.abs(d[e[:, 0]]-d[e[:, 1]]); eps = snap*np.maximum(np.median(g[g > 0]) if (g > 0).any() else 0, 1e-6); d = np.where(np.abs(d) < eps, 0, d)
        cr_ = d[e[:, 0]]*d[e[:, 1]] < 0; c = e[cr_]; n = len(s.V); t = d[c[:, 0]]/(d[c[:, 0]]-d[c[:, 1]]); mix = lambda A: np.concatenate([A, A[c[:, 0]]*(1-t).reshape(-1, *[1]*(A.ndim-1))+A[c[:, 1]]*t.reshape(-1, *[1]*(A.ndim-1))])
        s.V = mix(s.V); s.A = {k: mix(a) for k, a in s.A.items()}; d = np.concatenate([d, np.zeros(len(c))]); key = c[:, 0]*(1 << 32)+c[:, 1]
        def mid(i, j): a, b = np.minimum(i, j), np.maximum(i, j); k = a*(1 << 32)+b; p = np.searchsorted(key, k); p = np.minimum(p, max(len(key)-1, 0)); return np.where(key[p] == k, n+p, -1) if len(key) else -np.ones(len(i), int)
        M = np.stack([mid(F[:, k], F[:, (k+1) % 3]) for k in range(3)], 1); cnt = (M >= 0).sum(1); out = [F[cnt == 0]]; src = [np.nonzero(cnt == 0)[0]]
        for k in range(3):
            r = np.nonzero((cnt == 1) & (M[:, k] >= 0))[0]; a, b, c_ = F[r, k], F[r, (k+1) % 3], F[r, (k+2) % 3]; q = M[r, k]; out += [np.stack([a, q, c_], 1), np.stack([q, b, c_], 1)]; src += [r, r]
            r = np.nonzero((cnt == 2) & (M[:, k] < 0))[0]; a, b, c_ = F[r, k], F[r, (k+1) % 3], F[r, (k+2) % 3]; p, q = M[r, (k+1) % 3], M[r, (k+2) % 3]; out += [np.stack([c_, q, p], 1), np.stack([a, b, p], 1), np.stack([a, p, q], 1)]; src += [r, r, r]
        src = np.concatenate(src); s.F = np.concatenate(out); s.m = s.m[src]; s.wall = s.wall[src]; s.pid = s.pid[src]; return d
    def raise_(s, f, h, mat=None, wall=None, kind=None):
        """Cut along f = 0 and lift the inside by h (number or function of the field) along the smooth normal; adds the edge of the cloth."""
        d = s.split(f); ins = d[s.F].sum(1) > 0
        if not ins.any(): raise RuntimeError("empty panel")
        e, c = edges_of(s.F); F = s.F; n = len(s.V); used_in = np.zeros(n, bool); used_in[F[ins].ravel()] = 1; used_out = np.zeros(n, bool); used_out[F[~ins].ravel()] = 1; b = used_in & used_out; bi = np.nonzero(b)[0]; new = np.arange(n); new[bi] = n+np.arange(len(bi))
        s.V = np.concatenate([s.V, s.V[bi]]); s.A = {k: np.concatenate([a, a[bi]]) for k, a in s.A.items()}; d2 = np.concatenate([d, d[bi]]); G = F.copy(); G[ins] = new[F[ins]]
        up = np.zeros(len(s.V), bool); up[G[ins].ravel()] = 1; H_ = h(d2) if callable(h) else np.full(len(s.V), h); s.V = s.V+s.A["Nb"]*(H_*up)[:, None]; pd = R(0, 1) if kind is None else float(dye(kind, R(0, 1)))
        # wall along edges shared by an inside and an outside face
        fi = F[ins]; E = np.concatenate([fi[:, [0, 1]], fi[:, [1, 2]], fi[:, [2, 0]]]); k = np.minimum(E[:, 0], E[:, 1])*(1 << 32)+np.maximum(E[:, 0], E[:, 1]); fo = F[~ins]; Eo = np.concatenate([fo[:, [0, 1]], fo[:, [1, 2]], fo[:, [2, 0]]]); ko = np.minimum(Eo[:, 0], Eo[:, 1])*(1 << 32)+np.maximum(Eo[:, 0], Eo[:, 1])
        E = E[np.isin(k, ko)]; i, j = E[:, 0], E[:, 1]; Wq = np.concatenate([np.stack([new[j], new[i], i], 1), np.stack([new[j], i, j], 1)])
        if mat: s.m[ins] = SLOTS.index(mat); s.pid[ins] = pd
        wm = SLOTS.index(wall or mat) if (wall or mat) else None
        s.F = np.concatenate([G, Wq]); s.m = np.concatenate([s.m, np.full(len(Wq), wm if wm is not None else SLOTS.index("SuitFabric"))]); s.wall = np.concatenate([s.wall, np.ones(len(Wq), bool)]); s.pid = np.concatenate([s.pid, np.full(len(Wq), pd)])
    def normals(s, soft=.75, smooth=False):
        """Corner normals: surfaces ignore the cloth edges, edges get a rounded look."""
        S = ~s.wall; N = unit(s.A["Nb"]) if smooth else vnormals(s.V, s.F[S]); C = np.empty((len(s.F), 3, 3)); C[S] = N[s.F[S]]; fw = s.F[~S]; a, b, c = s.V[fw[:, 0]], s.V[fw[:, 1]], s.V[fw[:, 2]]; n = unit(np.cross(b-a, c-a)); C[~S] = unit(n[:, None]+soft*N[fw]); return C
    def contour(s, f, level):
        """Poly-lines where f = level on the visible cloth, as (points, normals)."""
        d = f(s)-level; F = s.F[~s.wall]; q = d[F]; F = F[(q.min(1) < 0) & (q.max(1) > 0)]; N = s.A["Nb"]; nodes = {}; adj = {}
        def nd(i, j):
            if i > j: i, j = j, i
            if (i, j) not in nodes: t = d[i]/(d[i]-d[j]); nodes[(i, j)] = (s.V[i]*(1-t)+s.V[j]*t, N[i]*(1-t)+N[j]*t)
            return (i, j)
        for t in F.tolist():
            p = [nd(a, b) for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])) if (d[a] < 0) != (d[b] < 0)]
            if len(p) == 2: adj.setdefault(p[0], []).append(p[1]); adj.setdefault(p[1], []).append(p[0])
        out = []; seen = set()
        for st in [k for k, a in adj.items() if len(a) == 1]+list(adj):
            if st in seen: continue
            l = [st]; seen.add(st)
            while True:
                nx = [k for k in adj[l[-1]] if k not in seen]
                if not nx: break
                l.append(nx[0]); seen.add(nx[0])
            if len(l) > 3:
                if l[0] in adj[l[-1]]: l.append(l[0])
                out.append((np.array([nodes[k][0] for k in l]), np.array([nodes[k][1] for k in l])))
        return out
def stitches(lines, pitch=.0088, L=.0056, w=.0014, h=.0008):
    """Thread dashes along poly-lines."""
    V, F = [], []
    for P, N in lines:
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); P = np.stack([np.interp(np.arange(0, s[-1], .003), s, P[:, k]) for k in range(3)], 1); N = np.stack([np.interp(np.arange(0, s[-1], .003), s, N[:, k]) for k in range(3)], 1); K = len(P)
        if K < 6: continue
        u = np.arange(K)*.003; m = int(u[-1]/pitch)
        for i in range(m):
            a = (i+.5)*pitch; p0, p1 = (np.array([np.interp(a+q, u, P[:, k]) for k in range(3)]) for q in (-L/2, L/2)); n = unit(np.array([np.interp(a, u, N[:, k]) for k in range(3)])); t = unit(p1-p0); b = np.cross(n, t)*w/2; c = (p0+p1)/2+n*h; j = len(V)
            V += [p0-b-n*.0003, p0+b-n*.0003, p1+b-n*.0003, p1-b-n*.0003, c-t*L*.22, c+t*L*.22]; F += [(j+1, j+4, j+5), (j+1, j+5, j+2), (j+3, j+5, j+4), (j+3, j+4, j)]
    return np.array(V), np.array(F)

def piping(lines, r=.0021, sides=4, lift=.0007):
    """Cord sewn into a seam: thin tubes along poly-lines."""
    V, F, U = [], [], []
    for P, N in lines:
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); K = int(s[-1]/.0090)
        if K < 8: continue
        u = np.linspace(0, s[-1], K); P, N = (np.stack([np.interp(u, s, A[:, k]) for k in range(3)], 1) for A in (P, N))
        for _ in range(3): P[1:-1] = (P[:-2]+2*P[1:-1]+P[2:])/4; N[1:-1] = (N[:-2]+2*N[1:-1]+N[2:])/4
        N = unit(N); B = unit(np.cross(unit(np.gradient(P, axis=0)), N)); C = P+N*lift; a = (np.arange(sides)+.5)*2*np.pi/sides; j = sum(len(v) for v in V); V.append((C[:, None]+r*(np.cos(a)[None, :, None]*B[:, None]+np.sin(a)[None, :, None]*N[:, None])).reshape(-1, 3))
        for i in range(K-1):
            for k in range(sides): q = (k+1) % sides; A_ = [(i, k), (i, k+1), (i+1, k+1), (i+1, k)]; t = [j+i*sides+k, j+i*sides+q, j+(i+1)*sides+q, j+(i+1)*sides+k]; g = [(b*r*1.25, u[c]) for c, b in A_]; F += [(t[0], t[2], t[1]), (t[0], t[3], t[2])]; U += [(g[0], g[2], g[1]), (g[0], g[3], g[2])]
    V, F = np.concatenate(V), np.array(F); U = np.array(U); c = V[F].mean(1); fn = np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]]); ctr = np.concatenate([v.reshape(-1, sides, 3).mean(1).repeat(sides, 0) for v in [V]])[F[:, 0]]
    if (fn*(c-ctr)).sum() < 0: F, U = F[:, ::-1], U[:, ::-1]
    return V, F, U
def F_(name):
    """Panel outlines as signed fields over the undraped garment (positive inside)."""
    def f(s):
        P = s.A["V0"]; th, z = leg_uv(P); t, ph, m, r = arm_uv(P); x = P[:, 0]; X = np.abs(x); y = P[:, 1]; far = np.full(len(P), -.05); leg = z < .955; armh = (X-.1925)-.12*(z-1.42)
        on_arm = (m > .5) & (z < 1.60)
        if name == "knee": return np.where(leg, rrect(th*.00164, z, 0, .512, .090, .118, .030), far)
        if name == "elbow": return np.where(on_arm, rrect(ph*.00118, t, 0, L1+.005, .066, .100, .026), far)
        if name == "seat":
            q = rrect(x, z, 0, .862, .150, .082, .045); q = np.minimum(q, y-leg_axis(z)[1]*0-.012); return np.where(m < .5, q, far)
        if name == "yoke": return np.where(z > 1.36, np.minimum(np.minimum(z-(1.442-.30*np.maximum(0, .10-X)*(y > 0)), -armh-.007), 1.), far)
        if name == "flap": return np.where((y < 0) & (z > 1.0), np.minimum(rrect(x, z, .010, 1.27, .034, .235, .006), 1), far)
        if name == "side": return np.where((m < .5) & (z > .99) & (X > .10), np.minimum(np.minimum(.046-np.abs(y+.012+.10*(z-1.15)), 1.292-z), z-1.0), far)
        if name == "band": return np.where(on_arm, .024-np.abs(t-.168), far)
        if name == "trim": return np.where(on_arm, .0085-np.abs(t-.168), far)
        if name == "shin": return np.where(leg, .0115-np.abs(z-.380), far)
        if name == "p_armhole": return armh+0.
        if name == "p_out": return ((th-97+180) % 360-180)*.00164
        if name == "patches": return np.max([f_(s) for f_ in _patch], 0)
        if name == "outseam": return np.where(leg, np.minimum(.0055-np.abs((th-97+180) % 360-180)*.00164, .97-z), far)
        if name == "sleeve": return np.where(on_arm, np.minimum(.0050-np.minimum(np.abs(ph-104), np.abs(ph+104))*.00118, t-.03), far)
        if name == "armhole": return np.where(z > 1.29, np.minimum(.0055-np.abs(armh), z-1.300), far)
        raise KeyError(name)
    return f
_patch = [F_(k) for k in ("knee", "elbow", "seat", "yoke", "band", "side", "shin")]
def suit_cloth(V0, V, RS, Q, S, GB, skin):
    """Draped quads -> sewn garment pieces."""
    sub = lambda A: read_q(evaluated(mesh_of(A, Q), ('SUBSURF', dict(levels=1, render_levels=1, use_limit_surface=False))))
    P, q2 = sub(V); P0, _ = sub(V0); PR, _ = sub(RS); e, _ = edges_of(q2); N = vnormals(P, q2)
    # seams sit in shallow, slightly puckered valleys
    tmp = Shell(P, q2, "Fabric", V0=P0); nz = np.array([noise.noise(Vector(p*70)) for p in P0]); fine = np.array([noise.noise(Vector((p[0]*38, p[1]*38, p[2]*60))) for p in PR])
    for k, a in (("knee", .0016), ("elbow", .0016), ("seat", .0016), ("yoke", .0012), ("outseam", .0020), ("sleeve", .0018), ("side", .0010), ("armhole", .0024)): d = F_(k)(tmp); d = np.abs(d-.004); P = P-N*(a*(1+.9*nz)*np.exp(-(d/.007)**2))[:, None]
    for k, a in ((14, .42), (4, .35)): d = ((P-lap(P, e, k))*N).sum(1); P = P+N*np.clip(d*a, -.0035, .0030)[:, None]                                                    # crisper folds: the solver rounds them off
    pin_ = np.clip(1-(vnormals(P, q2)*unit(lap(vnormals(P, q2), e, 12))).sum(1)-.62, 0, .3)/.3; pin_ = np.clip(lap(pin_[:, None], e, 6)[:, 0]*3, 0, 1); P = P+(lap(P, e, 14)-P)*pin_[:, None]; N = vnormals(P, q2); print("  relaxed", int((pin_ > .5).sum()), "pinched points")
    P = P+N*(fine*.0007)[:, None]; tri = np.concatenate([q2[:, [0, 1, 2]], q2[:, [0, 2, 3]]]); full = Surf(P, tri); T(f"garment detail {len(tri)} tris")
    d, F = read(evaluated(mesh_of(P, tri), ('DECIMATE', dict(ratio=CLOTH_TRIS/len(tri), use_collapse_triangulate=True)))); i, w, _ = full.near(d); take = lambda A: full.take(i, w, A); T(f"decimated {len(F)}")
    s = Shell(d, F, "SuitFabric", V0=take(P0), RS=take(PR), Nb=unit(take(full.N)))
    for name, h, mat in (("side", .0012, "Fabric"), ("yoke", .0020, "Fabric"), ("seat", .0020, "Fabric"), ("knee", .0021, "Fabric"), ("elbow", .0020, "Fabric"), ("flap", .0024, None), ("band", .0014, "PaintAccent"), ("trim", .0011, "Fabric"), ("shin", .0014, "Fabric")):
        s.raise_(F_(name), h, mat, kind=TAPE if name in ("trim", "shin") else CANVAS if name == "flap" else PATCH)
    T(f"sewn {len(s.F)} tris")
    # UV0 in metres, cylindrical per limb, along the cut length of the cloth
    ah = lambda q: np.where(q.A["V0"][:, 2] > 1.29, (np.abs(q.A["V0"][:, 0])-.1925)-.12*(q.A["V0"][:, 2]-1.42), np.where(arm_uv(q.A["V0"])[2] > .5, .05, -.05)); s.split(ah); s.split(lambda q: q.A["V0"][:, 2]-.952)
    P0, PR = s.A["V0"], s.A["RS"]; th, z = leg_uv(P0); t, ph = arm_tex(P0); c = P0[s.F].mean(1); arm_ = ah(s)[s.F].mean(1) > 0; leg = (c[:, 2] < .952) & ~arm_
    ang = np.where(arm_[:, None], ph[s.F], np.where(leg[:, None], th[s.F], np.degrees(np.arctan2(P0[:, 0]/.18, -(P0[:, 1]+.012)/.15))[s.F])); ang = ang-360*np.round((ang-ang[:, :1])/360); rad = np.where(arm_ | leg, .6, 1.2)/(2*np.pi)
    vv = np.where(arm_[:, None], (t*1.18)[s.F], PR[:, 2][s.F]); off = np.where(arm_, 3.1, np.where(leg, 1.7, 0))+(c[:, 0] > 0)*5.3*(arm_ | leg); UV = np.stack([np.radians(ang)*rad[:, None]+off[:, None], vv], 2)
    yk = (F_("yoke")(s)[s.F].mean(1) > 0) & ~arm_; q = P0[s.F]; va = .130*np.arctan2(q[:, :, 2]-1.36, -(q[:, :, 1]+.030)); UV[yk] = np.stack([q[:, :, 0]+9.3, va], 2)[yk]        # yoke: rolled over the shoulders
    e, _ = edges_of(s.F); L = lap(s.V, e, 2)-s.V; cv = np.clip(-(L*s.A["Nb"]).sum(1)/.0016, 0, 1)*.45                                    # worn fold crests
    p = piece(s.V, s.F, s.m, s.normals(smooth=True), UV, cv, s.pid[0], skin.on_cloth(s.V), "cloth"); s.pid[(s.pid == 0)] = dye(CANVAS, .5); vp = np.zeros(len(s.V))
    for k in (s.wall, ~s.wall): vp[s.F[k].ravel()] = np.repeat(s.pid[k], 3)                                                    # the visible faces decide last, so no colour bleeds over a panel edge
    p["pid"] = vp.astype(np.float32); s.UV = UV
    dark, lite = [], []                                                                     # light thread on the dark patches, dark thread on the main cloth
    for name, lv in (("knee", (.0045, .0125)), ("elbow", (.0045,)), ("seat", (.0045, .0125)), ("yoke", (.0045,)), ("side", (.0040,))):
        for l in lv[:1]: lite += s.contour(F_(name), l)
    for name, l in (("flap", .0045), ("outseam", .0008), ("sleeve", .0019), ("armhole", .0009)): dark += clear(s, s.contour(F_(name), l)) if name != "flap" else s.contour(F_(name), l)
    for l, k in ((lite, WEB), (dark, PATCH)): v, f = stitches(l); piece(v, f, "Fabric", None, np.zeros((len(f), 3, 2)), 0, .5, skin.on_cloth(v), "stitches", k)
    for n, k in (("p_armhole", PATCH), ("p_out", PATCH), ("yoke", WEB)): v, f, u_ = piping(clear(s, s.contour(F_(n), .0001 if n != "yoke" else -.0012), n != "yoke", dict(p_armhole=lambda v: (v[:, 2] > 1.302) & (np.abs(v[:, 0]) > .15), p_out=lambda v: (v[:, 2] < .94) & (v[:, 2] > .335) & (np.abs(leg_uv(v)[0]-97) < 9)).get(n))); piece(v, f, "Fabric", None, u_, .25, .4, skin.on_cloth(v), "piping", k)
    T("stitches"); return s
def clear(s, lines, on=True, span=lambda v: np.ones(len(v), bool)):
    """Cut seam lines where a patch or a band is sewn over them."""
    if not on: return lines
    pv = F_("patches")(s); S = Surf(s.V, s.F); out = []
    for P, N in lines:
        i, w, _ = S.near(P); v0 = S.take(i, w, s.A["V0"]); ok = (S.take(i, w, pv) < .002) & span(v0); k = np.nonzero(np.diff(np.concatenate([[0], ok.astype(int), [0]])))[0]
        out += [(P[a:b], N[a:b]) for a, b in zip(k[::2], k[1::2]) if b-a > 3]
    return out
def read_q(me): v = np.empty(len(me.vertices)*3, np.float32); me.vertices.foreach_get('co', v); f = np.empty(len(me.polygons)*4, np.int32); me.polygons.foreach_get('vertices', f); return v.reshape(-1, 3).astype(float), f.reshape(-1, 4).astype(np.int64)
CLOTH_TRIS = 38000

# ================================================================== boots and gloves (soft shells, left side; mirrored afterwards)
def mirrored(skin, first):
    """Mirror every piece registered since index `first` to the other side."""
    sw = np.array([skin.i[b[:-2]+("_r" if b.endswith("_l") else "_l")] if b.endswith(("_l", "_r")) else k for k, b in enumerate(skin.bones)])
    for q in PIECES[first:]:
        m = A3(-1, 1, 1); c = np.unique(q["F"][np.isin(q["m"], [SLOTS.index(k) for k in CLOTH_SLOTS])]); pid = (q["pid"]*.7+.23) % 1; k = np.floor(q["pid"][c]*4); pid[c] = dye(k, 1-(q["pid"][c]*4-k)*.9); PIECES.append(dict(q, V=q["V"]*m, F=q["F"][:, ::-1], N=q["N"][:, ::-1]*m, UV=None if q["UV"] is None else q["UV"][:, ::-1]*A3(-1, 1)+A3(7.3, 0), W=q["W"][:, sw], pid=pid, name=q["name"]+"_r"))
def shell_from(G, h, tris, crease, cut=None):
    """Iso-surface -> creased, decimated triangle shell."""
    V, Q = G.mesh(0., h)
    if cut is not None: Q = Q[~cut(V)[Q].any(1)]
    Q, V = compact(Q, V); e, _ = edges_of(Q); V = lap(V, e, 3); N = vnormals(V, Q); V0 = V.copy(); V = V+N*crease(V)[:, None]; V = lap(V, e, 1, .35); t = np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]]); full = Surf(V, t)
    d, F = read(evaluated(mesh_of(V, t), ('DECIMATE', dict(ratio=tris/len(t), use_collapse_triangulate=True)))); i, w, _ = full.near(d); return Shell(d, F, "Fabric", V0=full.take(i, w, V0), Nb=unit(vnormals(d, F)))
def ridged(P, f, off): return np.array([1-2*abs(noise.noise(Vector((p[0]*f[0]+off, p[1]*f[1], p[2]*f[2])))) for p in P])
FA = unit(A3(*(BALL-ANKLE)[:2], 0)); FL = A3(-FA[1], FA[0], 0)                                             # foot axis (forward) and its outward side
if FL[0] < 0: FL = -FL
def foot_sl(P): q = P-A3(ANKLE[0], ANKLE[1], 0); return q@FA, q@FL
def fp(s, l, z): return tuple(A3(ANKLE[0], ANKLE[1], 0)+FA*s+FL*l+A3(0, 0, z))
def boot_weights(skin, P, side="_l"):
    s, _ = foot_sl(P*A3(np.sign(P[:, :1].mean()), 1, 1)); z = P[:, 2]; c = ss(.085, .175, z-.25*np.clip(s-.02, 0, .08)); b = (1-c)*ss(.128, .170, s); W = np.zeros((len(P), len(skin.bones)), np.float32); W[:, skin.i["calf"+side]] = c; W[:, skin.i["ball"+side]] = b; W[:, skin.i["foot"+side]] = 1-c-b; return W
def boot_field():
    h = .0035; lo = A3(.045, -.275, .0); X, Y, Z = axes(lo, (60, 106, 92), h)
    f = cone_chain(X, Y, Z, [fp(-.028, -.002, .066), fp(.060, .000, .064), fp(.140, .003, .052), fp(.194, .000, .046)], [.0530, .0520, .0560, .0485])
    f = smin(f, cone_chain(X, Y, Z, [fp(-.004, 0, .128), fp(.078, .000, .078)], [.059, .052]), .030); f = smin(f, cone_chain(X, Y, Z, [fp(-.004, -.001, .10), fp(.000, -.002, .17), (.1362, .004, .25), (.1355, .003, .30)], [.060, .066, .076, .079]), .022)
    return Grid(np.maximum(f, .036-Z), h, lo)
def boots(skin):
    first = len(PIECES); G = boot_field(); seed(11)
    def crease(P):
        s, l = foot_sl(P); z = P[:, 2]; a = ss(.075, .12, z)*ss(.245, .19, z)*.0042; b = ss(.095, .125, s)*ss(.185, .150, s)*ss(.05, .07, z)*.0026
        return a*ridged(P, (9, 9, 34), 2.7)+b*ridged(np.stack([l, s, z], 1), (7, 40, 12), 8.1)+.0012*ridged(P, (24, 24, 24), 1.3)
    s = shell_from(G, .0040, 4300, crease, lambda V: V[:, 2] > .292)
    def f(k):
        def g(q):
            P = q.A["V0"]; a, l = foot_sl(P); z = P[:, 2]
            if k == "toe": return np.minimum(a-.128-.25*np.abs(l), .094-z-.0*a)
            if k == "heel": return np.minimum(-.016-a+.10*(z-.06), .122-z)
            if k == "rand": return .0600-z+.004*np.cos(a*18)
            if k == "tongue": return np.minimum(rrect(l, z, 0, .205, .034, .075, .012), a-.02)
        return g
    s.raise_(f("tongue"), .0022, "Fabric"); s.raise_(f("rand"), .0026, "Rubber"); s.raise_(f("heel"), .0028, "Rubber"); s.raise_(f("toe"), .0034, "PlasticBlack"); e, _ = edges_of(s.F)
    a, l = foot_sl(s.V); ang = np.arctan2(l, -a)[s.F]; ang = ang-2*np.pi*np.round((ang-ang[:, :1])/(2*np.pi)); UV = np.stack([ang*.075, s.V[:, 2][s.F]-.8*np.maximum(a[s.F]-.045, 0)], 2); wv = np.zeros(len(s.V)); cap = np.isin(s.m, [SLOTS.index("PlasticBlack")]); wv[s.F[s.wall & cap].ravel()] = .38
    p = piece(s.V, s.F, s.m, s.normals(), UV, wv, face_pid(s), boot_weights(skin, s.V), "boot"); shell = Surf(s.V, s.F); st = s.contour(f("toe"), -.0035)+s.contour(f("heel"), -.0035); v, t = stitches(st, .0075, .0046, .0013); piece(v, t, "Fabric", None, np.zeros((len(t), 3, 2)), 0, .4, boot_weights(skin, v), "boot_st", WEB)
    # sole: welt, puncture plate, lugged outsole
    c = A3(*fp(.082, 0, .046)); o = []
    for t in np.linspace(0, 2*np.pi, 72, endpoint=False):
        d = A3(np.cos(t), np.sin(t), 0); r = np.linspace(.02, .24, 200); q = G(c+d*r[:, None]); k = np.nonzero(q > 0)[0][0]; o.append((c+d*r[k])[:2])
    o = np.array(o); o = (np.roll(o, 1, 0)+2*o+np.roll(o, -1, 0))/4; tn = np.roll(o, -1, 0)-np.roll(o, 1, 0); nn = unit(np.stack([tn[:, 1], -tn[:, 0]], 1)); out = lambda k: [tuple(p) for p in o+nn*k]
    ps = [poly(out(.0060), .0130, 'Z', (0, 0, .0350), "Rubber", .003, 2, slice=9), poly(out(.0030), .0080, 'Z', (0, 0, .0275), "SteelDark", 0, 1, slice=9), poly(out(.0055), .0200, 'Z', (0, 0, .0085), "Rubber", .0035, 2, slice=9)]
    hw = lambda s_: max([abs((A3(*p, 0)-A3(ANKLE[0], ANKLE[1], 0))@FL) for p in o+nn*.004 if abs((A3(*p, 0)-A3(ANKLE[0], ANKLE[1], 0))@FA-s_) < .014] or [0])
    yaw = math.degrees(math.atan2(FL[1], FL[0]))
    for i, a in enumerate(np.arange(-.056, .234, .0285)):
        if .035 < a < .085: continue
        w = hw(a)
        for sd in (-1, 1):
            if w > .022: ps.append(box(w-.006, .0165, .0125, fp(a+.004*(i % 2), sd*(w/2+.0015), .0062), "Rubber", 0, 1, rot=(0, 0, yaw+sd*9)))
    ps += [box(.030, .042, .006, fp(.060, 0, .0070), "SteelDark", .002, 1, rot=(0, 0, yaw))]
    hard(skin, ps, lambda P: boot_weights(skin, P), "sole", .40)
    # straps with buckles outside, clamp ring on top
    for z, ax, w in ((.262, (0, 0, 1), .024), (.198, (0, .12, 1), .024), (.134, (.0, .62, 1), .026)):
        c = A3(*(fp(.004, 0, z) if z < .2 else (.1362, .004, z))); P = web(skin, ring_path(G, c, ax, .0022, .11, 40), w, .0034, "Rubber", True, G, lambda q: boot_weights(skin, q), True, on=shell); i = np.argmax(P[:, 0]); M = frame(P[i]+A3(.003, 0, 0), (1, 0, .0), (0, 0, 1))
        hard(skin, tf([box(.030, .0045, w+.006, (0, -.002, 0), "SteelRaw", .0014, 1), box(.012, .008, w-.004, (.004, -.005, 0), "SteelDark", .0015, 1), cyl(.0022, w+.004, (-.009, -.005, -w/2-.002), 'Z', "SteelRaw", 0, 8)], M), lambda q: boot_weights(skin, q), "bk")
    ring_ = [lathe([(.0745, -.006), (.0800, -.006), (.0845, -.001), (.0845, .009), (.0800, .014), (.0745, .014), (.0745, -.006)], (.1355, .003, .286), 'Z', "SteelRaw", .0015, 32, slice=9, seam=-1)]+[box(.010, .016, .017, (.1355+.0850*sx, .003, .290), "SteelDark", .002, 1) for sx in (-1, 1)]
    hard(skin, ring_, "calf_l", "bootring"); mirrored(skin, first)

def hand_joints(arm):
    M = arm.matrix_world; J = {b.name: np.array((M @ b.head_local)[:]) for b in arm.data.bones}; tips = {}
    for f in ("index", "middle", "ring", "pinky", "thumb"): a, b = J[f"{f}_02_l"], J[f"{f}_03_l"]; tips[f] = b+unit(b-a)*(.021 if f == "thumb" else .019)
    return J, tips
def gloves(skin, arm):
    first = len(PIECES); J, tips = hand_joints(arm); h = .0022; lo = A3(.372, -.312, .885); X, Y, Z = axes(lo, (104, 124, 128), h); hd = J["hand_l"]
    dor = np.cross(J["index_01_l"]-hd, J["pinky_01_l"]-hd); dor = unit(dor); dor = dor if dor@(tips["middle"]-J["middle_01_l"]) < 0 else -dor                 # back of the hand
    R3 = dict(index=(.0142, .0135, .0127, .0118), middle=(.0145, .0138, .0130, .0120), ring=(.0140, .0133, .0126, .0116), pinky=(.0132, .0124, .0117, .0108)); f = None
    for k, r in R3.items():
        q = cone_chain(X, Y, Z, [J[f"{k}_0{i}_l"] for i in (1, 2, 3)]+[tips[k]], r); f = q if f is None else smin(f, q, .0035)
    palm = None
    for k in R3: q = cone_chain(X, Y, Z, [hd+(J[f"{k}_metacarpal_l"]-hd)*.6, J[f"{k}_01_l"]], [.0265, .0170]); palm = q if palm is None else smin(palm, q, .010)
    palm = smin(palm, cone_chain(X, Y, Z, [J["index_01_l"]-dor*.003, J["pinky_01_l"]-dor*.003], [.0170, .0160]), .010); f = smin(f, palm, .008)
    f = smin(f, cone_chain(X, Y, Z, [hd+(J["thumb_01_l"]-hd)*.5, J["thumb_01_l"]+(J["thumb_02_l"]-J["thumb_01_l"])*.25, J["thumb_02_l"], J["thumb_03_l"], tips["thumb"]], [.0235, .0205, .0172, .0152, .0132]), .010)
    f = smin(f, cone_chain(X, Y, Z, [ELB+D2*L2*.70, ELB+D2*L2*.86, ELB+D2*L2*.98, hd+D2*.012], [.0600, .0545, .0430, .0350]), .016); G = Grid(blur(f, 1), h, lo)
    seg = []
    for k in list(R3)+["thumb"]:
        for i in (2, 3): a, b = J[f"{k}_0{i-1}_l"], J[f"{k}_0{i}_l"]; seg.append((b, unit(b-a)))
    def crease(P):
        t = (P-ELB)@D2/L2; o = .0034*ss(.835, .885, t)*ss(1.10, 1.02, t)*ridged(np.stack([P@unit(np.cross(D2, dor)), P@dor, P@D2], 1), (11, 11, 46), 5.2)+.0007*ridged(P, (45, 45, 45), 3.3)
        for c, d in seg: q = P-c; al = q@d; o -= .0016*np.exp(-(al/.0032)**2)*(np.linalg.norm(q, axis=1) < .022)
        return o
    s = shell_from(G, h, 4300, crease, lambda V: (V-ELB)@D2 < L2*.725)
    mc = (J["index_01_l"]+J["pinky_01_l"])/2; ax = unit(mc-hd); sd_ = unit(np.cross(dor, ax))
    def f_(k):
        def g(q):
            P = q.A["V0"]; q_ = P-hd; u, v, w = q_@sd_, q_@ax, (P-mc)@dor; t = q_@D2
            if k == "palm": return np.minimum(-w-.004-.10*np.maximum(0, v-.085), v-.012)
            if k == "back": return np.minimum(rrect(u, v, (mc-hd)@sd_*.55, .058, .030, .030, .010), w+.004)
            if k == "strap": return np.where(np.linalg.norm(q_, axis=1) < .09, .011-np.abs(t+.004), -.05)
        return g
    s.raise_(f_("palm"), .0010, "Rubber"); s.raise_(f_("strap"), .0026, "Rubber"); t = (s.V-ELB)@D2; uv = np.stack([(s.V@sd_)[s.F], (s.V@ax)[s.F]], 2)
    r_ = s.V-ELB; r_ = r_-(r_@D2)[:, None]*D2; an = np.arctan2(r_@np.cross(D2, dor), r_@dor)[s.F]; an = an-2*np.pi*np.round((an-an[:, :1])/(2*np.pi)); gl = t[s.F].mean(1) < L2-.004; uv[gl] = np.stack([an*.050, t[s.F]+2.0], 2)[gl]      # gauntlet: rolled round the forearm; the seam lies under the wrist strap
    W = skin.manny(s.V); e, _ = edges_of(s.F); n = len(s.V); use = np.nonzero(W.any(0))[0]; W[:, use] = lap(W[:, use].astype(float), e, 3, .5); cap = s.m == SLOTS.index("PaintDark"); wv = np.zeros(n); wv[s.F[s.wall & cap].ravel()] = .38
    p = piece(s.V, s.F, s.m, s.normals(), uv, wv, face_pid(s), Skin.norm(W), "glove"); shell = Surf(s.V, s.F); st = s.contour(f_("palm"), -.0025); v, F = stitches(st, .0060, .0036, .0010, .0006); i, w, _ = Surf(s.V, s.F).near(v); piece(v, F, "Fabric", None, np.zeros((len(F), 3, 2)), 0, .4, Skin.norm((Skin.norm(W)[s.F[i]]*w[:, :, None]).sum(1)), "glove_st", WEB)
    a, f, _ = plate_on(G, mc-ax*.036+dor*.03, dor, ax, rr(.066, .050, .012, n=3), .0065, "PaintDark", .0006, chamfer=.10); b, _, _ = plate_on(G, mc-ax*.036+dor*.03, dor, ax, rr(.046, .010, .004, n=2), .0085, "Rubber", .0006, rings_=(0, .5, 1.0), chamfer=.12); hard(skin, [a, b], "hand_l", "knuckle")
    # forearm cuff ring: clamps sleeve and gauntlet
    c = ELB+D2*L2*.725; q = [lathe([(.0545, -.011), (.0640, -.011), (.0680, -.006), (.0680, .006), (.0640, .011), (.0545, .011), (.0545, -.011)], (0, 0, 0), 'Z', "SteelRaw", 0, 32, slice=9), lathe([(.0530, .010), (.0650, .010), (.0650, .017), (.0610, .019), (.0530, .019), (.0530, .010)], (0, 0, 0), 'Z', "Rubber", 0, 26, slice=9)]
    q += ring([box(.007, .015, .017, (.0685, 0, 0), "SteelDark", .002, 1)], 4, 'Z', start=20)
    hard(skin, aim(q, c, D2), "lowerarm_l", "cuff"); mirrored(skin, first)
    # wrist unit on the left gauntlet
    seed(5); d = unit(dor*.85+_o*.25-D2*((dor*.85+_o*.25)@D2)); c = ELB+D2*L2*.865; M = frame(c+d*.0505, d, -D2)
    u = [poly(rect(.052, .084, ch=.010), .012, 'Y', (0, -.012, 0), "Rubber", .003, 2, slice=9), poly(rect(.046, .076, ch=.008), .012, 'Y', (0, -.023, 0), "PlasticBlack", .003, 2, slice=9), poly(rect(.036, .034, (0, .013), ch=.003), .002, 'Y', (0, -.0246, 0), "SteelRaw", .0008, 1, slice=9), poly(rect(.031, .029, (0, .013), ch=.002), .0016, 'Y', (0, -.0254, 0), "Lens", 0, 1, slice=9)]
    u += [cyl(.0042, .004, (x, -.0225, z), '-Y', m, .001, 12) for x, z, m in ((-.012, -.018, "PaintAccent"), (0, -.018, "SteelDark"), (.012, -.018, "SteelDark"), (-.012, -.029, "SteelDark"), (0, -.029, "SteelDark"))]+[cyl(.0055, .010, (.023, -.016, -.022), 'X', "SteelRaw", .001, 14)]
    hard(skin, tf(u, M), "lowerarm_l", "wrist"); a = np.linspace(0, 2*np.pi, 41)[:-1]
    for k, h_ in ((.806, .0012), (.930, .0016)): c2 = ELB+D2*L2*k; web(skin, ring_path(G, c2, D2, .0010, .08, 40), .018, .0026, "Rubber", True, G, lambda P: Skin.norm(skin.manny(P)), True, h_, on=shell)

# ================================================================== hard parts: hs.py solids bound to a bone
def with_uv(p, f):
    """Give a part its own texture layout: f(points of one face) -> list of (u, v). Box projection would leave a ruler-straight seam on round parts."""
    bm = bmesh.new(); bm.from_mesh(p.me); l = bm.loops.layers.uv.get("UVMap") or bm.loops.layers.uv.new("UVMap")
    for q in bm.faces:
        for k, c in zip(q.loops, f([v.co for v in q.verts])): k[l].uv = c
    bm.to_mesh(p.me); bm.free(); p.uv = True; return p
def turned(p, seam=1):
    """Texture rolled round the turning axis (local Z), its seam on the side of local +Y (seam = 1, the wearer's side in the pack) or -Y."""
    r_ = max(math.hypot(v.co.x, v.co.y) for v in p.me.vertices); z = [v.co.z for v in p.me.vertices]; mid = (min(z)+max(z))/2
    def f(c):
        a = [math.atan2(q.x*seam, -q.y*seam) for q in c if math.hypot(q.x, q.y) > 1e-5]; a0 = a[0]; o = []
        for q in c:
            d = math.hypot(q.x, q.y); b = math.atan2(q.x*seam, -q.y*seam) if d > 1e-5 else a0; b -= 2*math.pi*round((b-a0)/(2*math.pi)); o.append((b*r_, q.z+math.copysign(r_-d, q.z-mid)))
        return o
    return with_uv(p, f)
_lathe, _tube = hs.lathe, hs.tube
def lathe(profile, *a, seam=1, **k): return turned(_lathe(profile, *a, **k), seam)
def tube(ro, ri, h, *a, **k): return turned(_tube(ro, ri, h, *a, **k))
def polar(p, centre, pole, r_):
    """Texture rolled out from a pole, without any seam on the half the pole looks at."""
    w = Vector(pole).normalized(); u = w.cross(Vector((1, 0, 0))).normalized(); v = w.cross(u); C = Vector(centre)
    def f(c):
        o = []
        for q in c: d = (q-C).normalized(); t = math.acos(max(-1, min(1, d.dot(w)))); a, b = d.dot(u), d.dot(v); n = max(math.hypot(a, b), 1e-9); o.append((a/n*t*r_, b/n*t*r_))
        return o
    return with_uv(p, f)
def tape(pts, nrm, w, t, mat, k=1.):
    """Flat strip through pts like doorlock.ribbon, with the texture running along it."""
    P = [Vector(p) for p in pts]; bm = bmesh.new(); l = bm.loops.layers.uv.new("UVMap"); S = [0]; rs = []; sec = ((-1, 0), (1, 0), (1, .8), (.92, 1), (-.92, 1), (-1, .8)); us = (-1, 1, 1.1, 1.2, 2.9, 3.0, 3.1)
    for i, p in enumerate(P):
        T_ = (P[min(i+1, len(P)-1)]-P[max(0, i-1)]).normalized(); N = Vector(nrm[i]).normalized(); B = T_.cross(N).normalized(); rs.append([bm.verts.new(p+B*a*w/2+N*b*t) for a, b in sec])
        if i: S.append(S[-1]+(P[i]-P[i-1]).length)
    for i in range(len(P)-1):
        for j in range(6):
            q = (j+1) % 6; f = bm.faces.new((rs[i][j], rs[i][q], rs[i+1][q], rs[i+1][j]))
            for g, (a, b) in zip(f.loops, ((us[j], i), (us[j+1], i), (us[j+1], i+1), (us[j], i+1))): g[l].uv = (a*w/2*k, S[b]*k)
    bm.faces.new(rs[0]); bm.faces.new(rs[-1]); return Part(_me(bm), mat, 0, raw=True, uv=True, smooth=181)
def label(name, w, r_, z, deg):
    """Printed label glued round a cylinder of radius r_ (local Z axis), centred at angle deg (0 = -Y)."""
    k = next(q for q in json.load(open(os.path.join(ROOT, "Art", "lib", "signs.json"), encoding="utf-8"))["signs"] if q["id"] == name); x, y, sw, sh = k["rect"]; h = w*sh/sw; n = 8; bm = bmesh.new(); l = bm.loops.layers.uv.new("UVMap"); c = []
    for i in range(n+1): a = math.radians(deg)+(i/n-.5)*w/r_; c.append([bm.verts.new((math.sin(a)*R_, -math.cos(a)*R_, z+q*h)) for R_, q in ((r_+.0012, -.5), (r_+.0012, .5))])
    for i in range(n):
        f = bm.faces.new((c[i][0], c[i+1][0], c[i+1][1], c[i][1]))
        for g, (a, b) in zip(f.loops, ((i, 0), (i+1, 0), (i+1, 1), (i, 1))): g[l].uv = ((x+sw*a/n)/4096, 1-(y+sh*(1-b))/4096)
    return Part(_me(bm), "Sign", 0, raw=True, uv="keep", smooth=181)
def frame(c, out, up):
    """Matrix for parts authored facing -Y with Z up: local -Y -> out, local Z -> up."""
    y = -Vector(out).normalized(); z = Vector(up); z = (z-y*z.dot(y)).normalized(); x = y.cross(z); return Matrix.Translation(Vector(c)) @ Matrix((x, y, z)).transposed().to_4x4()
def hard(skin, parts, bind, name="part", cap=.58, kind=WEB, uv=2.0):
    """Build hs parts, register them with one bone (name) or a weight function."""
    ps = flat(parts)
    for q in ps:
        q.mat = {"PaintRed": "PaintAccent", "Brass": "SteelRaw", "PaintGrey": "PaintWhite", "SteelGalv": "SteelRaw"}.get(q.mat, q.mat)          # slots the suit may use
        if q.raw: continue
        c = np.array([v.co[:] for v in q.me.vertices]); d = (c.max(0)-c.min(0)).max()*q.M.median_scale
        if d < .09: q.seg = 1; q.slice = 9
        elif d < .45: q.seg = min(q.seg, 2)
        if q.bv < .0008: q.bv = 0
    ob = build(name, ps, ao=False); me = ob.data; me.calc_loop_triangles(); n = len(me.vertices); V, F = read(me); L = np.empty(len(F)*3, np.int32); me.loop_triangles.foreach_get("loops", L); N = np.empty(len(me.loops)*3, np.float32); me.corner_normals.foreach_get("vector", N); U = np.empty(len(me.loops)*2, np.float32); me.uv_layers[0].uv.foreach_get("vector", U)
    mi = np.empty(len(me.polygons), np.int32); me.polygons.foreach_get("material_index", mi); tp = np.empty(len(F), np.int32); me.loop_triangles.foreach_get("polygon_index", tp); sl = np.array([SLOTS.index(m.name) for m in me.materials]); C = np.empty(n*4, np.float32); me.color_attributes["Col"].data.foreach_get("color", C); C = C.reshape(-1, 4)
    soft = np.isin(sl[mi[tp]], [SLOTS.index(k) for k in ("Fabric", "SuitFabric", "Rubber", "PlasticBlack", "Lens", "Sign")]); C[F[soft].ravel(), 0] = np.minimum(C[F[soft].ravel(), 0], .30)
    NC, UC, M_ = N.reshape(-1, 3)[L].reshape(-1, 3, 3).astype(float), U.reshape(-1, 2)[L].reshape(-1, 3, 2), sl[mi[tp]]; UC = UC*np.where(np.isin(M_, [SLOTS.index(k) for k in ("Sign", *CLOTH_SLOTS)]), 1., uv)[:, None, None]        # small parts carry finer chips and scratches than a wall
    # Blender's cutting and bevelling may number the same vertices differently from run to run: put vertices and faces into a fixed order
    k = np.round(V, 5); o = np.lexsort((C[:, 0], C[:, 2], k[:, 2], k[:, 1], k[:, 0])); inv = np.empty(n, np.int64); inv[o] = np.arange(n); V, C, F = V[o], C[o], inv[F]
    r = F.argmin(1); q = (r[:, None]+np.arange(3)) % 3; i = np.arange(len(F))[:, None]; F, NC, UC = F[i, q], NC[i, q], UC[i, q]; o = np.lexsort((F[:, 2], F[:, 1], F[:, 0])); F, NC, UC, M_ = F[o], NC[o], UC[o], M_[o]
    p = piece(V, F, M_, NC, UC, np.minimum(C[:, 0], cap), C[:, 2], skin.one(bind, n) if isinstance(bind, str) else Skin.norm(bind(V)), name, kind); bpy.data.objects.remove(ob); bpy.data.meshes.remove(me); return p
def seat_on(P, N, B, w, S, free):
    """Height and tilt of a strap that lies on the finished cloth: (offset of the centre line, slope across) per point. free: points that already hang in the air."""
    m = len(P); a = np.array([-1, -.5, 0, .5, 1.]); h = np.full((m, 5), -.012)
    for i in range(m):
        for k in range(5):
            o = P[i]+B[i]*a[k]*w/2+N[i]*.022; q = S.ray(o, -N[i])
            if q is not None: h[i, k] = np.clip(.022-np.linalg.norm(q[0]-o), -.012, .016)
    t = np.clip((h*a).sum(1)/(a*a).sum(), -.006, .006); c = (h-t[:, None]*a).max(1); c = np.where(free, np.maximum(c, 0), c); wrap = dict(mode='wrap') if free is False else dict(mode='edge')
    c = np.max([np.roll(c, k) for k in (-1, 0, 1)], 0) if free is False else np.max([np.concatenate([c[:1], c[:-1]]), c, np.concatenate([c[1:], c[-1:]])], 0)
    for _ in range(4): c, t = (np.convolve(np.pad(x, 1, **wrap), (.25, .5, .25), 'valid') for x in (c, t))
    return c+.0006, t
def web(skin, P, w, th, mat, closed, G, bind, flat_=False, lift=.0, on=None, tail=0):
    """Webbing strip: five points across, draped on the field G or, better, on the finished cloth `on`, with folded edges. Returns the centre line it ended on. tail: so many points at the end hang free."""
    P = np.asarray(P); m = len(P); T_ = unit(np.roll(P, -1, 0)-np.roll(P, 1, 0) if closed else np.gradient(P, axis=0)); N = G.grad(P); N = unit(N-(N*T_).sum(1, keepdims=True)*T_)
    for _ in range(3): N = unit((np.roll(N, 1, 0)+2*N+np.roll(N, -1, 0)) if closed else np.concatenate([N[:1], N[:-2]+2*N[1:-1]+N[2:], N[-1:]]))
    B = np.cross(T_, N); lv = G(P).mean(); rows = []; free = np.arange(m) >= m-tail if not closed else False
    if on is not None: c, t = seat_on(P, N, B, w, on, free)
    for a, h in ((-1, -.005), (-1, .72*th), (-.88, th), (0, th), (.88, th), (1, .72*th), (1, -.005)):
        q = P+B*(a*w/2)
        if on is not None: q = q+N*(c+t*a)[:, None]
        else: d = (lv-G(q)) if not flat_ else 0; q = q+N*(np.clip(d, -.02, .02)[:, None]*.85 if not flat_ else 0)
        rows.append(q+N*(h+lift))
    k = len(rows); V = np.stack(rows, 1).reshape(-1, 3); F = []
    for i in range(m if closed else m-1):
        j = (i+1) % m
        for c_ in range(k-1): a, b, d, e = i*k+c_, i*k+c_+1, j*k+c_+1, j*k+c_; F += [(a, d, b), (a, e, d)]
    if not closed:
        for i in (0, m-1): F += [(i*k, i*k+c_, i*k+c_+1) if i == 0 else (i*k, i*k+c_+1, i*k+c_) for c_ in range(1, k-1)]
    F = np.array(F); fn = np.cross(V[F[:, 1]]-V[F[:, 0]], V[F[:, 2]]-V[F[:, 0]])
    if (fn*np.repeat(N[np.minimum(F[:, 0]//k, m-1)], 1, 0)).sum() < 0: F = F[:, ::-1]
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]); off = R(0, 3); uv = np.zeros((len(F), 3, 2)); uv[:, :, 1] = off+s[F//k]; u = np.array([-1.1, -1, -.88, 0, .88, 1, 1.1])*w/2; uv[:, :, 0] = u[F % k]
    if closed: wrap = (F//k).max(1)-(F//k).min(1) > m/2; uv[wrap, :, 1] = np.where((F//k)[wrap] == 0, off+s[-1]+np.linalg.norm(P[0]-P[-1]), uv[wrap, :, 1])
    piece(V, F, mat, None, uv*(.5 if mat in CLOTH_SLOTS else 1), np.tile([0, .3, .2, 0, .2, .3, 0], m), None, bind(V), "web", WEB); return P if on is None else P+N*(c+lift)[:, None]
def plate_on(G, c, n, up, outline, th, mat="PaintDark", level=0., rings_=(0, .35, .7, .93, 1.0), chamfer=.055, lift=0.):
    """Rigid shell pressed to shape over the garment: quadratic fit of the surface under the outline. Returns (Part, surface function)."""
    c, n = A3(*c), unit(A3(*n)); e2 = A3(*up); e2 = unit(e2-n*(e2@n)); e1 = np.cross(e2, n); o = np.array(dl.dens(outline, .014)[:-2]); a, b = np.meshgrid(np.linspace(o[:, 0].min(), o[:, 0].max(), 11), np.linspace(o[:, 1].min(), o[:, 1].max(), 11)); uv = np.stack([a.ravel(), b.ravel()], 1); hs_ = np.linspace(.07, -.09, 81); H_ = np.full(len(uv), np.nan)
    for t in hs_: q = c+e1*uv[:, :1]+e2*uv[:, 1:]+n*t; f = G(q)-level; H_ = np.where(np.isnan(H_) & (f < 0), t, H_)
    ok = ~np.isnan(H_); B = lambda u, v: np.stack([np.ones_like(u), u, v, u*u, u*v, v*v], -1); k = np.linalg.lstsq(B(uv[ok, 0], uv[ok, 1]), H_[ok], rcond=None)[0]; f = lambda u, v, h=0.: c+e1*np.asarray(u, float)[..., None]+e2*np.asarray(v, float)[..., None]+n*(B(np.asarray(u, float), np.asarray(v, float))@k+lift+h)[..., None]
    bm = bmesh.new(); mid = o.mean(0); R_ = []
    prof = [(s, th*(1-.0*s)) for s in rings_[1:-1]]+[(1-chamfer, th), (1, th*.62), (1, -.006)]
    ctr = bm.verts.new(f(*mid, th))
    for s, h in prof: q = mid+(o-mid)*s; R_.append([bm.verts.new(p) for p in f(q[:, 0], q[:, 1], h)])
    m = len(o)
    for i in range(m): bm.faces.new((ctr, R_[0][i], R_[0][(i+1) % m]))
    for A_, B_ in zip(R_, R_[1:]):
        for i in range(m): bm.faces.new((A_[i], B_[i], B_[(i+1) % m], A_[(i+1) % m]))
    bm.faces.new(R_[-1]); return Part(_me(bm), mat, 0, 1, slice=9, smooth=24), f, (e1, e2, n)

# ------------------------------------------------------------------ helmet and neck ring (geometry adapted from doorlock.helmet_parts: SM_Prop_Helmet)
HK = .93
def helmet():
    """Returns (parts turning with the head, parts of the neck ring). Local space of the prop: ring plane z = 0, looks to -Y."""
    A, B, C, Z = .148, .168, .165, .188; ps = []
    def ell(k, n=44, m=20, z0=-.150, mat="PaintWhite"): return loft([[(A*k*math.sin(t)*math.cos(2*math.pi*i/n), B*k*math.sin(t)*math.sin(2*math.pi*i/n), Z+C*k*math.cos(t)) for i in range(n)] for t in np.linspace(.06, math.acos(z0/C), m)], mat, smooth=70)
    shell = cut(ell(1.0), poly(rr(.232, .176, .070, (0, Z+.012), 8), .32, 'Y', (0, -.33, 0), bv=0)); shell.raw = True; shell.smooth = 60; polar(shell, (0, 0, Z), (0, .75, .66), .16)
    vis = cut(ell(.970, 40, 18, -.13, "PlasticBlack"), box(.5, .36, .6, (0, .115, .2), bv=0), box(.5, .5, .2, (0, 0, Z-.215), bv=0)); vis.raw = True; vis.smooth = 60; ps += [shell, vis]
    def onto(x, z, k=1.0): q = 1-(x/A)**2-((z-Z)/C)**2; y = -B*math.sqrt(max(0, q)); return Vector((x*k, y*k, Z+(z-Z)*k)), Vector((x/A**2, y/B**2, (z-Z)/C**2)).normalized()
    ps += [sweep([onto(x, z)[0] for x, z in dl.dens(rr(.232, .176, .070, (0, Z+.012), 8), .02)], .0075, "SteelDark", 8, caps=False), sweep([onto(x, z, 1.004)[0] for x, z in dl.dens(rr(.252, .196, .080, (0, Z+.012), 8), .02)], .0085, "PaintAccent", 8, caps=False)]
    og = rr(.252, .196, .080, (0, Z+.012), 10)
    for i in range(0, len(og), 4): c, nn = onto(*og[i], 1.045); ps += [aim([bolt((0, 0, 0), 'Z', .0042)], c, nn)]
    ps += [loft([sup(a, b, z, 2, n=44) for z, a, b in ((-.004, .112, .112), (.020, .116, .117), (.046, .123, .124), (.066, .127, .133), (.090, .127, .143), (.105, .118, .134))], "PaintWhite")]; polar(ps[-1], (0, 0, Z), (0, .75, .66), .16)
    ps += [box(.050, .020, .022, (0, -.140, .062), "PlasticBlack", .004, rot=(22, 0, 0))]+[mark(.036, .003, .003, (0, -.1515+.0016*k, .056+.005*k), "SteelRaw") for k in range(3)]
    for sx in (-1, 1): ps += aim([lathe([(0, 0), (.043, 0), (.043, .008), (.034, .018), (.020, .018), (.018, .014), (0, .014)], (0, 0, 0), 'Z', "PaintDark", .002, 28), bolt((0, 0, .014), 'Z', .008)]+ring(bolt((.034, 0, .013), 'Z', .0032), 6), (sx*(A-.004), .018, Z-.012), (sx, 0, 0))
    ps += aim([cyl(.019, .070, mat="PaintDark", bv=.003, n=22), tube(.022, .016, .012, (0, 0, .066), 'Z', "SteelRaw", .0015, 22), cyl(.0165, .004, (0, 0, .066), 'Z', "Lens", 0, 20)], (-.128, -.030, Z+.118), (0, -1, -.06))+[box(.030, .055, .030, (-.120, -.004, Z+.098), "PaintDark", .005, rot=(0, -38, 0))]
    ps += [box(.030, .060, .026, (.122, -.030, Z+.112), "PaintDark", .005, rot=(0, 40, 0))]+aim([cyl(.009, .010, mat="PlasticBlack", bv=.001, n=16), cyl(.006, .012, mat="Lens", bv=0, n=14)], (.124, -.058, Z+.114), (0, -1, 0))
    # bumper over the crown: painted base strip, rubber wear strip let into it, clamped at both ends
    at = lambda a, h=.004: Vector((0, (B+h)*math.sin(a), Z+(C+h)*math.cos(a))); nr_ = lambda a: Vector((0, math.sin(a)/B, math.cos(a)/C)).normalized(); A_ = np.linspace(-.42, 1.46, 22); ps += [tape([at(a) for a in A_], [nr_(a) for a in A_], .042, .0070, "PaintWhite"), tape([at(a, .0085) for a in A_[1:-1]], [nr_(a) for a in A_[1:-1]], .019, .0068, "Rubber")]
    for a in (A_[0]+.03, A_[-1]-.03): ps += tf([box(.048, .0100, .015, (0, -.004, 0), "SteelDark", .0022, 1)]+[bolt((x, -.0090, 0), '-Y', .0036) for x in (-.0165, .0165)], frame(at(a, .006), nr_(a), (0, -math.cos(a), math.sin(a))))
    ps += [aim([bolt((0, 0, 0), 'Z', .0030)], at(a, .0112)+Vector((x, 0, 0)), nr_(a)) for a in np.linspace(-.12, 1.16, 6) for x in (-.0148, .0148)]
    ps += grab((0, -.035, Z+C+.004), (0, .065, Z+C-.010), (0, 0, .020), .0055, "SteelRaw")
    # back of the shell: cast service cover with a vent slot row and the lamp lead clipped down to the skirt
    bk = lambda x, z, k=1.0: (Vector((x*k, B*math.sqrt(max(0, 1-(x/A)**2-((z-Z)/C)**2))*k, Z+(z-Z)*k)))
    def on_back(outline, z0, h, mat, s_=1.0):
        o = dl.dens(outline, .012)[:-2]; ctr = np.mean(o, 0); rows = [[bk(ctr[0]+(x-ctr[0])*q, z0+ctr[1]+(z-ctr[1])*q, 1+g) for x, z in o] for q, g in ((1.0, -.01), (1.0, h*.6), (.94, h), (.6, h), (.05, h))]
        q = dl.loft(rows[::-1], mat, raw=False, bv=0, smooth=30); q.slice = 9; return q
    ps += [on_back(rect(.120, .070, ch=.016), Z-.050, .050, "PaintDark")]+[tf([box(.066, .005, .0050, (0, 0, 0), "PlasticBlack", 0)], frame(bk(0, Z-.050+z, 1.050), bk(0, Z-.050+z)-Vector((0, 0, Z)), (0, 0, 1))) for z in (-.018, -.006, .006, .018)]
    ps += [aim([bolt((0, 0, 0), 'Z', .0036)], bk(x, Z-.050+z, 1.047), bk(x, Z-.050+z)-Vector((0, 0, Z))) for x in (-.050, .050) for z in (-.022, .022)]
    lead = [Vector((-.128, .018, Z+.100)), bk(-.112, Z+.070, 1.03), bk(-.100, Z+.020, 1.028), bk(-.090, Z-.030, 1.028), bk(-.078, Z-.075, 1.028), Vector((-.066, .112, .085)), Vector((-.060, .106, .060))]; ps += [sweep(curve(lead, 6), .0040, "Rubber", 6)]+[box(.013, .009, .008, bk(x, z, 1.030), "SteelDark", .0015, rot=(0, 0, 40)) for x, z in ((-.106, Z+.045), (-.086, Z-.045))]
    nr = [lathe([(.128, -.018), (.150, -.018), (.1545, -.013), (.1545, .004), (.147, .013), (.147, .026), (.138, .034), (.1300, .034), (.128, .030), (.128, -.018)], (0, 0, 0), 'Z', "SteelRaw", 0, 52, slice=9, seam=-1), torus(.1290, .0045, (0, 0, .032), 'Z', "Rubber", 40, 6)]
    nr += ring([box(.022, .034, .018, (.1565, 0, -.004), "SteelDark", .003), bolt((.1675, 0, -.004), 'X', .004)], 6, 'Z', start=30)+ring(bolt((.1505, 0, .013), 'Z', .0032), 12, 'Z', start=15)
    return ps, nr
def battered(p, M):
    """Years of knocks on the helmet: paint rubbed through where it hits pipes and door frames, sweat and hand grease round the skirt."""
    q = (p["V"]-np.array(M.translation[:]))/HK; w = np.array(p["wear"]); white = np.zeros(len(q), bool); white[p["F"][p["m"] == SLOTS.index("PaintWhite")].ravel()] = 1; n = np.array([[noise.noise(Vector(a*k)+Vector((3.3, 8.1, 1.7))) for k in (11, 34)] for a in q])
    crown = ss(.24, .33, q[:, 2])*.30+ss(.08, .14, np.abs(q[:, 0]))*ss(.16, .24, q[:, 2])*.16+ss(.10, .16, q[:, 1])*ss(.28, .20, np.abs(q[:, 2]-.05))*.05; hit = ss(.16, .46, n[:, 0]*.9+n[:, 1]*.45+crown)
    p["wear"] = np.where(white, np.maximum(w*.75, .36+.36*hit), w).astype(np.float32); p["soil"] = np.where(white, np.clip(.22+.55*ss(.13, .05, q[:, 2])+.55*ss(-.1, .45, n[:, 0]*.6+n[:, 1]*.5-.1)+.30*ss(.26, .34, q[:, 2]), 0, 1), 0)
def head_gear(skin):
    M = Matrix.Translation((0, RING_Y, RING_Z-.012)) @ Matrix.Scale(HK, 4); h, r = helmet(); p = hard(skin, tf(h, M), "head", "helmet"); battered(p, M); M1 = Matrix.Translation((0, RING_Y, RING_Z)); hard(skin, tf(r, M1), "spine_05", "neckring")
    pr = [(.1235, -.006), (.1235, .010), (.1265, .016), (.1205, .021), (.1260, .027), (.1195, .032), (.1245, .038), (.1175, .044), (.1130, .050)]; b = lathe([(.105, -.006)]+pr+[(.105, .050), (.105, -.006)], (0, 0, 0), 'Z', "Rubber", 0, 40, slice=9, seam=-1); b.raw = True; b.smooth = 181
    def w(P): k = ss(.002, .046, P[:, 2]-RING_Z); W = np.zeros((len(P), len(skin.bones))); W[:, skin.i["spine_05"]] = 1-k; W[:, skin.i["head"]] = k; return W
    hard(skin, tf([b], M1), w, "bellows")

# ------------------------------------------------------------------ life-support pack
def strapbuckle(w=.046, mat="SteelRaw"):
    """Ladder-lock buckle facing -Y, webbing runs along Z."""
    a = w/2+.007; return [poly(rect(2*a, .040, ch=.005), .0045, 'Y', (0, -.0045, 0), mat, .0014, 1, holes=[rect(w, .008, (0, .0095)), rect(w, .008, (0, -.0095))], slice=9), cyl(.0032, 2*a-.004, (-a+.002, -.0055, 0), 'X', "SteelDark", 0, 8), box(w-.004, .0030, .058, (0, -.0045, -.030), "Fabric", .001, 1), box(w-.002, .0060, .010, (0, -.0055, -.056), "Fabric", .002, 1)]
def pack_parts():
    """Rebreather pack authored like a wall prop: back plane y = 0, faces -Y (away from the wearer), x to the wearer's right, z = 0 at the bumper."""
    ps = []; W_ = .150; seed(77)
    ps += [poly(rect(.292, .392, (0, .212), ch=.034), .012, 'Y', (0, -.014, 0), "PaintDark", .004, 2, holes=[slot(.150, .020, (0, .060)), slot(.150, .020, (0, .098))])]
    ps += [loft([[(x+a, y, z) for a, y in ((-.034, -.004), (-.030, .016), (-.012, .021), (.012, .021), (.030, .016), (.034, -.004))] for z in np.linspace(.030, .395, 9)], "Fabric") for x in (-.088, .088)]               # back cushions
    # carrying frame of bent tube, with the bumper that guards the canisters
    for s in (-1, 1): ps += [sweep(fillet([(s*W_, -.030, .012), (s*W_, -.030, .372), (s*.112, -.030, .420), (s*.060, -.030, .420)], .030, 5), .0085, "SteelDark", 10)]+[box(.024, .026, .022, (s*W_, -.024, z), "SteelDark", .004) for z in (.075, .200, .335)]+[bolt((s*W_, -.037, z), '-Y', .0042) for z in (.075, .200, .335)]
    ps += [sweep(fillet([(-W_, -.030, .040), (-W_, -.030, .000), (-W_+.006, -.128, -.004), (W_-.006, -.128, -.004), (W_, -.030, .000), (W_, -.030, .040)], .034, 6), .0085, "SteelDark", 10)]+[box(.030, .108, .006, (x, -.070, -.003), "SteelDark", .002) for x in (-.068, .068)]
    # gas manifold housing: cast box with sloped back, lid on a shadow gap
    ps += [poly([(-.012, .272), (-.104, .272), (-.124, .290), (-.128, .360), (-.100, .404), (-.012, .414)], .262, 'X', (-.131, 0, 0), "PaintWhite", .012, 3, slice=.09)]+[poly([(-.012, .282), (-.100, .282), (-.116, .296), (-.119, .356), (-.094, .394), (-.012, .403)], .008, 'X', (s*.1345-.004, 0, 0), "PaintDark", .003, 2, slice=9) for s in (-1, 1)]
    ps += [poly(rect(.172, .066, (-.030, .326), ch=.010), .003, 'Y', (0, -.1285, 0), "PlasticBlack", 0, 1, slice=9), poly(rect(.166, .060, (-.030, .326), ch=.008), .0085, 'Y', (0, -.1350, 0), "PaintWhite", .003, 2, slice=.06)]+[p for x in (-.104, .044) for z in (.306, .346) for p in dl.qturn((x, -.1350, z), .0050)]
    ps += [sign("PRESSURE", .092, (-.046, -.1352, .326), False)[0], *sign("w_pressure", .036, (.021, -.1352, .326), False)]
    # valve block, isolation valve and contents gauge on the wearer's right
    vb = (.092, -.128, .322); ps += [poly(rect(.050, .056, (vb[0], vb[2]), ch=.008), .020, 'Y', (0, -.145, 0), "SteelRaw", .003, 2, slice=9)]+gauge((.092, -.143, .333), .0215, 35, False)+[bolt((.092+x, -.145, .322+z), '-Y', .0030) for x in (-.019, .019) for z in (-.022,)]
    hwl = handwheel(.026, (0, 0, 0), '-Y', "PaintAccent", 5); ps += tf([hwl, cyl(.008, .030, (0, .034, 0), '-Y', "SteelRaw", .001, 12), cyl(.013, .012, (0, .036, 0), '-Y', "SteelDark", .0015, 6)], Matrix.Translation((.171, -.066, .322)) @ Matrix.Rotation(math.radians(90), 4, 'Z'))
    # scrubber canisters: quick-change cartridges, held by two clamp bands
    for x, tag in ((-.068, 0), (.068, 1)):
        c = [lathe([(0, 0), (.040, 0), (.049, .006), (.049, .024), (.0535, .028), (.0535, .036), (.0555, .038), (.0555, .208), (.050, .218), (.030, .226), (0, .226)], (0, 0, 0), 'Z', "PaintWhite", .0015, 40, slice=.10), lathe([(.0545, .0), (.0595, .0), (.0595, .010), (.0545, .010), (.0545, 0)], (0, 0, .028), 'Z', "SteelRaw", .0015, 32, slice=9), lathe([(.0550, 0), (.0568, 0), (.0568, .022), (.0550, .022), (.0550, 0)], (0, 0, .182), 'Z', "PaintAccent", 0, 40, slice=9)]; c[-1].raw = True
        c += ring([box(.010, .010, .020, (.0485, 0, .014), "PaintWhite", .003, 1)], 10, 'Z', start=18)+[tube(.036, .022, .034, (0, 0, .214), 'Z', "SteelRaw", .002, 28), tube(.040, .030, .012, (0, 0, .232), 'Z', "SteelDark", .0015, 6)]
        for z in (.066, .150): c += [lathe([(.0550, 0), (.0578, 0), (.0578, .016), (.0550, .016), (.0550, 0)], (0, 0, z), 'Z', "Stainless", 0, 36, slice=9)]+tf([box(.030, .010, .020, (0, -.004, 0), "SteelDark", .002, 1), box(.036, .005, .012, (.002, -.011, 0), "SteelRaw", .0015, 1), cyl(.003, .018, (.018, -.009, -.009), 'Z', "SteelRaw", 0, 8)], Matrix.Rotation(math.radians(-28 if tag else 28), 4, 'Z') @ Matrix.Translation((0, -.0570, z+.008)))
        c += [label("CYL_HE", .050, .0555, .0505, 16)] if tag else []
        ps += move(c, x, -.074, .034)
    ps += [sweep(fillet([(0, -.050, .280), (0, -.050, .020), (-.050, -.052, .016)], .012, 4), .0060, "Stainless", 8), sweep(fillet([(0, -.066, .280), (0, -.066, .036), (.050, -.064, .030)], .012, 4), .0060, "Stainless", 8), box(.030, .040, .014, (0, -.050, .150), "SteelDark", .003)]
    # emergency oxygen bottle on the wearer's left, strapped to the frame
    b = [lathe([(0, 0)]+[(.0245*math.sin(math.radians(a)), .022*(1-math.cos(math.radians(a)))) for a in range(18, 91, 18)]+[(.008+.0165*math.cos(math.radians(a)), .186+.026*math.sin(math.radians(a))) for a in range(0, 91, 18)]+[(.008, .224), (0, .224)], (0, 0, 0), 'Z', "PaintAccent", 0, 36, slice=.06), cyl(.0105, .020, (0, 0, .218), 'Z', "SteelRaw", .0015, 6), cyl(.0070, .016, (0, 0, .236), 'Z', "SteelRaw", .001, 12), cyl(.0135, .011, (0, 0, .250), 'Z', "Rubber", .002, 10)]
    b += [tube(.0275, .0240, .014, (0, 0, z), 'Z', "SteelDark", .001, 36) for z in (.045, .150)]+[box(.030, .012, .012, (.026, .022, z+.007), "SteelDark", .002, 1, rot=(0, 0, 45)) for z in (.045, .150)]; ps += move(b, -.184, -.074, .062)
    ps += [sweep(fillet([(-.176, -.074, .294), (-.164, -.073, .300), (-.154, -.070, .318), (-.137, -.066, .322)], .010, 4), .0042, "Stainless", 7), cyl(.009, .010, (-.139, -.064, .322), '-X', "SteelRaw", .001, 6)]
    # lift handle, webbing over the canisters, D-rings for the harness
    ps += grab((-.062, -.052, .409), (.062, -.052, .409), (0, -.006, .036), .0068, "SteelRaw")+[sweep([(-.040, -.058, .445), (.040, -.058, .445)], .0100, "Rubber", 12)]
    h_ = [(W_-.013, -.0195), (W_+.002, -.0170), (W_+.0118, -.0250), (W_+.0085, -.0400), (.141, -.054), (.128, -.090), (.103, -.124), (.068, -.1345)]; pr = [(-x, y) for x, y in h_]+[(0, -.1335)]+h_[::-1]      # both ends go round the uprights of the frame
    q = curve([Vector((x, y, .146)) for x, y in pr], 4); ps += [tape(q, [(q[min(i+1, len(q)-1)]-q[max(i-1, 0)]).cross(Vector((0, 0, 1))) for i in range(len(q))], .030, .0030, "Fabric", .5)]
    ps += tf(strapbuckle(.030), Matrix.Translation((.012, -.1365, .146)) @ Matrix.Rotation(math.radians(90), 4, 'Y'))
    return ps
PACK = (0, .162, 1.078)
def pack(skin):
    M = Matrix.Translation(PACK) @ Matrix.Rotation(math.pi, 4, 'Z'); hard(skin, tf(pack_parts(), M), "spine_05", "pack", .64); ps = []
    # breathing hoses: housing -> back of the neck ring, short and behind the head
    for s in (-1, 1):
        a = math.radians(90-s*31); d = Vector((math.cos(a), math.sin(a), 0)); e = Vector((0, RING_Y, RING_Z-.003))+d*.150; q = [Vector((s*.092, .210, 1.476)), Vector((s*.093, .211, 1.500)), Vector((s*.095, .205, 1.533)), e+d*.036+Vector((0, .006, .010)), e+d*.016]
        ps += [hose(q, .0150, "Rubber", .0100, .16, n=10)]+aim([cyl(.0195, .010, mat="SteelRaw", bv=.0015, n=18), cyl(.0175, .012, (0, 0, .008), mat="SteelDark", bv=.0015, n=8)], q[0]+Vector((0, 0, -.006)), (0, 0, 1))+aim([cyl(.0195, .020, mat="SteelRaw", bv=.0015, n=18), cyl(.0175, .010, (0, 0, .018), mat="SteelDark", bv=.0015, n=8)], e-d*.006, d)
    for s in (-1, 1): ps += tf(dring(.048), frame((s*.140, .152, 1.098), (s*.35, 1, 0), (-s*.9, 0, .3)))
    hard(skin, ps, "spine_05", "hoses")
def dring(w=.034, mat="SteelRaw"):
    a = w/2; return [sweep(fillet([(-a, -.004, 0), (a, -.004, 0), (a, -.004, -.010), (a*.55, -.004, -.024), (-a*.55, -.004, -.024), (-a, -.004, -.010), (-a, -.004, 0)], .006, 3), .0026, mat, 6), box(w-.004, .006, .014, (0, -.004, .004), "Fabric", .002, 1)]

# ------------------------------------------------------------------ chest, shoulders, knees, belt
def on_strap(G, s, i, lift=.0):      # P: centre line the webbing ended on
    P = s["P"]; m = len(P); i = i % m; t = P[(i+1) % m]-P[i-1] if s["closed"] else P[min(i+1, m-1)]-P[max(i-1, 0)]; n = G.grad(P[i:i+1])[0]; return P[i]+n*(s["th"]+lift), n, t
def nearest(s, p): return int(np.argmin(((s["P"]-A3(*p))**2).sum(1)))
def chest(skin, G, S):
    ps = []; seed(31)
    for k in ("_l", "_r"):
        sg = 1 if k == "_l" else -1; s = S["shoulder"+k]
        for z in (1.315, 1.105): c, n, t = on_strap(G, s, nearest(s, (sg*.108, -.18, z)), .001); ps += tf(strapbuckle(.046), frame(c, n, -t if t[2] < 0 else t))
        q = S["side"+k]; c, n, t = on_strap(G, q, nearest(q, (sg*.150, -.150, 1.19)), .001); ps += tf(strapbuckle(.030), frame(c, n, t if t[1] < 0 else -t))
    s = S["sternum"]; c, n, t = on_strap(G, s, nearest(s, (0, -.185, 1.372)), .001); ps += tf([poly(rect(.046, .034, ch=.006), .009, 'Y', (0, -.009, 0), "PlasticBlack", .002, 2, slice=9), box(.018, .004, .022, (0, -.0105, 0), "PaintAccent", .0015, 1), *[box(.012, .007, .036, (sx*.030, -.0045, 0), "PlasticBlack", .002, 1) for sx in (-1, 1)]], frame(c, n, (0, 0, 1)))
    # control box: gauge, selector, lamps, breathing-gas port; strapped between the two shoulder webs
    c = A3(0, -.182, 1.232); f = G.project(c[None], .001)[0]; c = A3(0, min(f[1], -.176)-.004, 1.232); M = frame(c, (0, -1, .10), (0, 0, 1))
    b = [poly(rect(.236, .024, (0, .030)), .004, 'Y', (0, -.004, 0), "Fabric", .001, 1), poly(rect(.236, .024, (0, -.030)), .004, 'Y', (0, -.004, 0), "Fabric", .001, 1), poly(rect(.158, .112, ch=.018), .030, 'Y', (0, -.034, 0), "PaintDark", .006, 3, slice=.06), poly(rect(.146, .100, ch=.014), .016, 'Y', (0, -.047, 0), "PaintWhite", .005, 2, slice=.05), poly(rect(.126, .080, ch=.009), .003, 'Y', (0, -.0485, 0), "PaintDark", .001, 1, slice=9)]
    b += gauge((.034, -.047, .012), .0225, 20, False)+[p for x, m in ((-.046, "Lens"), (-.030, "Lens"), (-.014, "Lens")) for p in dl.lamp((x, -.0485, .024), .0042, m)]+[cyl(.0085, .011, (x, -.0485, -.004), '-Y', "PlasticBlack", .0015, 14) for x in (-.044, -.018)]+[mark(.0016, .001, .007, (x, -.0600, -.002), "PaintWhite") for x in (-.044, -.018)]+[box(.044, .003, .009, (-.032, -.0495, -.024), "SteelRaw", .0008, 1), box(.036, .003, .006, (.034, -.0495, -.026), "PaintAccent", .0008, 1)]
    b += [bolt((sx*.066, -.047, sz*.043), '-Y', .0028) for sx in (-1, 1) for sz in (-1, 1)]+[cyl(.0135, .014, (-.078, -.020, -.014), '-X', "SteelRaw", .0015, 16), cyl(.0125, .012, (-.090, -.020, -.014), '-X', "SteelDark", .0015, 8)]+[cyl(.0065, .012, (.030, -.020, -.055), '-Z', "SteelRaw", .001, 8)]
    ps += tf(b, M); hard(skin, ps, "spine_04", "chest"); p0 = np.array((M @ Vector((-.100, -.020, -.014)))[:])
    # gas line from the box round the right side to the pack
    q = [p0, p0+A3(-.028, .006, -.004), A3(-.188, -.120, 1.185), A3(-.2185, -.030, 1.158), A3(-.208, .070, 1.146), A3(-.186, .150, 1.150), A3(-.158, .196, 1.166), A3(-.128, .206, 1.182)]; q = [q[0], q[1]]+[a if G(a[None])[0] > .015 else G.project(a[None], .015)[0] for a in q[2:5]]+q[5:]
    def w(P): k = ss(-.10, .12, P[:, 1]); W = np.zeros((len(P), len(skin.bones))); W[:, skin.i["spine_05"]] = k; W[:, skin.i["spine_04"]] = 1-k; return W
    hard(skin, [hose([Vector(a) for a in q], .0098, "Rubber", .0100, .15, n=7)], w, "gasline")
    c, n, t = A3(-.2115, .030, 1.150), None, None; c = np.array(min((a for a in curve([Vector(a) for a in q], 10)), key=lambda a: abs(a[1]-.02))[:]); hard(skin, aim([tube(.0135, .0090, .014, (0, 0, -.007), 'Z', "SteelDark", .0012, 14)], c, (.1, 1, 0)), "spine_04", "clip")
def pads(skin, G, S):
    seed(12); first = len(PIECES)
    # shoulder cap: small pressed shell over the deltoid
    n = unit(A3(.86, .04, .52)); c = SHO+A3(.030, -.004, .010); o = [(-.062, -.074), (-.044, -.092), (.044, -.092), (.062, -.074), (.066, .036), (.040, .066), (-.040, .066), (-.066, .036)]
    a, f, (e1, e2, n) = plate_on(G, c+n*.05, n, (-.52, 0, .86), o, .0075, "PaintWhite", .010, chamfer=.05); r, _, _ = plate_on(G, c+n*.05, n, (-.52, 0, .86), [(x*1.075, z*1.065) for x, z in o], .0050, "Rubber", .007, chamfer=.03)
    st = [(-.050, -.066), (.050, -.066), (.050, -.050), (-.050, -.050)]; b, _, _ = plate_on(G, c+n*.05, n, (-.52, 0, .86), st, .0095, "PaintAccent", .010, rings_=(0, .5, 1.0), chamfer=.02)
    bl = [aim([bolt((0, 0, 0), 'Z', .0040)], f(np.array(x), np.array(z), .0072), n) for x, z in ((-.050, .030), (.050, .030), (-.046, -.080), (.046, -.080))]; hard(skin, [a, r, b, bl], "upperarm_l", "shouldercap")
    # knee pad: rubber tray, hard shell, replaceable wear plate
    n = unit(A3(.03, -1, .02)); c = A3(.1235, -.115, .502); o = rect(.112, .142, ch=.027); t, _, _ = plate_on(G, c, n, (0, 0, 1), [(x*1.07, z*1.055) for x, z in o], .0110, "Rubber", .000, chamfer=.03); a, f, _ = plate_on(G, c, n, (0, 0, 1), o, .0200, "PaintWhite", .000, chamfer=.085); e1_, e2_, n_ = _; w = [plate_on(G, c, n, (0, 0, 1), rect(.070, .022, (0, k*.027), ch=.005), .0245, "Rubber", .000, rings_=(0, .5, 1.0), chamfer=.10)[0] for k in (-1, 0, 1)]
    bl = [aim([bolt((0, 0, 0), 'Z', .0042)], f(np.array(x), np.array(z), .0195), n) for x in (-.043, .043) for z in (-.036, .036)]; hard(skin, [t, a, w, bl], "calf_l", "kneepad")
    mirrored(skin, first)
def pocket(skin, G):
    """Bellows pocket on the outside of the left thigh; moves with the cloth."""
    seed(3); z = .690; ax, ay = leg_axis(z); a = math.radians(74); n = A3(math.sin(a), -math.cos(a), .0); c = A3(ax, ay, z)+n*.12
    b, f, _ = plate_on(G, c, n, (0, 0, 1), rr(.128, .150, .014, n=3), .0200, "SuitFabric", .004, rings_=(0, .3, .6, .85, 1.0), chamfer=.10); g, h, _ = plate_on(G, c, n, (0, 0, 1), rr(.138, .058, .010, (0, .058), n=3), .0245, "SuitFabric", .004, rings_=(0, .4, .8, 1.0), chamfer=.05)
    t = [plate_on(G, c, n, (0, 0, 1), rect(.018, .062, (x, .040)), .0275, "Fabric", .004, rings_=(0, 1.0), chamfer=.04)[0] for x in (-.036, .036)]; s_ = [aim([cyl(.0060, .0030, (0, 0, 0), 'Z', "SteelRaw", .001, 12)], h(np.array(x), np.array(.018), .0270), n) for x in (-.036, .036)]
    hard(skin, [b, g, t, s_], skin.on_cloth, "pocket")
def pouch(w, d, h, flap=.42, mat="Fabric", strap=True, bulge=.10):
    """Belt pouch facing -Y: soft box, lid, webbing tab with a snap. Back at y = 0, top at z = 0."""
    def body(k, z0, z1, off, n=7):
        L = []
        for i in range(n+1):
            t = i/n; z = z0+(z1-z0)*t; b = 1+bulge*math.sin(math.pi*min(1, max(0, (z+h)/h)))*k; tp = 1-.10*(max(0, .18-t)/.18 if off == 0 else 0); L.append([(x*tp, y, z) for x, y in rr((w+off)*b, (d+off)*b, min(.014, d*.35), (0, -d/2-off*.2), 4)])
        return L
    q = [dl.loft(body(1, -h, -.004, 0), mat, raw=False, bv=.003, smooth=40), dl.loft(body(1, -h*flap, .002, .005, 5), mat, raw=False, bv=.0025, smooth=40)]
    for p in q: p.slice = 9
    if strap: q += [box(.022, .0035, h*flap+.026, (0, -d*(1+bulge*.8)-.004, -h*flap*.5-.010), "Fabric", .001, 1), cyl(.0058, .003, (0, -d*(1+bulge*.8)-.0055, -h*flap-.006), '-Y', "SteelRaw", .001, 12)]
    q += [box(w*.26, .0075, .064, (sx*w*.27, -.0005, -.022), "Fabric", .002, 1) for sx in (-1, 1)]; return q
def belt(skin, G, S, done):
    s = S["belt"]; P = s["P"]; seed(19); P = web(skin, P, s["w"], s["th"]+.0010, "Fabric", True, G, lambda q: skin.one("pelvis", len(q)), on=done); PIECES[-1]["pid"][:] = dye(PATCH, .8); ps = []
    A_ = np.degrees(np.arctan2(P[:, 0], -(P[:, 1]+.012)))
    def at(a, lift=0., dz=0.): i = int(np.argmin(np.abs((A_-a+180) % 360-180))); n = unit(np.array([P[i][0]*.75, P[i][1]+.012, 0])); return frame(P[i]+n*(s["th"]+.003+lift)+A3(0, 0, dz), n, (0, 0, 1))
    ps += tf([poly(rect(.074, .062, ch=.010), .008, 'Y', (0, -.008, 0), "SteelRaw", .0025, 2, holes=[rect(.044, .030, ch=.004)], slice=9), poly(rect(.060, .044, ch=.006), .005, 'Y', (0, -.006, 0), "SteelDark", .0015, 1, slice=9), box(.010, .010, .036, (.014, -.009, 0), "SteelRaw", .0025, 1)], at(0))
    for a in (-38, 38): ps += tf([box(.016, .0060, .064, (0, -.003, 0), "Fabric", .002, 1)], at(a))
    ps += tf(pouch(.088, .046, .108), at(128, 0, .022))+tf(pouch(.074, .040, .092, .50), at(166, 0, .022))+tf(pouch(.074, .040, .092, .50), at(-160, 0, .022))
    # left front: D-ring, snap hook and coiled lanyard
    M = at(58, .001); ps += tf([box(.026, .007, .062, (0, -.0035, 0), "Fabric", .002, 1), *move(dring(.026), 0, -.006, -.026)], M); hk = [(0, -.010, -.046), (.014, -.010, -.052), (.0175, -.010, -.066), (.0135, -.010, -.098), (0, -.010, -.107), (-.0125, -.010, -.099), (-.0125, -.010, -.062), (0, -.010, -.046)]
    ps += tf(rot([sweep(curve([Vector(q) for q in hk], 4), .0040, "SteelRaw", 7), cyl(.0060, .018, (-.0125, -.010, -.090), 'Z', "SteelDark", .001, 10), ribbon([Vector((.004, -.010, -.103)), Vector((.005, -.012, -.125)), Vector((.004, -.013, -.150)), Vector((.006, -.012, -.176))], [(0, -1, 0)]*4, .020, .003, "PaintAccent")], x=-16, about=(0, -.008, -.046)), M)
    # right rear: open holster with a pipe wrench and a lamp-battery tube
    H_ = [poly([(-.036, .030), (.036, .030), (.036, -.060), (.030, -.170), (-.030, -.170), (-.036, -.060)], .006, 'Y', (0, -.006, 0), "PlasticBlack", .002, 1, slice=9), box(.074, .010, .020, (0, -.004, .016), "PlasticBlack", .003, 1)]
    H_ += [dl.loft([[(x, y, z) for x, y in rr(w, d, .012, (0, -d/2-.004), 4)] for z, w, d in ((-.182, .050, .030), (-.172, .058, .036), (-.110, .064, .040), (-.050, .070, .044), (-.046, .066, .040), (-.060, .062, .036))], "PlasticBlack", raw=False, bv=.0015, smooth=40)]; H_[-1].slice = 9
    H_ += [box(.076, .050, .018, (0, -.027, -.105), "Fabric", .004, 1), box(.026, .006, .024, (.012, -.052, -.105), "SteelRaw", .002, 1)]
    H_ += [poly([(-.013, -.12), (.013, -.12), (.011, .035), (.016, .060), (-.016, .060), (-.011, .035)], .014, 'Y', (0, -.030, 0), "PaintAccent", .004, 2, slice=.05), poly([(-.018, .050), (.014, .050), (.014, .058), (.040, .058), (.040, .070), (-.018, .070)], .017, 'Y', (0, -.0315, 0), "SteelDark", .003, 2, slice=9), poly([(-.014, .066), (-.004, .066), (-.004, .092), (.012, .098), (.034, .092), (.040, .080), (.047, .084), (.042, .102), (.014, .112), (-.014, .102)], .013, 'Y', (0, -.0295, 0), "SteelRaw", .0025, 1, slice=9), cyl(.010, .014, (-.003, -.030, .044), 'Z', "SteelRaw", .001, 12)]
    ps += tf(H_, at(-116, 0, -.012) @ Matrix.Rotation(math.radians(-6), 4, 'Y')); hard(skin, ps, "pelvis", "belt")

# ================================================================== final assembly
def tidy():
    """Drop stitches and cord that lie under pads, straps and buckles; they would only prick through."""
    H_ = [q for q in PIECES if not q["name"].replace("_r", "") in ("cloth", "stitches", "piping", "boot", "glove", "boot_st", "glove_st")]; o = 0; V, F = [], []
    for q in H_: V.append(q["V"]); F.append(q["F"]+o); o += len(q["V"])
    S = Surf(np.concatenate(V), np.concatenate(F)); n = 0
    for q in PIECES:
        k = q["name"].replace("_r", "")
        if k not in ("stitches", "piping", "boot_st", "glove_st"): continue
        c = q["V"].reshape(-1, 6, 3).mean(1) if k != "piping" else q["V"][q["F"]].mean(1); d = np.linalg.norm(S.near(c)[2]-c, axis=1) > (.0042 if k != "piping" else .0030); f = d if k == "piping" else d[q["F"][:, 0]//6]; n += int((~f).sum())
        for a in ("F", "m", "N", "UV"): q[a] = q[a][f]
        q["F"], q["V"], q["wear"], q["pid"], q["W"] = compact(q["F"], q["V"], q["wear"], q["pid"], q["W"])
    print("  hidden stitch faces dropped", n)
def soiled(P):
    """Where the suit gets dirty and where brine dries: legs, seat, small of the back, cuffs, collar. 0 clean .. 1"""
    x, y, z = np.abs(P[:, 0]), P[:, 1], P[:, 2]; n = np.array([noise.noise(Vector(p*8)+Vector((5.1, .7, 2.9)))+.5*noise.noise(Vector(p*23)) for p in P]); d = np.linalg.norm(np.stack([x, y, z], 1)-(ELB+D2*L2*.8), axis=1)
    s = .16+.70*ss(.66, .24, z)+.30*ss(1.0, .90, z)*ss(.0, .06, y)+.34*ss(1.16, 1.04, z)*ss(.92, 1.0, z)*ss(.0, .08, y)+.48*np.exp(-(d/.13)**2)+.26*ss(1.40, 1.50, z)*ss(.20, .14, x); return np.clip(s*(1+.75*n)+.30*n, 0, 1)
def assemble(name="SKM_Suit"):
    """All pieces -> one mesh with custom normals, UV0, colours and vertex groups."""
    off = 0; V, F, M, N, U, w, p = [], [], [], [], [], [], []
    for q in PIECES:
        V.append(q["V"]); F.append(q["F"]+off); M.append(q["m"]); N.append(q["N"].reshape(-1, 3)); U.append((q["UV"] if q["UV"] is not None else np.zeros((len(q["F"]), 3, 2))).reshape(-1, 2)); w.append(q["wear"]); p.append(q["pid"]); off += len(q["V"])
    V, F, M, N, U, w, p = (np.concatenate(a) for a in (V, F, M, N, U, w, p)); M = np.where(M == SLOTS.index("Fabric"), SLOTS.index("SuitFabric"), M); me = bpy.data.meshes.new(name); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.astype(np.float32).ravel()); me.loops.add(len(F)*3); me.loops.foreach_set("vertex_index", F.astype(np.int32).ravel())
    me.polygons.add(len(F)); me.polygons.foreach_set("loop_start", np.arange(0, len(F)*3, 3, dtype=np.int32)); used = [i for i in range(len(SLOTS)) if (M == i).any()]; mp = np.zeros(len(SLOTS), np.int32); mp[used] = np.arange(len(used))
    for i in used: me.materials.append(material(SLOTS[i]))
    me.polygons.foreach_set("material_index", mp[M]); me.polygons.foreach_set("use_smooth", np.ones(len(F), bool)); uv = me.uv_layers.new(name="UVMap"); uv.uv.foreach_set("vector", U.astype(np.float32).ravel()); me.update(calc_edges=True)
    if me.validate(verbose=False): print("  WARNING mesh.validate changed the mesh")
    me.normals_split_custom_set(unit(N).astype(np.float32).tolist()); ob = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(ob); return ob, w, p
def colour(ob, w, p, ao=True):
    bpy.context.view_layer.update(); me = ob.data; g = hs._bake_ao(ob, .14) if ao else np.ones(len(me.vertices), np.float32); a = np.ones((len(w), 4), np.float32); a[:, 0], a[:, 1], a[:, 2] = w, g, p; soil = soiled(np.concatenate([q["V"] for q in PIECES]))
    o = 0
    for q in PIECES:
        n = len(q["V"])
        if q["name"] == "cloth": e, _ = edges_of(q["F"]); a[o:o+n, 1] = lap(a[o:o+n, 1:2].astype(float), e, 3, .5)[:, 0]
        elif q["name"].startswith(("stitches", "boot_st", "glove_st")): a[o:o+n, 1] = np.maximum(a[o:o+n, 1], .75)
        c = np.zeros(n, bool); c[np.unique(q["F"][np.isin(q["m"], [SLOTS.index(k) for k in CLOTH_SLOTS])])] = 1; t = q["soil"] if "soil" in q else soil[o:o+n]*.55; a[o:o+n, 1] *= np.where(c, 1, 1-.42*t); a[o:o+n, 3] = np.where(c, 1-soil[o:o+n], 1); o += n
    c = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT'); c.data.foreach_set("color", a.ravel()); me.color_attributes.active_color = c; me.color_attributes.render_color_index = me.color_attributes.find("Col")
def bind(ob, arm, skin):
    W = Skin.norm(np.concatenate([q["W"] for q in PIECES])); ob.parent = arm; ob.matrix_parent_inverse = Matrix.Identity(4); me = ob.data; me.transform(Matrix.Scale(100, 4)); ob.matrix_basis = Matrix.Identity(4)
    for k in np.nonzero(W.any(0))[0]:
        g = ob.vertex_groups.new(name=skin.bones[k]); i = np.nonzero(W[:, k])[0]; v = np.round(W[i, k], 4)
        for x in np.unique(v): g.add(i[v == x].tolist(), float(x), 'REPLACE')
    m = ob.modifiers.new("Armature", 'ARMATURE'); m.object = arm; return W

def light_rig(cam, tgt, k=1.):
    """Key from the upper left of the camera, cool fill, strong rim from behind."""
    f = (Vector(tgt)-Vector(cam)); f.z = 0; f.normalize(); r = f.cross(Vector((0, 0, 1))); t = Vector(tgt)
    return [(t-f*1.7-r*1.5+Vector((0, 0, 1.5)), 95*k, (1, .94, .86), .55), (t-f*1.4+r*2.0+Vector((0, 0, .3)), 22*k, (.62, .80, 1), 1.2), (t+f*1.9+r*1.0+Vector((0, 0, 1.3)), 110*k, (.90, .95, 1), .5), (t+f*1.6-r*1.7+Vector((0, 0, .5)), 45*k, (1, .72, .45), .4)]
VIEWS = {"suit_back": ((-.95, 2.75, 1.45), (0, .02, .955), 41, (1000, 1300)), "suit_side": ((-3.0, .25, 1.25), (0, .03, .955), 40, (1000, 1300)), "suit_front34": ((1.55, -2.45, 1.35), (0, -.02, .955), 41, (1000, 1300)), "suit_back_close": ((-.72, 1.12, 1.62), (-.02, .10, 1.42), 42, (1200, 1100)),
         "z_front": ((-.35, -1.25, 1.45), (0, -.05, 1.30), 42, (1200, 1100)), "z_legs": ((.75, -1.35, .55), (.02, 0, .40), 40, (1000, 1100)), "z_legsb": ((.85, 1.35, .60), (.02, 0, .46), 40, (1000, 1100)), "z_hand": ((1.05, -.55, 1.30), (.44, -.12, 1.06), 36, (1100, 1000)), "z_pack": ((.55, .95, 1.35), (.02, .20, 1.28), 42, (1100, 1100)),
         "z_belt": ((-.55, .95, 1.05), (-.05, .08, .93), 40, (1100, 1000)), "z_tps": ((-.55, 1.75, 1.72), (.25, -.6, 1.38), 60, (1600, 900)), "z_armf": ((.45, -.95, 1.52), (.15, -.06, 1.36), 28, (1100, 1100)), "z_armb": ((.65, .95, 1.50), (.20, .06, 1.36), 28, (1100, 1100)), "z_cuff": ((-.30, -.85, 1.22), (-.42, -.10, 1.10), 26, (1100, 1000)), "z_cuff2": ((.85, .75, .95), (.43, -.10, 1.10), 24, (1100, 1000)), "z_armf2": ((1.05, -.75, 1.05), (.36, -.06, 1.18), 26, (1100, 1000)), "z_boot": ((.75, .70, .42), (.14, .03, .16), 30, (1100, 1000)), "z_boot2": ((.55, -.85, .45), (.14, -.05, .14), 30, (1100, 1000)),
         "z_trim": ((.62, .62, 1.42), (.30, .06, 1.30), 20, (1100, 900)), "z_arml": ((-1.05, .45, 1.35), (-.36, .0, 1.22), 28, (1100, 1000)), "z_neck": ((.35, .75, 1.72), (.02, .05, 1.54), 34, (1100, 900))}
def preview_materials():
    """After the export: show the project textures (cloth weave, sign atlas) through UV0, as the engine will."""
    tex = os.path.join(ROOT, "Art", "tex", "out")
    for k, f, t in (("SuitFabric", "T_SuitFold_N.png", 1/.6), ("Sign", "T_Signs_C.png", 1.)):
        m = bpy.data.materials.get(k); fn = os.path.join(tex, f)
        if m is None or not os.path.exists(fn): continue
        nt = m.node_tree; b = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED'); im = nt.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(fn, check_existing=True); uv = nt.nodes.new("ShaderNodeUVMap"); uv.uv_map = "UVMap"
        if "checker" in ARGS and k != "Sign": c = nt.nodes.new("ShaderNodeTexChecker"); c.inputs["Scale"].default_value = 25; nt.links.new(uv.outputs[0], c.inputs[0]); nt.links.new(c.outputs[0], b.inputs["Base Color"]); continue
        if k == "Sign": nt.links.new(uv.outputs[0], im.inputs[0]); nt.links.new(im.outputs[0], b.inputs["Base Color"]); continue
        im.image.colorspace_settings.name = "Non-Color"; at = nt.nodes.new("ShaderNodeVertexColor"); at.layer_name = "Col"; sp = nt.nodes.new("ShaderNodeSeparateColor"); cr_ = nt.nodes.new("ShaderNodeValToRGB"); cr_.color_ramp.interpolation = 'CONSTANT'
        for i, c in enumerate(((.190, .160, .113), (.066, .070, .069), (.112, .106, .082), (.36, .365, .35))): e = cr_.color_ramp.elements[i] if i < 2 else cr_.color_ramp.elements.new(i/4); e.position = i/4; e.color = (*c, 1)
        nt.links.new(at.outputs[0], sp.inputs[0]); nt.links.new(sp.outputs[2], cr_.inputs[0]); nt.links.new(cr_.outputs[0], b.inputs["Base Color"])
        mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (t, t, t); nt.links.new(uv.outputs[0], mp.inputs[0]); nt.links.new(mp.outputs[0], im.inputs[0]); nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = .6; nt.links.new(im.outputs[0], nm.inputs["Color"]); nt.links.new(nm.outputs[0], b.inputs["Normal"])
def views(objs, only=None):
    for k, (c, t, fov, res) in VIEWS.items():
        if (only and k not in only) or (not only and k.startswith("z_")): continue
        shot(k if not k.startswith("z_") else "_wip_"+k, c, t, objs, fov, res, 64, lights=light_rig(c, t), floor=True, ambient=.16)

def write(ob, arm, W):
    me = ob.data; os.makedirs(OUTS, exist_ok=True); co = np.empty(len(me.vertices)*3, np.float32); me.vertices.foreach_get("co", co); co = co.reshape(-1, 3)
    for o in bpy.context.view_layer.objects: o.select_set(o in (ob, arm))
    bpy.context.view_layer.objects.active = arm
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUTS, "SKM_Suit.fbx"), use_selection=True, object_types={'ARMATURE', 'MESH'}, mesh_smooth_type='FACE', use_mesh_modifiers=False, colors_type='LINEAR', use_tspace=False, bake_anim=False, add_leaf_bones=False,
                             primary_bone_axis='Y', secondary_bone_axis='X', use_armature_deform_only=False, axis_forward='Y', axis_up='Z', apply_scale_options='FBX_SCALE_NONE')
    n = (W > 0).sum(1); cnt = {}; me.uv_layers[0].uv.foreach_get("vector", uv_ := np.empty(len(me.loops)*2, np.float32)); me.color_attributes["Col"].data.foreach_get("color", cl := np.empty(len(me.vertices)*4, np.float32)); me.corner_normals.foreach_get("vector", nr := np.empty(len(me.loops)*3, np.float32)); dg = {k: hashlib.sha1((np.round(a.astype(float)*q).astype(np.int64)).tobytes()).hexdigest()[:12] for k, a, q in (("position_10um", co, 1e3), ("uv", uv_, 1e4), ("normal", nr, 1e2), ("weight", W, 1e3), ("colour", cl, 1e2))}
    for a in ARGS:
        if a.startswith("dump="): np.savez(os.path.join(ROOT, a[5:]), co=co, uv=uv_, nr=nr, W=W, cl=cl)
    for q in PIECES: k = q["name"].replace("_r", ""); cnt[k] = cnt.get(k, 0)+len(q["F"])
    info = dict(name="SKM_Suit", verts=len(me.vertices), tris=len(me.polygons), bounds_cm=dict(min=co.min(0).round(2).tolist(), max=co.max(0).round(2).tolist(), size=(co.max(0)-co.min(0)).round(2).tolist()), slots=[m.name for m in me.materials], max_influences=int(n.max()), weight_sum=[round(float(W.sum(1).min()), 5), round(float(W.sum(1).max()), 5)],
                bones=len(arm.data.bones)+1, weighted_bones=sorted(g.name for g in ob.vertex_groups), tris_by_part=dict(sorted(cnt.items(), key=lambda a: -a[1])), uv0="metres", colour="Col: R wear, G ambient occlusion, B id", content=dg, check=None)
    json.dump(info, open(os.path.join(OUTS, "SKM_Suit.json"), "w"), indent=1); print("tris", info["tris"], "verts", info["verts"], "size", info["bounds_cm"]["size"], "influences", info["max_influences"], info["slots"]); print(info["tris_by_part"]); print("content", info["content"])
def check():
    """Fresh import of the exported file against manny_bones.json and against Manny itself."""
    def load(fn, pick):
        reset(1); bpy.ops.import_scene.fbx(filepath=fn); a = next(o for o in bpy.data.objects if o.type == 'ARMATURE'); m = next(o for o in bpy.data.objects if o.type == 'MESH' and pick in o.name); bpy.context.view_layer.update()
        B = {b.name: (np.array((a.matrix_world @ b.head_local)[:])*100, np.array((a.matrix_world.to_3x3().normalized() @ b.matrix_local.to_3x3())), b.parent.name if b.parent else None) for b in a.data.bones}
        c = np.empty(len(m.data.vertices)*3, np.float32); m.data.vertices.foreach_get("co", c); M = np.array(m.matrix_world); c = (c.reshape(-1, 3)@M[:3, :3].T+M[:3, 3])*100
        g = np.array([len([1 for q in v.groups if q.weight > 0]) for v in m.data.vertices]); sm = np.array([sum(q.weight for q in v.groups) for v in m.data.vertices]); m.data.calc_loop_triangles()
        return a.name, B, c, dict(tris=len(m.data.loop_triangles), verts=len(c), slots=[k.name for k in m.data.materials], max_influences=int(g.max()), unweighted=int((g == 0).sum()), sums=[float(sm.min()), float(sm.max())], uv=[u.name for u in m.data.uv_layers], colours=[u.name for u in m.data.color_attributes], objects=len(bpy.data.objects), actions=len(bpy.data.actions))
    ra, A_, ca, ia = load(os.path.join(OUTS, "SKM_Suit.fbx"), "SKM_Suit"); rb, B_, cb, ib = load(MANNY, "LOD0"); ref = json.load(open(os.path.join(ROOT, "Art", "lib", "manny_bones.json")))
    if len(ref) == 1: ref = next(iter(ref.values()))
    e = {k: float(np.linalg.norm(A_[k][0]-np.array((v[0], -v[1], v[2])))) for k, v in ref.items() if k in A_}; r = dict(root=ra, root_same=ra == rb, bones=len(A_), bones_manny=len(B_), names_and_parents_equal={k: v[2] for k, v in A_.items()} == {k: v[2] for k, v in B_.items()}, compared=len(e), missing=[k for k in ref if k not in A_], max_head_error_cm=round(max(e.values()), 4),
             max_head_error_vs_manny_cm=round(max(float(np.linalg.norm(A_[k][0]-B_[k][0])) for k in B_ if k in A_), 5), max_axis_error_vs_manny=round(max(float(np.abs(A_[k][1]-B_[k][1]).max()) for k in B_ if k in A_), 6), bounds_cm=dict(min=ca.min(0).round(2).tolist(), max=ca.max(0).round(2).tolist()), height_cm=round(float(np.ptp(ca[:, 2])), 2), manny_height_cm=round(float(np.ptp(cb[:, 2])), 2), mesh=ia)
    from io_scene_fbx import parse_fbx
    def raw(fn):
        e, _ = parse_fbx.parse(fn); g = {}; rt = {}
        P = lambda c: {q.props[0].decode(): [round(float(x), 3) for x in q.props[4:]] for p in c.elems if p.id == b"Properties70" for q in p.elems if q.props[4:] and not isinstance(q.props[4], bytes)}
        for c in e.elems:
            if c.id == b"GlobalSettings": g = {k: v for k, v in P(c).items() if k.endswith(("Axis", "AxisSign", "UnitScaleFactor")) and not k.startswith("Original")}
            if c.id == b"Objects": rt = next({k: v for k, v in P(o).items() if k.startswith("Lcl")} for o in c.elems if o.id == b"Model" and o.props[1].split(b"\0")[0] == b"root")
        return g, {"Lcl Translation": rt.get("Lcl Translation", [0.]*3), "Lcl Rotation": rt.get("Lcl Rotation", [0.]*3), "Lcl Scaling": rt.get("Lcl Scaling", [1.]*3)}
    ga, ta = raw(os.path.join(OUTS, "SKM_Suit.fbx")); gb, tb = raw(MANNY); r["file_axes_and_units_equal_manny"] = ga == gb; r["file_axes"] = ga; r["root_transform_equal_manny"] = all(np.allclose(ta[k], tb[k], atol=.01) for k in tb); r["root_transform"] = ta
    r["ok"] = bool(r["file_axes_and_units_equal_manny"] and r["root_transform_equal_manny"] and r["max_head_error_cm"] <= .2 and r["names_and_parents_equal"] and not r["missing"] and 178 <= r["height_cm"] <= 192 and ia["max_influences"] <= 4 and ia["unweighted"] == 0); fn = os.path.join(OUTS, "SKM_Suit.json"); d = json.load(open(fn)); d["check"] = r; json.dump(d, open(fn, "w"), indent=1); print(json.dumps(r, indent=1))
def pose(arm, crouch=False):
    """Mid-stride test pose, or a deep crouch."""
    def turn(b, axis, deg):
        p = arm.pose.bones[b]; h = p.matrix.translation.copy(); p.matrix = Matrix.Translation(h) @ Matrix.Rotation(math.radians(deg), 4, axis) @ Matrix.Translation(-h) @ p.matrix; bpy.context.view_layer.update()
    if crouch:
        for b, a in (("thigh_l", -85), ("calf_l", 105), ("foot_l", -20), ("thigh_r", -45), ("calf_r", 115), ("foot_r", -25), ("ball_r", -35), ("spine_02", 12), ("spine_04", 12), ("neck_01", -8), ("head", -8)): turn(b, 'X', a if not b.startswith("spine") else a)
        for s_, k in (("l", 1), ("r", -1)): turn("upperarm_"+s_, 'Y', 24*k); turn("lowerarm_"+s_, 'X', -45)
        return
    turn("spine_02", 'Z', 5); turn("spine_04", 'Z', -10); turn("thigh_l", 'X', -35); turn("calf_l", 'X', 40); turn("foot_l", 'X', -4); turn("thigh_r", 'X', 18); turn("calf_r", 'X', 12); turn("ball_r", 'X', -22)
    turn("upperarm_l", 'Y', 26); turn("upperarm_r", 'Y', -26); turn("upperarm_l", 'X', 28); turn("upperarm_r", 'X', -30); turn("lowerarm_r", 'X', -18); turn("head", 'Z', 40)

if __name__ == "__main__":
    if "check" in ARGS: check(); sys.exit(0)
    reset(41); arm, BV, BF, BN, BW = load_manny(); T("manny")
    V0, V, RS, Q, S, GB, body = cloth(BV, BF); skin = Skin(arm, BV, BF, BN, BW); skin.garment(V, Q); T("weights")
    sh = suit_cloth(V0, V, RS, Q, S, GB, skin); done = Surf(sh.V, sh.F)
    for k, q in S.items():
        if k != "belt": q["P"] = web(skin, q["P"], q["w"], q["th"]+.0004, "Rubber" if k.startswith(("knee", "thigh")) else "Fabric", q["closed"], GB, skin.on_cloth, on=done, tail=12 if k.startswith("side") else 0)
    boots(skin); T("boots"); gloves(skin, arm); T("gloves"); head_gear(skin); pack(skin); chest(skin, GB, S); pads(skin, GB, S); belt(skin, GB, S, done); pocket(skin, GB); T("rigid")
    tidy(); ob, w, p = assemble(); T("assembled"); colour(ob, w, p, "noao" not in ARGS); T("ao")
    W = bind(ob, arm, skin); write(ob, arm, W); T("exported")
    sel = next((a[5:].split(",") for a in ARGS if a.startswith("only=")), None)
    if "noshot" not in ARGS:
        preview_materials(); views([ob], sel)
        if not sel or {"suit_pose", "z_pose2", "z_crouch"} & set(sel):
            pose(arm); L_ = (.55, 2.75, 1.50), (0, .0, .93)
            if not sel or "suit_pose" in sel: shot("suit_pose", (2.45, 1.75, 1.35), (0, 0, .93), [ob], 41, (1000, 1300), 64, lights=light_rig((2.45, 1.75, 1.35), (0, 0, .93)), ambient=.16)
            if sel and "z_crouch" in sel:
                for b in arm.pose.bones: b.matrix_basis = Matrix.Identity(4)
                bpy.context.view_layer.update(); pose(arm, True); shot("_wip_z_crouch", (2.3, -1.4, 1.10), (0, 0, .75), [ob], 41, (1100, 1100), 64, lights=light_rig((2.3, -1.4, 1.1), (0, 0, .75)), ambient=.16)
            if sel and "z_pose2" in sel: shot("_wip_z_pose2", (-2.2, -1.9, 1.30), (0, 0, .93), [ob], 41, (1000, 1300), 64, lights=light_rig((-2.2, -1.9, 1.3), (0, 0, .93)), ambient=.16)
    T("done")
