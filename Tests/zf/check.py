"""Finds coplanar faces that look the same way and overlap (z-fighting) in the placed level. Works in 4 m tiles on several processes.
Input: Game/Saved/zf/*.npz (Tests/zf/tris.py) and placements.json (Tools/ue/placements.py). Writes Game/Saved/zf/report.json.
usage: python Tests/zf/check.py [--tol 0.12] [--min 6]   tol: plane distance in cm, min: smallest overlap area in cm2 that is reported
Exit code 0 only when nothing visible is left."""
import argparse, json, os, sys, time, numpy as np
from multiprocessing import Pool
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); Z = R+"/Game/Saved/zf"; TILE = 400.; AMIN = 1.5
LIB = {}; PL = None; BB = None
def lib(n):
    if n not in LIB:
        f = np.load(f"{Z}/{n}.npz"); t = f["tri"]; a = np.linalg.norm(np.cross(t[:, 1]-t[:, 0], t[:, 2]-t[:, 0]), axis=1)/2; k = a > AMIN*.5; t = t[k]; LIB[n] = (t.astype(np.float32), f["mat"][k], [str(x).split(".")[0] for x in f["names"]], t.min((0, 1)) if len(t) else np.zeros(3), t.max((0, 1)) if len(t) else np.zeros(3))
        if len(LIB) > 45: LIB.pop(next(iter(LIB)))
    return LIB[n]
EYE = None
def init():
    global PL, EYE; PL = json.load(open(Z+"/placements.json")); E = []
    for r in ("main", "views", "perf"):                                         # eye points: everywhere the test player walks or looks from, 0.8 m to both sides
        q = [s for s in json.load(open(f"{R}/Tests/route_{r}.json", encoding="utf-8")) if s["op"] in ("move", "place") and "p" in s]
        for a, b in zip(q, q[1:]+q[-1:]):
            A, B = np.array(a["p"], float)*100, np.array(b["p"], float)*100; n = max(1, int(np.linalg.norm(B-A)/120)) if b["op"] == "move" else 1; d = B-A; side = np.array([-d[1], d[0], 0])/(np.linalg.norm(d[:2])+1e-6)*80
            E += [A+(B-A)*k/n+o for k in range(n) for o in (0, side, -side)]
    E = np.array(E); EYE = np.unique(np.round(E/40), axis=0)*40+[0, 0, 162]
