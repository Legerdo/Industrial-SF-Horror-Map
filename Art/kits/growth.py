"""Mineral growth: salt and scale that settled out of leaking hot brine. Every piece is a real solid: a signed distance volume built from flowstone ledges, drip runs,
nodules and veins, meshed with surface nets. Outlines are drawn as strokes and thin out: crust -> film of 2 mm -> dips below the host surface (wall, floor, ceiling, pipe).
Bodies stand 3 cm in front of what the host has on it (rails, conduits, columns: the measured boxes in the REL_ tables), so nothing pokes through.
Vertex colours: R convexity, G ambient occlusion, B rim (0 outline, .35 end of the film, 1 full body), A .5 crust / 0 crystal (kit parts of other files have 1: the material then ignores B)."""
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
def label(n, e):
    """Connected pieces of n points joined by the edges e: hook to the smaller label, then jump."""
    lab = np.arange(n)
    while 1:
        a, b = lab[e[:, 0]], lab[e[:, 1]]; m = a != b
        if not m.any(): return lab
        hi, lo = np.maximum(a, b)[m], np.minimum(a, b)[m]; np.minimum.at(lab, hi, lo)
        while (lab[lab] != lab).any(): lab = lab[lab]
def tidy(vol, V, F, sites):
    """What a player sees of the mesh at a site is the part in front of the relief there. Pieces of it smaller than size metres (bumps that come through a column or a grille like potatoes) go back behind the relief.
    sites: (P -> height in front of the relief, axis, sign, size)."""
    e = edges(F)
    for front, ax, sg, size in sites:
        h = front(V); vis = h > .0004; k = e[vis[e].all(1)]; lab = label(len(V), k); lo, hi = np.full((len(V), 3), 9.0), np.full((len(V), 3), -9.0)
        for a in range(3): np.minimum.at(lo[:, a], lab, V[:, a]); np.maximum.at(hi[:, a], lab, V[:, a])
        small = vis & (np.linalg.norm(hi-lo, axis=1)[lab] < size); V[small, ax] -= sg*(h[small]+.010); print(f"    {len(np.unique(lab[small]))} small pieces pushed behind the host, {int(small.sum())} points")
    return V
def solid(vol, rg, bury=-.02, rough=.0012, wmap=None, wob=1.0, sites=()):
    """Volume -> (vertices, quads, colours): the largest body only, without its buried back."""
    V, F = nets(vol.D, vol.lo, vol.c); h = vol.host(V); F = F[(h > (bury(V) if callable(bury) else bury))[F].any(1)]; lab = label(len(V), edges(F)); size = np.bincount(lab, minlength=len(V)); F = F[lab[F[:, 0]] == size.argmax()]
    u = np.unique(F); m = np.full(len(V), -1); m[u] = np.arange(len(u)); V, F = V[u], m[F]; R_ = vol.rimv if hasattr(vol, "rimv") else lambda P: np.clip(vol.host(P)/.05, 0, 1)
    V = relax(V, F); k = ss(.30, .75, R_(V))[:, None]; V = V+wob*bend(V, rg)*k; N = normals(V, F); V = V+N*((noise3(V, .030, rg)-.5)*2*rough)[:, None]*k; V = tidy(vol, V, F, sites); N = normals(V, F)
    O_ = np.clip(.5-vol.D/(2*vol.c), 0, 1); H = vol.hostgrid() if hasattr(vol, "hostgrid") else None
    if H is not None: O_ = np.maximum(O_, np.clip(.5-H/(2*vol.c), 0, 1))
    ao = np.ones(len(V), np.float32); tip = np.zeros(len(V), np.float32)
    for r, w in ((.014, .60), (.040, .90), (.11, .85)):
        B = boxblur(O_, max(1, round(r/vol.c/1.6))); ao *= 1-w*np.clip((vol.sample(B, V+N*r*.75)-.10)/.55, 0, 1); tip += np.clip((.47-vol.sample(B, V))*(3.2 if r < .1 else 1.6), -.25, .6)
    rim_ = np.clip(R_(V), 0, 1); flat = ss(.6, .2, rim_); ao = ao*(1-flat)+np.maximum(ao, .85)*flat; return wmap(V) if wmap else V, F, np.stack([np.clip(tip, 0, 1), np.clip(ao, .03, 1), rim_, np.full(len(V), .5)], 1)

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
        crust = np.nonzero(C[:, 3] > .25)[0]; vg = ob.vertex_groups.new(name="crust"); vg.add(crust.tolist(), 1.0, 'REPLACE'); m = ob.modifiers.new("d", 'DECIMATE'); m.ratio = budget/len(T3); m.vertex_group = "crust"; bpy.context.view_layer.update()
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
def flood(M, seed):
    """The part of the mask that hangs together with the seed."""
    k = M & seed; q = -1
    while k.sum() != q:
        q = k.sum()
        for _ in range(12): k = grow1(k) & M
    return k
def chamfer(M, c, R):
    """Distance to the outline inside the mask, metres, up to R."""
    d = np.where(M, R, 0).astype(np.float32)
    for _ in range(int(R/c)+1): p = np.pad(d, 1, mode='edge'); d = np.minimum(d, np.minimum(np.minimum.reduce([p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]])+c, np.minimum.reduce([p[:-2, :-2], p[2:, 2:], p[:-2, 2:], p[2:, :-2]])+1.414*c))
    return d
def strokes(u, v, S, k=.07):
    """A form drawn with a soft brush: polylines of (u, v, half width). Metres inside the outline, negative outside."""
    s = np.full(u.shape, -3.0)
    for P in S:
        for (a, b, r), (p, q, t) in zip(P, P[1:]): x = np.clip(((u-a)*(p-a)+(v-b)*(q-b))/max((p-a)**2+(q-b)**2, 1e-9), 0, 1); s = smax(s, r+(t-r)*x-np.hypot(u-a-x*(p-a), v-b-x*(q-b)), k)
    return s
def ragged(u, v, rg, a=.05): return a*(1.5*(fbm(u, v, .26, rg)*2-1)+.8*(fbm(u, v, .075, rg)*2-1)+.45*(fbm(u, v, .026, rg)*2-1))
def runs(u, v, s, rg, n, L=(.10, .45), w=(.010, .028), a0=-math.pi/2, spread=.10, start=.03):
    """Streaks of film that brine left below the body (a0: direction)."""
    i, j = np.nonzero((s > start) & (s < start+.02)); S = []; d = np.array([math.cos(a0), math.sin(a0)]); g = np.gradient(s); 
    out_ = -(g[0][i, j]*d[0]+g[1][i, j]*d[1]) > 0; i, j = i[out_], j[out_]
    for q in (rg.choice(len(i), min(n, len(i)), replace=False) if len(i) else ()):
        p = np.array([u[i[q], j[q]], v[i[q], j[q]]]); l = rg.uniform(*L)*rg.uniform(.4, 1); r = rg.uniform(*w); P = [(*p, r*1.5)]; a = a0+rg.normal(0, spread)
        for t in (.25, .5, .75, 1): a += rg.normal(0, spread*.7); p = p+l*.25*np.array([math.cos(a), math.sin(a)]); P.append((*p, r*(1.15-t)+.003))
        S.append(P)
    return np.maximum(s, strokes(u, v, S, .015)) if S else s
