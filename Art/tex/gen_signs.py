"""Sign atlas for NB-7 (original artwork). usage: python gen_signs.py  -> out/T_Signs_C.png (RGB artwork, A = print/gloss mask)"""
import json, os, math, random
from PIL import Image, ImageDraw, ImageFont, ImageFilter
H = os.path.dirname(os.path.abspath(__file__)); D = json.load(open(os.path.join(H, "..", "lib", "signs.json"), encoding="utf-8"))["signs"]
F = "C:/Windows/Fonts/"
def din(s, w="Bold"):
    f = ImageFont.truetype(F+"bahnschrift.ttf", s); f.set_variation_by_name(w); return f
def kr(s, w=700):
    f = ImageFont.truetype(F+"NotoSansKR-VF.ttf", s); f.set_variation_by_axes([w]); return f
INK = (22, 24, 24); WHITE = (226, 226, 216); CHAR = (38, 46, 46); AMBER = (222, 146, 28); RED = (164, 30, 24); GREEN = (22, 104, 70); BLUE = (28, 76, 128); PAPER = (214, 207, 188)
def fit(d, text, mk, size, width):
    while size > 10 and d.textlength(text, font=mk(size)) > width: size -= 2
    return mk(size)
def txt(d, xy, t, f, c, a="lm"): d.text(xy, t, font=f, fill=c, anchor=a)
def frame(d, w, h, c, m=16, t=5, r=22): d.rounded_rectangle((m, m, w-m, h-m), r, outline=c, width=t)
def arrow(d, cx, cy, s, ang, c):
    p = [(-1, -.22), (.1, -.22), (.1, -.62), (1, 0), (.1, .62), (.1, .22), (-1, .22)]; a = math.radians(ang)
    d.polygon([(cx+s*(x*math.cos(a)-y*math.sin(a)), cy+s*(x*math.sin(a)+y*math.cos(a))) for x, y in p], fill=c)
def tri(d, cx, cy, r, fill, edge=None, w=0):
    p = [(cx+r*math.sin(math.radians(a)), cy+r*.12-r*math.cos(math.radians(a))) for a in (0, 120, 240)]; d.polygon(p, fill=fill)
    if edge: d.line(p+[p[0], p[1]], fill=edge, width=w, joint="curve")
def bolt(d, cx, cy, s, c): d.polygon([(cx+s*x, cy+s*y) for x, y in ((.10, -1), (-.55, .12), (-.08, .12), (-.22, 1), (.52, -.22), (.04, -.22), (.34, -1))], fill=c)
def wave(d, x, y, h, c, w):
    p = [(x+math.sin(i/24*math.pi*2)*h*.13, y-h/2+h*i/24) for i in range(25)]; d.line(p, fill=c, width=w, joint="curve")
