"""Mineral growth: salt and scale that settled out of leaking hot brine. Every piece is a real solid: a signed distance volume built from flowstone ledges, drip runs,
nodules and veins, meshed with surface nets. The outer rims always end behind the host surface (wall, floor, ceiling, pipe), so nothing floats and no cut line shows.
Vertex colours: R convexity, G ambient occlusion, B height above the host surface (0 at the rim, 1 from 6 cm), A 1 crust / 0 crystal."""
import sys, os; sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "lib"))
import hs; from hs import *
ss = lambda a, b, x: (lambda t: t*t*(3-2*t))(np.clip((x-a)/(b-a), 0, 1))
unit = lambda a: a/np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)

# ------------------------------------------------------------------ noise
def vnoise(u, v, s, rg):
    """Smooth value noise 0..1, feature size s metres, on a randomly turned lattice."""
    g = rg.random((64, 64)).astype(np.float32); a = rg.uniform(0, 6.283); q = rg.uniform(0, 64, 2); x, y = (u*math.cos(a)-v*math.sin(a))/s+q[0], (u*math.sin(a)+v*math.cos(a))/s+q[1]
    i, j = np.floor(x).astype(int), np.floor(y).astype(int); a, b = x-i, y-j; a, b = a*a*a*(a*(a*6-15)+10), b*b*b*(b*(b*6-15)+10); G = lambda p, q: g[p % 64, q % 64]
    return (G(i, j)*(1-a)+G(i+1, j)*a)*(1-b)+(G(i, j+1)*(1-a)+G(i+1, j+1)*a)*b
def fbm(u, v, s, rg, o=3): return sum(vnoise(u, v, s/2**k, rg)*.5**k for k in range(o))/sum(.5**k for k in range(o))
def line(u, s, rg, o=2): return fbm(u, u*0+rg.uniform(0, 50), s, rg, o)*2-1             # -1..1 along one axis
def noise3(P, s, rg):
    g = rg.random((32, 32, 32)).astype(np.float32); x = P/s+rg.uniform(0, 32, 3); i = np.floor(x).astype(int); f = x-i; f = f*f*(3-2*f); r = 0
    for a in (0, 1):
        for b in (0, 1):
            for c in (0, 1): r = r+g[(i[:, 0]+a) % 32, (i[:, 1]+b) % 32, (i[:, 2]+c) % 32]*(f[:, 0] if a else 1-f[:, 0])*(f[:, 1] if b else 1-f[:, 1])*(f[:, 2] if c else 1-f[:, 2])
    return r
class Flutes:
    """Rounded drapery ribs of uneven width side by side along u: profile 0..1 with a sharp crease between two ribs."""
    def __init__(s, lo, hi, w, rg): e = [lo-w]; [e.append(e[-1]+w*min(max(math.exp(rg.normal(-.18, .55)), .36), 2.6)) for _ in range(int((hi-lo+3*w)/w*1.6))]; s.e = np.array(e); s.g = rg.uniform(.22, 1, len(e))
    def __call__(s, u): i = np.clip(np.searchsorted(s.e, u)-1, 0, len(s.e)-2); t = (u-s.e[i])/(s.e[i+1]-s.e[i])*2-1; return np.sqrt(np.clip(1-t*t*.96, 0, 1))*s.g[i]
    def ribs(s): return [((a+b)/2, (b-a)/2) for a, b in zip(s.e, s.e[1:])]
def cells(u, v, r, dens, rg):
    """Rounded lobes (2D union of domes), 0..1."""
    lo, hi = (u.min(), v.min()), (u.max(), v.max()); n = int((hi[0]-lo[0])*(hi[1]-lo[1])/(r*r)*dens); H = np.zeros(u.shape, np.float32); d = abs(u[1, 0]-u[0, 0])
    for a, b, q in zip(rg.uniform(lo[0], hi[0], n), rg.uniform(lo[1], hi[1], n), r*rg.uniform(.6, 1.2, n)):
        s = tuple(slice(max(int((p-q-l)/d), 0), max(int((p+q-l)/d)+2, 0)) for p, l in ((a, lo[0]), (b, lo[1]))); H[s] = np.maximum(H[s], np.sqrt(np.maximum(1-((u[s]-a)**2+(v[s]-b)**2)/(q*q), 0))*q/r)
    return H

# ------------------------------------------------------------------ volume
class Vol:
    """Distance volume over a box, negative inside, cell size c metres."""
    def __init__(s, lo, hi, c, host):
        s.c, s.lo, s.host = c, np.array(lo, float), host; s.n = [int(math.ceil((b-a)/c))+1 for a, b in zip(lo, hi)]; s.ax = [(a+c*np.arange(n)).astype(np.float32) for a, n in zip(lo, s.n)]; s.D = np.full(s.n, .5, np.float32)
    def grid(s, i=0, j=1): return np.meshgrid(s.ax[i], s.ax[j], indexing='ij')
    def cut(s, a, b):
        i, j = np.floor((a-s.lo)/s.c).astype(int), np.ceil((b-s.lo)/s.c).astype(int)+1; i = np.maximum(i, 0); j = np.minimum(j, s.n)
        return tuple(slice(p, q) for p, q in zip(i, j)) if (j-i > 0).all() else None
    def put(s, d, k=0, sl=slice(None)):
        """Union; k = width of the fillet between old and new."""
        o = s.D[sl]
        if k <= 0: np.minimum(o, d, out=o); return
        h = np.maximum(k-np.abs(o-d), 0); np.minimum(o, d, out=o); o -= h*h*(.25/k)
    def at(s, sl): x, y, z = (a[q] for a, q in zip(s.ax, sl)); return x[:, None, None], y[None, :, None], z[None, None, :]
    def ball(s, p, r, k=.003, sq=None):
        q = r*np.array((1, 1, 1) if sq is None else sq); sl = s.cut(p-q-k-s.c, p+q+k+s.c)
        if sl is None: return
        X, Y, Z = s.at(sl)
        if sq is not None: a = np.sqrt(((X-p[0])/q[0])**2+((Y-p[1])/q[1])**2+((Z-p[2])/q[2])**2); d = (a-1)*q.min()
        else: d = np.sqrt((X-p[0])**2+(Y-p[1])**2+(Z-p[2])**2)-r
        s.put(d.astype(np.float32), k, sl)
    def tube(s, P, R, k=.008):
        """Round tube through the points P with a radius per point; k rounds only the joint with what is already there."""
        m = max(R)+k+s.c; sl = s.cut(np.min(P, 0)-m, np.max(P, 0)+m)
        if sl is None: return
        o = [q.start for q in sl]; D = np.full([q.stop-q.start for q in sl], 9.0, np.float32)
        for a, b, ra, rb in zip(P, P[1:], R, R[1:]):
            m = max(ra, rb)+k+s.c; q = s.cut(np.minimum(a, b)-m, np.maximum(a, b)+m)
            if q is None: continue
            X, Y, Z = s.at(q); e = b-a; X, Y, Z = X-a[0], Y-a[1], Z-a[2]; t = np.clip((X*e[0]+Y*e[1]+Z*e[2])/max(e@e, 1e-9), 0, 1); v = D[tuple(slice(w.start-n, w.stop-n) for w, n in zip(q, o))]; np.minimum(v, (np.sqrt((X-t*e[0])**2+(Y-t*e[1])**2+(Z-t*e[2])**2)-(ra+(rb-ra)*t)).astype(np.float32), out=v)
        s.put(D, k, sl)
    def skin(s):
        """Points just inside the surface and their outward normals."""
        m = s.D < 0; e = np.zeros_like(m)
        for a in range(3): p = [slice(None)]*3; q = [slice(None)]*3; p[a], q[a] = slice(1, None), slice(None, -1); x = m[tuple(p)] != m[tuple(q)]; e[tuple(p)] |= x; e[tuple(q)] |= x
        e &= m; e[[0, -1]] = 0; e[:, [0, -1]] = 0; e[:, :, [0, -1]] = 0; I = np.stack(np.nonzero(e), 1); D = s.D; i, j, k = I.T
        N = unit(np.stack([D[i+1, j, k]-D[i-1, j, k], D[i, j+1, k]-D[i, j-1, k], D[i, j, k+1]-D[i, j, k-1]], 1)); return s.lo+I*s.c-N*D[i, j, k][:, None], N
    def crust(s, rg, r, gap, cover, sink=.42, k=.0025):
        """Botryoidal crust: balls of radius about r on the surface as it is now, so that layers pile up like cauliflower. cover(P, N) 0..1 drives density and size. Thin drips are left out, they would turn into strings of beads."""
        P, N = s.skin(); q = np.clip(((P-N*r*1.5-s.lo)/s.c).round().astype(int), 0, np.array(s.n)-1); m = (s.host(P) > -.004) & (s.D[tuple(q.T)] < -r*.5); P, N = P[m], N[m]; o = rg.permutation(len(P)); P, N = P[o], N[o]; q = np.floor(P/(gap*r)).astype(np.int64); _, i = np.unique(q[:, 0]*73856093 ^ q[:, 1]*19349663 ^ q[:, 2]*83492791, return_index=True); P, N = P[i], N[i]
        c = np.clip(cover(P, N), 0, 1); i = rg.random(len(P)) < c; P, N, c = P[i], N[i], c[i]; R_ = r*rg.uniform(.55, 1.15, len(P))*(.55+.45*c); P = P-N*(R_*rg.uniform(sink-.12, sink+.12, len(P)))[:, None]
        for p, q, z in zip(P, R_, rg.uniform(.78, 1.12, (len(P), 3))): s.ball(p, q, k*rg.uniform(.6, 3), z)
        return len(P)
    def sample(s, F, P):
        x = np.clip((P-s.lo)/s.c, 0, np.array(s.n)-1.001); i = x.astype(int); f = (x-i).astype(np.float32); r = 0
        for a in (0, 1):
            for b in (0, 1):
                for c in (0, 1): r = r+F[i[:, 0]+a, i[:, 1]+b, i[:, 2]+c]*(f[:, 0] if a else 1-f[:, 0])*(f[:, 1] if b else 1-f[:, 1])*(f[:, 2] if c else 1-f[:, 2])
        return r