def rim(u, v, c, s, rg, film=(.015, .07), rise=(.06, .16), t_=.0024, hi=1.0, base=0.0, deep=None):
    """Outline of a body from the signed distance s: returns the height limit, the rim value 0..1 and the mask (one piece).
    Below the host outside, a film with some grain for film metres, then the crust gets thicker within rise metres. deep: no film but a round shoulder, for bodies that fill a niche."""
    M = s > 0; M[[0, 1, -2, -1]] = False; M[:, [0, 1, -2, -1]] = False; M = flood(M, s >= s.max()*.75); di, do = chamfer(M, c, .34), chamfer(~M, c, .06); w = film[0]+(film[1]-film[0])*ss(.28, .72, fbm(u, v, .17, rg)); r = rise[0]+(rise[1]-rise[0])*ss(.25, .75, fbm(u, v, .21, rg)); t = np.clip((di-w)/r, 0, 1)
    cap = base+t_*(.45+1.1*fbm(u, v, .020, rg, 2))+.016*ss(0, .4, t)*(.3+1.2*fbm(u, v, .035, rg, 2))+hi*np.clip(t-.12, 0, 1)**1.8; cap = np.where(M, cap-(t_+.008)*(1-ss(0, .016, di)), np.where(do > 1.5*c, np.minimum(base, 0), base)-.008-do); val = .35*np.clip(di/w, 0, 1)+.65*t
    if deep is not None: cap = np.where(deep, np.where(M, -.26+.34*np.sqrt(np.clip(di/.15, 0, 1))+hi*np.clip((di-.10)/.2, 0, 1)**2, -2.0), cap); val = np.where(deep, np.maximum(val, .8), val)
    return cap.astype(np.float32), val.astype(np.float32), M
def relief(u, v, B, n=2):
    """Measured boxes (u0, u1, v0, v1, height) of what stands out of the host. Returns it sharp and as a soft cover."""
    R_ = np.zeros(u.shape)
    for a, b, p, q, h in B: m = (u > a) & (u < b) & (v > p) & (v < q); R_[m] = np.maximum(R_[m], h)
    d = R_.copy()
    for _ in range(n): p = np.pad(d, 1, mode='edge'); d = np.maximum.reduce([d, p[:-2, 1:-1], p[2:, 1:-1], p[1:-1, :-2], p[1:-1, 2:]])
    for ax in (0, 1):
        for _ in range(2): w = [(0, 0)]*2; w[ax] = (n+1, n); q = np.cumsum(np.pad(d, w, mode='edge'), axis=ax); hi, lo = [slice(None)]*2, [slice(None)]*2; hi[ax], lo[ax] = slice(2*n+1, None), slice(None, -2*n-1); d = (q[tuple(hi)]-q[tuple(lo)])/(2*n+1)
    return R_, d
def map2(A, lo, c): return lambda a, b: A[np.clip(((a-lo[0])/c).round().astype(int), 0, A.shape[0]-1), np.clip(((b-lo[1])/c).round().astype(int), 0, A.shape[1]-1)]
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
def look(H, vol): return lambda a, b: max(0.0, float(H[min(max(int((a-vol.lo[0])/vol.c), 0), H.shape[0]-1), min(max(int((b-vol.lo[1])/vol.c), 0), H.shape[1]-1)]))
UVH = lambda a, b, z: np.array([a, b, z])
def nests(V, F, C, rg, n, size, keep, L=(.015, .045), each=(5, 12)):
    """Crystal nests in sheltered, dry places on the finished skin."""
    N = normals(V, F); i = np.nonzero(keep(V, N, C))[0]; ps = []
    for j in (rg.choice(i, min(n, len(i)), replace=False) if len(i) else ()): l = rg.uniform(*L)*size; ps += druse(V[j], N[j], rg, rg.integers(*each), l, l*.34, r=l*.5)
    return ps
down = lambda N, a: ss(-.55, .1, N[:, a])                                        # undersides stay smooth: water runs there

# ------------------------------------------------------------------ assets
def skinned(vol, rg, P2, ax, lift, big, mid, fine, k=1.0):
    """Three sizes of popcorn in patches, about a third of the skin; the rest stays smooth flowstone where water shines. lift(P): height above the host plane."""
    pa, pb = patches(rg, .30, .60, .70), patches(rg, .17, .58, .68); q = lambda f: (lambda P: f(P2(P))); pa, pb = q(pa), q(pb)
    vol.crust(rg, big, 1.35, lambda P, N: .6*k*pa(P)*down(N, ax)*ss(.045, .10, lift(P))); vol.crust(rg, mid, 1.3, lambda P, N: k*np.maximum(pa(P)*.9, .5*pb(P))*down(N, ax)*ss(.018, .05, lift(P))); vol.crust(rg, fine, 1.45, lambda P, N: .85*k*np.maximum(pb(P), pa(P)*.6)*down(N, ax)*ss(.004, .02, lift(P)))
def wallmass(u, v, s, rg, T0, fl, cover, lo, hi):
    """Skin of a wall body: thin at the outline, drapery ribs of two sizes further in, never lower than the cover over what the host carries."""
    U1 = u+.16*(fbm(u, v*.5, .40, rg)-.5)+.03*(fbm(u, v, .12, rg)-.5); body = ss(.02, .22, s); cover = np.where(cover > .012, cover+body*(.050*Flutes(lo, hi, fl[0]*.75, rg)(U1)*fbm(u, v, .3, rg)+.030*(fbm(u, v, .16, rg)-.3)), cover)
    H = T0*ss(0, .12, s)*(.45+1.1*fbm(u, v*.5, .4, rg))+.055*body*Flutes(lo, hi, fl[0], rg)(U1)*(.35+fbm(u, v*.5, .35, rg))+.013*body*Flutes(lo, hi, fl[1], rg)(U1)*ss(.42, .55, fbm(u, v, .3, rg)); return np.where(s > 0, np.maximum(H, cover), -.02)
