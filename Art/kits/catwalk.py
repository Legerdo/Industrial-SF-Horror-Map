"""Catwalk kit: decks, rails, stairs, brackets, ladder, floodlights.

Shared section (all modules agree on it)
  * Deck surface z = 0. Edge channel (PFC 180 x 95, toes outward) sits between y = 0.805 and the deck edge y = 0.90.
  * Rails stand on the channel flange, 0.05 in from the edge: put rails at y = +0.85 (no turn) or y = -0.85 (turned 180 deg).
    Local +Y of a rail is the drop side, -Y the walkway side. Kick plates stand on the outer 7 mm of the flange.
  * "Joint" edges (deck ends) carry a flush web, so modules bolt back to back; "free" edges carry the open channel."""
import sys
import hs
from hs import *
reset(23)

EDGE, FL, DEP = .05, .095, .18            # rail inset, channel flange, channel depth
TOP, MID, RT, RM = 1.07, .56, .030, .019  # rail axis heights and radii

def fillet(pts, r, n=8):
    """Round the corners of a 3D polyline. (hs.fillet relies on Vector.slerp keeping lengths, which it does not: arcs get a 1 m radius.)"""
    P = [Vector(p) for p in pts]; out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a-b), (c-b); lu, lv = u.length, v.length; u.normalize(); v.normalize(); ang = u.angle(v, math.pi)
        if ang > math.pi-.01: out.append(b); continue
        d = min(r/math.tan(ang/2), lu*.49, lv*.49); rr = d*math.tan(ang/2); w = (u+v).normalized(); ctr = b+w*(rr/math.sin(ang/2))
        half = (math.pi-ang)/2; side = (u-w*u.dot(w)).normalized()
        for i in range(n+1): t = half*(1-2*i/n); out.append(ctr+(-w*math.cos(t)+side*math.sin(t))*rr)
    out.append(P[-1]); return out
hs.fillet = fillet                        # pipe() uses it too

# ------------------------------------------------------------------ wear scaled to slender parts
WEAR, BROKEN, STAT = {}, .86, {}          # mesh name -> wear factor or 'top'; BROKEN keeps edge wear patchy instead of a full outline
def fine(parts, k=.55):
    """Lower the wear mask of castings whose walls are thinner than the wear falloff ('top': only the upper edges wear)."""
    for p in flat(parts):
        WEAR[p.me.name] = k
        if k == 'top': p.slice, p.bv = 9, 0                            # grating bars: thousands of them, plain boxes are enough
    return parts
def _finish(p, slot_i, pid, _base=hs._finish_part):
    """hs._finish_part with a falloff that follows the part size: the stock 20 mm falloff would strip slim parts bare."""
    M, sl, k = p.M, p.slice, WEAR.get(p.me.name, 1.0); p.M = Matrix.Identity(4)
    try: me = _base(p, slot_i, pid)
    finally: p.M = M
    P = np.array([v.co[:] for v in p.me.vertices]); dim = np.sort(P.max(0)-P.min(0)); N = len(me.vertices)
    if not p.raw and dim[1] < .13:
        if sl < 5:                                                     # rows close to the rims on 18-45 mm faces
            bm = bmesh.new(); bm.from_mesh(me)
            for ax in range(3):
                c = [v.co[ax] for v in bm.verts]; lo, hi = min(c), max(c); L = hi-lo
                if not .018 <= L < .045: continue
                no = Vector((ax == 0, ax == 1, ax == 2))
                for q in (lo+L*.3, hi-L*.3): bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], dist=1e-5, plane_co=no*q, plane_no=no)
            bm.to_mesh(me); bm.free(); N = len(me.vertices)
        b = bmesh.new(); b.from_mesh(p.me); th = math.radians(p.smooth)
        S = [(e.verts[0].co[:], e.verts[1].co[:]) for e in b.edges if len(e.link_faces) == 2 and e.calc_face_angle_signed(0) > th]; b.free()
        V = np.empty(N*3, np.float32); me.vertices.foreach_get("co", V); V = V.reshape(-1, 3); w = np.zeros(N, np.float32)
        if S:
            A = np.array([s[0] for s in S], np.float32); D = np.array([s[1] for s in S], np.float32)-A; LL = np.maximum((D*D).sum(1), 1e-12); fall = min(.02, max(.003, .16*dim[1]))
            for i in range(0, N, 4096):
                q = V[i:i+4096, None, :]; t = np.clip(((q-A)*D).sum(2)/LL, 0, 1); d = np.sqrt((((q-A)-t[..., None]*D)**2).sum(2)).min(1); w[i:i+4096] = np.clip(1-np.maximum(d-p.bv*.9, 0)/fall, 0, 1)
        if k == 'top': w = np.where(V[:, 2] > 0, .92, .10)
        elif k == 'foot': y = V[:, 1]-(V[:, 1].min()+V[:, 1].max())/2; w *= .40+.58*np.exp(-(y/.30)**2)      # treads polish in the middle
        else: w *= k*(BROKEN if dim[1] >= .033 else .58)
    else:
        w = np.empty(N, np.float32); me.attributes["wear"].data.foreach_get("value", w)
        if k == 'hand':                                                # hand rails chip and polish on the upper side
            nz = np.empty(N*3, np.float32); me.vertex_normals.foreach_get("vector", nz); nz = nz.reshape(-1, 3)[:, 2]
            q = np.empty(N*3, np.float32); me.vertices.foreach_get("co", q); q = q.reshape(-1, 3); w = .30+.46*np.clip(nz, 0, 1)**1.5*(.82+.18*np.sin(q[:, 0]*4.3+q[:, 1]*2.1))
        elif not p.raw: w *= BROKEN*(1 if isinstance(k, str) else k)
    me.attributes["wear"].data.foreach_set("value", w.astype(np.float32)); me.transform(p.M)
    if p.M.determinant() < 0: me.flip_normals()
    me.calc_loop_triangles(); c = STAT.setdefault(p.me.name, [0, 0, p.mat, dim.round(3).tolist()]); c[0] += 1; c[1] += len(me.loop_triangles)
    return me
VWEAR = {}                     # mesh name -> f(vertices, wear): plates and lugs with a walked line
def _finish_worn(p, slot_i, pid):
    m = _finish(p, slot_i, pid); f = VWEAR.get(p.me.name)
    if f:
        c = np.empty(len(m.vertices)*3, np.float32); m.vertices.foreach_get("co", c); q = np.empty(len(m.vertices), np.float32); m.attributes["wear"].data.foreach_get("value", q)
        m.attributes["wear"].data.foreach_set("value", np.asarray(f(c.reshape(-1, 3), q), np.float32))
    return m
hs._finish_part = _finish_worn
def _bake(ob, dist, _base=hs._bake_ao):
    """Plate vertices that happen to sit under a chequer lozenge bake black and smear over the plate: lift them."""
    g = _base(ob, dist)
    if ob.name == "SM_Cat_Deck250Solid":
        V = np.empty(len(ob.data.vertices)*3, np.float32); ob.data.vertices.foreach_get("co", V); V = V.reshape(-1, 3)
        s = (np.abs(V[:, 2]+PLATE) < .0012) & (np.abs(V[:, 1]) < .80); e = np.minimum(.80-np.abs(V[:, 1]), np.abs((V[:, 0]+3.75) % .8333)); e = np.minimum(e, .8333-(V[:, 0]+3.75) % .8333)
        g[s] = .90-.70*_walk(V[s, 0], V[s, 1])-.35*np.clip(1-e[s]/.07, 0, 1)      # grime in the walked line and along the rim, between the lugs
    return g
hs._bake_ao = _bake
PLATE = .0045                  # chequer plate sits this far below the deck line, lugs and rim stay under it
def _walk(x, y): return np.exp(-((y-.07*np.sin(x*2.1+.6))/.25)**2)

# ------------------------------------------------------------------ helpers
def orient(parts, d, at=(0, 0, 0)):
    """Turn parts built along +Z so that +Z points along d, then move them to `at`."""
    m = Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4()
    for p in flat(parts): p.M = Matrix.Translation(at) @ m @ p.M
    return flat(parts)
def turn(parts, z, about=(0, 0, 0)): return rot(parts, z=z, about=about)
def line(a, b, step=.12):
    a, b = Vector(a), Vector(b); n = max(1, int((b-a).length/step)); return [a.lerp(b, i/n) for i in range(n+1)]
def dense(pts, step=.12):
    out = [Vector(pts[0])]
    for a, b in zip(pts, pts[1:]): out += line(a, b, step)[1:]
    return out
def rod(a, b, r, mat, n=16, step=.12): return sweep(line(a, b, step), r, mat, n)
def bar(a, b, r, mat, bv=.003, n=24, seg=2):
    """Bevelled solid cylinder between two points."""
    d = Vector(b)-Vector(a); return orient([cyl(r, d.length, mat=mat, bv=bv, n=n, seg=seg)], d, a)
def hexnut(at, d, r, h, mat="SteelDark"):
    p = poly(circle(r, n=6), h, 'Z', (0, 0, 0), mat, r*.10, 1); return orient([p], d, at)
def anchor(at, r=.011, axis='Z'):
    """Anchor stud: washer, nut and a short thread end."""
    d = _dir(axis); return [bolt(at, axis, r)]+bar(at, Vector(at)+d*r*2.1, r*.55, "SteelRaw", .001, 10)
def _dir(axis): return Vector([(1 if axis[-1] == c else 0) for c in 'XYZ'])*(-1 if axis[0] == '-' else 1)

def torn(p, d, r, mat):
    """Ragged tube end: dark bore and bent petals of different lengths."""
    ps = [cyl(r*.93, .004, (0, 0, .001), 'Z', "PlasticBlack", 0, 14)]; n = 7
    for i in range(n):
        L = r*R(.5, 1.7); w = r*.86; t = .003
        q = poly([(-w/2, -.012), (w/2, -.012), (w*.36*R(.6, 1), L*.6), (w*R(-.15, .15), L), (-w*.40*R(.6, 1), L*.55)], t, 'Y', (0, 0, 0), mat, .0008, 1)
        q.rot(x=R(-34, 6)); q.move(y=-r+.001); q.rot(z=360*i/n+R(-8, 8)); ps.append(q)
    return orient(ps, d, p)

def figure(at, rz=0, h=1.75):
    """1.75 m scale figure, preview only."""
    k = h/1.75; o = lathe([(0, 0), (.13, 0), (.15, .45), (.17, .95), (.21, 1.35), (.17, 1.47), (.06, 1.52), (.06, 1.55), (.10, 1.62), (.09, 1.72), (0, 1.75)], mat="FloorRubber", bv=0, n=20)
    ob = build("_fig", [o], ao=False); ob.scale = (k, k*.75, k); ob.location = at; ob.rotation_euler.z = math.radians(rz); return ob

# ------------------------------------------------------------------ deck frame
def free_edge(a, b, kick=True, stiff=(), services=False, ends=(True, True), plate=False):
    """Edge channel along X from a to b; the deck edge is the line y = 0, the channel grows inward (-Y)."""
    L, c = b-a, (a+b)/2; w = FL; ps = [beam(L, DEP, w, .010, .014, 'X', (c, -w/2, -DEP/2), "PaintDark", 'C')]
    for x in stiff:                                                    # web stiffeners under the stanchions
        ps.append(poly([(-w+.010, -DEP+.014), (-.030, -DEP+.014), (-.012, -DEP+.045), (-.012, -.045), (-.030, -.014), (-w+.010, -.014)], .010, 'X', (x-.005, 0, 0), "PaintDark", .002, 1))
    for on, x, s in ((ends[0], a, 1), (ends[1], b, -1)):               # end plates: modules bolt together through them
        if not on: continue
        ps.append(box(.012, w-.012, DEP-.030, (x+s*.006, -w/2-.003, -DEP/2), "PaintDark", .002))
        ps += [bolt((x+s*.012, -.036, z), 'X' if s > 0 else '-X', .010) for z in (-.052, -.128)]
        ps += [bolt((x+s*.052, -w+.010, z), 'Y', .010) for z in (-.052, -.128)]
    if services:                                                       # two conduits and a cable clipped into the channel
        for z, r, m in ((-.125, .0165, "SteelGalv"), (-.083, .0125, "SteelGalv"), (-.050, .0085, "Rubber")):
            ps.append(rod((a+.012, -w+.034, z), (b-.012, -w+.034, z), r, m, 12))
            for x, s in ((a+.012, 1), (b-.012, -1)): ps += bar((x, -w+.034, z), (x+s*.026, -w+.034, z), r*1.35, "SteelDark", .002, 6, 1)
            for x in np.arange(a+.36, b-.2, .59):
                ps.append(box(.024, .012+r, r*2.5, (x, -w+.016+r*.5, z), "SteelDark", .003))
    if kick: ps += kick_plate(a, b, tabs=stiff)
    return ps

