"""4x4 emissive UI atlas for NB-7 displays (original artwork). -> out/T_Screens_C.png. Cells are drawn 16:10 and squeezed to 1:1."""
import os, math, random
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
H = os.path.dirname(os.path.abspath(__file__)); W, Q = 1408, 880; F = "C:/Windows/Fonts/"; r = random.Random(4); rn = np.random.default_rng(4)
ORDER = ["mimic", "trend", "pumps", "alarms", "power", "doors", "spectrum", "samples", "camera", "terminal", "nosignal", "levels", "air", "keypad", "clock", "dead"]
def din(s, w="SemiBold"):
    f = ImageFont.truetype(F+"bahnschrift.ttf", s); f.set_variation_by_name(w); return f
def kr(s, w=500):
    f = ImageFont.truetype(F+"NotoSansKR-VF.ttf", s); f.set_variation_by_axes([w]); return f
mono = lambda s: ImageFont.truetype(F+"consola.ttf", s)
BG = (4, 9, 10); C = (92, 190, 176); D_ = (30, 66, 64); T = (178, 214, 200); A = (236, 150, 34); R_ = (226, 48, 34); G = (70, 200, 110); M = (12, 24, 25)
def base(title, sub, tone=C):
    im = Image.new("RGB", (W, Q), BG); d = ImageDraw.Draw(im); d.rectangle((0, 0, W, 76), fill=M); d.text((30, 38), title, font=din(44), fill=tone, anchor="lm"); d.text((W-30, 38), sub, font=din(30, "Light"), fill=T, anchor="rm"); d.line((0, 76, W, 76), fill=tone, width=3); return im, d
def val(d, x, y, t, v, c=T): d.text((x, y), t, font=din(24, "Light"), fill=C, anchor="lm"); d.text((x, y+34), v, font=din(38), fill=c, anchor="lm")
def series(n, start, drift, noise, seed): g = np.random.default_rng(seed); return start+np.cumsum(g.normal(drift, noise, n))
def plot(d, box, ys, c, lo, hi, w=4): x0, y0, x1, y1 = box; d.line([(x0+(x1-x0)*i/(len(ys)-1), y1-(y1-y0)*min(1.02, max(0, (v-lo)/(hi-lo)))) for i, v in enumerate(ys)], fill=c, width=w, joint="curve")
def grid(d, box, nx, ny):
    x0, y0, x1, y1 = box
    for i in range(nx+1): x = x0+(x1-x0)*i/nx; d.line((x, y0, x, y1), fill=D_, width=1)
    for i in range(ny+1): y = y0+(y1-y0)*i/ny; d.line((x0, y, x1, y), fill=D_, width=1)
def mimic():
    im, d = base("PROCESS OVERVIEW", "NB-7 / C-01"); L = lambda *p, c=C, w=8: d.line(p, fill=c, width=w, joint="curve")
    d.rounded_rectangle((610, 140, 790, 760), 80, outline=T, width=6); d.rectangle((616, 520, 784, 700), fill=(20, 74, 78))
    for y in range(220, 720, 60): d.line((622, y, 778, y), fill=D_, width=5)
    for i, x in enumerate((130, 270, 410)):
        c = R_ if i == 1 else C; d.ellipse((x-46, 640, x+46, 732), outline=c, width=7); d.polygon([(x-18, 664), (x-18, 708), (x+26, 686)], fill=c); L(x, 640, x, 560, c=c); d.text((x, 768), f"P-10{i+1}", font=din(28), fill=T, anchor="mm")
    L(84, 560, 610, 560); L(84, 686, 40, 686); L(790, 240, 960, 240, 960, 330); d.rounded_rectangle((890, 330, 1030, 560), 16, outline=C, width=6); L(960, 560, 960, 640, 1340, 640); L(916, 370, 1004, 420, 916, 470, 1004, 520, w=5); d.text((960, 596), "E-201", font=din(28), fill=T, anchor="lm")
    d.text((700, 800), "C-01", font=din(34), fill=T, anchor="mm"); val(d, 100, 160, "BRINE IN", "14.2 kg/s"); val(d, 340, 160, "ΔP COLUMN", "6.8 bar", R_); val(d, 1100, 160, "PRODUCT", "0.31 g/h"); val(d, 1100, 300, "T STEAM", "142 °C", A); val(d, 1100, 440, "SCALE", "38 mm", R_); return im