def outside(u, v, r): dx, dy = np.maximum(r[0]-u, u-r[1]), np.maximum(r[2]-v, v-r[3]); return np.hypot(np.maximum(dx, 0), np.maximum(dy, 0))+np.minimum(np.maximum(dx, dy), 0)
def seep(c, seed_, box, hmax, shape, ledges, sites=(), single=True, hole=None, niche=None, depth=0.0, right=9.0, T0=.034, fl=(.16, .052), veins=8, vl=(.35, .9), streaks=26, sl=(.12, .45), creep=10, pop=(.038, .021, .0115), film=(.015, .07), rise=(.06, .16), nest=20, size=.08, flw=.075):
    """Growth on a wall. shape: strokes; ledges: (lip height, centre, half width, thickness, length, hang); sites: tables of boxes that stand out of the wall, one per place where the mesh is used; hole: rectangle that stays free;
    niche: rectangle where the body fills a recess of the given depth; right: hard limit where a pier hides the edge."""
    rg = np.random.default_rng(seed_); u0, u1, v0, v1 = box; vol = Vol((u0, v0, -.036-depth), (u1, v1, hmax), c, None); u, v = vol.grid(); inn = (lambda p, q: (p > niche[0]) & (p < niche[1]) & (q > niche[2]) & (q < niche[3])) if niche else (lambda p, q: p*0 > 1); dp = inn(u, v) if niche else None
    vol.host = lambda P: P[:, 2]+depth*inn(P[:, 0], P[:, 1]); vol.hostgrid = lambda: vol.ax[2][None, None, :]+(depth*inn(u, v))[:, :, None]; s = strokes(u+.12*(fbm(u, v, .42, rg)-.5), v+.12*(fbm(u, v, .42, rg)-.5), shape)+ragged(u, v, rg)
    if hole: s = np.minimum(s, outside(u, v, hole)+.55*ragged(u, v, rg))
    s = np.minimum(s, right-u); allb = [b for t in sites for b in t]; _, Rc = relief(u, v, allb); base = relief(u, v, allb, 1)[1] if single and allb else 0.0; cover = np.where(Rc > .004, (Rc+.030)*ss(.02, .08, s), 0); cover = np.maximum(cover, base+.004+.026*ss(0, .08, s)) if single and allb else cover
    H = wallmass(u, v, s, rg, T0, fl, cover, u0, u1); field(vol, H, 2, deep=dp); sm = map2(s, vol.lo, c)
    for v_, uc, hw, T_, L, hang in ledges: ledge(vol, u, v, ss(.03, .16, s), rg, v_, uc, hw, T_, L, Flutes(u0, u1, flw, rg), hang=hang, deep=dp)
    hm = look(H, vol); I = np.stack(np.nonzero((s > .05) & (s < .20)), 1)
    for k in range(veins): p = vol.lo[:2]+I[rg.integers(len(I))]*c; vein(vol, rg, p, -math.pi/2+rg.normal(0, .2), rg.uniform(*vl), rg.uniform(.016, .032), hm, pull=-math.pi/2, to3=UVH, lim=lambda p: sm(p[0], p[1]) > .03, wave=.012, turn=.06, fork=.012)
    skinned(vol, rg, lambda P: P, 1, lambda P: P[:, 2], *pop); s2 = runs(u, v, s, rg, streaks, sl); s2 = np.maximum(runs(u, v, s, rg, creep, (.06, .24), (.008, .016), 0, .35), runs(u, v, s2, rg, creep, (.06, .24), (.008, .016), math.pi, .35))
    if hole: s2 = np.minimum(s2, outside(u, v, hole)+.02)
    cap, val, M = rim(u, v, c, np.minimum(s2, right-u), rg, film, rise, base=base, deep=dp); fill = map2(grow1(grow1(M)), vol.lo, c); vol.host = lambda P: P[:, 2]+depth*(inn(P[:, 0], P[:, 1]) & fill(P[:, 0], P[:, 1])); np.maximum(vol.D, ((vol.ax[2][None, None, :]-cap[:, :, None])/slope(cap, c)[:, :, None]).astype(np.float32), out=vol.D); vm = map2(val, vol.lo, c); vol.rimv = lambda P: vm(P[:, 0], P[:, 1])
    fr = [(lambda P, m=map2(relief(u, v, t)[0], vol.lo, c): P[:, 2]-m(P[:, 0], P[:, 1]), 2, 1, size) for t in sites]
    V, F, C = solid(vol, rg, bury=-.024, sites=fr); V = np.stack([V[:, 0], -V[:, 2], V[:, 1]], 1); return [(V, F, C)]+nests(V, F, C, rg, nest, .8, lambda V, N, C: (C[:, 1] > .35) & (C[:, 1] < .75) & (C[:, 2] > .9) & (V[:, 1] < -.03) & (N[:, 2] > -.2))
# What stands out of the walls where a piece is placed (metres in the mesh's own axes: u right, v up), measured from the placed meshes
REL_WELL = ((-1.2, 1.2, .59, .765, .088),); REL_LABSTAIR = ((-1.2, 1.2, .51, .665, .078), (-1.2, 1.2, .975, 1.11, .044))
REL_HALL = ((-.440, -.408, -.53, .44, .037), (-.360, -.328, -.53, .50, .037), (-.280, -.248, -.53, .54, .037), (-1.4, -.44, .435, .465, .037), (-1.4, -.36, .50, .53, .037), (-1.4, -.28, .56, .59, .037), (-.500, -.156, -1.055, -.53, .100), (.27, .52, -.26, .0, .016), (.34, .45, -.27, -.07, .034), (-.96, .88, -2.2, -1.57, .118), (-.96, .88, -1.57, -1.52, .05), (.88, .97, -2.2, .7, .004))
REL_LABW = ((-1.2, 1.2, .985, 1.068, .119), (-1.2, 1.2, .14, .985, .021), (-1.2, 1.2, -.1, .14, .030), (-.07, .84, .21, .885, .037), (.09, .45, 1.155, 1.255, .016), (.28, .76, 1.73, 2.30, .010))
REL_LABE = ((-1.9, 1.9, .985, 1.068, .119), (-1.9, 1.9, .14, .985, .021), (-1.9, 1.9, .03, .14, .030), (-1.9, 1.9, -.2, .03, .10), (-1.68, -.75, .21, .885, .037), (-.675, -.505, .23, 2.8, .103), (-.69, -.50, -.2, .235, .142), (-.50, .23, .25, .97, .030))
REL_LABS = ((-1.6, 1.6, .985, 1.068, .119), (-1.6, 1.6, .14, .985, .022), (-1.6, 1.6, .03, .14, .030), (-1.6, 1.6, -.2, .03, .10), (-.985, -.065, .21, .875, .039), (.005, .180, .24, 1.9, .103), (-.005, .195, -.2, .245, .142), (.22, .85, .25, .97, .030))
def wall_a():
    """Hall wall beside the pipe niche: brine from the conduit bend, three tongues down to the plinth and the floor. The control box in it is crusted along its top and right edge only."""
    return seep(.0064, 11, (-1.06, 1.02, -2.02, .92), .30, [[(.05, .62, .09), (.0, .35, .30), (.12, -.05, .44), (.14, -.45, .40), (.04, -.85, .24), (.0, -1.25, .13), (.02, -1.95, .15)], [(-.25, .32, .22), (-.50, -.10, .21), (-.66, -.60, .14), (-.72, -1.10, .09), (-.72, -1.95, .11)], [(.40, .10, .25), (.64, -.35, .17), (.68, -.90, .11), (.62, -1.40, .08), (.64, -1.95, .13)], [(-.40, .47, .10), (-.80, .53, .05)]],
        ((.30, -.05, .42, .105, .15, .20), (-.02, .10, .56, .150, .19, .26), (-.36, .18, .50, .170, .20, .30), (-.72, .30, .34, .125, .20, .34), (-.42, -.62, .20, .095, .18, .22), (-1.12, .02, .16, .080, .20, .22), (-1.46, .0, .22, .165, .16, .12), (-1.46, .64, .17, .155, .16, .10)), (REL_HALL,), hole=(-.53, -.215, -1.12, -.665), veins=10)
