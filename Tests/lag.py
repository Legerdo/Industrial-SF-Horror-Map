"""How many frames the picture needs to follow a lamp that goes dark in one frame (route written by routes.lag). usage: python Tests/lag.py <run>
Per view and set-up, over all pixels that the lamp changes: frames until 50 / 90 % of the change has arrived (median pixel and slowest tenth), the part still missing after 6 frames, and the frame noise in the settled picture."""
import glob, os, re, sys, numpy as np, cv2
from concurrent.futures import ThreadPoolExecutor
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+"/Game/Saved/BWTest/"+sys.argv[1]+"/"
def load(f): return cv2.GaussianBlur(cv2.resize(cv2.cvtColor(cv2.imdecode(np.fromfile(f, np.uint8), 1), cv2.COLOR_BGR2GRAY), None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA).astype(np.float32), (0, 0), 1.5)
def seq(k): return np.stack([load(f) for f in sorted(glob.glob(B+k+"_[0-9][0-9][0-9].png"))])
def one(k):
    on, off, dark = (seq(f"{k}_{t}") for t in ("on", "off", "dark")); a, b = on.mean(0), dark.mean(0); m = np.abs(a-b) > 6; r = np.clip((off-b)[:, m]/(a-b)[m], -.5, 1.5)
    t = lambda q: np.where((r > 1-q).any(0), len(r)-np.argmax((r > 1-q)[::-1], 0), 0); h, n = t(.5), t(.9)
    return k, m.mean()*100, np.median(h), np.percentile(h, 90), np.median(n), np.percentile(n, 90), r[6].mean()*100, r[14].mean()*100, on.std(0).mean(), dark.std(0).mean()
ks = sorted({re.sub(r"_on_\d+\.png$", "", os.path.basename(f)) for f in glob.glob(B+"*_on_000.png")})
print(f"{'view_setup':28s} lit%  50%:med  p90   90%:med  p90   left@6  left@14  noise on/dark")
with ThreadPoolExecutor(6) as p:
    for v in p.map(one, ks): print("{:28s}{:5.0f}{:9.0f}{:5.0f}{:10.0f}{:5.0f}{:8.0f}%{:8.0f}%{:8.2f}{:6.2f}".format(*v))
