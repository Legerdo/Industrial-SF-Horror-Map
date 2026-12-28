"""Decal and particle atlases for NB-7 (original work).
T_Dcl_Mask  4096, 4x4 cells: R opacity, G tone variation, B relief height  (grime, leaks, scale, prints)
T_Dcl_Paint 4096, 4x4 cells: R opacity of worn floor/wall paint, G wear noise (stencils)
T_Smoke     1024, 2x2 puffs: R density, GB light-facing normal
Image up is world up on walls (the decal material turns the engine's sideways UVs). fbm an=(small, 1) or (1, large): grain stretched along the picture height, as runs, furrows and fingers need it."""
import os, math, sys
import numpy as np
from scipy import ndimage as ndi
from PIL import Image, ImageDraw, ImageFont
O = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); S = 1024; F = "C:/Windows/Fonts/"
yy, xx = np.mgrid[0:S, 0:S].astype(np.float32)/S
def fbm(beta, lo, hi, seed, n=S, an=(1, 1)):
    r = np.random.default_rng(seed); fx = np.fft.rfftfreq(n, 1/n)[None, :]*an[0]; fy = np.fft.fftfreq(n, 1/n)[:, None]*an[1]; f = np.hypot(fx, fy)
    x = np.fft.irfft2(np.fft.rfft2(r.standard_normal((n, n)))*np.where((f >= lo) & (f <= hi), np.maximum(f, 1e-6)**(-beta/2), 0), s=(n, n)); return ((x-x.mean())/x.std()).astype(np.float32)
def ss(a, b, x): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
def edge(m=.06): return ss(0, m, xx)*ss(0, m, 1-xx)*ss(0, m, yy)*ss(0, m, 1-yy)
def smooth_walk(r, n, scale):
    """Slow random path: every run of water finds its own way down."""
    k = max(3, int(n/scale)); return np.interp(np.arange(n), np.linspace(0, n, k), np.cumsum(r.normal(0, 1, k))-np.linspace(0, 1, k)*0).astype(np.float32)