def glyph(d, k, cx, cy, s, c, bg):
    w = max(4, int(s*.13))
    if k == "electric": bolt(d, cx, cy, s, c)
    elif k == "hot":
        for o in (-.45, 0, .45): wave(d, cx+o*s, cy-.15*s, s*1.1, c, w)
        d.rectangle((cx-.8*s, cy+.62*s, cx+.8*s, cy+.80*s), fill=c)
    elif k == "corrosive":
        d.polygon([(cx-.75*s, cy-.78*s), (cx-.05*s, cy-.92*s), (cx-.02*s, cy-.66*s), (cx-.70*s, cy-.5*s)], fill=c)
        for x, y, r in ((.12, -.45, .10), (.02, -.12, .12), (.16, .16, .09)): d.ellipse((cx+(x-r)*s, cy+(y-r*1.3)*s, cx+(x+r)*s, cy+(y+r*1.3)*s), fill=c)
        d.polygon([(cx-.85*s, cy+.42*s), (cx-.2*s, cy+.42*s), (cx-.02*s, cy+.62*s), (cx+.26*s, cy+.62*s), (cx+.4*s, cy+.42*s), (cx+.85*s, cy+.42*s), (cx+.85*s, cy+.85*s), (cx-.85*s, cy+.85*s)], fill=c)
    elif k == "pressure":
        d.ellipse((cx-.62*s, cy-.55*s, cx+.62*s, cy+.69*s), outline=c, width=w); d.line((cx, cy+.07*s, cx+.36*s, cy-.26*s), fill=c, width=w); d.ellipse((cx-.12*s, cy-.05*s, cx+.12*s, cy+.19*s), fill=c); d.rectangle((cx-.13*s, cy+.62*s, cx+.13*s, cy+.92*s), fill=c)
    elif k == "rotating":
        for a in range(0, 360, 45):
            r = math.radians(a); x, y = cx+.62*s*math.cos(r), cy+.1*s+.62*s*math.sin(r); d.ellipse((x-.17*s, y-.17*s, x+.17*s, y+.17*s), fill=c)
        d.ellipse((cx-.58*s, cy-.48*s, cx+.58*s, cy+.68*s), fill=c); d.ellipse((cx-.25*s, cy-.15*s, cx+.25*s, cy+.35*s), fill=bg)
    elif k == "slip":
        d.ellipse((cx+.02*s, cy-.95*s, cx+.36*s, cy-.61*s), fill=c); d.line((cx+.10*s, cy-.5*s, cx-.18*s, cy+.10*s), fill=c, width=int(w*1.7)); d.line((cx-.18*s, cy+.10*s, cx+.34*s, cy+.42*s, cx+.62*s, cy+.20*s), fill=c, width=int(w*1.2), joint="curve")
        d.line((cx-.18*s, cy+.1*s, cx-.36*s, cy+.62*s), fill=c, width=int(w*1.2)); d.line((cx+.08*s, cy-.42*s, cx+.56*s, cy-.30*s), fill=c, width=w); d.line((cx+.05*s, cy-.42*s, cx-.42*s, cy-.52*s), fill=c, width=w); d.line((cx-.85*s, cy+.86*s, cx+.85*s, cy+.86*s), fill=c, width=w)
    elif k == "cold":
        for a in (0, 60, 120):
            r = math.radians(a); x, y = .82*s*math.sin(r), .82*s*math.cos(r); d.line((cx-x, cy+.1*s-y, cx+x, cy+.1*s+y), fill=c, width=w)
            for q in (-1, 1):
                for t in (-1, 1):
                    b = r+t*.9; px, py = cx+q*x*.62, cy+.1*s+q*y*.62; d.line((px, py, px+q*.26*s*math.sin(b), py+q*.26*s*math.cos(b)), fill=c, width=max(3, int(w*.8)))
    else:
        d.polygon([(cx-.15*s, cy-.85*s), (cx+.15*s, cy-.85*s), (cx+.09*s, cy+.32*s), (cx-.09*s, cy+.32*s)], fill=c); d.ellipse((cx-.15*s, cy+.5*s, cx+.15*s, cy+.8*s), fill=c)
WARN = {"HOT": "hot", "HV": "electric", "CORROSIVE": "corrosive", "ROTATING": "rotating", "PRESSURE": "pressure"}
def wide(k, w, h):
    kind = k["kind"]; bg = {"warn": AMBER, "red": RED, "tag": (206, 203, 190), "exit": GREEN}.get(kind, CHAR); im = Image.new("RGB", (w, h), bg); d = ImageDraw.Draw(im)
    if kind in ("loc", "left", "right", "up"):
        d.rectangle((0, 0, 232, h), fill=AMBER); txt(d, (116, h/2+4), k["zone"], din(220), CHAR, "mm"); x, r = 268, w-34
        if kind == "left": arrow(d, 330, h/2, 56, 180, WHITE); x = 416
        if kind == "up": arrow(d, 330, h/2, 56, -90, WHITE); x = 416
        if kind == "right": arrow(d, w-92, h/2, 56, 0, WHITE); r = w-168
        txt(d, (x, h*.39), k["text"], fit(d, k["text"], din, 100, r-x), WHITE); txt(d, (x+2, h*.75), k["sub"], kr(50, 500), (170, 178, 170)); d.rectangle((232, 0, 238, h), fill=(20, 24, 24))
    elif kind == "warn":
        frame(d, w, h, INK, 12, 6); x = 262
        if k["id"] in WARN or True: tri(d, 142, h/2+4, 108, INK); tri(d, 142, h/2+6, 88, AMBER); glyph(d, WARN.get(k["id"], "general"), 142, h/2+24, 42, INK, AMBER)
        txt(d, (x, h*.40), k["text"], fit(d, k["text"], din, 104, w-x-44), INK); txt(d, (x+2, h*.76), k["sub"], kr(52, 700), INK)
    elif kind == "red":
        frame(d, w, h, WHITE, 12, 6); d.ellipse((44, 34, 232, 222), fill=WHITE); d.rounded_rectangle((68, 108, 208, 148), 6, fill=RED); txt(d, (272, h*.40), k["text"], din(112), WHITE); txt(d, (274, h*.77), k["sub"], kr(52, 700), WHITE)
    elif kind == "tag":
        frame(d, w, h, INK, 20, 4, 10); txt(d, (56, h*.42), k["text"], din(138), INK); txt(d, (60, h*.80), k["sub"], din(40, "SemiBold"), (70, 70, 66)); txt(d, (w-56, h*.80), "NB-7", din(40, "Light"), (90, 90, 84), "rm")
        for x in (34, w-34):
            for y in (34, h-34): d.ellipse((x-7, y-7, x+7, y+7), fill=(120, 118, 110))
    else:
        d.rounded_rectangle((44, 38, 196, 218), 8, fill=WHITE); d.rectangle((70, 62, 170, 218), fill=GREEN); arrow(d, 206, 140, 74, 0, WHITE); arrow(d, 206, 140, 74, 0, WHITE); txt(d, (330, h/2-8), "EXIT", din(196), WHITE); txt(d, (w-52, h*.5), k["sub"], kr(74, 700), WHITE, "rm")
    return im