def kick_plate(a, b, tabs=()):
    """Toe plate on the outer flange edge: bulb top edge, long swage, drain gap below, bolted feet."""
    L, c = b-a, (a+b)/2
    ps = [box(L, .006, .116, (c, -.005, .072), "PaintGrey", .0015, 1), sweep(line((a, -.005, .130), (b, -.005, .130)), .0075, "PaintGrey", 10)]
    n = max(1, round(L/1.25)); pw = L/n
    for i in range(n): ps.append(poly(rect(pw-.16, .036, ch=.012), .012, 'Y', (a+pw*(i+.5), -.011, .080), "PaintGrey", .003, 2))
    xs = [a+.075, b-.075]+[x+s*.095 for x in tabs for s in (-1, 1)]
    for x in xs:
        ps.append(poly([(-.044, 0), (-.008, 0), (-.008, .052), (-.0125, .052), (-.0125, .0045), (-.044, .0045)], .040, 'X', (x-.020, 0, 0), "PaintDark", .0012, 1))
        ps += [bolt((x, -.030, .0045), 'Z', .0065), bolt((x, -.0125, .032), '-Y', .0055)]
    return ps

def cross_beam(x, L, h=.145, cleats=True):
    """I-section between the edge webs with bolted end cleats; the grating sits on its top flange."""
    ps = [beam(L, h, .080, .007, .010, 'Y', (x, 0, -.0345-h/2), "PaintDark", 'I')]
    if cleats:
        for s in (-1, 1):
            for t in (-1, 1):
                ps.append(poly([(0, 0), (.062, 0), (.062, .008), (.008, .008), (.008, .062), (0, .062)], .098, 'Z', (0, 0, -.156), "SteelGalv", .0015, 1))
                p = ps[-1]; q = p
                if t < 0: q.rot(z=90)
                if s > 0: q.rot(z=180); q.move(x=0)
                # after the turns the angle's corner points to the web/edge joint
                sx = t if s < 0 else -t
                q.move(x=x+sx*.0035, y=s*L/2)
                ps += [bolt((x+sx*.0115, s*(L/2-.038), z), 'X' if sx > 0 else '-X', .0075) for z in (-.085, -.130)]
                ps += [bolt((x+sx*.040, s*(L/2-.008), z), '-Y' if s > 0 else 'Y', .0075) for z in (-.085, -.130)]
    return ps

def end_beam(x, s, L):
    """Flush end member of a joint edge: channel with its web on the module boundary (s = side the web faces)."""
    h = .145; p = beam(L, h, .070, .009, .012, 'Y', (0, 0, 0), "PaintDark", 'C')
    if s > 0: p.rot(z=180)
    p.move(x=x-s*.035, z=-.0345-h/2); ps = [p]
    ps += [bolt((x-s*.009, y, z), '-X' if s > 0 else 'X', .010) for y in (-L/2+.09, -L/2+.17, L/2-.17, L/2-.09) for z in (-.080, -.135)]
    return ps

def grate(cx, cy, lx, ly, clips=True, pitch=.0345):
    """Welded bar grating panel, bearing bars along X, top at z = 0, held by saddle clips."""
    ps = turn(fine(grating(ly, lx-.008, pitch=pitch, bar=(.0048, .032), cross=.10), 'top'), 90)
    if clips:
        for sx in (-1, 1):
            for y in (-ly*.36, ly*.36):
                x = sx*(lx/2-.045); ps += [box(.036, .052, .0035, (x, y, .0018), "SteelGalv", .001, 1), box(.030, .0035, .018, (x, y-.0265, -.006), "SteelGalv", .001, 1), box(.030, .0035, .018, (x, y+.0265, -.006), "SteelGalv", .001, 1), bolt((x, y, .0035), 'Z', .0055)]
    return move(ps, cx, cy)

def x_brace(x0, x1, y0, y1, z=-.160):
    """Crossed flat-bar wind bracing below the deck, bolted to corner gussets."""
    ps = []
    for x, sx in ((x0, 1), (x1, -1)):
        for y, sy in ((y0, 1), (y1, -1)):
            g = [(0, 0), (sx*.150, 0), (sx*.150, sy*.040), (sx*.060, sy*.170), (0, sy*.170)]
            ps.append(poly(g, .008, 'Z', (x-sx*.040, y-sy*.040, z-.0115), "PaintDark", .002, 1)); ps += [bolt((x+sx*t*(x1-x0)/math.hypot(x1-x0, y1-y0), y+sy*t*(y1-y0)/math.hypot(x1-x0, y1-y0), z-.0115), '-Z', .0085) for t in (.012, .062)]
    for i, (a, b) in enumerate((((x0, y0), (x1, y1)), ((x0, y1), (x1, y0)))):
        L = math.dist(a, b); ang = math.degrees(math.atan2(b[1]-a[1], b[0]-a[0])); m = ((a[0]+b[0])/2, (a[1]+b[1])/2)
        ps.append(box(L, .046, .006, (m[0], m[1], z+i*.0065), "SteelGalv", .0015, 1, rot=(0, 0, ang)))
    return ps+[bolt(((x0+x1)/2, (y0+y1)/2, z-.003), '-Z', .009)]

def place_edges(edges):
    """edges: list of (parts, angle, offset) -> parts of a free edge turned to face its side."""
    out = []
    for parts, ang, off in edges:
        turn(parts, ang); a = math.radians(ang); out += move(parts, -math.sin(a)*off, math.cos(a)*off)
    return out

def deck_frame(services=True, kick=True):
    ps = place_edges([(free_edge(-1.25, 1.25, kick, (-.625, .625), services), 0, .9), (free_edge(-1.25, 1.25, kick, (-.625, .625)), 180, .9)])
    for x in (-.4167, .4167): ps += cross_beam(x, 1.61)
    for s in (-1, 1): ps += end_beam(s*1.25, s, 1.606)
    ps += x_brace(-.345, .345, -.765, .765)
    return ps

def deck250(z=0, name="SM_Cat_Deck250"):
    ps = deck_frame()
    for i in (-1, 0, 1): ps += grate(i*.8333, 0, .831, 1.606)
    if name is None: return ps
    return export(name, ps, col=[((0, 0, -.09), (2.5, 1.8, .18))])

def lozenges(cx, lx, ly, holes, pitch=.034, L=.029, W=.0108, h=.0017):
    """Tear drops of a chequer plate at true size, alternating at +-45 degrees, as one mesh. Lugs on the walked line are lower and bare. holes = [(x, y, half x, half y)] kept free."""
    o = [(1, 0), (.60, .64), (0, 1), (-.60, .64), (-1, 0), (-.60, -.64), (0, -1), (.60, -.64)]; V, F, K = [], [], []; s = math.sqrt(.5); nx, ny = int((lx-.02)/pitch), int((ly-.02)/pitch)
    for i in range(nx):
        for j in range(ny):
            x, y = cx+(i-(nx-1)/2)*pitch, (j-(ny-1)/2)*pitch
            if any(abs(x-a) < c+.014 and abs(y-b) < d+.014 for a, b, c, d in holes): continue
            w = max(0, min(1, float(_walk(x, y))+R(-.12, .12))); u = (s, s) if (i+j) % 2 else (s, -s); v = (-u[1], u[0]); n = len(V)
            for a, b, c, k in ((1, 1, -.0010, .30+.2*w), (.70, .52, h*(1-.35*w), .34+.62*w)):
                for p, q in o: V.append((x+u[0]*p*a*L/2+v[0]*q*b*W/2, y+u[1]*p*a*L/2+v[1]*q*b*W/2, c-PLATE)); K.append(k)
            F += [(n+k, n+(k+1) % 8, n+8+(k+1) % 8, n+8+k) for k in range(8)]+[tuple(range(n+8, n+16))]
    me = bpy.data.meshes.new("lugs"); me.from_pydata(V, [], F); me.update(); K = np.array(K, np.float32); VWEAR[me.name] = lambda c, q, K=K: K; return Part(me, "PaintDark", 0, raw=True, smooth=60)
def deck_solid():
    """Chequer plate deck: three painted plates in flat-bar rims, button-head fixings on bare pads, paint gone from the lugs on the walked line, one welded repair patch."""
    ps = deck_frame(); patch = (.86, -.16); po = [(-.20, -.15), (.13, -.15), (.21, -.07), (.21, .15), (-.20, .15)]
    for i in (-1, 0, 1):
        cx = i*.8333; lx, ly = .8333-.024, 1.590; sl = [(cx+sx*.27, .50*i-.02*sx) for sx in (-1, 1)]; fx = [(cx+sx*(lx/2-.034), y) for sx in (-1, 1) for y in (-.745, -.37, 0, .37, .745)]
        pl = poly([(cx+a, b) for a, b in rect(lx, ly, ch=.006)], .0078, 'Z', (0, 0, -PLATE-.0078), "PaintDark", .0008, 1, holes=[slot(.10, .034, c) for c in sl], slice=.065); VWEAR[pl.me.name] = lambda c, q: np.maximum(q*.55, .30); ps.append(pl)
        ps.append(lozenges(cx, lx, ly, [(x, y, .016, .016) for x, y in fx]+[(x, y, .066, .018) for x, y in sl]+([(patch[0], patch[1], .215, .165)] if i == 1 else [])))
        ps += [box(.008, 1.606, .022, (cx+sx*(.8333/2-.006), 0, -.0125), "SteelGalv", .0015, 1, slice=.4) for sx in (-1, 1)]      # rim: 4 mm lip above the plate
        ps += [q for x, y in fx for q in (lathe([(0, 0), (.017, 0), (.017, .0014), (.0125, .0016), (.0105, .0036), (.006, .0042), (0, .0042)], (x, y, -PLATE), mat="SteelRaw", bv=0, n=16), cyl(.0038, .0003, (x, y, -PLATE+.0042), 'Z', "PlasticBlack", 0, 6))]
        ps += [q for x, y in sl for q in (box(.130, .060, .004, (x, y, -.026), "PlasticBlack", 0), cyl(.006, .044, (x, y-.022, -.0125), 'Y', "SteelRaw", 0, 12))]
        for y in (-.40, 0, .40): ps.append(box(lx-.10, .006, .05, (cx, y, -.038), "PaintDark", .001, 1))      # rib flats under the plate
    pt = [poly(po, .0062, 'Z', (0, 0, -.0060), "SteelRaw", .0008, 1, slice=.06)]+[weld((*a, -PLATE+.0012), (*b, -PLATE+.0012), .0038) for a, b in zip(po, po[1:]+po[:1])]
    ps += move(turn(pt, 7), *patch)
    return export("SM_Cat_Deck250Solid", ps, col=[((0, 0, -.09), (2.5, 1.8, .18))])

def corner():
    """1.8 x 1.8 turn: joint edges at -X and -Y, free edges with kick plates at +X and +Y."""
    a = free_edge(-.9, .9, True, (-.45, .45), True); b = free_edge(-.805, .9, True, (-.45, .45), False, (False, True))
    # local x of the +X edge runs along world -Y after the -90 degree turn
    ps = place_edges([(a, 0, .9), (b, -90, .9)])
    ps += move(cross_beam(0, 1.697), 0, -.0465)
    ps += move(end_beam(-.9, -1, 1.697), 0, -.0465)
    e = end_beam(0, 1, 1.63); turn(e, -90); ps += move(e, -.015, -.9)
    for s in (-1, 1): ps += grate(-.0475+s*.4262, -.0475, .8485, 1.7)
    ps += x_brace(-.82, -.118, -.82, .765)+x_brace(.023, .765, -.82, .765)
    return export("SM_Cat_Corner", ps, col=[((0, 0, -.09), (1.8, 1.8, .18))])

