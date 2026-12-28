"""Building shell: calm cast walls, passages, slabs and posts that fit the kits together at the exact level dimensions.
Walls: origin bottom centre of the front plane, front faces -Y. Slabs: origin centre, top z = 0. Ceilings: origin centre, underside z = 0."""
import sys
import hs
from hs import *
from mathutils import noise as mn
reset(23)
_fin0 = hs._finish_part
def _finish(p, slot_i, pid):
    """Edge wear in patches: an evenly bare rim along metres of steel reads as a drawn line, so runs of 20-40 cm keep their paint."""
    me = _fin0(p, slot_i, pid)
    if p.raw or not (p.mat.startswith("Paint") or p.mat == "SteelDark"): return me
    a = me.attributes["wear"].data; w = np.empty(len(a), np.float32); a.foreach_get("value", w); C = [v.co for v in p.me.vertices]; big = max(max(c[k] for c in C)-min(c[k] for c in C) for k in range(3))
    if big < .11: w *= .5
    else:
        for i, v in enumerate(me.vertices):
            if w[i] > .05: c = v.co*3.3+Vector((pid*37, 5.5, pid*11)); w[i] *= .55+.45*min(1, max(0, (mn.noise(c)+.45*mn.noise(c*3.1)+.12)/.42))
    a.foreach_set("value", w); return me
hs._finish_part = _finish
def grid(a, b, step, marks=()):
    """Joint positions between a and b, honouring hole edges."""
    ms = sorted({round(m, 4) for m in marks if a+.02 < m < b-.02}); ks = [a, *ms, b]; o = [a]
    for p, q in zip(ks, ks[1:]): n = max(1, round((q-p)/step)); o += [p+(q-p)*i/n for i in range(1, n+1)]
    return o
def torn(x, z, s, r, L, d, k=1, y=-.035, mat="SteelGalv"):
    """Conduit torn off its wall: from (x, y, z) it runs along X in direction s, buckles, bends towards d = (out of the wall, up) and ends in a split, ragged mouth
    with real wall thickness; its wires hang out of it. L = length of the stub."""
    n, M = 20, 15; d = Vector((0, -d[0], d[1])); P, T = [Vector((x, y, z))], []
    for i in range(M):                                                            # centre line: straight, a sharp buckle at .42, then nearly straight again
        a = (i+.5)/M; b = min(1, max(0, (a-.34)/.16)); b = b*b*(3-2*b); T.append((Vector((s, 0, 0))*(1-.45*b)+d*b).normalized()); P.append(P[-1]+T[-1]*L/M)
    T = [T[0]]+[(u+v).normalized() for u, v in zip(T, T[1:])]+[T[-1]]; side = d.normalized(); fr = []
    for t in T: u = (side-t*side.dot(t)).normalized(); fr.append((u, t.cross(u)))
    rag = [.5+.5*mn.noise(Vector((math.cos(2*math.pi*j/n)*1.7, math.sin(2*math.pi*j/n)*1.7, k*5.3))) for j in range(n)]
    def ring_(i, off, cut):
        o = []; a = i/M; pinch = math.exp(-((a-.44)/.10)**2); fl = max(0, (a-.80)/.20)
        for j in range(n):
            th = 2*math.pi*j/n; split = max(0, math.cos(th*1.5+k*2.1))**6; rr = r-off; c, e = math.cos(th)*(1-.52*pinch)*(1-.24*fl), math.sin(th)*(1+.26*pinch)*(1+.20*fl); g = 1+fl*(.10+.55*split*rag[j])
            o.append(P[i]+(fr[i][0]*c+fr[i][1]*e)*rr*g-T[i]*(cut*L*(.04+.13*rag[j]+.16*split*(1-rag[j]))))
        return o
    bm = bmesh.new(); outer = [ring_(i, 0, 0) for i in range(M-1)]+[ring_(M, 0, 1)]; inner = [ring_(M, .0024, 1)]+[ring_(i, .0024, 0) for i in range(M-2, M-6, -1)]
    V = [[bm.verts.new(p) for p in o] for o in outer+inner]
    for a, b in zip(V, V[1:]):
        for j in range(n): m = (j+1) % n; bm.faces.new((a[j], a[m], b[m], b[j]))
    bm.faces.new(V[-1]); bm.faces.new(V[0][::-1]); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); ps = [Part(hs._me(bm), mat, 0, raw=True, smooth=50)]
    e, dr, u = P[-3], T[-1], fr[-1]                                               # wires: each leaves the mouth at its own place and droops on
    for i, (c, l) in enumerate((("Rubber", .15), ("PaintRed", .10), ("Rubber", .075), ("PlasticGrey", .12))[:2 if r < .014 else 3 if r < .018 else 4]):
        a = i*2.2+k; o = (u[0]*math.cos(a)+u[1]*math.sin(a))*r*.45; w = [e+o+dr*(l*v)+Vector((s*.02*math.sin(a*3)*v, -.05*l/.1*v*v*(.3+.3*math.sin(a+1)), -.085*(l/.1)**2*v*v)) for v in np.linspace(0, 1, 9)]
        ps += [sweep(w, .0032, c, 7), sweep([w[-1], w[-1]+(w[-1]-w[-2]).normalized()*.011], .0015, "Copper", 6)]
    return ps
