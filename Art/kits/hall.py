"""Separation hall shell kit. 25 x 25 m, bays 5.0 m, hall floor = level -4, decks at 0 / +4.5 / +9, roof +14.

Wall modules: origin bottom centre of the front plane y = 0, structure back to +0.5, front faces -Y.
Buttresses (0.9 wide) stand on the bay lines and cover every module joint, so the read width of a module is 4.1 m.
Run: python Tools/bl.py Art/kits/hall.py [asset names] [--views=a,b]"""
import sys
from hs import *
reset(23)
BAY = 5.0
ASSETS = {}
def asset(f): ASSETS["SM_Hall_"+f.__name__] = f; return f

# ================================================================== kit helpers
import hs as _hs
def fillet(pts, r, n=8):
    """Round polyline corners. Local version: hs.fillet scales the arc with Vector.slerp, which returns unit vectors (1 m bends)."""
    P = [Vector(p) for p in pts]; out = [P[0]]
    for a, b, c in zip(P, P[1:], P[2:]):
        u, v = (a-b), (c-b); lu, lv = u.length, v.length; u.normalize(); v.normalize(); ang = u.angle(v, math.pi)
        if ang > math.pi-.01: out.append(b); continue
        d = min(r/math.tan(ang/2), lu*.49, lv*.49); rr = d*math.tan(ang/2); ctr = b+(u+v).normalized()*(rr/math.sin(ang/2)); s, e = b+u*d-ctr, b+v*d-ctr
        w = s.angle(e, 0)
        for i in range(n+1): out.append(ctr+(s*math.sin((1-i/n)*w)+e*math.sin(i/n*w))/math.sin(w) if w > 1e-4 else b)
    out.append(P[-1]); return out
_hs.fillet = fillet     # pipe() resolves the name in its own module
_fin = _hs._finish_part
def _finish(p, slot_i, pid):
    """Small parts are all edge: damp their wear mask so knobs and levers keep their paint colour."""
    me = _fin(p, slot_i, pid)
    if p.raw and len(p.me.polygons) != 38:      # sheets, lofts and sweeps: no rim wear smeared along their long faces (38 = hex bolt)
        a = me.attributes["wear"].data; a.foreach_set("value", np.full(len(a), .35, np.float32))
    if not p.raw and len(p.me.vertices):
        c = np.empty(len(p.me.vertices)*3, np.float32); p.me.vertices.foreach_get("co", c); c = c.reshape(-1, 3); m = sorted((c.max(0)-c.min(0)).tolist()); m, thin = m[1], m[0]
        f = float(np.interp(m, [.03, .10, .25], [.60, .76, 1.0]))*(.86 if thin < .07 else 1)*p.me.get("wk", 1)
        if p.mat == "Concrete": f *= .80      # chipped arrises, not blast marks round every tie hole
        if thin < .07 and p.mat in ("Stainless", "SteelRaw", "SteelGalv", "SteelDark"): f *= .68      # bare metal trim: soft polish, no blotches
        if p.mat in ("Rubber", "PlasticBlack", "PlasticGrey", "Glass", "Lens", "Rust"): f = 0      # nothing to chip off
        if f < 1: a = me.attributes["wear"].data; w = np.empty(len(a), np.float32); a.foreach_get("value", w); a.foreach_set("value", w*f)
    return me
_hs._finish_part = _finish
def soft(ps, k=.6):
    """Scale the wear mask of a few parts (turned caps, hubs)."""
    for q in flat(ps): q.me["wk"] = k
    return ps
def cut(q, *planes):
    """Extra support cuts on a part before bevelling: (axis 0-2, local coordinate). Keeps edge wear tight beside inner outlines."""
    bm = bmesh.new(); bm.from_mesh(q.me)
    for ax, v in planes:
        no = Vector((ax == 0, ax == 1, ax == 2)); co = q.M.inverted() @ (Vector((0, 0, 0))+no*v); bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], dist=1e-5, plane_co=co, plane_no=no)
    bm.to_mesh(q.me); bm.free(); return q
def _refine(pr, e=.032, closed=False, k0=2.6):
    """Insert support points close to the corners of a profile so edge wear stays tight on wide faces."""
    out = []; n = len(pr)
    for i in range(n if closed else n-1):
        a, b = Vector(pr[i]), Vector(pr[(i+1) % n]); L = (b-a).length; out.append(tuple(a))
        if L > e*k0:
            m = int((L-2*e)/.30); out += [tuple(a.lerp(b, e/L))]+[tuple(a.lerp(b, (e+(L-2*e)*k/(m+1))/L)) for k in range(1, m+1)]+[tuple(a.lerp(b, 1-e/L))]
    if not closed: out.append(tuple(pr[-1]))
    return out

def _loops(rings, mat, bv, seg, slice, smooth=32, closed=False, caps=True):
    """Solid from equal-length vertex rings."""
    bm = bmesh.new(); V = [[bm.verts.new(p) for p in r] for r in rings]; n = len(V[0])
    for a, b in list(zip(V, V[1:]))+([(V[-1], V[0])] if closed else []):
        for i in range(n): bm.faces.new((a[i], a[(i+1) % n], b[(i+1) % n], b[i]))
    if not closed and caps: bm.faces.new(V[0][::-1]); bm.faces.new(V[-1])
    return Part(_me(bm), mat, bv, seg, slice=slice, smooth=smooth)
from hs import _me, _axis

def coffer(w, h, prof, at=(0, 0, 0), mat="PaintGrey", ch=0.0, bv=.005, seg=2, closed=False, slice=.3, refine=True):
    """Rectangular lathe facing -Y: prof = [(inset, out)], inset scalar or (left, right, bottom, top), out = towards the viewer.
    Open profile = capped panel (first loop is the back); closed = picture-frame ring. ch scalar or (bl, br, tr, tl)."""
    P = [((i,)*4 if not isinstance(i, (tuple, list)) else tuple(i))+(o,) for i, o in prof]
    if refine: P = _refine(P, closed=closed)
    if not closed:
        l, r, b, t, o = P[-1]
        if min(w-l-r, h-b-t) > .16: P = P+[(l+.032, r+.032, b+.032, t+.032, o)]
    c4 = ch if isinstance(ch, (tuple, list)) else (ch,)*4; R_ = []; k = 2-math.sqrt(2)
    for l, r, b, t, o in P:
        x0, x1, z0, z1 = -w/2+l, w/2-r, -h/2+b, h/2-t; q = []
        cs = [max(.0015, c-k*m) if c else 0 for c, m in zip(c4, ((l+b)/2, (r+b)/2, (r+t)/2, (l+t)/2))]
        q += [(x0, z0+cs[0]), (x0+cs[0], z0)] if cs[0] else [(x0, z0)]
        q += [(x1-cs[1], z0), (x1, z0+cs[1])] if cs[1] else [(x1, z0)]
        q += [(x1, z1-cs[2]), (x1-cs[2], z1)] if cs[2] else [(x1, z1)]
        q += [(x0+cs[3], z1), (x0, z1-cs[3])] if cs[3] else [(x0, z1)]
        R_.append([(x, -o, z) for x, z in q])
    return _loops(R_, mat, bv, seg, slice, closed=closed).move(*at)

def swage(w, h, d=.012, at=(0, 0, 0), mat="PaintGrey", bv=.004):
    """Pressed bead with sloped flanks and chamfered ends."""
    return coffer(w, h, [(0, 0), (d*1.1, d)], at, mat, ch=min(w, h)*.36, bv=bv, refine=False)

def prof_x(pts, x0, x1, mat, bv=.006, seg=2, slice=.3):
    """Outline in (y, z) extruded from x0 to x1."""
    return poly(_refine(pts, .030, True, 2.3) if bv > .003 else pts, x1-x0, 'X', (x0, 0, 0), mat, bv, seg, slice=slice)

def bx(x0, x1, y0, y1, z0, z1, mat="PaintGrey", bv=.006, seg=2, slice=.3):
    return box(x1-x0, y1-y0, z1-z0, ((x0+x1)/2, (y0+y1)/2, (z0+z1)/2), mat, bv, seg, slice=slice)

def strut(a, b, w, h, mat="PaintDark", kind='BOX', t=.010, up=(0, 0, 1), slice=.6, bv=None):
    """Rolled section or solid bar between two points; h is measured along `up`."""
    a, b = Vector(a), Vector(b); d = (b-a); L = d.length; d.normalize(); u = Vector(up); u = (u-d*u.dot(d))
    if u.length < 1e-3: u = Vector((0, 1, 0))-d*d.y
    u.normalize(); s = u.cross(d); p = beam(L, h, w, t, t, 'X', mat=mat, kind=kind); p.slice = slice
    p.bv = bv if bv is not None else (min(.008, .2*min(w, h)) if kind == 'BOX' else t*.35)
    m = Matrix((d, s, u)).transposed().to_4x4(); m.translation = (a+b)/2; p.M = m @ p.M; return p

def orient(parts, at, d):
    """Place parts authored along +Z so that +Z follows d."""
    m = Matrix.Translation(Vector(at)) @ Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()).to_matrix().to_4x4()
    for p in flat(parts): p.M = m @ p.M
    return flat(parts)

def arc(profile, a0, a1, n, mat, bv=.006, seg=2, slice=9, refine=True):
    """Solid of revolution between two angles (degrees); profile = closed (radius, z) outline."""
    pr = _refine(profile, closed=True) if refine else profile
    T = [a0+(a1-a0)*i/n for i in range(n+1)]; e = math.degrees(.034/max(q[0] for q in pr))
    if refine and (a1-a0)/n > 2.2*e: T = [T[0], T[0]+e]+T[1:-1]+[T[-1]-e, T[-1]]      # support rings keep the end wear tight
    R_ = [[(r*math.cos(t), r*math.sin(t), z) for r, z in pr] for t in map(math.radians, T)]
    return _loops(R_, mat, bv, seg, slice)

def ringpart(profile, n, mat, bv=.006, seg=2):
    """Full revolution of a closed (r, z) outline with tight wear rows."""
    pr = _refine(profile, closed=True); return lathe(pr+[pr[0]], mat=mat, bv=bv, n=n, seg=seg, slice=9)

def corrugated(w, l, pitch=.25, depth=.06, t=.004, at=(0, 0, 0), mat="PaintDark", axis='Y', crown=.45, seglen=2.5):
    """Trapezoidal sheet with rounded bends, spans w across the ribs and l along them (centred). axis = rib direction.
    'Y' lies flat (ribs along Y, up = +Z); 'Z' stands (ribs vertical, crests to -Y)."""
    n = max(1, round(w/pitch)); p = w/n; a = p*crown/2; f = p*(.5-crown)/1.0; e = min(.012, a*.4); top = []
    for i in range(n):
        x = -w/2+p*i
        for u, v in ((0, 0), (a*.5-e, 0), (a*.5, depth*.03), (a*.5+e*.7, depth*.12), (p/2-a*.5-e*.7, depth*.88), (p/2-a*.5, depth*.97), (p/2-a*.5+e, depth),
                     (p/2+a*.5-e, depth), (p/2+a*.5, depth*.97), (p/2+a*.5+e*.7, depth*.88), (p-a*.5-e*.7, depth*.12), (p-a*.5, depth*.03), (p-a*.5+e, 0)): top.append((x+u, v))
    top.append((w/2, 0)); k = max(1, int(l/seglen)); R_ = []
    bm = bmesh.new()
    def pt(x, v, s): return (x, s, v) if axis == 'Y' else (x, -v, s)
    for off in (0, -t):
        R_.append([[bm.verts.new(pt(x, v+off, -l/2+l*j/k)) for x, v in top] for j in range(k+1)])
    for o in R_:
        for j in range(k):
            for i in range(len(top)-1): bm.faces.new((o[j][i], o[j][i+1], o[j+1][i+1], o[j+1][i]))
    A, B_ = R_
    for j in (0, k):
        for i in range(len(top)-1): bm.faces.new((A[j][i], A[j][i+1], B_[j][i+1], B_[j][i]))
    for i in (0, len(top)-1):
        for j in range(k): bm.faces.new((A[j][i], A[j+1][i], B_[j+1][i], B_[j][i]))
    return Part(_me(bm), mat, 0, raw=True, smooth=60).move(*at)

def bolt_frame(w, h, nx, nz, at=(0, 0, 0), r=.010, mat="SteelDark"):
    """Bolts along a rectangle in the XZ plane, facing -Y."""
    q = [(x, 0, s*h/2) for x in np.linspace(-w/2, w/2, nx) for s in (-1, 1)]+[(s*w/2, 0, z) for z in np.linspace(-h/2, h/2, nz)[1:-1] for s in (-1, 1)]
    return move(bolts(q, '-Y', r, mat), *at)

def dial(r, at, ang=-40, mat="Stainless"):
    ps = [tube(r, r*.87, r*.5, (0, 0, 0), '-Y', mat, .0015, 28), cyl(r*.9, r*.26, (0, 0, 0), '-Y', "PaintWhite", 0, 28)]
    for i in range(9): ps.append(box(r*.045, .002, r*.17, (0, -r*.27, r*.68), "PlasticBlack", 0).rot(y=-120+30*i))
    ps += [box(r*.06, .003, r*.85, (0, -r*.31, r*.25), "PaintRed", 0).rot(y=ang), cyl(r*.11, r*.10, (0, -r*.26, 0), '-Y', "SteelDark", .001, 12)]
    return move(ps, *at)

def led(at, mat="EmisGreen", r=.011):
    return move([tube(r*1.5, r*.9, r*.9, (0, 0, 0), '-Y', "SteelDark", .001, 16), lathe([(0, 0), (r, 0), (r, r*.7), (r*.6, r*1.25), (0, r*1.4)], (0, 0, 0), '-Y', mat, .001, 14)], *at)

def latch(at, s=1.0):
    """Quarter-turn compression latch."""
    return move([coffer(.052*s, .095*s, [(0, 0), (0, .006*s), (.006*s, .010*s)], mat="SteelRaw", ch=.014*s, bv=.0015, refine=False), cyl(.013*s, .02*s, (0, -.008*s, .018*s), '-Y', "SteelDark", .002, 16),
                 box(.018*s, .010*s, .062*s, (0, -.026*s, -.004*s), "SteelDark", .003)], *at)

def handle(at, L=.14, r=.007, d=.045, vertical=True, mat="SteelDark"):
    q = [(0, 0, -L/2), (0, -d, -L/2), (0, -d, L/2), (0, 0, L/2)]; ps = [sweep(fillet(q, .018, 5), r, mat, 10)]
    ps += [cyl(r*1.9, .006, (0, 0, s*L/2), '-Y', mat, .0015, 14) for s in (-1, 1)]
    if not vertical: rot(ps, y=90)
    return move(ps, *at)

def hinge(at, h=.10, mat="SteelDark"):
    ps = [cyl(.010, h*.31, (0, -.008, -h/2+h*.345*i), 'Z', mat, .0015, 14) for i in range(3)]+[box(.055, .005, h*.92, (0, -.0025, 0), mat, .001)]
    return move(ps+bolts([(s*.019, -.005, z*h) for s in (-1, 1) for z in (-.3, .3)], '-Y', .0045), *at)

def gland(at, r=.014, axis='-Z', mat="SteelDark"):
    ps = [cyl(r*1.55, r*.7, (0, 0, 0), 'Z', mat, .0015, 6), cyl(r*1.35, r*1.1, (0, 0, r*.7), 'Z', mat, .002, 6), lathe([(0, r*1.8), (r*1.15, r*1.8), (r*1.05, r*2.6), (0, r*2.6)], mat="Rubber", bv=.001, n=14)]
    for p in ps: p.M = _axis(axis) @ p.M
    return move(ps, *at)

def jbox(w, h, d, at, mat="PaintGrey", glands=3, g=.013, lid=True):
    """Gasketed enclosure on the wall, back at at.y, centred in x, z."""
    ps = [coffer(w, h, [(0, 0), (0, d*.72), (.008, d*.76)], mat=mat, ch=.012, bv=.003), coffer(w-.016, h-.016, [(0, d*.76), (0, d*.80)], mat="Rubber", ch=.010, bv=0, refine=False),
          coffer(w, h, [(0, d*.80), (0, d*.93), (.012, d), ], mat=mat, ch=.012, bv=.003)]
    ps += [cyl(.009, .006, (sx*(w/2-.026), -d, sz*(h/2-.026)), '-Y', "SteelRaw", .0015, 12) for sx in (-1, 1) for sz in (-1, 1)]
    ps += [box(.03, .012, .05, (sx*(w/2+.010), -.006, sz*(h/2-.05)), "SteelGalv", .002) for sx in (-1, 1) for sz in (-1, 1)]
    if glands: ps += [gland((x, -d*.38, -h/2), g) for x in np.linspace(-w*.32, w*.32, glands)]
    return move(ps, *at)

def ubolt(r, d=.012, mat="SteelGalv"):
    """U-bolt round a pipe along Z at the origin, legs go to +Y."""
    q = [(r+d*.5, r*1.3, 0)]+[((r+d*.5)*math.cos(a), -(r+d*.5)*math.sin(a), 0) for a in np.linspace(0, math.pi, 13)]+[(-r-d*.5, r*1.3, 0)]
    return [sweep(q, d*.5, mat, 8)]

def strutrail(L, at=(0, 0, 0), axis='X', s=.041, mat="SteelGalv", lips='-Y'):
    """Slotted C-strut, open towards -Y, centred on length; front face at at.y."""
    t = s*.10; o = [(0, -s/2), (s, -s/2), (s, s/2), (0, s/2), (0, s*.24), (t, s*.24), (t, s/2-t), (s-t, s/2-t), (s-t, -s/2+t), (t, -s/2+t), (t, -s*.24), (0, -s*.24)]
    p = poly(o, L, 'X', (-L/2, 0, 0), mat, t*.3, 1, slice=.5)
    if axis == 'Z': p.rot(y=90)
    return p.move(*at)

def ladderrack(L, w=.30, at=(0, 0, 0), mat="SteelGalv", rung=.30, h=.06):
    """Vertical cable ladder, centred on length, back at y = 0, rungs face -Y."""
    ps = []
    for s in (-1, 1): p = beam(L, w=h, h=.022, tw=.0035, tf=.0035, axis='X', mat=mat, kind='C'); p.slice = .6; ps.append(p.rot(y=90).rot(z=0).move(s*w/2, -h/2, 0))
    n = int(L/rung)
    for i in range(n): ps.append(box(w, .018, .030, (0, -h*.45, -L/2+rung*(i+.5)), mat, .003, 1, slice=9))
    return move(ps, *at)

def riser_cables(z0, z1, xs, y, r=(.010, .02), mats=("Rubber", "Rubber", "PlasticGrey"), wob=.006):
    """Vertical cables with a slightly hand-laid course."""
    out = []; n = max(3, int((z1-z0)/.3))
    for i, x in enumerate(xs):
        q = [(x+R(-wob, wob)*(0 < k < n), y+R(-.3, .3)*wob*(0 < k < n), z0+(z1-z0)*k/n) for k in range(n+1)]
        out.append(sweep(curve(q, 3), R(*r), mats[i % len(mats)], 10))
    return out

def gate_valve(r, at, wheel=.11, reach=.20, mat="PaintGreen", wheelmat="PaintRed"):
    """Flanged gate valve on a vertical pipe, bonnet and wheel towards -Y."""
    L = r*2.2+.07; ps = [lathe([(r*.96, -L), (r*1.12, -L), (r*1.15, -L*.55), (r*1.55, -L*.25), (r*1.6, 0), (r*1.55, L*.25), (r*1.15, L*.55), (r*1.12, L), (r*.96, L), (r*.96, -L)], mat=mat, bv=.006, n=28, seg=3)]
    for s in (-1, 1): ps += flange(r, (0, 0, s*L), 'Z', "SteelRaw", .016, 8)
    ps += [lathe([(0, 0), (r*1.0, 0), (r*.95, r*1.55), (r*1.45, r*1.6), (r*1.45, r*1.95), (r*.9, r*2.0), (r*.55, r*2.6), (r*.4, reach-.03), (0, reach-.03)], (0, 0, 0), '-Y', mat, .005, 24, 3)]
    ps += [bolt((r*1.2*math.cos(a), -r*1.95, r*1.2*math.sin(a)), '-Y', .008) for a in np.linspace(0, 2*math.pi, 7)[:-1]]
    ps += [cyl(.011, .05, (0, -reach+.04, 0), '-Y', "SteelRaw", .001, 14)]+handwheel(wheel, (0, -reach, 0), '-Y', wheelmat)
    return move(ps, *at)

# ---------------- shared wall anatomy
def skin(H, hole=None):
    """Dark hull plate behind the module, exact bay width. hole = (w, h, cz)."""
    if not hole: return [box(BAY, .05, H, (0, .475, H/2), "PaintDark", 0, slice=1.2)]
    w, h, c = hole; e = .003; b = c-h/2 <= .001; w += 2*e; h, c = (h+e, c+e/2) if b else (h+2*e, c)
    if c-h/2 <= .001: o = [(-BAY/2, 0), (-w/2, 0), (-w/2, h), (w/2, h), (w/2, 0), (BAY/2, 0), (BAY/2, H), (-BAY/2, H)]; return [poly(o, .05, 'Y', (0, .45, 0), "PaintDark", 0, slice=1.2)]
    return [poly(rect(BAY, H, (0, H/2)), .05, 'Y', (0, .45, 0), "PaintDark", 0, holes=[rect(w, h, (0, c))], slice=1.2)]

def girder(z0, z1, out=.10, stiff=.625, x0=-BAY/2, x1=BAY/2, mat="PaintDark", web=.03, skip=()):
    """Horizontal plate girder set in the wall: web, flanges, tapered stiffeners, welds, bolts."""
    h = z1-z0; ps = [bx(x0, x1, web, web+.02, z0+.02, z1-.02, mat, .002), bx(x0, x1, -out, .40, z1-.026, z1, mat, .005), bx(x0, x1, -out*.86, .40, z0, z0+.022, mat, .005)]
    n = int((x1-x0)/stiff)
    for i in range(n+1):
        x = x0+(x1-x0-stiff*n)/2+stiff*i
        if any(a < x < b for a, b in skip) or abs(x) > BAY/2-.02: continue
        ps.append(poly([(web, z0+.022), (-out*.76, z0+.022), (-out*.76, z0+.06), (-out*.38, z0+h*.36), (-out*.38, z1-h*.36), (-out*.9, z1-.065), (-out*.9, z1-.026), (web, z1-.026)], .014, 'X', (x-.007, 0, 0), mat, .003))
        ps.append(weld((x+.010, web-.002, z0+.03), (x+.010, web-.002, z1-.03), .006, mat))
    ps += bolt_line((x0+.16, -out*.52, z0), (x1-.16, -out*.52, z0), n*2, '-Z', .011)
    return ps

def kick(x0, x1, h=.34, out=.13, mat="PaintDark", vents=()):
    """Projecting kick plinth with toe recess; bolts on the sloped top."""
    ps = [prof_x([(.40, 0), (-out+.035, 0), (-out+.035, .07), (-out, .10), (-out, h-.10), (-.03, h), (.40, h)], x0, x1, mat, .007, 3)]
    k = max(2, int((x1-x0)/.6)); ps += bolt_line((x0+.10, -out, h-.16), (x1-.10, -out, h-.16), k, '-Y', .011)
    for c in vents: ps += [coffer(.5, .11, [(0, -.02), (0, .006), (.012, .006), (.012, -.02)], (c, -out, .175), "PaintDark", ch=.02, bv=.002, closed=True, refine=False)]+[box(.46, .006, .010, (c, -out-.002, .175+z), "SteelDark", .001) for z in (-.028, 0, .028)]
    return ps

def hullpanel(w, h, at, mat="PaintGrey", style="field", ch=.07, nx=4, nz=3, t=.036):
    """Pressed hull panel. style: field = sunk pan with beads, plain = raised crown, ribs = vertical beads."""
    if style == "field":
        ps = [coffer(w, h, [(0, 0), (0, t), (.085, t), (.085+t*.8, t*.28)], mat=mat, ch=ch, bv=.006, seg=3)]; y = -t*.28; iw, ih = w-.30, h-.30
        n = 3 if h > 1.2 else 2; ps += [swage(iw*(1 if i else .62), .055, .017, ((0 if i else -iw*.19), y+.0005, -ih/2+.06+.115*(n-1-i)), mat) for i in range(n)]
        ps += [swage(iw, .055, .017, (0, y+.0005, ih/2-.04), mat)]
    elif style == "ribs":
        ps = [coffer(w, h, [(0, 0), (0, t*.6), (.08, t*.6), (.105, t)], mat=mat, ch=ch, bv=.006, seg=3)]; k = max(2, int((w-.24)/.22)); y = -t
        ps += [swage(.07, h-.42, .020, (-(w-.36)/2+(w-.36)*i/(k-1), y+.0005, 0), mat) for i in range(k)]; ps = ps
    else:
        ps = [coffer(w, h, [(0, 0), (0, t*.55), (.075, t*.55), (.075+t*.7, t*1.2)], mat=mat, ch=ch, bv=.006, seg=3)]
    yb = {"field": -t, "ribs": -t*.6, "plain": -t*.55}[style]
    q = bolt_frame(w-.085, h-.085, nx, nz, (0, yb, 0), .010)
    c = (ch if not isinstance(ch, tuple) else max(ch))
    if c > .05: q = [b for b in q if not (abs(abs(b.M.translation.x)-(w-.085)/2) < .002 and abs(abs(b.M.translation.z)-(h-.085)/2) < .002)]+[bolt((sx*(w/2-.0425-c*.42), yb, sz*(h/2-.0425-c*.42)), '-Y', .010) for sx in (-1, 1) for sz in (-1, 1)]
    return move(ps+q, *at)

def conc(x0, x1, z0, z1, y=0.0, ties=(2, 2), plug=.35):
    """Cast wall panel with formwork joint, chamfer and tie-rod holes."""
    w, h = x1-x0-.016, z1-z0-.016; y += R(-.003, .003); xs = np.linspace(-w/2+min(.28, w*.25), w/2-min(.28, w*.25), ties[0]) if ties[0] > 1 else [0]
    zs = np.linspace(-h/2+min(.24, h*.25), h/2-min(.24, h*.25), ties[1]) if ties[1] > 1 else [0]
    holes = [circle(.020, (x, z), 14) for x in xs for z in zs]; c = ((x0+x1)/2, y, (z0+z1)/2)
    ps = [poly(rect(w, h), .07, 'Y', c, "Concrete", .010, 2, holes=holes, slice=.22)]
    for x in xs:
        for z in zs: ps.append(cyl(.0195, .01, (c[0]+x, y+(.012 if R(0, 1) < plug else .055), c[2]+z), '-Y', "PlasticGrey" if R(0, 1) < .6 else "Rust", .002, 14))
    return ps
def conc_back(x0, x1, z0, z1): return bx(x0, x1, .066, .452, z0, z1, "Concrete", 0, slice=.6)
def castrail(x0, x1, z, y=-.004):
    """Cast-in anchor channel flush with the concrete."""
    return [strutrail(x1-x0, ((x0+x1)/2, y, z), 'X', .050)]
def kerb(x0, x1, h=.42, out=.14):
    ps = [prof_x([(.45, 0), (-out, 0), (-out, h-.13), (-.035, h), (.45, h)], x0, x1, "Concrete", .012, 3)]
    ps += [prof_x([(-out-.004, h-.21), (-out-.004, h-.128), (-out+.055, h-.052), (-out+.060, h-.060), (-out+.004, h-.134), (-out+.004, h-.21)], x0, x1, "SteelGalv", .0015, 1)]
    return ps+bolt_line((x0+.18, -out-.004, h-.175), (x1-.18, -out-.004, h-.175), max(2, int((x1-x0)/.55)), '-Y', .009)
def conduit(pts, r=.017, mat="SteelGalv", clips=(), axis='X'):
    """Conduit with couplings and saddle clips at given points (clip block reaches back to y = 0)."""
    ps = pipe(pts, r, mat, 4, weld=False); V = [Vector(p) for p in pts]
    for a, b in zip(V, V[1:]):
        if (b-a).length > .8: ps += orient([cyl(r*1.28, .06, (0, 0, -.03), 'Z', mat, .002, 14)], a.lerp(b, .5), b-a)
    for c in clips:
        c = Vector(c); s = (.026, .10+0*c.y, r*2+.05) if axis == 'X' else (r*2+.05, .10, .026); d = max(.004, -c.y-r)
        ps += [box(s[0] if axis == 'X' else r*2+.04, d+r, r*2+.04 if axis == 'X' else .026, (c.x, c.y+(d+r)/2, c.z), "SteelDark", .003)]
        ps += orient([tube(r+.005, r*.98, .026, (0, 0, -.013), 'Z', "SteelGalv", .001, 14)], c, (1, 0, 0) if axis == 'X' else (0, 0, 1))
    return ps

