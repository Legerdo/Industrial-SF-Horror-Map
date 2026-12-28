"""Names what the render threads did during long stalls. usage: python Tests/hitch.py <ev.csv exported by Unreal Insights> [min ms]
For every event chain longer than the limit on a thread: the nested timers and their share (innermost long event last)."""
import csv, sys, collections
lim = float(sys.argv[2])/1000 if len(sys.argv) > 2 else .04; T = collections.defaultdict(list)
with open(sys.argv[1], encoding="utf-8", errors="replace") as f:
    next(f)
    for l in f:
        p = l.rstrip("\n").rsplit(",", 3); d = float(p[2])
        if d >= lim*.35: th, n = p[0].split(",", 1); T[th].append((float(p[1]), d, int(p[3]), n))
for th, v in T.items():
    v.sort(key=lambda e: (e[0], e[2])); seen = collections.Counter(); print("==", th)
    for s, d, dep, n in v:
        if d >= lim and dep <= 40: print(f"{s:9.3f}s {d*1000:7.1f} ms {'  '*min(dep, 14)}{n[:110]}")