def boxblur(F, n):
    for ax in (0, 1, 2):
        for _ in range(2): w = [(0, 0)]*3; w[ax] = (n+1, n); c = np.cumsum(np.pad(F, w, mode='edge'), axis=ax, dtype=np.float32); a = [slice(None)]*3; b = [slice(None)]*3; a[ax], b[ax] = slice(2*n+1, None), slice(None, -2*n-1); F = (c[tuple(a)]-c[tuple(b)])/(2*n+1)
    return F

# ------------------------------------------------------------------ mesh
def nets(D, lo, c):
    """Surface nets: one vertex per mixed cell, one quad per crossed grid edge."""
    s = D < 0; q = s.astype(np.uint8); q = q[1:]+q[:-1]; q = q[:, 1:]+q[:, :-1]; q = q[:, :, 1:]+q[:, :, :-1]; act = (q > 0) & (q < 8); i, j, k = np.nonzero(act); n = len(i); idx = np.full(act.shape, -1, np.int32); idx[i, j, k] = np.arange(n); I = np.stack([i, j, k], 1); P = np.zeros((n, 3), np.float32); W = np.zeros(n, np.float32)
    for a in range(3):
        b, e = [x for x in range(3) if x != a]
        for p in (0, 1):
            for r in (0, 1):
                A = I.copy(); A[:, b] += p; A[:, e] += r; B = A.copy(); B[:, a] += 1; d0, d1 = D[tuple(A.T)], D[tuple(B.T)]; m = (d0 < 0) != (d1 < 0); t = np.where(m, d0/np.where(m, d0-d1, 1), 0); O_ = np.zeros((n, 3), np.float32); O_[:, a] = t; O_[:, b] = p; O_[:, e] = r; P += O_*m[:, None]; W += m
    V = lo+(I+P/W[:, None])*c; F = []
    for a in range(3):
        b, e = (a+1) % 3, (a+2) % 3; x = [slice(None)]*3; y = [slice(None)]*3; x[a], y[a] = slice(None, -1), slice(1, None); s0, s1 = s[tuple(x)], s[tuple(y)]; m = s0 != s1; w = [slice(None)]*3; w[b] = w[e] = slice(1, -1); G = np.stack(np.nonzero(m[tuple(w)]), 1); G[:, b] += 1; G[:, e] += 1; ins = s0[tuple(G.T)]
        def cell(db, de): g = G.copy(); g[:, b] -= db; g[:, e] -= de; return idx[tuple(g.T)]
        f = np.stack([cell(1, 1), cell(0, 1), cell(0, 0), cell(1, 0)], 1); F.append(np.where(ins[:, None], f, f[:, ::-1]))
    return V, np.concatenate(F)
def edges(F): e = np.concatenate([F[:, [i, (i+1) % F.shape[1]]] for i in range(F.shape[1])]); e.sort(1); return np.unique(e, axis=0)
def relax(V, F, steps=((.5, -.53),)*2):
    e = edges(F); n = np.bincount(e.ravel(), minlength=len(V))[:, None]
    for pair in steps:
        for w in pair: S = np.stack([np.bincount(e[:, 0], V[e[:, 1], a], len(V))+np.bincount(e[:, 1], V[e[:, 0], a], len(V)) for a in range(3)], 1); V = V+(S/np.maximum(n, 1)-V)*w
    return V
def normals(V, F): n = np.cross(V[F[:, 2]]-V[F[:, 0]], V[F[:, 3]]-V[F[:, 1]]); return unit(np.stack([sum(np.bincount(F[:, i], n[:, a], len(V)) for i in range(4)) for a in range(3)], 1))
def bend(V, rg, a=((.13, .012), (.050, .0055), (.022, .0022))):
    """Slow 3D wobble: no ball stays a perfect ball, no rib stays straight."""
    return sum((np.stack([noise3(V, s, rg) for _ in range(3)], 1)-.5)*2*k for s, k in a)
def solid(vol, rg, bury=-.02, rough=.0016, wmap=None, wob=1.0, flake=.030):
    """Volume -> (vertices, quads, colours) without buried or loose pieces; only flat flakes, lower than flake, may lie apart from the body."""
    V, F = nets(vol.D, vol.lo, vol.c); h = vol.host(V); F = F[(h > (bury(V) if callable(bury) else bury))[F].any(1)]; e = edges(F); lab = np.arange(len(V))
    while 1:                                                                     # connected pieces: hook to the smaller label, then jump
        a, b = lab[e[:, 0]], lab[e[:, 1]]; m = a != b
        if not m.any(): break
        hi, lo = np.maximum(a, b)[m], np.minimum(a, b)[m]; np.minimum.at(lab, hi, lo)
        while (lab[lab] != lab).any(): lab = lab[lab]
    size = np.bincount(lab, minlength=len(V)); low = np.full(len(V), 9.0); np.minimum.at(low, lab, h); high = np.full(len(V), -9.0); np.maximum.at(high, lab, vol.apart(V) if hasattr(vol, "apart") else h); ok = (size > 90) & (low < -.004) & ((high < flake) | (size == size.max())); F = F[ok[lab[F[:, 0]]]]; u = np.unique(F); m = np.full(len(V), -1); m[u] = np.arange(len(u)); V, F = V[u], m[F]
    V = relax(V, F); V = V+wob*bend(V, rg)*ss(-.004, .030, vol.host(V))[:, None]; N = normals(V, F); h = vol.host(V); V = V+N*(((noise3(V, .034, rg)-.5)+(noise3(V, .016, rg)-.5)*.6)*2*rough*ss(-.005, .02, h))[:, None]; N = normals(V, F)
    O_ = np.clip(.5-vol.D/(2*vol.c), 0, 1); H = vol.hostgrid() if hasattr(vol, "hostgrid") else None
    if H is not None: O_ = np.maximum(O_, np.clip(.5-H/(2*vol.c), 0, 1))
    hb = vol.front(V) if hasattr(vol, "front") else None; ao = np.ones(len(V), np.float32); tip = np.zeros(len(V), np.float32)
    for r, w in ((.014, .55), (.040, .85), (.11, .8)):
        B = boxblur(O_, max(1, round(r/vol.c/1.6))); ao *= 1-w*np.clip((vol.sample(B, V+N*r*.75)-.10)/.55, 0, 1); tip += np.clip((.47-vol.sample(B, V))*(3.2 if r < .1 else 1.6), -.25, .6)
    return wmap(V) if wmap else V, F, np.stack([np.clip(tip, 0, 1), np.clip(ao, .03, 1), np.where(hb < 0, np.minimum(-hb/.03, 1), np.clip(hb/.06, 0, 1)) if hasattr(vol, "front") else np.clip(h/.06, 0, 1), np.ones(len(V))], 1)