def torn_run(z, a, b, seedv):
    """Interruption of the three wall conduits between a and b (a growth pushed them off): a pull box on each side, torn stubs, their empty anchors."""
    ps = pbox(a-.17, z+.062, seedv+2)+pbox(b+.17, z+.062, seedv+3); R3 = (.021, .016, .012)
    for x, s, spec in ((a-.095, 1, ((.40, (.55, -.50)), (.27, (.75, .10)), (.47, (.38, .42)))), (b+.095, -1, ((.29, (.80, -.25)), (.41, (.50, -.45)), (.20, (.45, .60))))):
        for i, (L, d) in enumerate(spec): ps += torn(x, z+i*.062, s, R3[i], L, d, i+1+(3 if s < 0 else 0)); ps.append(cyl(R3[i]+.007, .022, (x-s*.012, -.035, z+i*.062), 'X' if s > 0 else '-X', "SteelDark", .0015, 6))
        for i, q in ((0, .13), (2, .11)): ps.append(box(.024, .034, .052, (x+s*q, -.018, z+i*.062), "SteelDark", .002))          # last saddles still hold the straight part
        f = box(.030, .003, .070, (0, 0, 0), "SteelDark", .0008, 1); ps += move(rot([f], x=24, z=s*31), x+s*.33, -.020, z+.074)     # a saddle bent open, held by one screw
        ps += bolts([(x+s*.325, -.003, z+.044)], '-Y', .005)+[cyl(.0055, .003, (x+s*u, -.0005, z+v), '-Y', "PlasticBlack", 0, 10) for u, v in ((.36, -.027), (.36, .027), (.325, .105))]
    return ps
def cast(w, h, d, at, ties=()):
    """Cast panel with open tie cones. Two support cuts close round every cone: without them the closed-in value of the cone fades out over the next 20 cm and the material paints a round stain there."""
    if not ties: return box(w, d, h, (at[0], at[1]+d/2, at[2]), "Concrete", min(.007, w*.2, h*.2), slice=.21)
    q = poly(rect(w, h), d, 'Y', (0, 0, 0), "Concrete", .006, holes=[circle(.0245, c, 14) for c in ties], slice=.21); bm = bmesh.new(); bm.from_mesh(q.me)
    for k, no in ((0, Vector((1, 0, 0))), (1, Vector((0, 0, 1)))):
        for v in sorted({round(c[k]+o, 4) for c in ties for o in (-.043, .043)}): bmesh.ops.bisect_plane(bm, geom=bm.verts[:]+bm.edges[:]+bm.faces[:], dist=1e-5, plane_co=no*v, plane_no=no)
    bm.to_mesh(q.me); bm.free(); return q.move(*at)
def wall(w, h, holes=(), t=.16, kerb=True, step=1.25, rows=1.55, conduit=None, seedv=1, broken=None):
    """holes: (x0, x1, z0, z1). Precast panels with open joints, tie plugs, a steel kerb and edge angles at openings."""
    seed(seedv); ps = []; xs = grid(-w/2, w/2, step, [m for q in holes for m in q[:2]]); zs = grid(0, h, rows, [m for q in holes for m in q[2:]]); inside = lambda x, z: any(a < x < b and c < z < d for a, b, c, d in holes)
    for x0, x1 in zip(xs, xs[1:]):
        for z0, z1 in zip(zs, zs[1:]):
            cx, cz = (x0+x1)/2, (z0+z1)/2
            if inside(cx, cz): continue
            gw, gh = x1-x0, z1-z0; d = R(0, .004); ties = [(sx*(gw/2-.22), sz*(gh/2-.26)) for sx in (-1, 1) for sz in (-1, 1)] if gw > .7 and gh > .8 else []; ps.append(cast(gw-.014, gh-.014, t-.03, (cx, d, cz), ties)); ps.append(box(gw+.001, .03, gh+.001, (cx, t-.012, cz), "PaintDark", .0, slice=9))
            for px, pz in ties: ps.append(cyl(.0235, .010, (cx+px, d+.008, cz+pz), 'Y', "Concrete", .001, 14))      # mortar plug, 8 mm back in its cone
    if kerb:
        for x0, x1 in zip(xs, xs[1:]):
            if not inside((x0+x1)/2, .05): ps.append(box(x1-x0-.006, .012, .16, ((x0+x1)/2, -.006, .08), "PaintDark", .003)); ps += bolts([((x0*3+x1)/4, -.012, .11), ((x0+x1*3)/4, -.012, .11)], r=.008)
    for a, b, c, d in holes:                                                      # galvanised edge angles
        full = c <= .01
        for x, s in ((a, 1), (b, -1)):
            if abs(x) < w/2-.03: ps.append(box(.012, t+.012, d-c, (x+s*.006, t/2-.006, (c+d)/2), "SteelDark", .003)); ps.append(box(.05, .008, d-c, (x-s*.025, -.004, (c+d)/2), "SteelDark", .002))
        if d < h-.03: ps.append(box(b-a+.1, .008, .05, ((a+b)/2, -.004, d+.025), "SteelDark", .002)); ps.append(box(b-a, t+.012, .012, ((a+b)/2, t/2-.006, d-.006), "SteelDark", .003))
        if not full and c > .03: ps.append(box(b-a, t+.012, .012, ((a+b)/2, t/2-.006, c+.006), "SteelDark", .003))
    if conduit:                                                                   # (z, x0, x1): surface conduits with saddles; broken = (x0, x1): torn off between two pull boxes
        z, a, b = conduit; runs = [(a, b)] if not broken else [(a, broken[0]-.17), (broken[1]+.17, b)]; free = lambda x: not broken or x < broken[0]-.28 or x > broken[1]+.28
        for i, r in enumerate((.021, .016, .012)):
            zz = z+i*.062; ps += [sweep([(q0, -.035, zz), (q1, -.035, zz)], r, "SteelGalv", 12) for q0, q1 in runs]; n = max(2, int((b-a)/1.1))
            for k in range(1 if i else 0, n-(1 if i else 0)) if n > 2 else ():
                if free(xk := a+.30+(b-a-.60)*k/(n-1)): ps.append(box(.03, .034, .058, (xk, -.020, zz), "SteelDark", .002))
        if broken: ps += torn_run(z, *broken, seedv)
        ps += pbox(a+.06, z+.062, seedv)+pbox(b-.06, z+.062, seedv+1)              # the run starts and ends in a pull box; from one of them a single conduit climbs on into the ceiling
        if h-z > .6: ps += riser_conduit(b-.06, z+.19, h)
    cols = []; ys = t/2
    if not holes: cols = [((0, ys, h/2), (w, t, h))]
    else:
        X = sorted({-w/2, w/2, *[m for q in holes for m in q[:2]]}); 
        for x0, x1 in zip(X, X[1:]):
            Z = [(max(0, c), min(h, d)) for a, b, c, d in holes if a < (x0+x1)/2 < b]; z = 0
            for c, d in sorted(Z)+[(h, h)]:
                if c-z > .02: cols.append((((x0+x1)/2, ys, (z+c)/2), (x1-x0, t, c-z)))
                z = max(z, d)
    return ps, cols
