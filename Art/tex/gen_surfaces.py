"""Procedural tileable PBR sources for NB-7 (original work, numpy only).
usage: python gen_surfaces.py <set> ...   sets: chips paint metal rust grime plate foil rubber growth fabric galv
Every map is periodic. Normals are DirectX convention (green down) for Unreal."""
import sys, os, time
import numpy as np
from scipy import ndimage as ndi
from scipy.spatial import cKDTree, Delaunay
from PIL import Image
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "out"); os.makedirs(OUT, exist_ok=True)
N = 2048
rng = np.random.default_rng(97)

def fbm(beta=2.0, lo=1, hi=1e9, n=N, aniso=(1, 1), seed=None):
    """Periodic noise with 1/f^beta power spectrum between lo..hi cycles per tile, normalised to mean 0 std 1."""
    r = np.random.default_rng(seed) if seed is not None else rng
    fx = np.fft.rfftfreq(n, 1/n)[None, :]*aniso[0]; fy = np.fft.fftfreq(n, 1/n)[:, None]*aniso[1]; f = np.hypot(fx, fy)
    a = np.where((f >= lo) & (f <= hi), np.maximum(f, 1e-6)**(-beta/2), 0); F = np.fft.rfft2(r.standard_normal((n, n)).astype(np.float32))*a
    x = np.fft.irfft2(F, s=(n, n)).astype(np.float32); return (x-x.mean())/(x.std()+1e-9)
def u(x, lo=1, hi=99):
    a, b = np.percentile(x[::4, ::4], [lo, hi]); return np.clip((x-a)/(b-a), 0, 1).astype(np.float32)
def rank(x):
    """Map to a uniform 0..1 distribution so that threshold t covers exactly t of the area."""
    h, e = np.histogram(x, 4096); c = np.cumsum(h)/x.size; return np.interp(x, e[1:], c).astype(np.float32)
def ss(a, b, x): t = np.clip((x-a)/(b-a), 0, 1); return t*t*(3-2*t)
def warp(x, amt, beta=2.6, lo=2, hi=60, seed=1):
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); return ndi.map_coordinates(x, [(yy+fbm(beta, lo, hi, seed=seed)*amt) % N, (xx+fbm(beta, lo, hi, seed=seed+1)*amt) % N], order=1, mode='grid-wrap')
def rough(beta, lo, hi, amt, seed, split=36):
    """Fractal noise whose large shapes are warped but whose grain stays isotropic (no marbled swirls)."""
    z = np.random.default_rng(seed).standard_normal((N, N)).astype(np.float32); fx = np.fft.rfftfreq(N, 1/N)[None, :]; fy = np.fft.fftfreq(N, 1/N)[:, None]; f = np.hypot(fx, fy); Z = np.fft.rfft2(z)
    a = np.where((f >= lo) & (f <= hi), np.maximum(f, 1e-6)**(-beta/2), 0); k = 1/(1+(f/split)**4)
    low = np.fft.irfft2(Z*a*k, s=(N, N)).astype(np.float32); high = np.fft.irfft2(Z*a*(1-k), s=(N, N)).astype(np.float32)
    x = warp(low, amt, seed=seed+1000)+high; return (x-x.mean())/(x.std()+1e-9)
def worley(count, k=2, seed=3, jitter=None):
    p = np.random.default_rng(seed).random((count, 2))*N; t = cKDTree(p, boxsize=N); yy, xx = np.mgrid[0:N, 0:N]
    d, i = t.query(np.stack([yy.ravel(), xx.ravel()], 1), k=k, workers=6); return d.reshape(N, N, k).astype(np.float32), i.reshape(N, N, k)
def normal(h, strength):
    """h in texels of height; returns encoded DX normal."""
    dx = (np.roll(h, -1, 1)-np.roll(h, 1, 1))*.5*strength; dy = (np.roll(h, -1, 0)-np.roll(h, 1, 0))*.5*strength
    l = np.sqrt(dx*dx+dy*dy+1); return np.stack([-dx/l, -dy/l, 1/l], -1)*.5+.5