def landing():
    """2.5 x 2.5 landing: open channel on all four sides, no kick plates (use SM_Cat_Kick_* where a side is closed)."""
    ps = place_edges([(free_edge(-1.25, 1.25, False, (-.625, .625), s > 0), 0 if s > 0 else 180, 1.25) for s in (1, -1)])
    ps += place_edges([(free_edge(-1.155, 1.155, False, (-.625, 0, .625), False, (False, False)), a, 1.25) for a in (90, -90)])
    for x in (-.385, .385): ps += cross_beam(x, 2.31)
    for s in (-1, 1):                                                                 # trimmer seats on the +-X channels
        ps.append(beam(2.31, .05, .05, .006, .006, 'Y', (s*1.128, 0, -.0595), "SteelGalv", 'L') if s < 0 else beam(2.31, .05, .05, .006, .006, 'Y', (0, 0, 0), "SteelGalv", 'L').rot(z=180).move(1.128, 0, -.0595))
    ps += beam_long(-1.12, 1.12)
    for i in (-1, 0, 1):
        for j in (-1, 1): ps += grate(i*.7700, j*.5775, .768, 1.153)
    ps += x_brace(-.315, .315, -1.115, -.06)+x_brace(-.315, .315, .06, 1.115)
    ps += move(sign("MAXLOAD", .34), .31, -1.215, -.09)+[box(.38, .010, .112, (.31, -1.210, -.09), "PaintGrey", .002)]+[box(.03, .060, .03, (.31+x, -1.180, -.09), "PaintDark", .002) for x in (-.13, .13)]
    return export("SM_Cat_Landing", ps, col=[((0, 0, -.09), (2.5, 2.5, .18))])
def beam_long(a, b):
    """Central carrier under the grating joint of the landing."""
    return [beam(b-a, .070, .060, .006, .008, 'X', ((a+b)/2, 0, -.0695), "PaintDark", 'I')]

def kick(L):
    ps = move(kick_plate(-L/2, L/2, tabs=(-.625, .625) if L > 2 else (-.45, .45) if L > 1.5 else (0,)), 0, EDGE)
    return export(f"SM_Cat_Kick_{int(L*100)}", ps, col=None)

# ------------------------------------------------------------------ rails
def stanchion(top=TOP, mid=MID, slope=0.0, mat="PaintDark"):
    """Cast stanchion in the Y-Z plane: I-section blade with lightening holes, collar for the top rail, boss for the
    mid rail, two-bolt foot. slope (deg) turns foot and collars for stair rails."""
    dm, dt = mid-MID, top-TOP
    def z(v): return v+(dt if v > .63 else dm if v > .2 else 0)
    def Z(o): return [(a, z(b)) for a, b in o]
    lo = -.012 if slope else .010
    con = [(-.040, lo), (.036, lo), (.039, .12), (.054, .225), (.054, .60), (.036, .92), (.030, 1.045), (-.030, 1.045), (-.030, .965), (-.017, .86), (-.017, .265), (-.040, .10)]
    p1 = [(-.027, .046), (.024, .046), (.027, .125), (.041, .23), (.041, .490), (-.004, .490), (-.004, .272), (-.027, .112)]
    p2 = [(-.004, .632), (.040, .632), (.024, .915), (.019, .985), (-.017, .985), (-.017, .967), (-.004, .862)]
    w = .040; ps = [poly(Z(con), w, 'X', (-w/2, 0, 0), mat, .0035, 2, holes=[Z(p1), Z(p2)], slice=.24)]
    h1 = Z([(.006, .29), (.018, .275), (.030, .29), (.030, .43), (.018, .445), (.006, .43)]); h2 = Z([(.006, .68), (.017, .668), (.028, .68), (.021, .84), (.013, .852), (.006, .84)])
    ps.append(poly(Z([(a*.94, b) for a, b in con]), .013, 'X', (-.0065, 0, 0), mat, .002, 1, holes=[h1, h2], slice=.4))
    f = [poly(rect(.122, .080, ch=.016), .018, 'Z', (0, -.002, 0), mat, .004, 2), bolt((-.043, -.002, .018), 'Z', .0085), bolt((.043, -.002, .018), 'Z', .0085)]
    c = [tube(.044, RT*.98, .066, (-.033, 0, 0), 'X', mat, .004, 24), bolt((0, -.043, 0), '-Y', .0055, washer=False)]
    m = [tube(.031, RM*.98, .054, (-.027, 0, 0), 'X', mat, .003, 20)]
    for q in (f, c, m): rot(q, y=slope)
    fine(ps, .76)
    return ps+f+move(c, 0, 0, top)+move(m, 0, 0, mid)

def coupling(a, b, r, screws=1, mat="PaintAccent"):
    """Sleeve coupling on a tube with countersunk set screws."""
    a, b = Vector(a), Vector(b); d = (b-a).normalized(); L = (b-a).length
    ps = [tube(r+.0075, r*.98, L, mat=mat, bv=.0025, n=24)]
    for i in range(screws): ps += [cyl(.0055, .002, (0, -r-.0065, L*(i+.5)/screws), '-Y', "SteelDark", .0006, 6, seg=1)]
    m = Vector((0, 0, 1)).rotation_difference(d).to_matrix().to_4x4()
    for p in flat(ps): p.M = Matrix.Translation(a) @ m @ p.M
    return flat(ps)

def rail(L, posts, mids=()):
    """Straight rail: ends carry half couplings so two modules close to one sleeve."""
    h = L/2; ps = [fine([rod((-h, 0, TOP), (h, 0, TOP), RT, "PaintAccent", 20, .10)], 'hand')[0], rod((-h, 0, MID), (h, 0, MID), RM, "PaintAccent", 14, .10)]
    for x in posts: ps += move(stanchion(), x)
    for s in (-1, 1): ps += coupling((s*h, 0, TOP), (s*(h-.042), 0, TOP), RT)+coupling((s*h, 0, MID), (s*(h-.030), 0, MID), RM)
    for x in mids: ps += coupling((x-.055, 0, TOP), (x+.055, 0, TOP), RT, 2)
    return ps
def rail_col(L): return [((0, .012, .55), (L, .074, 1.10))]

def rail_std(L, posts, mids=()): return export(f"SM_Rail_{int(round(L*100)):03d}", rail(L, posts, mids), col=rail_col(L))

def rail_bent():
    """2.5 m rail torn outward (+Y): right stanchion ripped off its bolts, top rail dragged down, both rails snapped."""
    ps = []; A = "PaintAccent"; th = -52; piv = (0, .038, 0)
    ps += move(rot(stanchion(), x=-7, about=piv), -.625)
    s = rot(stanchion(), x=th, about=piv); rot(s, z=-9, about=piv); ps += move(s, .625, .015, .012)
    def on(z, a, zr=0):
        q = Matrix.Rotation(math.radians(a), 4, 'X') @ (Vector((0, 0, z))-Vector(piv))+Vector(piv); return q
    c1 = on(TOP, -7); c2 = Matrix.Rotation(math.radians(-9), 4, 'Z') @ (on(TOP, th)-Vector(piv))+Vector(piv)+Vector((0, .015, .012))
    m1 = on(MID, -7); m2 = Matrix.Rotation(math.radians(-9), 4, 'Z') @ (on(MID, th)-Vector(piv))+Vector(piv)+Vector((0, .015, .012))
    X = Vector((1, 0, 0)); l1, l2, n1, n2 = c1-.625*X, c2+.625*X, m1-.625*X, m2+.625*X
    def buckled(pts, r, kinks, n):
        """Tube bent past yield: tight folds with a pinched section at the listed corner indices."""
        P = [Vector(p) for p in pts]; Q = dense(fillet(P, .055, 6), .045); K = [P[i] for i in kinks]
        rad = [r*(1-.30*max(0, 1-min([(q-k).length for k in K]+[9])/.055)) for q in Q]; return Q, fine([sweep(Q, r, A, n, radii=rad)], 'hand')[0]
    dr = Vector((1, .50, -.36)).normalized()
    def tear(pts, r, kinks=(), both=False, n=18):
        Q, part = buckled(pts, r, kinks, n); ps.append(part); ps.extend(torn(Q[-1], Q[-1]-Q[-2], r, A)); ps.extend(torn(Q[0], Q[0]-Q[1], r, A) if both else [])
    tear([(-1.25, 0, TOP), (-.93, .010, TOP), l1, (-.42, .165, 1.045), (.10, .385, .955), l2-dr*.20, l2, l2+dr*.16, l2+dr*.16+Vector((.10, -.02, -.10))], RT, (4, 7))
    tear([(1.25, 0, TOP), (1.02, .008, TOP-.003), (.915, .115, TOP-.115), (.845, .165, TOP-.27)], RT, (1,))
    tear([(-1.25, 0, MID), (-.93, .006, MID), n1, (-.24, .085, .548), (.11, .235, .455), (.17, .33, .345)], RM, (4,), n=14)
    tear([n2+Vector((-.235, -.100, .135)), n2+Vector((-.125, -.012, .018)), n2, n2+Vector((.13, .012, -.014)), n2+Vector((.235, .010, -.125))], RM, (1, 3), True, 14)
    tear([(1.25, 0, MID), (1.09, .004, MID-.002), (1.035, .095, MID-.075)], RM, (1,), n=14)
    for sx in (-1, 1): ps += coupling((sx*1.25, 0, TOP), (sx*1.208, 0, TOP), RT)+coupling((sx*1.25, 0, MID), (sx*1.22, 0, MID), RM)
    # sheared studs and the print of the foot left on the flange
    for x, h in ((.582, .020), (.668, .011)): ps += [cyl(.0052, h, (x, -.002, 0), 'Z', "SteelRaw", .0008, 10), cyl(.013, .002, (x, -.002, 0), 'Z', "SteelDark", .0005, 12)]
    ps += fine([poly(rect(.122, .080, ch=.016), .0012, 'Z', (.625, -.002, 0), "Rust", .0003, 1)], 0)
    return export("SM_Rail_250Bent", ps, col=[((-.75, .012, .55), (1.0, .074, 1.10)), ((.5, .012, .30), (1.5, .074, .6)), ((1.13, .012, .85), (.24, .074, .5))])

def rail_post():
    """Corner and end post. Cast nodes swallow the rail ends of up to four modules."""
    m = "PaintDark"; ps = [cyl(.027, TOP-.02, (0, 0, .01), 'Z', m, .001, 24, slice=.10)]
    ps += [poly(rect(.084, .084, ch=.014), .018, 'Z', (0, 0, 0), m, .004), lathe([(.026, 0), (.036, 0), (.036, .02), (.029, .055), (.026, .055), (.026, 0)], (0, 0, .016), mat=m, bv=.002, n=24)]
    ps += [bolt((x, y, .018), 'Z', .0065) for x in (-.031, .031) for y in (-.031, .031)]
    def node(h, z, w):
        o = rect(w, w, ch=w*.20)
        return fine([poly(o, h, 'Z', (0, 0, z-h/2), "PaintAccent", h*.11, 3)], .62)
    ps += node(.098, TOP-.001, .118)+[lathe([(0, 0), (.040, 0), (.034, .010), (.014, .012), (0, .012)], (0, 0, TOP+.046), mat="PaintAccent", bv=.002, n=24)]
    ps += node(.066, MID, .108)
    for z, w, r in ((TOP, .118, .0075), (MID, .108, .006)):
        for a in (45, 135, 225, 315): ps += move(turn([bolt((w*.5*1.131, 0, 0), 'X', r, "SteelDark")], a), 0, 0, z)
    ps += [lathe([(.026, 0), (.034, 0), (.034, .018), (.026, .018), (.026, 0)], (0, 0, z), mat=m, bv=.002, n=24) for z in (TOP-.072, MID-.055, MID+.036)]
    return export("SM_Rail_Post", ps, col=[((0, 0, .56), (.11, .11, 1.12))])

