"""Run editor Python headless. usage: python Tools/ue.py <script in Tools/ue> [args...]  (args reach the script as NB7_ARGS)
Prints NB7 lines, Python errors and shader errors; exit code 1 on failure."""
import os, re, subprocess, sys, time, ctypes
import gate
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); ED = "E:/UE_5.9/Engine/Binaries/Win64/UnrealEditor-Cmd.exe"
class M(ctypes.Structure): _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong)]+[(n, ctypes.c_ulonglong) for n in ("tp", "ap", "tf", "af", "tv", "av", "x")]
def free(): m = M(); m.l = ctypes.sizeof(m); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m)); return m.ap/2**30
s = sys.argv[1]; LOCKED = ("M_HS", "M_Sign", "M_Emis", "M_Screen", "M_Suit"); alone = s in ("suit.py", "textures.py") or s == "materials.py" and (not sys.argv[2:] or set(LOCKED) & set(sys.argv[2:]))
held = (gate.whole if alone else gate.seat)() or sys.exit("no seat within 900 s")  # every editor holds the suit, its materials and their textures open, so those can only be saved while no other editor runs
need = float(os.environ.get("NB7_NEED", 5)); t = time.time()
while free() < need:
    if time.time()-t > 240: sys.exit(f"not enough free memory: {free():.1f} GB, need {need}")
    time.sleep(5)
log = os.path.join(R, "Game", "Saved", "Logs", f"ue_{os.path.splitext(os.path.basename(s))[0]}_{time.strftime('%d%H%M%S')}_{os.getpid()}.log"); os.makedirs(os.path.dirname(log), exist_ok=True)
env = dict(os.environ, NB7_ROOT=R, NB7_ARGS=" ".join(sys.argv[2:]), UE_PYTHONPATH=os.path.join(R, "Tools", "ue"))
# Materials the player's suit uses are loaded while the engine starts and stay locked, so their nodes cannot be replaced: the old files step aside and are built anew (put back if the build fails).
aside = [q for q in (os.path.join(R, "Game", "Content", "Mat", n+".uasset") for n in LOCKED if s == "materials.py" and (n in sys.argv[2:] or not sys.argv[2:])) if os.path.exists(q)]
for q in aside: os.replace(q, os.path.join(R, "Game", "Saved", os.path.basename(q)))
gpu = ["-AllowCommandletRendering"] if os.environ.get("NB7_GPU") else ["-nullrhi"]
p = subprocess.run([ED, os.path.join(R, "Game", "Brineworks.uproject"), "-run=pythonscript", f"-script={os.path.join(R, 'Tools', 'ue', s)}", "-unattended", "-nosplash", "-nopause", "-stdout", "-utf8output", *gpu, f"-abslog={log}"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
seen = {}; bad = False
for l in open(log, encoding="utf-8", errors="replace"):
    l = l.rstrip(); m = re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", l)
    if "LogInit" in m or "autogen" in m or "WorkingDirectory" in m: continue
    if "NB7 " in m or "LogPython: Error" in m or "Traceback" in m or ("LogMaterial" in m and ("rror" in m)) or "Failed to compile" in m or ("LogShaderCompilers" in m and "Error" in m) or "LogStaticMesh: Warning" in m or "Error saving" in m:
        k = m[:220]; seen[k] = seen.get(k, 0)+1; bad |= "LogPython: Error" in m or "Error saving" in m
        if seen[k] == 1 and len(seen) < 160: print(m[:360])
done = any("NB7 DONE" in k for k in seen)
for q in aside:
    b = os.path.join(R, "Game", "Saved", os.path.basename(q))
    if not (done and os.path.exists(q)): os.replace(b, q); print("put back the old", os.path.basename(q))
print(f"exit {p.returncode}, {time.time()-t:.0f}s, {'complete' if done else 'NOT COMPLETE'}"); sys.exit(0 if done and not bad else 1)