def blur(x, s): return ndi.gaussian_filter(x, s, mode='wrap')
def scratches(count, length=(60, 500), width=(.5, 1.4), seed=5, angle=None, n=N):
    """Fine periodic scratches, anti-aliased by supersampled splatting."""
    r = np.random.default_rng(seed); im = np.zeros((n, n), np.float32)
    for _ in range(count):
        L = r.uniform(*length); a = r.uniform(0, np.pi) if angle is None else r.normal(*angle); x, y = r.random(2)*n; m = int(L*2); t = np.linspace(0, 1, m); c = r.normal(0, .12)
        px = x+np.cos(a+c*t)*L*t; py = y+np.sin(a+c*t)*L*t; w = r.uniform(.25, 1)*np.sin(np.pi*np.clip(t*1.02, 0, 1))**.4*.5
        ix, iy = np.floor(px).astype(int), np.floor(py).astype(int); fx, fy = px-ix, py-iy
        for dx, dy, q in ((0, 0, (1-fx)*(1-fy)), (1, 0, fx*(1-fy)), (0, 1, (1-fx)*fy), (1, 1, fx*fy)): np.add.at(im, ((iy+dy) % n, (ix+dx) % n), w*q)
    return np.clip(im, 0, 1)
def handling(groups, count=(3, 9), length=(22, 105), spread=16, width=(.35, 1), seed=6, along=None):
    """Handling marks: short, slightly curved, tapered scratches in small bundles that share one direction, with clean paint between the bundles. along: main direction of a rubbed surface, None = every bundle its own."""
    r = np.random.default_rng(seed); im = np.zeros((N, N), np.float32)
    for _ in range(groups):
        a0 = r.uniform(0, np.pi) if along is None or r.random() < .25 else r.normal(along, .16); x0, y0 = r.random(2)*N; k = r.uniform(.35, 1); sp = spread*r.uniform(.5, 1.7); bow = r.normal(0, .10)
        for _ in range(r.integers(*count)):
            L = r.uniform(*length)*k; a = a0+r.normal(0, .07); u, v = r.normal(0, sp*.9), r.normal(0, sp); m = int(L*2.5)+4; t = np.linspace(0, 1, m); b = a+bow*(t-.5)
            px = x0+np.cos(a0)*u-np.sin(a0)*v+np.cos(b)*L*(t-.5); py = y0+np.sin(a0)*u+np.cos(a0)*v+np.sin(b)*L*(t-.5); w = r.uniform(*width)*np.sin(np.pi*t)**.7*(.6+.4*np.sin(t*r.uniform(4, 17)+r.uniform(0, 6)))*.55
            ix, iy = np.floor(px).astype(int), np.floor(py).astype(int); fx, fy = px-ix, py-iy
            for dx, dy, q in ((0, 0, (1-fx)*(1-fy)), (1, 0, fx*(1-fy)), (0, 1, (1-fx)*fy), (1, 1, fx*fy)): np.add.at(im, ((iy+dy) % N, (ix+dx) % N), w*q)
    return np.clip(im, 0, 1)
def crumple(count, seed, amp, bend=16):
    """Crumpled sheet: flat triangles between random points of uneven density and height. The fold angles differ from fold to fold, so no net of equal cells; a slow warp bends the folds. Returns the height in texels."""
    r = np.random.default_rng(seed); dens = rank(fbm(2.4, 1, 8, seed=seed+1)); p = r.random((count*3, 2)); p = p[r.random(len(p)) < .12+.88*dens[(p[:, 0]*N).astype(int), (p[:, 1]*N).astype(int)]**1.5][:count]; z = r.normal(0, 1, len(p))*N/np.sqrt(count)*amp
    o = np.array([(i, j) for i in (-1, 0, 1) for j in (-1, 0, 1)]); P = (p[None]+o[:, None]).reshape(-1, 2); Z = np.tile(z, 9); k = ((P > -.3) & (P < 1.3)).all(1); P, Z = P[k]*N, Z[k]; t = Delaunay(P)
    g = np.stack([q.ravel() for q in np.mgrid[0:N, 0:N].astype(np.float64)], 1); s_ = t.find_simplex(g); T = t.transform[s_]; b = np.einsum("nij,nj->ni", T[:, :2], g-T[:, 2]); h = (np.c_[b, 1-b.sum(1)]*Z[t.simplices[s_]]).sum(1).reshape(N, N).astype(np.float32); return warp(h, bend, 2.6, 2, 30, seed=seed+2)