def slab(w, l, t=.25, plate_=False):
    ps = []; xs, ys = grid(-w/2, w/2, 1.6), grid(-l/2, l/2, 1.6); seed(int(w*100+l*10))
    for x0, x1 in zip(xs, xs[1:]):
        for y0, y1 in zip(ys, ys[1:]): ps.append(box(x1-x0-.010, y1-y0-.010, t-.02, ((x0+x1)/2, (y0+y1)/2, -(t-.02)/2), "FloorPlate" if plate_ else "Concrete", .005)); ps += bolts([(a, b, 0) for a in (x0+.09, x1-.09) for b in (y0+.09, y1-.09)], 'Z', .010) if plate_ else []
    ps.append(box(w, l, .02, (0, 0, -.045), "PaintDark", 0)); return ps, [((0, 0, -t/2), (w, l, t))]
def ceil(w, l, drop=.16):
    ps = [box(w, l, .10, (0, 0, .05), "Concrete", .004)]; long_x = w >= l; L, S = (w, l) if long_x else (l, w); n = max(2, round(L/1.3))
    for i in range(n): o = -L/2+L*(i+.5)/n; ps.append(beam(S-.02, drop, .11, .008, .012, 'Y' if long_x else 'X', (o, 0, -drop/2+.001) if long_x else (0, o, -drop/2+.001)))
    e = S/2-.10
    for k, r in enumerate((.024, .018, .018)): q = e-k*.07; a, b = -L/2+.02, L/2-.02; z = -drop-.03; ps.append(sweep([(a, q, z), (b, q, z)] if long_x else [(q, a, z), (q, b, z)], r, "SteelGalv" if k else "PaintRed", 12))
    return ps, [((0, 0, .05), (w, l, .1))]
def passage(w, h, d, ow, oh):
    """Portal block: outer ow x oh, opening w x h, depth d back along +Y, floor strip included."""
    ps = []; o = rect(ow, oh, (0, oh/2)); f = [(-ow/2, 0), (-w/2, 0), (-w/2, h-.25), (-w/2+.25, h), (w/2-.25, h), (w/2, h-.25), (w/2, 0), (ow/2, 0), (ow/2, oh), (-ow/2, oh)]
    ps.append(poly(f, d, 'Y', mat="Concrete", bv=.012, slice=.3))
    for y in (0, d):
        s = -1 if y == 0 else 1; g = [(-w/2, 0), (-w/2, h-.25), (-w/2+.25, h), (w/2-.25, h), (w/2, h-.25), (w/2, 0)]; g2 = [(-w/2-.09, 0), (-w/2-.09, h-.21), (-w/2+.21, h+.09), (w/2-.21, h+.09), (w/2+.09, h-.21), (w/2+.09, 0)]
        ps.append(poly(g2+g[::-1], .014, 'Y', (0, y-.014 if s < 0 else y, 0), "PaintAccent", .003)); ax = '-Y' if s < 0 else 'Y'; yy = y+s*.014
        ps += bolts([(x, yy, z) for x in (-w/2-.045, w/2+.045) for z in (.2, .9, 1.6)], ax, .011)
    for y in (d*.3, d*.72): ps.append(poly([(-w/2-.01, 0), (-w/2+.05, 0), (-w/2+.05, h-.27), (-w/2+.27, h-.05), (w/2-.27, h-.05), (w/2-.05, h-.27), (w/2-.05, 0), (w/2+.01, 0), (w/2+.01, h+.01), (-w/2-.01, h+.01)], .10, 'Y', (0, y, 0), "PaintDark", .004))
    ps.append(box(w-.004, d-.004, .2, (0, d/2, -.1), "FloorPlate", .004)); s = (ow-w)/2
    return ps, [((-ow/2+s/2, d/2, oh/2), (s, d, oh)), ((ow/2-s/2, d/2, oh/2), (s, d, oh)), ((0, d/2, (oh+h)/2), (w, d, oh-h)), ((0, d/2, -.1), (w, d, .2))]