def trend():
    im, d = base("TREND  C-01 ΔP", "12 h"); b = (90, 120, 1340, 780); grid(d, b, 12, 6); x = np.linspace(0, 1, 300); y = 1.4+.3*np.sin(x*9)+5.6*x**5+rn.normal(0, .05, 300); plot(d, b, y, A, 0, 8, 5); plot(d, b, 3+.3*np.sin(x*20)+rn.normal(0, .06, 300), C, 0, 8, 3); y2 = 780-660*5/8; d.line((90, y2, 1340, y2), fill=R_, width=3); d.text((104, y2-24), "HH 5.0 bar", font=din(26), fill=R_, anchor="lm")
    for i in range(0, 13, 3): d.text((90+1250*i/12, 812), f"-{12-i} h", font=din(26, "Light"), fill=T, anchor="mm")
    return im
def pumps():
    im, d = base("PUMP GROUP P-100", "NOT READY", A)
    for i, (s, c, v) in enumerate((("STANDBY", C, .62), ("TRIPPED", R_, .08), ("STANDBY", C, .55))):
        x = 60+i*440; d.rounded_rectangle((x, 120, x+400, 810), 10, outline=D_, width=4); d.text((x+30, 170), f"P-10{i+1}", font=din(52), fill=T, anchor="lm"); d.text((x+30, 226), s, font=din(32), fill=c, anchor="lm"); d.arc((x+70, 270, x+330, 530), 150, 390, fill=D_, width=26); d.arc((x+70, 270, x+330, 530), 150, 150+240*v, fill=c, width=26); d.text((x+200, 420), f"{v*24:.1f}", font=din(60), fill=T, anchor="mm"); d.text((x+200, 472), "bar", font=din(28, "Light"), fill=C, anchor="mm"); val(d, x+30, 610, "SPEED", "0 rpm"); val(d, x+220, 610, "BEARING", f"{31+i*9} °C"); val(d, x+30, 712, "VIBRATION", "7.0 s" if i == 1 else "0.0", R_ if i == 1 else T)
    return im
def alarms():
    im, d = base("ALARM LIST", "UNACK 14", R_); rows = [("04:52:11", "C-01", "차압 상한 초과", R_), ("04:49:37", "P-102", "진동 트립", R_), ("04:47:02", "V-12", "증기 누설 감지", A), ("04:44:58", "B-22", "통로 구조물 변형", R_), ("04:41:20", "LAB", "배양 탱크 T-07 압력 상실", R_), ("04:40:03", "P-103", "정지 명령에 응답 없음", A), ("04:31:46", "MB-1", "모선 차단기 개방", A), ("04:20:10", "C-01", "세척 실패", A), ("04:05:33", "HALL", "바닥 진동, 주기 11 s", A), ("03:40:19", "C-01", "세척수 회수량 0", A)]
    for i, (a, b, t, c) in enumerate(rows):
        y = 120+i*74
        if i % 2 == 0: d.rectangle((0, y-37, W, y+37), fill=(8, 16, 17))
        d.rectangle((0, y-37, 12, y+37), fill=c); d.text((40, y), a, font=din(34, "Light"), fill=T, anchor="lm"); d.text((250, y), b, font=din(36), fill=c, anchor="lm"); d.text((430, y), t, font=kr(35), fill=T, anchor="lm")
    return im