# ================================================================== lower wall (level -4)
def pipechase(cx, w=1.40, H=3.15):
    """Recessed pipe chase in the retaining wall: brine lines leave wall sleeves, drop through isolating gear into the floor trench."""
    ps = [bx(cx-w/2, cx+w/2, .36, .44, 0, H, "PaintDark", .004)]
    for s in (-1, 1): ps.append(bx(cx+s*w/2-.011, cx+s*w/2+.011, -.01, .37, 0, H, "PaintDark", .003))
    ps.append(bx(cx-w/2, cx+w/2, -.01, .37, H-.022, H, "PaintDark", .003))
    o = [(-w/2-.10, 0), (-w/2, 0), (-w/2, H-.10), (-w/2+.10, H), (w/2-.10, H), (w/2, H-.10), (w/2, 0), (w/2+.10, 0), (w/2+.10, H+.02), (w/2+.02, H+.10), (-w/2-.02, H+.10), (-w/2-.10, H+.02)]
    ps.append(poly(o, .022, 'Y', (cx, -.026, 0), "PaintDark", .005, slice=.25))
    ps += bolts([(cx+s*(w/2+.05), -.026, z) for s in (-1, 1) for z in np.arange(.55, H, .52)]+[(cx+x, -.026, H+.05) for x in (-.45, 0, .45)], '-Y', .011)
    # wall plate with link-seal sleeves
    ps.append(coffer(w-.10, .62, [(0, 0), (0, .02), (.02, .026)], (cx, .362, 2.68), "SteelDark", ch=.05, bv=.003)); ps += bolt_frame(w-.18, .54, 5, 2, (cx, .336, 2.68), .011)
    P = ((-.44, .084, 2.66, "SteelGalv"), (-.10, .057, 2.74, "SteelGalv"), (.18, .057, 2.62, "PaintGrey"))
    yc = .155
    for x, r, z, m in P:
        X = cx+x; ps += pipe([(X, .42, z), (X, yc, z), (X, yc, -.03)], r, m, 1.2)
        ps += move(flange(r+.012, (0, 0, 0), '-Y', "SteelDark", .016, 8, False), X, .336, z)
        ps += [tube(r+.045, r*.99, .03, (X, yc, 0), 'Z', "SteelDark", .004, 28), tube(r+.02, r*.99, .012, (X, yc, .03), 'Z', "Rubber", .003, 28)]
    X = cx-.44; ps += move(flange(.084, (0, 0, 0), 'Z', "SteelGalv", .02, 12), X, yc, 2.02); ps += [tube(.0865, .083, .16, (X, yc, 1.62), 'Z', "PaintBlue", .001, 32)]
    ps += move(flange(.084, (0, 0, 0), 'Z', "SteelGalv", .02, 12), X, yc, .55)
    # gauge on a weldolet
    ps += pipe([(X, yc-.08, 1.50), (X, .015, 1.50), (X, .015, 1.60)], .009, "Brass", 1.5)+[cyl(.018, .025, (X, yc-.075, 1.50), '-Y', "SteelRaw", .002, 6)]+dial(.052, (X, .022, 1.665), 35)
    ps += gate_valve(.057, (cx-.10, yc, 1.12), .115, .215); ps += [tube(.0595, .056, .12, (cx-.10, yc, 1.75), 'Z', "PaintBlue", .001, 24)]
    # insulated sample return
    X = cx+.18; ps += [lathe([(.05, .46), (.088, .46), (.093, .475), (.093, 2.02), (.088, 2.035), (.05, 2.035)], (X, yc, 0), 'Z', "Foil", .004, 40, slice=.3)]
    for z in (.62, .98, 1.34, 1.70, 1.94): ps += [tube(.0955, .092, .018, (X, yc, z), 'Z', "Stainless", .001, 28), box(.022, .012, .026, (X+.03, yc-.094, z+.009), "Stainless", .002)]
    # spare sleeve, blinded
    ps += move(flange(.084, (0, 0, 0), '-Y', "SteelDark", .02, 12, False), cx+.48, .336, 2.68)+[cyl(.128, .018, (cx+.48, .314, 2.68), '-Y', "SteelGalv", .004, 32)]
    ps += [handle((cx+.48, .296, 2.68), .10, .006, .03, False)]
    # supports: strut frame + u-bolts
    for z in (.80, 2.22):
        ps.append(strutrail(w-.05, (cx, yc+.095, z), 'X', .041)); ps += [box(.05, .07, .10, (cx+s*(w/2-.035), yc+.12, z), "SteelGalv", .004) for s in (-1, 1)]
        for x, r, *_ in P: ps += move(ubolt(r if abs(x-.18) > .01 or z > 2.1 else .094), cx+x, yc, z)
    # instrument tubing and transmitter in the right third
    q = cx+.48; ps += jbox(.22, .28, .11, (q, .358, 1.62), "PaintBlue", 2, .010)+[coffer(.13, .07, [(0, 0), (.004, .004)], (q, .248, 1.66), "PlasticBlack", ch=.006, bv=.001, refine=False)]
    ps += conduit([(q-.07, .315, 1.46), (q-.07, .315, .9), (q-.07, .315, 0)], .010, "SteelGalv", [(q-.07, .315, .8)], 'Z')+conduit([(q+.07, .315, 1.46), (q+.07, .315, 0)], .008, "Copper")
    ps += [strutrail(.34, (q, .325, .8), 'X', .036)]
    return ps

def powerpost(x, z):
    """Welding socket panel with isolator; conduit comes down from the horizontal run."""
    ps = [coffer(.42, .62, [(0, 0), (0, .10), (.02, .125)], (x, .0, z), "PaintGreen", ch=.03, bv=.005, seg=3)]
    ps += [gland((x+a, -.055, z+.335), .015, 'Z') for a in (-.1, 0, .1)]+[coffer(.40, .02, [(0, 0), (0, .145)], (x, 0, z+.325), "PaintGreen", bv=.004, refine=False)]
    for sx in (-.095, .095):
        ps += [cyl(.062, .012, (x+sx, -.122, z-.15), '-Y', "SteelDark", .003, 28), lathe([(0, 0), (.054, 0), (.054, .010), (.044, .018), (0, .02)], (x+sx, -.132, z-.15), '-Y', "SteelGalv", .002, 28), box(.05, .012, .02, (x+sx, -.142, z-.092), "SteelDark", .003)]
        ps += bolts([(x+sx+a, -.125, z-.15+b) for a in (-.06, .06) for b in (-.06, .06)], '-Y', .005)
    ps += [coffer(.13, .15, [(0, 0), (0, .006), (.01, .012)], (x-.09, -.124, z+.12), "PaintDark", ch=.012, bv=.002), cyl(.030, .018, (x-.09, -.134, z+.12), '-Y', "SteelDark", .003, 20), box(.016, .014, .085, (x-.09, -.146, z+.12), "PaintRed", .003).rot(y=0)]
    ps += led((x+.06, -.123, z+.16), "EmisGreen", .010)+led((x+.12, -.123, z+.16), "EmisRed", .010)+sign("w_electric", .085, (x+.09, -.124, z+.055))
    ps += [gland((x+a, -.06, z-.31), .014) for a in (-.1, .1)]
    return ps

def liftlug(x, z):
    ps = [coffer(.36, .30, [(0, -.03), (0, .014)], (x, 0, z), "PaintAccent", ch=.04, bv=.004)]+bolt_frame(.27, .21, 2, 2, (x, -.014, z), .014)
    ps += [poly([(-.012, -.075), (-.075, -.060), (-.105, -.01), (-.098, .035), (-.060, .070), (-.012, .080)], .030, 'X', (x-.015, 0, z), "PaintAccent", .005, 2, holes=[circle(.021, (-.066, .010), 18)], slice=.03)]
    ps += [cyl(.0155, .13, (x-.065, -.066, z+.010), 'X', "SteelRaw", .002, 16), cyl(.026, .018, (x+.050, -.066, z+.010), 'X', "SteelDark", .003, 6)]
    q = [(-.034, 0, .010), (-.034, -.002, -.05)]+[(.056*math.cos(t), -.004, -.10+.056*math.sin(t)) for t in np.linspace(math.radians(150), math.radians(390), 15)]+[(.034, -.002, -.05), (.034, 0, .010)]
    return ps+[sweep(curve(q, 3), .012, "SteelGalv", 10).move(x, -.066, z)]+[lathe([(0, 0), (.024, 0), (.024, .022), (0, .022)], (x+s_*.034-.011, -.066, z+.010), 'X', "SteelGalv", .004, 18) for s_ in (-1, 1)]

@asset
def WallLow():
    H = 4.0; ps = skin(H); ledge = 3.42; cx = 1.05; a, b = cx-.80, cx+.80
    ps += [conc_back(-2.5, a+.10, 0, ledge), conc_back(b-.10, 2.5, 0, ledge), conc_back(a, b, 3.2, ledge)]
    rows = ((.42, 1.50), (1.55, 2.62), (2.67, ledge))
    for i, (z0, z1) in enumerate(rows):
        ps += conc(-2.5, -.98, z0, z1, ties=(3, 2)); ps += conc(-.98, a, z0, z1, ties=(2, 2)); ps += conc(b, 2.5, z0, z1, ties=(1, 2))
    ps += conc(a, b, 3.26, ledge, ties=(1, 1), plug=1)
    for z in (1.525, 2.645): ps += castrail(-2.5, a, z)+castrail(b, 2.5, z)
    ps += kerb(-2.5, a+.0)+kerb(b, 2.5)+pipechase(cx)
    ps += girder(ledge, H)
    # conduit field: three runs on strut, one drops to the welding socket panel
    for k, (z, r) in enumerate(((3.02, .017), (2.94, .022), (2.85, .017))): ps += conduit([(-2.5, -.055, z), (-1.16-.1*k, -.055, z), (-1.16-.1*k, -.055, 1.60)] if k != 1 else [(-2.5, -.055, z), (-1.26, -.055, z), (-1.26, -.055, 1.60)], r)
    ps += [strutrail(.34, (-1.26, -.036, z), 'X', .036) for z in (1.80, 2.36)]+[strutrail(.34, (-2.0, -.036, 2.93), 'Z', .036)]
    for z in (1.80, 2.36):
        for k, r in enumerate((.017, .022, .017)): ps += move(ubolt(r, .007), -1.16-.1*k, -.055, z)
    ps += powerpost(-1.26, 1.30)
    # cast-in lifting plate: lug with bow shackle; weep drains with grilles
    ps += liftlug(-.36, 2.14)
    for x in (-2.0+.35, -.10): ps += [tube(.040, .030, .05, (x, .01, .62), '-Y', "SteelDark", .003, 20), box(.012, .01, .058, (x, -.03, .62), "SteelDark", .001), box(.058, .01, .008, (x, -.03, .62), "SteelDark", .001)]
    return export("SM_Hall_WallLow", ps, col=[((0, .22, 2.0), (BAY, .5, 4.0)), ((-1.12, -.07, .2), (2.75, .15, .42)), ((2.18, -.07, .2), (.65, .15, .42)), ((0, .0, 3.72), (BAY, .2, .56))], ao_dist=.35)

@asset
def WallLowB():
    """Extra calm variant of the retaining wall: soldier piles with inclined ground anchors, sunk lagging, blinded DN400 spare penetration, flap drain."""
    H = 4.0; ps = skin(H); ledge = 3.42; X = (-1.40, 0.0, 1.40); ps += [conc_back(-2.5, 2.5, 0, ledge)]
    ps += kerb(-2.5, 2.5)+girder(ledge, H)
    bays = ((-2.5, X[0]-.14), (X[0]+.14, X[1]-.14), (X[1]+.14, X[2]-.14), (X[2]+.14, 2.5))
    for k, (a, b) in enumerate(bays):
        for z0, z1 in ((.42, 1.02), (1.02, 2.12), (2.12, 2.62), (2.67, ledge)):
            if k == 1 and z0 == 1.02: ps += conc(a, a+.12, z0, z1, .045, ties=(1, 1), plug=1)[:0]
            ps += conc(a, b, z0, z1, .045, ties=((2, 1) if b-a > 1 and not (k == 1 and z0 == 1.02) else (1, 1)) if not (k == 1 and z0 == 1.02) else (2, 1), plug=.7)
        ps += castrail(a, b, 2.645, .040)
    for j, x in enumerate(X):
        ps += [bx(x-.15, x+.15, -.030, .0, .40, ledge, "PaintDark", .006, slice=.25), bx(x-.02, x+.02, 0, .09, .40, ledge, "PaintDark", 0, slice=1)]
        ps += [bx(x+s_*.165-.02, x+s_*.165+.02, -.004, .06, .40, ledge, "Rubber", .004, slice=.6) for s_ in (-1, 1)]
        for z in (1.28, 2.92):      # anchor head: wedge box, bearing plate, wedge disc, grease cap; tendon drops 15 degrees into the rock
            q = [box(.25, .05, .25, (0, -.045, 0), "SteelDark", .006), soft(lathe([(0, 0), (.080, 0), (.080, .018), (.066, .022), (.066, .075), (.052, .092), (0, .092)], (0, -.069, 0), '-Y', "SteelGalv" if (j, z) != (1, 1.28) else "Rust", .006, 32, 3), .62)]+[bolt((.098*sx, -.070, .098*sz), '-Y', .011) for sx in (-1, 1) for sz in (-1, 1)]
            q += [cyl(.012, .012, (0, -.160, 0), '-Y', "Brass", .002, 6)]
            ps += move(rot(q, x=12), x, -.010, z)+[poly([(-.028, z-.16), (-.028, z+.15), (-.05, z+.13), (-.095, z-.13), (-.085, z-.16)], .016, 'X', (x+s_*.10-.008, 0, 0), "PaintDark", .003) for s_ in (-1, 1)]
        ps += bolt_line((x, -.030, .62), (x, -.030, .98), 2, '-Y', .014)+bolt_line((x, -.030, 1.75), (x, -.030, 2.45), 3, '-Y', .014)
    # spare penetration
    fx, fz = -.70, 1.57; ps += [ringpart([(.20, 0), (.335, 0), (.335, .022), (.31, .026), (.20, .026)], 48, "SteelDark", .004).rot(x=90).move(fx, .040, fz), soft(lathe([(0, 0), (.290, 0), (.290, .040), (.275, .046), (.12, .046), (.10, .062), (0, .066)], (fx, .012, fz), '-Y', "SteelGalv", .005, 48, 3), .65)]
    ps += [bolt((fx+.250*math.cos(t), -.034, fz+.250*math.sin(t)), '-Y', .017) for t in np.linspace(0, 2*math.pi, 17)[:-1]]+[handle((fx, -.052, fz), .16, .008, .040, False)]
    ps += [cyl(.012, .05, (fx+.08, -.045, fz-.14), '-Y', "Brass", .001, 12), box(.012, .010, .07, (fx+.08, -.088, fz-.12), "PaintRed", .002)]
    # flap drain and level conduit
    dx, dz = .70, .74; ps += [tube(.115, .098, .12, (dx, .05, dz), '-Y', "SteelDark", .005, 32), cyl(.122, .016, (dx, -.070, dz), '-Y', "SteelGalv", .004, 32).rot(x=-9, about=(dx, -.07, dz+.13))]+[box(.05, .035, .05, (dx+s_*.055, -.072, dz+.128), "SteelDark", .004) for s_ in (-1, 1)]+[cyl(.008, .17, (dx-.085, -.078, dz+.138), 'X', "SteelRaw", .001, 10), box(.06, .03, .04, (dx, -.105, dz-.03), "SteelDark", .006)]
    ps += conduit([(-2.5, -.052, 3.12), (2.5, -.052, 3.12)], .022)+[strutrail(.16, (x, -.028, 3.12), 'Z', .036) for x in (-1.9, -.7, .7, 1.9)]+[q for x in (-1.9, -.7, .7, 1.9) for q in move(rot(ubolt(.022, .007), y=90), x, -.052, 3.12)]
    ps += jbox(.20, .24, .10, (.70, .040, 1.62), "PaintGrey", 1, .010)+pipe([(.70, -.004, 1.76), (.70, -.004, 2.30), (.70, -.052, 2.42), (.70, -.052, 3.10)], .012, "SteelGalv", 3, weld=False)
    return export("SM_Hall_WallLowB", ps, col=[((0, .22, 2.0), (BAY, .5, 4.0)), ((0, -.07, .2), (BAY, .15, .42)), ((0, 0, 3.72), (BAY, .2, .56))], ao_dist=.35)

def portal(w=1.40, h=2.20, W_=2.44, H_=2.78, y0=.03, y1=.47):
    """Fabricated steel portal lining a door opening. The door kit frame (2.4 x 2.75 x 0.5) drops over it when its centre is at y = +0.25."""
    o = [(-W_/2, 0), (-w/2, 0), (-w/2, h), (w/2, h), (w/2, 0), (W_/2, 0), (W_/2, H_-.22), (W_/2-.22, H_), (-W_/2+.22, H_), (-W_/2, H_-.22)]
    ps = [poly(o, y1-y0-.03, 'Y', (0, y0+.03, 0), "PaintDark", .008, 2, slice=.3)]
    m = lambda d: [(-w/2-d, 0), (-w/2-d, h+d*.55), (-w/2-d+d*.45, h+d), (w/2+d-d*.45, h+d), (w/2+d, h+d*.55), (w/2+d, 0)]
    for d0, d1, t, y, mat in ((.003, .11, .034, y0, "PaintAccent"), (.17, .46, .022, y0+.01, "PaintDark")):
        i, e = [(-w/2-d0, 0), (-w/2-d0, h+d0), (w/2+d0, h+d0), (w/2+d0, 0)], m(d1); ps.append(cut(poly(e+i[::-1], t+.004, 'Y', (0, y, 0), mat, .005, 3, slice=.25), (0, -w/2-d0-.032), (0, w/2+d0+.032), (2, h+d0+.032)))
    ps += bolts([(s*(w/2+.32), y0+.01, z) for s in (-1, 1) for z in np.arange(.25, 2.4, .42)]+[(x, y0+.01, h+.32) for x in np.linspace(-.75, .75, 5)], '-Y', .015)
    ps += [bx(-w/2, w/2, 0, .5, -.06, -.002, "FloorPlate", .003)]+[bx(-w/2+.02, w/2-.02, y-.012, y+.012, -.03, 0, "SteelDark", .002) for y in (.10, .40)]
    return ps

@asset
def WallLowDoor():
    H = 4.0; ledge = 3.42; ps = skin(H, (1.40, 2.20, 1.10)); e = 1.25
    for s in (-1, 1):
        x0, x1 = sorted((s*e, s*2.5)); ps += [conc_back(x0, x1, 0, ledge)]
        for z0, z1 in ((.42, 1.50), (1.55, 2.62), (2.67, ledge)): ps += conc(x0, x1, z0, z1, ties=(2, 2))
        for z in (1.525, 2.645): ps += castrail(x0, x1, z)
        ps += kerb(x0, x1)
    ps += [conc_back(-e, e, 2.80, ledge)]+conc(-e, e, 2.81, ledge, ties=(4, 1))+portal()+girder(ledge, H)
    # canopy angle with drip edge over the opening, conduit loop to the door gear
    ps += [prof_x([(.0, 2.86), (-.20, 2.80), (-.20, 2.755), (-.212, 2.755), (-.212, 2.812), (.0, 2.876)], -1.0, 1.0, "PaintDark", .002)]
    ps += [poly([(0, 2.856), (-.17, 2.803), (-.17, 2.79), (0, 2.70)], .012, 'X', (x-.006, 0, 0), "PaintDark", .002) for x in (-.96, -.32, .32, .96)]
    for k, r in enumerate((.017, .022)): ps += conduit([(-2.5, -.05, 3.10+.08*k), (1.46+.09*k, -.05, 3.10+.08*k), (1.46+.09*k, -.05, 1.66)], r)+[gland((1.46+.09*k, -.05, 1.69), r*.95, 'Z')]
    ps += [strutrail(.24, (x, -.032, 3.14), 'Z', .032) for x in (-1.8, -.55, .7)]+[strutrail(.26, (1.505, -.032, z), 'X', .032) for z in (2.05, 2.40)]
    ps += jbox(.30, .38, .13, (1.50, 0, 1.50), "PaintGrey", 3)+led((1.44, -.13, 1.58), "EmisAmber", .011)+[cyl(.028, .012, (1.55, -.13, 1.56), '-Y', "PaintAccent", .003, 24), cyl(.018, .022, (1.55, -.14, 1.56), '-Y', "PaintRed", .004, 20)]
    ps += conduit([(1.41, -.05, 1.31), (1.41, -.05, .46), (1.41, .05, .46)], .012)
    ps += [bx(-1.92, -1.70, -.012, .02, .50, 2.55, "SteelDark", .004)]+bolts([(-1.81, -.012, z) for z in np.arange(.65, 2.5, .3)], '-Y', .012)
    return export("SM_Hall_WallLowDoor", ps, col=[((-1.60, .22, 2.0), (1.80, .56, 4.0)), ((1.60, .22, 2.0), (1.80, .56, 4.0)), ((0, .22, 3.1), (1.42, .56, 1.8)), ((-1.875, -.07, .2), (1.25, .15, .42)), ((1.875, -.07, .2), (1.25, .15, .42))], ao_dist=.35)

# ================================================================== deck level walls (0 and +4.5)
MH = 4.5
def ledger(H, **kw): return girder(H-.44, H, .10, **kw)
def jambs(z0, z1): return [bx(s*2.5-(.07 if s > 0 else 0), s*2.5+(.07 if s < 0 else 0), -.02, .45, z0, z1, "PaintDark", .003) for s in (-1, 1)]
def belt(x0, x1, z, h=.22, out=.12, mat="PaintDark"):
    """Projecting stringer that ties the panels together; chamfered box section with bolted cover joints."""
    ps = [prof_x([(.10, z-h/2), (-out*.35, z-h/2), (-out, z-h*.18), (-out, z+h*.18), (-out*.35, z+h/2), (.10, z+h/2)], x0, x1, mat, .007, 3)]
    return ps+bolt_line((x0+.12, -out, z), (x1-.12, -out, z), max(2, int((x1-x0)/.42)), '-Y', .012)

def riser(cx, w=.62, z0=0, z1=MH, cover=(1.02, 2.12)):
    """Vertical service riser: recess with ladder, cables and lines; louvred cover at hand height, open above the belt."""
    ps = [bx(cx-w/2, cx+w/2, .33, .42, z0, z1, "PaintDark", .003, slice=.6)]
    for s in (-1, 1): ps += [bx(cx+s*w/2-.012, cx+s*w/2+.012, -.05, .35, z0, z1, "PaintDark", .004), bx(cx+s*(w/2+.04)-.045, cx+s*(w/2+.04)+.045, -.075, -.045, z0, z1, "PaintDark", .005)]
    ps += [bolt((cx+s*(w/2+.045), -.075, z), '-Y', .011) for s in (-1, 1) for z in np.arange(z0+.30, z1-.1, .46)]
    ps += ladderrack(z1-z0, .30, (cx-.115, .325, (z0+z1)/2)); xs = np.linspace(-.115-.115, -.115+.115, 7)
    ps += riser_cables(z0, z1, [cx+x for x in xs], .235, (.010, .017)); ps += riser_cables(z0, z1, [cx-.17, cx-.13, cx-.05], .205, (.012, .020))
    for z in np.arange(z0+.55, z1-.2, .75): ps += [box(.30, .012, .028, (cx-.115, .182, z), "PlasticBlack", .003), box(.012, .07, .028, (cx-.26, .215, z), "PlasticBlack", .002), box(.012, .07, .028, (cx+.03, .215, z), "PlasticBlack", .002)]
    ps += pipe([(cx+.205, .20, z0), (cx+.205, .20, z1)], .042, "PaintRed", flanges=((0, .16), (0, .82)))+pipe([(cx+.105, .25, z0), (cx+.105, .25, z1)], .022, "Copper", weld=False)
    for z in np.arange(z0+.4, z1, 1.05): ps += [strutrail(w-.05, (cx, .285, z), 'X', .036)]+move(ubolt(.042, .009), cx+.205, .20, z)+move(ubolt(.022, .006), cx+.105, .25, z)
    a, b = cover; h = b-a; c = [coffer(w-.03, h, [(0, 0), (0, .032), (.05, .032), (.066, .018)], mat="PaintGrey", ch=.05, bv=.005, seg=3)]
    for k in range(3):
        c += [coffer(w-.22, .115, [(0, -.004), (0, .012), (.014, .012), (.02, -.004)], (0, -.018, h/2-.17-.15*k), "PaintGrey", ch=.03, bv=.003, closed=True, refine=False), box(w-.25, .004, .085, (0, -.019, h/2-.17-.15*k), "PlasticBlack", 0)]
        c += [box(w-.25, .003, .032, (0, -.026, h/2-.17-.15*k+.026*j), "PaintDark", .001, 1, rot=(-35, 0, 0)) for j in (-1, 0, 1)]
    c += [swage(w-.24, .05, .012, (0, -.0175, -h/2+.20+.1*k)) for k in range(2)]+latch((-w/2+.075, -.032, 0))+latch((-w/2+.075, -.032, -h/2+.13))+latch((-w/2+.075, -.032, h/2-.13))
    c += [q for z in (-h*.34, h*.34) for q in hinge((w/2-.020, -.034, z), .11)]+handle((.0, -.02, -.02), .16, .007, .045, False)
    ps += move(c, cx, -.036, (a+b)/2)
    ps += [bx(cx-w/2+.01, cx+w/2-.01, -.045, -.02, a-.08, a-.012, "PaintDark", .004), bx(cx-w/2+.01, cx+w/2-.01, -.045, -.02, b+.012, b+.08, "PaintDark", .004)]
    ps += [coffer(w-.03, a-.14-z0-.05, [(0, 0), (0, .024), (.05, .024), (.075, .040)], (cx, -.036, (a-.14+z0+.05)/2+.0), "PaintGrey", ch=.05, bv=.005)]+bolt_frame(w-.10, a-.27-z0, 2, 3, (cx, -.060, (a-.14+z0+.05)/2), .009)
    return ps

def lampbar(cx, z, w=.62, y=-.05):
    """Shielded wall fitting: pressed hood, guard bars, tube lens."""
    ps = [prof_x([(0, z-.055), (-.03, z-.065), (-.03, z+.03), (-.125, z+.015), (-.15, z-.03), (-.158, z-.027), (-.133, z+.028), (-.035, z+.065), (0, z+.065)], cx-w/2, cx+w/2, "PaintDark", .002)]
    ps += [box(w-.06, .045, .040, (cx, -.055, z-.010), "PlasticGrey", .004), box(w-.09, .022, .030, (cx, -.083, z-.018), "EmisWhite", .006, 3)]
    ps += [poly([(-.03, z-.06), (-.128, z+.012), (-.03, z+.03)], .006, 'X', (x-.003, 0, 0), "PaintDark", .002) for x in (cx-w/2+.02, cx-w/6, cx+w/6, cx+w/2-.02)]
    return move(ps, 0, y, 0)