def icon(k, w, h):
    i = k["id"]; t, n = i.split("_", 1); S = 2; im = Image.new("RGB", (w*S, h*S), {"w": AMBER, "m": WHITE, "f": RED, "g": GREEN, "p": WHITE}[t]); d = ImageDraw.Draw(im); c = w*S//2; s = 200*S/2
    if t == "w": tri(d, c, c+28*S, 232*S, INK); tri(d, c, c+30*S, 196*S, AMBER); glyph(d, n, c, c+66*S, 92*S, INK, AMBER)
    elif t == "m":
        d.ellipse((24*S, 24*S, 488*S, 488*S), fill=BLUE); d.ellipse((c-96*S, c-112*S, c+96*S, c+112*S), fill=WHITE)
        if n == "helmet": d.pieslice((c-128*S, c-172*S, c+128*S, c+84*S), 180, 360, fill=WHITE); d.rounded_rectangle((c-150*S, c-50*S, c+150*S, c-24*S), 10*S, fill=BLUE); d.rounded_rectangle((c-144*S, c-62*S, c+144*S, c-38*S), 8*S, fill=WHITE)
        elif n == "ear": d.arc((c-118*S, c-150*S, c+118*S, c+86*S), 180, 360, fill=WHITE, width=20*S); [d.rounded_rectangle((c+q*108*S-28*S, c-46*S, c+q*108*S+28*S, c+52*S), 20*S, fill=WHITE, outline=BLUE, width=8*S) for q in (-1, 1)]
        elif n == "goggles": d.rounded_rectangle((c-104*S, c-52*S, c+104*S, c+20*S), 26*S, fill=BLUE); [d.ellipse((c+q*46*S-36*S, c-46*S, c+q*46*S+36*S, c+14*S), fill=WHITE) for q in (-1, 1)]
        else:
            d.ellipse((c-96*S, c-112*S, c+96*S, c+112*S), fill=BLUE); d.rounded_rectangle((c-80*S, c-20*S, c+66*S, c+150*S), 26*S, fill=WHITE)
            for j in range(4): d.rounded_rectangle((c+(-80+j*38)*S, c-(118+(14 if j in (1, 2) else 0))*S, c+(-48+j*38)*S, c+20*S), 15*S, fill=WHITE)
            d.line((c+58*S, c+70*S, c+116*S, c-8*S), fill=WHITE, width=36*S)
    elif n == "extinguisher":
        d.rounded_rectangle((c-60*S, c-80*S, c+60*S, c+180*S), 34*S, fill=WHITE); d.rectangle((c-22*S, c-126*S, c+22*S, c-70*S), fill=WHITE); d.line((c-14*S, c-130*S, c+90*S, c-160*S), fill=WHITE, width=18*S); d.arc((c-150*S, c-140*S, c+10*S, c+110*S), 100, 275, fill=WHITE, width=18*S); d.rectangle((c-60*S, c-4*S, c+60*S, c+60*S), fill=RED)
    elif n == "firstaid": d.rectangle((c-54*S, c-160*S, c+54*S, c+160*S), fill=WHITE); d.rectangle((c-160*S, c-54*S, c+160*S, c+54*S), fill=WHITE)
    elif n == "eyewash":
        d.polygon([(c-170*S, c-60*S), (c, c-156*S), (c+170*S, c-60*S), (c, c+26*S)], fill=WHITE); d.ellipse((c-54*S, c-116*S, c+54*S, c-14*S), fill=GREEN); d.ellipse((c-24*S, c-88*S, c+24*S, c-42*S), fill=WHITE)
        for x in (-90, 0, 90): d.line((c+x*S, c+70*S, c+x*S, c+160*S), fill=WHITE, width=18*S)
    else: d.ellipse((24*S, 24*S, 488*S, 488*S), fill=RED); d.rounded_rectangle((c-170*S, c-42*S, c+170*S, c+42*S), 10*S, fill=WHITE)
    return im.resize((w, h), Image.LANCZOS)
