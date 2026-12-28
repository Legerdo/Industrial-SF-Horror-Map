"""Run a Blender script headless, limited to a few at once and only when RAM allows.
usage: python Tools/bl.py Art/kits/foo.py [args...]"""
import sys, os, time, subprocess, ctypes
import gate
BL = r"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"
MIN_FREE_GB = 1.8

class MS(ctypes.Structure):
    _fields_ = [("l", ctypes.c_ulong), ("load", ctypes.c_ulong)] + [(n, ctypes.c_ulonglong) for n in
                ("tot", "avail", "tp", "ap", "tv", "av", "ax")]
def free_gb():
    m = MS(); m.l = ctypes.sizeof(MS); ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(m))
    return m.avail / 2**30

def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    script = os.path.abspath(sys.argv[1]); t0 = time.time()
    fh = gate.seat()
    if not fh: print('bl.py: no seat within 900 s (a game run or other Blender jobs)'); return 75
    t0 = time.time()
    while free_gb() < MIN_FREE_GB:
        if time.time() - t0 > 400: print(f"bl.py: only {free_gb():.1f} GB RAM free, giving up"); return 75
        time.sleep(2)
    env = dict(os.environ, PYTHONPATH=os.path.join(root, "Art", "lib"), NB7_ROOT=root)
    p = subprocess.run([BL, "-b", "--factory-startup", "--python-use-system-env", "--python-exit-code", "3", "-P", script, "--", *sys.argv[2:]],
                       env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace")
    skip = ("Fra:", "Blender 5", "Saved:", "Read prefs", "Blender quit", "FBX export", "Color management")
    for l in p.stdout.splitlines():
        if l.strip() and not l.startswith(skip): print(l)
    print(f"[bl] exit {p.returncode} in {time.time()-t0:.1f}s"); return p.returncode
sys.exit(main())
