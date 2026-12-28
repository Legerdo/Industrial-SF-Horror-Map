"""Measures frame-to-frame instability in bursts written by the stability route. usage: python Tests/flicker.py <run> [--maps] ; python Tests/flicker.py --compare runA runB
Per burst: mean and share of pixels whose brightness alternates (second difference in time, RMS) by more than 3/255; moving bursts are aligned with optical flow first."""
import cv2, glob, json, os, sys, numpy as np
from concurrent.futures import ThreadPoolExecutor
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); B = R+"/Game/Saved/BWTest/"
def load(f): return cv2.cvtColor(cv2.imdecode(np.fromfile(f, np.uint8), cv2.IMREAD_COLOR), cv2.COLOR_BGR2GRAY)
def burst(a):
    run, k, maps = a; F = [load(f) for f in sorted(glob.glob(f"{B}{run}/{k}_[0-9][0-9][0-9].png"))]; X = [f.astype(np.float32) for f in F]
    if k.endswith("move"):
        d = cv2.DISOpticalFlow_create(cv2.DISOPTICAL_FLOW_PRESET_FAST); h, w = F[0].shape; gx, gy = np.meshgrid(np.arange(w, dtype=np.float32), np.arange(h, dtype=np.float32)); m = len(F)//2; Y = []
        for i in range(max(0, m-3), min(len(F), m+4)): fl = d.calc(F[m], F[i], None) if i != m else np.zeros((h, w, 2), np.float32); Y.append(cv2.remap(X[i], gx+fl[..., 0], gy+fl[..., 1], cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE))
        X = Y
    X = np.stack(X); s = np.sqrt(np.mean((X[2:]-2*X[1:-1]+X[:-2])**2, 0)/6); slow = X.std(0); e = int(.04*s.shape[1]); s = s[e:-e, e:-e]; slow = slow[e:-e, e:-e]
    if maps: im = cv2.applyColorMap(np.clip(s*20, 0, 255).astype(np.uint8), cv2.COLORMAP_INFERNO); o = cv2.cvtColor(F[0], cv2.COLOR_GRAY2BGR)[e:-e, e:-e]; cv2.imencode(".jpg", np.hstack([cv2.resize(o, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA), cv2.resize(im, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA)]))[1].tofile(f"{B}{run}/map_{k}.jpg")
    return k, dict(mean=float(s.mean()), p99=float(np.percentile(s, 99)), bad=float((s > 3).mean()*100), slow=float(slow.mean()))
def run(r, maps=False):
    ks = sorted({os.path.basename(f)[:-8] for f in glob.glob(B+r+"/*_[0-9][0-9][0-9].png")})
    with ThreadPoolExecutor(6) as p: D = dict(p.map(burst, [(r, k, maps) for k in ks]))
    json.dump(D, open(f"{B}{r}/flicker.json", "w"), indent=1); return D
if __name__ == "__main__":
    a = [x for x in sys.argv[1:] if x[0] != "-"]; D = {r: run(r, "--maps" in sys.argv) for r in a}; ks = sorted(set().union(*D.values()))
    print(f"{'':26s}"+"".join(f"{r[:24]:>26s}" for r in a)+"\n"+f"{'burst':26s}"+"   mean   p99  bad%  slow"*len(a))
    for k in ks: print(f"{k:26s}"+"".join("  {mean:5.2f} {p99:5.1f} {bad:5.2f} {slow:5.2f} ".format(**D[r][k]) if k in D[r] else " "*26 for r in a))
    for t in ("still", "move"): print(f"{'ALL '+t:26s}"+"".join("  {:5.2f} {:5.1f} {:5.2f} {:5.2f} ".format(*[np.mean([v[q] for k, v in D[r].items() if k.endswith(t)]) for q in ("mean", "p99", "bad", "slow")]) for r in a))