@asset
def WallMidA():
    """Pressed hull panels, off-centre service riser."""
    H = MH; ps = skin(H)+jambs(0, H-.44); cx = 1.10; w = .62; l, r = cx-w/2-.095, cx+w/2+.095; zt = H-.44
    ps += kick(-2.43, l)+kick(r, 2.43); L = l+2.43
    ps += [bx(-2.43, l, .05, .40, .30, zt, "PaintDark", .0, slice=.8), bx(r, 2.43, .05, .40, .30, zt, "PaintDark", .0, slice=.8)]
    # lower field: one wide sheet, one narrow access sheet
    ps += hullpanel(2.02, 1.82, (l-.012-1.01, .015, .37+.91), style="field", ch=(.03, .12, .12, .03), nx=5, nz=4)
    ps += hullpanel(L-2.02-.035, 1.82, (-2.43+(L-2.02-.035)/2, .015, .37+.91), style="ribs", ch=.05, nx=2, nz=4)
    ps += hullpanel(2.43-r-.012, 1.82, (r+.012+(2.43-r-.012)/2, .015, .37+.91), style="ribs", ch=.05, nx=2, nz=4)
    ps += belt(-2.43, l-.01, 2.33)+belt(r+.01, 2.43, 2.33)
    # upper field: two calm sheets, the seam is covered by a vertical T rib that carries the belt into the ledger
    pw = L/2-.05; zc = (2.47+zt-.03)/2; ph = zt-.03-2.47
    for k in (0, 1): ps += hullpanel(pw, ph, (-2.43+pw/2+k*(pw+.10), .015, zc), style="plain", ch=.10, nx=3, nz=3)
    x = -2.43+pw+.05; ps += [bx(x-.045, x+.045, -.07, .05, 2.45, zt, "PaintDark", .006)]+[poly([(-.07, 2.44), (-.115, 2.44), (-.085, 2.75), (-.085, zt-.35), (-.10, zt-.06), (-.10, zt), (-.07, zt)], .022, 'X', (x-.011, 0, 0), "PaintDark", .005)]
    ps += hullpanel(2.43-r-.012, ph, (r+.012+(2.43-r-.012)/2, .015, zc), style="plain", ch=.05, nx=2, nz=3)
    ps += riser(cx, w, 0, H-.0, (1.02, 2.20)) + girder(H-.44, H, .10, x0=-2.5, x1=l+.02)+girder(H-.44, H, .10, x0=r-.02, x1=2.5, stiff=.45)
    # function on the calm side: test valve box and earth stud by the walkway
    ps += lampbar(-1.66, 2.86, .80, -.028)+conduit([(-1.66, -.05, 2.90), (-1.66, -.05, 3.12), (-1.66, .02, 3.12)], .011)
    ps += [box(.10, .012, .10, (-2.0+.18, -.012, .52), "Brass", .003), bolt((-2.0+.18, -.018, .52), '-Y', .016, "Brass")]
    return export("SM_Hall_WallMidA", ps, col=[((0, .24, H/2), (BAY, .5, H)), ((0, -.065, .17), (BAY, .13, .34)), ((0, -.06, 2.33), (BAY, .12, .22))], ao_dist=.35)