def save(name, a):
    a = np.clip(a, 0, 1); Image.fromarray((a*255+.5).astype(np.uint8)).save(os.path.join(OUT, name+".png"), compress_level=1)
def lerp(a, b, t): return a+(b-a)*(t[..., None] if np.ndim(a) and np.shape(a)[-1:] == (3,) and np.ndim(t) == 2 else t)
def col(*c): return np.array(c, np.float32)
def ramp(t, stops):
    x = [s[0] for s in stops]; return np.stack([np.interp(t, x, [s[1][k] for s in stops]) for k in range(3)], -1).astype(np.float32)
def srgb(c): c = np.clip(c, 0, 1); return np.where(c <= .0031308, c*12.92, 1.055*c**(1/2.4)-.055)

def s_chips():
    """R: chip threshold field (uniform distribution), GB: its gradient, A: fine secondary field."""
    a = rough(2.1, 3, 700, 9, 11); d, _ = worley(5200, 2, 31); cell = u(d[..., 1]-d[..., 0]); b = fbm(1.4, 20, 900, seed=12)
    f = rank(a*.95+b*.30-(cell-.5)*.9); f = rank(blur(f, .7)); g = blur(f, .9)
    gx = (np.roll(g, -1, 1)-np.roll(g, 1, 1))*.5; gy = (np.roll(g, -1, 0)-np.roll(g, 1, 0))*.5; k = 1/(np.percentile(np.hypot(gx, gy), 97)+1e-9)
    f2 = rank(rough(1.7, 10, 1000, 4, 14)); save("T_Chips", np.stack([f, gx*k*.5+.5, gy*k*.5+.5, f2], -1))

def s_paint():
    """Sprayed enamel: orange peel and runs. M = roughness variation, handling marks (the material shows them only on open faces and at edges), cloud, specks."""
    peel = blur(fbm(.4, 60, 420, seed=41), 1.0); lump = fbm(2.4, 3, 30, seed=42); sc = np.maximum(handling(105, seed=43), handling(16, (2, 5), (60, 190), 22, (.6, 1), 44))
    h = peel*.10+lump*.9; save("T_Paint_N", normal(h, .55))
    cloud = rank(rough(2.2, 1.5, 200, 18, 45)); d, _ = worley(2600, 1, 47); speck = ss(5.5, 1.5, d[..., 0])*rank(fbm(1.5, 2, 40, seed=48))
    save("T_Paint_M", np.stack([u(fbm(1.7, 4, 600, seed=49))*.6+cloud*.4, sc, cloud, speck], -1))

def s_metal():
    """Milled/handled steel. N: directional grain on a flat sheet (no slow waves: they bend the mirror image of a lamp into a zigzag). M = grain, handling marks, stain, polish."""
    grain = fbm(.7, 6, 1000, aniso=(.045, 1), seed=51); sc = np.maximum(handling(150, (4, 12), (30, 150), 20, (.3, .9), 52, np.pi/2), handling(60, seed=57)); wv = fbm(2.3, 2, 9, seed=53)
    save("T_Metal_N", normal(grain*.16+wv*.22-sc*.5, .5)); stain = rank(rough(2.0, 2, 300, 14, 54))
    save("T_Metal_M", np.stack([u(grain), sc, stain, rank(fbm(1.8, 3, 90, seed=56))], -1))