# ------------------------------------------------------------------ crystals
def crystal(p, d, L, w, rg, flat=.6):
    """One selenite-like prism: six flat sides, a slanted chisel tip. Every face has its own vertices, so the facets stay flat."""
    d = unit(np.array(d, float)); x = unit(np.cross(d, unit(rg.normal(0, 1, 3)))); y = np.cross(d, x)*flat; a = np.arange(6)*math.pi/3+rg.uniform(-.16, .16, 6); q = np.stack([np.cos(a), np.sin(a)], 1)*w/2*rg.uniform(.85, 1.1, (6, 1)); t = rg.uniform(.62, .88); s = rg.normal(0, .5, 2)*w
    ringat = lambda k, z, tilt=0: [p+x*(u*k+0)+y*(v*k)+d*(z+tilt*u) for u, v in q]; b0, b1, b2 = ringat(.86, -.03*L-.004), ringat(1, .22*L), ringat(.93, t*L, rg.uniform(-.7, .7)); e0, e1 = p+x*(s[0]*.3-w*.16)+d*L*rg.uniform(.93, 1), p+x*(s[0]*.3+w*.16)+d*L; T_ = [0, 0, 0, 1, 1, 1]; V, F, K = [], [], []
    cx = [b2[i] @ x for i in range(6)]; m = np.median(cx); T_ = [e0 if c < m else e1 for c in cx]
    def face(pts, zs): o = len(V); V.extend(pts); K.extend(zs); F.append([o, o+1, o+2, o+(3 if len(pts) > 3 else 2)])
    for i in range(6):
        j = (i+1) % 6; face([b0[i], b0[j], b1[j], b1[i]], (0, 0, .3, .3)); face([b1[i], b1[j], b2[j], b2[i]], (.3, .3, .8, .8))
        if T_[i] is T_[j]: face([b2[i], b2[j], T_[i]], (.8, .8, 1))
        else: face([b2[i], b2[j], T_[j], T_[i]], (.8, .8, 1, 1))
    K = np.array(K); return np.array(V), np.array(F), np.stack([.45+.5*K, .30+.70*K, np.ones(len(K)), np.zeros(len(K))], 1)
def druse(p, n, rg, count, L, w, spread=.75, r=.02):
    """A nest of crystals that radiate from one spot."""
    x = unit(np.cross(n, unit(rg.normal(0, 1, 3)))); y = np.cross(n, x); out_ = []
    for k in range(count): a = rg.uniform(0, 6.283); q = rg.random()**.6; o = x*math.cos(a)*q+y*math.sin(a)*q; l = L*rg.uniform(.35, 1)*(1.1-.6*q); out_.append(crystal(p+o*r-n*.004, n*(1.05-q*.5)+o*spread*rg.uniform(.6, 1.3)+rg.normal(0, .12, 3), l, min(w*rg.uniform(.55, 1.25), l*.6), rg, rg.uniform(.45, .9)))
    return out_
def merge(ps):
    V, F, C, o = [], [], [], 0
    for v, f, c in ps: V.append(v); F.append(f+o); C.append(c); o += len(v)
    return np.concatenate(V), np.concatenate(F), np.concatenate(C)
def out(name, V, F, C, budget=300000):
    """Arrays -> object -> FBX. Quads, or triangles written as quads with a repeated last corner."""
    me = bpy.data.meshes.new("SM_"+name); tri = F[:, 2] == F[:, 3]; T3 = np.concatenate([F[:, [0, 1, 2]], F[~tri][:, [0, 2, 3]]]).astype(np.int32); me.vertices.add(len(V)); me.vertices.foreach_set("co", V.astype(np.float32).ravel()); me.loops.add(T3.size); me.loops.foreach_set("vertex_index", T3.ravel()); me.polygons.add(len(T3)); me.polygons.foreach_set("loop_start", np.arange(0, T3.size, 3, dtype=np.int32)); me.update(calc_edges=True); me.validate()
    col = me.color_attributes.new("Col", 'FLOAT_COLOR', 'POINT'); col.data.foreach_set("color", C.astype(np.float32).ravel()); ob = bpy.data.objects.new("SM_"+name, me); bpy.context.scene.collection.objects.link(ob)
    if len(T3) > budget:
        crust = np.nonzero(C[:, 3] > .5)[0]; vg = ob.vertex_groups.new(name="crust"); vg.add(crust.tolist(), 1.0, 'REPLACE'); m = ob.modifiers.new("d", 'DECIMATE'); m.ratio = budget/len(T3); m.vertex_group = "crust"; bpy.context.view_layer.update()
        me2 = bpy.data.meshes.new_from_object(ob.evaluated_get(bpy.context.evaluated_depsgraph_get()), preserve_all_data_layers=True, depsgraph=bpy.context.evaluated_depsgraph_get()); ob.modifiers.clear(); ob.vertex_groups.clear(); ob.data = me2; bpy.data.meshes.remove(me); me = me2; me.name = "SM_"+name
    n = len(me.polygons); no = np.empty(n*3, np.float32); me.polygons.foreach_get("normal", no); ax = np.abs(no.reshape(-1, 3)).argmax(1); li = np.empty(len(me.loops), np.int32); me.loops.foreach_get("vertex_index", li); co = np.empty(len(me.vertices)*3, np.float32); me.vertices.foreach_get("co", co); P = co.reshape(-1, 3)[li]; k = np.repeat(ax, 3)
    uv = me.uv_layers.new(name="UVMap"); uv.data.foreach_set("uv", np.stack([np.where(k == 0, P[:, 1], P[:, 0]), np.where(k == 2, P[:, 1], P[:, 2])], 1).astype(np.float32).ravel())
    me.color_attributes.active_color = me.color_attributes["Col"]; me.shade_smooth(); me.materials.append(material("Growth")); hs.build = lambda *a, **k: ob; export("SM_"+name, [], None); return ob

# ------------------------------------------------------------------ forms
def slope(H, c, lim=16): g = np.gradient(H, c); return np.sqrt(1+np.minimum(g[0]**2+g[1]**2, lim)).astype(np.float32)
def smax(a, b, k): h = np.maximum(k-np.abs(a-b), 0); return np.maximum(a, b)+h*h*(.25/k)
def grow1(m): p = np.pad(m, 1); return p[1:-1, 1:-1] | p[2:, 1:-1] | p[:-2, 1:-1] | p[1:-1, 2:] | p[1:-1, :-2]
def shrink1(m): return ~grow1(~m)
def soft(m, n):
    """Mask -> about -1 .. 1 across n cells, box blurred twice."""
    a = m.astype(np.float32)
    for ax in (0, 1):
        for _ in range(2): w = [(0, 0)]*2; w[ax] = (n+1, n); q = np.cumsum(np.pad(a, w, mode='edge'), axis=ax); hi, lo = [slice(None)]*2, [slice(None)]*2; hi[ax], lo[ax] = slice(2*n+1, None), slice(None, -2*n-1); a = (q[tuple(hi)]-q[tuple(lo)])/(2*n+1)
    return a*2-1
def hgt(vol, H, ax, sign=1, deep=None):
    """Distance to a height map along axis ax. deep: mask where the body goes on straight backwards behind the host plane and fills a niche; its outline is cleaned of slivers first."""
    s = [None]*3; s[ax] = slice(None); a = (vol.ax[ax]*sign)[tuple(s)]; E = lambda q: np.expand_dims(q, ax); d = (a-E(H))/E(slope(H, vol.c))
    if deep is not None:
        m = H > -.010
        for f in (shrink1, shrink1, grow1, grow1, grow1, shrink1): m = f(m)
        q = -soft(m, 2); d = np.where((a > -.012) | ~E(deep), d, E(q*2.2*vol.c+.4*np.clip(q-.3, 0, 1)))       # rises on outside, or the fillets of several layers would add up to a plate
    return d
def core(H, seed, c, neck=.03, lvl=.002):
    """Height map without the islands that hang on the body by less than neck metres; the rim of such an island goes with it."""
    n = max(1, round(neck/2/c)); m = H > lvl; m[[0, -1]] = False; m[:, [0, -1]] = False; e = m.copy()
    for _ in range(n): e = shrink1(e)
    k = e & seed; q = -1
    while k.sum() != q:
        q = k.sum()
        for _ in range(8): k = grow1(k) & e
    for _ in range(n+1): k = grow1(k) & m
    z = k
    for _ in range(max(3, round(.030/c))): z = grow1(z) & ~(m & ~k)
    return np.where((H > -.08) & ~z, -.08, H)
def field(vol, H, ax, k=0, sign=1, deep=None):
    """Adds the solid below a height map. ax: the axis the height is measured on, sign -1 if it grows towards smaller values."""
    vol.put(hgt(vol, H, ax, sign, deep).astype(np.float32), k)
