"""Keeps the parts of one mesh from sharing planes: such faces flicker against each other (z-fighting), and thin layers
break through each other once Nanite simplifies them. Pure numpy; units are metres.
  declash(V, F, part) -> (moved vertices, mask of triangles to keep, statistics)"""
import numpy as np
GAP = .0025                                                                     # layers that lie closer than this are pushed apart to this distance
def _geo(V, F): T = V[F]; c = np.cross(T[:, 1]-T[:, 0], T[:, 2]-T[:, 0]); L = np.linalg.norm(c, axis=1); return T, L/2, c/np.maximum(L, 1e-14)[:, None]
def _expand(n): return np.repeat(np.arange(len(n)), n), np.arange(n.sum())-np.repeat(np.cumsum(n)-n, n)
def hits(T, A, N, part, S, P, up, down, cell=.06, dz=.01, amin=2e-6):
    """Triangles of other parts that lie over sample points P (of triangles S), same facing. Returns sample index, triangle, height of that triangle above the sample."""
    r = np.nonzero(A > amin)[0]; ax = np.abs(N).argmax(1); U = np.where(ax == 0, 1, 0); W = np.where(ax == 2, 1, 2); D = (N*T[:, 0]).sum(1); t3 = np.arange(3); k = r[:, None]
    p2 = np.stack([T[k, t3, U[r][:, None]], T[k, t3, W[r][:, None]]], -1); lo = np.floor(p2.min(1)/cell).astype(np.int64); hi = np.floor(p2.max(1)/cell).astype(np.int64); n2 = hi-lo+1; o, q = _expand(n2[:, 0]*n2[:, 1]); cx = lo[o, 0]+q % n2[o, 0]; cy = lo[o, 1]+q//n2[o, 0]; f = r[o]
    na = N[f, ax[f]]; nu, nw = N[f, U[f]], N[f, W[f]]; h = (D[f]-nu*(cx+.5)*cell-nw*(cy+.5)*cell)/na; sl = (np.abs(nu/na)+np.abs(nw/na))*cell/2+max(up, down)*1.8; z0 = np.floor((h-sl)/dz).astype(np.int64); o2, zq = _expand(np.floor((h+sl)/dz).astype(np.int64)-z0+1); f = f[o2]
    key = lambda a, s, x, y, z: ((a*2+(s > 0)).astype(np.int64) << 58) ^ ((x+4096) << 42) ^ ((y+4096) << 26) ^ (z+8192); K = key(ax[f], N[f, ax[f]], cx[o2], cy[o2], z0[o2]+zq); od = np.argsort(K); K = K[od]; f = f[od]; i = np.arange(len(S))
    sk = key(ax[S], N[S, ax[S]], np.floor(P[i, U[S]]/cell).astype(np.int64), np.floor(P[i, W[S]]/cell).astype(np.int64), np.floor(P[i, ax[S]]/dz).astype(np.int64)); l = np.searchsorted(K, sk, "left"); n = np.searchsorted(K, sk, "right")-l; cs = np.cumsum(n); out = []
    cuts = np.unique(np.append(np.searchsorted(cs, np.arange(0, cs[-1]+1 if len(cs) else 0, 2_000_000)), len(S)))
    for b, e in zip(np.append(0, cuts[:-1]), cuts):
        if e <= b: continue
        s, q = _expand(n[b:e]); s = s+b; g = f[l[s]+q]; w = part[g] != part[S[s]]; s, g = s[w], g[w]; ht = D[g]-(N[g]*P[s]).sum(1); w = (ht < up) & (ht > -down) & ((N[g]*N[S[s]]).sum(1) > .9994); s, g, ht = s[w], g[w], ht[w]
        v0, e1, e2 = T[g, 0], T[g, 1]-T[g, 0], T[g, 2]-T[g, 0]; d = P[s]-v0; a11 = (e1*e1).sum(1); a12 = (e1*e2).sum(1); a22 = (e2*e2).sum(1); b1 = (d*e1).sum(1); b2 = (d*e2).sum(1); q = np.maximum(a11*a22-a12*a12, 1e-24); x = (a22*b1-a12*b2)/q; y = (a11*b2-a12*b1)/q; w = (x > -1e-3) & (y > -1e-3) & (x+y < 1.001); out.append((s[w], g[w], ht[w]))
    return tuple(np.concatenate(z) for z in zip(*out)) if out else (np.zeros(0, int),)*2+(np.zeros(0),)