@asset
def WallMidB():
    """Hall exhaust louvre bank: two banks of aerofoil blades on one actuator shaft."""
    H = MH; ps = skin(H)+jambs(0, H-.44); zt = H-.44; x0, x1, z0, z1 = -1.98, 1.06, 1.02, 3.62; W_, H_ = x1-x0, z1-z0; cx, cz = (x0+x1)/2, (z0+z1)/2
    # deep fabricated frame with splayed reveals
    ps += [coffer(W_+.32, H_+.32, [(.155, -.34), (0, -.34), (0, .09), (.03, .12), (.10, .12), (.17, .0), (.17, -.34)], (cx, 0, cz), "PaintDark", ch=.17, bv=.006, seg=3, closed=True)]
    ps += [bolt((cx+sx*x, -.12, cz+sz*(H_/2+.095)), '-Y', .012) for sx in (-1, 1) for sz in (-1, 1) for x in (.18, .56, .94, 1.30)]+[bolt((cx+sx*(W_/2+.095), -.12, cz+z), '-Y', .012) for sx in (-1, 1) for z in np.linspace(-1.05, 1.05, 6)]
    ps += [bx(x0, x1, .40, .43, z0, z1, "PlasticBlack", 0, slice=.8)]
    # bird mesh behind the blades
    ps += [box(.004, .004, H_, (x, .37, cz), "SteelGalv", 0, slice=9) for x in np.arange(x0+.05, x1, .09)]+[box(W_, .004, .004, (cx, .366, z), "SteelGalv", 0, slice=9) for z in np.arange(z0+.05, z1, .09)]
    n = 11; p = H_/n; bw = (W_-.10)/2; mids = (x0+bw/2+.005, x1-bw/2-.005)
    ps += [prof_x([(-.02, z0), (.34, z0), (.34, z1), (-.02, z1)], cx-.022, cx+.022, "PaintDark", .005), bx(cx-.05, cx+.05, -.045, -.018, z0, z1, "PaintDark", .005)]
    foil = [(-.118, -.004), (-.108, -.011), (-.03, -.016), (.05, -.010), (.118, -.002), (.118, .003), (.03, .013), (-.05, .016), (-.108, .010), (-.118, .004)]
    for i in range(n):
        z = z0+p*(i+.5)
        for b, mx in enumerate(mids):
            ang = 38+R(-1.2, 1.2)
            if b == 1 and i in (3, 4): ang = 12 if i == 3 else 24      # two blades slipped on the shaft
            q = [poly(foil, bw-.012, 'X', (-(bw-.012)/2, 0, 0), "PaintGrey", .002, 1, slice=.4, smooth=50), cyl(.013, bw+.05, (-(bw+.05)/2, 0, 0), 'X', "SteelRaw", .001, 14)]
            q += [box(.03, .05, .042, (s*(bw/2-.035), 0, 0), "SteelDark", .003) for s in (-1, 1)]
            rot(q, x=ang); ps += move(q, mx, .12, z)
    # linkage in the right hand service panel
    a, b = x1+.17+.02, 2.43; c = (a+b)/2; ps += [bx(a-.02, b, .05, .40, .30, zt, "PaintDark", 0, slice=.8)]
    ps += [coffer(b-a, H_+.30, [(0, 0), (0, .035), (.05, .035), (.075, .008)], (c, .03, cz), "PaintGrey", ch=.08, bv=.005, seg=3)]+bolt_frame(b-a-.05, H_+.25, 2, 6, (c, -.005, cz), .010)
    lx = a+.22; ps += [cyl(.012, 2.30, (lx, -.075, z0+.22), 'Z', "SteelRaw", .001, 14)]
    for i in range(0, n, 2):
        z = z0+p*(i+.5)
        if z > z0+2.45: continue
        ps += [cyl(.026, .05, (lx-.10, .022, z), '-Y', "SteelDark", .003, 20), poly(slot(.15, .036), .012, 'Y', (0, 0, 0), "SteelDark", .003).rot(y=-24).move(lx-.05, -.050, z+.022), cyl(.011, .03, (lx, -.056, z+.044), '-Y', "SteelRaw", .001, 14), box(.034, .030, .045, (lx, -.078, z+.044), "SteelDark", .004)]
    ps += [box(.09, .085, .045, (lx, -.050, z0+2.40), "SteelDark", .006), coffer(.13, .15, [(0, 0), (0, .010)], (lx, -.004, z0+2.40), "PaintDark", ch=.02, bv=.003)]+bolts([(lx+sx*.048, -.014, z0+2.40+sz*.058) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .008)
    ps += hullpanel(b-a, .48, (c, .035, .61), style="plain", ch=.05, nx=3, nz=2)+[box(.10, .03, .30, (lx, -.018, .72), "PaintDark", .005)]
    # pneumatic cylinder on trunnion, clevis to the rod
    ps += [cyl(.047, .40, (lx, -.075, .62+.20), 'Z', "PaintBlue", .003, 28)]+[box(.115, .105, .030, (lx, -.072, z), "SteelRaw", .005) for z in (.825, 1.225)]+[cyl(.0065, .42, (lx+sx*.044, -.075+sy*.040, .82), 'Z', "SteelRaw", 0, 10) for sx in (-1, 1) for sy in (-1, 1)]
    ps += [box(.05, .05, .06, (lx, -.075, 1.275), "SteelDark", .005), box(.13, .06, .10, (lx, -.03, .77), "PaintDark", .006), cyl(.014, .13, (lx-.065, -.075, .765), 'X', "SteelRaw", .002, 16)]
    ps += jbox(.20, .24, .10, (b-.17, .0, 1.62), "PaintGrey", 2, .010)+led((b-.21, -.10, 1.67), "EmisAmber", .009)+led((b-.13, -.10, 1.67), "EmisGreen", .009)
    ps += [sweep(fillet([(b-.23, -.04, 1.47), (b-.23, -.04, 1.30), (lx+.05, -.05, 1.22)], .05), .005, "Copper", 8), sweep(fillet([(b-.12, -.04, 1.47), (b-.12, -.04, .86), (lx+.05, -.05, .84)], .05), .005, "Copper", 8)]
    ps += dial(.045, (b-.24, -.0, 2.05), 20)+[sweep(fillet([(b-.24, -.01, 2.01), (b-.24, -.03, 1.90), (b-.17, -.03, 1.86), (b-.17, -.03, 1.74)], .03), .005, "Copper", 8)]+sign("w_rotating", .17, (b-.24, .018, 2.45))
    # below: plenum clean-out doors; above: calm cowl
    ps += kick(-2.43, 2.43, vents=(-1.35, .35)); ps += [bx(-2.43, a-.02, .05, .40, .30, z0-.15, "PaintDark", 0, slice=.8)]
    for k in range(3):
        w = 1.02; x = x0-.16+w/2+k*(w+.075); ps += [coffer(w, .46, [(0, 0), (0, .040), (.055, .040), (.08, .016)], (x, .04, .61), "PaintGrey", ch=.05, bv=.005, seg=3), swage(w-.36, .05, .014, (x-.06, .024, .61)), swage(w-.36, .05, .014, (x-.06, .024, .51))]
        ps += latch((x+w/2-.085, .024, .64))+bolts([(x+sx*(w/2-.028), 0, .61+sz*.20) for sx in (-1, 1) for sz in (-1, 0, 1)], '-Y', .008)
    ps += [prof_x([(.40, z1+.16), (-.045, z1+.16), (-.115, z1+.24), (-.115, z1+.29), (-.03, zt), (.40, zt)], -2.43, 2.43, "PaintDark", .006)]+ledger(H)
    ps += [bx(-2.43, x0-.165, .02, .40, z0-.15, z1+.16, "PaintDark", .004)]
    return export("SM_Hall_WallMidB", ps, col=[((0, .24, H/2), (BAY, .5, H)), ((-.46, -.06, cz), (W_+.32, .12, H_+.32)), ((0, -.065, .17), (BAY, .13, .34))], ao_dist=.35)

@asset
def WallMidC():
    """Electrical switch wall: four gear cubicles let into the wall, bus duct in from above, cable tray across the top."""
    H = MH; ps = skin(H)+jambs(0, H-.44); zt = H-.44; w = .86; x0 = -2.02; h = 2.06; z0 = .16
    ps += [prof_x([(.40, 0), (-.075, 0), (-.075, z0-.02), (.40, z0-.02)], -2.43, 2.43, "PaintDark", .005)]
    for i in range(4):
        x = x0+w*(i+.5); fr = [bx(x-w/2+.003, x+w/2-.003, -.055, .40, z0, z0+h, "PaintGreen", .005)]; y = -.055
        if i == 2:   # incomer: bus window, big rotary isolator, meters
            fr += [coffer(w-.05, .98, [(0, 0), (0, .032), (.02, .036)], (x, y, z0+.52), "PaintGreen", ch=.012, bv=.004), coffer(w-.05, 1.0, [(0, 0), (0, .032), (.02, .036)], (x, y, z0+1.535), "PaintGreen", ch=.012, bv=.004)]
            fr += [coffer(.46, .26, [(.0, -.02), (0, .016), (.03, .016), (.05, -.02)], (x, y-.034, z0+1.78), "SteelDark", ch=.03, bv=.003, closed=True, refine=False), box(.40, .004, .20, (x, y-.038, z0+1.78), "Glass", 0)]+[box(.34, .010, .028, (x, y-.036+.0, z0+1.72+.06*k), "Copper", .002) for k in range(3)]
            fr += [cyl(.115, .022, (x, y-.034, z0+1.40), '-Y', "PaintDark", .005, 36), cyl(.045, .04, (x, y-.054, z0+1.40), '-Y', "SteelDark", .005, 24), box(.036, .030, .22, (x, y-.082, z0+1.44), "PaintRed", .008, 3)]
            fr += dial(.05, (x-.27, y-.032, z0+1.42), -65)+dial(.05, (x+.27, y-.032, z0+1.42), -20)+sign("HV", .34, (x, y-.036, z0+1.15))
            fr += [coffer(w-.30, .16, [(0, 0), (0, .008), (.012, .012)], (x, y-.036, z0+.30+.22*k), "PaintGreen", ch=.03, bv=.003) for k in range(3)]
        else:
            fr += [coffer(w-.05, h-.05, [(0, 0), (0, .032), (.022, .036), (.07, .036), (.085, .024)], (x, y, z0+h/2), "PaintGreen", ch=.012, bv=.004, seg=2)]; f = y-.024
            for zz in (.34, h-.30): fr += [coffer(w-.34, .22, [(0, 0), (0, .010), (.012, .010), (.018, -.004)], (x, f, z0+zz), "PaintGreen", ch=.02, bv=.002, closed=False, refine=False)]+[box(w-.40, .003, .026, (x, f-.007, z0+zz-.085+.0285*k), "PaintDark", .0008, 1, rot=(-32, 0, 0)) for k in range(7)]
            if i == 0:
                for r_ in range(4):
                    zz = z0+.72+.24*r_; fr += [coffer(.50, .19, [(0, 0), (0, .014), (.012, .018)], (x+.02, f, zz), "PaintGrey", ch=.012, bv=.003), box(.018, .022, .075, (x-.13, f-.028, zz), "PlasticBlack", .004, rot=(0, 35 if r_ == 1 else 0, 0)), cyl(.03, .010, (x-.13, f-.016, zz), '-Y', "SteelDark", .002, 20)]+led((x+.03, f-.018, zz+.035), "EmisGreen" if r_ not in (1, 2) else "EmisAmber", .007)+[box(.12, .003, .035, (x+.14, f-.0195, zz), "PlasticBlack", .001)]
            elif i == 1: fr += [coffer(.40, .52, [(0, 0), (0, .012), (.02, .012), (.03, .004)], (x, f, z0+1.30), "PaintGreen", ch=.03, bv=.003)]+dial(.055, (x-.09, f-.004, z0+1.43), -30)+dial(.055, (x+.09, f-.004, z0+1.43), 48)+led((x-.10, f-.004, z0+1.28), "EmisRed", .010)+led((x, f-.004, z0+1.28), "EmisGreen", .010)+led((x+.10, f-.004, z0+1.28), "EmisAmber", .010)+[cyl(.018, .018, (x+a, f-.004, z0+1.16), '-Y', "PlasticBlack", .003, 18) for a in (-.1, 0, .1)]+sign("w_electric", .13, (x, f, z0+.80))
            else: fr += [swage(.10, .9, .012, (x-.12+.24*k, f+.0005, z0+1.12), "PaintGreen") for k in (0, 1)]+sign("tag_danger", .12, (x, f-.012, z0+1.30))
            fr += [q for zz in (.22, h/2, h-.22) for q in hinge((x-w/2+.030, y-.034, z0+zz), .11)]
            fr += [coffer(.055, .20, [(0, 0), (0, .008), (.006, .012)], (x+w/2-.063, y-.036, z0+1.08), "SteelRaw", ch=.010, bv=.002, refine=False), box(.022, .018, .125, (x+w/2-.063, y-.060, z0+1.06), "SteelDark", .005, 3), cyl(.012, .03, (x+w/2-.063, y-.042, z0+1.135), '-Y', "SteelDark", .002, 16)]
        ps += fr
    e0, e1 = x0, x0+4*w; top = z0+h
    ps += [bx(e0-.01, e1+.01, -.10, .40, top, top+.045, "PaintDark", .006), bx(e0-.02, e1+.02, -.105, -.06, z0-.02, z0+.012, "PaintDark", .003)]
    # right margin: emergency stop post and local sockets
    a, b = e1+.02, 2.43; ps += [bx(a, b, .05, .40, .14, top+.045, "PaintDark", 0, slice=.8), bx(-2.43, e0-.005, .03, .40, .14, top+.045, "PaintDark", .003)]
    ps += [coffer(b-a, top-.10, [(0, 0), (0, .035), (.045, .035), (.07, .012)], ((a+b)/2, .03, .14+(top-.10)/2), "PaintGrey", ch=.05, bv=.005, seg=3)]+bolt_frame(b-a-.05, top-.16, 2, 5, ((a+b)/2, -.005, .14+(top-.10)/2), .009)
    q = a+.22; ps += jbox(.17, .26, .085, (q, .018, 1.38), "PaintAccent", 1)+[cyl(.040, .012, (q, -.067, 1.41), '-Y', "SteelDark", .003, 24), lathe([(0, 0), (.022, 0), (.022, .018), (.038, .024), (.038, .036), (.028, .044), (0, .046)], (q, -.076, 1.41), '-Y', "PaintRed", .003, 24)]
    ps += conduit([(q, -.012, 1.52), (q, -.012, 2.62)], .012, clips=[(q, -.012, 1.9)], axis='Z')
    # back panel above the gear, tray with real cables dropping through glands
    ps += [bx(-2.43, 2.43, .05, .40, top+.045, zt, "PaintDark", 0, slice=.8)]
    for k in range(3): ps += hullpanel(1.58, zt-3.12, (-1.62+1.62*k, .015, (3.10+zt)/2), style="plain", ch=.08, nx=3, nz=2)
    zy = 2.72
    for y in (-.27, .035): ps.append(prof_x([(y-.004, zy-.03), (y+.004, zy-.03), (y+.004, zy+.07), (y-.004, zy+.07)], -2.5, 2.5, "SteelGalv", .0015, slice=.5))
    ps += [box(.045, .31, .014, (x, -.118, zy-.022), "SteelGalv", .002) for x in np.arange(-2.35, 2.45, .235)]
    ps += [poly([(.06, zy-.032), (-.30, zy-.032), (-.30, zy-.060), (.06, zy-.24)], .010, 'X', (x-.005, 0, 0), "PaintDark", .003) for x in (-2.15, -1.0, .15, 1.30)]+[bx(x-.05, x+.05, .030, .055, zy-.30, zy+.02, "PaintDark", .004) for x in (-2.15, -1.0, .15, 1.30)]
    for k in range(9):
        y = -.235+.029*k; r = (.011, .018, .013, .022, .012, .016, .011, .020, .012)[k]; q = [(-2.5, y, zy-.013+r)]+[(x, y+R(-.008, .008), zy-.013+r+R(0, .006)) for x in np.arange(-2.2, 2.3, .55)]+[(2.5, y, zy-.013+r)]; ps.append(sweep(curve(q, 4), r, ("Rubber", "Rubber", "PlasticGrey")[k % 3], 10))
    for i, m in ((0, 4), (1, 3), (3, 3)):
        for k in range(m):
            x = x0+w*(i+.5)-.10*(m-1)/2+.10*k; y = -.19+.035*(k % 2); ps += [gland((x, -.01, top+.045), .017, 'Z'), sweep(curve([(x, -.01, top+.07), (x+R(-.01, .01), -.02, top+.20), (x+.02, y+.06, zy+.03), (x+.10, y, zy+.055), (x+.40, y+.02, zy+.045)], 6), .014, "Rubber", 10)]
    # bus duct drops into the incomer
    x = x0+w*2.5; ps += [bx(x-.20, x+.20, .02, .30, top+.04, zt+.02, "PaintGrey", .006)]+[bx(x-.235, x+.235, -.012, .32, z-.022, z+.022, "PaintGrey", .004) for z in (top+.10, 3.10, 3.75)]+[bolt((x+sx*.217, -.012, z), '-Y', .008) for sx in (-1, 1) for z in (top+.10, 3.10, 3.75)]+[box(.30, .010, .022, (x, .018, 3.28+.055*k), "PaintGrey", .004) for k in range(7)]
    ps += ledger(H)
    return export("SM_Hall_WallMidC", ps, col=[((0, .24, H/2), (BAY, .5, H)), ((-.30, -.06, 1.15), (4*w+.05, .13, 2.30)), ((0, -.13, 2.74), (BAY, .32, .16))], ao_dist=.35)

def boxcover(w, h, d, at, mat="PaintGrey", ch=.03): return [coffer(w, h, [(0, 0), (0, d-.012), (.012, d)], at, mat, ch=ch, bv=.004)]

@asset
def WallMidDoor():
    """Deck level door bay: fabricated portal, flanking buffer panels, track housing and cable gutter above."""
    H = MH; zt = H-.44; ps = skin(H, (1.40, 2.20, 1.10))+jambs(0, zt); e = 1.25
    ps += portal()+[bx(-e, e, .05, .40, 2.80, zt, "PaintDark", 0, slice=.8)]
    for s in (-1, 1):
        x0, x1 = sorted((s*(e+.02), s*2.43)); ps += [bx(x0, x1, .05, .40, .30, zt, "PaintDark", 0, slice=.8)]+kick(*sorted((s*(e+.004), s*2.43)))
        ps += [bx(*sorted((s*e, s*(e+.055))), -.055, .40, 0, 2.80, "PaintDark", .006)]
        a, b = sorted((s*(e+.07), s*2.43)); ps += hullpanel(b-a, 1.82, ((a+b)/2, .015, 1.28), style="ribs" if s < 0 else "field", ch=.05, nx=3, nz=4)
    ps += belt(-2.43, -e-.06, 2.33)+belt(e+.06, 2.43, 2.33)
    for s in (-1, 1): a, b = sorted((s*(e+.07), s*2.43)); ps += hullpanel(b-a, zt-2.50, ((a+b)/2, .015, (2.47+zt-.03)/2), style="plain", ch=.08, nx=3, nz=3)
    # drive housing above the opening: hinged cover on four latches, motor bulge on the right
    ps += [prof_x([(.05, 2.84), (-.14, 2.84), (-.19, 2.90), (-.19, 3.18), (-.11, 3.30), (.05, 3.30)], -1.01, 1.01, "PaintGrey", .007, 3)]
    ps += [coffer(.86, .24, [(0, 0), (0, .012), (.02, .016), (.045, .016), (.055, .008)], (-.52+.90*k, -.19, 3.04), "PaintGrey", ch=.035, bv=.004) for k in (0, 1)]
    ps += [q for x in (-.84, -.20, .06, .70) for q in latch((x, -.200, 2.995), .9)]
    ps += [prof_x([(.05, 2.80), (-.215, 2.80), (-.215, 2.83), (.05, 2.845)], -1.02, 1.02, "PaintDark", .003), prof_x([(.05, 3.30), (-.13, 3.30), (-.13, 3.325), (.05, 3.335)], -1.02, 1.02, "PaintDark", .003)]
    ps += [cyl(.085, .10, (.88, -.19, 3.06), '-Y', "PaintDark", .008, 32), cyl(.050, .035, (.88, -.285, 3.06), '-Y', "SteelDark", .005, 28)]+[bolt((.88+.068*math.cos(t), -.29, 3.06+.068*math.sin(t)), '-Y', .007) for t in np.linspace(0, 2*math.pi, 7)[:-1]]
    for k in (0, 1): ps += hullpanel(1.20, zt-3.42, (-.61+1.22*k, .015, (3.39+zt)/2), style="plain", ch=.08, nx=3, nz=2)
    # call station and feed on the right, floor-level pull box on the left
    ps += jbox(.24, .34, .10, (1.62, .0, 1.36), "PaintGrey", 1)+[coffer(.15, .10, [(0, 0), (0, .004), (.006, .008)], (1.62, -.10, 1.44), "PlasticBlack", ch=.008, bv=.001, refine=False)]
    ps += [screen(.125, .078, (1.62, -.1085, 1.44), "doors")]+[cyl(.016, .014, (1.62+a, -.10, 1.30), '-Y', m, .003, 20) for a, m in ((-.045, "PaintGreen"), (.0, "PaintWhite"), (.045, "PaintRed"))]
    ps += conduit([(1.62, -.035, 1.54), (1.62, -.035, 2.05), (1.40, -.035, 2.05), (1.40, .03, 2.05)], .012)+[gland((1.62, -.040, 1.53), .013, 'Z')]
    ps += ledger(H)
    return export("SM_Hall_WallMidDoor", ps, col=[((-1.60, .24, H/2), (1.80, .52, H)), ((1.60, .24, H/2), (1.80, .52, H)), ((0, .24, 3.35), (1.42, .52, 2.3)), ((-1.875, -.065, .17), (1.25, .13, .34)), ((1.875, -.065, .17), (1.25, .13, .34))], ao_dist=.35)

@asset
def WallMidWindow():
    """Viewing port bay: thick bolted window ring on a doubler plate, opening clear through to y = +0.5 for the spine embrasure."""
    H = MH; zt = H-.44; W_, H_, c = 1.70, 1.05, 1.55; ps = skin(H, (W_, H_, c))+jambs(0, zt)
    # embrasure sleeve through the wall
    ps += [coffer(W_+.10, H_+.10, [(0, -.499), (.05, -.499), (.05, .02), (0, .02)], (0, 0, c), "PaintDark", ch=(.16,)*4, bv=.003, closed=True, slice=.25)]
    ps += [coffer(W_+.86, H_+.72, [(.30, -.40), (0, -.40), (0, .015), (.02, .030), (.30, .030)], (0, 0, c), "PaintDark", ch=.22, bv=.006, seg=3, closed=True)]
    ps += [coffer(W_+.36, H_+.36, [(.17, .02), (0, .02), (0, .085), (.025, .11), (.105, .11), (.172, .045)], (0, 0, c), "PaintGrey", ch=.24, bv=.007, seg=3, closed=True)]
    ps += [coffer(W_+.01, H_+.01, [(0, -.30), (.042, -.315), (.012, -.335), (.042, -.355), (.012, -.375), (.042, -.395), (0, -.41)], (0, 0, c), "Rubber", ch=(.14,)*4, bv=.002, closed=True, refine=False)]
    # heavy studs with cap nuts
    hw, hh = W_/2+.10, H_/2+.10
    P = [(s*x, t*hh) for x in (.12, .36, .60) for s in (-1, 1) for t in (-1, 1)]+[(s*hw, z) for z in (-.33, -.11, .11, .33) for s in (-1, 1)]+[(s*(hw-.075), t*(hh-.075)) for s in (-1, 1) for t in (-1, 1)]
    for x, z in P: ps += [cyl(.030, .014, (x, -.108, c+z), '-Y', "SteelDark", .003, 20), cyl(.021, .022, (x, -.120, c+z), '-Y', "SteelRaw", .003, 6), lathe([(0, 0), (.017, 0), (.014, .012), (.006, .019), (0, .020)], (x, -.141, c+z), '-Y', "SteelRaw", .001, 16)]
    # stainless wear lip in the reveal, drip rail on top, condensate tray and drain under the sill
    ps += [coffer(W_+.004, H_+.004, [(0, .045), (.018, .045), (.018, .060), (-.012, .068)], (0, 0, c), "Stainless", ch=(.14,)*4, bv=.002, closed=True, refine=False)]
    ps += [prof_x([(-.02, c+.78), (-.15, c+.735), (-.15, c+.70), (-.158, c+.70), (-.158, c+.742), (-.02, c+.792)], -1.10, 1.10, "PaintDark", .002)]
    t = c-H_/2-.21; ps += [prof_x([(-.02, t), (-.14, t), (-.14, t+.05), (-.132, t+.05), (-.132, t+.010), (-.02, t+.010)], -.98, .98, "Stainless", .001)]+[bx(s*.98-.003, s*.98+.003, -.14, -.02, t, t+.05, "Stainless", .001) for s in (-1, 1)]
    ps += pipe([(.80, -.085, t+.005), (.80, -.085, .52), (.80, .06, .52)], .014, "Stainless", 1.6, weld=False)
    ps += [cyl(.022, .02, (.80, -.085, t-.018), 'Z', "Stainless", .002, 18), box(.05, .09, .018, (.80, -.045, .72), "SteelDark", .003)]
    # surrounding structure
    e = W_/2+.43; zb, zu = c-H_/2-.36, c+H_/2+.36
    ps += kick(-2.43, 2.43)+[bx(-2.43, -e, .05, .40, .30, zt, "PaintDark", 0, slice=.8), bx(e, 2.43, .05, .40, .30, zt, "PaintDark", 0, slice=.8), bx(-e, e, .05, .40, .30, zb+.01, "PaintDark", 0, slice=.8), bx(-e, e, .05, .40, zu-.01, zt, "PaintDark", 0, slice=.8)]
    for s in (-1, 1): a, b = sorted((s*(e+.012), s*2.43)); ps += hullpanel(b-a, 2.06, ((a+b)/2, .015, 1.40), style="ribs", ch=.05, nx=2, nz=4)
    ps += [coffer(2*e-.02, zb-.36, [(0, 0), (0, .03), (.05, .03), (.075, .012)], (0, .015, (.35+zb)/2), "PaintGrey", ch=.04, bv=.005)]+bolt_frame(2*e-.09, zb-.43, 6, 2, (0, -.015, (.35+zb)/2), .009)
    ps += belt(-2.43, 2.43, 2.62, .20, .12)
    for k in range(2): ps += hullpanel(2.38, zt-2.80, (-1.215+2.43*k, .015, (2.75+zt-.02)/2), style="plain", ch=.10, nx=4, nz=2)
    # shutter guide motor and washer line
    ps += ledger(H)
    return export("SM_Hall_WallMidWindow", ps, col=[((-1.70, .24, H/2), (1.60, .52, H)), ((1.70, .24, H/2), (1.60, .52, H)), ((0, .24, .50), (1.82, .52, 1.0)), ((0, .24, 3.30), (1.82, .52, 2.4)), ((0, -.065, .17), (BAY, .13, .34)), ((0, .24, c), (W_, .1, H_))], ao_dist=.35)

@asset
def WallMidGlazing():
    """Control room front: wide opening 4.4 x 2.6 from z = 0.55, armoured sill, shutter box over the head."""
    H = MH; zt = H-.44; W_, H_, z0 = 4.40, 2.60, .55; c = z0+H_/2; z1 = z0+H_; ps = skin(H, (W_, H_, c))
    ps += [coffer(W_+.10, H_+.10, [(0, -.499), (.05, -.499), (.05, .0), (0, .0)], (0, 0, c), "PaintDark", bv=.004, closed=True, slice=.3)]
    ps += [bx(s*2.365-.135, s*2.365+.135, .004, .42, 0, zt, "PaintDark", .004) for s in (-1, 1)]
    ps += [bx(-2.2, 2.2, .02, .42, .02, z0-.05, "PaintDark", 0, slice=.8), bx(-2.2, 2.2, .02, .42, z1+.05, zt, "PaintDark", 0, slice=.8)]
    ps += [coffer(W_+.24, H_+.24, [(.117, -.01), (0, -.01), (0, .05), (.02, .065), (.085, .065), (.117, .02)], (0, 0, c), "PaintAccent", ch=0, bv=.006, seg=3, closed=True)]
    ps += [bolt((x, -.065, z), '-Y', .013) for x in np.linspace(-2.1, 2.1, 13) for z in (z0-.068, z1+.068)]
    # sill: sloped apron with vents and lifting eyes
    ps += [prof_x([(.40, 0), (-.095, 0), (-.095, .07), (-.13, .10), (-.13, .27), (-.055, .40), (.40, .40)], -2.5, 2.5, "PaintDark", .007, 3)]+bolt_line((-2.3, -.13, .22), (2.3, -.13, .22), 11, '-Y', .011)
    for x in (-1.38, 0, 1.38): ps += [coffer(.62, .10, [(0, -.02), (0, .008), (.014, .008), (.014, -.02)], (x, -.13, .145), "PaintDark", ch=.02, bv=.002, closed=True, refine=False)]+[box(.58, .006, .010, (x, -.133, .145+z), "SteelDark", .001) for z in (-.026, 0, .026)]
    # roller shutter housing with end plates, crank gearbox and guide rails
    q = [(.05, z1+.13), (-.20, z1+.13), (-.29, z1+.22), (-.29, z1+.52), (-.20, z1+.63), (.05, z1+.68)]; ps += [prof_x(q, -2.02, 2.02, "PaintGrey", .008, 3)]
    ps += [prof_x([(.05, z1+.10), (-.215, z1+.10), (-.318, z1+.205), (-.318, z1+.535), (-.215, z1+.655), (.05, z1+.71)], s*2.02-.014, s*2.02+.014, "PaintDark", .004) for s in (-1, 1)]
    ps += [prof_x([(-.285, z1+.23), (-.300, z1+.23), (-.300, z1+.51), (-.285, z1+.51)], x-.45, x+.45, "PaintGrey", .004) for x in (-1.42, -.47, .48, 1.43)]+[bolt((x+a, -.300, z1+z), '-Y', .009) for x in (-1.42, -.47, .48, 1.43) for a in (-.40, 0, .40) for z in (.265, .475)]
    ps += [prof_x([(-.05, z1+.125), (-.185, z1+.125), (-.185, z1+.075), (-.165, z1+.075), (-.165, z1+.105), (-.05, z1+.105)], -1.98, 1.98, "PaintDark", .003), prof_x([(-.075, z1+.115), (-.145, z1+.115), (-.145, z1+.02), (-.12, z1-.0), (-.10, z1-.0), (-.075, z1+.02)], -1.96, 1.96, "SteelGalv", .004)]
    ps += [handle((x, -.145, z1+.055), .16, .007, .035, False) for x in (-.9, .9)]
    ps += [poly([(.02, zt), (-.10, zt), (-.10, zt-.03), (-.24, z1+.58), (-.24, z1+.50), (.02, z1+.50)], .016, 'X', (x+k*.05-.008, 0, 0), "PaintDark", .004) for x in (-1.88, 0.0, 1.88) for k in (-1, 1)]
    ps += ledger(H)
    return export("SM_Hall_WallMidGlazing", ps, col=[((-2.35, .24, H/2), (.30, .52, H)), ((2.35, .24, H/2), (.30, .52, H)), ((0, .20, z0/2), (BAY, .60, z0)), ((0, .20, (z1+H)/2), (BAY, .60, H-z1))], ao_dist=.35)

@asset
def WallHigh():
    """Upper wall under the roof: calm sheet between tapered ribs. The bottom 0.5 m stays flush for the crane runway."""
    H = 5.0; ps = skin(H)+jambs(0, H-.5); ps += girder(H-.50, H, .12, stiff=.833)
    ps += [bx(-2.43, 2.43, .10, .42, 0, H-.5, "PaintDark", 0, slice=1.0), bx(-2.5, 2.5, -.04, .40, 0, .05, "PaintDark", .005), bx(-2.5, 2.5, -.015, .10, .05, .34, "PaintDark", .005)]+bolt_line((-2.2, -.015, .20), (2.2, -.015, .20), 9, '-Y', .014)
    # tapered ribs: deep at the head where they pick up the roof, thin at the foot
    X = (-1.42, 0.0, 1.42)
    for x in X:
        o = [(.12, .34), (-.05, .34), (-.09, .70), (-.13, 2.6), (-.20, 3.7), (-.33, 4.30), (-.33, 4.50), (.12, 4.50)]
        ps += [poly(o, .024, 'X', (x-.012, 0, 0), "PaintDark", .004, slice=.3)]
        fl = [(-.05, .34), (-.09, .70), (-.13, 2.6), (-.20, 3.7), (-.33, 4.30), (-.33, 4.50)]; ps += [poly(fl+[(a-.022, b) for a, b in fl[::-1]], .20, 'X', (x-.10, 0, 0), "PaintDark", .006, slice=.3)]
        for z, d in ((.95, .10), (1.85, .12), (2.75, .14), (3.45, .185), (4.02, .27)): ps += [poly([(-.085, .10), (-.085, -d+.02), (.085, -d+.02), (.085, .10)], .012, 'Z', (x, 0, z), "PaintDark", .002)]
        ps += [bolt((x+s*.07, -.155-.0*z, z), '-Y', .012) for s in (-1, 1) for z in ()]
        ps += [weld((x+.016, .035, .40), (x+.016, .035, 4.45), .006, "PaintDark")]
    # wide plain sheets with a single horizontal lap
    B_ = [(-2.43, X[0]-.03), (X[0]+.03, X[1]-.03), (X[1]+.03, X[2]-.03), (X[2]+.03, 2.43)]
    for a, b in B_:
        for z0, z1 in ((.36, 2.30), (2.33, H-.52)): ps += [coffer(b-a-.01, z1-z0, [(0, 0), (0, .05), (.05, .05), (.09, .025)], ((a+b)/2, .10, (z0+z1)/2), "PaintGrey", ch=.0, bv=.006, seg=3)]+[bolt((a+.035 if i else b-.035, .05, z), '-Y', .010) for i in (0, 1) for z in np.linspace(z0+.12, z1-.12, 5)]
        if b-a > 1.2: ps += [swage(b-a-.34, .07, .022, ((a+b)/2, .0755, z)) for z in (.72, .92)]
    # one conduit with a splice box, the only fine detail
    ps += [strutrail(.16, (.42, .045, z), 'X', .036) for z in (1.0, 2.0, 3.0, 4.0)]+pipe([(.42, .022, 0), (.42, .022, H-.5)], .021, "SteelGalv", weld=False)+[q for z in (1.0, 2.0, 3.0, 4.0) for q in move(ubolt(.021, .006), .42, .022, z)]+jbox(.20, .26, .10, (.42, .05, 2.55), "PaintGrey", 0)
    return export("SM_Hall_WallHigh", ps, col=[((0, .24, H/2), (BAY, .5, H))], ao_dist=.4)

def stud(at, axis='-Y', r=.02, mat="SteelDark"):
    """Far-distance bolt: plain hex prism (24 tris)."""
    c = cyl(r, r*.8, (0, 0, 0), axis, mat, 0, 6); c.raw = True; return c.move(*at)

@asset
def Buttress():
    """Stepped fabricated column on the bay line, z 0-18. Haunch tops: 3.82 and 8.32 carry the deck edge channels (deck at 4.0 / 8.5),
    13.0 carries the crane runway beam. Shaft depth 0.58 / 0.50 / 0.44 / 0.36, haunches 0.75."""
    ps = []; HT = 18.0
    F = [(-.58, .05), (-.56, 2.62), (-.75, 3.16), (-.75, 3.82), (-.50, 3.82), (-.48, 7.10), (-.75, 7.68), (-.75, 8.32), (-.44, 8.32), (-.42, 11.70), (-.75, 12.34), (-.75, 13.0), (-.36, 13.0), (-.32, HT)]
    ps += [bx(-.45, .45, -.030, .0, 0, HT, "PaintDark", .005, slice=.4)]
    core = [(-.02, .05)]+[q for i, (y, z) in enumerate(F) for q in ([(y+.060, z-.10), (y+.100, z-.06)] if i in (1, 5, 9) else [(y+(.060 if i not in (2, 3, 6, 7, 10, 11) else .09), z-(.04 if i in (3, 7, 11) else 0))])]+[(-.02, HT)]      # under a haunch the box steps back behind the cover plate
    ps += [poly(core, .44, 'X', (-.22, 0, 0), "PaintDark", .005, slice=.3)]
    # shaft: twin front flanges with pressed cover plates sunk between them
    for (y0, z0), (y1, z1), gap in ((F[0], F[1], .55), (F[4], F[5], 0), (F[8], F[9], 0), (F[12], F[13], 0)):
        for s_ in (-1, 1):
            x0, x1 = sorted((s_*.13, s_*.36)); ps += [poly([(y0, z0), (y1, z1), (y1+.028, z1), (y0+.028, z0)], x1-x0, 'X', (x0, 0, 0), "PaintDark", .005, 2, slice=.3)]
            ps += [poly([(y0+.02, z0), (y1+.02, z1), (y1+.075, z1), (y0+.075, z0)], .02, 'X', (s_*.146-.01, 0, 0), "PaintDark", .002, slice=.5)]
        ang = math.degrees(math.atan2(y1-y0, z1-z0)); lo = z0+gap+.04; n = max(2, round((z1-lo)/1.15)); h = (z1-lo)/n
        for i in range(n):
            z = lo+h*(i+.5); y = y0+(y1-y0)*(z-z0)/(z1-z0)+.052
            if (round(z*10)) % 7 == 3 and i: continue      # cover lost: conduit and web visible
            q = [coffer(.235, h-.05, [(0, 0), (0, .020), (.022, .020), (.036, .008)], mat="PaintGrey", ch=.03, bv=.003)]+[swage(.055, h-.36, .012, (0, -.0075, 0))]+bolts([(sx*.103, -.020, sz*(h/2-.12)) for sx in (-1, 1) for sz in (-1, 1)], '-Y', .008)
            ps += move(rot(q, x=-ang), 0, y, z)
        ps += [poly([(y0+.0550, z0+.05), (y1+.0550, z1-.02), (y1+.105, z1-.02), (y0+.105, z0+.05)], .070, 'X', (-.035, 0, 0), "SteelGalv", .004, slice=.5)]      # flat conduit leans with the shaft, 3 mm behind the covers
    # haunches: box knuckle in structure colour, ochre only where the crane runway sits (seat and pin boss of the top one); load runs seat plate -> cheeks -> pin and web bolts -> rear flange
    for (ya, za), (yb, zb), (yt, zt) in ((F[1], F[2], F[3]), (F[5], F[6], F[7]), (F[9], F[10], F[11])):
        hm = "PaintAccent" if zt > 12 else "PaintDark"
        ps += [box(.90, .72, .036, (0, -.39, zt-.018), hm, .006)]
        o = [(-.031, za+.10), (ya+.20, za-.10), (ya+.004, za-.10), (ya+.004, za+.02), (yb+.004, zb+.02), (yb+.004, zt-.036), (-.031, zt-.036)]
        hc = (-.36, zt-.40)
        for s_ in (-1, 1):
            ps += [poly(o, .032, 'X', (s_*.394-.016, 0, 0), "PaintDark", .007, 3, holes=[circle(.11, hc, 28)], slice=.2)]
            ps += [tube(.155, .108, .030, (s_*.394+(s_*.016 if s_ > 0 else -.046), *hc), 'X', hm, .006, 36), cyl(.080, .032, (s_*.394+(.0 if s_ > 0 else -.032), *hc), 'X', "SteelRaw", .008, 32), box(.018, .05, .20, (s_*.434, hc[0], hc[1]), "SteelDark", .004)]
            ps += [bolt((s_*.411, y, z), 'X' if s_ > 0 else '-X', .018) for y, z in ((-.085, zt-.12), (-.085, zt-.30), (-.085, zt-.48), (-.085, zt-.66), (-.085, zt-.84), (-.20, zt-.90), (-.62, zt-.12), (-.62, zt-.26), (-.20, zt-.12), (-.34, zt-.12), (-.48, zt-.12))]
            ps += [poly([(ya, za-.10), (ya, za), (yb, zb), (yb, zt-.037), (yb+.03, zt-.037), (yb+.03, zb+.01), (ya+.03, za+.01), (ya+.03, za-.10)], .15, 'X', ((.235 if s_ > 0 else -.385), 0, 0), "PaintDark", .006, 3, slice=.2)]
        ps += [poly([(ya+.05, za-.05), (ya+.05, za+.03), (yb+.055, zb+.03), (yb+.055, zt-.037), (yb+.075, zt-.037), (yb+.075, zb), (ya+.07, za-.05)], .47, 'X', (-.235, 0, 0), "PaintGrey", .004, slice=.3)]
        ps += [box(.47, .035, .06, (0, yb+.045, z), "PaintDark", .006) for z in (zb+.10, zt-.10)]+[bolt((x, yb+.055, zt-.33+dz), '-Y', .015) for x in (-.14, 0, .14) for dz in (-.07, .07)]
        ps += [bolt((x, y, zt), 'Z', .016) for x in (-.38, .38) for y in (-.69, -.60)]
    # web stiffeners on the free side (-X)
    zone = ((2.45, 3.86), (6.95, 8.36), (11.55, 13.05))
    for z in [z for z in np.arange(.72, HT-.2, .74) if not any(b < z < t for b, t in zone)]:
        k = max(i for i in range(len(F)-1) if F[i][1] <= z); y0 = F[k][0]+(F[k+1][0]-F[k][0])*(z-F[k][1])/max(.01, F[k+1][1]-F[k][1])
        ps += [poly([(-.22, -.03), (-.41, -.03), (-.41, -.07), (-.345, y0+.09), (-.345, y0+.030), (-.22, y0+.030)], .016, 'Z', (0, 0, z), "PaintDark", .003), weld((-.222, -.05, z+.020), (-.222, y0+.06, z+.020), .006, "PaintDark")]
    # bolted splices between shipping lengths, straddling the twin flanges
    for z, y in ((5.75, -.488), (10.15, -.430), (15.2, -.342)):
        for s_ in (-1, 1): ps += [box(.21, .022, .84, (s_*.245, y-.011, z), "PaintDark", .005, slice=.2)]+bolts([(s_*.245+x, y-.022, z+dz) for x in (-.06, .06) for dz in (-.35, -.25, -.15, -.05, .05, .15, .25, .35)], '-Y', .016)
        ps += [box(.024, abs(y)-.17, .70, (-.232, y/2-.005, z), "PaintDark", .004, slice=.3)]+bolts([(-.244, yy, z+dz) for yy in (-.115, y+.13) for dz in (-.28, -.17, -.06, .06, .17, .28)], '-X', .015)
    # base: base plate on grout, anchor rods with double nuts, gussets, bolted kick guard
    ps += [box(.90, .75, .05, (0, -.375, .025), "PaintDark", .006)]
    for s_ in (-1, 1):
        for y in (-.13, -.40, -.67): ps += [cyl(.036, .012, (s_*.395, y, .05), 'Z', "SteelRaw", .002, 24), cyl(.032, .030, (s_*.395, y, .062), 'Z', "SteelDark", .004, 6), cyl(.032, .022, (s_*.395, y, .095), 'Z', "SteelDark", .004, 6), cyl(.017, .16, (s_*.395, y, .05), 'Z', "SteelRaw", .003, 16)]
        ps += [poly([(s_*.22, .05), (s_*.44, .05), (s_*.44, .10), (s_*.34, .52), (s_*.22, .52)][::s_], .022, 'Y', (0, y, 0), "PaintDark", .004) for y in (-.275, -.54)]
        ps += [poly([(-.55, .05), (-.735, .05), (-.735, .09), (-.59, .46), (-.55, .46)], .022, 'X', (s_*.25-.011, 0, 0), "PaintDark", .004)]
    ps += [prof_x([(-.555, .10), (-.63, .10), (-.63, .40), (-.60, .47), (-.555, .47)], -.20, .20, "PaintGrey", .008, 3)]+bolts([(x, -.63, z) for x in (-.14, .14) for z in (.17, .34)], '-Y', .014)
    # cable riser on +X between the flanges: ladder, cables, clamps
    ps += move(rot(ladderrack(HT-.8, .24, (0, 0, 0)), z=90), .222, -.163, .55+(HT-.8)/2)
    for k, y in enumerate(np.linspace(-.258, -.092, 6)):
        r = (.018, .012, .022, .014, .020, .011)[k]; n = 24; q = [(.296+r+R(-.003, .004), y+R(-.006, .006), .45+(HT-.45)*i/n) for i in range(n+1)]; ps.append(sweep(curve(q, 3), r, ("Rubber", "PlasticGrey", "Rubber")[k % 3], 10))
    for z in np.arange(1.0, HT-.3, .98):
        if not any(b < z < t for b, t in zone): ps += [box(.020, .225, .034, (.352, -.175, z), "SteelGalv", .003)]+[bolt((.362, y, z), 'X', .007) for y in (-.272, -.080)]
    # one local box per level, fed from the riser
    for z, y0 in ((1.45, -.569), (4.95, -.493), (9.45, -.433)):
        ps += jbox(.20, .30, .09, (.245, y0+.003, z), "PaintGrey", 2)+pipe([(.309, y0-.032, z-.15), (.309, y0-.032, z-.32), (.40, y0-.032, z-.32), (.40, -.20, z-.32), (.30, -.20, z-.32)], .011, "SteelGalv", 2.5, weld=False)
    ps += led((.215, -.659, 1.53), "EmisGreen", .009)
    return export("SM_Hall_Buttress", ps, col=[((0, -.375, .25), (.90, .75, .5)), ((0, -.29, 1.6), (.84, .58, 2.4)), ((0, -.375, 3.3), (.90, .75, 1.04)), ((0, -.25, 5.6), (.84, .50, 3.6)), ((0, -.375, 7.85), (.90, .75, .94)), ((0, -.22, 10.2), (.84, .44, 3.8)), ((0, -.375, 12.5), (.90, .75, 1.0)), ((0, -.18, 15.5), (.90, .36, 5.0))], ao_dist=.35)

# ================================================================== one-offs that break the bay grid (placed by hand, not per bay)
def breaksheet(w, h, d=.007, mat="SteelGalv", n=6, dent=None):
    """Duct sheet facing -Y, centred, cross-broken to a flat pyramid so it does not drum. dent = (x, z, radius, depth)."""
    N = 2*n; V, F_ = [], []
    for j in range(N+1):
        for i in range(N+1):
            u, v = i/n-1, j/n-1; x, z = u*w/2, v*h/2; o = d*(1-max(abs(u), abs(v)))
            if dent: o -= dent[3]*math.exp(-((x-dent[0])**2+(z-dent[1])**2)/dent[2]**2)*(1-max(abs(u), abs(v))**6)
            V.append((x, -o, z))
    for j in range(N):
        for i in range(N):
            a = j*(N+1)+i; b, c, e = a+1, a+N+2, a+N+1
            F_ += [(a, b, c), (a, c, e)] if (i < n) == (j < n) else [(a, b, e), (b, c, e)]
    me = bpy.data.meshes.new("sheet"); me.from_pydata(V, [], F_); me.update(); return Part(me, mat, 0, raw=True, smooth=12 if not dent else 40)

def ductflange(x0, x1, y0, y1, z, bolts_=True, t=.020, w=.036):
    """Pair of duct flanges with gasket round a rectangular section, bolted; z = joint plane."""
    ps = []
    for s in (-1, 1):
        a, b = sorted((z+s*.003, z+s*(.003+t))); ps += [bx(x0-w, x1+w, y0-w, y0+.004, a, b, "SteelGalv", .003, 1)]+[bx(*sorted((x, x+e*w)), y0+.004, y1, a, b, "SteelGalv", .003, 1) for x, e in ((x0, -1), (x1, 1))]
    ps += [bx(x0-w+.006, x1+w-.006, y0-w+.006, y0+.002, z-.0031, z+.0031, "Rubber", 0)]+[bx(*sorted((x, x+e*(w-.006))), y0, y1, z-.0031, z+.0031, "Rubber", 0) for x, e in ((x0, -1), (x1, 1))]
    if bolts_:
        q = [(x, y0-w*.55) for x in np.linspace(x0-w*.5, x1+w*.5, 6)]+[(x, y) for x in (x0-w*.55, x1+w*.55) for y in np.linspace(y0+.13, y1-.06, 3)]
        ps += [bolt((x, y, z+t+.003), 'Z', .008) for x, y in q]+[bolt((x, y, z-t-.003), '-Z', .008) for x, y in q]
    return ps

def ductlength(x0, x1, y0, y1, z0, z1, stiff=True, dent=None, mats="SteelGalv"):
    """Straight duct length: three cross-broken sheets, plain back, folded corner seams, one stiffening angle."""
    h, zc = z1-z0, (z0+z1)/2; ps = [breaksheet(x1-x0, h, .009, mats, dent=dent).move((x0+x1)/2, y0, zc)]
    for s, x in ((-1, x0), (1, x1)): ps += [breaksheet(y1-y0, h, .006, mats, 4).rot(z=90*s).move(x, (y0+y1)/2, zc)]
    ps += [bx(x0+.01, x1-.01, y1-.010, y1, z0, z1, mats, 0, slice=.8)]
    ps += [bx(*sorted((x-e*.018, x+e*.0045)), y0-.0045, y0+.020, z0+.022, z1-.022, mats, .002, 1, slice=.5) for x, e in ((x0, -1), (x1, 1))]
    if stiff:
        ps += [bx(x0-.026, x1+.026, y0-.030, y0-.0005, zc-.015, zc+.015, mats, .003, 1, slice=.3)]+[bx(*sorted((x+e*.0005, x+e*.026)), y0, y1, zc-.015, zc+.015, mats, .003, 1, slice=.3) for x, e in ((x0, -1), (x1, 1))]
        ps += [bolt((x, y0-.030, zc), '-Y', .005) for x in np.linspace(x0+.08, x1-.08, 6)]
    return ps

@asset
def DuctRiser():
    """One-off: extract duct from a floor level intake up into a plenum bolted over a louvre bank (WallMidB two levels up). Origin bottom centre of the duct at the wall plane, front -Y.
    Duct 1.16 x 0.48 on 0.20 stand-off, z 0-9.4; plenum x -0.70..2.46, z 9.4-12.16 (louvre module centred at x = +1.30, its floor at z = 8.5)."""
    ps = []; x0, x1, y0, y1 = -.58, .58, -.68, -.20
    # intake box on feet: bar grille in front, mesh on the free side
    for sx in (-1, 1):
        for y in (-.62, -.27): ps += [box(.05, .05, .34, (sx*.52, y, .185), "PaintDark", .004), box(.13, .12, .014, (sx*.52, y, .008), "PaintDark", .003), bolt((sx*.52+.042, y, .015), 'Z', .008), bolt((sx*.52-.042, y, .015), 'Z', .008)]
    ps += [bx(x0-.02, x1+.02, y0-.02, y1, .345, .385, "PaintDark", .004), bx(x0+.03, x1-.03, y1-.02, y1, .38, 1.60, "PlasticBlack", 0), bx(x0+.02, x1-.02, y0+.30, y0+.31, .38, 1.60, "PlasticBlack", 0)]
    ps += [coffer(1.16, 1.22, [(.085, -.05), (0, -.05), (0, .010), (.012, .022), (.070, .022), (.085, .008)], (0, y0, .995), "SteelGalv", ch=.0, bv=.003, closed=True)]+bolt_frame(1.08, 1.14, 5, 5, (0, y0-.022, .995), .007)
    ps += [box(1.00, .040, .0045, (0, y0+.010, .425+.045*k+.022), "SteelGalv", .0008, 1, rot=(-28, 0, 0)) for k in range(25)]+[box(.008, .030, 1.06, (x, y0+.034, .995), "SteelGalv", .001, 1) for x in (-.25, .25)]
    for s, x in ((-1, x0), (1, x1)): ps += [coffer(.48, 1.22, [(0, -.02), (0, 0), (.02, .006), (.05, .006), (.065, 0)], mat="SteelGalv", ch=.0, bv=.003).rot(z=90*s).move(x, (y0+y1)/2, .995)]
    ps += ductflange(x0, x1, y0, y1, 1.625)+ductlength(x0, x1, y0, y1, 1.625, 2.36, False)+ductflange(x0, x1, y0, y1, 2.36)
    # shut-off damper: blade shafts, levers and link bar, pneumatic drive, position plate
    ps += [bx(x0-.012, x1+.012, y0-.012, y1, 2.384, 2.956, "PaintGrey", .005)]+ductflange(x0, x1, y0, y1, 2.98)
    for k in range(4):
        z = 2.455+.143*k; ps += [cyl(.030, .012, (-.24, y0-.012, z), '-Y', "SteelDark", .002, 20), cyl(.013, .046, (-.24, y0-.012, z), '-Y', "SteelRaw", .002, 14), poly([(-.255, z-.018), (-.225, z-.018), (-.205, z+.060), (-.222, z+.060)], .008, 'Y', (0, y0-.048, 0), "SteelDark", .002), cyl(.007, .026, (-.2135, y0-.036, z+.050), '-Y', "SteelRaw", .001, 10)]
    ps += [box(.024, .006, .52, (-.2135, y0-.057, 2.72), "SteelGalv", .002)]
    ps += jbox(.30, .22, .085, (.27, y0-.012, 2.70), "PaintBlue", 2, .009)+[cyl(.040, .24, (-.13, y0-.060, 2.815), 'X', "SteelDark", .006, 24), cyl(.010, .09, (-.215, y0-.060, 2.815), 'X', "SteelRaw", .001, 12), box(.05, .040, .10, (.0, y0-.030, 2.815), "PaintDark", .003), coffer(.13, .16, [(0, 0), (0, .004), (.006, .006)], (-.43, y0-.012, 2.62), "PaintWhite", ch=.01, bv=.001, refine=False), box(.010, .005, .11, (-.43, y0-.021, 2.62), "PaintRed", .001).rot(y=52, about=(-.43, 0, 2.60))]
    ps += led((.20, y0-.098, 2.76), "EmisAmber", .009)+[sweep(fillet([(.33, y0-.05, 2.60), (.33, y0-.05, 2.50), (.65, y0-.02, 2.45), (.66, -.14, 2.45), (.66, -.06, 2.30), (.66, -.055, .50)], .06, 5), .011, "Rubber", 10)]
    # straight lengths; one sheet was hit from the walkway side
    Z = (2.98, 4.42, 5.86, 7.30, 8.74)
    for i, (a, b) in enumerate(zip(Z, Z[1:])): ps += ductlength(x0, x1, y0, y1, a, b, i != 1, (.22, .30, .20, .045) if i == 2 else None)+ductflange(x0, x1, y0, y1, b)
    # inspection door with wedge latches, test ports with chained caps, flow arrow
    ps += [coffer(.56, .46, [(0, 0), (0, .012), (.012, .018), (.05, .018), (.075, .010)], (-.12, y0-.010, 5.12), "SteelGalv", ch=.03, bv=.003)]+[q for sx in (-1, 1) for sz in (-1, 1) for q in latch((-.12+sx*.245, y0-.026, 5.12+sz*.13), .9)]+handle((-.12, y0-.020, 5.12), .16, .007, .040, False)
    ps += [q for x in (.32, .43) for q in (tube(.020, .014, .030, (x, y0, 4.70), '-Y', "SteelDark", .002, 18), cyl(.023, .014, (x, y0-.028, 4.70), '-Y', "Brass", .002, 6))]
    ps += [poly([(.36, 6.98), (.27, 6.85), (.325, 6.85), (.325, 6.70), (.395, 6.70), (.395, 6.85), (.45, 6.85)], .0035, 'Y', (0, y0-.0125, 0), "PaintWhite", 0)]
    # carrying brackets on the wall girders and the belt
    for z in (3.66, 6.33, 8.26):
        yb = -.12 if z == 6.33 else -.10
        for s in (-1, 1):
            ps += [box(.16, .016, .26, (s*.665, yb-.008, z), "PaintDark", .004)]+[bolt((s*.665+a, yb-.016, z+b), '-Y', .011) for a in (-.055, .055) for b in (-.09, .09)]
            ps += [strut((s*.655, yb-.016, z+.05), (s*.655, y0-.050, z+.05), .042, .070, "PaintDark", 'C', .006), poly([(yb-.014, z+.012), (yb-.014, z-.11), (yb-.05, z-.11), (-.50, z+.012)], .010, 'X', (s*.655-.005, 0, 0), "PaintDark", .003)]
        ps += [bx(-.70, .70, y0-.076, y0-.034, z+.020, z+.085, "PaintDark", .004)]+[bolt((s*.655, y0-.076, z+.052), '-Y', .010) for s in (-1, 1)]
    # canvas joint, neck, plenum over the louvre frame
    z = Z[-1]+.024
    for k in range(6): e = .004 if k % 2 else -.022; ps += [bx(x0-e, x1+e, y0-e, y1+e, z+.040*k, z+.040*k+.0395, "Rubber", .014, 3)]
    z += .24; ps += ductflange(x0, x1, y0, y1, z+.024)+[bx(x0, x1, y0, y1, z+.04, 9.46, "SteelGalv", .004)]
    a, b, c, d = -.70, 2.46, 9.42, 12.16; pr = [(-.14, c), (-.72, c), (-.72, 10.86), (-.40, d), (-.14, d)]
    ps += [poly(_refine(pr, .03, True, 2.3), .012, 'X', (x-.006, 0, 0), "SteelGalv", .003, slice=.3) for x in (a+.006, b-.006)]
    W = (b-a)/3
    for k in range(3): ps += [breaksheet(W-.004, 10.86-c, .010, dent=(-.1, .2, .26, .03) if k == 2 else None).move(a+W*(k+.5), -.72, (c+10.86)/2)]
    al = math.degrees(math.atan2(.32, d-10.86)); L = math.hypot(.32, d-10.86)
    for k in range(3): ps += [breaksheet(W-.004, L, .010).rot(x=-al).move(a+W*(k+.5), -.56, (10.86+d)/2)]
    ps += [bx(a, b, -.72, -.14, c, c+.010, "SteelGalv", .002, slice=.6), bx(a, b, -.40, -.14, d-.010, d, "SteelGalv", .002, slice=.6), bx(a, b, -.165, -.155, c, d, "PlasticBlack", 0)]
    for x in (a+W, a+2*W, a-.006, b+.006): ps += [poly([(-.70, c-.010), (-.756, c-.010), (-.756, 10.87), (-.432, d+.012), (-.395, d+.012), (-.722, 10.84)], .034, 'X', (x-.017, 0, 0), "SteelGalv", .004)]+[bolt((x, -.756, zz), '-Y', .008) for zz in np.arange(c+.12, 10.8, .26)]
    ps += [bx(a-.024, b+.024, -.760, -.690, 10.838, 10.880, "SteelGalv", .004), bx(a-.024, b+.024, -.752, -.140, c-.034, c-.002, "PaintDark", .004), bx(a-.024, b+.024, -.440, -.140, d+.002, d+.030, "PaintDark", .004)]; soft(ps[-3:], .5)
    for zz in (10.0, 11.4): ps += [bx(*sorted((x, x+s*.030)), -.66 if zz < 10.8 else -.48, -.16, zz-.016, zz+.016, "SteelGalv", .003) for s, x in ((-1, a), (1, b))]
    ps += [coffer(b-a+.02, d-c+.01, [(.05, -.020), (0, -.020), (0, .012), (.05, .012)], ((a+b)/2, -.128, (c+d)/2), "PaintDark", bv=.003, closed=True, refine=False)]; soft(ps[-1:], .4)
    # cleaning hatch
    ps += [coffer(.62, .62, [(0, 0), (0, .014), (.014, .020), (.055, .020), (.08, .010)], (a+W*1.5, -.730, 10.18), "SteelGalv", ch=.04, bv=.003)]+[q for sx in (-1, 1) for sz in (-1, 0, 1) for q in latch((a+W*1.5+sx*.275, -.748, 10.18+sz*.20), 1.0)]+handle((a+W*1.5, -.742, 10.18), .20, .008, .045, False)
    return export("SM_Hall_DuctRiser", ps, col=[((0, -.36, 4.7), (1.24, .72, 9.4)), (((a+b)/2, -.44, (c+d)/2), (b-a, .62, d-c))], ao_dist=.35)

def glyphs(text, H=1.0, s=.18, gap=.04):
    """Stencil block letters as flat outlines, upper left chamfered corners, bridges like a cut stencil. Returns (outlines, width); origin lower left."""
    out = []; x = 0; W_ = H*.62; c, ci = H*.17, H*.075
    def half(m):      # left half of a rounded-off ring, m mirrors it
        q = [(W_/2-gap/2, 0), (c, 0), (0, c), (0, H-c), (c, H), (W_/2-gap/2, H), (W_/2-gap/2, H-s), (s+ci, H-s), (s, H-s-ci), (s, s+ci), (s+ci, s), (W_/2-gap/2, s)]
        return [(W_-a, b) for a, b in q][::-1] if m else q
    for ch in text:
        if ch in "0C":
            out.append([(x+a, b) for a, b in half(0)])
            if ch == "0": out.append([(x+a, b) for a, b in half(1)])
            else:
                for m in (0, 1):
                    q = [(W_/2+gap/2, H), (W_-c, H), (W_, H-c), (W_, H-s-.15*H), (W_-s, H-s-.15*H), (W_-s, H-s-ci), (W_-s-ci, H-s), (W_/2+gap/2, H-s)]; q = [(a, H-b) for a, b in q][::-1] if m else q; out.append([(x+a, b) for a, b in q])
            x += W_+H*.16
        elif ch == "1": out.append([(x+H*.02, H*.70), (x+H*.02, H*.80), (x+H*.18, H), (x+H*.36, H), (x+H*.36, H*.5+gap/2), (x+H*.36-s, H*.5+gap/2), (x+H*.36-s, H*.76)]); out.append([(x+H*.36-s, 0), (x+H*.36, 0), (x+H*.36, H*.5-gap/2), (x+H*.36-s, H*.5-gap/2)]); x += H*.50
        elif ch == "-": out.append([(x+H*.02, H*.5-s/2), (x+H*.34, H*.5-s/2), (x+H*.34, H*.5+s/2), (x+H*.02, H*.5+s/2)]); x += H*.50
    return out, x-H*.16*(text[-1] in "0C")-H*.14*(text[-1] in "1-")

@asset
def BigNumber():
    """One-off: bay number board C-01, 4.0 x 1.8 m, three bolted sheets on an angle frame that stands 0.27 off the wall. Origin centre of the board at the wall plane, front -Y."""
    W_, H_, y = 4.0, 1.80, -.27; ps = []; xs = (-2.0, -.72, .66, 2.0)
    for i, (a, b) in enumerate(zip(xs, xs[1:])):
        ps += [coffer(b-a-.008, H_, [(0, 0), (0, .006)], ((a+b)/2, y+.006, 0), "PaintDark", ch=[(.12, 0, 0, .12), 0, (0, .12, .12, 0)][i], bv=.0015, seg=1)]; soft(ps[-1:], .55)
        q = [(x, z) for x in (a+.045, b-.045) for z in np.linspace(-.72, .72, 5)]+[(x, z) for x in np.linspace(a+.32, b-.32, 2) for z in (-.86, .86)]; q = [p_ for p_ in q if abs(p_[0])+abs(p_[1]) < 2.72 and (i, round(p_[0], 2), round(p_[1], 2)) != (1, .61, .36)]
        ps += [r_ for x, z in q for r_ in (cyl(.016, .0020, (x, y, z), '-Y', "SteelRaw", 0, 18), bolt((x, y-.0020, z), '-Y', .0085))]
    G, w = glyphs("C-01", 1.18, .215, .045); ps += [poly([(x-w/2, z-.50) for x, z in g], .0035, 'Y', (0, y-.0035, 0), "PaintWhite", .0006, 1, slice=.12) for g in G]
    ps += [bx(-1.80, 1.80, y-.0035, y, -.665, -.640, "PaintWhite", .0006, 1, slice=.12)]+sign("HALL", .62, (-1.49, y-.0005, -.765), backing=False)
    for z in (-.80, 0, .80): ps += [prof_x([(y+.007, z-.035), (y+.077, z-.035), (y+.077, z-.028), (y+.014, z-.028), (y+.014, z+.035), (y+.007, z+.035)], -1.96, 1.96, "SteelGalv", .002, 1)]
    for x in (-1.72, -.62, .52, 1.76):
        ps += [bx(x-.030, x+.030, y+.078, y+.108, -.98, .98, "PaintDark", .004)]
        for z in (-.86, .86): ps += [strut((x, y+.10, z), (x, -.012, z), .05, .05, "PaintDark", 'C', .006), box(.15, .014, .15, (x, -.007, z), "PaintDark", .003)]+[bolt((x+a, -.014, z+b), '-Y', .010) for a in (-.05, .05) for b in (-.05, .05)]
    return export("SM_Hall_BigNumber", ps, col=[((0, -.14, 0), (4.0, .27, 1.8))], ao_dist=.25)

@asset
def CableTray15():
    """One-off: feeder tray over three bays, standing on the buttress haunches (seat plates 4.32 above the deck datum) with wall brackets at mid bay. The middle bay lost its bracket and sags.
    Origin: middle of the run, wall plane, z = haunch seat. x -7.5..7.5 (buttress axes at -7.5, -2.5, 2.5, 7.5), tray y -0.87..-0.49, underside z +0.16."""
    ps = []; yi, yo = -.49, -.87; zb = .16; D = .10
    sag = lambda x: -.115*math.cos(math.pi*x/5)**2 if abs(x) < 2.5 else -.012*math.sin(math.pi*(abs(x)-2.5)/2.5)**2
    X = np.arange(-7.85, 7.86, .05)
    # side rails with turned-in lips; splice plates every 3 m
    for y, e in ((yi, -1), (yo, 1)):
        pr = [(0, 0), (e*.022, 0), (e*.022, .003), (e*.003, .003), (e*.003, D-.003), (e*.018, D-.003), (e*.018, D), (0, D)]; R_ = [[(x, y+a, zb+sag(x)+b) for a, b in (pr if e > 0 else pr[::-1])] for x in X[::3]]
        ps += [_loops(R_, "SteelGalv", 0, 1, 9)]
        for x in (-6.2, -3.2, -.35, 2.9, 5.9): ps += [box(.22, .004, .066, (x, y-e*.0045, zb+sag(x)+D/2), "SteelGalv", .001, 1)]+[bolt((x+a, y-e*.0065, zb+sag(x)+D/2+b), 'Y' if e < 0 else '-Y', .007) for a in (-.08, -.03, .03, .08) for b in (-.016, .016)]
    ps += [box(.030, yi-yo-.006, .014, (x, (yi+yo)/2, zb+sag(x)+.011), "SteelGalv", .002, 1) for x in np.arange(-7.7, 7.75, .30)]
    # stools on the haunch seats, wall brackets on the deck girders of the outer bays, torn-off bracket plate in the middle one
    for x in (-7.5, -2.5, 2.5, 7.5):
        ps += [bx(x-.13, x+.13, -.735, -.50, .0005, .016, "PaintDark", .003), bx(x-.05, x+.05, -.68, -.56, .015, .110, "PaintDark", .004), bx(x-.045, x+.045, yo-.03, yi+.03, .108, .158, "PaintDark", .005)]+[bolt((x+a, y, .016), 'Z', .010) for a in (-.095, .095) for y in (-.70, -.535)]+[box(.05, .035, .012, (x+a, y, zb+.030), "SteelGalv", .002) for a in (-.025,) for y in (yi-.022, yo+.022)]+[bolt((x-.025, y, zb+.036), 'Z', .007) for y in (yi-.022, yo+.022)]
    for x in (-5.0, 0, 5.0):
        ps += [box(.20, .016, .30, (x, -.108, -.06), "PaintDark", .004)]+[bolt((x+a, -.116, -.06+b), '-Y', .012) for a in (-.07, .07) for b in (-.11, .11)]
        if x: ps += [strut((x, -.112, zb+sag(x)-.028), (x, yo-.03, zb+sag(x)-.028), .05, .05, "PaintDark", 'C', .006), strut((x, -.112, -.15), (x, -.64, zb+sag(x)-.055), .040, .040, "PaintDark", 'L', .005)]+[weld((x-.03, -.118, zb-.055), (x+.03, -.118, zb-.055), .005, "PaintDark")]
        else: ps += [strut((x, -.112, .075), (x+.02, -.29, .025), .05, .05, "PaintDark", 'C', .006), strut((x+.01, -.29, .024), (x+.05, -.40, -.13), .05, .046, "PaintDark", 'C', .006)]
    # cables: two layers, hand laid; bundle ties; three leave at the switch wall, five turn down the first buttress riser
    seed(77); spec = [(.024, "Rubber"), (.017, "PlasticGrey"), (.028, "Rubber"), (.013, "Rubber"), (.021, "Rubber"), (.016, "PlasticGrey"), (.026, "Rubber"), (.019, "Rubber"), (.012, "PaintBlue"), (.022, "Rubber"), (.015, "Rubber"), (.018, "PlasticGrey")]
    y = yo+.030; L_ = []
    for i, (r, m) in enumerate(spec[:8]): y += r; L_.append((y, zb+.020+r, r, m)); y += r+.003
    for i, (r, m) in enumerate(spec[8:]): L_.append((yo+.075+.070*i, zb+.020+.052+r, r, m))
    for i, (y, z, r, m) in enumerate(L_):
        ph = R(0, 6); am = .006 if i < 8 else .016
        P = [Vector((x, min(yi-.026-r, max(yo+.026+r, y+am*math.sin(1.7*x+ph)+R(-.003, .003))), z+sag(x)+(R(0, .006) if i > 7 else 0))) for x in np.arange(-6.9, 7.9, .35)]
        if i in (1, 3, 4, 6, 8):      # down the riser of the first buttress, clear of its clamps
            k = (1, 3, 4, 6, 8).index(i); xd = -7.02+.004*k; P = [Vector((xd+.10+.028*k*0, -.13-.036*k, -2.55)), Vector((xd+.10, -.13-.036*k, -1.7+R(-.05, .05))), Vector((xd+.10, -.13-.036*k, -.75)), Vector((xd+.09, -.15-.036*k, -.12)), Vector((xd+.11, -.30-.03*k, .15)), Vector((xd+.20, y+.05, z+.035))]+P[2:]
        else: P = [Vector((-7.85+.05*i*0, y, z)), Vector((-7.4, y, z))]+P[1:]
        if i in (2, 5, 9): xg = 3.42+.26*(2, 5, 9).index(i); P = [q for q in P if q.x < xg-.42]+[Vector((xg-.26, yi-.075, .285)), Vector((xg-.13, yi+.01, .318)), Vector((xg-.02, -.31, .300)), Vector((xg, -.185, .245)), Vector((xg, -.172, .185))]; ps += [gland((xg, -.170, .172), max(.013, r*.95), 'Z')]
        ps.append(sweep(curve(P, 5), r, m, 12))
    ps += jbox(.86, .13, .13, (3.68, -.101, .105), "PaintGrey", 0)      # gland gutter below the switch wall of the third bay
    for x in (-6.6, -5.6, -4.2, -3.3, -1.7, -.6, .55, 1.6, 3.4, 5.4, 6.6): ps += [box(.012, yi-yo-.05, .004, (x, (yi+yo)/2, zb+sag(x)+.118), "PlasticBlack", .001, 1)]+[box(.012, .004, .100, (x, y_, zb+sag(x)+.068), "PlasticBlack", .001, 1) for y_ in (yi-.026, yo+.026)]
    for z in (-.95, -1.6, -2.25): ps += [box(.012, .22, .030, (x, -.202, z), "PlasticBlack", .003) for x in (-6.955, -6.885)]+[box(.20, .030, .010, (-7.06, -.202, z-.021), "SteelGalv", .002)]+[bolt((-6.950, y, z), 'X', .005) for y in (-.105, -.300)]
    ps += jbox(.20, .24, .30, (-6.92, -.045, -2.70), "PaintGrey", 0)+[gland((-6.92, -.13-.036*k, -2.58), .013, 'Z') for k in range(5)]+[box(.16, .12, .020, (-7.07, -.20, -2.70+d), "PaintDark", .003) for d in (-.07, .07)]
    # one cable was pulled out of the sagging bay and hangs with a cut end
    q = [(-1.55, -.70, zb+sag(-1.55)+.10), (-1.2, -.80, zb+sag(-1.2)+.13), (-.95, -.93, zb+sag(-.95)+.06), (-.88, -.955, -.10), (-.84, -.95, -.55), (-.90, -.93, -.98), (-.82, -.95, -1.28)]; ps += [sweep(curve(q, 6), .015, "Rubber", 12)]+orient([cyl(.0045, .05, (.006*math.cos(t), .006*math.sin(t), 0), 'Z', "Copper", 0, 8) for t in (0, 2.1, 4.2)], q[-1], (.12, -.03, -.6))
    return export("SM_Hall_CableTray15", ps, col=[((s*5, -.68, .20), (5.7, .40, .14)) for s in (-1, 1)]+[((0, -.68, .13), (4.4, .40, .14))], ao_dist=.2)

def signplate(fn, cell, w=.60):
    """Printed cell on its own bent steel plate with four stand-off bolts, to be placed by hand where it belongs. Origin centre at the wall plane, front -Y."""
    h = w/4; W_, H_ = w+.05, h+.05; ps = [coffer(W_, H_, [(0, 0), (0, .003)], (0, -.018, 0), "SteelGalv", ch=.012, bv=.0008, seg=1, refine=False)]+sign(cell, w, (0, -.0215, 0), backing=False)
    for sx in (-1, 1):
        for sz in (-1, 1): p = (sx*(W_/2-.016), sz*(H_/2-.016)); ps += [cyl(.008, .024, (p[0], .006, p[1]), '-Y', "SteelDark", 0, 12), cyl(.010, .0016, (p[0], -.021, p[1]), '-Y', "SteelRaw", 0, 16), bolt((p[0], -.0226, p[1]), '-Y', .0055)]
    return export("SM_Hall_"+fn, ps, ao_dist=.1)
@asset
def SignClear(): return signplate("SignClear", "KEEP_CLEAR", .90)
@asset
def SignPressure(): return signplate("SignPressure", "PRESSURE", .60)
@asset
def SignCorrosive(): return signplate("SignCorrosive", "CORROSIVE", .60)

# ================================================================== roof, light shaft, fan
RH = 12.5; OP = 4.2
@asset
def Roof():
    """Two-way truss grid 25 x 25, origin centre, z = 0 underside. Trusses at 7.5 land on the buttresses, those at 4.5 frame the shaft
    and land on the perimeter girder."""
    ps = []; L = 2*RH-.36; T = (-7.5, -4.5, 4.5, 7.5); zb, zt_ = .115, 1.27; nodes = 20; d = 25/nodes
    def truss(c, ax, k):
        q = []; h = .19-.024*k; w = .24-.03*k; v = lambda a, z, o=0: (a, c+o, z) if ax == 'X' else (c+o, a, z)
        for o in (-1, 1): q += [strut(v(-L/2, zb, o*(w/2-.03)), v(L/2, zb, o*(w/2-.03)), .060, h, "PaintDark", slice=1.0, bv=.006)]        # twin bottom chords with a slot for gussets
        q += [strut(v(-L/2, zt_), v(L/2, zt_), w, .16-.02*k, "PaintDark", slice=1.0, bv=.006)]
        for i in range(nodes+1):
            a = -12.5+d*i
            if abs(a) > 12.2: continue
            up = i % 2 == 0
            q += [strut(v(a, zb+.05), v(a, zt_), .07, .07, "PaintDark", slice=1.5)]
            q += [poly([(-.24, 0), (.24, 0), (.24, .08), (.10, .30), (-.10, .30), (-.24, .08)], .016, 'Y' if ax == 'X' else 'X', v(a, .16, -.008), "PaintDark", .003, slice=1)] if up else []
            q += [poly([(-.22, 0), (.22, 0), (.22, -.06), (.09, -.24), (-.09, -.24), (-.22, -.06)], .016, 'Y' if ax == 'X' else 'X', v(a, zt_-.06, -.008), "PaintDark", .003, slice=1)] if not up else []
            if up:
                q += [strut(v(a, zb+.06), v(a+s_*d, zt_-.04), .10, .10, "PaintDark", slice=1.5) for s_ in (-1, 1) if abs(a+s_*d) < 12.55]
                q += [stud(v(a+dx, .22+dz, s_*.008), {('X', 1): 'Y', ('X', -1): '-Y', ('Y', 1): 'X', ('Y', -1): '-X'}[ax, s_], .016) for s_ in (-1, 1) for dx, dz in ((-.17, 0), (.17, 0), (-.06, .16), (.06, .16))]
        return q
    for c in T: ps += truss(c, 'X', 0)+truss(c, 'Y', 1)
    # bolted node plates where the grids cross
    for x in T:
        for y in T:
            ps += [poly(rect(.78, .78, ch=.16), .020, 'Z', (x, y, 0), "PaintAccent", .005)]+[stud((x+sx*.27, y+sy*.27, 0), '-Z', .024) for sx in (-1, 0, 1) for sy in (-1, 0, 1) if sx or sy]
            ps += [stud((x+sx*.30, y+sy*.16, 0), '-Z', .024) for sx in (-1, 1) for sy in (-1, 1)]
    # perimeter girder
    for s_ in (-1, 1):
        for ax in 'XY':
            LL = 25.0 if ax == 'X' else 24.4; q = lambda a, z, o: (a, s_*o, z) if ax == 'X' else (s_*o, a, z)
            ps += [strut(q(-LL/2, z, 12.34), q(LL/2, z, 12.34), .30 if ax == 'X' else .29, .03, "PaintDark", slice=1.5, bv=.005) for z in (.035, 1.38)]+[strut(q(-LL/2, .70, 12.38), q(LL/2, .70, 12.38), .02, 1.33, "PaintDark", slice=1.2, bv=.002)]
            ps += [strut(q(a, .05, 12.30), q(a, 1.365, 12.30), .14, .014, "PaintDark", up=(1, 0, 0) if ax == 'X' else (0, 1, 0), slice=2, bv=.002) for a in np.arange(-11.25, 11.5, 1.25)]
    # purlins and deck, four fields round the opening
    k0 = OP+.13
    for y in np.arange(-11.875, 12, 1.25):
        for a, b in (((-12.2, 12.2),) if abs(y) > k0 else ((-12.2, -k0), (k0, 12.2))): ps += [strut((a, y, 1.405), (b, y, 1.405), .07, .11, "PaintDark", 'C', .008, slice=2.0)]
    dk = lambda w, l, x, y: [corrugated(w, l, .42, .075, .004, (x, y, 1.462), "PaintDark", 'Y', seglen=4)]
    ps += dk(25, 12.5-k0, 0, (12.5+k0)/2)+dk(25, 12.5-k0, 0, -(12.5+k0)/2)+dk(12.5-k0, 2*k0, (12.5+k0)/2, 0)+dk(12.5-k0, 2*k0, -(12.5+k0)/2, 0)
    ps += [poly(rect(25, 25), .05, 'Z', (0, 0, 1.55), "PaintDark", 0, holes=[rect(2*k0, 2*k0)], slice=3)]
    # kerb ring: web, bottom ring with ochre nosing, stiffeners against the trusses
    ps += [poly(rect(2*OP+.24, 2*OP+.24), 1.56, 'Z', (0, 0, .03), "PaintDark", .003, holes=[rect(2*OP+.06, 2*OP+.06)], slice=.8)]
    ps += [poly(rect(2*OP+.40, 2*OP+.40, ch=.10), .05, 'Z', (0, 0, -.0), "PaintAccent", .008, 3, holes=[rect(2*OP, 2*OP)], slice=.5), poly(rect(2*OP+.10, 2*OP+.10), .04, 'Z', (0, 0, 1.56), "PaintDark", .003, holes=[rect(2*OP, 2*OP)], slice=1)]
    for i in range(7):
        a = -OP+.35+i*(2*OP-.7)/6
        for q in ((a, -OP-.02, 0), (a, OP+.02, 0)): ps += [box(.02, .10, 1.45, (q[0], q[1], .80), "PaintDark", .003, slice=2)]
        for q in ((-OP-.02, a, 0), (OP+.02, a, 0)): ps += [box(.10, .02, 1.45, (q[0], q[1], .80), "PaintDark", .003, slice=2)]
    # bottom-chord sway rods with turnbuckles
    for sx in (-1, 1):
        for sy in (-1, 1):
            for (a, b) in (((4.7, 7.7), (7.3, 12.0)), ((7.3, 7.7), (4.7, 12.0)), ((7.7, 4.7), (12.0, 7.3)), ((7.7, 7.3), (12.0, 4.7))):
                zr = .215 if (b[0]-a[0])*(b[1]-a[1]) > 0 else .243; A, B_ = Vector((sx*a[0], sy*a[1], zr)), Vector((sx*b[0], sy*b[1], zr)); ps += [sweep([A, B_], .012, "SteelGalv", 6)]+orient([cyl(.026, .22, (0, 0, -.11), 'Z', "SteelDark", .004, 10)], A.lerp(B_, .42), B_-A)
    # services: fire main with drops, lighting tray along the inner trusses
    for y, s_ in ((-9.6, 1), (9.6, -1)):
        ps += pipe([(-12.2, y, .62), (12.2, y, .62)], .055, "PaintRed", flanges=((0, .3), (0, .7)), n=16)
        for x in np.arange(-10.6, 11, 2.65): ps += pipe([(x, y, .58), (x, y, .20)], .016, "PaintRed", weld=False)+[cyl(.03, .012, (x, y, .17), 'Z', "Brass", .003, 14), cyl(.012, .03, (x, y, .18), 'Z', "Brass", .001, 8), sweep([(x, y, .66), (x, y, 1.36)], .007, "SteelGalv", 6)]+[tube(.063, .054, .03, (x-.015, y, .62), 'X', "SteelGalv", .002, 16)]
    for x in (-8.35, 8.35):
        ps += [strut((x+s_*.17, -12.2, .52), (x+s_*.17, 12.2, .52), .008, .08, "SteelGalv", slice=2, bv=.001) for s_ in (-1, 1)]+[box(.34, .03, .012, (x, y, .485), "SteelGalv", .002, 1, slice=9) for y in np.arange(-12, 12.1, .5)]
        for k in range(6): r = R(.012, .024); ps.append(sweep(curve([(x-.13+.05*k+R(-.01, .01), y, .492+r+R(0, .008)) for y in np.linspace(-12.2, 12.2, 18)], 2), r, "Rubber", 8))
        ps += [sweep([(x+s_*.19, y, .46), (x+s_*.19, y, 1.36)], .007, "SteelGalv", 6) for y in np.arange(-11.2, 11.5, 2.5) for s_ in (-1, 1)]+[box(.44, .04, .03, (x, y, .455), "SteelGalv", .003, 1) for y in np.arange(-11.2, 11.5, 2.5)]
    return export("SM_Hall_Roof", ps, col=[((0, 8.4, .8), (25, 8.2, 1.6)), ((0, -8.4, .8), (25, 8.2, 1.6)), ((8.4, 0, .8), (8.2, 8.6, 1.6)), ((-8.4, 0, .8), (8.2, 8.6, 1.6))], ao_dist=.7)

def floodhead():
    """Sealed floodlight, optical axis -Z, origin at the yoke pivot."""
    ps = [_loops([[(x*a, y*a, z) for x, y in rect(.62, .46, ch=.05)] for a, z in ((.62, .10), (.80, .02), (1.0, -.10), (1.0, -.20))], "PaintDark", .006, 3, .055)]
    ps += [poly(rect(.68, .52, ch=.06), .035, 'Z', (0, 0, -.235), "SteelDark", .005, holes=[rect(.55, .39, ch=.03)]), box(.56, .40, .010, (0, 0, -.218), "EmisWhite", .003)]
    ps += [box(.36, .008, .10, (0, y, .13), "SteelDark", .002, 1) for y in np.linspace(-.13, .13, 9)]
    ps += [_loops([[(x*a, y*a, z) for x, y in rect(.68, .52)] for a, z in ((1, -.235), (1.14, -.36), (1.125, -.36), (.985, -.235))], "PaintDark", .001, 1, 1, closed=True)]
    ps += [box(.014, .05, .30, (s_*.36, 0, .10), "PaintAccent", .004) for s_ in (-1, 1)]+[box(.734, .05, .014, (0, 0, .25), "PaintAccent", .004)]+[bolt((s_*.367, 0, 0), 'X' if s_ > 0 else '-X', .018) for s_ in (-1, 1)]+[cyl(.03, .10, (0, 0, .25), 'Z', "SteelDark", .004, 18)]
    ps += [stud((sx*.30, sy*.22, -.235), '-Z', .010) for sx in (-1, 1) for sy in (-1, 0, 1)]
    return ps

@asset
def Shaft():
    """Vent and light shaft over the roof opening, clear 8.4 x 8.4, 5 m tall, origin centre at its foot (roof z + 1.6)."""
    ps = []; H = 5.0; w = 2*OP
    for a in range(4):
        q = [corrugated(w+.02, H-.30, .56, .11, .004, (0, OP+.115, H/2), "PaintGrey", 'Z', seglen=1.2), bx(-OP-.22, OP+.22, OP+.12, OP+.16, .02, H, "PaintDark", 0, slice=1.2)]
        q += [bx(-OP-.12, OP+.12, OP-.0, OP+.12, 0, .16, "PaintDark", .006, slice=.8), bx(-OP-.12, OP+.12, OP-.0, OP+.12, H-.16, H, "PaintDark", .006, slice=.8)]
        for z in (1.62, 3.10): q += [prof_x([(OP+.12, z-.11), (OP-.02, z-.11), (OP-.10, z-.05), (OP-.10, z+.05), (OP-.02, z+.11), (OP+.12, z+.11)], -OP-.05, OP+.05, "PaintDark", .007, 2, .8)]+[stud((x, OP-.10, z), '-Y', .020) for x in np.arange(-3.9, 4, .6)]
        # built-up posts
        for x in (-2.1, 0, 2.1): q += [box(.20, .13, H-.33, (x, OP+.045, H/2), "PaintDark", .007, slice=.8)]
        rot(q, z=90*a); ps += q
    for sx in (-1, 1):
        for sy in (-1, 1): ps += [box(.24, .24, H-.02, (sx*(OP+.03), sy*(OP+.03), H/2), "PaintDark", .012, slice=1)]
    # head: beams, exhaust grille and lamp ring
    ps += [bx(-OP-.2, OP+.2, -OP-.2, OP+.2, H-.03, H, "PaintDark", 0, slice=1.5)]
    for a in (-2.8, -1.4, 0, 1.4, 2.8): ps += [strut((a, -OP, H-.19), (a, OP, H-.19), .16, .30, "PaintDark", 'I', .014, slice=1.5)]
    for a in (-2.1, 2.1): ps += [strut((-OP, a, H-.15), (OP, a, H-.15), .12, .20, "PaintDark", 'I', .012, slice=1.5)]
    for i in range(4):      # louvred extract plenums between the beams
        x = -2.1+1.4*i; ps += [bx(x-.55, x+.55, -1.9, 1.9, H-.10, H-.04, "PlasticBlack", 0, slice=2)]+[box(1.08, .16, .008, (x, y, H-.16), "SteelGalv", .001, 1, rot=(38, 0, 0), slice=9) for y in np.arange(-1.8, 1.85, .20)]
    rr = 3.05; zr = H-1.02; ps += [sweep([(rr*math.cos(t), rr*math.sin(t), zr) for t in np.linspace(0, 2*math.pi, 65)], .057, "PaintAccent", 14, caps=False)]
    for i in range(8):
        t = 2*math.pi*(i+.5)/8; c = Vector((rr*math.cos(t), rr*math.sin(t), zr)); ps += [strut(c+Vector((0, 0, .03)), (c.x, c.y, H-.05), .06, .06, "PaintDark", slice=2)]
        q = floodhead(); rot(q, y=13); move(q, 0, 0, -.33); rot(q, z=math.degrees(t)); ps += move(q, c.x, c.y, c.z)
        ps += [tube(.075, .055, .10, (0, 0, -.05), 'X', "SteelDark", .004, 20).rot(z=math.degrees(t)+90).move(*c), box(.16, .14, .10, (c.x*.93, c.y*.93, zr+.12), "PaintGrey", .008)]
        ps += [sweep(curve([(c.x*.93, c.y*.93, zr+.08), (c.x*.88, c.y*.88, zr-.02), (c.x*.94, c.y*.94, zr-.20)], 6), .011, "Rubber", 8)]
    ps += [sweep([((rr-.0)*math.cos(t), (rr-.0)*math.sin(t), zr+.075) for t in np.linspace(0, 2*math.pi, 49)], .014, "Rubber", 6, caps=False)]
    # service ladder and a riser pair on one side: the asymmetry
    lx = 3.15
    for s_ in (-1, 1): ps += [sweep([(lx+s_*.22, OP-.20, .02), (lx+s_*.22, OP-.20, H-.05)], .021, "PaintAccent", 10)]+[box(.03, .22, .05, (lx+s_*.22, OP-.10, z), "PaintDark", .004) for z in (.5, 1.9, 3.4, 4.6)]
    ps += [cyl(.012, .44, (lx-.22, OP-.20, z), 'X', "PaintAccent", .001, 8) for z in np.arange(.25, H-.1, .30)]
    for k, r in enumerate((.045, .03, .03)): ps += pipe([(-3.3+.13*k, OP-.07, 0), (-3.3+.13*k, OP-.07, H-.04)], r, "SteelGalv", n=14, weld=False)
    ps += [box(.42, .05, .04, (-3.17, OP-.03, z), "SteelDark", .004) for z in (.8, 2.4, 4.0)]
    return export("SM_Hall_Shaft", ps, col=[((0, OP+.10, 2.5), (8.9, .2, 5)), ((0, -OP-.10, 2.5), (8.9, .2, 5)), ((OP+.10, 0, 2.5), (.2, 8.9, 5)), ((-OP-.10, 0, 2.5), (.2, 8.9, 5)), ((0, 0, 4.95), (8.9, 8.9, .1))], ao_dist=.7)

@asset
def FanHousing():
    """Fan casing for the 8.4 m opening. Origin on the hub axis at blade mid-plane; blades turn between z -0.42 and +0.42."""
    r0, r1 = 3.83, 3.90; ps = [ringpart([(r0, -.62), (4.02, -.62), (4.02, -.58), (r1, -.56), (r1, .56), (4.02, .58), (4.02, .62), (r0, .62), (r0+.012, .5), (r0+.012, -.5)], 96, "PaintGrey", .006)]
    ps += [ringpart([(r0-.05, -.66), (r0+.06, -.66), (r0+.06, -.58), (r0-.0, -.58)], 96, "PaintAccent", .008)]      # bell mouth lip
    ps += [ringpart([(r1-.005, z-.045), (r1+.09, z-.045), (r1+.09, z+.045), (r1-.005, z+.045)], 96, "PaintDark", .005) for z in (-.22, .22)]
    # mounting frame closes the square
    S_ = 2*OP-.02; ps += [poly(rect(S_, S_), .025, 'Z', (0, 0, z), "PaintDark", .004, holes=[circle(3.96, n=96)], slice=.26) for z in (-.585, .56)]
    for a in range(4):
        q = [bx(-S_/2, S_/2, S_/2-.02, S_/2-.002, -.56, .56, "PaintDark", .003, slice=1.0), bx(-S_/2, S_/2, S_/2-.12, S_/2-.02, -.62, -.585, "PaintDark", .005, slice=1)]
        q += [stud((x, S_/2-.07, -.62), '-Z', .020) for x in np.arange(-3.9, 4, .6)]
        # corner cassette: ribs and access cover
        q += [poly(rect(.62, .62, (3.42, 3.42), ch4=(.30, .02, .02, .02)), .018, 'Z', (0, 0, -.603), "PaintGrey", .004)]+[stud((3.42+x, 3.42+y, -.603), '-Z', .014) for x, y in ((.25, .25), (.25, -.25), (-.25, .25), (0, .25), (.25, 0))]
        rot(q, z=90*a); ps += q
    # segment joints on the casing
    for i in range(8):
        t = 45*i+22.5; ps += rot([box(.03, .14, 1.10, (0, r1+.045, 0), "PaintDark", .004, slice=.6)], z=t)+rot([box(.16, .006, 1.02, (0, r0+.008, 0), "PaintDark", .002, slice=.6)]+[stud((x, r0+.005, z), '-Y', .013) for x in (-.05, .05) for z in np.linspace(-.44, .44, 7)], z=t)
    # bearing spider above the blades, three-legged asymmetry is avoided: loads are balanced on four tapered box arms
    for a in range(4):
        q = [poly([(.38, .64), (.38, 1.02), (1.1, .98), (r1+.02, .80), (r1+.02, .60), (1.1, .60)], .16, 'Y', (0, -.08, 0), "PaintDark", .010, 3, slice=.35)]
        q += [poly([(.95, .69), (.95, .90), (2.0, .865), (3.2, .80), (3.2, .69)], .012, 'Y', (0, s_*.083-.006, 0), "PaintGrey", .004, slice=.4) for s_ in (-1, 1)]
        q += [box(.04, .34, .36, (r1+.0, 0, .70), "PaintAccent", .008, 3)]+[bolt((r1-.02, y, .70+z), '-X', .022) for y in (-.125, .125) for z in (-.12, 0, .12)]
        rot(q, z=45+90*a); ps += q
    # gear case, motor and guard ring
    ps += [lathe([(0, .54), (.34, .54), (.40, .60), (.46, .62), (.46, .70), (.42, .72), (.42, .98), (.50, 1.0), (.50, 1.06), (.36, 1.10), (.30, 1.14), (0, 1.14)], mat="PaintGreen", bv=.010, n=48, seg=3)]
    ps += [lathe([(0, 1.14), (.27, 1.14), (.27, 1.20), (.235, 1.22), (.235, 1.74), (.25, 1.76), (.25, 1.84), (.20, 1.90), (0, 1.90)], mat="PaintBlue", bv=.006, n=40, seg=2)]
    ps += ring(box(.035, .010, .48, (.252, 0, 1.48), "PaintBlue", .002, 1, slice=9), 28)+[box(.22, .20, .16, (.0, .30, 1.48), "PaintBlue", .012, 3)]
    ps += ring([bolt((.47, 0, 1.06), 'Z', .018), bolt((.43, 0, .62), '-Z', .018)], 12)+[box(.09, .09, .06, (.31, .31, 1.04), "Brass", .006)]
    # drip pan and lube line from gear case to the rim, power conduit on the opposite arm
    ps += rot(pipe([(.40, .115, .86), (1.05, .115, 1.00), (3.95, .115, .84)], .016, "Copper", 2, weld=False)+pipe([(.30, -.115, 1.36), (.75, -.115, 1.06), (3.95, -.115, .86)], .024, "SteelGalv", 2, weld=False), z=45)
    # lower guard: concentric rods on the spider side facing the hall are left open so the blades read from the floor
    return export("SM_Hall_FanHousing", ps, col=[((s_*4.0*(1-k), s_*4.0*k, 0), (.4 if not k else 8.4, 8.4 if not k else .4, 1.2)) for s_ in (-1, 1) for k in (0, 1)]+[((0, 0, .9), (1.0, 1.0, .7))], ao_dist=.5)

@asset
def FanBlades():
    """Six broad cambered blades, tip radius 3.7, spin axis Z, origin at the hub."""
    ps = [lathe([(0, -.40), (.20, -.40), (.40, -.33), (.52, -.20), (.56, -.10), (.56, .22), (.50, .28), (.40, .30), (.40, .50), (0, .50)], mat="PaintDark", bv=.012, n=60, seg=3)]
    ps += [lathe([(0, -.46), (.10, -.46), (.13, -.40), (.13, -.36), (0, -.36)], mat="SteelRaw", bv=.006, n=28)]+ring(bolt((.27, 0, -.375), '-Z', .024), 10)
    C_ = [tuple(v) for v in curve([(.62, .36, 0), (.80, .54, 0), (1.10, .92, 0), (1.55, 1.28, 0), (2.2, 1.48, 0), (2.9, 1.50, 0), (3.4, 1.40, 0), (3.62, 1.20, 0), (3.70, .92, 0)], 5)]; cr, cc = [c[0] for c in C_], [c[1] for c in C_]
    def sec(r, qs, off=0.0):
        u = min(1.0, max(0.0, (r-.62)/3.08)); ch = float(np.interp(r, cr, cc)); tw = math.radians(15+23*(1-u)**1.35); th = .024+.105*(1-u)**4; cam = .055*ch; sw = -.30*u*u; o = []
        for q, s_ in qs:
            hh = th*(1.06*math.sqrt(max(q, 0))*(1-q)**.6+.10*(0 < q < 1))+(off if q > 0 else 0); x = (q-.42)*ch-(off if q == 0 else 0); z = 4*cam*q*(1-q)+s_*hh*.5
            o.append((r, x*math.cos(tw)-z*math.sin(tw)+sw, x*math.sin(tw)+z*math.cos(tw)))
        return o
    full = [(q, 1) for q in (0, .015, .05, .15, .35, .6, .85, .97, 1)]+[(q, -1) for q in (.985, .85, .6, .35, .15, .05, .015)]
    edge = [(q, 1) for q in (0, .012, .035, .075)]+[(q, -1) for q in (.075, .035, .012)]
    def blade():
        p = _loops([sec(r, full) for r in cr], "PaintGrey", 0, 1, .25, smooth=60); p.raw = True
        w = _loops([sec(r, edge, .010) for r in cr if r > 1.3], "SteelRaw", 0, 1, .25, smooth=60); w.raw = True
        q = [p, w, lathe([(0, .44), (.135, .44), (.135, .60), (.17, .62), (.17, .67), (.11, .72), (0, .72)], axis='X', mat="SteelDark", bv=.008, n=28, seg=3)]
        q += [bolt((.67, .145*math.cos(t), .145*math.sin(t)), 'X', .014) for t in np.linspace(0, 2*math.pi, 9)[:-1]]
        for r in (1.5, 1.9, 2.3, 2.7, 3.1):
            for s_ in (1, -1): c = sec(r, [(.055, s_)], .012)[0]; q.append(cyl(.012, .006, c if s_ > 0 else (c[0], c[1], c[2]-.006), 'Z', "SteelDark", 0, 8))
        return q
    B_ = blade(); ps += ring(B_, 6)
    return export("SM_Hall_FanBlades", ps, ao_dist=.35)

# ================================================================== floors and sump
def slab(o, z=0.0, t=.40, at=(0, 0), slice=.35, holes=(), mat="Concrete"): return [poly(o, t, 'Z', (at[0], at[1], z-t), mat, .010, 2, holes=holes, slice=slice)]
def coverplate(w, l, at, mat="FloorPlate", bars=True):
    """Lift-out chequer cover, long side along X, top at z = 0: raised lozenge tread, finger slots, countersunk screws."""
    hs = [slot(.13, .032, (s_*(l/2-.16), 0), 4) for s_ in (-1, 1)]
    ps = [poly(rect(l, w), .010, 'Z', (0, 0, -.0115), mat, .002, 1, holes=hs, slice=.25)]
    nx, ny = int((l-.10)/.072), int((w-.08)/.072)
    if bars:
        for i in range(nx):
            for j in range(ny):
                x, y = -(nx-1)*.036+.072*i, -(ny-1)*.036+.072*j
                if abs(abs(x)-(l/2-.16)) < .10 and abs(y) < .045: continue
                b = box(.034, .009, .0036, (x, y, -.0015), mat, 0, 1, rot=(0, 0, 45 if (i+j) % 2 else -45)); b.raw = True; ps.append(b)
    ps += [cyl(.010, .004, (sx*(l/2-.030), sy*(w/2-.030), -.0045), 'Z', "SteelDark", .001, 12) for sx in (-1, 1) for sy in (-1, 1)]
    return move(ps, *at)

@asset
def Floor():
    """5 x 5 slab, walking surface z = 0: four pours, cable trench along X at y = +1.25 with lift-out covers, gully, cast-in rail."""
    ps = []; g = .008; ty, tw = 1.25, .56; y0, y1 = ty-tw/2, ty+tw/2
    # pours: south pair (gully in the left one), north pair
    dx, dy = -1.30, -1.35
    u0, u1 = y0-.052, y1+.052      # pours stop at the edge angles
    ps += slab(rect(2.5-g, u0+2.5-g, (-1.25, (u0-2.5)/2)), holes=[rect(.44, .44, (dx, dy))])+slab(rect(2.5-g, u0+2.5-g, (1.25, (u0-2.5)/2)))
    ps += slab(rect(2.5-g, 2.5-u1-g, (-1.25, (2.5+u1)/2)))+slab(rect(2.5-g, 2.5-u1-g, (1.25, (2.5+u1)/2)))
    ps += [bx(-2.5, 2.5, *sorted((y+s_*.010, y+s_*.10)), -.40, -.02, "Concrete", 0, slice=.8) for s_, y in ((-1, y0), (1, y1))]
    ps += [bx(-2.5, 2.5, -2.5, 2.5, -.46, -.41, "Concrete", 0, slice=2), bx(-.014, .014, -2.49, y0-.01, -.05, -.006, "Rubber", .002), bx(-.014, .014, y1+.01, 2.49, -.05, -.006, "Rubber", .002)]
    # trench: edge angles, floor, cables on trestles, covers 1.0 m
    for s_, y in ((-1, y0), (1, y1)):
        ps += [poly([(y+s_*.052, 0), (y-s_*.0, 0), (y-s_*.0, -.09), (y+s_*.008, -.09), (y+s_*.008, -.008), (y+s_*.052, -.008)][::s_], 5.0, 'X', (-2.5, 0, 0), "SteelDark", .002, 1, slice=.6), bx(-2.5, 2.5, *sorted((y-s_*.028, y)), -.040, -.013, "SteelDark", .002)]
        ps += [stud((x, y+s_*.030, 0), 'Z', .009) for x in ()]
    ps += [bx(-2.5, 2.5, y0-.02, y1+.02, -.40, -.36, "Concrete", 0, slice=1.2)]
    for k in range(5): ps += coverplate(tw-.012, 1.0-.007, (-2.0+k, ty, -.0005))
    for k, r in enumerate((.022, .016, .026, .013)): ps.append(sweep(curve([(x, ty-.17+.10*k+R(-.015, .015), -.35+r) for x in np.linspace(-2.5, 2.5, 7)], 3), r, "Rubber", 8))
    # gully: cast frame, slotted grate sitting flush, dark pot
    ps += [poly(rect(.45, .45, (dx, dy), ch=.02), .030, 'Z', (0, 0, -.031), "SteelDark", .003, holes=[rect(.36, .36, (dx, dy))]), bx(dx-.22, dx+.22, dy-.22, dy+.22, -.41, -.38, "PlasticBlack", 0)]
    ps += [poly(rect(.352, .352, (dx, dy)), .018, 'Z', (0, 0, -.0195), "SteelDark", .0025, 1, holes=[slot(.13, .020, (dx+sx*.082, dy-.14+.04*j), 3) for sx in (-1, 1) for j in range(8)], slice=.4)]
    ps += [tube(.075, .065, .18, (dx, dy, -.38), 'Z', "SteelGalv", .002, 20)]
    # cast-in crane-truck tie rail and lifting socket plate
    ps += [poly([(-.055, 0), (-.018, 0), (-.018, -.012), (.018, -.012), (.018, 0), (.055, 0), (.055, -.03), (-.055, -.03)], 1.60, 'X', (.55, 0, 0), "SteelDark", .002).move(0, -1.35, -.0008)]
    for x, y in ((1.85, 2.05), (-1.85, 2.05)): ps += [poly(circle(.062, (x, y), 24), .006, 'Z', (0, 0, -.0068), "SteelDark", .001, holes=[circle(.030, (x, y), 16)]), cyl(.030, .004, (x, y, -.030), 'Z', "PlasticBlack", 0, 16)]
    # these sit in shallow recesses of the pours
    return export("SM_Hall_Floor", ps, col=[((0, 0, -.23), (5, 5, .46))], ao_dist=.2)

@asset
def FloorGrate():
    """5 x 5 slab with a 1.2 m wide open channel along X at y = 0: brine drain with lines on trestles under load-bearing grating."""
    ps = []; w = 1.20; D = .70; g = .008
    for s_ in (-1, 1):
        y = s_*w/2; h = 2.5-w/2-.060; c = s_*(2.5-h/2)
        for x in (-1.25, 1.25): ps += slab(rect(2.5-g, h-g, (x, c)))
        ps += [bx(-.014, .014, *sorted((y+s_*.06, s_*2.49)), -.05, -.006, "Rubber", .002)]
        ps += [poly([(y+s_*.060, 0), (y, 0), (y, -.115), (y+s_*.009, -.115), (y+s_*.009, -.009), (y+s_*.060, -.009)][::s_], 5.0, 'X', (-2.5, 0, 0), "SteelDark", .002, 1, slice=.6), bx(-2.5, 2.5, *sorted((y-s_*.045, y)), -.052, -.040, "SteelDark", .002)]
        ps += [bx(-2.5, 2.5, *sorted((y+s_*.010, y+s_*.10)), -D-.08, -.40, "Concrete", .006, slice=.5), bx(-2.5, 2.5, *sorted((y+s_*.016, y+s_*.09)), -.41, -.03, "Concrete", 0, slice=.5)]
        ps += [bolt((x, y-s_*.001, -.085), '-Y' if s_ > 0 else 'Y', .010) for x in np.arange(-2.25, 2.5, .5)]
    ps += [poly([(-w/2-.05, -D), (-.16, -D-.06), (.16, -D-.06), (w/2+.05, -D), (w/2+.05, -D-.12), (-w/2-.05, -D-.12)], 5.0, 'X', (-2.5, 0, 0), "Concrete", .006, slice=.4)]
    for k in range(5):
        x = -2.0+k; ps += grating(1.0-.012, w-.012, (x, 0, 0), "SteelGalv", .034, (.005, .038), .10)
        ps += [q for sx in (-.33, .33) for sy in (-1, 1) for q in (box(.05, .03, .005, (x+sx, sy*(w/2-.07), .0005-.003), "SteelRaw", .001), cyl(.008, .004, (x+sx, sy*(w/2-.07), -.002), 'Z', "SteelDark", .001, 10))]
    # carrier beams under the panel joints, pipes and hoses on trestles
    for x in (-2.0+.5, -.5, .5, 1.5): ps += [strut((x, -w/2, -.105), (x, w/2, -.105), .10, .125, "PaintDark", 'I', .009, slice=.5)]
    for y, r, m in ((-.36, .057, "SteelGalv"), (-.18, .044, "PaintGrey")): ps += pipe([(-2.5, y, -.44), (2.5, y, -.44)], r, m, flanges=((0, .34),), n=20)
    ps += [tube(.0595, .056, .10, (.6, -.36, -.44), 'X', "PaintBlue", .001, 20)]
    for x in (-2.1, -.45, 1.55): ps += [strutrail(w, (x, 0, 0), 'X', .041).rot(z=90, about=(x, 0, 0)).rot(x=0).move(0, 0, -.545)]+[box(.05, .05, .20, (x, s_*(w/2-.03), -.60), "SteelGalv", .003) for s_ in (-1, 1)]
    for k, r in enumerate((.021, .015, .024)): ps.append(sweep(curve([(x, .16+.10*k+R(-.02, .02), -.51+r) for x in np.linspace(-2.5, 2.5, 8)], 3), r, "Rubber", 10))
    return export("SM_Hall_FloorGrate", ps, col=[((0, 0, -.06), (5, 5, .12)), ((0, 1.55, -.3), (5, 1.9, .5)), ((0, -1.55, -.3), (5, 1.9, .5))], ao_dist=.25)

RI, RO, KH = 4.6, 5.4, .45; GAP = 9.6      # half angle of the kerb gap at -Y (1.7 m at mid radius)
@asset
def SumpRim():
    """Circular pool kerb round the column pit: coped concrete ring with overflow slots, lined wall, floor at z = -1.0, steps down at -Y."""
    ps = []; a0, a1 = -90+GAP, 270-GAP; n = 14; da = (a1-a0)/n
    for i in range(n):
        A, B_ = a0+da*i, a0+da*(i+1); e = math.degrees(.004/5.0); mid = (A+B_)/2
        # kerb block with a through slot, built as base course, piers and lintel so the slot is real
        ps += [arc([(RI+.03, -.30), (RO-.02, -.30), (RO-.02, .075), (RI+.03, .075)], A+e, B_-e, 6, "Concrete", .006)]
        ps += [arc([(RI+.03, .19), (RO-.02, .19), (RO-.02, KH-.045), (RO-.07, KH-.035), (RI+.03, KH-.035)], A+e, B_-e, 6, "Concrete", .010)]
        for q0, q1 in ((A+e, mid-7.2), (mid-2.9, mid+2.9), (mid+7.2, B_-e)): b = arc([(RI+.032, .074), (RO-.0215, .074), (RO-.0215, .191), (RI+.032, .191)], q0, q1, 3, "Concrete", 0); b.raw = True; ps.append(b)
        for m_ in (mid-5.05, mid+5.05):      # slot liner and trash bars
            ps += [arc([(RI+.02, .068), (RO-.012, .068), (RO-.012, .080), (RI+.02, .080)], m_-2.15, m_+2.15, 2, "SteelDark", .001, 1), arc([(RI+.02, .185), (RO-.012, .185), (RO-.012, .197), (RI+.02, .197)], m_-2.15, m_+2.15, 2, "SteelDark", .001, 1)]
            ps += [rot([cyl(.006, .105, (RO-.06, 0, .08), 'Z', "SteelDark", 0, 8)], z=m_+d) for d in (-1.5, -.9, -.3, .3, .9, 1.5)]
        # steel coping, bolted down, open joints
        ps += [arc([(RI-.02, KH-.10), (RI, KH-.10), (RI, KH-.034), (RO-.012, KH-.034), (RO-.012, KH-.12), (RO, KH-.12), (RO, KH-.025), (RO-.025, KH), (RI+.005, KH), (RI-.02, KH-.025)], A+.10, B_-.10, 8, "PaintDark", .004)]
        ps += [rot([bolt((RI+x, 0, KH), 'Z', .013)], z=mid+d) for x in (.14, RO-RI-.14) for d in (-da*.40, 0, da*.40)]
        ps += [soft(arc([(RI+.25, KH), (RI+.33, KH), (RI+.33, KH+.0035), (RI+.25, KH+.0035)], A+1.2, B_-1.2, 8, "PaintAccent", .001, 1), .62)] if i % 2 == 0 else []
    # pier ends at the gap: ochre end plates
    for s_ in (-1, 1): ps += rot([box(.030, RO-RI+.03, KH+.03, (0, -(RI+RO)/2, KH/2+.01-.0), "PaintAccent", .008, 3)]+[bolt((s_*-.015, -(RI+RO)/2+y, z), '-X' if s_ > 0 else 'X', .013) for y in (-.28, 0, .28) for z in (.12, .34)], z=s_*(GAP-.15))
    # pit wall liner: welded stainless plates with stiffening rings, floor with fall lines
    ps += [arc([(RI, -1.02), (RI+.05, -1.02), (RI+.05, KH-.06), (RI, KH-.06)], a0+.15, a1-.15, 72, "Stainless", .002, 1), arc([(RI, -1.02), (RI+.05, -1.02), (RI+.05, -.012), (RI, -.012)], a1-.15, a0+360+.15, 6, "Stainless", .002, 1)]
    ps += [arc([(RI-.05, z-.03), (RI+.01, z-.03), (RI+.01, z+.03), (RI-.05, z+.03)], a0+4, a1-4, 72, "Stainless", .004) for z in (-.42,)]+rot([box(.05, .012, .92, (0, RI-.008, -.55), "Stainless", .003)], z=0)[:0]
    for i in range(16):
        t = 22.5*i+11.25
        if abs((t-270+180) % 360-180) < 14: continue
        ps += rot([box(.05, .020, .56, (0, RI-.004, -.72), "Stainless", .003)], z=t-90)
    ps += [lathe([(0, -1.0), (RI+.04, -1.0), (RI+.04, -1.10), (0, -1.10)], mat="Concrete", bv=0, n=72, slice=1.0), ringpart([(3.30, -1.0), (3.52, -1.0), (3.52, -.994), (3.30, -.994)], 72, "Stainless", .001)]
    # threshold and three steps down (treads at -0.25 / -0.50 / -0.75)
    hw = (RI+RO)/2*math.sin(math.radians(GAP))-.03
    ps += [arc([(RI-.02, -.30), (RO, -.30), (RO, 0), (RI-.02, 0)], -90-GAP+.2, -90+GAP-.2, 8, "Concrete", .010)]+[arc([(RI-.03, -.050), (RI+.05, -.050), (RI+.05, .0012), (RI-.03, .0012)], -90-GAP+.3, -90+GAP-.3, 8, "SteelGalv", .003), arc([(RO-.05, -.05), (RO+.0, -.05), (RO+.0, .0012), (RO-.05, .0012)], -90-GAP+.3, -90+GAP-.3, 8, "SteelGalv", .003)]
    yi = -(RI*math.cos(math.radians(GAP)))+.0
    for k in range(3):
        z = -.25*(k+1); y = yi+.28*k; ps += grating(2*hw-.05, .275, (0, y+.1375, z), "SteelGalv", .034, (.005, .032), .09)+[bx(-hw+.02, hw-.02, y+.2765, y+.287, z-.040, z+.0, "SteelDark", .003)]
        ps += [box(.03, .05, .06, (s_*(hw-.02), y+.14, z-.06), "SteelDark", .003) for s_ in (-1, 1)]
    for s_ in (-1, 1): ps += [poly([(yi-.03, -.02), (yi-.03, -.35), (yi+.62, -1.0), (yi+.93, -1.0), (yi+.93, -.80), (yi+.10, -.02)], .014, 'X', (s_*hw-.007, 0, 0), "PaintDark", .004, slice=.3)]
    # pit services: suction strainers with risers over the kerb, level gauge, overflow drain
    for t, r in ((38, .075), (52, .075)):
        q = pipe([(RI-.30, 0, -.86), (RI-.30, 0, .72), (RO+.16, 0, .72), (RO+.16, 0, .0)], r, "SteelGalv", 1.2, flanges=((1, .5),))+[lathe([(0, 0), (.13, 0), (.13, .20), (.085, .24), (0, .24)], (RI-.30, 0, -.98), 'Z', "SteelDark", .004, 24)]
        q += [box(.012, .006, .16, (RI-.30+.131*math.cos(v), .131*math.sin(v), -.88), "PlasticBlack", 0).rot(z=math.degrees(v)+90, about=(RI-.30+.131*math.cos(v), .131*math.sin(v), 0)) for v in np.linspace(0, 2*math.pi, 17)[:-1]]
        q += [box(.30, .20, .02, (RO-.22, 0, KH+.01), "SteelDark", .004), box(.05, .16, .19, (RO-.22, 0, KH+.10), "SteelDark", .006), tube(r+.045, r*.98, .02, (RO+.16, 0, 0), 'Z', "SteelDark", .003, 24)]
        ps += rot(q, z=t)
    q = [box(.10, .025, 1.30, (0, 0, 0), "PaintWhite", .003)]+[box(.05 if k % 5 == 0 else .03, .003, .006, (-.02, -.0135, -.60+.05*k), "PlasticBlack", 0) for k in range(25)]; move(q, 0, RI-.035, -.31); ps += rot(q, z=-140)
    q = [tube(.17, .15, .06, (3.9, 0, -1.0), 'Z', "SteelDark", .004, 32)]+[box(.30, .012, .03, (3.9, -.12+.04*k, -.965), "SteelDark", .002, 1) for k in range(7)]; ps += rot(q, z=200)
    # collision: 16-gon ring minus the gap, pit floor, steps
    col = []; N = 18; w = 360/N
    for i in range(N):
        t = -90+GAP+(360-2*GAP)*(i+.5)/N; tt = (360-2*GAP)/N; c = math.radians(t); rm = (RI+RO)/2; L = 2*rm*math.tan(math.radians(tt/2))*1.04
        col.append(((rm*math.cos(c), rm*math.sin(c), -.275), (RO-RI, L, 1.45), (0, 0, t)))
    col += [((0, 0, -1.06), (2*RI+.4, 2*RI+.4, .12)), ((0, -(RI+RO)/2-.02, -.5), (2*hw+.1, .82, 1.0))]+[((0, yi+.28*k+.14, (-.25*(k+1)-1.0)/2), (2*hw, .28, 1.0-.25*(k+1))) for k in range(3)]
    return export("SM_Hall_SumpRim", ps, col=col, ao_dist=.3)

@asset
def FloorSump():
    """Extra: 15 x 15 floor field (replaces the nine central 5 x 5 tiles) with the 5.4 m radius pit opening. Four L shaped quadrants, ring drain."""
    ps = []; r = RO+.012; g = .006; m = 14
    def wedge(a0, a1):
        A = [(r*math.cos(t), r*math.sin(t)) for t in np.linspace(math.radians(a0), math.radians(a1), m+1)]; return A
    # eight slabs per full turn, joints on the axes and diagonals
    for k in range(4):
        q = []
        A = wedge(0, 45); o = [(7.5-g, g), (7.5-g, 7.5-g*2)]+[A[-1]]+A[::-1][1:]; o = [(x, max(y, g)) for x, y in o]; q += [poly(o, .40, 'Z', (0, 0, -.40), "Concrete", .010, 2, slice=.35)]
        A = wedge(45, 90); o = [(7.5-g*2, 7.5-g)]+[(g, 7.5-g)]+A[::-1]; o = [(max(x, g), y) for x, y in o]; q += [poly(o, .40, 'Z', (0, 0, -.40), "Concrete", .010, 2, slice=.35)]
        # radial drain strip along the +X joint: slotted cast grates in an angle frame
        rot(q, z=90*k); ps += q
        d = Vector((math.cos(math.radians(45+90*k)), math.sin(math.radians(45+90*k)), 0))
        ps += [box(1.6, .030, .010, (0, 0, -.0062), "SteelDark", .002).rot(z=45+90*k).move(*(d*6.45))]
    # flush edge ring and cast-in bolts, tie-down pots at the crane drop zone
    ps += [ringpart([(r-.004, -.05), (r+.075, -.05), (r+.075, .0010), (r-.004, .0010)], 96, "SteelDark", .002, 1)]
    ps += [cyl(.012, .003, ((r+.037)*math.cos(t), (r+.037)*math.sin(t), -.0005), 'Z', "SteelRaw", .001, 10) for t in np.linspace(0, 2*math.pi, 49)[:-1]]
    for x, y in ((6.6, 6.2), (-6.6, 6.2), (6.6, -6.2), (-6.6, -6.2), (6.2, 0.9), (-6.2, .9), (6.2, -.9), (-6.2, -.9)):
        ps += [poly(circle(.085, (x, y), 28), .008, 'Z', (0, 0, -.0065), "SteelDark", .002, holes=[slot(.10, .030, (x, y), 4)]), cyl(.06, .002, (x, y, -.0055), 'Z', "PlasticBlack", 0, 16)]
    col = [((s_*(7.5+5.15)/2, 0, -.2), (7.5-5.15, 15, .4)) for s_ in (-1, 1)]+[((0, s_*(7.5+5.15)/2, -.2), (15, 7.5-5.15, .4)) for s_ in (-1, 1)]+[((6.15*math.cos(math.radians(a)), 6.15*math.sin(math.radians(a)), -.2), (2.0, 4.3, .4), (0, 0, a)) for a in (45, 135, 225, 315)]
    return export("SM_Hall_FloorSump", ps, col=col, ao_dist=.2)

# ================================================================== crane and cables
@asset
def CraneRail():
    """Extra: 5 m crane runway length along X, origin centre at the haunch seat, rail head z = 0.47. Sits on the buttress haunches at 13.0, 0.62 m off the wall."""
    ps = [strut((-2.5, 0, .20), (2.5, 0, .20), .24, .40, "PaintDark", 'I', .016, slice=.6)]
    ps += [poly([(-.055, .40), (.055, .40), (.055, .410), (.012, .420), (.012, .443), (.030, .448), (.030, .468), (.026, .47), (-.026, .47), (-.030, .468), (-.030, .448), (-.012, .443), (-.012, .420), (-.055, .410)], 5.0, 'X', (-2.5, 0, 0), "SteelRaw", .0015, 1, slice=.8)]
    for x in np.arange(-2.2, 2.3, .55): ps += [q for s_ in (-1, 1) for q in (box(.06, .045, .016, (x, s_*.064, .413), "SteelDark", .003), bolt((x, s_*.078, .421), 'Z', .010))]
    for x in np.arange(-1.875, 2, 1.25): ps += [box(.012, .108, .37, (x, s_*.063, .20), "PaintDark", .002) for s_ in (-1, 1)]
    for s_ in (-1, 1): ps += [box(.016, .22, .37, (s_*2.488, 0, .20), "PaintDark", .003)]+[bolt((s_*2.478, y, z), '-X' if s_ > 0 else 'X', .013) for y in (-.075, .075) for z in (.09, .20, .31)]+[bolt((s_*2.36, y, .016), 'Z', .015) for y in (-.085, .085)]
    # bus-bar conductor on insulators along the wall side
    ps += [box(5.0, .012, .030, (0, .175, .25+.075*k), "Copper", .002, slice=1) for k in range(3)]+[box(.035, .055, .21, (x, .150, .325), "PlasticGrey", .004) for x in np.arange(-2.0, 2.1, 1.0)]
    return export("SM_Hall_CraneRail", ps, col=[((0, 0, .235), (5, .24, .47))], ao_dist=.25)

@asset
def Gantry():
    """Overhead travelling crane, 24.0 m over the end trucks along X. Origin centre at rail-head height; wheels at x = +-11.87. Trolley parked at x = 2.5,
    hook block hangs to z = -5."""
    ps = []; WX = 11.87; GY = .85; top = 1.16; tx = 2.5
    for sx in (-1, 1):      # end trucks
        q = [box(.022, 3.5, .40, (s_*.119, 0, .32), "PaintAccent", .005, slice=.5) for s_ in (-1, 1)]+[box(.272, 3.5, .025, (0, 0, z), "PaintAccent", .005, slice=.5) for z in (.525, .115)]
        for s_ in (-1, 1):
            y = s_*1.36; q += [lathe([(0, -.075), (.19, -.075), (.19, -.050), (.162, -.044), (.160, .044), (.19, .050), (.19, .075), (0, .075)], (0, y, .160), 'X', "SteelRaw", .005, 40)]
            q += [q_ for k in (-1, 1) for q_ in (lathe([(0, 0), (.105, 0), (.105, .016), (.070, .026), (0, .026)] if k == sx else [(0, 0), (.105, 0), (.105, .022), (.070, .045), (.070, .06), (0, .06)], (k*.130, y, .18), 'X' if k > 0 else '-X', "PaintDark", .005, 28), *[bolt((k*(.146 if k == sx else .152), y+.085*math.cos(t), .18+.085*math.sin(t)), 'X' if k > 0 else '-X', .012) for t in np.linspace(.4, .4+2*math.pi, 7)[:-1]])]
            q += [box(.20, .10, .26, (0, s_*1.78, .32), "PaintDark", .008), lathe([(0, 0), (.075, 0), (.085, .06), (.060, .16), (.045, .20), (0, .21)], (0, s_*1.83, .32), 'Y' if s_ > 0 else '-Y', "Rubber", .012, 24, 3), box(.05, .03, .17, (0, s_*1.70, .10), "SteelDark", .004)]
        # drive on the inner side: gearbox and motor
        q += [box(.20, .26, .30, (-sx*.24, .96, .33), "PaintGreen", .020, 3), cyl(.095, .42, (-sx*.26, .82, .36), '-Y', "PaintBlue", .008, 28)]+[tube(.105, .09, .010, (-sx*.26, .78-.035*k, .36), '-Y', "PaintBlue", .001, 24) for k in range(8)]+[box(.12, .12, .09, (-sx*.26, .60, .48), "PaintBlue", .010)]
        ps += move(q, sx*WX, 0, 0)
    # twin box girders: haunched at the ends, flange plates, diaphragm seams, splice covers
    x1, x2, x3 = 9.3, 11.0, 11.96
    for sy in (-1, 1):
        o = [(-x3, .54), (-x2, .54), (-x1, .20), (x1, .20), (x2, .54), (x3, .54), (x3, top-.024), (-x3, top-.024)]
        ps += [poly(o, .34, 'Y', (0, sy*GY-.17, 0), "PaintAccent", .004, slice=.5), box(2*x3, .44, .024, (0, sy*GY, top-.012), "PaintAccent", .005, slice=.7)]
        for (xa, za), (xb, zb) in zip(o[:5], o[1:6]): ps += [poly([(xa, za), (xb, zb), (xb, zb-.022), (xa, za-.022)], .42, 'Y', (0, sy*GY-.21, 0), "PaintAccent", .004, slice=.7)]
        for x in np.arange(-10.5, 10.6, 1.5):
            zl = .20 if abs(x) < x1 else .20+(abs(x)-x1)/(x2-x1)*.34; ps += [box(.10, .012, top-zl-.06, (x, sy*GY+k*.174, (top+zl)/2-.012), "PaintAccent", .003, slice=.4) for k in (-1, 1)]
        for x in (-5.25, 5.25): ps += [box(.80, .016, .80, (x, sy*GY+k*.178, .68), "PaintAccent", .004, slice=.3) for k in (-1, 1)]+[bolt((x+dx, sy*GY+k*.186, .68+dz), 'Y' if k > 0 else '-Y', .016) for k in (-1, 1) for dx in (-.33, -.22, -.11, .11, .22, .33) for dz in (-.32, -.16, 0, .16, .32)]
        ps += [box(2*x3-.6, .055, .050, (0, sy*GY, top+.025), "SteelRaw", .006, slice=1.0)]+[box(.05, .13, .014, (x, sy*GY, top+.007), "SteelDark", .002) for x in np.arange(-11.2, 11.3, .8)]
        ps += [box(.06, .16, .22, (s_*11.55, sy*GY, top+.11), "PaintDark", .006) for s_ in (-1, 1)]+[cyl(.045, .09, (s_*11.52, sy*GY, top+.17), '-X' if s_ > 0 else 'X', "Rubber", .010, 18) for s_ in (-1, 1)]
    ps += [box(.26, 2.10, .34, (s_*11.70, 0, .72), "PaintAccent", .008, slice=.4) for s_ in (-1, 1)]      # end ties
    ps += [q for s_ in (-1, 1) for y in (-.85, .85) for q in (box(.36, .54, .03, (s_*WX*.997, y, .55-.005), "SteelDark", .004),)]
    ps += move(sign("MAXLOAD", 1.9, (0, 0, 0)), -1.0, -GY-.170, .70)
    # service walkway on the +Y girder
    wy0, wy1 = GY+.20, GY+.86; ps += [strut((-11.3, y, .98), (11.3, y, .98), .05, .10, "PaintDark", 'C' if y > 1.3 else 'BOX', .006, slice=1.0) for y in (wy0+.02, wy1)]
    for x in np.arange(-11.25, 11.3, .125): b = box(.006, wy1-wy0-.02, .030, (x, (wy0+wy1)/2, 1.012), "SteelGalv", 0); b.raw = True; ps.append(b)
    for y in np.linspace(wy0+.08, wy1-.08, 5): b = box(22.5, .006, .008, (0, y, 1.024), "SteelGalv", 0); b.raw = True; ps.append(b)
    for x in np.arange(-11.25, 11.3, 1.5):
        ps += [poly([(GY+.17, .92), (wy1-.02, .92), (wy1-.02, .87), (GY+.17, .50)], .012, 'X', (x-.006, 0, 0), "PaintDark", .003), sweep(fillet([(x, wy1+.03, .90), (x, wy1+.03, 2.06)], .05), .021, "PaintAccent", 10), box(.07, .05, .12, (x, wy1+.03, .96), "PaintDark", .005)]
    for z, r in ((2.06, .023), (1.54, .017)): ps += [sweep([(-11.27, wy1+.03, z), (11.27, wy1+.03, z)], r, "PaintAccent", 10)]
    ps += [box(22.55, .006, .12, (0, wy1+.004, 1.09), "PaintAccent", .002, slice=1.5)]
    # trolley: frame, wheels, hoist drum, gearbox, motor, brake, limit box
    z0 = top+.05+.13; q = [box(1.60, .16, .18, (0, s_*GY, z0+.05), "PaintDark", .008, 3) for s_ in (-1, 1)]+[box(.16, 2*GY, .16, (s_*.66, 0, z0+.05), "PaintDark", .008, 3) for s_ in (-1, 1)]
    q += [lathe([(0, -.05), (.15, -.05), (.15, -.032), (.13, -.028), (.13, .028), (.15, .032), (.15, .05), (0, .05)], (sx*.56, s_*GY, top+.05+.13), 'Y', "SteelRaw", .004, 32) for sx in (-1, 1) for s_ in (-1, 1)]
    dz = z0+.42; q += [cyl(.20, 1.10, (0, -.62, dz), 'Y', "SteelDark", .004, 40)]+[tube(.212, .195, .010, (0, -.58+.024*k, dz), 'Y', "SteelRaw", .003, 32) for k in range(44)]+[tube(.27, .10, .03, (0, y, dz), 'Y', "PaintGreen", .006, 40) for y in (-.66, .47)]
    q += [poly([(-.36, z0+.13), (.36, z0+.13), (.20, dz+.12), (-.20, dz+.12)], .05, 'Y', (0, y, 0), "PaintGreen", .010, 3) for y in (-.74, .53)]
    q += [box(.58, .22, .50, (.06, .70, dz-.02), "PaintGreen", .030, 3), box(.62, .26, .035, (.06, .70, dz-.02), "PaintGreen", .008)]+[bolt((.06+x, .70+y, dz-.0), 'Z', .012) for x in (-.27, -.09, .09, .27) for y in (-.115, .115)]
    q += [cyl(.17, .62, (.06, .60, dz+.0), '-Y', "PaintBlue", .010, 32).move(.46, .10, -.05), cyl(.175, .07, (.52, .06, dz-.05), '-Y', "PaintBlue", .008, 32)]+[box(.012, .50, .035, (.52+.182*math.cos(t), .38, dz-.05+.182*math.sin(t)), "PaintBlue", .001, 1).rot(y=-math.degrees(t), about=(.52+.182*math.cos(t), 0, dz-.05+.182*math.sin(t))) for t in np.linspace(0, 2*math.pi, 21)[:-1]]
    q += jbox(.42, .50, .20, (-.52, -.30, dz+.02), "PaintGrey", 3)+[box(.05, .06, .40, (-.52, -.27, dz-.24), "PaintDark", .005)]
    q += [box(.30, 1.0, .16, (0, 0, z0-.03), "PaintDark", .010)]
    ps += move(q, tx, 0, 0)
    # four falls of rope, hook block with cheeks, sheaves, swivel and forged hook; lowest point z = -5.0
    hz = -4.15
    for y0, y1 in ((-.30, -.085), (-.08, -.050), (.08, .050), (.30, .085)): ps += [sweep([(tx+(.17 if y0 < 0 else -.17), y0, dz-.05), (tx+(.155 if y0 < 0 else -.155), y1, hz+.05)], .0095, "SteelDark", 8)]
    q = [cyl(.165, .034, (0, y-.017, 0), 'Y', "SteelDark", .004, 40) for y in (-.067, .067)]+[tube(.185, .150, .012, (0, y+k*.022-.006, 0), 'Y', "SteelRaw", .003, 40) for y in (-.067, .067) for k in (-1, 1)]
    ck = [(-.13, -.30), (.13, -.30), (.24, -.12), (.24, .10), (.14, .24), (-.14, .24), (-.24, .10), (-.24, -.12)]
    q += [poly(ck, .026, 'Y', (0, y-.013, 0), "PaintAccent", .008, 3, holes=[circle(.05, (0, 0), 24)]) for y in (-.135, .135)]+[poly([(a*.62, b*.72) for a, b in ck], .016, 'Y', (0, y-.008, 0), "PaintDark", .005, holes=[circle(.06, (0, 0), 24)]) for y in (-.154, .154)]
    q += [cyl(.048, .36, (0, -.18, 0), 'Y', "SteelRaw", .006, 28), box(.20, .29, .10, (0, 0, -.26), "PaintAccent", .015, 3), cyl(.075, .06, (0, 0, -.35), 'Z', "SteelDark", .006, 28), cyl(.050, .10, (0, 0, -.43), 'Z', "SteelRaw", .006, 24)]
    q += [bolt((x, y*1.0, z), '-Y' if y < 0 else 'Y', .016) for y in (-.148, .148) for x, z in ((-.18, 0), (.18, 0), (0, .18), (-.08, -.24), (.08, -.24))]
    H_ = curve([(0, 0, -.42), (0, 0, -.52), (.10, 0, -.60), (.155, 0, -.70), (.10, 0, -.805), (-.01, 0, -.815), (-.115, 0, -.755), (-.150, 0, -.66), (-.165, 0, -.60)], 8); n = len(H_); rad = [np.interp(i/(n-1), [0, .15, .45, .65, .85, 1], [.042, .044, .056, .055, .036, .014]) for i in range(n)]
    q += [sweep(H_, .05, "SteelDark", 20, radii=rad), strut((-.155, 0, -.625), (-.02, 0, -.535), .016, .022, "SteelRaw", bv=.003)]
    ps += move(q, tx, 0, hz)
    # festoon: C-rail on the -Y girder, trolleys, flat cable loops between the fixed end box and the crab
    fy = -GY-.40; ps += [strut((-11.4, fy, 1.06), (11.4, fy, 1.06), .05, .06, "SteelGalv", 'BOX', slice=1.0, bv=.004)]+[poly([(-GY-.17, 1.10), (fy-.02, 1.10), (fy-.02, 1.085), (-GY-.17, .92)], .012, 'X', (x-.006, 0, 0), "PaintDark", .002) for x in np.arange(-11.25, 11.3, 1.5)]
    xs = np.linspace(-11.2, tx-.7, 11)
    for i, x in enumerate(xs): ps += [box(.13, .07, .035, (x, fy, 1.005), "SteelDark", .005), box(.10, .12, .05, (x, fy, .955), "PlasticBlack", .012, 3)]+[cyl(.022, .020, (x+k*.045, fy+j*.034-.010, 1.055), 'Y', "SteelRaw", .002, 14) for k in (-1, 1) for j in (-1, 1)]
    for a, b in zip(xs, xs[1:]):
        sg = R(.95, 1.35)
        for j, r in enumerate((.017, .013, .013, .020)):
            y = fy-.045+.03*j; ps.append(sweep([Vector((a+(b-a)*(.5-.5*math.cos(math.pi*t)), y, .945-sg*(1+.02*j)*math.sin(math.pi*t)**.8)) for t in np.linspace(0, 1, 41)], r, "Rubber", 8))
    ps += move(jbox(.40, .46, .20, (0, 0, 0), "PaintGrey", 3), -10.75, -GY-.17, .72)
    ps += [strut((tx-.70, fy, 1.02), (tx-.70, -GY, z0+.05), .05, .06, "PaintDark", slice=1)]
    # two work lights under the girder
    for x in (-3.4, 6.2): q = floodhead(); move(q, x, -GY, -.16); ps += [pp for pp in q if pp.mat != "EmisWhite"]+[box(.56, .40, .010, (x, -GY, -.16-.218), "Lens", .003)]
    return export("SM_Hall_Gantry", ps, col=[((0, s_*GY, .68), (23.9, .46, 1.0)) for s_ in (-1, 1)]+[((s_*WX, 0, .3), (.34, 3.9, .6)) for s_ in (-1, 1)]+[((tx, 0, 1.6), (1.7, 2.0, .9)), ((tx, 0, hz-.2), (.5, .4, 1.1))], ao_dist=.35)

@asset
def CableLoop():
    """Heavy feeder bundle slung between two wall saddles, 5.0 m between gland boxes, sag 1.2. Origin mid-span at saddle height, backs on y = 0."""
    ps = []; sag = 1.2; yb = -.30; N = 48; X0 = 2.32; bz = .62
    def base(t, sg=sag): return Vector((-X0+2*X0*t, yb, -sg*4*t*(1-t)))
    ties = [.12, .26, .40, .53, .67, .80, .90]
    spec = [(.046, "Rubber"), (.040, "Rubber"), (.034, "PlasticGrey"), (.030, "Rubber"), (.026, "Rubber"), (.022, "PaintAccent"), (.024, "Rubber"), (.018, "Rubber"), (.016, "PlasticGrey"), (.030, "H"), (.020, "Rubber")]
    slotx = [(-.17, 0), (-.05, 0), (.06, 0), (.165, 0), (-.18, 1), (-.10, 1), (-.02, 1), (.05, 1), (.105, 1), (.18, 1), (.215, 0)]
    for i, (r, m) in enumerate(spec):
        ph = 2.4*i; rad = .030+.012*(i % 4)+.020*(i > 4); sl = R(-.02, .10)*(1 if i > 3 else .3); tw = R(1.2, 2.2); q = []
        for k in range(N+1):
            t = k/N; near = min([abs(t-u) for u in ties+[0, 1]]); lo = 1+min(1, near/.06)*.55; a = ph+tw*2*math.pi*t*.5
            q.append(base(t, sag+sl)+Vector((0, math.cos(a)*rad*lo, math.sin(a)*rad*lo)))
        ends = []
        for s_, e in ((-1, q[0]), (1, q[-1])):
            gx, row = s_*2.5+slotx[i][0], -.085-.105*slotx[i][1]; ends.append([Vector((s_*(X0+.05), e.y, e.z+.015)), Vector((s_*(X0+.13), e.y*.85+row*.15, e.z*.6+.10)), Vector((gx*.55+s_*(X0+.17)*.45, e.y*.35+row*.65, .27)), Vector((gx, row, bz-.20)), Vector((gx, row, bz-.10))])
            ps += [gland((gx, row, bz-.10), max(.013, min(r, .034)), '-Z')]
        path = ends[0][::-1]+q[1:-1:3]+ends[1]
        ps.append(hose(path, r, "Rubber", .030, .13, n=10) if m == "H" else sweep(curve(path, 6), r, m, 14))
    for t in ties:
        c = base(t); d = base(t+.01)-base(t-.01); ps += orient([tube(.112, .098, .034, (0, 0, -.017), 'Z', "SteelDark", .003, 28), tube(.100, .090, .046, (0, 0, -.023), 'Z', "Rubber", .003, 28), box(.030, .045, .040, (.118, 0, 0), "SteelRaw", .004), cyl(.006, .06, (.120, -.03, 0), 'Y', "SteelDark", .001, 10)], c, d)
    for s_ in (-1, 1):
        q = [box(.26, .022, .50, (0, -.011, -.06), "PaintDark", .005, slice=.1)]+[bolt((sx*.095, -.022, z), '-Y', .014) for sx in (-1, 1) for z in (-.26, -.06, .14)]
        q += [poly([(-.02, .04), (-.02, -.26), (-.09, -.26), (-.46, -.150), (-.46, -.105), (-.16, -.105), (-.10, .04)], .016, 'X', (sx*.060-.008, 0, 0), "PaintAccent", .004, 2, holes=[circle(.030, (-.115, -.165), 18)], slice=.06) for sx in (-1, 1)]; soft(q[-2:], .66)
        cr = [(yb+.140*math.cos(a), .140*math.sin(a)+.02) for a in np.linspace(math.radians(195), math.radians(345), 13)]; ci = [(yb+.126*math.cos(a), .126*math.sin(a)+.02) for a in np.linspace(math.radians(345), math.radians(195), 13)]
        q += [poly(cr+ci, .17, 'X', (-.085, 0, 0), "SteelDark", .003)]
        st = [(yb-.155, .02), (yb-.155, .06), (yb-.10, .150), (yb+.10, .150), (yb+.155, .06), (yb+.155, .02), (yb+.143, .02), (yb+.143, .057), (yb+.094, .138), (yb-.094, .138), (yb-.143, .057), (yb-.143, .02)]
        q += [poly(st, .045, 'X', (-.022, 0, 0), "SteelGalv", .002)]+[box(.055, .050, .018, (0, yb+k*.160, .005), "SteelDark", .003) for k in (-1, 1)]+[bolt((0, yb+k*.164, .016), 'Z', .009) for k in (-1, 1)]
        ps += move(q, s_*X0, 0, 0)+jbox(.52, .34, .27, (s_*2.5, -.002, bz+.07), "PaintGrey", 0)+[swage(.34, .05, .008, (s_*2.5, -.2715, bz+.02+.09*k)) for k in (0, 1)]
    return export("SM_Hall_CableLoop", ps, ao_dist=.2)

@asset
def Corner():
    """Extra: corner column z 0-18 for the four hall corners. Origin in the corner; one wall lies on y = 0 (front -Y), the other on x = 0 (front +X).
    Covers both module ends; carries the roof condensate downpipe."""
    ps = []; HT = 18.0; w = .60; c = .24
    core = [(-.02, .02), (-.02, -w+.03), (c-.03, -w+.03), (w-.03, -c+.03), (w-.03, .02)]; ps += [poly(core, HT, 'Z', (0, 0, 0), "PaintDark", .005, slice=.5)]
    dgn = lambda q, z: move(rot(q, z=45), (w+c)/2, -(w+c)/2, z)       # local frame: x along the chamfer, front -Y outward
    L = (w-c)*math.sqrt(2); segs = ((.55, 6.0), (6.0, 12.0), (12.0, HT-.05))
    ps += [bx(0, c, -w, -w+.03, 0, HT, "PaintDark", .005, slice=.4), bx(w-.03, w, -c, 0, 0, HT, "PaintDark", .005, slice=.4)]
    for sx in (-1, 1): ps += dgn([box(.10, .030, HT, (sx*(L/2-.052), .012, 0), "PaintDark", .005, slice=.4)], HT/2)
    for z0, z1 in segs:
        n = 4; h = (z1-z0-.5)/n
        for i in range(n):
            z = z0+.25+h*(i+.5)
            if z0 == 6.0 and i == 2: continue
            ps += dgn([coffer(L-.22, h-.05, [(0, 0), (0, .020), (.024, .020), (.040, .006)], (0, .030, 0), "PaintGrey", ch=.04, bv=.004)]+bolts([(sx*(L/2-.133), .010, sz*(h/2-.16)) for sx in (-1, 1) for sz in (-1, 0, 1)], '-Y', .008), z)
    for z in (6.0, 12.0):
        ps += dgn([box(L-.02, .026, .62, (0, -.012, 0), "PaintDark", .006, slice=.2)]+bolts([(x, -.025, dz) for x in (-.19, -.09, .09, .19) for dz in (-.24, -.14, -.05, .05, .14, .24)], '-Y', .016), z)
        ps += [box(c-.03, .022, .62, (c/2, -w-.010, z), "PaintDark", .005, slice=.2), box(.022, c-.03, .62, (w+.010, -c/2, z), "PaintDark", .005, slice=.2)]
        ps += [bolt((x, -w-.021, z+dz), '-Y', .016) for x in (.06, .17) for dz in (-.24, -.08, .08, .24)]+[bolt((w+.021, -y, z+dz), 'X', .016) for y in (.06, .17) for dz in (-.24, -.08, .08, .24)]
    ps += [poly([(-.0, .0), (-.0, -w-.09), (c+.02, -w-.09), (w+.09, -c-.02), (w+.09, .0)], .05, 'Z', (0, 0, 0), "PaintDark", .006)]
    ps += [poly([(0, 0), (0, -w-.03), (c+.005, -w-.03), (w+.03, -c-.005), (w+.03, 0)], .40, 'Z', (0, 0, .05), "PaintAccent", .010, 3, slice=.15)]+dgn([bolt((x, -.030, z), '-Y', .016) for x in (-.18, 0, .18) for z in (-.1, .1)], .25)
    # condensate downpipe on stand-off brackets, cleaning eye at hand height, shoe into the slab
    q = pipe([(0, -.13, .02), (0, -.13, 17.98)], .075, "SteelGalv", flanges=((0, .11), (0, .445), (0, .78)))+[tube(.115, .072, .045, (0, -.13, .02), 'Z', "SteelDark", .004, 28)]
    q += [q_ for z in np.arange(1.0, 17.6, 1.55) if min(abs(z-6), abs(z-12)) > .4 for q_ in (tube(.084, .073, .045, (0, -.13, z), 'Z', "SteelDark", .003, 24), box(.05, .08, .045, (0, -.03, z), "SteelDark", .004), box(.13, .012, .13, (0, .006, z), "SteelDark", .003))]
    q += [cyl(.062, .05, (0, -.175, 1.32), '-Y', "SteelGalv", .004, 28), cyl(.082, .018, (0, -.222, 1.32), '-Y', "SteelRaw", .004, 28)]+[bolt((.064*math.cos(t), -.240, 1.32+.064*math.sin(t)), '-Y', .007) for t in np.linspace(0, 2*math.pi, 7)[:-1]]+[tube(.078, .074, .20, (0, -.13, 2.6), 'Z', "PaintBlue", .001, 24)]
    ps += dgn(q, 0)
    return export("SM_Hall_Corner", ps, col=[((.20, -.30, 9.0), (.40, .60, 18.0)), ((.30, -.20, 9.0), (.60, .40, 18.0)), ((.50, -.50, 9.0), (.42, .28, 18.0), (0, 0, 45))], ao_dist=.35)

# ================================================================== previews and entry point
def figure(x, y, z=0):
    """1.75 m scale figure, preview only."""
    bm = bmesh.new(); M = lambda *t: Matrix.Translation(t)
    bmesh.ops.create_uvsphere(bm, u_segments=20, v_segments=12, radius=.12, matrix=M(0, 0, 1.63)); bmesh.ops.create_cone(bm, cap_ends=True, segments=20, radius1=.13, radius2=.21, depth=.62, matrix=M(0, 0, 1.18))
    for s in (-.1, .1): bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=.06, radius2=.09, depth=.88, matrix=M(s, 0, .44))
    me = bpy.data.meshes.new("fig"); bm.to_mesh(me); bm.free(); o = bpy.data.objects.new("fig", me); o.location = (x, y, z); bpy.context.scene.collection.objects.link(o)
    m = bpy.data.materials.get("_fig") or bpy.data.materials.new("_fig"); m.use_nodes = True; m.node_tree.nodes["Principled BSDF"].inputs[0].default_value = (.35, .10, .05, 1); me.materials.append(m); return o