def ledge(vol, u, v, mask, rg, v0, uc, hw, T_, L, fl, base=None, k=.05, wob=.10, hang=.30, dense=.62, scallop=.045, hax=2, hs_=1, hoff=0.0, rmax=.045, deep=None):
    """One flowstone shelf on a wall: swells downwards to a thick scalloped lip with a real underside, drips hang from the ribs.
    u, v: 2D maps (v up). fl: Flutes. Works in the volume axes (u, v, h) for sheets (hax 2) and (x, h, z) for corners (hax 1, height along -y)."""
    U = u[:, 0]; e = v0+wob*line(U, hw*.9+.15, rg)+wob*.35*line(U, .13, rg); w = np.clip(1.12-((U-uc)/hw)**2*1.12, 0, 1)**.55; rib = fl(U); e = e-scallop*rib*w+.10*(1-w); t = v-e[:, None]; q = np.maximum(t-T_*.40-.03, 0)/L; w2 = np.clip(1.12-((u+.45*(fbm(u, v, .28, rg)-.5)-uc)/hw)**2*1.12, 0, 1)**.75*mask
    H = T_*w2*(.72+.28*rib[:, None])*np.exp(-q**1.25)*(.80+.4*fbm(u, v, .22, rg))-(.05+k*.5)*(1-np.exp(-q/1.6))-(.05+k)*(1-ss(0, .25, w2))+hoff; d1 = -t/np.sqrt(1+np.gradient(e, vol.c)[:, None]**2)
    a = hgt(vol, H, hax, 1 if hax == 2 else hs_, deep); b = np.expand_dims(d1, hax)
    vol.put(smax(a, b, max(.02, T_*.42)).astype(np.float32), k); ho = (lambda z: float(np.interp(z, v[0], hoff[0]))) if np.ndim(hoff) else (lambda z: hoff); P3 = (lambda a, b, c: np.array([a, b, c])) if hax == 2 else (lambda a, b, c: np.array([a, c*hs_, b]))
    for c, r in fl.ribs():
        ww = np.interp(c, U, w)
        if ww < .25 or rg.random() > dense: continue
        ee = np.interp(c, U, e); ww *= mask[min(max(int((c-U[0])/vol.c), 0), len(U)-1), min(max(int((ee+.03-v[0, 0])/vol.c), 0), v.shape[1]-1)]; l = hang*ww*rg.uniform(.12, 1)**2.2+.02; r0 = min(r*rg.uniform(.42, .72), rmax, .009+l*.16); hh = T_*ww*rg.uniform(.28, .62); z0 = min(T_*.40, .09)+r0; drip(vol, P3(c, ee+z0, hh+ho(ee)), P3(0, -1, 0), l+z0, r0*(1+z0/(l+z0)*.7), rg, P3(rg.normal(0, .02), 0, -.25*hh*rg.random()), k=min(.8*r0, .035), head=z0)
    return e, w
def drip(vol, p, d, L, r0, rg, lean=None, root=0.0, k=.012, tip=None, head=0.0, flare=.028):
    """Stalactite: flared root, slightly uneven carrot, drawn out to a small round tip."""
    n = max(4, int(L/max(.010, vol.c*1.5))); t = np.linspace(0, 1, n+1); q = rg.uniform(0, 9); e = rg.uniform(.75, 1.25); tip = tip or max(.0040, vol.c*.72); R_ = np.maximum(tip, r0*(1-t)**e*(1.06-.35*t)*(1+.05*np.sin(t*L/.019+q)+.10*np.sin(t*L/.047+q*2)+.10*rg.normal(0, .5, n+1)))+root*np.exp(-t*L/flare); R_ = R_*(ss(-.4, 1, t*L/head) if head else 1); W = np.cumsum(rg.normal(0, .0009, (n+1, 3)), 0)*(t[:, None]+.2)
    P = np.asarray(p)+np.asarray(d)*(t*L)[:, None]+W*L*3+(np.asarray(lean)*(t**1.5)[:, None] if lean is not None else 0); vol.tube(P, R_, k)
def vein(vol, rg, start, a, L, w, h0, st=.02, turn=.10, pull=None, gen=0, fork=.03, to3=None, wave=.03, lim=None):
    """Mineral vein that hugs the host: half buried tube that swells here and there into a nodule, thins out and sinks into the surface. h0(u, v): height of the present surface."""
    p = np.array(start, float); n = max(5, int(L/st)); q0 = rg.uniform(0, 99); way, P, R_ = [], [], []; knot = np.convolve(rg.random(n+9) < .055, (.35, .85, 1, .85, .35), 'same')[4:n+5]
    for i in range(n+1):
        a += rg.normal(0, turn)+math.sin(i*st/.21+q0)*wave
        if pull is not None: a += math.sin(pull-a)*.06
        p = p+np.array([math.cos(a), math.sin(a)])*st
        if lim is not None and not lim(p): break
        way.append((p, a))
    for i, (p, a) in enumerate(way):
        t = i/max(len(way)-1, 1); r = w*((1-t)**.6*.85+.18)*(1+.13*math.sin(i*st/.062+q0)+.75*min(knot[i], 1.2)*(1-t*.5)); s = ss(.70, 1, t); P.append(to3(p[0], p[1], h0(p[0], p[1])-r*.32-s*(r+.034))); R_.append(r)
        if gen < 2 and rg.random() < fork and .12 < t < .75: vein(vol, rg, p, a+rg.choice((-1, 1))*rg.uniform(.45, 1.0), len(way)*st*(1-t)*rg.uniform(.45, .85), r*.8, h0, st, turn, pull, gen+1, fork, to3, wave, lim)
    if len(P) < 3: return
    P, R_ = np.array(P), np.array(R_); vol.tube(P, R_, .014); T_ = unit(np.gradient(P, axis=0)); up = unit(to3(0, 0, 1)-to3(0, 0, 0)); S = np.cross(T_, up)          # beads of popcorn on its back
    for i in range(1, int(len(P)*.86)):
        for _ in range(3):
            if R_[i] > vol.c*1.15 and rg.random() < .75: b = rg.uniform(.1, 3.04); q = R_[i]*rg.uniform(.28, .62); vol.ball(P[i]+(S[i]*math.cos(b)+up*math.sin(b))*(R_[i]-q*.25)+T_[i]*rg.uniform(-.5, .5)*st, q, .003, rg.uniform(.8, 1.15, 3))
def patches(rg, s=.30, lo=.45, hi=.62, axes=(0, 1)): r = rg.integers(1 << 30); return lambda P: ss(lo, hi, fbm(P[:, axes[0]], P[:, axes[1]], s, np.random.default_rng(r), 2))
def islands(u, v, x, rg, T_=.010, s=.10):
    """Height map of a thin broken crust: closed where x < 0, thinning into flakes and grains until x = 1, nothing between them."""
    c = .50*fbm(u, v, s, rg, 3)+.32*cells(u, v, s*.52, 1.0, rg)+.18*cells(u, v, s*.20, 1.3, rg); q = (c-(.10+.72*np.clip(x, -.2, 1.3)))*6-6*np.clip(x-1.05, 0, 1); top = T_*(.45+.95*fbm(u, v, .07, rg))*np.clip(q*1.7, 0, 1)**.5+T_*.75*cells(u, v, .016, 1.1, rg)*np.clip(q*2-.25, 0, 1)
    return np.where(q > -1.4, np.where(q > 0, top, q*.057), -.08)
def sheet(w, h, hmax, c, low=-.036): vol = Vol((-w/2, -h/2, low), (w/2, h/2, hmax), c, lambda P: P[:, 2]); vol.hostgrid = lambda: vol.ax[2][None, None, :]; u, v = vol.grid(); r = np.random.default_rng(5); return vol, u, v, np.minimum((w/2-np.abs(u))/.10, (h/2-np.abs(v))/.10)-1.6*np.clip(fbm(u, v, .30, r)*.6+cells(u, v, .11, 1.1, r)*.6-.15, 0, 1)
def blend(H, env, rim, edge, e=.20):
    """Body height map plus thin crust; everything outside dives below the host surface before the volume ends."""
    H = np.where(env > e, np.maximum(H, rim), np.maximum(np.where(env > 0, H*ss(0, e, env)-.030*(1-ss(0, e/2, env)), -.08), rim)); return np.where(edge < 1, np.minimum(H, -.045+.07*np.clip(edge, 0, 1)), H)