def rail_gate():
    """1.25 m gate bay: two square cast posts, self-closing leaf opening to the walkway side, latch, load plate."""
    ps = []; m = "PaintDark"; A = "PaintAccent"; xp = .555
    for s in (-1, 1):
        ps += [box(.062, .062, 1.045, (s*xp, 0, .5325), m, .008, 3), poly(rect(.130, .080, ch=.016), .018, 'Z', (s*xp, -.002, 0), m, .004)]
        ps += [bolt((s*xp+x, -.002, .018), 'Z', .0085) for x in (-.048, .048)]
        ps += [poly(rect(.078, .078, ch=.016), .070, 'Z', (s*xp, 0, TOP-.035), A, .006, 3)]
        ps += [rod((s*(xp+.02), 0, TOP), (s*.625, 0, TOP), RT, A, 20, .05), rod((s*(xp+.02), 0, MID), (s*.625, 0, MID), RM, A, 14, .05)]
        ps += coupling((s*.625, 0, TOP), (s*.600, 0, TOP), RT, 0)+coupling((s*.625, 0, MID), (s*.600, 0, MID), RM, 0)
        for t in (-1, 1): ps.append(poly([(-.020, 0), (.0, 0), (0, .07), (-.004, .07)], .006, 'Y', (0, 0, 0), m, .001, 1).rot(z=0).move(s*xp-.031 if t < 0 else s*xp+.051, -.003, .016) if t < 0 else poly([(0, 0), (.020, 0), (.004, .07), (0, .07)], .006, 'Y', (s*xp+.031, -.003, .016), m, .001, 1))
    # leaf: closed tube loop with one diagonal and a pressed plate
    x0, x1, z0, z1 = -.475, .470, .17, 1.03; y = -.006
    loop = fillet([(0, y, z1), (x1, y, z1), (x1, y, z0), (x0, y, z0), (x0, y, z1), (0, y, z1)], .085, 8)
    ps += fine([sweep(dense(loop, .10), .021, A, 16, caps=False)], 'hand'); ps.append(rod((x0, y, .60), (x1, y, .60), .015, A, 12, .10))
    ps.append(poly(rect(x1-x0-.02, .40, ch=.05), .005, 'Y', ((x0+x1)/2, y-.0025, .385), "PaintGrey", .0015, 1, holes=[slot(.17, .040, (dx, dz)) for dx in (-.23, 0, .23) for dz in (-.095, 0, .095)]))
    ps += sign("NO_ENTRY", .34, (0, y-.010, .80))+[box(.38, .008, .125, (0, y-.001, .80), "PaintDark", .002)]
    for x in (-.15, .15): ps += [box(.022, .010, .425, (x, y+.006, .8125), m, .003)]+[box(.034, .030, .045, (x, y+.004, z), m, .004) for z in (.603, 1.018)]
    for z in (.32, .86):                                                               # spring hinges
        ps += [cyl(.017, .120, (-.505, y-.010, z-.06), 'Z', "SteelDark", .003, 20)]
        ps += [lathe([(.0165, i*.0085), (.0215, i*.0085+.002), (.0215, i*.0085+.005), (.0165, i*.0085+.007), (.0165, i*.0085)], (-.505, y-.010, z-.036), mat="SteelRaw", bv=0, n=16) for i in range(8)]
        for dz in (-.050, .050): ps += [box(.050, .012, .020, (-.527, y-.010, z+dz), "SteelDark", .003), box(.050, .012, .020, (-.484, y-.010, z+dz), "SteelDark", .003)]
    # gravity latch on the right post
    ps += [box(.052, .046, .100, (.498, y-.012, .90), "SteelDark", .005, 3), box(.030, .012, .016, (.538, y-.024, .92), "SteelRaw", .003), cyl(.011, .050, (.490, y-.035, .90), '-Y', "PaintRed", .003, 16), cyl(.018, .012, (.490, y-.085, .90), '-Y', "PaintRed", .004, 20)]
    ps += bolts([(.482, y-.035, .935), (.512, y-.035, .935), (.512, y-.035, .865)], '-Y', .004)
    ps += [box(.040, .060, .022, (.520, 0, .22), "Rubber", .005)]
    return export("SM_Rail_Gate", ps, col=rail_col(1.25))

# ------------------------------------------------------------------ supports
def bracket():
    """Knee brace: wall plate with anchors, tapered plate girder and a pinned ochre strut with cast eyes."""
    m = "PaintDark"; A = "PaintAccent"; zt = -DEP; ps = []
    # wall plate and grout line
    ps += [poly(rect(.40, 1.20, (0, zt-.60), ch4=(.09, .09, .05, .05)), .030, 'Y', (0, -.034, 0), m, .006, 3), poly(rect(.42, 1.208, (0, zt-.606), ch4=(.09, .09, .05, .05)), .010, 'Y', (0, -.008, 0), "Concrete", .003, 1)]
    for x in (-.148, .148):
        for z in (zt-.10, zt-.44, zt-.80, zt-1.07): ps += anchor((x*(1 if z > zt-1 else .85), -.034, z), .018, '-Y')
    # girder: tapered web with ringed openings, flanges, tip plate
    y0, y1 = -.034, -1.775
    web = [(y0, zt-.012), (y1, zt-.012), (y1, zt-.085), (-1.38, zt-.105), (-.30, zt-.205), (y0, zt-.290)]
    hs = [slot(.20, .070, (-.50, zt-.098)), slot(.17, .058, (-.82, zt-.084)), slot(.13, .046, (-1.09, zt-.073))]
    ps.append(poly(web, .012, 'X', (-.006, 0, 0), m, .003, 1, holes=hs))
    for (L, h, c) in ((.20, .070, (-.50, zt-.098)), (.17, .058, (-.82, zt-.084)), (.13, .046, (-1.09, zt-.073))):
        ps.append(poly(slot(L+.020, h+.020, c), .040, 'X', (-.020, 0, 0), m, .002, 1, holes=[slot(L+.002, h+.002, c)]))
    ps.append(box(.130, y0-y1, .014, (0, (y0+y1)/2, zt-.007), m, .003))
    bf = [(y0, zt-.290), (-.30, zt-.205), (-1.38, zt-.105), (y1, zt-.085)]
    ps.append(poly(bf+[(a, b-.013) for a, b in bf[::-1]], .110, 'X', (-.055, 0, 0), m, .003))
    ps.append(poly(rect(.130, .118, (0, zt-.056), ch4=(.03, .03, 0, 0)), .014, 'Y', (0, y1-.007, 0), m, .003))
    ps += bolts([(x, y1-.007, zt-.052) for x in (-.040, .040)], '-Y', .009)
    for y in (-.30, -1.30):                                                              # full-depth stiffeners
        for s in (-1, 1): d = .205 if y > -1 else .112; ps.append(box(.044, .010, d-.012, (s*.028, y, zt-.006-d/2), m, .002, 1))
    ps += [bolt((s*.045, y, zt-.014), '-Z', .010) for s in (-1, 1) for y in (-.090, -.16, -1.62, -1.70)]   # bolts up into the deck channel
    # top gussets against the wall plate
    for s in (-1, 1): ps.append(poly([(y0, zt-.020), (-.23, zt-.020), (-.23, zt-.050), (-.075, zt-.270), (y0, zt-.300)], .012, 'X', (s*.095-.006, 0, 0), m, .003, 1))
    ps.append(box(.20, .17, .010, (0, y0-.085, zt-.020), m, .002))
    ps.append(poly([(y0, zt-.285), (-.098, zt-.285), (-.082, zt-.42), (-.082, zt-.70), (-.060, zt-.80), (y0, zt-.80)], .014, 'X', (-.007, 0, 0), m, .003, 2))   # spine rib between girder and strut shoe
    # strut
    a, b = Vector((0, -.150, zt-1.02)), Vector((0, -1.200, zt-.215)); d = (b-a).normalized(); L = (b-a).length
    for s in (-1, 1):
        ps.append(poly([(y0, a.z-.12), (-.105, a.z-.120), (-.215, a.z-.055), (-.225, a.z+.035), (-.165, a.z+.085), (-.075, a.z+.21), (y0, a.z+.25)], .020, 'X', (s*.062-.010, 0, 0), m, .005, 2))
        ps.append(poly([(b.y-.125, zt-.102), (b.y+.135, zt-.115), (b.y+.075, b.z-.045), (b.y+.030, b.z-.075), (b.y-.035, b.z-.075), (b.y-.075, b.z-.035)], .018, 'X', (s*.060-.009, 0, 0), m, .004, 2))
        for c in (a, b):
            ps += [lathe([(0, 0), (.056, 0), (.056, .012), (.050, .016), (0, .016)], (s*(.072 if c is a else .069), c.y, c.z), 'X' if s > 0 else '-X', m, .003, 32),
                   cyl(.030, .012, (s*(.088 if c is a else .085), c.y, c.z), 'X' if s > 0 else '-X', "SteelRaw", .003, 24)]
            ps += [box(.006, .030, .062, (s*(.092 if c is a else .089), c.y+.030, c.z-.012), "SteelDark", .0015, 1, rot=(28, 0, 0))] if s > 0 else []
    for c, dd in ((a, d), (b, -d)):
        eye = [cyl(.074, .092, (-.046, 0, 0), 'X', A, .010, 36, seg=3)]
        yoke = [lathe([(0, .02), (.066, .02), (.066, .085), (.050, .135), (.050, .175), (0, .175)], mat=A, bv=.006, n=32, seg=3)]
        ps += move(eye, *c)+orient(yoke, dd, c)
    ps += bar(a+d*.15, b-d*.15, .044, A, .002, 32)
    ps += hexnut(a+d*.255, d, .072, .042, "SteelDark")+hexnut(a+d*.30, d, .066, .018, "SteelDark")+bar(a+d*.17, a+d*.26, .047, "SteelRaw", .001, 28)
    q = a+d*.70; ps += orient([tube(.056, .043, .05, mat=A, bv=.004, n=32)], d, q)
    # maker's plate on the girder web
    ps += [box(.004, .095, .045, (.008, -.175, zt-.125), "SteelRaw", .001, 1)]
    return export("SM_Cat_Bracket", ps, col=[((0, -.89, zt-.09), (.13, 1.77, .18)), ((0, -.04, zt-.6), (.4, .08, 1.2)), ((0, -.68, zt-.62), (.12, L+.1, .12), (-math.degrees(math.atan2(d.z, -d.y)), 0, 0))])