def power(on=False):
    """Distribution screen: on battery (mains breaker open) or, on=True, after the player has closed MB-1."""
    im, d = base("POWER DISTRIBUTION", "MB-1 CLOSED" if on else "MB-1 OPEN", G if on else A); d.line((100, 250, 1300, 250), fill=G if on else D_, width=16); d.text((100, 200), "MAIN BUS 690 V", font=din(34), fill=T, anchor="lm"); d.line((700, 120, 700, 180), fill=C, width=8); d.line((700, 180, 700 if on else 748, 250 if on else 236), fill=G if on else R_, width=8); d.ellipse((690, 238, 710, 258), fill=G if on else R_)
    for i, (n, bat) in enumerate((("SPINE", 1), ("PUMP", 0), ("HALL", 0), ("CONTROL", 1), ("LAB", 0))):
        x = 160+i*270; live = n != "PUMP" if on else bat; c = (G if on else C) if live else D_; d.line((x, 250, x, 420), fill=c, width=8); d.rectangle((x-40, 420, x+40, 500), outline=c, width=7); d.line((x, 500, x, 620), fill=c, width=8); d.text((x, 670), n, font=din(34), fill=T, anchor="mm")
        d.text((x, 720), ("MAINS" if live else "TRIPPED") if on else "BATTERY" if live else "DEAD", font=din(28), fill=G if live else A if on else R_, anchor="mm")
    d.text((100, 810), "주 모선 투입 · 배터리 충전 중 24 %" if on else "비상 배터리 잔량 23 %", font=kr(36), fill=G if on else A, anchor="lm"); return im
def doors():
    im, d = base("ACCESS CONTROL", "LOCKDOWN", R_); g = (70, 110, 108)
    for b in ((80, 300, 220, 420), (220, 325, 1240, 395), (260, 395, 860, 480), (430, 480, 980, 800), (980, 560, 1220, 740), (1000, 130, 1320, 325)): d.rectangle(b, outline=g, width=5)
    for x, y, c in ((220, 360, G), (640, 360, G), (930, 360, R_), (1150, 325, A), (980, 650, G), (560, 395, G), (620, 480, G), (80, 360, R_)): d.rectangle((x-16, y-16, x+16, y+16), fill=c)
    for t, x, y in (("A", 150, 330), ("B", 460, 360), ("C", 330, 440), ("D", 700, 640), ("E", 1100, 650), ("F", 1160, 230)): d.text((x, y), t, font=din(44), fill=T, anchor="mm")
    return im
def spectrum():
    im, d = base("MASS SPECTRUM", "S-0419"); b = (90, 120, 1340, 770); grid(d, b, 10, 5)
    for m, h in ((2, .9), (3, .35), (4, .12), (17, .42), (18, .98), (19, .3), (23, .52), (35, .36), (37, .14), (40, .2), (58, .16), (71, .62), (72, .5), (73, .44), (74, .39), (75, .33), (76, .28)): x = 90+1250*m/80; d.line((x, 770, x, 770-640*h), fill=A if m > 70 else C, width=7)
    d.text((1180, 170), "UNIDENTIFIED", font=din(32), fill=A, anchor="mm"); d.text((90, 816), "m/z", font=din(28, "Light"), fill=T, anchor="lm"); return im
def samples():
    im, d = base("SAMPLE REGISTER", "ASSAY LAB"); rows = [("S-0412", "염수", "정상", G), ("S-0415", "배관 침전물", "광물", G), ("S-0417", "배관 침전물", "성장 중", A), ("S-0418", "펌프실 벽", "성장 중", A), ("S-0419", "C-01 내부", "성장 중", R_), ("S-0420", "R. Amadi 장갑", "성장 중", R_), ("T-07", "배양", "용기 없음", R_)]
    for i, (a, b, t, c) in enumerate(rows): y = 150+i*98; d.line((40, y+48, W-40, y+48), fill=D_, width=2); d.text((60, y), a, font=din(44), fill=T, anchor="lm"); d.text((330, y), b, font=kr(40), fill=T, anchor="lm"); d.text((W-60, y), t, font=kr(40, 700), fill=c, anchor="rm")
    return im