def tile(job):
    (tx, ty), idx, tol = job; t0 = np.array([tx*TILE, ty*TILE]); t1 = t0+TILE; T, I, Mt = [], [], []; MI = {}
    for i in idx:
        p = PL[i]; tri, mat, nm, _, _ = lib(p["mesh"]); m = np.array(p["m"]); w = (tri.reshape(-1, 3)@m[:, :3].T+m[:, 3]).reshape(-1, 3, 3)
        if np.linalg.det(m[:, :3]) < 0: w = w[:, [0, 2, 1]]
        k = ((w[..., :2].max(1) > t0-46) & (w[..., :2].min(1) < t1+46)).all(1); w = w[k]
        if not len(w): continue
        ids = np.array([MI.setdefault(n, len(MI)) for n in nm]); T.append(w); I.append(np.full(len(w), i)); Mt.append(ids[mat[k]])
    if not T: return [], 0
    T = np.concatenate(T); I = np.concatenate(I); Mt = np.concatenate(Mt); MN = list(MI); c = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); L = np.linalg.norm(c, axis=1); k = L/2 > AMIN; T, I, Mt, c, L = T[k], I[k], Mt[k], c[k], L[k]; A = L/2; N = c/L[:, None]; r = np.arange(len(T)); D = (N*T[:, 0]).sum(1)
    ax = np.abs(N).argmax(1); U = np.where(ax == 0, 1, 0); W = np.where(ax == 2, 1, 2); C, Dz = 8., 2.; tri3 = np.arange(3); rn = r[:, None]
    P2 = np.stack([T[rn, tri3, U[:, None]], T[rn, tri3, W[:, None]]], -1); clip = lambda v, a: v          # cells are clipped to the tile below
    lo = np.floor(P2.min(1)/C).astype(np.int64); hi = np.floor(P2.max(1)/C).astype(np.int64)
    for q, a in ((0, U), (1, W)):
        for w in (0, 1): g = a == w; lo[g, q] = np.maximum(lo[g, q], int(t0[w]//C)); hi[g, q] = np.minimum(hi[g, q], int(t1[w]//C)+1)
    n2 = np.maximum(hi-lo+1, 0); cnt = n2[:, 0]*n2[:, 1]; ow = np.repeat(r, cnt); q = np.arange(cnt.sum())-np.repeat(np.cumsum(cnt)-cnt, cnt); cx = lo[ow, 0]+q % np.maximum(n2[ow, 0], 1); cy = lo[ow, 1]+q//np.maximum(n2[ow, 0], 1)
    # plane height at the cell centre, widened by the slope inside the cell
    na = N[ow, ax[ow]]; nu = N[ow, U[ow]]; nw = N[ow, W[ow]]; hz = (D[ow]-nu*(cx+.5)*C-nw*(cy+.5)*C)/na; sl = (np.abs(nu/na)+np.abs(nw/na))*C/2+.2; z0 = np.floor((hz-sl)/Dz).astype(np.int64); sp = np.minimum(np.floor((hz+sl)/Dz).astype(np.int64)-z0+1, 12); o2 = np.repeat(np.arange(len(ow)), sp); zq = np.arange(sp.sum())-np.repeat(np.cumsum(sp)-sp, sp); tr = ow[o2]
    key_ = lambda a, s, x, y, z: ((a*2+(s > 0)).astype(np.int64) << 57) ^ ((x+4096) << 40) ^ ((y+4096) << 22) ^ (z+20000); key = key_(ax[tr], N[tr, ax[tr]], cx[o2], cy[o2], z0[o2]+zq); od = np.argsort(key); key = key[od]; tr = tr[od]
    rng = np.random.default_rng(1); ns = np.maximum(1, np.round(A/40).astype(int)); S = np.repeat(r, ns); u = rng.random((len(S), 2)); f = u.sum(1) > 1; u[f] = 1-u[f]; u[ns[S] == 1] = 1/3; u = u*.94+.02; Sp = T[S, 0]+u[:, :1]*(T[S, 1]-T[S, 0])+u[:, 1:]*(T[S, 2]-T[S, 0]); Sw = (A/ns)[S]
    g = ((Sp[:, :2] >= t0) & (Sp[:, :2] < t1)).all(1); S, Sp, Sw = S[g], Sp[g], Sw[g]; rs = np.arange(len(S)); sk = key_(ax[S], N[S, ax[S]], np.floor(Sp[rs, U[S]]/C).astype(np.int64), np.floor(Sp[rs, W[S]]/C).astype(np.int64), np.floor(Sp[rs, ax[S]]/Dz).astype(np.int64)); l = np.searchsorted(key, sk, "left"); h = np.searchsorted(key, sk, "right"); hs, ht, hg = [], [], []; n_all = h-l; cum = np.cumsum(n_all); cuts = np.searchsorted(cum, np.arange(0, cum[-1] if len(cum) else 0, 3_000_000)); cuts = np.unique(np.append(cuts, len(S)))
    for b, e_ in zip(cuts[:-1], cuts[1:]):
        n = n_all[b:e_]; s = np.repeat(np.arange(b, e_), n); k = tr[np.repeat(l[b:e_], n)+np.arange(n.sum())-np.repeat(np.cumsum(n)-n, n)]; g = k != S[s]; s, k = s[g], k[g]; dist = (N[k]*Sp[s]).sum(1)-D[k]; g = (np.abs(dist) < tol) & ((N[k]*N[S[s]]).sum(1) > .9996); s, k, dist = s[g], k[g], dist[g]
        v0, e1, e2 = T[k, 0], T[k, 1]-T[k, 0], T[k, 2]-T[k, 0]; d = Sp[s]-v0; a11 = (e1*e1).sum(1); a12 = (e1*e2).sum(1); a22 = (e2*e2).sum(1); b1 = (d*e1).sum(1); b2 = (d*e2).sum(1); q = a11*a22-a12*a12; x = (a22*b1-a12*b2)/q; y = (a11*b2-a12*b1)/q; g = (x > .004) & (y > .004) & (x+y < .996); hs.append(s[g]); ht.append(k[g]); hg.append(dist[g])
    if not hs: return [], len(T)
    hs, ht, hg = map(np.concatenate, (hs, ht, hg))
    if not len(hs): return [], len(T)
    ka = I[S[hs]]*1000+Mt[S[hs]]; kb = I[ht]*1000+Mt[ht]; pair = np.stack([np.minimum(ka, kb), np.maximum(ka, kb)], 1); uq, inv = np.unique(pair, axis=0, return_inverse=True); inv = inv.ravel(); b0, b1_ = T.min(1), T.max(1); out = []
    for j, (x, y) in enumerate(uq):
        g = inv == j; s = np.unique(hs[g]); area = Sw[s].sum()/2
        if area < 1: continue
        pk = s[rng.permutation(len(s))[:6]]; pts, nr = Sp[pk], N[S[pk]]; c0, c1 = pts.min(0)-46, pts.max(0)+46; kk = np.nonzero(((b1_ > c0) & (b0 < c1)).all(1))[0]; v0, e1, e2 = T[kk, 0], T[kk, 1]-T[kk, 0], T[kk, 2]-T[kk, 0]; ok = 0
        for p, n in zip(pts, nr):                                             # seen from an eye point within 16 m, nothing in the first 45 cm in between
            d = EYE-p; L_ = np.linalg.norm(d, axis=1); d = d/L_[:, None]; ge = (L_ < 1600) & (L_ > 20) & (d@n > .03); d = d[ge][np.argsort(L_[ge])[::max(1, ge.sum()//24)]][:24]; free = False
            for d in d:
                h_ = np.cross(d, e2); det = (e1*h_).sum(1); det = np.where(np.abs(det) < 1e-9, 1e-9, det); s_ = p+n*.35-v0; u_ = (s_*h_).sum(1)/det; q_ = np.cross(s_, e1); v_ = (q_@d)/det; t_ = (e2*q_).sum(1)/det
                if not ((u_ >= 0) & (v_ >= 0) & (u_+v_ <= 1) & (t_ > 0) & (t_ < 45)).any(): free = True; break
            ok += free
        ctr = Sp[s].mean(0); A_, B_ = PL[x//1000], PL[y//1000]; out.append(dict(area=float(area), visible=ok/len(pts), a=A_["mesh"], b=B_["mesh"], ma=MN[x % 1000], mb=MN[y % 1000], actor_a=A_["actor"], actor_b=B_["actor"], same=bool(x//1000 == y//1000), at=[round(float(v)/100, 3) for v in ctr], n=[round(float(v), 2) for v in nr[0]], gap_mm=round(float(np.median(np.abs(hg[g])))*10, 2), above=round(float(np.median(np.where(ka[g] == x, hg[g], -hg[g])))*10, 2), local=np.round(np.linalg.inv(np.vstack([np.array(A_["m"]), [0, 0, 0, 1]]))@np.append(ctr, 1), 1)[:3].tolist()))
    return out, len(T)
if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--tol", type=float, default=.12); a.add_argument("--min", type=float, default=6); a.add_argument("--show", type=int, default=70); a.add_argument("--jobs", type=int, default=5); a.add_argument("--only"); o = a.parse_args(); t0 = time.time(); init(); tiles = {}
    for i, p in enumerate(PL):
        if p["mesh"].startswith("Growth"): continue
        *_, b0, b1 = lib(p["mesh"]); m = np.array(p["m"]); c = np.array([[b0[0], b1[0]][q & 1]*m[:, 0]+[b0[1], b1[1]][q >> 1 & 1]*m[:, 1]+[b0[2], b1[2]][q >> 2]*m[:, 2]+m[:, 3] for q in range(8)]); x0, y0 = np.floor((c.min(0)[:2]-46)/TILE).astype(int); x1, y1 = np.floor((c.max(0)[:2]+46)/TILE).astype(int)
        [tiles.setdefault((x, y), []).append(i) for x in range(x0, x1+1) for y in range(y0, y1+1)]
    LIB.clear(); jobs = sorted(((k, v, o.tol) for k, v in tiles.items()), key=lambda j: -len(j[1])); jobs = jobs[:int(o.only)] if o.only else jobs
    with Pool(o.jobs, init) as pool: res = pool.map(tile, jobs, chunksize=1)
    M = {}
    for e in (e for r in res for e in r[0]):                                    # the same pair can lie in several tiles
        k = (e["actor_a"], e["ma"], e["actor_b"], e["mb"], tuple(e["n"]), round(sum(p*q for p, q in zip(e["at"], e["n"])), 2)); q = M.get(k)
        if q: q["visible"] = max(q["visible"], e["visible"]); q["area"] += e["area"]
        else: M[k] = e
    OUT = sorted((e for e in M.values() if e["area"] >= o.min), key=lambda e: -e["area"]*e["visible"]); json.dump(OUT, open(Z+"/report.json", "w"), indent=0); vis = [e for e in OUT if e["visible"] > 0]; F = {}
    for e in vis: F.setdefault((e["a"], e["ma"], e["b"], e["mb"], e["same"]), []).append(e)
    print(f"{len(PL)} meshes, {len(jobs)} tiles, {len(OUT)} overlaps over {o.min} cm2, {len(vis)} visible, {len(F)} kinds, {sum(e['area'] for e in vis)/1e4:.2f} m2, {time.time()-t0:.0f}s")
    for k, v in sorted(F.items(), key=lambda q: -sum(e["area"]*e["visible"] for e in q[1]))[:o.show]: e = v[0]; print(f"{len(v):3d}x {sum(q['area'] for q in v):7.0f}cm2 {'SELF ' if k[4] else 'PAIR '}{k[0]}[{k[1]}] / {k[2]}[{k[3]}]  gap {e['gap_mm']}mm vis {e['visible']:.1f} at {e['at']} n{e['n']} local {e['local']}")
    sys.exit(1 if vis else 0)