def hanger():
    """Rod hanger between two deck levels 4.5 m apart. Origin on the edge line of the lower deck, at walking level; +Y = outside."""
    ps = []; m = "PaintDark"; y = .050; zt = 4.5-DEP
    # stirrup under and around the edge channel of the lower deck
    ps += [poly(rect(.17, .30, (0, -.075), ch4=(.03, .03, .05, .05)), .014, 'Y', (0, .001, 0), m, .004, 2), box(.17, .100, .014, (0, -.036, -DEP-.0075), m, .003)]
    ps += [poly([(.002, -DEP-.0140), (-.078, -DEP-.0140), (-.078, -DEP-.022), (.002, -DEP-.043)], .012, 'X', (x-.006, 0, 0), m, .003, 1) for x in (-.05, .05)]
    ps += [bolt((x, .015, z), 'Y', .011) for x in (-.058, .058) for z in (-.045, -.135)]
    # clevis lugs, pin, forked rod end
    for x in (-.027, .027):
        ps.append(poly([(.013, -.10), (.040, -.10), (.082, .005), (.082, .050), (.066, .072), (.034, .072), (.013, .050)], .012, 'X', (x-.006, 0, 0), m, .003, 2))
    def fork(z, s):
        q = [cyl(.030, .036, (-.018, y, z), 'X', "SteelDark", .005, 28), *bar((0, y, z+s*.018), (0, y, z+s*.085), .024, "SteelDark", .004, 24), *hexnut((0, y, z+s*.085), (0, 0, s), .027, .020)]
        q += [cyl(.013, .098, (-.049, y, z), 'X', "SteelRaw", .002, 20), cyl(.020, .005, (-.0455, y, z), 'X', "SteelDark", .001, 20), cyl(.020, .005, (.0405, y, z), 'X', "SteelDark", .001, 20)]; return q
    ps += fork(.040, 1)
    tz = 1.42                                                                            # turnbuckle at hand height
    ps += [rod((0, y, .10), (0, y, tz-.10), .0125, "SteelGalv", 14), rod((0, y, tz+.10), (0, y, zt-.21), .0125, "SteelGalv", 14)]
    for s in (-1, 1): ps += [poly(rect(.012, .30, ch=.003), .030, 'Y', (s*.024, y-.015, tz), "SteelDark", .003, 2), *bar((0, y, tz+s*.12), (0, y, tz+s*.165), .026, "SteelDark", .004, 24), *hexnut((0, y, tz+s*.165), (0, 0, s), .024, .016), *bar((0, y, tz+s*.045), (0, y, tz+s*.125), .0135, "SteelRaw", .001, 14)]
    ps += [tube(.0235, .0125, .74, (0, y, .24), 'Z', "PaintAccent", .003, 20)]            # hand guard sleeve
    for z in (.26, .955): ps += [tube(.026, .0225, .012, (0, y, z), 'Z', "SteelDark", .001, 20)]
    ps += fork(zt-.120, -1)
    for x in (-.027, .027): ps.append(poly([(y-.034, zt-.145), (y+.034, zt-.145), (y+.050, zt-.12), (y+.050, zt-.012), (y-.125, zt-.012), (y-.125, zt-.045)], .012, 'X', (x-.006, 0, 0), m, .003, 2))
    ps += [box(.17, .200, .014, (0, y-.060, zt-.007), m, .004)]+[bolt((x, yy, zt-.014), '-Z', .011) for x in (-.060, .060) for yy in (-.075, .035)]
    return export("SM_Cat_Hanger", ps, col=None)

def platform():
    """Service platform: the 2.5 x 1.8 deck on four H-columns, cross-braced on +Y, knee braces elsewhere. Deck at z = 4.0."""
    H = 4.0; ps = move(deck_frame(services=False), 0, 0, H); m = "PaintDark"; A = "PaintAccent"
    for i in (-1, 0, 1): ps += move(grate(i*.8333, 0, .831, 1.606, pitch=.042), 0, 0, H)
    X, Y = 1.10, .72; zt = H-DEP
    for sx in (-1, 1):
        for sy in (-1, 1):
            ps += [beam(zt-.075, .150, .150, .009, .013, 'Z', (sx*X, sy*Y, .055+(zt-.075)/2), m, 'I')]
            ps += [box(.36, .36, .032, (sx*X, sy*Y, .016), "Concrete", .010), poly(rect(.30, .30, ch=.03), .022, 'Z', (sx*X, sy*Y, .032), m, .004)]
            for a in (-.112, .112):
                for b in (-.112, .112): ps += anchor((sx*X+a, sy*Y+b, .054), .013)
            for a in (-1, 1): ps.append(poly([(0, 0), (.058, 0), (.058, .02), (.01, .12), (0, .12)] if a > 0 else [(0, 0), (-.058, 0), (-.058, .02), (-.01, .12), (0, .12)], .010, 'Y', (sx*X+a*.0045, sy*Y-.005, .054), m, .002, 1))
            ps += [poly(rect(.22, .22, ch=.02), .018, 'Z', (sx*X, sy*Y, zt-.018), m, .003)]+[bolt((sx*X+a, sy*Y+b, zt-.018), '-Z', .010) for a in (-.088, .088) for b in (-.088, .088)]
    # portal beams and knee braces
    for sy in (-1, 1):
        ps.append(beam(2*X-.15, .12, .08, .007, .010, 'X', (0, sy*Y, zt-.62 if sy > 0 else zt-.06), m, 'I')) if sy > 0 else None
    for sx in (-1, 1):
        ps.append(beam(2*Y-.15, .12, .08, .007, .010, 'Y', (sx*X, 0, zt-.60), m, 'I'))
        a, b = Vector((sx*(X-.085), -Y, zt-.62)), Vector((sx*(X-.62), -Y, zt-.075)); ps += knee(a, b, A, m)
        ps.append(box(.12, .10, .075, (b.x, -Y, zt-.0375), m, .004))
    ps.append(beam(2*X-.22, .08, .08, .007, .009, 'X', (0, -Y, zt-.041), m, 'I'))
    # +Y side: crossed rods with turnbuckles
    z0, z1 = .30, zt-.76
    for i, (a, b) in enumerate(((Vector((-X+.075, Y, z0)), Vector((X-.075, Y, z1))), (Vector((X-.075, Y, z0)), Vector((-X+.075, Y, z1))))):
        o = Vector((0, .018*(1 if i else -1), 0)); d = (b-a).normalized()
        for p, t in ((a, 1), (b, -1)):
            sx = 1 if p.x > 0 else -1
            ps.append(poly(rect(.13, .15, ch=.03), .012, 'Y', (p.x-sx*.055, Y-.006, p.z), m, .003, 1)); ps += [cyl(.020, .062, (p.x-sx*.075, Y-.031, p.z+t*.045), 'Y', "SteelDark", .003, 20)]
        a2, b2 = a+d*.09+o, b-d*.09+o; ps.append(rod(a2, b2, .011, "SteelGalv", 12, .25)); c = a2.lerp(b2, .22)
        ps += bar(c-d*.09, c+d*.09, .021, "SteelDark", .004, 6)+bar(c-d*.115, c-d*.09, .016, "SteelDark", .002, 6)+bar(c+d*.09, c+d*.115, .016, "SteelDark", .002, 6)
    # power drop: conduit down one leg into a switched socket box
    cx, cy = -X, -Y-.082
    ps += pipe([(cx, cy-.02, 1.42), (cx, cy-.02, zt-.03)], .013, "SteelGalv", weld=False)+[box(.05, .03, .022, (cx, cy-.004, z), "SteelDark", .003) for z in (1.75, 2.5, 3.3)]
    ps += [box(.15, .085, .22, (cx, cy-.040, 1.31), "PaintGrey", .010, 3), box(.13, .010, .20, (cx, cy-.086, 1.31), "PaintGrey", .003), cyl(.032, .020, (cx, cy-.091, 1.35), '-Y', "PlasticBlack", .004, 24), box(.014, .022, .050, (cx, cy-.118, 1.35), "PaintRed", .004), cyl(.007, .006, (cx, cy-.091, 1.245), '-Y', "EmisAmber", .001, 14)]
    ps += sign("MAXLOAD", .42, (0, -.903, H-.09))+[box(.46, .012, .13, (0, -.896, H-.09), m, .002)]
    c = [((0, 0, H-.09), (2.5, 1.8, .18))]+[((sx*X, sy*Y, zt/2), (.17, .17, zt)) for sx in (-1, 1) for sy in (-1, 1)]+[((0, Y, zt/2), (2*X, .05, zt))]
    return export("SM_Cat_Platform", ps, col=c)

def knee(a, b, A, m):
    """Short pinned tube brace between two points."""
    d = (b-a).normalized(); ps = bar(a+d*.05, b-d*.05, .030, A, .002, 24)
    for p, t in ((a, 1), (b, -1)): ps += orient([lathe([(0, .0), (.044, .0), (.044, .035), (.032, .075), (0, .075)], mat=A, bv=.004, n=24)], d*t, p-d*t*.005)
    return ps

# ------------------------------------------------------------------ stairs
def stair(name, H, n):
    """Straight flight descending along +X: top at (0, z = H), n risers. Clear width 1.10 between stringers and rails."""
    T, r = .27, H/n; s = r/T; ang = math.degrees(math.atan2(r, T)); m = "PaintDark"; A = "PaintAccent"; ps = []; up, dn = .058, -.300
    X1 = T*(n-1)+.045; zt = lambda x: H-s*x+up; xb = (H+dn-.022)/s; side = []
    web = [(0, H-.004), (up/s+.004/s, H-.004), (X1, zt(X1)), (X1, .022), (xb, .022), (0, H+dn)]
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang)); f = .016; xk = (up+.004)/s
    def sloped(pts, w, y, bv): return poly([(x*ca-(z-H)*sa, x*sa+(z-H)*ca) for x, z in pts], w, 'Y', (0, y, 0), m, bv, 1, slice=.20).rot(y=ang).move(z=H)
    side.append(sloped(web, .009, .550, .002))
    side.append(poly([(0, H-.004), (xk+.004, H-.004), (xk-.004, H-.004-f), (0, H-.004-f)], .0868, 'Y', (0, .5496, 0), m, .002, 1))
    side.append(sloped([(xk, H-.004), (X1, zt(X1)), (X1, zt(X1)-f), (xk-.008, H-.004-f)], .087, .5495, .003))
    side.append(sloped([(0, H+dn), (xb, .022), (xb+f/s, .022), (0, H+dn+f)], .087, .5495, .003))
    side.append(box(.012, .087, zt(X1)-.022, (X1+.004, .593, .022+(zt(X1)-.022)/2-.004), m, .003))
    # foot: base plate, gusset, anchors
    fx = (xb+X1)/2; side += [box(X1-xb+.17, .150, .022, (fx, .600, .011), m, .004)]
    for x in (xb-.045, X1+.052): side += anchor((x, .628, .022), .012)+anchor((x, .566, .022), .012)
    # tread fixings seen on the outside of the web
    for k in range(1, n):
        x, z = T*k, H-r*k; side += [bolt((x-.215, .559, z-.036), 'Y', .0085), bolt((x-.070, .559, z-.036), 'Y', .0085)]
    # rail
    posts = [.17]; k = round((X1-.26-.17)/1.22); posts = [.17+(X1-.13-.17)*i/k for i in range(k+1)]
    y = .5935; off = up+0
    for x in posts: side += move(stanchion(TOP-up, MID-up, ang), x, y, zt(x))
    lt = lambda x: H+TOP-s*x; lm = lambda x: H+MID-s*x; xe = X1+.075
    zc = (lt(xe)+lm(xe))/2; xr = xe-.128
    top = fillet([(-.022, y, H+TOP), (0.0, y, H+TOP), (xe, y, lt(xe)), (xe, y, zc)], .11, 7)[:-1]+fillet([(xe, y, zc), (xe, y, lm(xe)), (xr, y, lm(xr))], .062, 7)
    side += fine([sweep(dense(top, .14), RT, A, 18)], 'hand'); side.append(sweep(dense(fillet([(-.022, y, H+MID), (0.0, y, H+MID), (xr, y, lm(xr))], .05, 3), .14), RM, A, 14))
    dv = Vector((1, 0, -s)).normalized(); q = Vector((xr, y, lm(xr))); side += orient([lathe([(RM, -.045), (.0245, -.045), (RT+.006, -.012), (RT+.006, .025), (RT*.9, .025), (RM, -.045)], mat=A, bv=.002, n=24)], dv, q)
    for i in range(1, k, 2):
        x = (posts[i]+posts[i-1])/2; c = Vector((x, y, lt(x))); side += coupling(c-dv*.055, c+dv*.055, RT, 2)
    side += coupling((-.022, y, H+TOP), (.016, y, H+TOP), RT, 0)+coupling((-.022, y, H+MID), (.012, y, H+MID), RM, 0)
    ps += side+mirror(side, 'Y')
    # head: connection plate on the deck channel, bearing angle, bolts
    ps += [box(.014, 1.28, .285, (.007, 0, H-.1475), m, .003)]+[bolt((.014, yy, H-zz), 'X', .011) for yy in (-.50, -.42, 0, .42, .50) for zz in (.055, .135)]
    # treads
    nose = [(-.040, 0), (-.0335, 0), (-.0325, -.0022), (-.0285, -.0022), (-.0275, 0), (-.0225, 0), (-.0215, -.0022), (-.0175, -.0022), (-.0165, 0), (-.0115, 0), (-.0105, -.0022), (-.0065, -.0022), (-.0055, 0), (-.003, -.0004), (0, -.0035), (0, -.036), (-.005, -.036), (-.005, -.0075), (-.040, -.0075)]
    tr = fine(grating(.236, 1.084, (-.040-.121, 0, 0), pitch=.0337, bar=(.0048, .030), cross=.098, frame=True), 'top')
    tr += [*fine([poly(nose, 1.088, 'Y', (0, -.544, 0), A, 0, 1, slice=.13)], 'foot'), box(.006, 1.088, .034, (-.2815, 0, -.0165), "SteelGalv", .001, 1, slice=9)]
    for sy in (-1, 1): tr.append(poly([(-.284, .001), (-.003, .001), (-.003, -.052), (-.030, -.066), (-.255, -.066), (-.284, -.045)], .006, 'Y', (0, sy*.5465-.003, 0), "SteelGalv", .0015, 1, slice=.5))
    for k in range(1, n): ps += dup(tr, T*k, 0, H-r*k)
    # sag bracing: one tie rod between the stringers per third, below the treads
    for t in (.33, .66):
        x = X1*t; z = H-s*x+dn+.035; ps += [rod((x, -.556, z), (x, .556, z), .009, "SteelGalv", 10, .3)]+hexnut((x, .559, z), (0, 1, 0), .016, .012)+hexnut((x, -.559, z), (0, -1, 0), .016, .012)
    # collision: ramp through the nosing line, sloped rail walls
    Xf = H/s; L = math.hypot(Xf, H); th = .12; nx, nz = math.sin(math.radians(ang)), math.cos(math.radians(ang)); c = (Xf/2-nx*th/2, 0, H/2-nz*th/2)
    col = [(c, (L, 1.28, th), (0, ang, 0))]
    xm, xl = (.24+X1-.16)/2, X1-.16-.24
    for sy in (-1, 1): col.append(((xm, sy*.60, H-s*xm+.53), (xl/nz, .075, 1.10*nz), (0, ang, 0)))
    return export(name, ps, col=col, meta=dict(run=round(X1, 3), ramp_run=round(Xf, 3)))

