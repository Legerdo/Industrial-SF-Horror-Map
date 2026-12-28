"""Shows where faces of one mesh still overlap. usage: python Tests/zf/self.py <mesh without SM_> [...]"""
import os, sys, numpy as np
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); sys.path.insert(0, R+"/Art/lib"); import coplanar as C
for m in sys.argv[1:]:
    z = np.load(f"{R}/Game/Saved/zf/{m}.npz"); T = z["tri"].astype(float)/100; N = z["names"][z["mat"]]; A, Nn = C._geo(T.reshape(-1, 3), np.arange(len(T)*3).reshape(-1, 3))[1:]
    rng = np.random.default_rng(1); S, P = C.samples(T, A, rng, .0008, 200); part = C.loose(np.unique((T.reshape(-1, 3)*2e4).round().astype(int), axis=0, return_inverse=True)[1].reshape(-1, 3), len(T)*3); w = A[S] > 2e-5; S, P = S[w], P[w]
    s, g, h = C.hits(T, A, Nn, np.arange(len(T)), S, P, .0009, .0009); sh = (np.abs(T[g][:, :, None]-T[S[s]][:, None]).sum(-1) < 1e-5).any((1, 2)); s, g, h = s[~sh], g[~sh], h[~sh]; print(m, "samples", len(s), "of", len(S))
    B = {}
    for i in range(len(s)):
        k = (N[S[s[i]]], N[g[i]], tuple(Nn[g[i]].round(1)+0.), bool(part[S[s[i]]] == part[g[i]]), tuple((P[s[i]]*4).round()/4)); B.setdefault(k, []).append((P[s[i]], h[i]))
    for k, v in sorted(B.items(), key=lambda q: -len(q[1]))[:8]: p = np.array([q[0] for q in v]); print("  ", len(v), k[:4], "box", p.min(0).round(3), p.max(0).round(3), "gap mm", np.abs([q[1] for q in v]).mean().round(5)*1000)
