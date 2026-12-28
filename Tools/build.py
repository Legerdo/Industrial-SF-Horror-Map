"""Compiles the game module while neither the game nor an import has it loaded. usage: python Tools/build.py [BrineworksEditor|Brineworks] [Development]"""
import os, re, subprocess, sys
import gate
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); T, C = (sys.argv[1:]+["BrineworksEditor", "Development"][len(sys.argv)-1:])[:2]
held = gate.whole() or sys.exit("no gate within 900 s"); L = os.path.join(R, "Game", "Saved", "build.log")
r = subprocess.run([r"E:\UE_5.9\Engine\Build\BatchFiles\Build.bat", T, "Win64", C, "-Project="+os.path.join(R, "Game", "Brineworks.uproject"), f"-MaxParallelActions={os.environ.get('JOBS', 6)}", "-WaitMutex", "-NoHotReload"], stdout=open(L, "w"), stderr=subprocess.STDOUT, env=dict(os.environ, VSLANG="1033")).returncode
seen = [l.rstrip() for l in open(L, encoding="utf-8", errors="replace") if re.search(r"error|warning C|Result:|Total execution", l)]; print(*dict.fromkeys(seen[:40]), sep="\n"); sys.exit(r)