def look(H, vol): return lambda a, b: max(0.0, float(H[min(max(int((a-vol.lo[0])/vol.c), 0), H.shape[0]-1), min(max(int((b-vol.lo[1])/vol.c), 0), H.shape[1]-1)]))
UVH = lambda a, b, z: np.array([a, b, z])
def nests(V, F, C, rg, n, size, keep, L=(.015, .045), each=(5, 12)):
    """Crystal nests in sheltered, dry places on the finished skin."""
    N = normals(V, F); i = np.nonzero(keep(V, N, C))[0]; ps = []
    for j in (rg.choice(i, min(n, len(i)), replace=False) if len(i) else ()): l = rg.uniform(*L)*size; ps += druse(V[j], N[j], rg, rg.integers(*each), l, l*.34, r=l*.5)
    return ps
down = lambda N, a: ss(-.55, .1, N[:, a])                                        # undersides stay smooth: water runs there

# ------------------------------------------------------------------ assets
def wall_a(c=.0066, seed_=11):
    """Seep on a wall: shelves of flowstone under a leaking seam, popcorn on the shoulders, a broken thin crust around it. The upper half is 32 cm deep, and so is the right flank, so that they fill a niche or a pipe bay behind them."""
    rg = np.random.default_rng(seed_); w, h = 3.4, 2.9; vol, u, v, edge = sheet(w, h, .33, c, -.325); back = lambda p, q: .33*np.maximum(ss(.01, .05, q), ss(.60, .64, p)); vol.hostgrid = lambda: vol.ax[2][None, None, :]+back(u, v)[:, :, None]; vol.host = lambda P: P[:, 2]+back(P[:, 0], P[:, 1]); vol.front = lambda P: P[:, 2]; du, dv = (fbm(u, v, .45, rg)-.5)*.75, (fbm(u, v, .45, rg)-.5)*.75
    x = np.sqrt((np.maximum(np.abs(u+du)-.10, 0)/(.80+.36*ss(-.08, -.40, v+dv)))**2+((v+dv+.10)/np.where(v+dv > -.10, .72, 1.05))**2)-(.13*cells(u, v, .11, 1.1, rg)+.07*cells(u, v, .042, 1.1, rg)-.09)*ss(-.05, .10, v); x = np.maximum(x, .84+(np.abs(u+.10*(fbm(u, v, .16, rg)-.5))-.70-.62*ss(-.05, -.35, v))/.5); env = np.clip(1.04-x, 0, 1); U1 = u+.16*(fbm(u, v*.6, .40, rg)-.5)+.03*(fbm(u, v, .12, rg)-.5); flow = ss(.12, .5, env)
    H = np.where(env > 0, .030*env**.6*(.5+fbm(u, v*.5, .4, rg))+.050*flow*Flutes(-w/2, w/2, .17, rg)(U1)*fbm(u, v*.6, .35, rg)+.013*flow*Flutes(-w/2, w/2, .058, rg)(U1)*(fbm(u, v, .3, rg) > .42), 0); H = blend(H, env, islands(u, v, (x-.84)/.34+1.1*ss(-.05, .10, v), rg), edge, .12); deep = (v > -.02) | (u > .58); H = core(H, env > .4, c, .05); field(vol, H, 2, deep=deep)
    for v0, uc, hw, T_, L, hang in ((.40, -.18, .44, .105, .15, .20), (.10, .20, .52, .150, .19, .26), (-.20, -.22, .50, .175, .20, .30), (-.52, .06, .46, .165, .20, .40), (-.90, -.02, .28, .115, .20, .34)): ledge(vol, u, v, ss(.04, .50, env), rg, v0, uc, hw, T_, L, Flutes(-w/2, w/2, .075, rg), hang=hang, deep=deep)
    hm = look(H, vol); lim = lambda p: abs(p[0]) < w/2-.10 and abs(p[1]) < h/2-.10 and p[1] < -.02 and p[0] < .80
    for k in range(12): a = rg.uniform(-.95, -.10); a = a if k % 2 else -math.pi-a; vein(vol, rg, (math.cos(a)*.60, -.20+math.sin(a)*.60), a, rg.uniform(.55, 1.05), rg.uniform(.030, .046), hm, pull=-math.pi/2, to3=UVH, lim=lim, fork=.03)
    for k in range(6): vein(vol, rg, (rg.normal(0, .26), -.75), -math.pi/2+rg.normal(0, .25), rg.uniform(.35, .7), rg.uniform(.020, .032), hm, pull=-math.pi/2, to3=UVH, lim=lim, wave=.015, fork=.012)
    pa, pb = patches(rg, .30, .58, .68), patches(rg, .17, .56, .66); vol.crust(rg, .046, 1.3, lambda P, N: .8*pa(P)*down(N, 1)*ss(.04, .09, P[:, 2])); vol.crust(rg, .024, 1.25, lambda P, N: np.maximum(pa(P), .7*pb(P))*down(N, 1)*ss(.014, .045, P[:, 2])); vol.crust(rg, .0125, 1.45, lambda P, N: .9*np.maximum(pb(P), pa(P)*.6)*down(N, 1)); side = lambda P: np.maximum(ss(.03, .06, P[:, 1]), ss(.62, .66, P[:, 0]))*ss(.03, -.01, P[:, 2])
    pc = patches(rg, .16, .36, .50, (0, 2)); vol.crust(rg, .050, 1.3, lambda P, N: .8*side(P)*pc(P)); vol.crust(rg, .026, 1.25, lambda P, N: .8*side(P)*np.maximum(pc(P), .35))
    V, F, C = solid(vol, rg, flake=-9); V = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1); return [(V, F, C)]+nests(V, F, C, rg, 26, 1.0, lambda V, N, C: (C[:, 1] > .35) & (C[:, 1] < .75) & (V[:, 1] < -.03) & (N[:, 2] > -.2))
def wall_b(c=.0060, seed_=23):
    """Long hanging runs from a seam high on the wall: drapery ribs of uneven length, three small shelves, ends that thin out and sink away."""
    rg = np.random.default_rng(seed_); w, h = 2.2, 3.6; vol, u, v, edge = sheet(w, h, .26, c); U1 = u+.14*(fbm(u, v*.45, .38, rg)-.5)+.025*(fbm(u, v, .11, rg)-.5); U = u[:, 0]; reach = (-.30-1.16*np.clip(line(U, .20, rg, 2)*1.1+.35, 0, 1)**.8+.70*(np.abs(U)/.75)**2)[:, None]
    Ub = u-.10*line(v[0], .9, rg, 1)[None, :]+.40*(fbm(u, v, .40, rg)-.5)+.12*(fbm(u, v, .13, rg)-.5); hw = np.interp(v, (-1.6, -.7, 0, .6, 1.05, 1.4), (.24, .36, .45, .62, .78, .58)); side = 1.12-(np.abs(Ub)/hw)**2; top = (1.36+.20*line(U, .35, rg)+.10*line(U, .12, rg)-.55*(np.abs(U-.06)/.86)**2)[:, None]-v; env = np.clip(np.minimum(np.minimum(side, top/.42), (v-reach)/.55)+.45*(fbm(u, v, .24, rg)-.5), 0, 1); x = 1-np.minimum(np.minimum(side*1.2, top/.24), (v-reach)/.5+.4); flow = ss(.02, .26, env)
    H = np.where(env > 0, .020*env**.5*(.5+fbm(u, v*.4, .4, rg))+.070*flow*Flutes(-w/2, w/2, .125, rg)(U1)*(.45+fbm(u, v*.35, .35, rg))+.012*flow*Flutes(-w/2, w/2, .045, rg)(U1)*ss(.4, .5, fbm(u, v, .35, rg)), 0); H = blend(H, env, islands(u, v, (x-.62)/.68, rg, .008, .11), edge, .10); H = core(H, env > .4, c, .03); field(vol, H, 2)
    for v0, uc, hw_, T_, L, hang in ((.94, .02, .44, .085, .14, .26), (.52, .14, .36, .110, .18, .40), (.10, -.12, .32, .115, .20, .46), (-.36, .03, .26, .095, .20, .50)): ledge(vol, u, v, ss(.04, .50, env), rg, v0, uc, hw_, T_, L, Flutes(-w/2, w/2, .070, rg), hang=hang)
    hm = look(H, vol); lim = lambda p: abs(p[0]) < w/2-.10 and abs(p[1]) < h/2-.08
    for k in range(12): vein(vol, rg, (rg.uniform(-.27, .21), rg.uniform(-.9, .6)), -math.pi/2+rg.normal(0, .12), rg.uniform(.6, 1.4), rg.uniform(.018, .036), hm, pull=-math.pi/2, to3=UVH, lim=lim, wave=.012, turn=.06, fork=.012)
    pa, pb = patches(rg, .28, .60, .70), patches(rg, .16, .57, .67); vol.crust(rg, .036, 1.3, lambda P, N: .8*pa(P)*down(N, 1)*ss(.04, .09, P[:, 2])); vol.crust(rg, .021, 1.25, lambda P, N: np.maximum(pa(P), .7*pb(P))*down(N, 1)*ss(.014, .045, P[:, 2])); vol.crust(rg, .0115, 1.45, lambda P, N: .9*np.maximum(pb(P), pa(P)*.6)*down(N, 1))
    V, F, C = solid(vol, rg, flake=-9); V = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1); return [(V, F, C)]+nests(V, F, C, rg, 18, .9, lambda V, N, C: (C[:, 1] > .35) & (C[:, 1] < .75) & (V[:, 1] < -.03) & (N[:, 2] > -.2))