def leak(seed, n, wide, top=.03, long=(.35, .95)):
    """Runs down a wall: each with its own start, path, width and breaks, gathered in a few bundles. Vertical everywhere."""
    r = np.random.default_rng(seed); a = np.zeros((S, S), np.float32); hubs = r.normal(0, wide, max(2, n//4)); y = np.arange(S)/S
    for i in range(n):
        x0 = .5+(r.choice(hubs)+r.normal(0, wide*.28) if n > 3 else r.normal(0, wide)); t0 = top+r.random()**2*.16*(wide > .1); w = r.uniform(.0016, .0070)*(1 if r.random() < .75 else 2.6); L = r.uniform(*long)*r.uniform(.5, 1); k = r.uniform(.25, 1); p = x0+ndi.gaussian_filter1d(smooth_walk(r, S, 46), 14)*.0011
        t = np.clip((y-t0)/L, 0, 1.2); wd = w*(1.25-.75*np.minimum(t, 1))*(1+.35*np.sin(y*r.uniform(20, 60)+r.uniform(0, 6))*r.random()); amp = k*ss(0, .025, y-t0)*(1-t.clip(0, 1))**.75*(.55+.45*u01(ndi.gaussian_filter1d(r.normal(0, 1, S), 22)))
        a = np.maximum(a, amp[:, None]*np.exp(-((xx-p[:, None])/wd[:, None])**2).astype(np.float32))
    src = np.exp(-((xx-.5)/(wide*1.7+.03))**2-((yy-top-.02)/.05)**2)*(.30+.70*u01(fbm(1.5, 6, 400, seed+7)))*ss(-1.6, .6, fbm(2.6, 2, 14, seed+8, an=(1, .2))); g = u01(fbm(1.7, 4, 400, seed+1, an=(.22, 1))); veil = ndi.gaussian_filter(a, (34, 7))*.85
    return np.clip(np.maximum(np.maximum(a, veil), src)*(.40+.75*g), 0, 1)*edge(.05), g, a
def u01(x): a, b = np.percentile(x, [1, 99]); return np.clip((x-a)/(b-a), 0, 1)
def blob(seed, thr, rough=.5, r0=.36, soft=.12):
    n = fbm(2.3, 1, 200, seed); d = np.hypot(xx-.5, yy-.5)+n*.055*rough*2; return 1-ss(r0-soft, r0, d)
def footprint(cx, cy, ang, left, L=.142, seed=0, strength=1, smear=0):
    """One boot print: sole outline with waist and separate heel block, chevron lugs with a rim, pressed unevenly, optionally dragged along the step."""
    r = np.random.default_rng(seed); c, s = math.cos(ang), math.sin(ang); dx, dy = xx-cx, yy-cy; w, u = (dx*c+dy*s)/L*(1 if left else -1), .5-(-dx*s+dy*c)/L      # w to the outer side, u 0 heel .. 1 toe
    hw = np.interp(u, [-.01, .02, .09, .20, .30, .42, .55, .70, .82, .92, .98, 1.01], [0, .070, .112, .118, .104, .088, .112, .150, .146, .110, .055, 0]); mid = np.interp(u, [0, .3, .5, .75, 1], [0, .004, .016, .010, -.022]); d = (hw-np.abs(w-mid))*L*S      # texels inside the outline
    sole = ss(0, 1.6, d); lug = np.where(u > .40, (u*10.5+np.abs(w-mid)*4.2) % 1, (u*9.0+.25) % 1); tread = np.maximum(ss(.28, .40, lug)*ss(1.0, .90, lug), ss(5.0, 3.2, d)); tread = tread*ss(.004, .012, np.abs(w-mid)+(u < .40)); gap = ss(.015, .028, np.abs(u-.365)); tread = tread*gap
    p = r.uniform(-.5, .5); press = ss(-1.1, .55, fbm(2.2, 4, 60, 700+seed)*.75+fbm(1.2, 30, 400, 720+seed)*.35+(u-.5)*3.0*p+.35-(1-strength)*1.1-ss(.44, .36, np.abs(u-.36)+.32)*0); a = sole*(.10+.90*tread)*press*strength
    if smear: k = [np.roll(np.roll(a, int(round(-c*0+q*s*smear*S)), 1), int(round(q*c*smear*S)), 0)*(1-.8*q) for q in np.linspace(0, 1, 14)]; a = np.maximum(a*.55, np.mean(k, 0)*1.25)
    return a.astype(np.float32)
def scrape(r, path, width, t0, t1, seed, bite=.4):
    """Scrape along y: a bundle of fine furrows inside one uneven track that fades in and out and skips where it had no contact."""
    t = np.clip((yy-t0)/(t1-t0), 0, 1); d = (xx-path)/(width*(.55+.45*np.sin(np.pi*t))+1e-5); fur = np.clip(.45+.40*fbm(.6, 30, 512, seed, an=(1, 26)), 0, 1); skip = ss(-1.5+bite, .3+bite, fbm(1.8, 3, 160, seed+1, an=(.5, 1)))
    return np.exp(-np.abs(d)**3)*fur*skip*ss(0, .22, t)*ss(0, .35, 1-t)*(yy > t0)*(yy < t1)
def masks():
    A = np.zeros((4*S, 4*S, 3), np.uint8); cells = []
    for q in ((1, 7, .035), (2, 30, .17), (3, 3, .014)): a, g, h = leak(*q); cells.append((a, g, h*.4))
    a, g, h = leak(4, 64, .26, .0, (.12, .7)); cells.append((a, g, h*.2))                                                       # 3 wide wash
    n = u01(fbm(1.6, 3, 400, 21)); b = blob(22, 0); cells.append((b*(.35+.65*n), n, b*0))                                           # 4 oil stain
    b = np.maximum(blob(23, 0, .8, .30), blob(24, 0, 1.1, .22)*.8); spl = (fbm(1.0, 20, 200, 25) > 2.4)*ss(.5, .2, np.hypot(xx-.5, yy-.5)); cells.append((np.clip(b+ndi.gaussian_filter(spl.astype(np.float32), 1.5), 0, 1)*edge(), n, b*0))   # 5 spill
    g = u01(fbm(1.0, 30, 512, 27)); t = 0      # 6 drying rings: each a thin rim with its own outline and centre, sharp outside, thinning inwards, open in places
    for q, (cx, cy, r0, w, k) in enumerate(((.50, .50, .405, .0085, 1), (.51, .485, .372, .0050, .5), (.47, .52, .318, .0110, .75), (.56, .47, .225, .0060, .5), (.42, .56, .150, .0100, .6), (.63, .40, .085, .0060, .5))):
        d = np.hypot(xx-cx, yy-cy)+fbm(3.2, 1, 12, 260+q)*.026*(r0/.4)**.5+fbm(2.3, 12, 70, 280+q)*.0028; t = np.maximum(t, k*ss(-.7, .9, fbm(2.8, 1, 9, 630+q))*(ss(.0035, -.001, d-r0)*np.exp(np.minimum(d-r0, 0)/w)+.16*ss(0, -.05, d-r0)*np.exp(np.minimum(d-r0, 0)/.05)))
    film = ss(.40, .15, np.hypot(xx-.5, yy-.5))*.20*ss(-.2, 1.6, fbm(2.2, 2, 120, 61)); cells.append((np.clip((t+film)*(.45+.85*g), 0, 1)*edge(), g, t*g))   # 6 mineral tide rings
    n = fbm(1.9, 3, 500, 28); c = ss(.1, .9, n+1.9-np.hypot(xx-.5, yy-.5)*6.4); g = u01(fbm(1.3, 8, 500, 29)); cells.append((c*(.5+.5*g)*edge(), g, c*(.3+.7*g)))   # 7 salt crust
    f = np.zeros((S, S), np.float32)
    for i, (x, y, a, k, sm) in enumerate(((.555, .885, .10, 1, 0), (.440, .665, -.16, .86, .030), (.548, .440, .05, .66, 0), (.452, .235, -.09, .46, .055), (.545, .070, .15, .30, 0))): f = np.maximum(f, footprint(x, y, a, i % 2 == 1, seed=i, strength=k, smear=sm))
    g = u01(fbm(1.4, 8, 400, 30)); cells.append((np.clip(f, 0, 1)*(.55+.45*ss(.15, .55, g))*edge(.012), g, f*0))      # 8 boot prints walking up
    r = np.random.default_rng(31); sway = .5+.045*np.sin(yy*3.6+.5)+fbm(3, 1, 4, 31)*.010; h = 0
    for q, (dx, w, t0, t1, k) in enumerate(((-.145, .016, .05, .74, .8), (-.112, .006, .22, .60, 1), (.020, .010, .30, .97, .7), (.128, .022, .10, .88, .9), (.171, .005, .42, .80, 1))): h = np.maximum(h, k*scrape(r, sway+dx+.03*r.normal()*(yy-.5)**2*4, w, t0, t1, 320+q*3))
    st = u01(fbm(1.8, 2, 300, 32)); band = ss(.24, .10, np.abs(xx-sway))*ss(-.2, 1.6, fbm(2.3, 2, 160, 33, an=(.30, 1)))*ss(.02, .30, yy)*ss(.02, .35, 1-yy)*.30; cells.append((np.clip(np.maximum(h, band), 0, 1)*edge(.03), st, h*.5))   # 9 drag trail
    h = np.zeros((S, S), np.float32)
    for i, (x0, L) in enumerate(((.33, .72), (.42, .84), (.51, .86), (.60, .76), (.71, .5))): px = x0+.10*yy*(i-2)*.4+.04*np.sin(yy*4); h = np.maximum(h, np.exp(-((xx-px)/.021)**2)*ss(.10, .16, yy)*(1-ss(L*.6, L, yy)))
    palm = np.exp(-((xx-.5)/.15)**4-((yy-.15)/.09)**4)*.8; st = u01(fbm(1.7, 3, 400, 33, an=(.1, 1))); cells.append((np.maximum(h, palm)*(.3+.7*st), st, h*0))   # 10 hand smear
    n = fbm(2, 2, 300, 34); d = np.hypot(xx-.5, yy-.5); cells.append((np.clip(np.exp(-(d/.2)**2)*(1.1+.3*n), 0, 1)*ss(.5, .34, d), u01(n), d*0))   # 11 soot / heat
    def water(balls, seed, k=.10):      # R = depth: 0 at the shore, 1 where it covers everything; a few shallow lobes that ran together
        f = sum(np.exp(-(((xx-x)*.94)**2+(yy-y)**2)/(2*q*q)) for x, y, q in balls); return np.clip((f+fbm(3.0, 1, 24, seed)*k+fbm(2.2, 14, 120, seed+1)*.022-.50)/.40, 0, 1)
    b = water(((.46, .52, .155), (.62, .44, .110), (.34, .40, .085), (.52, .70, .070)), 35)*edge(.05); cells.append((b, u01(fbm(2, 3, 80, 36)), b))     # 12 puddle
    b = water(((.45, .60, .130), (.56, .38, .125), (.72, .26, .055), (.33, .74, .070), (.66, .55, .060)), 37, .11)*edge(.05); cells.append((b, u01(fbm(2, 3, 80, 38)), b))   # 13 puddle 2
    g = fbm(1.7, 3, 500, 39); c = ss(.5, 1.5, g+1.5-6*np.minimum(yy, 1-yy)*0-5.5*yy)*ss(0, .035, yy+g*.006); cells.append((c*ss(0, .05, xx)*ss(0, .05, 1-xx), u01(g), c))    # 14 edge dirt (dense at top edge)
    r = np.random.default_rng(40); sc = np.zeros((S, S), np.float32); Y, X = yy, xx
    for q in range(12):      # 15 gouges: short bites in two directions, each a bruised groove with broken rims
        a = (.35 if q % 3 else 1.75)+r.normal(0, .13); c, s_ = math.cos(a), math.sin(a); x0, y0 = r.normal(.5, .15), r.normal(.5, .15); u, v = (X-x0)*c+(Y-y0)*s_, -(X-x0)*s_+(Y-y0)*c; L = r.uniform(.035, .11)*(1.5 if q < 2 else 1); t = u/L; v = v-r.normal(0, .10)*L*(t*t); w = r.uniform(.0022, .0060)*np.sqrt(np.clip(1-t*t, 1e-4, 1))*(.7+.3*np.sin(t*9+q)); br = fbm(1.6, 15, 300, 400+q)*.35; sc = np.maximum(sc, ss(1.25, .55, np.abs(v)/w+br)*(np.abs(t) < 1)*r.uniform(.55, 1)); sc = np.maximum(sc, ss(6, 1, np.abs(v)/w+br*2.5)*(np.abs(t) < 1)*.22)
    dust = ss(.40, .05, np.hypot(xx-.5, yy-.5)+fbm(2.4, 2, 80, 42)*.05)*ss(-.2, 1.8, fbm(1.7, 4, 400, 43))*.35; cells.append((np.maximum(sc, dust)*edge(), u01(fbm(1.5, 4, 300, 41)), sc))   # 15 gouges
    for i, (a, g, h) in enumerate(cells): A[i//4*S:(i//4+1)*S, i % 4*S:(i % 4+1)*S] = np.uint8(np.clip(np.stack([a, g, h], -1), 0, 1)*255)
    Image.fromarray(A).save(os.path.join(O, "T_Dcl_Mask.png"), compress_level=1); return Image.fromarray(A)
def paint():
    def din(s):
        f = ImageFont.truetype(F+"bahnschrift.ttf", s); f.set_variation_by_name("Bold"); return f
    P = Image.new("L", (4*S, 4*S), 0); d = ImageDraw.Draw(P)
    def T(i, t, s, dx=0, dy=0): d.text((i % 4*S+S/2+dx, i//4*S+S/2+dy), t, font=din(s), fill=255, anchor="mm")
    for i, t in enumerate("ABCDEF"): T(i, t, 1050, 0, 40)
    y = S; x = 3*S; [d.polygon([(x+a, y+S-60), (x+a+130, y+S-60), (x+a+130+420, y+60), (x+a+420, y+60)], fill=255) for a in range(-520, S, 260)]; d.rectangle((x-1, y, x, y+S), fill=0)     # 7 hazard hatch
    d.rectangle((2*S, S, 3*S-1, 2*S-1), fill=0)
    x, y = 2*S, S; d.polygon([(x+512, y+90), (x+880, y+500), (x+660, y+500), (x+660, y+930), (x+364, y+930), (x+364, y+500), (x+144, y+500)], fill=255)   # 6 arrow
    y = 2*S
    T(8, "KEEP", 330, 0, -170); T(8, "CLEAR", 330, 0, 170); T(9, "L1", 720); T(10, "L2", 720); T(11, "C-01", 430)
    y = 3*S; [d.rectangle((0+a, y+400, a+170, y+624), fill=255) for a in range(0, S, 256)]                                                                                  # 12 dashed line
    x = S; d.rectangle((x, y+430, x+S, y+594), fill=255)                                                                                                                                 # 13 solid line
    x = 2*S; d.ellipse((x+90, y+90, x+934, y+934), outline=255, width=70); T(14, "7", 640, 0, 25)
    T(15, "NB-7", 400)
    a = np.asarray(P, np.float32)/255
    n = np.tile(fbm(1.5, 3, 500, 51), (4, 4)); fine = np.tile(fbm(.9, 40, 512, 52), (4, 4)); w = ss(-1.5, -.9, n+fine*.45); g = np.tile(u01(fbm(1.3, 6, 400, 53)), (4, 4))
    out = np.uint8(np.clip(np.stack([a*w, g, a], -1), 0, 1)*255); Image.fromarray(out).save(os.path.join(O, "T_Dcl_Paint.png"), compress_level=1); return Image.fromarray(out)
def smoke():
    """Four puffs, each integrated through a real 3D density: thin torn edges, soft core; GB = side the surface faces (weighted by what is seen from the front)."""
    n, m = 512, 176; A = np.zeros((1024, 1024, 3), np.uint8); f = [np.fft.fftfreq(m)*m]*2+[np.fft.rfftfreq(m)*m]; K = np.sqrt(sum(q**2 for q in np.meshgrid(*f, indexing='ij'))); K[0, 0, 0] = 1
    c = (np.arange(m)+.5)/m*2-1; Y, X, Z = np.meshgrid(c, c, c, indexing='ij'); e = np.minimum(1-np.abs(X[..., 0]), 1-np.abs(Y[..., 0]))
    def noise(r, k0, p): q = np.fft.irfftn(np.fft.rfftn(r.standard_normal((m, m, m)))*np.where(K < k0, 0, K**-p), s=(m, m, m)); return q/q.std()
    for i in range(4):
        r = np.random.default_rng(160+i); low, hi = noise(r, 1.5, 2.6), noise(r, 7, 2.1); wx, wy = noise(r, 1.5, 2.8)*.10, noise(r, 1.5, 2.8)*.10; R = np.sqrt((X*1.02+wx)**2+(Y*1.02+wy)**2+(Z*1.1)**2)
        d = np.clip((.62-R)*2.2+low*.30+hi*.13, 0, 1)**1.35; dz = 2/m; tau = np.cumsum(d[..., ::-1], 2)[..., ::-1]*dz*5; seen = np.exp(-tau*1.6)*d; s_ = ndi.gaussian_filter(d, 2.2); gy, gx = np.gradient(s_, axis=0), np.gradient(s_, axis=1); w = seen.sum(2)+1e-4
        a = 1-np.exp(-d.sum(2)*dz*2.6); nx, ny = -(gx*seen).sum(2)/w*16, -(gy*seen).sum(2)/w*16; l = np.maximum(1, np.hypot(nx, ny)); a = a/a.max()*np.clip(e/.10, 0, 1)
        up = lambda q: ndi.zoom(q, n/m, order=3)[:n, :n]; A[i//2*n:(i//2+1)*n, i % 2*n:(i % 2+1)*n] = np.uint8(np.clip(np.stack([up(a), .5+.5*up(ndi.gaussian_filter(nx/l, 1)), .5+.5*up(ndi.gaussian_filter(ny/l, 1))], -1), 0, 1)*255)
    Image.fromarray(A).save(os.path.join(O, "T_Smoke.png"), compress_level=1); return Image.fromarray(A)
import sys
if "smoke" in sys.argv: smoke(); sys.exit()
if "masks" in sys.argv: masks(); sys.exit()
a, b, c = masks(), paint(), smoke(); X = Image.new("RGB", (2400, 800)); [X.paste(k.resize((800, 800), Image.LANCZOS), (i*800, 0)) for i, k in enumerate((a, b, c))]; X.save(os.path.join(O, "sheet_decals.jpg"), quality=86)
