"""Contact sheets and picture statistics for captures.
python Tests/look.py sheet <capture folder> [cols] [filter]     -> <folder>/sheet_*.jpg
python Tests/look.py pair <capture.png> <reference> <out.jpg>   -> side by side with luminance numbers
python Tests/look.py stats <files...>"""
import glob, os, sys
import numpy as np
from PIL import Image, ImageDraw
def stats(p):
    a = np.asarray(Image.open(p).convert("RGB").resize((640, 360)), np.float32)/255; l = np.where(a <= .04045, a/12.92, ((a+.055)/1.055)**2.4) @ np.array([.2126, .7152, .0722]); s = a.max(2)-a.min(2); g = l**(1/2.2)
    return dict(median=float(np.median(g)), p5=float(np.percentile(g, 5)), p95=float(np.percentile(g, 95)), black=float((a.max(2) < .02).mean()), clip=float((a.min(2) > .98).mean()), sat=float(s.mean()))
f = lambda d: " ".join(f"{k} {v:.2f}" for k, v in d.items())
m = sys.argv[1]
if m == "stats": [print(os.path.basename(p), f(stats(p))) for q in sys.argv[2:] for p in sorted(glob.glob(q))]
elif m == "pair":
    a, b = Image.open(sys.argv[2]).convert("RGB"), Image.open(sys.argv[3]).convert("RGB"); w = 960; a, b = [i.resize((w, int(i.height*w/i.width))) for i in (a, b)]; o = Image.new("RGB", (w*2, max(a.height, b.height)+24)); o.paste(a, (0, 24)); o.paste(b, (w, 24)); d = ImageDraw.Draw(o); d.text((6, 6), "NB-7  "+f(stats(sys.argv[2])), fill="white"); d.text((w+6, 6), "REFERENCE  "+f(stats(sys.argv[3])), fill="white"); o.save(sys.argv[4], quality=90); print(sys.argv[4])
else:
    d = sys.argv[2]; cols = int(sys.argv[3]) if len(sys.argv) > 3 else 2; fl = sys.argv[4] if len(sys.argv) > 4 else ""; fs = [p for p in sorted(glob.glob(d+"/*.png")) if fl in os.path.basename(p)]; w = 1900//cols; h = w*9//16; n = cols*(3 if cols == 2 else 4)
    for k in range(0, len(fs), n):
        g = fs[k:k+n]; o = Image.new("RGB", (w*cols, (h+16)*((len(g)+cols-1)//cols))); t = ImageDraw.Draw(o)
        for i, p in enumerate(g): x, y = i % cols*w, i//cols*(h+16); o.paste(Image.open(p).convert("RGB").resize((w, h), Image.LANCZOS), (x, y+16)); s = stats(p); t.text((x+4, y+2), f"{os.path.basename(p)[:-4]}  med {s['median']:.2f} p95 {s['p95']:.2f} black {s['black']:.2f} clip {s['clip']:.2f}", fill="white")
        q = f"{d}/sheet_{k//n}.jpg"; o.save(q, quality=88); print(q, len(g))