def terraces(u, v, x, rg, T_, n, dam=.010):
    """Rimstone: pools that step down outwards, each with a raised scalloped lip. x: 0 centre .. 1 rim."""
    q = np.clip(x-.10*cells(u, v, .20, 1.1, rg)-.05*cells(u, v, .075, 1.1, rg)+.10*(fbm(u, v, .35, rg)-.5)+.08, 0, .999)*n; i = np.floor(q); f = q-i; return T_*(1-(i+ss(.70, 1, f))/n)+dam*np.exp(-((f-.66)/.09)**2)*(x < 1)-dam*.5*ss(.75, .2, f)
def floor(w, h, seed_, T_, ax, n, c, peak, grains):
    """Salt pan around a drip: rimstone steps, popcorn mounds, a rim that breaks up into flakes and grains."""
    rg = np.random.default_rng(seed_); vol, u, v, edge = sheet(w, h, .26, c); x = np.sqrt(((u+(fbm(u, v, .55, rg)-.5)*w*.30)/ax[0])**2+((v+(fbm(u, v, .55, rg)-.5)*h*.30)/ax[1])**2); env = np.clip(1-x, 0, 1); H = np.where(env > 0, .016+terraces(u, v, x, rg, T_, n)*ss(0, .22, env)+.018*env*(fbm(u, v, .2, rg)-.5), 0)
    for k in range(peak): p = rg.normal(0, .24, 2)*ax; H = np.maximum(H, (T_*rg.uniform(.9, 1.5)+.02)*np.exp(-(((u-p[0])**2+(v-p[1])**2)/rg.uniform(.07, .17)**2))**.8*(env > 0)); H = H+0
    field(vol, blend(H, env, islands(u, v, (x-.80)/.62, rg, .009, .15), edge), 2); m = (1-edge < 0)
    for k in range(grains): a, r = rg.uniform(0, 6.283), rg.normal(1.18, .20); p = np.array([math.cos(a)*ax[0]*r, math.sin(a)*ax[1]*r]); q = .003+.010*rg.random()**2.5; (abs(p[0]) < w/2-.12 and abs(p[1]) < h/2-.12) and vol.ball(np.array([p[0], p[1], .020-.012+q*.3]), q+.006, .003, rg.uniform(.75, 1.2, 3))
    pa, pb = patches(rg, .32, .50, .62), patches(rg, .18, .50, .60); vol.crust(rg, .040, 1.3, lambda P, N: .8*pa(P)*ss(.05, .10, P[:, 2])); vol.crust(rg, .022, 1.25, lambda P, N: np.maximum(pa(P), .75*pb(P))*ss(.030, .06, P[:, 2])); vol.crust(rg, .012, 1.4, lambda P, N: .9*np.maximum(pb(P), pa(P)*.6)*ss(.010, .025, P[:, 2]))
    V, F, C = solid(vol, rg); V[:, 2] += .012; return [(V, F, C)]+nests(V, F, C, rg, 30 if w > 3 else 14, 1.0, lambda V, N, C: (C[:, 1] > .45) & (C[:, 1] < .85) & (V[:, 2] > .035) & (N[:, 2] > .3))
def corner(c=.0068, seed_=61):
    """Frozen cascade: flowstone comes down the wall in shelves, spreads over the floor in rimstone steps. Wall plane y = 0, floor z = 0. The body goes 31 cm behind the wall plane, so it also fills a recessed bay."""
    rg = np.random.default_rng(seed_); lo, hi = (-1.30, -1.20, -.036), (1.30, .315, 1.37); back = lambda q: .31*ss(.06, .12, q); vol = Vol(lo, hi, c, lambda P: np.minimum(-P[:, 1]+back(P[:, 2]), P[:, 2])); vol.apart = lambda P: P[:, 2]; vol.front = lambda P: np.where(P[:, 2] < .05, np.minimum(np.maximum(-P[:, 1], .0), P[:, 2]), -P[:, 1]); vol.hostgrid = lambda: np.minimum(-vol.ax[1][None, :, None]+back(vol.ax[2])[None, None, :], vol.ax[2][None, None, :]); u, v = vol.grid(0, 2); U1 = u+.16*(fbm(u, v*.5, .40, rg)-.5)+.03*(fbm(u, v, .12, rg)-.5)
    x = np.sqrt((np.abs(U1)/np.interp(v, (0, .5, 1.0, 1.35), (.98, .80, .58, .40)))**2.6+(np.maximum(v, 0)/(.98+.22*line(u[:, 0], .35, rg)[:, None]))**3); env = np.clip(1.05-x, 0, 1); flow = ss(.08, .4, env); edge = np.minimum((1.30-np.abs(u))/.10, (1.37-v)/.10)-1.8*np.clip(fbm(u, v, .30, rg)*.6+cells(u, v, .11, 1.1, rg)*.6-.15, 0, 1)
    H = np.where(env > 0, .035*env**.6*(.5+fbm(u, v*.5, .4, rg))+.060*flow*Flutes(-1.3, 1.3, .16, rg)(U1)*(.3+fbm(u, v*.5, .35, rg))+.013*flow*Flutes(-1.3, 1.3, .055, rg)(U1)*ss(.4, .5, fbm(u, v, .3, rg)), 0); H = blend(H, env, islands(u, v, (x-.86)/.36, rg), edge, .12); deep = v > .07; H = core(H, env > .4, c, .06); field(vol, H, 1, sign=-1, deep=deep)
    a, y = vol.grid(0, 1); d = -y; xf = np.sqrt((np.abs(a+.24*(fbm(a, y, .45, rg)-.5))/1.06)**2.4+(np.maximum(d+.30*(fbm(a, y, .40, rg)-.5), 0)/.92)**2.2); envf = np.clip(1-xf, 0, 1); Hf = np.where(envf > 0, .014+terraces(a, y, xf, rg, .19, 5, .012)*ss(0, .2, envf)*(1-.5*ss(0, .6, d)), 0); Hf = blend(Hf, envf, islands(a, y, (xf-.72)/.52, rg, .009, .14), np.minimum((1.30-np.abs(a))/.10, (1.20-d)/.10)-1.6*np.clip(fbm(a, y, .30, rg)*.6+cells(a, y, .11, 1.1, rg)*.6-.15, 0, 1))-.006; field(vol, Hf, 2, k=.10)
    for v0, uc, hw, T_, L, hang in ((1.00, -.10, .42, .100, .15, .20), (.74, .16, .56, .160, .18, .24), (.47, -.18, .66, .230, .19, .24), (.24, .10, .78, .310, .18, .16)): ledge(vol, u, v, ss(.04, .50, env), rg, v0, uc, hw, T_, L, Flutes(-1.3, 1.3, .080, rg), hang=hang, hax=1, hs_=-1, k=.06, deep=deep)
    pa, pb = patches(rg, .30, .57, .67), patches(rg, .17, .55, .65); q = lambda f: (lambda P: f(P@np.array([[1, 0], [.35, 1], [0, 1]]))); pa, pb = q(pa), q(pb); hh = vol.host; vol.crust(rg, .046, 1.3, lambda P, N: .8*pa(P)*down(N, 2)*ss(.045, .10, hh(P))); vol.crust(rg, .024, 1.25, lambda P, N: np.maximum(pa(P), .7*pb(P))*down(N, 2)*ss(.018, .05, hh(P))); vol.crust(rg, .0130, 1.45, lambda P, N: .9*np.maximum(pb(P), pa(P)*.6)*down(N, 2)*ss(0, .02, hh(P))); side = lambda P: ss(.14, .20, P[:, 2])*ss(-.03, .01, P[:, 1]); pc = patches(rg, .16, .36, .50); vol.crust(rg, .050, 1.3, lambda P, N: .8*side(P)*pc(P)); vol.crust(rg, .026, 1.25, lambda P, N: .8*side(P)*np.maximum(pc(P), .35))
    V, F, C = solid(vol, rg); return [(V, F, C)]+nests(V, F, C, rg, 34, 1.0, lambda V, N, C: (C[:, 1] > .35) & (C[:, 1] < .75) & (vol.host(V) > .04) & (N[:, 2] > -.2))