def inst(ob, x=0, y=0, z=0, rz=0):
    o = ob.copy(); o.location = (x, y, z); o.rotation_euler.z = math.radians(rz); bpy.context.scene.collection.objects.link(o); return o
def wallview(n, H, close=()):
    o = REG[n]; f = figure(-2.0, -1.2); tag = n.replace("SM_Hall_", "hall_"); K = [((-3.0, -4.5, H+1.5), 420, (1, .95, .88), 1.2), ((4.0, -3.0, 2.0), 110, (.7, .82, 1), 2.0)]
    if "main" in VIEWS or not VIEWS: shot(tag, (-1.6, -7.2, 1.75), (.0, 0, H*.47), [o, f], 50, lights=K, ambient=.35)
    for i, (c, t) in enumerate(close):
        if "close" in VIEWS or not VIEWS: shot(f"{tag}_c{i}", c, t, [o], 62, lights=K, ambient=.35)
    bpy.data.objects.remove(f)

def tally(parts):
    """Debug: triangle cost per kind of part."""
    from collections import Counter
    C = Counter(); N = Counter()
    for p in flat(parts):
        me = _hs._finish_part(p, 0, 0); me.calc_loop_triangles(); c = [v.co[:] for v in p.me.vertices]; k = (p.mat, *[round(max(v[i] for v in c)-min(v[i] for v in c), 2) for i in range(3)], len(p.me.polygons))
        C[k] += len(me.loop_triangles); N[k] += 1
    for k, v in C.most_common(16): print("   tally", v, "x%d" % N[k], k)
