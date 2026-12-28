"""Whole map from above, taken in the running game: the camera's near plane cuts the building horizontally, nothing is hidden or rebuilt and the game's own lamps light it (fog off).
python Tests/overview.py [--draw: only redo the lettering] -> Game/Saved/BWTest/overview/cut_*.png and Docs/shots/overview_*.jpg"""
import json, math, os, subprocess, sys
from PIL import Image, ImageDraw, ImageFont
D = os.path.dirname(os.path.abspath(__file__)); R = os.path.dirname(D); OUT = os.path.join(R, "Game", "Saved", "BWTest", "overview"); W, H, FOV = 2560, 1440, 60; CX, CY, WIDE = 18.4, 10.2, 67.0; DIST = WIDE/2/math.tan(math.radians(FOV/2))
CUTS = [("upper", 7.0, "상층 절단 z +7.0 m", [(35.9, 17.4, 4.5, "E 제어실"), (36, 9.4, 4.5, "연결 복도"), (38.6, 1.3, 4.5, "F 분석실"), (40.0, -5.06, 4.5, "비상 계단"), (18.75, 14.9, 7, "분리 컬럼 C-01"), (28.6, 16.2, 4.5, "홀 2층")]),
        ("middle", 2.35, "중간층 절단 z +2.35 m", [(-4.4, 0, 0, "A 승무원 로크"), (6.5, 0, 0, "B 스파인 복도"), (20.9, 0, 0, "붕괴 구간"), (14.6, -4.6, 0, "계단실·전실"), (23.8, -4.9, 0, "우회 통로"), (28.9, 0, 0, "B2 스파인 동단"), (18.75, 18.72, 0, "홀 1층 링")]),
        ("lower", -1.0, "하층 절단 z -1.0 m", [(11.5, 0, -4, "C 펌프 갤러리"), (14.2, -3.36, -4, "계단 하부"), (18.4, 8.4, -4, "D 분리 홀 바닥"), (18.75, 14.9, -2, "염수조")])]
def px(x, y, z, cut): k = (W/2)/math.tan(math.radians(FOV/2))/(cut+DIST-z); return W/2+(x-CX)*k, H/2+(y-CY)*k
if "--draw" not in sys.argv:
    S = [dict(op="hud", flag=False)]+[dict(op="console", name=c) for c in ("bw.BodyInRays 0", "ShowFlag.Fog 0", "ShowFlag.VolumetricFog 0", "bw.LampHold 1", "r.FilmGrain 0", "r.ScreenPercentage 100", "ShowFlag.Vignette 0")]+[dict(op="fire", name=n) for n in ("SteamOff", "MainPower", "GateOpen")]+[dict(op="lamp", flag=False), dict(op="wait", value=14)]
    for n, cut, *_ in CUTS: S += [dict(op="console", name=f"r.SetNearClipPlane {DIST*100:.0f}"), dict(op="cam", name=str(FOV), p=[CX, CY, cut+DIST], value=-90, pitch=-90, flag=True), dict(op="shot", name="cut_"+n, value=140)]
    f = os.path.join(D, "route_overview.json"); json.dump(S, open(f, "w"), indent=0)
    if subprocess.run([sys.executable, os.path.join(R, "Tools", "play.py"), "overview", "--res", f"{W}x{H}", "--limit", "300"]).returncode: sys.exit(1)
os.makedirs(os.path.join(R, "Docs", "shots"), exist_ok=True); F = lambda s: ImageFont.truetype("C:/Windows/Fonts/malgunbd.ttf", s)
for n, cut, title, L in CUTS:
    im = Image.open(os.path.join(OUT, f"cut_{n}.png")).convert("RGB"); d = ImageDraw.Draw(im, "RGBA"); d.text((40, 32), f"NB-7 BRINEWORKS  {title}", font=F(40), fill=(255, 255, 255)); d.text((40, 88), "실행 중인 게임 화면을 카메라 근평면으로 절단. 안개 끔", font=F(22), fill=(200, 200, 200))
    for x, y, z, t in L: u, v = px(x, y, z, cut); b = d.textbbox((u, v), t, font=F(24), anchor="mm"); d.rounded_rectangle((b[0]-10, b[1]-7, b[2]+10, b[3]+7), 6, fill=(8, 10, 12, 205), outline=(255, 186, 60, 255)); d.text((u, v), t, font=F(24), anchor="mm", fill=(255, 226, 170))
    a, b = px(0, 0, cut, cut)[0], px(10, 0, cut, cut)[0]; d.line((W-60-(b-a), H-50, W-60, H-50), fill=(255, 255, 255), width=4); d.text((W-60-(b-a)/2, H-74), "10 m", font=F(24), anchor="mm", fill=(255, 255, 255)); im.save(os.path.join(R, "Docs", "shots", f"overview_{n}.jpg"), quality=92)