def wall_b():
    """Stairwells: a seep that hangs on the cable tray and the conduits and wraps them completely."""
    return seep(.0060, 23, (-1.0, 1.0, -1.80, 1.56), .30, [[(-.16, 1.34, .05), (-.14, 1.04, .22), (-.15, .70, .36), (-.22, .20, .27), (-.27, -.35, .19), (-.30, -.95, .12), (-.31, -1.52, .03)], [(.22, 1.02, .15), (.28, .66, .30), (.30, .28, .18), (.33, -.10, .10), (.34, -.50, .05), (.345, -.85, .012)], [(.50, .66, .16), (.63, .35, .07), (.65, .02, .015)], [(.0, .30, .20), (.05, -.10, .13), (.07, -.60, .07), (.08, -1.10, .012)], [(-.46, .68, .14), (-.57, .42, .06), (-.59, .12, .012)]],
        ((.96, -.05, .40, .110, .15, .24), (.45, .03, .66, .165, .22, .46), (.05, -.12, .42, .130, .20, .44), (-.40, -.22, .26, .110, .20, .45), (-.86, -.29, .16, .080, .18, .36)), (REL_WELL, REL_LABSTAIR), single=False, veins=12, vl=(.6, 1.3))
def wall_lab():
    """Quarantine east wall: comes out of the cable trough under the ceiling panel, runs over the handrail and the return air grille. Origin on the floor."""
    return seep(.0060, 29, (-.92, .92, -.12, 2.86), .30, [[(-.46, 2.70, .09), (.50, 2.70, .10)], [(-.05, 2.68, .28), (-.10, 2.20, .38), (-.02, 1.70, .34), (.06, 1.25, .23), (.10, .90, .14), (.16, .50, .08), (.17, .12, .03)], [(-.30, 2.10, .19), (-.42, 1.70, .10), (-.46, 1.30, .035)], [(.30, 2.40, .19), (.46, 2.0, .10), (.50, 1.55, .03)]],
        ((2.34, -.05, .50, .100, .15, .22), (1.90, -.08, .44, .140, .20, .32), (1.44, .0, .34, .130, .20, .34), (.93, .08, .25, .180, .17, .30), (.52, .15, .12, .085, .14, .16)), (REL_LABW,), niche=(-2, 2, 2.625, 2.79), depth=.16, veins=9, streaks=34, sl=(.15, .55), creep=16)
def wall_spine():
    """Spine: frozen cascade in the narrow bay between the hatch jamb and the pier. The pier hides its right edge. Origin on the floor, wall plane = face of the jamb."""
    return seep(.0056, 37, (-.46, .30, -.16, 2.52), .20, [[(.02, 2.42, .16), (.0, 1.70, .20), (.02, 1.10, .20), (.02, .50, .20), (.0, -.10, .26)], [(-.10, 1.90, .12), (-.24, 1.60, .07), (-.27, 1.10, .03)], [(-.10, .80, .12), (-.24, .50, .08), (-.27, -.10, .08)]],
        ((1.98, .02, .26, .060, .12, .20), (1.50, .0, .28, .085, .15, .26), (1.02, .03, .28, .095, .15, .24), (.55, .0, .30, .110, .16, .20), (.18, -.02, .34, .150, .14, .08)), ((( -.6, -.15, -.2, .12, .10),),), niche=(-.15, .4, -.3, 2.6), depth=.17, right=.222, veins=5, streaks=10, creep=8, pop=(.030, .018, .0105), nest=8)
def terraces(u, v, x, rg, T_, n, dam=.010):
    """Rimstone: pools that step down outwards, each with a raised scalloped lip. x: 0 centre .. 1 rim."""
    q = np.clip(x-.10*cells(u, v, .20, 1.1, rg)-.05*cells(u, v, .075, 1.1, rg)+.10*(fbm(u, v, .35, rg)-.5)+.08, 0, .999)*n; i = np.floor(q); f = q-i; return T_*(1-(i+ss(.70, 1, f))/n)+dam*np.exp(-((f-.66)/.09)**2)*(x < 1)-dam*.5*ss(.75, .2, f)
def fingers(u, v, s, rg, n, L=(.08, .34), w=(.02, .05)):
    """Trickles that ran away from a puddle in all directions."""
    i, j = np.nonzero((s > .02) & (s < .02+1.5*abs(u[1, 0]-u[0, 0]))); g = np.gradient(s); S = []
    for q in rg.choice(len(i), n, replace=False):
        a = math.atan2(-g[1][i[q], j[q]], -g[0][i[q], j[q]]); p = np.array([u[i[q], j[q]], v[i[q], j[q]]]); l = rg.uniform(*L); r = rg.uniform(*w); P = [(*p, r*1.6)]
        for t in (.34, .67, 1): a += rg.normal(0, .35); p = p+l*.33*np.array([math.cos(a), math.sin(a)]); P.append((*p, r*(1.25-t)))
        S.append(P)
    return smax(s, strokes(u, v, S, .03), .05)
FLOOR = .020                                                                     # the floor lies this high above the origin: place the patches at floor height - FLOOR*scale
def floor(w, h, seed_, T_, ax, n, c, peak):
    """Salt pan around a drip: rimstone steps, popcorn mounds; the crust thins to a film with trickles that sinks into the floor."""
    rg = np.random.default_rng(seed_); vol = Vol((-w/2, -h/2, -.036), (w/2, h/2, .26), c, lambda P: P[:, 2]); vol.hostgrid = lambda: vol.ax[2][None, None, :]; u, v = vol.grid(); x = np.sqrt(((u+(fbm(u, v, .55, rg)-.5)*w*.34)/ax[0])**2+((v+(fbm(u, v, .55, rg)-.5)*h*.34)/ax[1])**2); m = min(ax)
    edge = np.minimum(w/2-np.abs(u), h/2-np.abs(v))-.05-.12*fbm(u, v, .3, rg); s = np.minimum(fingers(u, v, (1.06-x)*m+ragged(u, v, rg, .055), rg, 16 if w > 3 else 11), edge); body = ss(.03, .30, s); H = np.where(s > 0, .010*ss(0, .1, s)+terraces(u, v, x, rg, T_, n)*body+.018*body*(fbm(u, v, .2, rg)-.5), -.02)
    for k in range(peak): p = rg.normal(0, .24, 2)*ax; H = np.maximum(H, (T_*rg.uniform(.9, 1.5)+.02)*np.exp(-(((u-p[0])**2+(v-p[1])**2)/rg.uniform(.07, .17)**2))**.8*(s > 0))
    field(vol, H, 2); skinned(vol, rg, lambda P: P, 2, lambda P: P[:, 2], .038, .021, .0118, 1.1); cap, val, _ = rim(u, v, c, s, rg, (.035, .13), (.14, .34), .0022, .22); np.maximum(vol.D, ((vol.ax[2][None, None, :]-cap[:, :, None])/slope(cap, c)[:, :, None]).astype(np.float32), out=vol.D); vm = map2(val, vol.lo, c); vol.rimv = lambda P: vm(P[:, 0], P[:, 1])
    V, F, C = solid(vol, rg, sites=((lambda P: P[:, 2], 2, 1, .06),)); V[:, 2] += FLOOR; return [(V, F, C)]+nests(V, F, C, rg, 26 if w > 3 else 12, .9, lambda V, N, C: (C[:, 1] > .45) & (C[:, 1] < .85) & (C[:, 2] > .9) & (V[:, 2] > .035) & (N[:, 2] > .3))