def infill(w, h, hw, hh):
    o = rect(w, h, (0, h/2), ch4=(0, 0, .55, .55)); ps = [poly([(-w/2, 0), (-hw/2, 0), (-hw/2, hh), (hw/2, hh), (hw/2, 0), (w/2, 0), (w/2, h), (-w/2, h)], .05, 'Y', mat="PaintDark", bv=.004, slice=.3)]
    ps += bolts([(s*(hw/2+.10), 0, z) for s in (-1, 1) for z in (.3, .9, 1.5, 2.1)]+[(x, 0, hh+.12) for x in (-.9, -.3, .3, .9)], '-Y', .012); return ps, None
def post(h):
    ps = [beam(h-.05, .20, .20, .010, .016, 'Z', (0, 0, h/2)), box(.36, .36, .025, (0, 0, .0125), "PaintDark", .004), box(.30, .30, .02, (0, 0, h-.01), "PaintDark", .004), box(.44, .44, .05, (0, 0, -.02), "Concrete", .006)]
    for s in (-1, 1): ps += [poly([(0, 0), (.09, 0), (0, .16)], .012, 'Y', (.10, -.006, .025), "PaintDark", .002)] if s > 0 else [poly([(0, 0), (-.09, 0), (0, .16)], .012, 'Y', (-.10, -.006, .025), "PaintDark", .002)]
    ps += bolts([(a, b, .025) for a in (-.14, .14) for b in (-.14, .14)], 'Z', .014); ps.append(box(.204, .204, .5, (0, 0, 1.15), "PaintAccent", .002)); return ps, [((0, 0, h/2), (.22, .22, h))]
# ------------------------------------------------------------------ wall furniture of the two stairwells (all fixed to the front plane y = 0, at most 15 cm deep)
def plain(*ps):
    ps = flat(*ps)
    for q in ps: q.bv, q.slice, q.smooth = 0, 9, 179
    return ps
def pbox(x, z, k=0, w=.15, h=.235, d=.082, tag=None):
    """Pull box: cast body, gasketed lid with four screws, earth stud."""
    ps = [box(w, d-.012, h, (x, -(d-.012)/2, z), "PaintDark", .005, 2), box(w-.014, .004, h-.014, (x, -d+.0105, z), "Rubber", 0), poly(rect(w+.006, h+.006, (x, z), ch=.010), .008, 'Y', (0, -d, 0), "PaintGrey", .002, 2)]
    ps += bolts([(x+a*(w/2-.014), -d, z+b*(h/2-.014)) for a in (-1, 1) for b in (-1, 1)], '-Y', .0055)
    if tag: ps += move(sign(tag, w*.62), x, -d-.0035, z)
    return ps
def riser_conduit(x, z0, z1, r=.0125, y=-.034):
    ps = [sweep([(x, y, z0), (x, y, z0+.03), (x, y, z1)], r, "SteelGalv", 12), cyl(r+.006, .020, (x, y, z0-.002), 'Z', "SteelDark", .0015, 6)]
    for i in range(max(1, int((z1-z0)/1.0))): ps += [box(.026, .034-r*.2, .024, (x, y/2, z0+.35+i*1.0), "SteelDark", .002, 1)]+bolts([(x+a*.024, -.004, z0+.35+i*1.0) for a in (-1, 1)], '-Y', .005)
    return ps
def strut(L, x, z, d=.033):
    """Slotted wall channel lying along X, open towards the room."""
    return [poly([(0, -.0205), (-d, -.0205), (-d, -.0115), (-d+.006, -.0115), (-d+.006, -.018), (-.0025, -.018), (-.0025, .018), (-d+.006, .018), (-d+.006, .0115), (-d, .0115), (-d, .0205), (0, .0205)], L, 'X', (x-L/2, 0, z), "SteelGalv", .0006, 1)]+bolts([(x+a*(L/2-.05), -.0025, z) for a in (-1, 1)], '-Y', .008)