def collar(L, seed_, T_, teeth, Lt, c=.0052, r0=.108):
    """Scale ring around a leaking flange or pipe: lumpy sleeve, heavier below, a fringe of stalactites, ends that thin out on the pipe."""
    rg = np.random.default_rng(seed_); vol = Vol((-L/2, -.30, -r0-Lt-.10), (L/2, .30, r0+.16), c, lambda P: np.hypot(P[:, 1], P[:, 2])-r0); X, Y, Z = (a.astype(np.float32) for a in np.meshgrid(*vol.ax, indexing='ij', sparse=True)); r = np.hypot(Y, Z); vol.hostgrid = lambda: r-r0; th = np.linspace(-math.pi, math.pi, 241); xx, tt = np.meshgrid(vol.ax[0], th, indexing='ij'); under = .5-.5*np.cos(tt)
    n = lambda s, rg: .5*(fbm(xx, np.cos(tt)*r0*1.6, s, rg)+fbm(xx, np.sin(tt)*r0*1.6, s, rg)); q = np.abs(xx)/(L/2)+.55*(n(.22, rg)-.5)*2; env = np.clip(1.0-q, 0, 1); ribs = Flutes(-L, L, .075, rg)(xx+.05*(n(.2, rg)-.5)); H = np.where(env > 0, T_*env**.55*(.45+.8*n(.25, rg))*(.55+.75*under)+.022*ribs*under**2*ss(.05, .3, env)+.040*env*under**3, -.05); c_ = .6*n(.10, rg)+.4*n(.035, rg); H = np.maximum(H, np.where(q < 1.12, (.030*np.clip((c_-.30-.42*np.clip((q-.6)/.45, 0, 1))*6, -1, 1)-.018), -.05)); H = np.where(np.abs(xx) > L/2-.06, np.minimum(H, -.03), H)
    ti = (np.arctan2(Y, Z)+math.pi)/(2*math.pi)*240; j = np.clip(ti.astype(int), 0, 239); f = ti-j
    for i in range(vol.n[0]): h_ = H[i][j[0]]*(1-f[0])+H[i][j[0]+1]*f[0]; vol.D[i] = (r[0]-r0-h_)*.85
    for k in range(teeth): x = rg.normal(0, L*.19); a = rg.normal(0, .42); l = Lt*rg.uniform(.10, 1)**1.7*max(0, 1-(abs(x)/(L*.5))**2)+.03; drip(vol, (x, math.sin(a)*(r0+.012), -math.cos(a)*(r0+.012)), (0, 0, -1), l, .009+l*.055, rg, root=.018)
    pa, pb = patches(rg, .22, .46, .58, (0, 1)), patches(rg, .13, .48, .58, (0, 1)); hh = vol.host; vol.crust(rg, .030, 1.3, lambda P, N: .8*pa(P)*down(N, 2)*ss(.008, .03, hh(P))*ss(.085, .055, hh(P))); vol.crust(rg, .017, 1.25, lambda P, N: np.maximum(pa(P), .8*pb(P))*down(N, 2)*ss(.004, .02, hh(P))*ss(.090, .060, hh(P))); vol.crust(rg, .0100, 1.45, lambda P, N: .9*np.maximum(pb(P), pa(P)*.6)*down(N, 2)*ss(0, .012, hh(P))*ss(.12, .07, hh(P)))
    V, F, C = solid(vol, rg, bury=-.012); return [(V, F, C)]+nests(V, F, C, rg, 12 if L > 1 else 6, .7, lambda V, N, C: (C[:, 1] > .4) & (C[:, 1] < .8) & (hh(V) > .02) & (N[:, 2] > -.1))
SKIRT = ((-.6, 2.97), (-.10, 2.97), (.02, 2.80), (.2, 2.66), (.45, 2.66), (2.2, 2.25), (2.35, 2.31), (2.5, 2.37), (2.72, 2.37), (2.90, 2.22), (3.25, 2.22), (3.52, 2.50), (4.15, 2.53), (5.3, 2.53))    # radius of the separator skirt over height, the flange recess taken half full
def column(c=.0130, seed_=83, span=2.5, h=5.2):
    """Landmark: brine that ran down the separator skirt for years. Tiers of flowstone like bells, curtains and stalactites hanging from their rims, organ pipe ribs between, a flared foot with rimstone steps that goes on to 0.5 m below the origin, under the pool surface."""
    rg = np.random.default_rng(seed_); r0 = 2.62; W = span/2*r0; base = 2.18; vol = Vol((-W, -.50, 0), (W, h, 1.02), c, None); u, z = vol.grid(); sk = np.array(SKIRT).T; Hs = (np.interp(vol.ax[1], *sk)-base).astype(np.float32)[None, :]; vol.host = lambda P: P[:, 2]+base-np.interp(P[:, 1], *sk); vol.hostgrid = lambda: vol.ax[2][None, None, :]-Hs[:, :, None]; hh = vol.host
    U1 = u+.34*(fbm(u, z*.35, .8, rg)-.5)+.06*(fbm(u, z, .22, rg)-.5); reach = 3.10+1.05*np.clip(fbm(u, u*0+3, 1.1, rg)*2-.55, 0, 1)-1.9*(np.abs(u)/W)**3+(.24*line(u[:, 0], .36, rg)+.12*line(u[:, 0], .13, rg))[:, None]; sid = (1.0-(np.abs(U1)/W)**3)*3; env = np.clip(np.minimum((reach-z)/1.3, sid)+.5*(fbm(u, z*.5, .5, rg)-.5), 0, 1); flow = ss(.05, .5, env); edge = np.minimum((W-np.abs(u))/.18, (h-z)/.15)-1.4*np.clip(fbm(u, z, .5, rg)-.3, 0, 1)
    H = np.where(env > 0, .03*env**.6*(.4+fbm(u, z*.4, .7, rg))+.085*flow*Flutes(-W, W, .30, rg)(U1)*(.25+fbm(u, z*.4, .6, rg))+.035*flow*Flutes(-W, W, .105, rg)(U1)*ss(.36, .5, fbm(u, z, .5, rg)), 0); x = 1-np.minimum((reach-z)/.8, sid); rim = islands(u, z, (x-.75)/.55, rg, .016, .26); H = np.where(env > .25, np.maximum(H, rim), np.maximum(np.where(env > 0, H*ss(0, .25, env)-.06*(1-ss(0, .10, env)), -.15), np.where(rim > -.07, rim, -.15))); H = np.where(edge < 1, np.minimum(H, -.09+.115*np.clip(edge, 0, 1)), H); field(vol, H+Hs, 2)
    for v0, uc, hw, T_, L, hang in ((3.30, .95, .50, .20, .18, .55), (2.95, -.75, .72, .28, .20, .75), (2.40, .50, .95, .36, .21, .85), (1.90, -1.00, .95, .40, .22, .95), (1.42, .80, 1.15, .46, .22, .80), (.98, -.60, 1.55, .50, .22, .60), (.56, .55, 2.10, .52, .22, .36)): ledge(vol, u, z, ss(.02, .42, env), rg, v0, uc, hw, T_, L, Flutes(-W, W, .115, rg), hang=hang, k=.07, wob=.16, scallop=.09, hoff=Hs, rmax=.075)
    hm0 = look(np.maximum(H, 0)+Hs, vol); lim = lambda p: abs(p[0]) < W-.20 and p[1] < h-.25
    for k in range(7): a = rg.uniform(-1.9, 1.9); vein(vol, rg, (a, 2.0+rg.uniform(0, .7)), math.pi/2+rg.normal(0, .25), rg.uniform(.8, 2.0), rg.uniform(.034, .056), hm0, st=.04, pull=math.pi/2, to3=UVH, lim=lim, wave=.02, fork=.03)
    f = np.clip(1-z/.42, 0, 1); foot = (.32+.10*line(u[:, 0], .5, rg)[:, None])*np.clip((1-(np.abs(u)/W)**4)*2, 0, 1); T4 = terraces(u*.6, z*1.2, z/.45, rg, 1.0, 4, .05); field(vol, np.where(f > 0, foot*np.clip(T4, 0, 1.1)*(1-.50*ss(-.02, .10, -z)-.22*ss(.10, .5, -z))+.07*ss(0, .20, -z)*(Flutes(-W, W, .16, rg)(U1)-.4), -.15)+Hs, 2, k=.10)
    pa, pb = patches(rg, .55, .58, .66), patches(rg, .32, .57, .65); vol.crust(rg, .085, 1.35, lambda P, N: .75*pa(P)*down(N, 1)*ss(.08, .16, hh(P))); vol.crust(rg, .047, 1.25, lambda P, N: np.maximum(pa(P), .7*pb(P))*down(N, 1)*ss(.03, .08, hh(P))); vol.crust(rg, .025, 1.4, lambda P, N: .9*np.maximum(pb(P), pa(P)*.7)*down(N, 1)*ss(0, .02, hh(P)))
    M = lambda V: (lambda A, R_: np.stack([np.sin(A)*R_, -np.cos(A)*R_, V[:, 1]], 1))(V[:, 0]/r0, base+V[:, 2]); V, F, C = solid(vol, rg, bury=-.05, rough=.003, wob=1.6, flake=.05); V = M(V); return [(V, F, C)]+nests(V, F, C, rg, 46, 2.0, lambda V, N, C: (C[:, 1] > .35) & (C[:, 1] < .75) & (V[:, 2] < 2.6) & (N[:, 2] > -.2) & (C[:, 2] > .8))