def colony(c, seed_, half, d, top, wall, ground, ledges, Tf=.19, steps=5, sites=(), niche=None, alldeep=False, veins=0, streaks=22, creep=10, nest=30, T0=.034):
    """Frozen cascade: flowstone comes down the wall in shelves and spreads over the floor in rimstone steps. Wall plane y = 0, floor z = 0.
    niche: rectangle on the wall where the body fills a recess 31 cm deep; alldeep: it does so everywhere above 7 cm."""
    rg = np.random.default_rng(seed_); dig = .31 if niche or alldeep else 0.0; vol = Vol((-half, -d, -.10), (half, .036+dig*.9, top), c, None); inn = (lambda p, q: q > .07) if alldeep else (lambda p, q: (p > niche[0]) & (p < niche[1]) & (q > niche[2]) & (q < niche[3])) if niche else (lambda p, q: p*0 > 1); u, v = vol.grid(0, 2); dp = inn(u, v)
    vol.host = lambda P: np.minimum(-P[:, 1]+dig*inn(P[:, 0], P[:, 2]), P[:, 2]); vol.hostgrid = lambda: np.minimum(-vol.ax[1][None, :, None]+(dig*dp)[:, None, :], vol.ax[2][None, None, :]); s = strokes(u+.14*(fbm(u, v, .42, rg)-.5), v+.14*(fbm(u, v, .42, rg)-.5), wall)+ragged(u, v, rg)
    allb = [b for t in sites for b in t]; _, Rc = relief(u, v, allb); single = len(sites) == 1; base = relief(u, v, allb, 1)[1] if single else 0.0; cover = np.where(Rc > .004, (Rc+.030)*ss(.02, .08, s), 0); cover = np.maximum(cover, base+.004+.026*ss(0, .08, s)) if single else cover
    H = wallmass(u, v, s, rg, T0, (.16, .055), cover, -half, half); field(vol, H, 1, sign=-1, deep=dp); a, y = vol.grid(0, 1); q = -y; sf = strokes(a+.16*(fbm(a, y, .45, rg)-.5), q+.16*(fbm(a, y, .45, rg)-.5), ground)+ragged(a, y, rg, .055); sf = fingers(a, q, sf, rg, 14); j = int(np.argmax(q[0] < .03)); sf[:, j:] = sf[:, j-1:j]; xf = 1-np.clip(sf/max(sf.max()*.9, .1), 0, 1)
    Hf = np.where(sf > 0, .010+terraces(a, y, xf, rg, Tf, steps, .012)*ss(.02, .26, sf)*(1-.5*ss(0, .6, q)), -.02); field(vol, Hf, 2, k=.10); sm = map2(s, (vol.lo[0], vol.lo[2]), c)
    for v_, uc, hw, T_, L, hang in ledges: ledge(vol, u, v, ss(.03, .16, s), rg, v_, uc, hw, T_, L, Flutes(-half, half, .080, rg), hang=hang, hax=1, hs_=-1, k=.06, deep=dp)
    if veins:
        hm = look(H, type("G", (), dict(lo=(vol.lo[0], vol.lo[2]), c=c))); I = np.stack(np.nonzero((s > .05) & (s < .20) & (v > .25)), 1)
        for k in range(veins): p = np.array([vol.lo[0], vol.lo[2]])+I[rg.integers(len(I))]*c; vein(vol, rg, p, -math.pi/2+rg.normal(0, .2), rg.uniform(.3, .8), rg.uniform(.016, .030), hm, pull=-math.pi/2, to3=lambda a, b, z: np.array([a, -z, b]), lim=lambda p: sm(p[0], p[1]) > .03, wave=.012, turn=.06, fork=.012)
    M_ = np.array([[1, 0], [.35, 1], [0, 1]]); skinned(vol, rg, lambda P: P@M_, 2, lambda P: np.minimum(np.maximum(-P[:, 1], 0)+.31*inn(P[:, 0], P[:, 2]), P[:, 2]), .042, .023, .0125); s2 = runs(u, v, s, rg, streaks, (.10, .4)); s2 = np.maximum(runs(u, v, s, rg, creep, (.08, .30), (.008, .016), 0, .35), runs(u, v, s2, rg, creep, (.08, .30), (.008, .016), math.pi, .35))
    cw, vw, M = rim(u, v, c, s2, rg, base=base, deep=dp if dig else None); fill = map2(grow1(grow1(M)), (vol.lo[0], vol.lo[2]), c); vol.host = lambda P: np.minimum(-P[:, 1]+dig*(inn(P[:, 0], P[:, 2]) & fill(P[:, 0], P[:, 2])), P[:, 2]); cf, vf, _ = rim(a, q, c, sf, rg, (.03, .11), (.12, .30), .0022, .35); dW = ((-vol.ax[1][None, :, None]-cw[:, None, :])/slope(cw, c)[:, None, :]).astype(np.float32); dF = ((vol.ax[2][None, None, :]-cf[:, :, None])/slope(cf, c)[:, :, None]).astype(np.float32); np.maximum(vol.D, np.minimum(dW, dF), out=vol.D)
    mw, mf = map2(vw, (vol.lo[0], vol.lo[2]), c), map2(vf, (vol.lo[0], vol.lo[1]), c); vol.rimv = lambda P: (lambda k: mw(P[:, 0], P[:, 2])*(1-k)+mf(P[:, 0], P[:, 1])*k)(ss(.10, .05, P[:, 2])*ss(.04, .09, -P[:, 1]))
    fr = [(lambda P, m=map2(relief(u, v, t)[0], (vol.lo[0], vol.lo[2]), c): np.where(P[:, 2] < .05, np.minimum(-P[:, 1], P[:, 2]), -P[:, 1]-m(P[:, 0], P[:, 2])+.31*inn(P[:, 0], P[:, 2])), 1, -1, .09) for t in sites]
    V, F, C = solid(vol, rg, bury=-.024, sites=fr); return [(V, F, C)]+nests(V, F, C, rg, nest, 1.0, lambda V, N, C: (C[:, 1] > .35) & (C[:, 1] < .75) & (C[:, 2] > .9) & (vol.host(V) > .04) & (N[:, 2] > -.2))