def _pip(P, x, y):
    c = False; j = len(P)-1
    for i in range(len(P)):
        (xi, yi), (xj, yj) = P[i], P[j]
        if (yi > y) != (yj > y) and x < (xj-xi)*(y-yi)/(yj-yi)+xi: c = not c
        j = i
    return c

def zfight(parts, tol=2e-4, amin=4e-4):
    """Debug: overlapping coplanar axis-aligned faces with the same normal (z-fighting candidates), largest first."""
    from collections import defaultdict
    B = defaultdict(list)
    for k, p in enumerate(flat(parts)):
        N = p.M.to_3x3().inverted().transposed()
        for f in p.me.polygons:
            n = (N @ f.normal).normalized(); ax = max(range(3), key=lambda i: abs(n[i]))
            if abs(n[ax]) < .9999: continue
            c = [p.M @ p.me.vertices[v].co for v in f.vertices]; u, w = [i for i in range(3) if i != ax]; lo = (min(q[u] for q in c), min(q[w] for q in c)); hi = (max(q[u] for q in c), max(q[w] for q in c))
            if (hi[0]-lo[0])*(hi[1]-lo[1]) < amin: continue
            B[ax, n[ax] > 0].append((c[0][ax], lo, hi, k, p.mat, [(q[u], q[w]) for q in c]))
    out = []
    for key, L in B.items():
        L.sort(key=lambda t: t[0])
        for i, a in enumerate(L):
            for b in L[i+1:]:
                if b[0]-a[0] > tol: break
                if a[3] == b[3]: continue
                w, h = min(a[2][0], b[2][0])-max(a[1][0], b[1][0]), min(a[2][1], b[2][1])-max(a[1][1], b[1][1])
                if not (w > .004 and h > .004 and w*h > amin): continue
                x0, y0 = max(a[1][0], b[1][0]), max(a[1][1], b[1][1]); hit = sum(_pip(a[5], x0+w*(i_+.5)/7, y0+h*(j_+.5)/7) and _pip(b[5], x0+w*(i_+.5)/7, y0+h*(j_+.5)/7) for i_ in range(7) for j_ in range(7))
                if hit*w*h/49 > amin: out.append((w*h, 'XYZ'[key[0]]+('+' if key[1] else '-'), round(a[0], 4), [round(max(a[1][0], b[1][0]), 2), round(max(a[1][1], b[1][1]), 2)], [round(w, 3), round(h, 3)], a[4], b[4]))
    out.sort(key=lambda t: -t[0]); print("   zfight", len(out))
    for o in out[:14]: print("   zf", *o[1:])