def s_galv():
    """Hot-dip zinc, one tile = 1 m: spangle of 5 to 20 mm. Every crystal is a flat facet, tilted by one or two degrees, with its own gloss and faint dendrite ribs; the colour hardly changes. M = facet gloss, white rust (thin powder in patches and specks), stain, crystal rim."""
    n = 9000; r = np.random.default_rng(61); p = r.random((n, 2))*N; w = (r.gamma(2.0, 3.2, n)).astype(np.float32); yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); jx, jy = fbm(1.8, 20, 300, seed=69)*1.6, fbm(1.8, 20, 300, seed=70)*1.6
    d, i = cKDTree(p, boxsize=N).query(np.stack([(yy+jy).ravel() % N, (xx+jx).ravel() % N], 1), k=8, workers=6); q = d.astype(np.float32)-w[i]; o = np.argsort(q, 1)[:, :2]; c = np.take_along_axis(i, o[:, :1], 1).reshape(N, N); e = (np.take_along_axis(q, o[:, 1:], 1)-np.take_along_axis(q, o[:, :1], 1)).reshape(N, N)
    tone = r.random(n).astype(np.float32); ang = r.random(n)*np.pi; tilt = r.normal(0, .026, (n, 2)).astype(np.float32); dy = (yy-p[c, 0].astype(np.float32)+N/2) % N-N/2; dx = (xx-p[c, 1].astype(np.float32)+N/2) % N-N/2; a = ang[c].astype(np.float32); s1, s2 = dx*np.cos(a)+dy*np.sin(a), -dx*np.sin(a)+dy*np.cos(a)
    rib = np.sin(np.abs(s1)*.75+np.abs(s2)*.55)*ss(0, 5, e)*ss(.25, .7, tone[c]); rim = ss(2.6, 0, e); sc = handling(130, (3, 10), (30, 170), 18, (.3, 1), 66, 0.0); grain = fbm(.5, 150, 1000, seed=68)
    zone = rank(rough(2.2, 2, 60, 14, 63)); powder = np.clip(ss(.80, .995, zone*.86+.14*rank(fbm(1.2, 30, 900, seed=64)))*(.45+.55*u(grain)), 0, 1); s_, _ = worley(1500, 1, 65); dots = ss(4.6, 1.2, s_[..., 0]+fbm(1.5, 40, 400, seed=60))*.8*ss(.45, .8, zone)
    gloss = .5+(tone[c]-.5)*.56+rib*.03-rim*.07+sc*.30+grain*.025; save("T_Galv_M", np.stack([np.clip(gloss, 0, 1), np.maximum(powder, dots), rank(fbm(2, 2, 200, seed=65)), rim], -1))
    m = normal(fbm(2.3, 2, 8, seed=67)*.8+grain*.05+rib*.07-sc*.5+powder*grain*.18, .45); m[..., :2] += np.stack([blur(tilt[c, k], .9)*(1-powder*.7) for k in (0, 1)], -1)*.5; save("T_Galv_N", m)

def s_rust():
    big = rank(rough(2.1, 2, 300, 16, 71)); fine = u(fbm(1.0, 20, 1000, seed=73)); d, _ = worley(9000, 1, 74); pit = ss(9, 2, d[..., 0]+fbm(1.5, 20, 200, seed=75)*2)
    t = np.clip(big*.72+fine*.28, 0, 1); c = ramp(t, [(0, (.030, .014, .010)), (.3, (.075, .030, .015)), (.55, (.155, .058, .022)), (.78, (.265, .105, .035)), (1, (.40, .185, .075))]); c *= (1-.5*pit*(big < .6))[..., None]
    h = u(fbm(1.6, 6, 900, seed=76))*2.6+big*3.0-pit*2.4; save("T_Rust_C", srgb(c)); n = normal(h, .9); save("T_Rust_N", n); save("T_Rust_M", np.stack([np.clip(.72+.25*fine-.12*big, 0, 1), rank(h), pit], -1))

def s_grime():
    """R cloud, G vertical drips (tileable; v runs down), B dust, A puddle height."""
    cloud = rank(rough(2.3, 1.5, 400, 30, 81)*.8+fbm(1.0, 40, 900, seed=83)*.25)
    r = np.random.default_rng(84); g = np.zeros((N, N), np.float32); yy = np.arange(N)
    for _ in range(620):
        x = r.random()*N; y0 = r.random()*N; L = r.gamma(2.2, 230); w = r.uniform(1.2, 7)*(1 if r.random() < .8 else 2.2); a = r.uniform(.15, .9); wob = np.cumsum(r.normal(0, .10, int(L)+1)); wob -= np.linspace(0, wob[-1], len(wob))*.6
        t = np.arange(len(wob))/len(wob); k = int(w*3)+2; xs = np.arange(-k, k+1); row = (y0+np.arange(len(wob))).astype(int) % N; cx = x+wob; ix = np.floor(cx).astype(int)
        prof = np.exp(-((xs[None, :]-(cx-ix)[:, None])/(w*(1-.55*t)[:, None]))**2)*(a*(1-t)**.8*ss(0, .03, t))[:, None]
        cols = (ix[:, None]+xs[None, :]) % N; np.maximum.at(g, (np.repeat(row[:, None], len(xs), 1), cols), prof.astype(np.float32))
    g = np.clip(g*(.65+.5*u(fbm(1.2, 10, 600, seed=85))), 0, 1); dust = rank(fbm(1.7, 3, 900, seed=86)); pud = rank(rough(3.0, 1, 40, 14, 87)+fbm(1.6, 20, 300, seed=89)*.05)
    save("T_Grime", np.stack([cloud, g, dust, pud], -1))