def corner(): return colony(.0068, 61, 1.30, 1.20, 1.37, [[(.02, 1.02, .08), (.0, .85, .30), (.02, .50, .60), (.0, .10, .80), (.0, -.10, .84)], [(.30, .68, .20), (.52, .86, .05)]], [[(.0, -.05, .85), (.0, .35, .62), (.05, .62, .32)], [(-.60, .0, .38), (-.75, .30, .18)], [(.60, .0, .38), (.80, .25, .18)]],
    ((1.00, -.10, .42, .100, .15, .20), (.74, .16, .56, .160, .18, .24), (.47, -.18, .66, .230, .19, .24), (.24, .10, .78, .310, .18, .16)), alldeep=True)
def lab_east():
    """Quarantine, beside the broken tank: fills the lower shelves, swallows the drawers and the foot of the column, creeps along the handrail and over the air grille."""
    return colony(.0072, 67, 1.42, 1.16, 2.06, [[(.04, 1.84, .08), (.02, 1.55, .24), (.05, 1.20, .42), (.05, .80, .50), (.0, .35, .62), (.0, -.10, .72)], [(-.20, .90, .28), (-.58, .82, .20), (-.66, .45, .25), (-.72, -.10, .30)], [(-.45, .90, .18), (-.59, 1.25, .10), (-.60, 1.66, .035)], [(-.80, .50, .17), (-1.05, .62, .08), (-1.28, .70, .025)], [(.40, .70, .25), (.72, .50, .15), (.86, .05, .17)], [(-.70, 1.03, .06), (-1.15, 1.03, .03)]], [[(.0, -.05, .55), (.05, .35, .50), (.0, .62, .30)], [(-.60, .0, .40), (-.66, .35, .28)], [(.60, .0, .32), (.76, .30, .20)]],
        ((1.44, .02, .34, .090, .16, .20), (1.09, -.02, .48, .150, .18, .22), (.80, -.12, .64, .195, .19, .26), (.50, .02, .74, .250, .19, .24), (.24, -.05, .88, .310, .18, .14), (.74, -.60, .24, .185, .20, .24)), Tf=.15, sites=(REL_LABE,), niche=(-.42, .85, 1.165, 2.49), veins=7, streaks=26, creep=16)
def lab_south():
    """Quarantine, behind the tanks: low colony round the column between the air grille and the drawers."""
    return colony(.0066, 71, 1.16, .92, 1.80, [[(-.12, .84, .20), (-.15, .55, .42), (-.12, .20, .58), (-.10, -.10, .66)], [(.02, .78, .18), (.09, 1.20, .09), (.10, 1.58, .03)], [(-.50, .50, .20), (-.78, .30, .13), (-.86, -.10, .15)], [(.20, .50, .22), (.50, .25, .18), (.62, -.10, .19)], [(-.10, 1.03, .05), (-.62, 1.03, .025)]], [[(-.10, -.05, .55), (-.12, .35, .40)], [(.45, .0, .24), (.55, .28, .13)], [(-.66, .0, .26), (-.70, .25, .15)]],
        ((.75, -.08, .42, .155, .16, .22), (.47, -.14, .56, .205, .18, .22), (.22, -.10, .70, .270, .17, .14)), Tf=.12, steps=4, sites=(REL_LABS,), veins=5, streaks=16, nest=22)
def collar(L, seed_, T_, teeth, Lt, c=.0052, r0=.108):
    """Scale ring around a leaking flange or pipe: lumpy sleeve, heavier below, a fringe of stalactites, ends that thin out on the pipe."""
    rg = np.random.default_rng(seed_); vol = Vol((-L/2, -.30, -r0-Lt-.10), (L/2, .30, r0+.16), c, lambda P: np.hypot(P[:, 1], P[:, 2])-r0); X, Y, Z = (a.astype(np.float32) for a in np.meshgrid(*vol.ax, indexing='ij', sparse=True)); r = np.hypot(Y, Z); vol.hostgrid = lambda: r-r0; vol.rimv = lambda P: np.clip(vol.host(P)/.030, 0, 1); th = np.linspace(-math.pi, math.pi, 241); xx, tt = np.meshgrid(vol.ax[0], th, indexing='ij'); under = .5-.5*np.cos(tt)
    n = lambda s, rg: .5*(fbm(xx, np.cos(tt)*r0*1.6, s, rg)+fbm(xx, np.sin(tt)*r0*1.6, s, rg)); q = np.abs(xx)/(L/2)+.55*(n(.22, rg)-.5)*2; env = np.clip(1.0-q, 0, 1); ribs = Flutes(-L, L, .075, rg)(xx+.05*(n(.2, rg)-.5)); H = np.where(env > 0, T_*ss(0, .5, env)*(.45+.8*n(.25, rg))*(.55+.75*under)+.022*ribs*under**2*ss(.05, .3, env)+.040*env*under**3+.0022*ss(0, .03, env), -.02); H = np.where(np.abs(xx) > L/2-.06, np.minimum(H, -.03), H)
    ti = (np.arctan2(Y, Z)+math.pi)/(2*math.pi)*240; j = np.clip(ti.astype(int), 0, 239); f = ti-j
    for i in range(vol.n[0]): h_ = H[i][j[0]]*(1-f[0])+H[i][j[0]+1]*f[0]; vol.D[i] = (r[0]-r0-h_)*.85
    for k in range(teeth): x = rg.normal(0, L*.19); a = rg.normal(0, .42); l = Lt*rg.uniform(.10, 1)**1.7*max(0, 1-(abs(x)/(L*.5))**2)+.03; drip(vol, (x, math.sin(a)*(r0+.012), -math.cos(a)*(r0+.012)), (0, 0, -1), l, .009+l*.055, rg, root=.018)
    pa, pb = patches(rg, .22, .46, .58, (0, 1)), patches(rg, .13, .48, .58, (0, 1)); hh = vol.host; vol.crust(rg, .030, 1.3, lambda P, N: .8*pa(P)*down(N, 2)*ss(.008, .03, hh(P))*ss(.085, .055, hh(P))); vol.crust(rg, .017, 1.25, lambda P, N: np.maximum(pa(P), .8*pb(P))*down(N, 2)*ss(.004, .02, hh(P))*ss(.090, .060, hh(P))); vol.crust(rg, .0100, 1.45, lambda P, N: .9*np.maximum(pb(P), pa(P)*.6)*down(N, 2)*ss(0, .012, hh(P))*ss(.12, .07, hh(P)))
    V, F, C = solid(vol, rg, bury=-.012); return [(V, F, C)]+nests(V, F, C, rg, 12 if L > 1 else 6, .7, lambda V, N, C: (C[:, 1] > .4) & (C[:, 1] < .8) & (hh(V) > .02) & (N[:, 2] > -.1))
