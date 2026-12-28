"""Counts long frames per run. usage: python Tests/stalls.py <run> ... (reads frames.csv of a perf-type route; the first 30 frames of each stop are the camera cut and are left out of 'sweep')"""
import csv, os, sys, numpy as np
B = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+"/Game/Saved/BWTest/"
print(f"{'run':22s}{'frames':>7s}{'mean':>7s}{'p95':>7s}{'p99':>7s}{'p99.9':>7s}{'max':>8s}  >25ms  >50ms  >100ms   GPU mean / p99")
for r in sys.argv[1:]:
    q = [x for x in csv.DictReader(open(B+r+"/frames.csv")) if x["zone"] not in ("settle", "")]; f = np.array([float(x["frame_ms"]) for x in q]); g = np.array([float(x["gpu_ms"]) for x in q])
    print(f"{r:22s}{len(f):7d}{f.mean():7.2f}{np.percentile(f,95):7.2f}{np.percentile(f,99):7.2f}{np.percentile(f,99.9):7.1f}{f.max():8.1f}{(f>25).sum():7d}{(f>50).sum():7d}{(f>100).sum():8d}{g.mean():9.2f} {np.percentile(g,99):6.2f}")