def tube_ring(ro, ri, h, at, mat): return tube(ro, ri, h, at, 'Z', mat, .002, 28)
def riser(x, h, slab, valve, skip=()):
    """Three service risers on struts: brine DN80 with teal bands, red fire main DN50, plain DN40. `slab` = (z centre, height) of the nib they pass through."""
    P = ((-.180, .0570, "SteelGalv", -.0785), (.000, .0445, "PaintRed", -.0660), (.165, .0302, "SteelGalv", -.0517)); ps = []; zs, hs_ = slab
    for i, (dx, r, m, y) in enumerate(P):
        zz = [0, .035]+[h*j/14 for j in range(1, 14)]+[h-.035, h]; ps.append(sweep([(x+dx, y, z) for z in zz], r, m, 24 if i == 0 else 18))
        for z, up in ((0, 1), (zs+hs_/2, 1), (zs-hs_/2, -1), (h, -1)):               # sleeves with a packed gap at floor, slab and ceiling
            ps += [tube_ring(r+.0145, r+.006, .030, (x+dx, y, z if up > 0 else z-.030), "SteelDark")]+plain(tube_ring(r+.007, r*.98, .022, (x+dx, y, z if up > 0 else z-.022), "Rubber"))
    ps += [box(.62, .152, hs_, (x, -.076, zs), "Concrete", .008, 2, slice=.2)]
    for z in [q for q in np.arange(.55, h-.3, 1.12) if abs(q-zs) > .28 and not any(abs(q-k) < .14 for k in skip)]:
        ps += strut(.58, x, z, .021)
        for dx, r, m, y in P:
            ps += [tube(r+.003, r*.985, .026, (x+dx, y, z-.013), 'Z', "SteelGalv", 0, 22)]+[box(.022, abs(y)-.018, .026, (x+dx+a*(r+.012), y/2-.009, z), "SteelGalv", .001, 1) for a in (-1, 1)]+[bolt((x+dx+a*(r+.013), y+.0005, z), '-Y', .0055) for a in (-1, 1)]
    x0, r0, _, y0 = P[0]
    for z in (1.42, 6.05):                                                          # flanged joints of the brine line
        ps += [tube_ring(.0880, r0*.97, .016, (x0+x, y0, z+q), "SteelDark") for q in (-.0175, .0015)]+plain(tube_ring(.075, r0*.97, .003, (x0+x, y0, z-.0015), "Rubber"))
        for i in range(8): a = 2*math.pi*(i+.5)/8; ps += [bolt((x+x0+.073*math.cos(a), y0+.073*math.sin(a), z+.0175), 'Z', .0062), bolt((x+x0+.073*math.cos(a), y0+.073*math.sin(a), z-.0175), '-Z', .0062)]
    for z in (2.75, 4.62, 6.55):                                                    # medium bands with a flow arrow
        ps += [cyl(r0+.0016, .14, (x+x0, y0, z), 'Z', "PaintGreen", .0004, 24), cyl(P[2][1]+.0014, .07, (x+P[2][0], P[2][3], z), 'Z', "PaintAccent", .0004, 18)]
    vx, vr, _, vy = P[2]                                                            # ball valve on the small line, lever along the wall
    ps += [cyl(.036, .066, (x+vx, vy, valve-.033), 'Z', "Brass", .004, 6), cyl(.031, .030, (x+vx, vy, valve-.063), 'Z', "Brass", .002, 6), cyl(.031, .030, (x+vx, vy, valve+.033), 'Z', "Brass", .002, 6), cyl(.012, .034, (x+vx, vy-.030, valve), '-Y', "SteelRaw", .001, 12), poly([(-.014, -.014), (.012, -.016), (.030, .006), (.150, .010), (.150, .030), (.020, .028), (-.014, .012)], .005, 'Y', (x+vx, vy-.062, valve), "PaintRed", .0015, 1), bolt((x+vx, vy-.062, valve), '-Y', .0075)]
    return ps, ((x, -.076, h/2), (.62, .152, h))
def ringbeam(x0, x1, z, gaps=(), h=.20, d=.088):
    """Landing beam: rolled channel against the wall, seat angles below, splice plates, bolted through its web."""
    ps = []; X = [x0]+[q for g in sorted(gaps) for q in g]+[x1]
    for a, b in zip(X[::2], X[1::2]):
        if b-a < .15: continue
        t, w = .012, .008; ps.append(poly([(0, -h/2), (-d, -h/2), (-d, -h/2+t), (-w, -h/2+t+.004), (-w, h/2-t-.004), (-d, h/2-t), (-d, h/2), (0, h/2)], b-a, 'X', (a, 0, z), "PaintDark", .003, 2, slice=.24)); n = max(1, round((b-a)/1.2))
        for i in range(n):
            x = a+(b-a)*(i+.5)/n; ps += [poly([(0, -h/2), (-d+.006, -h/2), (-d+.006, -h/2-.012), (-.012, -h/2-.105), (0, -h/2-.105)], .010, 'X', (x+q*.045-.005, 0, z), "PaintDark", .002, 1) for q in (-1, 1)]+[box(.13, .010, .105, (x, -.005, z-h/2-.0525), "PaintDark", .002, 1)]+bolts([(x, -.010, z-h/2-.070), (x, -.010, z-h/2-.030)], '-Y', .009)
            ps += bolts([(x+q*min(.20, (b-a)/2-.05), -w, z+k) for q in (-1, 1) for k in (-.045, .045)], '-Y', .011)
        for i in range(1, n): x = a+(b-a)*i/n; ps += [box(.30, .008, .135, (x, -w-.004, z), "PaintDark", .002, 1)]+bolts([(x+q, -w-.008, z+k) for q in (-.11, -.045, .045, .11) for k in (-.042, .042)], '-Y', .009)
    return ps
def cladder(x, z0, z1, w=.30, n=6, seedv=3):
    """Vertical cable ladder on stand-off channels, loaded with tied cables that enter a box at its foot."""
    seed(seedv); ps = []; L = z1-z0
    for s in (-1, 1): ps.append(poly([(-.040, 0), (-.100, 0), (-.100, -s*.016), (-.097, -s*.016), (-.097, -s*.003), (-.043, -s*.003), (-.043, -s*.016), (-.040, -s*.016)][::-s or 1], L, 'Z', (0, 0, 0), "SteelGalv", .0006, 1, slice=.35)); ps[-1].M = Matrix.Translation((x+s*w/2, 0, z0)) @ Matrix(((0, 1, 0, 0), (1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1))) @ ps[-1].M
    k = int(L/.30); R_ = [z0+.12+(L-.24)*i/k for i in range(k+1)]
    ps += [box(w-.008, .014, .026, (x, -.062, z), "SteelGalv", .002, 1) for z in R_]
    for z in R_[1::4]: ps += strut(w+.14, x, z+.06, .038)
    M_ = ["Rubber", "Rubber", "PlasticBlack", "PlasticGrey", "Rubber", "PaintBlue", "Rubber", "PaintAccent"]; xs = []; q = -w/2+.030
    for i in range(n): r = (.013, .010, .0155, .008, .011, .009, .013, .008)[i % 8]; xs.append((q+r, r, M_[i % 8])); q += 2*r+R(.006, .020)
    f = min(1, (w/2-.028)/max(.01, q)); xs = [(a if a < 0 else a*f, r, m) for a, r, m in xs]
    for a, r, m in xs:
        pts = [Vector((x+a+R(-.005, .005), -.0700-r-abs(R(0, .004)), z)) for z in (z0+.02, *R_[::2], z1-.01)]; ps.append(sweep(pts, r, m, 9))
    for z in R_[::2]: ps.append(box(w-.055, .003, .005, (x-.006, -.103, z+.004), "PlasticBlack", .0006, 1)) if z > R_[0] else None
    ps += pbox(x, z0-.115, 0, w+.06, .27, .118, "HV"); return ps, ((x, -.06, (z0+z1)/2-.1), (w+.08, .12, L+.3))