SKIRT = ((-.6, 2.97), (-.10, 2.97), (.02, 2.80), (.2, 2.66), (.45, 2.66), (2.2, 2.25), (2.34, 2.25), (2.385, 2.435), (2.675, 2.435), (2.74, 2.30), (2.90, 2.22), (3.25, 2.22), (3.52, 2.50), (4.15, 2.53), (5.3, 2.53))    # radius of the separator skirt over height with the whole girdle at 2.4 .. 2.67
def column(c=.0130, seed_=83, span=2.5, h=5.2):
    """Landmark: brine that ran down the separator skirt for years. Tiers of flowstone like bells, curtains and stalactites hanging from their rims, organ pipe ribs between, a flared foot with rimstone steps that goes on to 0.5 m below the origin, under the pool surface."""
    rg = np.random.default_rng(seed_); r0 = 2.62; W = span/2*r0; base = 2.18; vol = Vol((-W, -.50, 0), (W, h, 1.02), c, None); u, z = vol.grid(); sk = np.array(SKIRT).T; Hs = (np.interp(vol.ax[1], *sk)-base).astype(np.float32)[None, :]; vol.host = lambda P: P[:, 2]+base-np.interp(P[:, 1], *sk); vol.hostgrid = lambda: vol.ax[2][None, None, :]-Hs[:, :, None]; hh = vol.host
    U1 = u+.34*(fbm(u, z*.35, .8, rg)-.5)+.06*(fbm(u, z, .22, rg)-.5); reach = 3.10+1.05*np.clip(fbm(u, u*0+3, 1.1, rg)*2-.55, 0, 1)-1.9*(np.abs(u)/W)**3+(.24*line(u[:, 0], .36, rg)+.12*line(u[:, 0], .13, rg))[:, None]; sid = (1.0-(np.abs(U1)/W)**3)*3; s_ = np.minimum(reach-z, W-.10-np.abs(u)-.10*fbm(u, z, .5, rg))+ragged(u, z, rg, .09); env = np.clip(np.minimum((reach-z)/1.3, sid)+.5*(fbm(u, z*.5, .5, rg)-.5), 0, 1); flow = ss(.05, .5, env)*ss(0, .25, s_)
    H = np.where(s_ > 0, .03*ss(0, .2, s_)*(.4+fbm(u, z*.4, .7, rg))+.085*flow*Flutes(-W, W, .30, rg)(U1)*(.25+fbm(u, z*.4, .6, rg))+.030*flow*Flutes(-W, W, .105, rg)(U1)*ss(.42, .56, fbm(u, z, .5, rg))+.045*ss(2.30, 2.42, z)*ss(2.80, 2.66, z)*ss(.05, .25, s_), -.05); field(vol, H+Hs, 2)
    for v0, uc, hw, T_, L, hang in ((3.30, .95, .50, .20, .18, .55), (2.95, -.75, .72, .28, .20, .75), (2.33, .0, 4.2, .40, .24, .70), (1.90, -1.00, .95, .40, .22, .95), (1.42, .80, 1.15, .46, .22, .80), (.98, -.60, 1.55, .50, .22, .60), (.56, .55, 2.10, .52, .22, .36)): ledge(vol, u, z, ss(.02, .42, env)*ss(.02, .25, s_), rg, v0, uc, hw, T_, L, Flutes(-W, W, .115, rg), hang=hang, k=.07, wob=.16, scallop=.09, hoff=Hs, rmax=.075)
    hm0 = look(np.maximum(H, 0)+Hs, vol); sc_ = map2(s_, vol.lo, c); lim = lambda p: sc_(p[0], p[1]) > .06
    for k in range(7): a = rg.uniform(-1.9, 1.9); vein(vol, rg, (a, 2.0+rg.uniform(0, .7)), math.pi/2+rg.normal(0, .25), rg.uniform(.8, 2.0), rg.uniform(.034, .056), hm0, st=.04, pull=math.pi/2, to3=UVH, lim=lim, wave=.02, fork=.03)
    f = np.clip(1-z/.42, 0, 1); foot = (.32+.10*line(u[:, 0], .5, rg)[:, None])*np.clip((1-(np.abs(u)/W)**4)*2, 0, 1); T4 = terraces(u*.6, z*1.2, z/.45, rg, 1.0, 4, .05); field(vol, np.where(f > 0, foot*np.clip(T4, 0, 1.1)*(1-.50*ss(-.02, .10, -z)-.22*ss(.10, .5, -z))+.07*ss(0, .20, -z)*(Flutes(-W, W, .16, rg)(U1)-.4), -.15)+Hs, 2, k=.10)
    skinned(vol, rg, lambda P: P*.55, 1, lambda P: hh(P)*.5, .078, .044, .024); cap, val, _ = rim(u, z, c, np.where(z < .3, np.maximum(s_, np.minimum(W-.10-np.abs(u), .3)), runs(u, z, s_, rg, 14, (.10, .30), (.02, .04), math.pi/2)), rg, (.04, .13), (.14, .34), .004, 1.3, Hs); np.maximum(vol.D, ((vol.ax[2][None, None, :]-cap[:, :, None])/slope(cap, c)[:, :, None]).astype(np.float32), out=vol.D); vm = map2(val, vol.lo, c); vol.rimv = lambda P: vm(P[:, 0], P[:, 1])
    M = lambda V: (lambda A, R_: np.stack([np.sin(A)*R_, -np.cos(A)*R_, V[:, 1]], 1))(V[:, 0]/r0, base+V[:, 2]); V, F, C = solid(vol, rg, bury=-.05, rough=.0022, wob=1.6); V = M(V); return [(V, F, C)]+nests(V, F, C, rg, 46, 2.0, lambda V, N, C: (C[:, 1] > .35) & (C[:, 1] < .75) & (V[:, 2] < 2.6) & (N[:, 2] > -.2) & (C[:, 2] > .8))
