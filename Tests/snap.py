"""Real game pictures from any place, without touching the shared routes.
python Tests/snap.py <run name> [--power] [--third] [--settle 70] [--res 2560x1440] [--cmd "cvar value"]... view [view...]
view: a name prefix from Tests/routes.py VIEWS (07) or label:x,y,z(floor),yaw,pitch in metres (UE axes: X east, Y south; yaw 0 looks to +X, 90 to +Y).
Pictures: Game/Saved/BWTest/snap_<run name>/<view>.png"""
import argparse, json, os, subprocess, sys
D = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, D); import routes
a = argparse.ArgumentParser(); a.add_argument("name"); a.add_argument("views", nargs="+"); a.add_argument("--power", action="store_true"); a.add_argument("--third", action="store_true"); a.add_argument("--settle", type=int, default=70); a.add_argument("--res", default="2560x1440"); a.add_argument("--cmd", action="append", default=[]); o = a.parse_args(); V = []
for v in o.views:
    if ":" in v: n, q = v.split(":"); V.append((n, *[float(x) for x in q.split(",")]))
    else: V += [q for q in routes.VIEWS if q[0].startswith(v)]
S = [dict(op="hud", flag=False)]+[dict(op="console", name=c) for c in o.cmd]
if o.power: S += [dict(op="fire", name=n) for n in ("SteamOff", "MainPower", "GateOpen")]+[dict(op="wait", value=14)]
if o.third: S.append(dict(op="view", flag=True))
for n, x, y, z, yaw, pitch in V: S += [dict(op="place", p=[x, y, z], value=yaw, pitch=pitch), dict(op="shot", name=n, value=o.settle)]
r = f"snap_{o.name}"; f = os.path.join(D, f"route_{r}.json"); json.dump(S, open(f, "w"), indent=0)
try: c = subprocess.run([sys.executable, os.path.join(D, "..", "Tools", "play.py"), r, "--res", o.res, "--limit", "300"]).returncode
finally: os.remove(f)
sys.exit(c)