def camera():
    y, x = np.mgrid[0:Q, 0:W].astype(np.float32); cx, cy = W*.52, Q*.45; v = np.zeros((Q, W), np.float32)
    for i in range(9): s = .92**(i*3.2); w2, h2 = 660*s, 420*s; e = np.maximum(np.abs(x-cx)/w2, np.abs(y-cy)/h2); v += np.exp(-((e-1)*26/s**.4)**2)*(.18+.08*i)*(.35 if i in (3, 6) else 1)
    v += .55*np.exp(-(((x-cx)/210)**2+((y-cy+30)/120)**2)*2.2); v += .07*rn.standard_normal((Q, W))+.05; v *= .82+.18*np.sin(y*1.4); v[300:318] *= .25; v[560:566] += .25
    im = Image.fromarray(np.uint8(np.clip(np.stack([v*.62, v*.86, v*.78], -1), 0, 1)*215)).filter(ImageFilter.GaussianBlur(1.6)); d = ImageDraw.Draw(im); d.text((40, 50), "CAM 07  SPINE B2", font=mono(44), fill=(200, 220, 210), anchor="lm"); d.text((W-40, 50), "04:52:09", font=mono(44), fill=(200, 220, 210), anchor="rm"); return im
def terminal():
    im = Image.new("RGB", (W, Q), (3, 8, 7)); d = ImageDraw.Draw(im); t = ["NB-7 MAINT SHELL  4.11", "", "> status c-01", "  dp        6.8 bar   HH", "  wash      FAILED x2", "  scale     38 mm", "> stop p-103", "  p-103     already stopped", "> status p-103", "  flow      2.1 kg/s", "  power     0.0 kW", "> _"]
    for i, l in enumerate(t): d.text((44, 60+i*66), l, font=mono(46), fill=A if "HH" in l or "FAILED" in l or "2.1" in l else C, anchor="lm")
    return im
