"""GPU cost of rendering set-ups from a compare run: low percentiles, because other programs on this PC only ever add time.
usage: python Tests/cost.py <run> [...]"""
import collections, csv, os, sys, numpy as np
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+"/Game/Saved/BWTest/"
for run in sys.argv[1:]:
    D = collections.defaultdict(lambda: collections.defaultdict(list)); f = R+run+"/frames.csv"
    for r in csv.DictReader(open(f)): D[r["zone"]][(round(float(r["x"])/50), round(float(r["y"])/50))].append(float(r["gpu_ms"]))
    V = list(dict.fromkeys(k for d in D.values() for k in d)); print(run, "gpu ms, 10th percentile per view"); print(f"{'':12}", *[f"v{i+1:<6}" for i in range(len(V))], "mean   worst   p50mean")
    for z, d in D.items(): q = [np.percentile(d[v], 10) if d.get(v) else np.nan for v in V]; print(f"{z:12}", *[f"{x:<7.2f}" for x in q], f"{np.nanmean(q):<6.2f} {np.nanmax(q):<7.2f} {np.nanmean([np.median(x) for x in d.values()]):.2f}")