_export = export
def export(name, parts, **kw):
    for p in flat(parts):
        if p.bv <= .0031: p.seg = 1        # one bevel segment is enough below 3 mm
    if "tally" in VIEWS: tally(parts)
    if "zfight" in VIEWS: zfight(parts)
    return _export(name, parts, **kw)

def hallview(argv):
    """Assembled hall with all modules in place."""
    G = lambda n: REG.get("SM_Hall_"+n); O = []
    def put(n, *a):
        if G(n): O.append(inst(G(n), *a))
    top = {0: ("WallMidA", "WallMidDoor", "WallMidB", "WallMidA", "WallMidC"), 1: ("WallMidA", "WallMidC", "WallMidGlazing", "WallMidGlazing", "WallMidDoor"), 2: ("WallMidWindow", "WallMidA", "WallMidWindow", "WallMidB", "WallMidA"), 3: ("WallMidB", "WallMidA", "WallMidC", "WallMidA", "WallMidB")}
    mid = {0: ("WallMidB", "WallMidA", "WallMidWindow", "WallMidC", "WallMidA"), 1: ("WallMidA", "WallMidB", "WallMidA", "WallMidDoor", "WallMidB"), 2: ("WallMidWindow", "WallMidWindow", "WallMidDoor", "WallMidA", "WallMidWindow"), 3: ("WallMidC", "WallMidA", "WallMidB", "WallMidA", "WallMidA")}
    for k, (nx, ny, rz) in enumerate(((0, 1, 0), (1, 0, -90), (0, -1, 180), (-1, 0, 90))):
        a = math.radians(rz); tx, ty = math.cos(a), math.sin(a)
        for i in range(5):
            u = -10+5*i; x, y = 12.5*nx+u*tx, 12.5*ny+u*ty
            put("WallLowDoor" if (k, i) in ((0, 1), (1, 3)) else "WallLowB" if (i+k) % 2 else "WallLow", x, y, 0, rz); put(mid[k][i], x, y, 4.0, rz); put(top[k][i], x, y, 8.5, rz); put("WallHigh", x, y, 13.0, rz)
            if k in (1, 3): put("CraneRail", (12.5-.63)*nx+u*tx, u*ty, 13.0, rz)
        for u in (-7.5, -2.5, 2.5, 7.5): put("Buttress", 12.5*nx+u*tx, 12.5*ny+u*ty, 0, rz)
        put("Corner", 12.5*nx-12.5*tx, 12.5*ny-12.5*ty, 0, rz)
    for i in range(5):
        for j in range(5):
            if abs(i-2) > 1 or abs(j-2) > 1: put("FloorGrate" if j == 4 else "Floor", -10+5*i, -10+5*j)
    put("FloorSump"); put("SumpRim"); O.extend(o for n in ("Base", "Drum", "Rotor", "Head", "Drive", "Ring") for o in foreign("SM_Sep_"+n)); put("Roof", 0, 0, 18); put("Shaft", 0, 0, 19.6); put("FanHousing", 0, 0, 18.75); put("FanBlades", 0, 0, 18.75, 17); put("Gantry", 0, -8.2, 13.47); put("CableLoop", 0, 12.5-.5, 12.0)
    f = figure(-6.5, 7.4); f2 = figure(3.0, -8.5); K = [((0, 0, 17.6), 5200, (.85, .93, 1), 6), ((-10, 9, 6), 700, (1, .80, .55), 1.5), ((9, -9, 6), 700, (1, .80, .55), 1.5), ((8, 9, 3), 300, (1, .85, .6), 1.0), ((-9, -8, 13), 700, (.7, .82, 1), 2)]
    lo = dict(lights=K, ambient=.12, floor=False, samples=64, res=(1600, 900))
    shot("hall_assembled", (9.8, -10.6, 1.7), (-5.0, 7.0, 6.2), O+[f, f2], 88, **lo); shot("hall_assembled_deck", (-11.0, -9.5, 10.2), (6, 6.5, 8.5), O+[f, f2], 85, **lo); shot("hall_assembled_up", (3.5, -7.5, 1.7), (-1.5, 2.5, 17), O+[f, f2], 90, **lo); shot("hall_assembled_corner", (-7.6, 6.6, 1.7), (-10.8, 12.5, 2.6), O, 80, **lo)