def ceiling(w, d, seed_, n, Lm, c=.0058):
    """Ceiling seep: a lumpy crust with stalactites whose flared roots are one body with it. Closed on top, 8 cm above the ceiling line."""
    rg = np.random.default_rng(seed_); vol, u, v, edge = sheet(w, d, Lm+.12, c, -.095); x = np.sqrt(((u+(fbm(u, v, .35, rg)-.5)*w*.30)/(w*.37))**2+((v+(fbm(u, v, .35, rg)-.5)*d*.30)/(d*.37))**2); env = np.clip(1.03-x, 0, 1); H = np.where(env > 0, .012+.050*env**.7*(.4+fbm(u, v, .22, rg))+.022*env*cells(u, v, .10, 1.2, rg), 0); H = blend(H, env, islands(u, v, (x-.84)/.40, rg, .008, .11), edge*1.4); H = core(H, env > .4, c, .045); field(vol, H, 2); hm = look(H, vol); P = []
    for k in range(n*6):
        q = rg.normal(0, .19, 2)*(w, d); s_ = 1-math.hypot(q[0]/(w*.42), q[1]/(d*.42))**1.6
        if s_ < .08 or len(P) >= n: continue
        l = Lm*(rg.uniform(.05, 1)**1.8)*s_+.035; r = .009+l*rg.uniform(.040, .062)
        if any(math.hypot(q[0]-a, q[1]-b) < (r+t)*1.15 for a, b, t in P): continue
        P.append((*q, r)); drip(vol, (*q, -.05), (0, 0, 1), l+.05+hm(*q), r, rg, root=.022+r*1.1, k=.030, flare=.055)
    for k in range(max(3, n//9)):                                                # curtains: rows of drips joined by a thin sheet
        q = rg.normal(0, .15, 2)*(w, d); a = rg.uniform(0, math.pi); m = rg.integers(5, 10); l0 = Lm*rg.uniform(.15, .38)
        for i in range(m): p = q+np.array([math.cos(a+i*.10), math.sin(a+i*.10)])*i*.021; l = l0*(.55+.45*math.sin(math.pi*(i+.7)/m))*rg.uniform(.75, 1.1); (abs(p[0]) < w*.4 and abs(p[1]) < d*.4) and drip(vol, (*p, -.05), (0, 0, 1), l+.05+hm(*p), .0125, rg, root=.012, k=.020)
    pa, pb = patches(rg, .22, .46, .58), patches(rg, .13, .48, .58); g = lambda P: ss(.095, .045, P[:, 2]); vol.crust(rg, .032, 1.3, lambda P, N: .7*pa(P)*g(P)*ss(.008, .03, P[:, 2])); vol.crust(rg, .017, 1.3, lambda P, N: np.maximum(pa(P), .7*pb(P))*g(P)*ss(0, .02, P[:, 2])); vol.crust(rg, .0105, 1.5, lambda P, N: .8*np.maximum(pb(P), pa(P)*.6)*g(P))
    np.maximum(vol.D, -(vol.ax[2][None, None, :]+.080), out=vol.D); V, F, C = solid(vol, rg, bury=-9, wob=.45, flake=-9); V = V*(1, 1, -1); return [(V, F[:, ::-1], C)]
def needles(c=.0045, seed_=103):
    """Selenite nests: short stout prisms that radiate from a crust pad."""
    rg = np.random.default_rng(seed_); vol, u, v, edge = sheet(.70, .60, .09, c); x = np.sqrt(((u+(fbm(u, v, .2, rg)-.5)*.20)/.190)**2+((v+(fbm(u, v, .2, rg)-.5)*.20)/.160)**2); env = np.clip(1-x, 0, 1); H = np.where(env > 0, 0.004+.022*env**.8*(.6+.8*fbm(u, v, .12, rg)), 0); field(vol, blend(H, env, islands(u, v, (x-.80)/.40, rg, .006, .06), edge*3), 2); hm = look(H, vol)
    pa = patches(rg, .11, .42, .56); vol.crust(rg, .017, 1.3, lambda P, N: .8*pa(P)*ss(.010, .022, P[:, 2])); vol.crust(rg, .0090, 1.35, lambda P, N: .85*ss(.0, .010, P[:, 2])); V, F, C = solid(vol, rg); ps = [(V, F, C)]
    for x_, y_, m, L, w in ((.0, .01, 34, .150, .023), (-.095, -.045, 20, .105, .018), (.100, -.05, 22, .095, .017), (.055, .095, 16, .085, .015), (-.075, .090, 13, .070, .013), (.155, .040, 10, .050, .011), (-.160, .03, 11, .055, .011), (.03, -.115, 12, .058, .012)): ps += druse(np.array([x_, y_, hm(x_, y_)+.007]), unit(np.array([x_*2.2, y_*2.2, 1.0])), rg, m, L, w, .95, L*.26)
    return ps
BUILD = dict(Growth_WallA=wall_a, Growth_WallB=wall_b, Growth_FloorA=lambda: floor(3.6, 3.2, 31, .115, (1.22, 1.02), 5, .0074, 5, 130), Growth_FloorB=lambda: floor(2.3, 2.1, 47, .050, (.72, .62), 3, .0060, 3, 80), Growth_Corner=corner, Growth_Pipe=lambda: collar(1.7, 71, .045, 34, .36), Growth_PipeShort=lambda: collar(.8, 72, .036, 15, .36),
    Growth_Column=column, Growth_StalA=lambda: ceiling(1.9, 1.2, 91, 62, .92), Growth_StalB=lambda: ceiling(1.1, .8, 97, 34, .44), Growth_Needles=needles)
BUDGET = dict(Growth_Column=440000)

if __name__ == "__main__":
    reset(5); os.makedirs(PREVIEW, exist_ok=True); obs = {}; only = [a.removeprefix("SM_") for a in sys.argv[sys.argv.index("--")+1:]] if "--" in sys.argv else []
    for n, f in BUILD.items():
        if not only or n in only: t = time.time(); V, F, C = merge(f()); print(f"  {n}: {len(F)} quads, volume and mesh {time.time()-t:.0f}s"); obs[n] = out(n, V, F, C, BUDGET.get(n, 340000))
    for k, cam, tgt in (("Growth_WallA", (1.2, -2.2, .5), (0, 0, 0)), ("Growth_Pipe", (.5, -1.3, .1), (0, 0, -.05)), ("Growth_Corner", (1.4, -2.6, 1.3), (0, -.3, .4)), ("Growth_Column", (2.5, -8.5, 2.5), (0, -2, 2)), ("Growth_StalA", (1.0, -2.2, -1.0), (0, 0, -.3)), ("Growth_WallB", (1.2, -3.2, .2), (0, 0, 0)), ("Growth_FloorA", (1.3, -2.3, 1.4), (0, 0, .05)), ("Growth_Needles", (.3, -.75, .4), (0, 0, .04))):
        if k in obs: shot(k, cam, tgt, [obs[k]], fov=50, res=(900, 640), samples=24, floor=False)