def ceiling(w, d, seed_, n, Lm, c=.0058):
    """Ceiling seep: a lumpy crust with stalactites whose flared roots are one body with it. Closed on top, 8 cm above the ceiling line."""
    rg = np.random.default_rng(seed_); vol = Vol((-w/2, -d/2, -.095), (w/2, d/2, Lm+.12), c, lambda P: P[:, 2]); vol.hostgrid = lambda: vol.ax[2][None, None, :]; u, v = vol.grid(); x = np.sqrt(((u+(fbm(u, v, .35, rg)-.5)*w*.30)/(w*.37))**2+((v+(fbm(u, v, .35, rg)-.5)*d*.30)/(d*.37))**2); env = np.clip(1.03-x, 0, 1); H = np.where(env > 0, .012+.050*env**.7*(.4+fbm(u, v, .22, rg))+.022*env*cells(u, v, .10, 1.2, rg), 0); so = np.minimum((1.10-x)*d*.37+ragged(u, v, rg, .045), np.minimum(w/2-np.abs(u), d/2-np.abs(v))-.02-.08*fbm(u, v, .2, rg)); H = np.where(so > 0, H*ss(0, .12, so)+.004, -.02); field(vol, H, 2); hm = look(H, vol); P = []
    for k in range(n*6):
        q = rg.normal(0, .19, 2)*(w, d); s_ = 1-math.hypot(q[0]/(w*.42), q[1]/(d*.42))**1.6
        if s_ < .08 or len(P) >= n: continue
        l = Lm*(rg.uniform(.05, 1)**1.8)*s_+.035; r = .010+l*rg.uniform(.040, .062)
        if any(math.hypot(q[0]-a, q[1]-b) < (r+t)*1.15 for a, b, t in P): continue
        P.append((*q, r)); drip(vol, (*q, -.05), (0, 0, 1), l+.05+hm(*q), r, rg, root=.022+r*1.1, k=.030, flare=.055)
    for k in range(max(3, n//9)):                                                # curtains: rows of drips joined by a thin sheet
        q = rg.normal(0, .15, 2)*(w, d); a = rg.uniform(0, math.pi); m = rg.integers(5, 10); l0 = Lm*rg.uniform(.15, .38)
        for i in range(m): p = q+np.array([math.cos(a+i*.10), math.sin(a+i*.10)])*i*.021; l = l0*(.55+.45*math.sin(math.pi*(i+.7)/m))*rg.uniform(.75, 1.1); (abs(p[0]) < w*.4 and abs(p[1]) < d*.4) and drip(vol, (*p, -.05), (0, 0, 1), l+.05+hm(*p), .0125, rg, root=.012, k=.020)
    g = lambda P: ss(.095, .045, P[:, 2]); pa, pb = patches(rg, .22, .52, .64), patches(rg, .13, .54, .64); vol.crust(rg, .030, 1.3, lambda P, N: .6*pa(P)*g(P)*ss(.008, .03, P[:, 2])); vol.crust(rg, .0165, 1.3, lambda P, N: np.maximum(pa(P), .6*pb(P))*g(P)*ss(0, .02, P[:, 2])); vol.crust(rg, .0105, 1.5, lambda P, N: .7*np.maximum(pb(P), pa(P)*.6)*g(P))
    cap, val, _ = rim(u, v, c, so, rg, (.015, .06), (.05, .12), .0024, 2.0); np.maximum(vol.D, ((vol.ax[2][None, None, :]-cap[:, :, None])/slope(cap, c)[:, :, None]).astype(np.float32), out=vol.D); vm = map2(val, vol.lo, c); vol.rimv = lambda P: np.where(P[:, 2] > .05, 1, vm(P[:, 0], P[:, 1]))
    np.maximum(vol.D, -(vol.ax[2][None, None, :]+.080), out=vol.D); V, F, C = solid(vol, rg, bury=-9, wob=.45); V = V*(1, 1, -1); return [(V, F[:, ::-1], C)]
def needles(c=.0045, seed_=103):
    """Selenite nests: short stout prisms that radiate from a crust pad."""
    rg = np.random.default_rng(seed_); vol = Vol((-.35, -.30, -.036), (.35, .30, .09), c, lambda P: P[:, 2]); vol.hostgrid = lambda: vol.ax[2][None, None, :]; u, v = vol.grid(); x = np.sqrt(((u+(fbm(u, v, .2, rg)-.5)*.20)/.190)**2+((v+(fbm(u, v, .2, rg)-.5)*.20)/.160)**2); env = np.clip(1-x, 0, 1); s_ = fingers(u, v, (1.25-x)*.16+ragged(u, v, rg, .018), rg, 9, (.03, .09), (.006, .014)); H = np.where(s_ > 0, .003+.026*env**.9*(.5+.9*fbm(u, v, .12, rg)), -.02); field(vol, H, 2); hm = look(H, vol)
    pa = patches(rg, .11, .42, .56); vol.crust(rg, .015, 1.3, lambda P, N: .8*pa(P)*ss(.010, .022, P[:, 2])); vol.crust(rg, .0085, 1.35, lambda P, N: .8*pa(P)*ss(.004, .014, P[:, 2])); cap, val, _ = rim(u, v, c, s_, rg, (.012, .040), (.03, .08), .0022); np.maximum(vol.D, ((vol.ax[2][None, None, :]-cap[:, :, None])/slope(cap, c)[:, :, None]).astype(np.float32), out=vol.D); vm = map2(val, vol.lo, c); vol.rimv = lambda P: vm(P[:, 0], P[:, 1]); V, F, C = solid(vol, rg); ps = [(V, F, C)]
    for x_, y_, m, L, w in ((.0, .01, 34, .150, .023), (-.095, -.045, 20, .105, .018), (.100, -.05, 22, .095, .017), (.055, .095, 16, .085, .015), (-.075, .090, 13, .070, .013), (.155, .040, 10, .050, .011), (-.160, .03, 11, .055, .011), (.03, -.115, 12, .058, .012)): ps += druse(np.array([x_, y_, hm(x_, y_)+.007]), unit(np.array([x_*2.2, y_*2.2, 1.0])), rg, m, L, w, .95, L*.26)
    return ps
BUILD = dict(Growth_WallA=wall_a, Growth_WallB=wall_b, Growth_FloorA=lambda: floor(3.6, 3.2, 31, .115, (1.22, 1.02), 5, .0074, 5), Growth_FloorB=lambda: floor(2.3, 2.1, 47, .050, (.72, .62), 3, .0060, 3), Growth_Corner=corner, Growth_Pipe=lambda: collar(1.7, 71, .045, 34, .36), Growth_PipeShort=lambda: collar(.8, 72, .036, 15, .36),
    Growth_LabE=lab_east, Growth_LabS=lab_south, Growth_LabW=wall_lab, Growth_WallSpine=wall_spine, Growth_Column=column, Growth_StalA=lambda: ceiling(1.9, 1.2, 91, 62, .92), Growth_StalB=lambda: ceiling(1.1, .8, 97, 34, .44), Growth_Needles=needles)
BUDGET = dict(Growth_Column=420000, Growth_WallA=230000, Growth_WallB=230000, Growth_Corner=210000, Growth_LabE=270000, Growth_LabS=170000, Growth_LabW=190000, Growth_WallSpine=100000, Growth_FloorA=230000, Growth_FloorB=170000, Growth_Pipe=170000, Growth_PipeShort=80000, Growth_StalA=230000, Growth_StalB=90000)      # together about what the first eleven had

if __name__ == "__main__":
    reset(5); os.makedirs(PREVIEW, exist_ok=True); obs = {}; only = [a.removeprefix("SM_") for a in sys.argv[sys.argv.index("--")+1:]] if "--" in sys.argv else []
    for n, f in BUILD.items():
        if not only or n in only: t = time.time(); V, F, C = merge(f()); print(f"  {n}: {len(F)} quads, volume and mesh {time.time()-t:.0f}s"); obs[n] = out(n, V, F, C, BUDGET.get(n, 340000))
    for k, cam, tgt in (("Growth_WallA", (1.2, -2.2, .5), (0, 0, 0)), ("Growth_Pipe", (.5, -1.3, .1), (0, 0, -.05)), ("Growth_Corner", (1.4, -2.6, 1.3), (0, -.3, .4)), ("Growth_Column", (2.5, -8.5, 2.5), (0, -2, 2)), ("Growth_StalA", (1.0, -2.2, -1.0), (0, 0, -.3)), ("Growth_WallB", (1.2, -3.2, .2), (0, 0, 0)), ("Growth_FloorA", (1.3, -2.3, 1.4), (0, 0, .05)), ("Growth_Needles", (.3, -.75, .4), (0, 0, .04))):
        if k in obs: shot(k, cam, tgt, [obs[k]], fov=50, res=(900, 640), samples=24, floor=False)