def duct(x, h, slab, grille, hatch):
    """Rectangular galvanised air riser: 1.2 m lengths with slip flanges, cross-broken sheets, wall angles, an inspection hatch and one exhaust grille."""
    W, D = .58, .134; zs, hh = slab; js = [.0]; ps = []
    lo, hi = zs-hh/2, zs+hh/2; n0, n1 = max(1, round(lo/1.15)), max(1, round((h-hi)/1.15)); Z = [(lo*i/n0, lo*(i+1)/n0) for i in range(n0)]+[(hi+(h-hi)*i/n1, hi+(h-hi)*(i+1)/n1) for i in range(n1)]
    for a, b in Z:
        ps.append(box(W, D, b-a-.004, (x, -D/2, (a+b)/2), "SteelGalv", .004, 2, slice=.24)); bm = bmesh.new(); u, v = W/2-.022, (b-a)/2-.045
        c = bm.verts.new((0, -.0105, 0)); q = [bm.verts.new(k) for k in ((-u, -.0025, -v), (u, -.0025, -v), (u, -.0025, v), (-u, -.0025, v))]; [bm.faces.new((q[i], q[(i+1) % 4], c)) for i in range(4)]
        q2 = [bm.verts.new((k.co.x, .0, k.co.z)) for k in q]; [bm.faces.new((q[(i+1) % 4], q[i], q2[i], q2[(i+1) % 4])) for i in range(4)]; bm.faces.new(q2)
        busy = any(a < k < b for k in (grille, hatch)); 
        if not busy: ps.append(Part(hs._me(bm), "SteelGalv", 0, 1, slice=.2, smooth=70).move(x, -D, (a+b)/2))
        else: bm.free()
        for z, s in ((a, 1), (b, -1)):
            if z in (0, h) or z in (lo, hi): ps += [box(W+.10, .149, .030, (x, -.0745, z+s*.017), "PaintDark", .003, 1)]
        if a > .01 and a != hi:
            ps += [box(W+.052, .1465, .022, (x, -.07325, a+q*.0135), "SteelDark", .002, 1) for q in (-1, 1)]+[bolt((x+q, -.110, a+.0245), 'Z', .0070) for q in (-W/2-.013, W/2+.013)]
            for s in (-1, 1): ps += [box(.006, .115, .060, (x+s*(W/2+.030), -.060, a+.055), "SteelDark", .001, 1), box(.075, .006, .060, (x+s*(W/2+.065), -.003, a+.055), "SteelDark", .001, 1), bolt((x+s*(W/2+.075), -.006, a+.055), '-Y', .009)]
            ps += [box(.036, .012, .048, (x+q, -.1500, a), "SteelRaw", .002, 1) for q in (-.20, .0, .20)]      # flange cleats
    ps.append(box(W+.12, .149, hh, (x, -.0745, zs), "Concrete", .008, 2, slice=.2))
    ps += [poly(rect(.36, .28, ch=.020), .005, 'Y', (x, -D-.0045, hatch), "SteelGalv", .0015, 2)]+[q for sx in (-1, 1) for q in (box(.030, .012, .044, (x+sx*.165, -D-.010, hatch), "SteelRaw", .003, 2), cyl(.008, .010, (x+sx*.165, -D-.016, hatch), '-Y', "SteelDark", .001, 10))]+[box(.09, .010, .012, (x, -D-.0115, hatch+.06), "SteelDark", .002, 1)]
    ps += plain(box(.40, .004, .30, (x, -D-.0025, grille), "PlasticBlack"))+[poly(rect(.46, .36, ch=.012), .018, 'Y', (x, -D-.0195, grille), "PaintDark", .003, 2, holes=[rect(.40, .30)])]+[box(.40, .0025, .034, (x, -D-.011, grille-.128+.0285*i), "PaintDark", .0006, 1, rot=(-38, 0, 0)) for i in range(10)]+bolts([(x+a*.215, -D-.0195, grille+b*.165) for a in (-1, 1) for b in (-1, 1)], '-Y', .006)
    return ps, ((x, -.074, h/2), (W+.10, .148, h))