# ------------------------------------------------------------------ ladder
def ladder():
    """Caged ladder. Wall or deck face at y = 0, climbing side -Y, floor z = 0, step-off level z = 4.0, grab rails to 5.1."""
    m = "PaintDark"; A = "PaintAccent"; G = "SteelGalv"; ps = []; y = -.22; w = .235; H = 4.0
    for s in (-1, 1):
        ps.append(poly(rect(.012, H-.02, ch=0), .065, 'Y', (s*w, y-.0325, (H-.02)/2+.02), A, .003))
        g = fillet([(s*w, y, H-.10), (s*w, y, H+.10), (s*.325, y, H+.30), (s*.325, y, H+1.09), (s*.325, .05, H+1.09), (s*.325, .05, H-.02)], .10, 7)
        ps.append(sweep(dense(g, .12), .021, A, 16)); ps += [box(.030, .070, .13, (s*w, y, H-.075), A, .006, 3), *bolts([(s*(w+.015), y, H-.105), (s*(w+.015), y, H-.045)], 'X' if s > 0 else '-X', .006)]
        ps += [poly(rect(.085, .085, ch=.014), .014, 'Z', (s*.325, .05, H), m, .003)]+[bolt((s*.325+a, .05+b, H+.014), 'Z', .006) for a in (-.030, .030) for b in (-.030, .030)]
        ps += [poly([(-.030, 0), (.080, 0), (.080, .012), (-.018, .012), (-.018, .11), (-.030, .11)] if s > 0 else [(.030, 0), (-.080, 0), (-.080, .012), (.018, .012), (.018, .11), (.030, .11)], .080, 'Y', (s*(w+.012+.012+.006), y-.04, 0), m, .003)]
        ps += anchor((s*(w+.078), y, .012), .010)+bolts([(s*(w+.013), y, .055), (s*(w+.013), y, .088)], '-X' if s > 0 else 'X', .006)
        for z in (.62, 1.98, 3.34):                                                      # stand-off brackets
            ps += [poly([(y-.028, z-.030), (y+.028, z-.030), (-.012, z-.030), (-.012, z+.030), (y-.028, z+.030)], .010, 'X', (s*(w+.011)-.005, 0, 0), m, .002, 1), box(.120, .012, .130, (s*(w+.026), -.006, z), m, .003), poly([(-.012, z-.030), (-.075, z-.030), (-.012, z-.062)], .010, 'X', (s*(w+.011)-.005, 0, 0), m, .002, 1)]
            ps += bolts([(s*(w+.050), -.012, z+dz) for dz in (-.043, .043)], '-Y', .009)+bolts([(s*(w+.016), y+dy, z) for dy in (-.014, .014)], 'X' if s > 0 else '-X', .006)
    k = 14; dz = H/k
    for i in range(1, k+1):
        z = i*dz-(.012 if i == k else 0); ps.append(rod((-w-.004, y, z), (w+.004, y, z), .0125, G, 12, .08))
        for s in (-1, 1): ps.append(lathe([(.0125, 0), (.019, 0), (.0125, .007), (.0125, 0)], (s*(w-.006), y, z), '-X' if s > 0 else 'X', A, 0, 12))
        ps += [tube(.0142, .0123, .006, (x, y, z), 'X', G, 0, 12) for x in np.linspace(-.16, .154, 9)]                # knurled grip rings
    # cage: hoops from flat bar, seven vertical straps
    Rg = .36; cy = y-.33
    def hoop(z, close=True):
        o = [(-w-.006, y+.02), (-w-.018, y-.10)]+[(Rg*math.cos(a), cy+Rg*math.sin(a)) for a in np.linspace(math.pi*.93, math.pi*2.07, 23)]+[(w+.018, y-.10), (w+.006, y+.02)]
        i = [(-w-.0, y+.02), (-w-.011, y-.10)]+[((Rg-.007)*math.cos(a), cy+(Rg-.007)*math.sin(a)) for a in np.linspace(math.pi*.93, math.pi*2.07, 23)]+[(w+.011, y-.10), (w+.0, y+.02)]
        return [poly(o+i[::-1], .050, 'Z', (0, 0, z-.025), A, .0018, 1)]
    zs = [2.25, 2.95, 3.65, 4.35, 5.02]
    for z in zs[:3]: ps += hoop(z)+[bolt((s*(w+.007), y, z), 'X' if s > 0 else '-X', .007) for s in (-1, 1)]
    for z in zs[3:]:                                                                     # wider hoops clamp to the grab rails
        a = [(Rg*math.cos(t), cy+Rg*math.sin(t)) for t in np.linspace(math.pi*.93, math.pi*2.07, 23)]; b = [((Rg-.007)*math.cos(t), cy+(Rg-.007)*math.sin(t)) for t in np.linspace(math.pi*.93, math.pi*2.07, 23)]
        ps += [poly([(-.349, y+.03)]+a+[(.349, y+.03), (.342, y+.03)]+b[::-1]+[(-.342, y+.03)], .050, 'Z', (0, 0, z-.025), A, .0018, 1)]
        for s in (-1, 1): ps += [box(.030, .060, .044, (s*.334, y, z), m, .004), bolt((s*.349, y, z), 'X' if s > 0 else '-X', .007)]
    for t in np.linspace(math.pi*1.02, math.pi*1.98, 7):
        p = box(.006, .040, zs[-1]-zs[0]+.06, (Rg-.010, 0, (zs[0]+zs[-1])/2), A, .0015, 1); p.rot(z=math.degrees(t)); p.move(0, cy); ps.append(p)
        for z in zs: b = bolt((Rg, 0, z), 'X', .0055, washer=False); b.rot(z=math.degrees(t)); ps.append(b.move(0, cy))
    # step-off plate bridging ladder and deck edge
    ps += move(fine(grating(.60, .17, (0, 0, 0), pitch=.034, bar=(.005, .028), cross=.085), 'top'), 0, -.092, H)
    ps += [poly([(-.005, H-.030), (-.17, H-.030), (-.005, H-.12)], .008, 'X', (x-.004, 0, 0), m, .002, 1) for x in (-.29, .29)]
    return export("SM_Ladder_400", ps, col=[((0, -.13, 2.0), (.56, .26, 4.0)), ((0, cy-.05, 3.65), (.74, .66, 2.8))])

# ------------------------------------------------------------------ floodlights
def head(tilt=-22, emis="EmisWhite", mount=True):
    """Six-cell floodlight in a yoke. Origin = mounting face of the swivel, body goes up, light leaves towards -Y."""
    m = "PaintDark"; A = "PaintAccent"; b = []; W, Hh = .54, .40
    win = rect(W-.115, Hh-.115, ch=.03)
    b.append(poly(rect(W-.03, Hh-.03, ch=.055), .066, 'Y', (0, -.026, 0), m, .008, 3, holes=[win]))                           # cast body: lamp chamber
    b.append(poly(rect(W-.042, Hh-.042, ch=.053), .068, 'Y', (0, .034, 0), m, .012, 3))                                       # gear chamber behind a parting line
    b.append(poly(rect(W-.13, Hh-.10, ch=.050), .030, 'Y', (0, .095, 0), m, .008, 3))
    for i in range(15):                                                                                                   # cooling fins, tapered in side view
        x = -.196+.028*i; h = Hh/2-.062-(.020 if i in (0, 14) else 0)
        b.append(poly([(.110, -h), (.170, -h+.015), (.190, -h+.060), (.190, h-.060), (.170, h-.015), (.110, h)], .0055, 'X', (x-.00275, 0, 0), m, .0015, 1, slice=.3))
    for z in (-.07, .07): b.append(box(.40, .012, .012, (0, .150, z), m, .002, 1))
    b.append(poly(rect(W, Hh, ch=.060), .040, 'Y', (0, -.062, 0), m, .007, 3, holes=[win]))                                  # bezel
    b.append(poly(rect(W-.10, Hh-.10, ch=.034), .006, 'Y', (0, -.0655, 0), "Rubber", .002, 1, holes=[rect(W-.122, Hh-.122, ch=.03)]))
    for x, z in [(sx*(W/2-.026), z) for sx in (-1, 1) for z in (-.085, .085)]+[(x, sz*(Hh/2-.026)) for sz in (-1, 1) for x in (-.16, 0, .16)]: b.append(bolt((x, -.062, z), '-Y', .008))
    cells = [(x, z) for x in (-.139, 0, .139) for z in (-.070, .070)]
    b.append(poly(rect(W-.115, Hh-.115, ch=.03), .008, 'Y', (0, -.040, 0), "PlasticBlack", .001, 1, holes=[circle(.0625, c, 28) for c in cells])); fine(b[-1:], 0)
    for x, z in cells:
        b.append(lathe([(.030, .006), (.040, .012), (.054, .028), (.064, .046), (.0615, .046), (.052, .031), (.036, .016), (.030, .012), (.030, .006)], (x, .012, z), '-Y', "Stainless", .0008, 28, 1))
        b += [lathe([(0, .004), (.032, .004), (.032, .009), (.026, .016), (.012, .020), (0, .021)], (x, .012, z), '-Y', emis, 0, 24)]
    hood = [(-.030, Hh/2+.001), (-.175, Hh/2-.020), (-.178, Hh/2-.014), (-.060, Hh/2+.008), (-.028, Hh/2+.008)]
    b.append(poly(hood, W-.13, 'X', (-(W-.13)/2, 0, 0), m, .0015, 1))
    for s in (-1, 1): b.append(poly([(-.055, Hh/2-.055), (-.062, Hh/2+.002), (-.172, Hh/2-.017)], .004, 'X', (s*(W/2-.066)-.002, 0, 0), m, .001, 1))
    for z in (-.105, 0, .105):                                                                                            # guard bars
        g = fillet([(-W/2+.040, -.060, z), (-W/2+.040, -.092, z), (W/2-.040, -.092, z), (W/2-.040, -.060, z)], .018, 4); b.append(sweep(dense(g, .10), .0045, "SteelGalv", 8))
    for x in (-.0695, .0695): b.append(sweep(dense(fillet([(x, -.060, -Hh/2+.040), (x, -.0925, -Hh/2+.040), (x, -.0925, Hh/2-.040), (x, -.060, Hh/2-.040)], .018, 4), .10), .0045, "SteelGalv", 8))
    b += [cyl(.040, .030, (s*(W/2-.017), .025, 0), 'X' if s > 0 else '-X', m, .004, 28) for s in (-1, 1)]                     # trunnions
    b += [box(.17, .050, .070, (.10, .150, -Hh/2+.020), m, .006, 3), cyl(.014, .028, (.10, .150, -Hh/2-.012), '-Z', "Brass", .002, 6)]   # terminal box, gland
    b += [box(.11, .003, .022, (-.12, .1030, -.160), "SteelRaw", .001, 1)]
    fine([q for q in b if q.mat == m], .74)
    zp = .325; rot(b, x=-tilt, about=(0, .025, 0)); move(b, 0, -.025, zp); ps = b
    # yoke: pressed U from 12 mm plate
    o, t = W/2+.042, .012; U = [(-o, zp+.045), (-o, .100), (-o+.055, .045), (o-.055, .045), (o, .100), (o, zp+.045), (o-t, zp+.045), (o-t, .105), (o-.060, .057), (-o+.060, .057), (-o+t, .105), (-o+t, zp+.045)]
    ps += fine([poly(U, .075, 'Y', (0, -.0375, 0), A, .003, 2)], .72)
    for s in (-1, 1):
        ax = 'X' if s > 0 else '-X'; x = s*o
        ps += [cyl(.0375, .012, (x-s*.012, 0, zp+.045), ax, A, .003, 28), cyl(.034, .010, (x, 0, zp), ax, "SteelDark", .003, 28), *hexnut((x+s*.010, 0, zp), (s, 0, 0), .019, .016)]
        ps += bar((x+s*.022, 0, zp), (x+s*.034, -.10*math.sin(.6), zp+.10*math.cos(.6)), .0075, "SteelRaw", .002, 12)+bar((x+s*.034, -.056, zp+.082), (x+s*.040, -.082, zp+.120), .0125, "PlasticBlack", .004, 16)
        ps.append(poly([(-.030, -.004), (-.030, -.062), (.030, -.062), (.030, -.004)], .004, 'X', (x if s > 0 else x-.004, 0, zp-.055), "SteelRaw", .001, 1))
    ps += [cyl(.060, .017, (0, 0, .028), 'Z', "SteelDark", .003, 32), cyl(.075, .012, (0, 0, .016), 'Z', m, .003, 32), *hexnut((0, 0, .057), (0, 0, 1), .022, .016)]
    if mount: ps += [poly(rect(.20, .20, ch=.028), .016, 'Z', (0, 0, 0), m, .004)]+[bolt((x, y, .016), 'Z', .011) for x in (-.076, .076) for y in (-.076, .076)]
    # flexible lead from the gland to the box behind the yoke
    gx = Vector((.10, .150, -Hh/2-.040)); a = math.radians(tilt); a = -a; q = gx-Vector((0, .025, 0)); q = Vector((q.x, q.y*math.cos(a)-q.z*math.sin(a), q.y*math.sin(a)+q.z*math.cos(a)))+Vector((0, 0, zp))
    ps += [hose([q, q+Vector((.0, .012, -.030)), (.155, .150, .075), (.130, .085, .045), (.060, .066, .070)], .0085, "Rubber", pitch=.011, n=8), cyl(.013, .022, (.066, .070, .070), 'X', "Brass", .002, 6), box(.090, .045, .060, (.010, .060, .072), m, .005, 3)] if tilt > -90 else []
    return ps