def foreign(name, x=0, y=0, z=0, rz=0):
    """Read another kit's export for a fit check (preview only, never written)."""
    f = os.path.join(OUT, name+".fbx")
    if not os.path.exists(f): print("fit: missing", name); return []
    old = set(bpy.data.objects); bpy.ops.import_scene.fbx(filepath=f); new = [o for o in bpy.data.objects if o not in old]; out = []
    M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(math.radians(rz), 4, 'Z')
    for o in new:
        if o.name.startswith("UCX"): bpy.data.objects.remove(o)
        else: o.matrix_world = M @ o.matrix_world; out.append(o)
    bpy.context.view_layer.update(); info = json.load(open(os.path.join(OUT, name+".json"))); print("fit:", name, "loaded, height", round(max(o.dimensions.z for o in out), 2), "expected", round(info["max"][2]-info["min"][2], 2)); return out
def fitview():
    lo = dict(ambient=.35, floor=False); K = [((-3, -6, 6), 600, (1, .95, .88), 1.5), ((4, -4, 3), 160, (.7, .82, 1), 2)]
    if "SM_Hall_WallMidDoor" in REG:
        o = [REG["SM_Hall_WallMidDoor"]]+foreign("SM_Door_Frame", 0, .25)+foreign("SM_Door_LeafL", 0, .25)+foreign("SM_Door_LeafR", 0, .25)
        for x in (-1.25, 1.25): o += foreign("SM_Cat_Deck250", x, -.90)
        for x in (-1.25, 1.25): o += foreign("SM_Cat_Bracket", x, 0, 4.5)
        shot("hall_fit_door", (-1.6, -5.0, 1.75), (0, 0, 2.1), o, 65, lights=K, **lo)
    if "SM_Hall_WallMidWindow" in REG: shot("hall_fit_window", (-1.0, -2.6, 1.7), (0, .2, 1.5), [REG["SM_Hall_WallMidWindow"]]+foreign("SM_Spine_WallWindow", 0, 2.4, 0, 180), 60, lights=K, **lo)
    if "SM_Hall_WallMidGlazing" in REG: shot("hall_fit_glazing", (-1.2, -3.6, 1.7), (0, .2, 1.9), [REG["SM_Hall_WallMidGlazing"]]+foreign("SM_Ctrl_Glazing", -1.25, .5)+foreign("SM_Ctrl_Glazing", 1.25, .5), 70, lights=K, **lo)
    if "SM_Hall_SumpRim" in REG: shot("hall_fit_sump", (-3.5, -9.4, 3.2), (0, 0, .6), [REG["SM_Hall_"+k] for k in ("SumpRim", "FloorSump") if "SM_Hall_"+k in REG]+foreign("SM_Sep_Base"), 65, lights=[((-6, -8, 9), 1800, (1, .95, .88), 3), ((8, -4, 6), 900, (.7, .82, 1), 4)], **lo)

VIEWS = []
def main():
    argv = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []; names = []
    for a in argv:
        if a.startswith("--views="): VIEWS.extend(a[8:].split(","))
        else: names.append(a if a.startswith("SM_") else "SM_Hall_"+a)
    for n in names or list(ASSETS): seed(sum(map(ord, n))); ASSETS[n]()
    if "none" in VIEWS: return
    W = {"WallLow": (4.0, (((.2, -1.5, 1.6), (1.1, .1, 1.35)), ((-2.0, -1.4, 1.6), (-1.0, 0, 1.5)))), "WallLowB": (4.0, (((.3, -1.5, 1.6), (-.6, .1, 1.5)),)), "WallLowDoor": (4.0, (((.1, -1.7, 1.65), (1.3, .1, 1.8)),)),
         "WallMidA": (4.5, (((.3, -1.6, 1.65), (1.1, .1, 2.0)),)), "WallMidB": (4.5, (((.8, -1.6, 1.65), (1.5, .1, 1.7)),)), "WallMidC": (4.5, (((-.6, -1.6, 1.65), (-.1, .1, 1.7)),)),
         "WallMidDoor": (4.5, (((.4, -1.9, 1.65), (.9, .1, 2.2)),)), "WallMidWindow": (4.5, (((.2, -1.6, 1.65), (.9, .1, 1.3)),)), "WallMidGlazing": (4.5, (((-.6, -2.2, 1.65), (-1.4, .1, 2.6)),)), "WallHigh": (5.0, (((-.6, -2.0, 1.65), (.3, .1, 2.6)),))}
    for k, (H, c) in W.items():
        if "SM_Hall_"+k in REG: wallview("SM_Hall_"+k, H, c)
    K = [((0, 0, -3), 500, (1, .95, .88), 4), ((-9, -9, -4), 500, (.7, .82, 1), 4)]; go = lambda t: not VIEWS or t in VIEWS
    if "SM_Hall_Roof" in REG and go("main"):
        o = REG["SM_Hall_Roof"]; K = [((-7, -7, -4), 1200, (1, .95, .88), 4), ((8, 6, -5), 900, (.7, .82, 1), 4)]
        shot("hall_Roof", (-11, -11, -9.5), (1.5, 1.5, .6), [o], 75, lights=K, ambient=.5, floor=False); shot("hall_Roof_c0", (-9.5, -9.8, -1.6), (-4.4, -4.6, .7), [o], 70, lights=K, ambient=.5, floor=False)
    if "SM_Hall_Shaft" in REG and go("main"):
        o = REG["SM_Hall_Shaft"]; K = [((0, 0, 1.0), 160, (1, .95, .88), 3)]; shot("hall_Shaft", (-2.0, -3.4, -4.5), (.2, .4, 3.2), [o], 78, lights=K, ambient=.4, floor=False); shot("hall_Shaft_c0", (-1.0, -1.2, 2.3), (1.6, 2.6, 4.0), [o], 75, lights=K, ambient=.4, floor=False)
    if "SM_Hall_FanHousing" in REG and go("main"):
        K = [((-5, -7, 6), 900, (1, .95, .88), 3), ((3, -4, -6), 900, (.7, .82, 1), 4)]; o = [REG[k] for k in ("SM_Hall_FanHousing", "SM_Hall_FanBlades") if k in REG]
        shot("hall_Fan", (-3.5, -5.5, -7.0), (0, 0, .1), o, 70, lights=K, ambient=.4, floor=False); shot("hall_Fan_c0", (-3.2, -4.6, 3.6), (0, 0, .4), o, 75, lights=K, ambient=.4, floor=False)
    sun = [((-3, -4, 6), 700, (1, .95, .88), 2), ((5, 2, 4), 260, (.7, .82, 1), 3)]
    for n in ("Floor", "FloorGrate"):
        if "SM_Hall_"+n in REG and go("main"): f = figure(1.6, 1.9); shot("hall_"+n, (-2.9, -4.2, 1.9), (.1, .1, 0), [REG["SM_Hall_"+n], f], 62, lights=sun, ambient=.35, floor=False); shot(f"hall_{n}_c0", (-1.5, -1.6 if n == "FloorGrate" else -.4, 1.4), (-.4, .1 if n == "FloorGrate" else 1.2, -.1), [REG["SM_Hall_"+n]], 62, lights=sun, ambient=.35, floor=False); bpy.data.objects.remove(f)
    if "SM_Hall_SumpRim" in REG and go("main"):
        o = [REG["SM_Hall_"+k] for k in ("SumpRim", "FloorSump") if "SM_Hall_"+k in REG]; f = figure(1.6, -6.4); K = [((-6, -8, 9), 1800, (1, .95, .88), 3), ((8, 4, 6), 900, (.7, .82, 1), 4)]
        shot("hall_Sump", (-3.4, -10.2, 3.6), (0, -1.2, -.2), o+[f], 62, lights=K, ambient=.35, floor=False); shot("hall_Sump_c0", (.5, -6.9, 1.65), (-.1, -4.2, -.5), o, 70, lights=K, ambient=.35, floor=False); shot("hall_Sump_c2", (.6, -2.6, 1.2), (-.2, -4.6, -.6), o, 75, lights=K, ambient=.5, floor=False); shot("hall_Sump_c1", (6.6, .8, 1.65), (3.6, 3.6, .1), o, 70, lights=K, ambient=.35, floor=False); bpy.data.objects.remove(f)
    if "SM_Hall_Gantry" in REG and go("main"):
        o = REG["SM_Hall_Gantry"]; K = [((-6, -10, 4), 2600, (1, .95, .88), 4), ((9, -6, -3), 1400, (.7, .82, 1), 4)]; lo = dict(lights=K, ambient=.45, floor=False)
        shot("hall_Gantry", (-8, -14, -5.5), (.6, 0, -.6), [o], 70, **lo); shot("hall_Gantry_c0", (.6, -4.2, -.6), (2.4, 0, 1.0), [o], 70, **lo); shot("hall_Gantry_c1", (1.6, -1.6, -4.3), (2.5, 0, -4.4), [o], 60, **lo)
    if "SM_Hall_CableLoop" in REG and go("main"):
        o = REG["SM_Hall_CableLoop"]; K = [((-2, -4, 3), 260, (1, .95, .88), 1.5), ((3, -3, -1), 90, (.7, .82, 1), 2)]; shot("hall_CableLoop", (-.9, -4.6, -.6), (0, -.2, -.45), [o], 62, lights=K, ambient=.35, floor=False); shot("hall_CableLoop_c0", (-1.3, -1.5, .1), (-2.2, -.2, 0), [o], 62, lights=K, ambient=.35, floor=False)
    if "SM_Hall_CraneRail" in REG and go("main"): shot("hall_CraneRail", (-1.6, -1.9, .9), (.1, 0, .2), [REG["SM_Hall_CraneRail"]], 62, lights=[((-2, -3, 3), 160, (1, .95, .88), 1), ((3, -2, 1), 60, (.7, .82, 1), 2)], ambient=.35)
    K = [((-3, -7, 9), 1500, (1, .95, .88), 2), ((4, -5, 3), 500, (.7, .82, 1), 2)]; lo = dict(lights=K, ambient=.4, floor=False)
    if "SM_Hall_DuctRiser" in REG and go("main"):
        o = [REG["SM_Hall_DuctRiser"]]; f = figure(-1.6, -1.0); shot("hall_DuctRiser", (-7.5, -13, 5.0), (.6, 0, 6.1), o+[f], 62, (720, 1280), **lo); shot("hall_DuctRiser_c0", (-1.4, -2.9, 2.5), (.0, -.6, 2.4), o, 65, **lo); shot("hall_DuctRiser_c1", (-1.6, -4.6, 9.0), (.9, -.4, 10.4), o, 65, **lo); shot("hall_DuctRiser_c2", (1.6, -2.4, 5.6), (.0, -.6, 5.2), o, 65, **lo); bpy.data.objects.remove(f)
    for n, c, t, fv in (("BigNumber", (-1.2, -4.2, .1), (0, 0, 0), 62), ("CableTray15", (-1.8, -3.9, 1.6), (-.5, -.5, 0), 85), ("SignClear", (.3, -1.0, .1), (0, 0, 0), 60)):
        if "SM_Hall_"+n in REG and go("main"): shot("hall_"+n, c, t, [REG["SM_Hall_"+n]], fv, lights=[((c[0]-1.5, c[1]*1.1, 2), 40*abs(c[1])**1.5, (1, .95, .88), .8), ((c[0]+4, c[1]*.8, .5), 14*abs(c[1])**1.5, (.7, .82, 1), 1)], ambient=.4, floor=False)
    if "SM_Hall_CableTray15" in REG and go("main"):
        o = [REG["SM_Hall_CableTray15"]]; shot("hall_CableTray15_c0", (-6.0, -2.4, .5), (-7.2, -.4, -.4), o, 70, **lo); shot("hall_CableTray15_c1", (5.6, -2.2, 1.5), (4.6, -.4, .4), o, 70, **lo); shot("hall_CableTray15_w", (-6, -11, 2.2), (0, 0, 0), o, 75, **lo)
    if "hall" in VIEWS: hallview(argv)
    if "fit" in VIEWS: fitview()
    if "SM_Hall_Buttress" in REG:
        o = REG["SM_Hall_Buttress"]; f = figure(-1.0, -1.4); K = [((-5, -7, 12), 1500, (1, .95, .88), 2), ((5, -4, 4), 420, (.7, .82, 1), 3)]
        if "main" in VIEWS or not VIEWS: shot("hall_Buttress", (-6.5, -13, 5.5), (0, 0, 8.9), [o, f], 72, (720, 1280), lights=K, ambient=.35)
        if "close" in VIEWS or not VIEWS:
            shot("hall_Buttress_c0", (-1.6, -2.3, 1.65), (0, -.4, 2.0), [o], 80, lights=K, ambient=.35); shot("hall_Buttress_c1", (1.7, -2.4, 5.6), (0, -.4, 6.6), [o], 85, lights=K, ambient=.35)
        bpy.data.objects.remove(f)
if __name__ == "__main__": main()