def lines(d, x, y, rows, f, c, dy, a="lm"):
    for r in rows: txt(d, (x, y), r, f, c, a); y += dy
    return y
HAND = lambda s: kr(s, 300)
def sheet(k, w, h):
    n = k["id"]; im = Image.new("RGB", (w, h), PAPER); d = ImageDraw.Draw(im); r = random.Random(n)
    def head(bg, a, b, c=WHITE): d.rectangle((0, 0, w, 128), fill=bg); txt(d, (30, 50), a, fit(d, a, din, 62, w-60), c); txt(d, (31, 100), b, kr(28, 700), c)
    if n == "poster_descale":
        head(CHAR, "DESCALE EVERY SHIFT", "교대마다 스케일 제거"); d.ellipse((106, 170, 406, 470), outline=INK, width=10)
        for a in range(0, 360, 9):
            q = math.radians(a); e = 140-r.uniform(12, 52); d.polygon([(256+140*math.cos(q-.09), 320+140*math.sin(q-.09)), (256+e*math.cos(q), 320+e*math.sin(q)), (256+140*math.cos(q+.09), 320+140*math.sin(q+.09))], fill=(176, 120, 60))
        txt(d, (256, 322), "40 mm", din(52), INK, "mm"); lines(d, 40, 530, ["배관 안쪽이 40 mm 이상 줄면", "즉시 밸브를 닫고 보고한다.", "맨손으로 만지지 않는다."], kr(31, 500), INK, 48)
    elif n == "poster_evac":
        head(GREEN, "EVACUATION ROUTE", "대피 경로"); g = (90, 96, 90)
        for b in ((40, 210, 110, 270), (110, 218, 400, 262), (120, 262, 330, 330), (150, 330, 360, 540), (360, 400, 450, 500), (400, 218, 470, 380)): d.rectangle(b, outline=g, width=5)
        d.line((255, 430, 380, 440, 430, 330, 420, 240, 90, 240), fill=(190, 40, 30), width=9, joint="curve"); arrow(d, 82, 240, 26, 180, (190, 40, 30)); d.ellipse((245, 420, 267, 442), fill=BLUE); txt(d, (280, 402), "현 위치", kr(24, 700), BLUE); lines(d, 40, 600, ["경보가 울리면 로크 A로 이동", "승강 설비를 쓰지 않는다"], kr(30, 500), INK, 46)
    elif n == "poster_shift":
        txt(d, (30, 54), "SHIFT ROSTER", din(56), INK); txt(d, (32, 102), "야간 근무표   NB-7", kr(27, 500), (80, 80, 74)); names = ["한지오", "O. Lindqvist", "R. Amadi", "서도윤", "M. Kessler", "배이나"]
        for i in range(8): d.line((30, 150+i*66, 482, 150+i*66), fill=(120, 118, 108), width=2)
        for x in (30, 240, 322, 404, 482): d.line((x, 150, x, 612), fill=(120, 118, 108), width=2)
        for i, t in enumerate(("21", "22", "23")): txt(d, (281+i*81, 183), t, din(32), INK, "mm")
        for i, t in enumerate(names):
            txt(d, (42, 249+i*66), t, HAND(29), (40, 46, 78))
            for j in range(3):
                if j < 2-(i % 3 == 1): d.line((262+j*81, 252+i*66, 276+j*81, 266+i*66, 302+j*81, 232+i*66), fill=(40, 46, 78), width=5)
                elif j == 2 or True: d.line((262+j*81, 249+i*66, 300+j*81, 249+i*66), fill=(150, 40, 34), width=5)
        txt(d, (36, 662), "23일: C 구역 출입 금지", HAND(32), (150, 40, 34))
    elif n == "poster_lockout":
        head(RED, "LOCK OUT / TAG OUT", "작업 전 차단·잠금"); d.rounded_rectangle((176, 280, 336, 410), 14, fill=RED); d.arc((200, 180, 312, 380), 180, 360, fill=INK, width=20); d.ellipse((240, 318, 272, 350), fill=PAPER); d.rectangle((250, 340, 262, 382), fill=PAPER); lines(d, 40, 480, ["1  전원을 끊는다", "2  밸브를 잠근다", "3  잔압을 뺀다", "4  꼬리표를 건다"], kr(36, 700), INK, 58)
    elif n == "tag_maint":
        im.paste(AMBER, (0, 0, w, h)); d.ellipse((226, 26, 286, 86), fill=(40, 38, 34)); txt(d, (256, 150), "DO NOT OPERATE", din(54), INK, "mm"); txt(d, (256, 208), "정비 중 · 조작 금지", kr(36, 700), INK, "mm"); d.rectangle((34, 250, 478, 690), fill=PAPER)
        lines(d, 54, 296, ["설비   V-12 증기 차단", "사유   패킹 고착, 스케일", "작업   서도윤", "날짜   3.23"], HAND(35), (40, 46, 78), 62); d.line((50, 545, 462, 545), fill=INK, width=3); txt(d, (54, 594), "돌리면 다시 새어 나온다.", HAND(33), (150, 40, 34)); txt(d, (54, 640), "그래도 돌려야 지나간다.", HAND(33), (150, 40, 34))
    elif n == "tag_danger":
        im.paste(RED, (0, 0, w, h)); d.ellipse((226, 26, 286, 86), fill=(40, 38, 34)); txt(d, (256, 170), "DANGER", din(104), WHITE, "mm"); d.rectangle((34, 250, 478, 690), fill=PAPER); lines(d, 54, 304, ["이 배관 만지지 말 것.", "안쪽에서 두드리는", "소리가 난다.", "", "R. Amadi   3.22"], HAND(38), (40, 46, 78), 72)
    elif n == "sheet_log":
        txt(d, (30, 50), "COLUMN C-01  LOG", din(46), INK); d.line((28, 86, 484, 86), fill=INK, width=4); y = 124
        for a, b in (("02:10", "차압 1.8 bar"), ("02:40", "차압 2.6 bar"), ("03:10", "4.1. 세척 2회"), ("03:40", "세척수가 돌아오지 않음"), ("04:05", "바닥 진동, 주기 11초"), ("04:20", "주기 9초"), ("04:31", "7초"), ("04:40", "펌프를 껐는데 계속됨"), ("04:52", "사람 호흡과 같다")):
            txt(d, (34, y), a, din(30, "SemiBold"), INK); txt(d, (136, y), b, HAND(30), (40, 46, 78)); d.line((28, y+28, 484, y+28), fill=(168, 162, 146), width=2); y += 62
    else:
        head(BLUE, "VALVE V-12", "증기 차단 절차")
        d.ellipse((136, 170, 376, 410), outline=INK, width=16); d.ellipse((232, 266, 280, 314), fill=INK)
        for a in range(0, 360, 72): q = math.radians(a); d.line((256, 290, 256+112*math.cos(q), 290+112*math.sin(q)), fill=INK, width=12)
        d.arc((106, 140, 406, 440), 200, 330, fill=RED, width=12); arrow(d, 392, 222, 26, 62, RED); lines(d, 36, 492, ["① 압력계 확인", "② 시계 방향으로 끝까지", "③ 분출이 멎으면 통과", "④ 다시 열지 않는다"], kr(34, 700), INK, 54)
    # handling: folds, stains
    ov = Image.new("L", (w, h), 0); o = ImageDraw.Draw(ov); o.line((0, h//2, w, h//2+3), fill=60, width=3); o.line((w//2, 0, w//2+2, h), fill=40, width=3)
    for _ in range(5): x, y, q = r.uniform(0, w), r.uniform(0, h), r.uniform(20, 90); o.ellipse((x-q, y-q, x+q, y+q), fill=r.randint(14, 44))
    return Image.composite(Image.new("RGB", (w, h), (112, 86, 52)), im, ov.filter(ImageFilter.GaussianBlur(5)))
def aged(im, seed, n=5, a=(10, 26)):
    """Handling marks on a printed label: a few soft stains and scuffs."""
    w, h = im.size; r = random.Random(seed); ov = Image.new("L", (w, h), 0); o = ImageDraw.Draw(ov)
    for _ in range(n): x, y, q = r.uniform(0, w), r.uniform(0, h), r.uniform(.06, .30)*h; o.ellipse((x-q, y-q, x+q, y+q), fill=r.randint(*a))
    for _ in range(3): x, y = r.uniform(0, w), r.uniform(0, h); o.line((x, y, x+r.uniform(-.3, .3)*w, y+r.uniform(-.2, .2)*h), fill=60, width=max(1, h//90))
    return Image.composite(Image.new("RGB", (w, h), (112, 90, 60)), im, ov.filter(ImageFilter.GaussianBlur(h*.012)))
def bars(d, x, y, w, h, seed, c):
    r = random.Random(seed); e = x+w
    while x < e: q = r.choice((1, 1, 2, 3))*w/110; d.rectangle((x, y, min(e, x+q), y+h), fill=c); x += q+r.choice((1, 2, 2, 3))*w/110
def rack(k, w, h):
    im = Image.new("RGB", (w, h), (206, 208, 200)); d = ImageDraw.Draw(im); d.rectangle((0, 0, w, 26), fill=BLUE); d.rectangle((0, h-14, w, h), fill=BLUE); txt(d, (44, 118), k["text"], din(122), INK); txt(d, (48, 208), k["sub"], kr(42, 500), (70, 74, 72))
    glyph(d, "cold", w-128, 122, 74, BLUE, (206, 208, 200)); return aged(im, k["id"], 4)
def label(k, w, h):
    """Small printed labels: reagent / box label (lbl), drawer and tube strip (strip), gas cylinder band (cyl), A4 forms (form). Drawn at 4x."""
    S = 4 if w < 500 else 2; W, Q = w*S, h*S; n = k["kind"]; tone = dict(BLUE=BLUE, RED=RED, AMBER=AMBER, GREEN=GREEN).get(k["zone"], CHAR); im = Image.new("RGB", (W, Q), PAPER); d = ImageDraw.Draw(im); u = Q/100
    if n == "lbl":
        d.rectangle((0, 0, W, 17*u), fill=tone); txt(d, (5*u, 9*u), "NB-7  ASSAY LAB", din(int(11*u), "SemiBold"), INK if tone == AMBER else WHITE); txt(d, (6*u, 38*u), k["text"], fit(d, k["text"], din, int(30*u), W-12*u), INK); txt(d, (6*u, 62*u), k["sub"], fit(d, k["sub"], lambda z: kr(z, 500), int(17*u), W-12*u), INK)
        bars(d, 6*u, 75*u, W*.46, 17*u, k["id"], INK); txt(d, (W-6*u, 84*u), "2.14", din(int(14*u), "Light"), (70, 70, 66), "rm")
    elif n == "strip":
        d.rectangle((2*u, 5*u, W-2*u, 95*u), outline=INK, width=int(3*u)); K = k["id"][0] == "K"; r = W*(.74 if K else .93)
        txt(d, (12*u, 38*u), k["text"], fit(d, k["text"], din, int(48*u), r-12*u), INK); txt(d, (12*u, 74*u), k["sub"], fit(d, k["sub"], lambda z: kr(z, 500), int(27*u), r-12*u), (60, 60, 56))
        if K: bars(d, W*.77, 16*u, W*.19, 68*u, k["id"], INK)
    elif n == "cyl":
        im.paste(tone, (0, 0, W, Q)); d.rectangle((0, 30*u, W, 70*u), fill=(212, 210, 200)); txt(d, (W/2, 51*u), k["text"], din(int(36*u)), INK, "mm"); c = INK if tone == AMBER else WHITE; txt(d, (W/2, 15*u), "COMPRESSED GAS", din(int(17*u), "SemiBold"), c, "mm"); txt(d, (W/2, 85*u), k["sub"], din(int(17*u), "SemiBold"), c, "mm")
    else:
        g = (168, 164, 150); m = 5*u; txt(d, (m, 6*u), k["text"], din(int(5.4*u)), INK); txt(d, (m, 11.4*u), k["sub"]+"   NB-7", kr(int(2.8*u), 500), (80, 80, 74)); d.line((m, 14.5*u, W-m, 14.5*u), fill=INK, width=int(.5*u)); r = random.Random(k["id"]); hand = (40, 46, 78)
        if k["id"] == "form_assay":
            for i, t in enumerate(("시료   S-0419", "채취   C-01 내부, 38 mm", "담당   R. Amadi")): txt(d, (m, (18.5+4.2*i)*u), t, kr(int(2.8*u), 500), INK)
            x0, y0, x1, y1 = m+2*u, 33*u, W-m, 57*u; d.rectangle((x0, y0, x1, y1), outline=INK, width=int(.35*u))
            for q, v in ((.03, .9), (.06, .3), (.21, .42), (.23, .95), (.25, .3), (.46, .33), (.88, .60), (.90, .5), (.92, .42), (.94, .34)): x = x0+(x1-x0)*q; d.line((x, y1, x, y1-(y1-y0)*v), fill=INK if q < .8 else RED, width=int(.45*u))
            d.ellipse((x0+(x1-x0)*.83, 40*u, x1-.5*u, 58.5*u), outline=(150, 40, 34), width=int(.5*u))
            for i, (a, b) in enumerate((("NaCl", "61.2 %"), ("CaSO4", "22.8 %"), ("SiO2", "9.1 %"), ("미확인", "6.9 %"))): y = (62+4.4*i)*u; txt(d, (m, y), a, kr(int(2.8*u), 500), INK); txt(d, (W*.52, y), b, din(int(3.0*u), "SemiBold"), RED if i == 3 else INK); d.line((m, y+2.2*u, W-m, y+2.2*u), fill=g, width=int(.2*u))
            txt(d, (m, 86*u), "떼어 낸 조각이", kr(int(3.8*u), 300), hand); txt(d, (m, 91.5*u), "다음 날 더 무거웠다.", kr(int(3.8*u), 300), hand)
        else:
            for i in range(17):
                y = (19+4.2*i)*u; d.line((m, y+2.1*u, W-m, y+2.1*u), fill=g, width=int(.2*u)); txt(d, (m, y), ("P-101", "P-102", "P-103", "V-08", "V-12", "E-201", "C-01", "TK-3", "MB-1", "SUMP", "FAN 2", "FAN 3", "T-05", "T-06", "T-07", "LOCK", "UPS")[i], din(int(2.9*u), "SemiBold"), INK)
                for j in range(3):
                    x = W*(.44+.17*j); d.rectangle((x, y-1.3*u, x+2.6*u, y+1.3*u), outline=INK, width=int(.25*u))
                    if j < 2 and r.random() < .86: d.line((x-.3*u, y, x+1.2*u, y+1.4*u, x+3.4*u, y-2.2*u), fill=hand, width=int(.55*u), joint="curve")
                    elif j < 2 or i in (1, 6, 14): d.line((x-.2*u, y-1.5*u, x+2.9*u, y+1.6*u), fill=(150, 40, 34), width=int(.6*u))
            txt(d, (m, 94*u), "3교대: 아무도 안 옴", kr(int(3.8*u), 300), (150, 40, 34))
        d.line((0, Q/2, W, Q/2+2), fill=(186, 178, 158), width=int(.4*u))
    return aged(im.resize((w, h), Image.LANCZOS), k["id"], 4, (8, 22))
A = Image.new("RGB", (4096, 4096), (120, 118, 110))
for k in D:
    x, y, w, h = k["rect"]; A.paste({"icon": icon, "sheet": sheet, "rack": rack, "lbl": label, "strip": label, "cyl": label, "form": label}.get(k["kind"], wide)(k, w, h), (x, y))
A.save(os.path.join(H, "out", "T_Signs_C.png"), compress_level=1); A.resize((1600, 1600), Image.LANCZOS).save(os.path.join(H, "out", "sheet_signs.jpg"), quality=88)