def flood_head(): return export("SM_Flood_Head", head(), col=[((0, 0, .32), (.62, .34, .50))])

def flood_mast():
    """Floor-standing light mast: skid base with ballast transformer, two-stage mast with winch, cross-arm, two heads."""
    m = "PaintDark"; A = "PaintAccent"; ps = []
    for x in (-.42, .42):                                                                # skids with chamfered noses and rubber feet
        ps.append(poly([(-.56, .045), (-.50, .020), (.50, .020), (.56, .045), (.56, .100), (-.56, .100)], .080, 'X', (x-.040, 0, 0), m, .005, 2))
        for y in (-.44, .44): ps.append(box(.10, .13, .022, (x, y, .011), "Rubber", .005))
        ps += [poly(rect(.105, .040, ch=.008), .012, 'Y', (x, -.572, .072), m, .002) for _ in (0,)]
    for y in (-.36, .36): ps += [beam(.76, .075, .090, .006, .006, 'X', (0, y, .0610), m, 'BOX')]
    ps += [poly(rect(.80, .56, (0, .10), ch=.04), .008, 'Z', (0, 0, .1005), "FloorPlate", .002, 1)]+[bolt((sx*.36, y, .1085), 'Z', .009) for sx in (-1, 1) for y in (-.14, .10, .34)]
    # transformer cabinet (ballast)
    cy, cz = .19, .110; g = "PaintGreen"
    ps += [poly(rect(.54, .40, (0, cz+.20), ch4=(0, 0, .03, .03)), .30, 'Y', (0, cy-.15, 0), g, .008, 3), box(.58, .34, .018, (0, cy, cz+.409), g, .005), box(.56, .32, .030, (0, cy, cz+.012), m, .004)]
    ps += [poly(rect(.30, .30, (-.095, cz+.20), ch=.02), .010, 'Y', (0, cy-.160, 0), g, .003), *louver(.22, .10, 5, (-.095, cy-.160, cz+.125), m, .014), *bolts([(-.095+a, cy-.160, cz+.20+b) for a in (-.135, .135) for b in (-.135, .135)], '-Y', .006)]
    ps += [*sign("w_electric", .075, (-.095, cy-.162, cz+.285)), box(.13, .040, .30, (.175, cy-.168, cz+.21), "PaintGrey", .006, 3), cyl(.030, .014, (.175, cy-.188, cz+.29), '-Y', "PlasticBlack", .003, 24), box(.014, .020, .052, (.175, cy-.210, cz+.29), "PaintRed", .004, 2, rot=(0, 35, 0)), cyl(.009, .010, (.150, cy-.188, cz+.215), '-Y', "EmisAmber", .002, 16), cyl(.009, .010, (.200, cy-.188, cz+.215), '-Y', "Lens", .002, 16), cyl(.026, .030, (.175, cy-.188, cz+.13), '-Y', "PlasticBlack", .004, 20), cyl(.030, .010, (.175, cy-.190, cz+.13), '-Y', "PlasticGrey", .003, 20)]
    for x in (-.20, .20): ps.append(sweep(fillet([(x-.05, cy, cz+.415), (x-.05, cy, cz+.455), (x+.05, cy, cz+.455), (x+.05, cy, cz+.415)], .018, 4), .007, "SteelDark", 8))   # lifting bows
    # mast: outer box section with gussets, inner section, locking collar
    my = -.12
    ps += [poly(rect(.26, .22, ch=.03), .014, 'Z', (0, my, .1085), m, .004), box(.100, .100, 1.42, (0, my, .82), m, .010, 3), box(.070, .070, 1.45, (0, my, 2.05), "SteelGalv", .008, 3)]
    for a in range(4): ps += move(turn([poly([(.050, 0), (.115, 0), (.115, .02), (.058, .19), (.050, .19)], .010, 'Y', (0, -.005, 0), m, .002, 1)], 90*a), 0, my, .1225)
    ps += [bolt((x, my+y, .1225), 'Z', .010) for x in (-.105, .105) for y in (-.085, .085)]
    ps += [poly(rect(.132, .132, ch=.02), .085, 'Z', (0, my, 1.49), A, .006, 3), cyl(.012, .05, (.066, my, 1.5325), 'X', "SteelRaw", .002, 16)]+bar((.110, my-.060, 1.5325), (.110, my+.060, 1.5325), .0085, "SteelRaw", .002, 12)
    ps += [tube(.012, .0065, .010, (0, my-.0355, 1.60+.12*i), '-Y', "SteelDark", .001, 14) for i in range(9)]                # index holes
    # winch and wire
    wz = 1.02; ps += [box(.13, .012, .17, (0, my-.056, wz), m, .003)]
    for s in (-1, 1): ps += [poly(rect(.105, .15, (my-.110, wz), ch=.03), .006, 'X', (s*.056-.003, 0, 0), m, .002, 1), lathe([(0, 0), (.046, 0), (.046, .005), (0, .005)], (s*.046, my-.112, wz), 'X', "SteelRaw", .001, 28)]
    ps += [lathe([(0, -.045)]+[(.027+(.003 if i % 2 else 0), -.043+.0045*i) for i in range(20)]+[(0, .044)], (0, my-.112, wz), 'X', "SteelRaw", 0, 20)]
    ps += bar((.056, my-.112, wz), (.092, my-.112, wz), .010, "SteelRaw", .002, 14)+[box(.010, .024, .155, (.092, my-.112, wz-.065), "SteelDark", .004)]+bar((.097, my-.112, wz-.130), (.172, my-.112, wz-.130), .013, "PlasticBlack", .004, 16)
    ps += [rod((0, my-.080, wz+.015), (0, my-.062, 1.655), .003, "SteelRaw", 8, .2), cyl(.024, .020, (-.010, my-.056, 1.668), 'X', "SteelDark", .003, 20), box(.030, .040, .070, (0, my-.052, 1.640), m, .004)]
    # cross-arm and heads
    zc = 2.80; ps += [box(1.24, .070, .070, (0, my, zc), m, .008, 3), box(.15, .096, .120, (0, my, zc-.010), A, .008, 3)]+[bolt((x, my-.048, zc+z), '-Y', .009) for x in (-.052, .052) for z in (-.045, .025)]
    for s in (-1, 1):
        ps += [box(.004, .058, .058, (s*.621, my, zc), "PlasticBlack", .001, 1), poly([(.035, zc-.035), (.30, zc-.035), (.27, zc-.055), (.045, zc-.26), (.035, zc-.26)] if s > 0 else [(-.035, zc-.035), (-.30, zc-.035), (-.27, zc-.055), (-.045, zc-.26), (-.035, zc-.26)], .010, 'Y', (0, my-.005, 0), m, .002, 1)]
        ps += move(turn(head(-26 if s < 0 else -34, "EmisWarm"), 13*s), s*.40, my, zc+.035)
        ps += [hose([(s*.40+.02, my+.066, zc+.080), (s*.34, my+.085, zc-.02), (s*.18, my+.075, zc-.055), (s*.03, my+.060, zc-.16)], .0085, "Rubber", pitch=.011, n=8)]
    ps += [box(.10, .060, .10, (0, my+.064, zc-.20), "PaintGrey", .006, 3)]
    # coiled feed cable from the arm box down to the cabinet
    cc = Vector((0, my+.085, 0)); z0, z1, k = .60, zc-.25, 26; hel = [Vector((.030*math.cos(t), cc.y+.030*math.sin(t), z0+.55*(t/(2*math.pi*k)))) for t in np.linspace(0, 2*math.pi*k, k*10)]
    ps += [sweep(hel, .0055, "Rubber", 6), sweep(curve([hel[-1], hel[-1]+Vector((-.02, .0, .04)), (0, cc.y, 1.35), (0, cc.y-.01, 1.9), (0, cc.y, z1)], 8), .0055, "Rubber", 8), sweep(curve([hel[0], hel[0]+Vector((.0, .015, -.03)), (.01, cy-.06, .535)], 8), .0055, "Rubber", 8)]
    ps += [box(.036, .040, .016, (0, my+.066, z), "SteelDark", .003) for z in (1.42, 1.95, 2.40)]
    # supply lead coiled on a hook at the side, plug hanging
    hx = .285; ps += [sweep(fillet([(hx-.02, cy+.02, .46), (hx+.055, cy+.02, .46), (hx+.055, cy+.02, .49)], .012, 4), .007, "SteelDark", 8)]
    for i in range(5):
        r0 = .098+.007*(i % 3); o = .010*i; ps.append(sweep([Vector((hx+.012+o*.8, cy+.02+r0*math.sin(t)*(.80), .452-r0-.002*i+r0*1.0*math.cos(t))) for t in np.linspace(0, 2*math.pi, 33)], .0075, "Rubber", 8, caps=False))
    ps += [sweep(curve([(hx+.030, cy-.055, .33), (hx+.040, cy-.075, .27), (hx+.040, cy-.075, .215)], 6), .0075, "Rubber", 8), cyl(.021, .070, (hx+.040, cy-.075, .215), '-Z', "PaintBlue", .004, 20), cyl(.025, .016, (hx+.040, cy-.075, .165), '-Z', "PlasticBlack", .003, 20)]
    return export("SM_Flood_Mast", ps, col=[((0, 0, .06), (.92, 1.14, .12)), ((0, cy, .32), (.58, .34, .44)), ((0, my, 1.45), (.13, .13, 2.7)), ((0, my, 3.12), (1.45, .5, .62))])

