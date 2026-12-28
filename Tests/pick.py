"""What is at a pixel? Casts a ray through a picture taken by Tests/snap.py or a views route against the placed triangles (Game/Saved/zf).
usage: python Tests/pick.py x,y,z(floor),yaw,pitch px,py [px,py ...] [--fov 82]   (metres, 2560x1440 pixels) -> the three nearest surfaces: actor, mesh, material, distance, point"""
import json, os, sys, numpy as np
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); Z = R+"/Game/Saved/zf/"; a = sys.argv[1:]; fov = 82.
if "--fov" in a: i = a.index("--fov"); fov = float(a[i+1]); del a[i:i+2]
x, y, z, yaw, pit = map(float, a[0].split(",")); O = np.array([x, y, z+1.62])*100; cy, sy, cp, sp = *(f(np.radians(yaw)) for f in (np.cos, np.sin)), *(f(np.radians(pit)) for f in (np.cos, np.sin))
F = np.array([cy*cp, sy*cp, sp]); Rg = np.array([-sy, cy, 0]); U = np.cross(F, Rg); U = U if U[2] > 0 else -U; t = np.tan(np.radians(fov/2)); L = {}; PL = json.load(open(Z+"placements.json"))
for q in a[1:]:
    px, py = map(float, q.split(",")); d = F+Rg*(px/1280-1)*t-U*(py/720-1)*t*9/16; d /= np.linalg.norm(d); H = []
    for p in PL:
        n = p["mesh"]; f = Z+n+".npz"
        if not os.path.exists(f): continue
        if n not in L: k = np.load(f); L[n] = (k["tri"], k["mat"], k["names"], k["tri"].min((0, 1)), k["tri"].max((0, 1)))
        T, M, N, lo, hi = L[n]; m = np.array(p["m"]); I = np.linalg.inv(m[:, :3]); o = I@(O-m[:, 3]); e = I@d
        with np.errstate(all="ignore"): t1, t2 = (lo-1-o)/e, (hi+1-o)/e
        if np.nanmax(np.minimum(t1, t2)) > np.nanmin(np.maximum(t1, t2)) or np.nanmin(np.maximum(t1, t2)) < 0: continue
        A = T[:, 0]; E1 = T[:, 1]-A; E2 = T[:, 2]-A; P = np.cross(np.broadcast_to(e, E2.shape), E2); D = (E1*P).sum(1)
        with np.errstate(all="ignore"): S = o-A; u = (S*P).sum(1)/D; Q = np.cross(S, E1); v = (Q*e).sum(1)/D; h = (E2*Q).sum(1)/D; g = (u >= 0) & (v >= 0) & (u+v <= 1) & (h > 5)
        for i in np.where(g)[0]: H.append((h[i], p["actor"], str(N[M[i]])))
    print(q, "->", *[f"{b} [{c}] {h/100:.2f} m at {np.round((O+d*h)/100, 2)}" for h, b, c in sorted(H)[:3]], sep="\n   ")