def s_plate():
    """Rolled tear-pattern floor plate, 1 m tile."""
    p = N//24; yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); h = np.zeros((N, N), np.float32); pitch = N/24
    for q in range(2):
        s = 1 if q == 0 else -1; gx = (xx/pitch+.5*q); gy = (yy/pitch+.5*q); cx = (np.floor(gx)+.5); cy = (np.floor(gy)+.5); dx = (gx-cx)*pitch; dy = (gy-cy)*pitch
        a = (dx+s*dy)*.7071; b = (-s*dx+dy)*.7071; h = np.maximum(h, np.clip(1-((a/(pitch*.40))**2+(b/(pitch*.115))**2), 0, 1)**.5)
    worn = rank(rough(2.4, 1.5, 60, 20, 91)); h2 = np.minimum(h, 1-.45*worn*(h > 0)); sc = scratches(1100, (60, 600), seed=93); hh = blur(h2, 1.3)*9+fbm(2.2, 3, 200, seed=94)*.4-sc*.5
    save("T_Plate_N", normal(hh, .8)); save("T_Plate_M", np.stack([blur(h2, 1.0), worn, sc, rank(blur(1-h2, 6)*2+fbm(1.6, 8, 500, seed=95)*.35)], -1))

def s_foil():
    """Quilted insulation jacket: pillows with stitched seams, 0.8 m tile, 4 x 4 quilts. The foil is crumpled: large and small folds of different sharpness that run out, strongest beside the seams."""
    q = N/4; yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); bx, by = fbm(2.6, 1, 6, seed=106)*7, fbm(2.6, 1, 6, seed=107)*7; a = (xx+yy+bx)/q; b = (xx-yy+by)/q; fa, fb = np.abs((a % 1)-.5)*2, np.abs((b % 1)-.5)*2; edge = np.maximum(fa, fb)
    pil = (1-fa**4)*(1-fb**4); st = ((np.floor(a*22) % 2) > 0) & (np.minimum(1-fa, 1-fb) < .02); c1, c2, c3 = crumple(260, 101, .085, 26), crumple(1500, 111, .095, 14), crumple(9000, 121, .060, 7)
    soft = ss(.25, .80, rank(fbm(2.4, 2, 14, seed=108))); near = .45+.55*ss(.35, .95, edge); f = c1+c2*near+c3*(.35+.65*(1-soft))*near; f = blur(f, 1.0)*(1-soft)+blur(f, 5.5)*soft      # folds fade from sharp to soft
    pull = np.sin(np.arctan2((a % 1)-.5, (b % 1)-.5)*17+fbm(2.4, 2, 12, seed=109)*2)*ss(.55, .95, edge)*1.6                      # the seam gathers the sheet
    h = pil*30+f+pull+fbm(1.8, 20, 300, seed=103)*.25-st*2; save("T_Foil_N", normal(blur(h, .8), .55)); save("T_Foil_M", np.stack([u(f-blur(f, 14))*.6+.4*u(fbm(1.5, 6, 300, seed=104)), np.clip(1-pil, 0, 1), rank(fbm(2, 2, 100, seed=105)), st*1.0], -1))

def s_rubber():
    g = blur(fbm(.2, 120, 900, seed=111), .8); save("T_Rubber_N", normal(g*.5+fbm(2, 3, 30, seed=112)*.5-scratches(400, seed=113)*.5, .5))

def s_fabric():
    yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); k = 128*2*np.pi/N; w = np.where((np.floor(xx/16)+np.floor(yy/16)) % 2 > 0, np.abs(np.sin(xx*k/2)), np.abs(np.sin(yy*k/2)))
    save("T_Fabric_N", normal(w*3+fbm(2.3, 2, 40, seed=121)*3+fbm(.5, 200, 900, seed=122)*.4, .5))

