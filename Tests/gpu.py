"""Reads the GPU breakdowns a route wrote with ProfileGPU. usage: python Tests/gpu.py <run> [min ms] [max depth]
One column per profiled view, inclusive milliseconds of the graphics queue (and compute queue)."""
import os, re, sys, collections
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+"/Game/Saved/BWTest/"; lim = float(sys.argv[2]) if len(sys.argv) > 2 else .3; deep = int(sys.argv[3]) if len(sys.argv) > 3 else 6
P = []; order = []; zone = "?"; q = None
for l in open(B+sys.argv[1]+"/game.log", encoding="utf-8", errors="replace"):
    if m := re.search(r"BW ok step \d+ zone (\S+)", l): zone = m[1]
    if m := re.search(r"LogRHI: Display: (\w+) pipeline (\d) - GPU", l):
        q = m[1]; path = []
        if not P or P[-1][0] != zone: P.append((zone, collections.Counter()))
        continue
    if q in ("Graphics", "Compute") and "┃" in l and "ms ┃" in l:
        c = l.rstrip("\n").split("┃"); t = re.findall(r"([\d.]+) ms", c[2]); n = c[3]
        if not t or not n.strip(" ┊│"): continue
        ind = len(n)-len(n.lstrip(" ┊│├└─┆")); name = re.sub(r"\d+", "#", n.strip(" ┊│├└─┆"))[:70]
        while path and path[-1][0] >= ind: path.pop()
        path.append((ind, name)); k = (q[0],)+tuple(p[1] for p in path)
        if k not in order: order.append(k)
        P[-1][1][k] += float(t[-1])
print(" "*74+"".join(f"{z:>9s}" for z, _ in P))
for k in order:
    v = [c[k] for _, c in P]
    if max(v) >= lim and len(k)-1 <= deep: print(f"{k[0]} {'  '*(len(k)-2)+k[-1]:72s}"[:74]+"".join(f"{x:9.2f}" for x in v))