def samples(T, A, rng, per=.0025, nmax=160):
    n = np.clip(np.ceil(A/per).astype(int), 1, nmax); S, _ = _expand(n); u = rng.random((len(S), 2)); f = u.sum(1) > 1; u[f] = 1-u[f]; u = u*.96+.0133
    c = np.array([[.02, .02], [.96, .02], [.02, .96], [.49, .02], [.02, .49], [.49, .49], [1/3, 1/3]]); S = np.concatenate([S, np.repeat(np.arange(len(T)), 7)]); u = np.concatenate([u, np.tile(c, (len(T), 1))]); return S, T[S, 0]+u[:, :1]*(T[S, 1]-T[S, 0])+u[:, 1:]*(T[S, 2]-T[S, 0])
def loose(F, n):
    """Number of the connected piece (shared vertices) every triangle belongs to."""
    L = np.arange(n)
    while True:
        m = L[F].min(1); K = L.copy()
        for c in range(3): np.minimum.at(K, F[:, c], m); np.minimum.at(K, L[F[:, c]], m)
        K = K[K]
        if (K == L).all(): break
        L = K
    return np.unique(L[F[:, 0]], return_inverse=True)[1]
def declash(V, F, part, solid=None, passes=4):
    """part: part number per triangle (parts share no vertices). solid: triangles that hide what is behind them (default all)."""
    V = V.astype(np.float64).copy(); rng = np.random.default_rng(3); solid = np.ones(len(F), bool) if solid is None else solid; moved = 0; vp = np.zeros(len(V), int); vp[F[:, 0]] = vp[F[:, 1]] = vp[F[:, 2]] = part; size = np.bincount(part, _geo(V, F)[1], part.max()+1)
    for it in range(passes):
        T, A, N = _geo(V, F); S, P = samples(T, A, rng); w = A[S] > 3e-6; S, P = S[w], P[w]; s, g, h = hits(T, A, N, part, S, P, GAP*.92, GAP*.92)
        if not len(s): break
        # who is on top: the higher layer; for the same plane the part with the smaller face on it
        t = S[s]; same = np.abs(h) < 2.5e-4; a, b = part[t], part[g]; top_g = np.where(same, (size[b] < size[a]) | ((size[b] == size[a]) & (b > a)), h > 0); up = np.where(top_g, g, t); need = GAP-np.abs(h); face = np.zeros(len(F)); np.maximum.at(face, up, need); k = np.nonzero(face > 1e-5)[0]
        # push every flagged triangle outwards along its normal: per vertex the smallest move that satisfies all its flagged faces
        M = np.zeros((len(V), 3, 3)); B = np.zeros((len(V), 3))
        for c in range(3): v = F[k, c]; n = N[k]; ww = A[k][:, None]; np.add.at(M, v, n[:, :, None]*n[:, None, :]*ww[..., None]); np.add.at(B, v, n*face[k][:, None]*ww)
        q = np.unique(F[k]); m = M[q]/np.maximum(np.trace(M[q], axis1=1, axis2=2), 1e-20)[:, None, None]; bb = B[q]/np.maximum(np.trace(M[q], axis1=1, axis2=2), 1e-20)[:, None]; d = np.einsum("nij,nj->ni", np.linalg.pinv(m, rcond=.03), bb); L = np.linalg.norm(d, axis=1); d *= np.minimum(1, GAP*1.6/np.maximum(L, 1e-9))[:, None]; V[q] += d; moved += len(k)
    T, A, N = _geo(V, F); S, P = samples(T, A, rng, .0008, 400); s, g, h = hits(T, A, N, part, S, P, GAP*2.2, 1e-4); w = solid[g] & (h > GAP*.3); cov = np.zeros(len(S), bool); cov[s[w]] = True; keep = np.bincount(S, ~cov, len(F)) > 0
    s, g, h = hits(T[keep], A[keep], N[keep], part[keep], *(lambda x: (x[0][A[keep][x[0]] > 3e-5], x[1][A[keep][x[0]] > 3e-5]))(samples(T[keep], A[keep], rng, .004, 40)), GAP*.4, GAP*.4)
    return V, keep, dict(moved=moved, hidden=int((~keep).sum()), left=len(s))