def bumps(count, seed, lo=.62, hi=1.25, squash=1.0, e=.8):
    """Union of round caps of uneven size, height 0..1 (botryoidal skin). e: .5 half balls with steep sides, 1 flat domes."""
    r = np.random.default_rng(seed); p = r.random((count, 2))*N; q = (N/np.sqrt(count)*r.uniform(lo, hi, count)).astype(np.float32); d, i = cKDTree(p, boxsize=N).query(np.stack([g.ravel() for g in np.mgrid[0:N, 0:N]], 1), k=9, workers=6)
    return (np.maximum(1-(d.astype(np.float32)/q[i])**2, 0)**e*(q[i]/q.max())**squash).max(1).reshape(N, N)
def facets(count, seed, tilt):
    """Sugar of small crystals: every cell is a tilted flat face. Returns the height."""
    r = np.random.default_rng(seed); p = r.random((count, 2))*N; _, i = cKDTree(p, boxsize=N).query(np.stack([g.ravel() for g in np.mgrid[0:N, 0:N]], 1), workers=6); yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); i = i.reshape(N, N); t = r.normal(0, tilt, (count, 2)).astype(np.float32); z = r.uniform(0, 1, count).astype(np.float32)
    dy, dx = (yy-p[i, 0].astype(np.float32)+N/2) % N-N/2, (xx-p[i, 1].astype(np.float32)+N/2) % N-N/2; return dy*t[i, 0]+dx*t[i, 1]+z[i]*N/np.sqrt(count)*tilt
def s_growth():
    """Salt scale, one tile is about half a metre: chalky botryoidal skin, smooth flowstone between, crystal sugar, hairline shrinkage cracks. C stays pale and calm, form and stains come from the mesh and the material.
    M = roughness variation, height rank, cavity. T_GrowthD_N = close-up layer (about 12 cm): crystal facets."""
    patch = ss(.15, .80, rank(fbm(2.6, 2, 11, seed=137))); a, b, c_, e = bumps(420, 131, e=1), bumps(2600, 132, e=.85), bumps(15000, 133), bumps(90000, 148); acc = warp(a*17*(.25+.75*patch)+b*12*(.20+.80*patch)+c_*5.5*(.35+.65*patch)+e*2.2, 11, 2.4, 2, 7, seed=134)
    d, _ = worley(150, 2, 142); crack = ss(4.5, .6, warp(d[..., 1]-d[..., 0], 9, 2.6, 3, 60, seed=143))*(1-patch)*ss(.35, .6, rank(fbm(2, 2, 12, seed=145))); d, _ = worley(5200, 1, 149); pore = ss(5.5, 2, d[..., 0]+fbm(1.6, 20, 300, seed=150)*1.6)*(1-.6*patch); mic = fbm(.5, 160, 1000, seed=135)
    h = acc+mic*.38-crack*5-pore*3+fbm(1.9, 4, 90, seed=139)*3.0; cav = rank(acc-blur(acc, 9)-crack*7-pore*5+mic*.35); v = rank(rough(2.3, 2, 260, 16, 136)); t = np.clip(v*.62+cav*.38+mic*.018, 0, 1)
    c = ramp(t, [(0, (.370, .335, .262)), (.20, (.500, .468, .392)), (.55, (.640, .618, .552)), (1, (.775, .762, .715))]); cool = ss(.60, .95, rank(rough(2.0, 3, 120, 30, 141)))[..., None]*(1-cav[..., None]); c = c*(1-cool*.40)+col(.40, .420, .375)*cool*.40; c *= (1-.38*crack-.26*pore)[..., None]
    save("T_Growth_C", srgb(c)); save("T_Growth_N", normal(blur(h, .8), .50)); save("T_Growth_M", np.stack([np.clip(.68-.32*cav+.18*u(mic), 0, 1), rank(acc), cav], -1))
    f = facets(5200, 151, .50)+facets(26000, 152, .34); save("T_GrowthD_N", normal(blur(f, 1.6)+fbm(1.0, 90, 900, seed=153)*.35, .62))

if __name__ == "__main__":
    names = sys.argv[1:] or [k[2:] for k in list(globals()) if k.startswith("s_")]
    for n in names: t = time.time(); globals()["s_"+n](); print(f"{n} {time.time()-t:.1f}s", flush=True)
