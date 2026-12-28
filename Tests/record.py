"""Play video in real time: films the running game's window on the main monitor and adds the sound the game itself recorded. No editing of the picture.
python Tests/record.py [route=film] [--packaged] -> Docs/shots/play_<route>.mp4   (the window must stay in front; ddagrab films the monitor)"""
import os, subprocess, sys, time, re, glob
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); a = [q for q in sys.argv[1:] if q[0] != "-"]; route = a[0] if a else "film"; OUT = os.path.join(R, "Game", "Saved", "BWTest", route); os.makedirs(OUT, exist_ok=True); raw = os.path.join(OUT, "raw.mkv")
for f in glob.glob(OUT+"/*.wav")+[raw]:
    if os.path.exists(f): os.remove(f)
game = subprocess.Popen([sys.executable, os.path.join(R, "Tools", "play.py"), route, "--res", "2560x1440", "--show", "--sound", "--limit", "600", *(["--packaged"] if "--packaged" in sys.argv else [])], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True); log = os.path.join(OUT, "game.log"); t0 = time.time()
while game.poll() is None and not (os.path.exists(log) and os.path.getmtime(log) > t0 and "up for play" in open(log, encoding="utf-8", errors="replace").read()): time.sleep(.2)      # film only once the game's own window is up
film = subprocess.Popen(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "ddagrab=output_idx=0:framerate=60:draw_mouse=0", "-c:v", "hevc_nvenc", "-preset", "p5", "-rc", "vbr", "-cq", "24", "-b:v", "0", raw], stdin=subprocess.PIPE)
text = game.communicate()[0]; film.communicate(b"q"); print(text[-600:])
if game.returncode: sys.exit("the route did not pass, no video")
p = subprocess.run(["ffmpeg", "-hide_banner", "-i", raw, "-t", "20", "-vf", "scale=320:-1,blackdetect=d=0.3:pix_th=0.04", "-an", "-f", "null", "-"], capture_output=True, text=True).stderr; m = re.findall(r"black_end:([\d.]+)", p); wav = glob.glob(OUT+"/*.wav")
if not m or not wav: sys.exit(f"no start mark ({m}) or no sound file ({wav})")
os.makedirs(os.path.join(R, "Docs", "shots"), exist_ok=True); mp4 = os.path.join(R, "Docs", "shots", f"play_{route}.mp4"); d = float(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", wav[0]], capture_output=True, text=True).stdout)
subprocess.run(["ffmpeg", "-hide_banner", "-loglevel", "error", "-y", "-ss", m[-1], "-i", raw, "-i", wav[0], "-t", f"{d:.2f}", "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-tag:v", "hvc1", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", mp4], check=True); print(mp4, f"{os.path.getsize(mp4)/2**20:.0f} MB, {d:.0f} s, picture starts at {m[-1]} s")