_G = {'1': 'bc', '2': 'abged', '3': 'abgcd'}
def glyphs(txt, h, x, y, z, mat="PaintDark", t=.0035):
    """Stencilled level mark (bridged strokes) lying on the plane y, centred on (x, z)."""
    w, s, c, g = .56, .165, .075, .035; S = {'a': [(0, 1-s), (w, 1-s), (w, 1-c), (w-c, 1), (c, 1), (0, 1-c)], 'd': [(0, c), (c, 0), (w-c, 0), (w, c), (w, s), (0, s)], 'g': [(g+.02, .5-s/2), (w-g, .5-s/2), (w-g, .5+s/2), (g+.02, .5+s/2)],
        'f': [(0, .5+g*.5), (s, .5+s/2+g), (s, 1-s-g), (0, 1-s-g)], 'b': [(w, .5+g*.5), (w, 1-s-g), (w-s, 1-s-g), (w-s, .5+s/2+g)], 'e': [(0, s+g), (s, s+g), (s, .5-s/2-g), (0, .5-g*.5)], 'c': [(w, s+g), (w, .5-g*.5), (w-s, .5-s/2-g), (w-s, s+g)]}
    ps = []; q = x-(len(txt)*(w+.18)-.18)*h/2
    for ch in txt:
        K = [[(.22, 0), (.22+s, 0), (.22+s, .47), (.22, .47)], [(.22, .53), (.22+s, .53), (.22+s, 1), (.22, 1), (.08, .86), (.08, .72), (.22, .80)]] if ch == '1' else [[(0, .535), (s, .535), (s, 1), (0, 1)], [(0, 0), (w, 0), (w, s), (s, s), (s, .465), (0, .465)]] if ch == 'L' else [S[k] for k in _G[ch]]
        ps += [poly([(a*h, b*h) for a, b in k], t, 'Y', (q, y-t, z-h/2), mat, 0, 1, slice=9, smooth=179) for k in K]; q += (w+.18)*h
    return ps
def level(txt, x, z, arrow=None, w=.62, h=.40):
    """Level plate: painted steel on four stand-offs, stencilled number, optional stair arrow (degrees, 0 = right)."""
    ps = [poly(rect(w, h, (x, z), ch=.022), .006, 'Y', (0, -.026, 0), "PaintAccent", .002, 2, slice=.06)]+[cyl(.012, .020, (x+a*(w/2-.035), 0, z+b*(h/2-.035)), '-Y', "SteelDark", .001, 12) for a in (-1, 1) for b in (-1, 1)]+bolts([(x+a*(w/2-.035), -.026, z+b*(h/2-.035)) for a in (-1, 1) for b in (-1, 1)], '-Y', .008)
    ps += glyphs(txt, h*.60, x-(.115 if arrow is not None else 0), -.026, z)
    if arrow is not None:
        q = poly([(-.085, -.018), (.010, -.018), (.010, -.062), (.085, 0), (.010, .062), (.010, .018), (-.085, .018)], .0035, 'Y', (0, 0, 0), "PaintDark", 0, 1, slice=9, smooth=179); q.rot(y=-arrow); ps.append(q.move(x+.175, -.0295, z))
    return ps
def switch(x, z, ztop):
    """Isolator in reach at the stair foot, fed by a conduit from the run above."""
    ps = pbox(x, z, 5, .19, .27, .094)+riser_conduit(x, z+.140, ztop)+[cyl(.030, .012, (x, -.094, z-.045), '-Y', "PlasticBlack", .002, 24), box(.018, .022, .066, (x, -.115, z-.045), "PaintRed", .004, 2)]+move(sign("w_electric", .062), x, -.0975, z+.070)
    return ps
def dress(base, *extra):
    """base = (parts, collision) of a wall; extras are part lists or (parts, collision box)."""
    ps, cols = base; ps = list(ps); cols = list(cols)
    for e in extra:
        if isinstance(e, tuple): ps += e[0]; cols.append(e[1])
        else: ps += e
    return ps, cols
