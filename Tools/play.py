"""Runs a test route in the real game (standalone, not the editor viewport) and prints the result.
python Tools/play.py <route name in Tests/> [--res 2560x1440] [--out name] [--packaged] [--limit seconds] [--sound] [--show: visible window] [--quiet 240: wait up to so many seconds until no other program loads the GPU] [-- extra engine arguments]
Exit code 0 only when the route finished with zero failures. Also samples VRAM of the process from nvidia-smi."""
import argparse, json, os, re, subprocess, sys, threading, time
import gate
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
a = argparse.ArgumentParser(); a.add_argument("route"); a.add_argument("--res", default="1920x1080"); a.add_argument("--out"); a.add_argument("--packaged", action="store_true"); a.add_argument("--limit", type=float, default=600); a.add_argument("--sound", action="store_true"); a.add_argument("--show", action="store_true"); a.add_argument("--quiet", type=float, default=0); cut = sys.argv.index("--") if "--" in sys.argv else len(sys.argv); o = a.parse_args(sys.argv[1:cut]); o.extra = sys.argv[cut+1:]
out = os.path.join(R, "Game", "Saved", "BWTest", o.out or o.route); os.makedirs(out, exist_ok=True); rep = os.path.join(out, "report.json")
if os.path.exists(rep): os.remove(rep)
w, h = o.res.split("x"); log = os.path.join(out, "game.log")
exe = [os.path.join(R, "Build", "Windows", "Brineworks", "Binaries", "Win64", "Brineworks.exe")] if o.packaged else ["E:/UE_5.9/Engine/Binaries/Win64/UnrealEditor.exe", os.path.join(R, "Game", "Brineworks.uproject"), "/Game/Maps/L_NB7", "-game"]
cmd = [*exe, "-windowed", f"-ResX={w}", f"-ResY={h}", "-ForceRes", "-nosplash", "-unattended", f"-BWRoute={os.path.join(R, 'Tests', 'route_'+o.route+'.json')}", f"-BWOut={out}", f"-abslog={log}", *([] if o.sound else ["-nosound"]), *([] if o.show else ["-RenderOffscreen"]), *o.extra]
OTHER = ["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", os.path.join(R, "Tools", "gpuother.ps1")]
def others(sec): v = [float(x) for x in subprocess.run([*OTHER, "0", str(sec)], capture_output=True, text=True).stdout.split()]; return max(v or [0])
held = gate.whole() or sys.exit("the GPU gate did not open within 900 s")      # no Blender bake and no import while the game runs
t = time.time()
while o.quiet and (q := others(5)) > 12 and time.time()-t < o.quiet: time.sleep(4)
if o.quiet: print(f"waited {time.time()-t:.0f}s, other programs use {q:.0f}% of the GPU at the start")
t = time.time(); p = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL); peak = [0, 0]; load = []; lp = subprocess.Popen([*OTHER, str(p.pid)], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True) if o.quiet else None
def watch():
    """Whole-GPU memory: per-process numbers are not reported on Windows, so the idle value is subtracted later by hand."""
    while p.poll() is None:
        try: v = [float(x) for x in subprocess.run(["nvidia-smi", "--query-gpu=memory.used,utilization.gpu", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout.split(",")]; peak[0] = max(peak[0], v[0]); peak[1] = max(peak[1], v[1])
        except Exception: pass
        time.sleep(2)
def used():
    try: return float(subprocess.run(["nvidia-smi", "--query-gpu=memory.used", "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=10).stdout)
    except Exception: return 0
base = used(); threading.Thread(target=watch, daemon=True).start()
try: p.wait(o.limit)
except subprocess.TimeoutExpired: p.kill(); print("TIMEOUT, stopped my own game process", p.pid)
if lp: load = [float(x) for x in lp.communicate()[0].split()]; print(f"GPU use of other programs during the run: mean {sum(load)/max(1, len(load)):.0f}%, over 12% in {sum(x > 12 for x in load)} of {len(load)} samples")
seen = {}
if os.path.exists(log):
    for l in open(log, encoding="utf-8", errors="replace"):
        m = re.sub(r"^\[[^\]]*\]\[[^\]]*\]", "", l.rstrip())
        if re.search(r"BW (FAIL|route|event)|: Error:|Ensure|Fatal|Failed to compile|appError|Out of video memory", m): k = m[:260]; seen[k] = seen.get(k, 0)+1
for k, n in list(seen.items())[:60]: print(f"{n}x {k}")
ok = False
if os.path.exists(rep):
    j = json.load(open(rep, encoding="utf-8")); ok = j["failures"] == 0; print("failures", j["failures"], "of", j["steps"], "events", j["events"], "res", j["resolution"], j["gpu"]); [print(" ", l) for l in j["log"] if l.startswith("FAIL")]
    for k in ("frame_ms", "gpu_ms"):
        for z, s in j[k].items(): print(k, z, {q: round(v, 2) for q, v in s.items()})
    j.update(vram_before_mb=base, vram_peak_total_mb=peak[0], other_gpu_percent=load); json.dump(j, open(rep, "w", encoding="utf-8"), indent=1, ensure_ascii=False); print(f"VRAM whole GPU: before {base:.0f} MB, peak {peak[0]:.0f} MB; RAM {j['ram_used_mb']:.0f} MB")
print(f"exit {p.returncode}, {time.time()-t:.0f}s, {'PASS' if ok else 'NOT PASSED'}"); sys.exit(0 if ok else 1)