def nosignal():
    v = rn.random((Q//4, W//4)).astype(np.float32)**2*.24; im = Image.fromarray(np.uint8(np.stack([v*.8, v, v*.96], -1)*255)).resize((W, Q), Image.BILINEAR); d = ImageDraw.Draw(im); d.rectangle((400, 380, 1008, 500), fill=(4, 6, 6)); d.text((W/2, 440), "NO SIGNAL", font=din(80), fill=(150, 176, 168), anchor="mm"); return im
def levels():
    im, d = base("TANK LEVELS", "BRINE")
    for i, (n, v, c) in enumerate((("TK-1", .82, C), ("TK-2", .74, C), ("TK-3", .12, R_), ("TK-4", .57, C), ("SUMP", .96, A))): x = 80+i*262; d.rounded_rectangle((x, 140, x+190, 730), 14, outline=T, width=5); d.rectangle((x+8, 722-574*v, x+182, 722), fill=tuple(int(k*.55) for k in c)); d.text((x+95, 780), n, font=din(38), fill=T, anchor="mm"); d.text((x+95, 722-574*v+(34 if v > .2 else -30)), f"{v*100:.0f} %", font=din(38), fill=T, anchor="mm")
    return im
def air():
    im, d = base("AIR QUALITY", "ZONE B")
    for i, (n, v, u, c) in enumerate((("O₂", "19.8", "%", G), ("CO₂", "0.41", "%", G), ("HUMIDITY", "91", "% RH", A), ("DUST", "2.7", "mg/m³", R_))): x, y = 60+(i % 2)*660, 120+(i//2)*370; d.rounded_rectangle((x, y, x+620, y+330), 14, outline=D_, width=4); d.text((x+30, y+54), {0: "O2", 1: "CO2"}.get(i, n), font=din(48), fill=C, anchor="lm"); d.text((x+30, y+210), v, font=din(150), fill=c, anchor="lm"); d.text((x+590, y+260), u, font=din(44, "Light"), fill=T, anchor="rm")
    return im
def keypad():
    im = Image.new("RGB", (W, Q), BG); d = ImageDraw.Draw(im); d.rectangle((60, 40, W-60, 200), fill=(40, 10, 8)); d.text((W/2, 120), "LOCKED", font=din(100), fill=R_, anchor="mm")
    for i, t in enumerate("123456789*0#"): x, y = 60+(i % 3)*436, 230+(i//3)*158; d.rounded_rectangle((x, y, x+416, y+140), 14, fill=M, outline=D_, width=4); d.text((x+208, y+72), t, font=din(84), fill=T, anchor="mm")
    return im
def clock():
    im = Image.new("RGB", (W, Q), BG); d = ImageDraw.Draw(im); d.text((W/2, 370), "04:52", font=din(480), fill=A, anchor="mm"); d.text((W/2, 730), "NB-7  STATION TIME", font=din(64, "Light"), fill=T, anchor="mm"); return im
def tank(no, state, tone, rows, wave, foot):
    """Culture tank status panel: number, state band, readings, pressure trace, operator line."""
    im = Image.new("RGB", (W, Q), BG); d = ImageDraw.Draw(im); d.rectangle((0, 0, W, 196), fill=tuple(int(k*.62) for k in tone) if tone == R_ else M); d.text((44, 98), no, font=din(168), fill=T if tone != R_ else (255, 226, 214), anchor="lm"); d.text((W-44, 98), state, font=din(96), fill=tone if tone != R_ else (255, 226, 214), anchor="rm"); d.line((0, 198, W, 198), fill=tone, width=6)
    for i, (a, b, c) in enumerate(rows): y = 278+i*112; d.text((48, y), a, font=din(58, "Light"), fill=C, anchor="lm"); d.text((640, y), b, font=din(82), fill=c, anchor="rm"); d.line((48, y+54, 640, y+54), fill=D_, width=2)
    b = (720, 240, W-44, 660); d.rectangle(b, outline=D_, width=4); grid(d, b, 8, 5); g = np.random.default_rng(len(state)); x = np.linspace(0, 1, 260)
    if wave == "flat": plot(d, b, .56+.03*np.sin(x*22)+g.normal(0, .006, 260), tone, 0, 1, 7)
    elif wave == "beat": plot(d, b, .30+.05*g.normal(0, .3, 260)+.55*np.exp(-(((x*4.0) % 1-.45)/.10)**2), tone, 0, 1, 7)
    else: plot(d, b, np.where(x < .62, .58+.02*np.sin(x*30), np.maximum(.03, .58*np.exp(-(x-.62)*26)))+g.normal(0, .008, 260), tone, 0, 1, 9)
    d.text((48, 800), foot, font=kr(74, 700), fill=tone, anchor="lm"); return im
def dead():
    """The spare cell holds the three small culture tank panels (512 x 512 each: top left T-05, top right T-06, bottom left T-07) and, bottom right, the power screen after the mains have been restored."""
    im = Image.new("RGB", (W, Q), (1, 2, 2)); w, q = W//2, Q//2
    for (x, y), a in (((0, 0), ("T-05", "HOLD", G, (("TEMP", "4.0 °C", T), ("PRESS", "1.8 bar", T), ("O2", "0.3 %", T), ("MASS", "11.6 kg", T)), "flat", "정지 상태 · 반응 없음")),
                      ((w, 0), ("T-06", "ACTIVE", A, (("TEMP", "9.7 °C", A), ("PRESS", "2.6 bar", A), ("O2", "0.1 %", T), ("MASS", "19.3 kg", A)), "beat", "수축 주기 11 s · 접근 금지")),
                      ((0, q), ("T-07", "ALARM", R_, (("TEMP", "--.-", R_), ("PRESS", "0.0 bar", R_), ("O2", "19.8 %", R_), ("MASS", "0.0 kg", R_)), "burst", "압력 상실 · 용기 없음"))): im.paste(tank(*a).resize((w, q), Image.LANCZOS), (x, y))
    im.paste(power(True).resize((w, q), Image.LANCZOS), (w, q))
    return im
S = 4096; X = Image.new("RGB", (S, S))
for i, n in enumerate(ORDER): X.paste(globals()[n]().resize((1024, 1024), Image.LANCZOS), (i % 4*1024, i//4*1024))
X.save(os.path.join(H, "out", "T_Screens_C.png"), compress_level=1); X.resize((1600, 1000), Image.LANCZOS).save(os.path.join(H, "out", "sheet_screens.jpg"), quality=88)