# ------------------------------------------------------------------ registry
ASSETS = {
    "SM_Cat_Deck250": deck250, "SM_Cat_Deck250Solid": deck_solid, "SM_Cat_Corner": corner, "SM_Cat_Landing": landing,
    "SM_Cat_Kick_250": lambda: kick(2.5), "SM_Cat_Kick_180": lambda: kick(1.8), "SM_Cat_Kick_125": lambda: kick(1.25),
    "SM_Rail_250": lambda: rail_std(2.5, (-.625, .625), (0,)), "SM_Rail_180": lambda: rail_std(1.8, (-.45, .45)), "SM_Rail_125": lambda: rail_std(1.25, (0,)),
    "SM_Rail_060": lambda: rail_std(.60, (0,)), "SM_Rail_025": lambda: rail_std(.25, ()),
    "SM_Rail_250Bent": rail_bent, "SM_Rail_Post": rail_post, "SM_Rail_Gate": rail_gate,
    "SM_Cat_Bracket": bracket, "SM_Cat_Hanger": hanger, "SM_Cat_Platform": platform,
    "SM_Stair_400": lambda: stair("SM_Stair_400", 4.0, 20), "SM_Stair_450": lambda: stair("SM_Stair_450", 4.5, 23),
    "SM_Ladder_400": ladder, "SM_Flood_Head": flood_head, "SM_Flood_Mast": flood_mast,
}

def load(name):
    """Import an exported FBX for the assembled preview and give it back its preview materials."""
    if name in REG: return REG[name]
    old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, name+".fbx")); new = [o for o in bpy.data.objects if o not in old]; keep = None
    for o in new:
        if o.name.startswith("UCX_"): bpy.data.objects.remove(o)
        else: keep = o
    for i, s in enumerate(keep.material_slots): s.material = material(s.material.name.split(".")[0])
    keep.data.transform(keep.matrix_world); keep.matrix_world = Matrix.Identity(4)
    if keep.data.color_attributes: keep.data.color_attributes[0].name = "Col"
    REG[name] = keep; keep.hide_render = True; return keep
def inst(name, x=0, y=0, z=0, r=0):
    o = load(name).copy(); bpy.context.scene.collection.objects.link(o); o.location = (x, y, z); o.rotation_euler = (0, 0, math.radians(r)); o.hide_render = False; return o

def assembly():
    """Walkway with a turn, landing, stair, brackets, hangers and rails, as the level assembler would place it (deck level z = 4)."""
    o = []; Z = 4.0
    def A(n, x, y, z=Z, r=0): o.append(inst("SM_"+n, x, y, z, r))
    for x, d in ((1.25, "Cat_Deck250"), (3.75, "Cat_Deck250Solid")): A(d, x, 0); A("Rail_250", x, -.85, Z, 180)
    A("Rail_250", 1.25, .85); A("Rail_250Bent", 3.75, .85); A("Rail_Post", .05, -.85); A("Rail_Post", .05, .85)
    A("Cat_Corner", 5.9, 0); A("Rail_180", 5.9, .85); A("Rail_180", 6.75, 0, Z, -90); A("Rail_Post", 6.75, .85); A("Rail_Post", 5.0, -.95)
    A("Cat_Landing", 6.25, -2.15); A("Rail_250", 7.45, -2.15, Z, -90); A("Cat_Kick_250", 7.45, -2.15, Z, -90); A("Rail_Post", 7.45, -.95); A("Rail_Post", 7.45, -3.35)
    A("Rail_250", 5.05, -2.15, Z, 90); A("Cat_Kick_250", 5.05, -2.15, Z, 90); A("Rail_Post", 5.05, -3.35); A("Rail_060", 7.10, -.95); A("Rail_Post", 6.80, -.95)
    A("Stair_400", 6.25, -3.40, 0, -90)
    for sx in (-1, 1): A("Rail_060", 6.25+sx*.90, -3.35, Z, 180); A("Rail_Post", 6.25+sx*.60, -3.35)
    for x in (.6, 3.1): A("Cat_Bracket", x, .9)
    A("Cat_Hanger", 1.9, -.9, Z, 180); A("Cat_Hanger", 4.4, -.9, Z, 180)
    A("Flood_Mast", 3.0, -3.6, 0, 20); A("Cat_Platform", -2.2, -3.2, 0); A("Ladder_400", -3.45, -3.2, 0, -90)
    for y, r in ((-2.35, 0), (-4.05, 180)): A("Rail_250", -2.2, y, Z, r)
    A("Rail_180", -1.0, -3.2, Z, -90)
    for y in (-2.35, -4.05): A("Rail_Post", -1.0, y)
    return o

KEY = {}
VIEWS = {}   # name -> list of (suffix, cam, target, fov)
def views(name, *v): VIEWS[name] = v
T, SQ = (700, 1100), (1100, 1000)
views("SM_Cat_Deck250", ("", (-2.1, -2.3, 1.5), (.1, .1, -.05), 45), ("_under", (-1.6, -2.0, -1.5), (.1, 0, -.1), 50))
views("SM_Cat_Deck250Solid", ("", (-2.1, -2.0, 1.4), (.15, .1, -.05), 45))
views("SM_Cat_Corner", ("", (2.0, 2.1, 1.3), (0, 0, -.05), 47))
views("SM_Cat_Landing", ("", (-2.2, -2.7, 1.7), (0, 0, -.1), 50))
views("SM_Cat_Kick_250", ("", (-1.5, -1.6, .65), (0, 0, .04), 62)); views("SM_Cat_Kick_180", ("", (-1.1, -1.25, .55), (0, 0, .04), 62)); views("SM_Cat_Kick_125", ("", (-.8, -.95, .45), (0, 0, .04), 62))
views("SM_Rail_250", ("", (-1.3, -2.3, 1.5), (.0, 0, .58), 62)); views("SM_Rail_180", ("", (-.9, -1.9, 1.4), (0, 0, .58), 60)); views("SM_Rail_125", ("", (-.7, -1.5, 1.3), (0, 0, .58), 62))
views("SM_Rail_060", ("", (-.55, -1.2, 1.3), (0, 0, .57), 62, T)); views("SM_Rail_025", ("", (-.45, -.75, 1.25), (0, 0, .80), 55, SQ))
views("SM_Rail_250Bent", ("", (-1.0, -2.2, 1.65), (.1, .25, .55), 62)); views("SM_Rail_Post", ("", (-.75, -1.05, 1.35), (0, 0, .58), 66, T)); views("SM_Rail_Gate", ("", (-.6, -1.9, 1.35), (0, 0, .56), 50, SQ))
views("SM_Cat_Bracket", ("", (-1.75, -2.05, -.95), (0, -.82, -.78), 58, SQ)); views("SM_Cat_Hanger", ("", (-.55, 1.15, .75), (0, .04, .62), 78, T))
views("SM_Cat_Platform", ("", (-4.3, -5.6, 2.9), (0, 0, 2.05), 46, (900, 1100)))
views("SM_Stair_400", ("", (7.4, -6.6, 2.7), (2.5, 0, 2.45), 50, SQ), ("_foot", (6.3, -.75, 1.65), (4.75, .1, .55), 72)); views("SM_Stair_450", ("", (8.2, -7.0, 2.9), (2.9, 0, 2.65), 50, SQ))
views("SM_Ladder_400", ("", (-3.0, -5.2, 2.6), (0, -.3, 2.6), 54, T))
views("SM_Flood_Head", ("", (-.70, -1.02, .50), (0, 0, .29), 45), ("_back", (.75, .98, .62), (0, .02, .28), 45)); views("SM_Flood_Mast", ("", (-2.6, -4.6, 1.9), (0, 0, 1.70), 44, (900, 1100)))

if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []; opt = [a for a in args if a in ("stat", "noshot", "joints", "col")]; args = [a for a in args if a not in opt]
    if "col" in opt:                                                   # exported collision boxes over the mesh
        for n in args:
            old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=os.path.join(OUT, n+".fbx")); new = [o for o in bpy.data.objects if o not in old]; sh = []
            for o in new:
                if not o.name.startswith("UCX_"):
                    for q in o.material_slots: q.material = material(q.material.name.split(".")[0])
                    sh.append(o); continue
                V = [o.matrix_world @ v.co for v in o.data.vertices]; print(o.name, [round(min(v[k] for v in V), 3) for k in range(3)], [round(max(v[k] for v in V), 3) for k in range(3)])
                w = o.modifiers.new("w", 'WIREFRAME'); w.thickness = .014; o.data.materials.clear(); o.data.materials.append(material("EmisRed")); sh.append(o)
            _, cam, tgt, fov, *res = VIEWS[n][0]; shot("catwalk_col_"+n[3:], cam, tgt, sh, fov, res[0] if res else (1280, 720), 24, key=.3, ambient=.5)
            for o in new: bpy.data.objects.remove(o)
    elif "assembly" in args:
        o = assembly(); LL = [((-2, -6, 9), 900, (.75, .85, 1), 3), ((9, -7, 7), 700, (1, .9, .78), 2.5), ((3, 3, 8), 500, (.8, .9, 1), 2)]
        def S(n, cam, tgt, fov=70, amb=.45, res=(1280, 720), fig=()): shot("catwalk_"+n, cam, tgt, o+list(fig), fov, res, 48, lights=LL, ambient=amb)
        if "joints" in opt:
            S("j_foot", (3.9, -.10, 4.95), (3.3, -.85, 4.05), 60); S("j_stairtop", (6.0, -2.0, 5.65), (6.45, -3.6, 4.2), 75); S("j_stairhead", (7.3, -4.9, 3.7), (6.5, -3.4, 4.0), 60)
            S("j_bracket", (1.6, -.9, 3.0), (.6, .6, 3.7), 65); S("j_hanger", (2.5, -1.7, 4.7), (1.9, -.9, 4.1), 55); S("j_corner", (6.0, -.3, 5.4), (6.75, .85, 4.5), 65)
            S("j_ladder", (-2.5, -3.0, 5.6), (-3.6, -3.2, 4.3), 75); S("j_edge", (5.6, 2.0, 4.6), (4.9, .8, 3.95), 55)
        else:
            f = [figure((4.6, -.35, Z_), 90) for Z_ in (4.0,)]+[figure((4.6, -4.2, 0))]
            S("assembly", (-4.2, -11.2, 2.7), (2.5, -1.4, 3.05), 60, .35, (1600, 900), f); S("walk", (.25, .1, 5.65), (6.2, -.35, 4.75), 78, .45, (1600, 900))
    else:
        for n in (args or ASSETS):
            STAT.clear(); ob = ASSETS[n]()
            if "stat" in opt:
                for c, t, m_, d in sorted(STAT.values(), key=lambda v: -v[1])[:14]: print(f"   {t:7d} tris  x{c:3d}  {m_:12s} {d}")
            for suf, cam, tgt, fov, *res in (() if "noshot" in opt else VIEWS.get(n, ())): shot("catwalk_"+n[3:]+suf, cam, tgt, [ob], fov, res[0] if res else (1280, 720), 40, key=KEY.get(n, .48), floor="under" not in suf, ambient=.22)
