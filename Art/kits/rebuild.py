"""Rebuilds a kit without preview renders. usage: python Tools/bl.py Art/kits/rebuild.py <kit> [asset names...]"""
import os, runpy, sys, time
D = os.path.dirname(os.path.abspath(__file__)); a = sys.argv[sys.argv.index("--")+1:]; k = a[0]; sys.path[:0] = [D, os.path.join(D, "..", "lib")]
import hs; hs.shot = lambda *q, **w: None
flag = dict(catwalk="noshot", control="noshot", doorlock="noshot", hall="--views=none", lab="nopv", props="nopreview", pump="noshot", separator="noshot").get(k)
names = a[1:]; T0 = time.time()
if k in ("spine", "shell"): names = [n.replace("SM_Spine_", "").replace("SM_Shell_", "") for n in names]      # these two kits name their modules without the prefix
else: names = [n if n.startswith("SM_") else "SM_"+n for n in names]      # all others with it (without it some of them silently rebuild everything)
if k == "props" and not names: names = ["SM_*"]
if k == "pump" and not names: sys.argv = ["pump.py", "--"]; names = list(runpy.run_path(os.path.join(D, "pump.py"), run_name="kit")["BUILD"])
sys.argv = [k+".py", "--", *names, *([flag] if flag else [])]; 
try: runpy.run_path(os.path.join(D, k+".py"), run_name="__main__")
finally:      # a misspelt name must not look like a finished rebuild
    lost = [n for n in names if "*" not in n and not any(os.path.exists(f) and os.path.getmtime(f) >= T0-1 for q in (n, "SM_"+n, "SM_Spine_"+n, "SM_Shell_"+n) for f in [os.path.join(D, "..", "out", q+".fbx")])]
    if lost: print("ERROR not built:", *lost); sys.exit(1)