DW, DH = 1.19, 2.73                                                            # half width / height of the hole around SM_Door_Frame
A = {
    "Wall600x320Door": lambda: wall(6.0, 3.2, [(-DW, DW, 0, DH)], conduit=(2.92, -2.9, 2.9), seedv=2), "Wall250x340Door": lambda: wall(2.5, 3.4, [(-DW, DW, 0, DH)], seedv=3),
    "Wall270x340": lambda: wall(2.7, 3.4, seedv=4), "Passage": lambda: passage(1.6, 2.4, 1.185, 2.5, 3.4),
    # --- stairwell A (z = 0 here is level 1, world -4.00): riser bundle on the south wall, landing beam all round, cable ladder and level plate on the end wall
    "StairN": lambda: dress(wall(7.5, 7.15, conduit=(6.30, -3.6, 3.6), seedv=5), ringbeam(-3.74, 3.74, 3.88), riser_conduit(1.15, 5.57, 6.26), pbox(1.15, 6.362, 2), switch(-3.20, 1.40, 3.62), level("L2", 2.75, 5.86)),
    "StairS": lambda: dress(wall(7.5, 7.15, [(1.25, 3.75, 0, 3.4)], seedv=6), riser(-1.42, 7.15, (3.88, .25), 5.30, (5.30,)), ringbeam(-3.74, 3.74, 3.88, [(-1.74, -1.10)]), move(sign("TO_PUMP", .72), -2.72, -.0035, 5.72), bolts([(-2.72+a*.335, -.0065, 5.72+b*.065) for a in (-1, 1) for b in (-1, 1)], '-Y', .006)),
    "Wall180x715": lambda: dress(wall(1.8, 7.15, seedv=7), cladder(.50, .42, 7.14, .30, 7), ringbeam(-.89, .89, 3.88, [(.30, .70)]), riser_conduit(0, 2.87, 3.66), level("L1", -.46, 1.52)),
    "Wall180x400": lambda: wall(1.8, 4.0, seedv=8),
    "Wall270x315": lambda: wall(2.7, 3.15, conduit=(2.5, -1.3, 1.3), seedv=9), "Wall250x315": lambda: dress(wall(2.5, 3.15, seedv=10), riser_conduit(0, 2.62, 3.15)),
    "HatchBack": lambda: dress(wall(2.5, 3.15, [(-.62, .62, 0, 2.12)], t=.12, seedv=11), ([box(.135, .462, 1.545, (-1.18, -.232, .7745), "Concrete", .007, slice=.2), box(.135, .462, 1.590, (-1.18, -.232, 2.3525), "Concrete", .007, slice=.2), box(.10, .44, 3.13, (-1.185, -.225, 1.57), "PaintDark", 0, slice=9), box(.012, .455, .16, (-1.105, -.2375, .08), "PaintDark", .003)]+bolts([(-1.099, -.12, .11), (-1.099, -.36, .11)], 'X', .008), ((-1.18, -.232, 1.575), (.135, .462, 3.15)))),   # return pier: closes the gap to the gate portal
    "Wall500x350Door": lambda: wall(5.0, 3.5, [(-DW, DW, 0, DH)], conduit=(3.02, -2.4, 2.4), seedv=12), "Wall250x350Door": lambda: wall(2.5, 3.5, [(-DW, DW, 0, DH)], seedv=13), "Wall250x370Door": lambda: wall(2.5, 3.7, [(-DW, DW, 0, DH)], seedv=14),
    # --- lab stair (z = 0 is level 2, landing at 4.50): air riser on the south wall, landing beam, level plates
    "LabStairN": lambda: dress(wall(11.65, 7.5, conduit=(4.9, -5.7, 5.7), seedv=15, broken=(.10, 2.90)), ringbeam(-5.81, 3.27, 4.36), riser_conduit(-.425, 3.02, 4.14), switch(-2.60, 1.40, 4.14), level("L3", -4.30, 1.72, 32, .74)),
    "LabStairS": lambda: dress(wall(11.65, 7.5, [(2.725, 5.825, 0, 3.15), (-4.575-DW, -4.575+DW, 4.5, 4.5+DH)], seedv=16), duct(-2.075, 7.5, (4.36, .26), 5.95, 1.95), ringbeam(-3.27, 5.81, 4.36, [(-2.43, -1.72)]), move(sign("TO_LAB", .72), 1.95, -.0035, 2.30), bolts([(1.95+a*.335, -.0065, 2.30+b*.065) for a in (-1, 1) for b in (-1, 1)], '-Y', .006)),
    "Wall180x750": lambda: dress(wall(1.8, 7.5, seedv=17), riser_conduit(-.24, 7.12, 7.5), level("L3", .42, 6.20)),
    "Wall180x435": lambda: dress(wall(1.8, 4.35, kerb=False, seedv=18), ringbeam(-.89, .89, .24), ringbeam(-.89, .89, 1.21), level("L2", 0, 1.83, -90, .74)), "Wall756x315Door": lambda: wall(7.56, 3.15, [(-2.18-DW, -2.18+DW, 0, DH)], conduit=(2.86, -3.6, 3.6), seedv=19), "Wall310x315": lambda: wall(3.1, 3.15, seedv=20), "Wall576x315": lambda: wall(5.76, 3.15, conduit=(2.86, -2.7, 2.7), seedv=21),
    "Floor750x175": lambda: slab(7.5, 1.75), "Floor250x446": lambda: slab(2.5, 4.46, plate_=True), "Floor310x756": lambda: slab(3.1, 7.56), "Floor855x180": lambda: slab(8.55, 1.8),
    "Ceil750x180": lambda: ceil(7.5, 1.8), "Ceil250x446": lambda: ceil(2.5, 4.46), "Ceil310x756": lambda: ceil(3.1, 7.56), "Ceil1165x180": lambda: ceil(11.65, 1.8),
    "DoorInfill": lambda: infill(3.9, 3.35, 2.36, 2.72), "Post382": lambda: post(3.82), "Post432": lambda: post(4.32), "Water": lambda: ([cyl(4.75, .05, (0, 0, -.05), 'Z', "Epoxy", 0, 96)], None),
}
want = sys.argv[sys.argv.index("--")+1:] if "--" in sys.argv else []
for n, f in A.items():
    if want and n not in want: continue
    ps, col = f(); ob = export("SM_Shell_"+n, ps, col, ao=True)
    V = {"StairS": ((-3.4, -4.2, 6.1), (-.9, 0, 4.0)), "StairN": ((-2.5, -4.6, 5.6), (.6, 0, 3.6)), "Wall180x715": ((-.7, -3.2, 2.2), (.1, 0, 2.3)), "LabStairS": ((0, -4.2, 5.6), (-2.0, 0, 3.9)), "LabStairN": ((.55, -1.15, 5.15), (.18, 0, 4.92)), "Wall180x435": ((.9, -3.4, 2.4), (0, 0, 1.7)), "Wall180x750": ((-.6, -2.6, 6.2), (.1, 0, 6.3)), "HatchBack": ((1.2, -2.8, 1.65), (-.6, 0, 1.4)),
         "Passage": ((-1.6, -3.2, 1.7), (0, 0, 1.5)), "Wall500x350Door": ((-2, -4.6, 1.7), (0, 0, 1.6)), "Post382": ((-2, -3.4, 1.8), (0, 0, 1.8))}.get(n)
    if V: shot(f"shell_{n}", *V, [ob], res=(1100, 800), samples=32, fov=75)
    bpy.data.objects.remove(ob)
