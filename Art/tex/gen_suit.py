"""Cloth of the diving suit (original work, numpy only). usage: python Art/tex/gen_suit.py      -> Art/tex/out/T_SuitWeave_N, T_SuitFold_N, T_SuitCloth_M
T_SuitWeave_N   0.30 m tile: coated canvas, 1.25 mm twill, slubs
T_SuitFold_N    0.60 m tile: set-in creases and crumples of 1 to 8 cm
T_SuitCloth_M   0.60 m tile, same layout as the folds: R dried brine (tide lines, bloom), G oil and dirt, B crest (light) and valley (dark) of the creases, A coating worn off to the bare weave"""
import numpy as np, gen_surfaces as g
from gen_surfaces import N, fbm, rank, ss, blur, normal, save, warp, worley, scratches, rough

def weave():
    n = 240; p = N/n; yy, xx = np.mgrid[0:N, 0:N].astype(np.float32); a, b = xx/p, yy/p; i, j = np.floor(a), np.floor(b); over = (i+2*j) % 4 < 2                 # 2/2 twill: each thread passes over two and under two
    r = np.random.default_rng(301); wa, wb = r.normal(0, 1, n), r.normal(0, 1, n); u, v = a-i-.5, b-j-.5; warp_ = np.sqrt(np.maximum(1-(u*1.9)**2, 0))*(1+.10*wa[i.astype(int)]); weft = np.sqrt(np.maximum(1-(v*1.9)**2, 0))*(1+.10*wb[j.astype(int)])
    h = np.where(over, warp_, weft); fill = rank(fbm(2.2, 3, 60, seed=302)); return h*(1.55-.75*fill)+fbm(1.0, 30, 500, seed=303)*.22+fbm(2.4, 3, 30, seed=304)*1.1
def folds():
    """Creases: long flat facets that meet in soft ridges, broken up at two sizes."""
    o = np.zeros((N, N), np.float32); yy, xx = np.mgrid[0:N, 0:N].astype(np.float32)
    for cnt, amp, seed, w in ((60, .55, 311, 60), (240, .42, 312, 30), (1000, .22, 313, 13)):
        r = np.random.default_rng(seed); p = r.random((cnt, 2))*N; d, i = worley(cnt, 3, seed); p = np.random.default_rng(seed).random((cnt, 2))*N; s = N/np.sqrt(cnt); t = r.normal(0, .55, (cnt, 2)); z = np.zeros((N, N), np.float32); W = np.zeros((N, N), np.float32)
        for k in range(3):
            q = i[..., k]; dy, dx = (yy-p[q, 0]+N/2) % N-N/2, (xx-p[q, 1]+N/2) % N-N/2; m = np.exp(-(d[..., k]-d[..., 0])/(s*.085)).astype(np.float32); z += m*(dy*t[q, 0]+dx*t[q, 1]); W += m
        o += amp*warp((z/W).astype(np.float32), w, 2.4, 2, 9, seed=seed+40)*.30
    return blur(o, 2.4)
def main():
    save("T_SuitWeave_N", normal(weave(), .55)); h = folds()+fbm(2.6, 2, 24, seed=321)*7; h -= h.mean(); save("T_SuitFold_N", normal(h, .85)); crest = h-blur(h, 26); crest = np.clip(crest/(crest.std()*4)+.5, 0, 1)
    t = rank(fbm(3.6, 1, 60, seed=331)); tide = np.zeros_like(t); fine = rank(blur(fbm(1.2, 30, 700, seed=333), 1.2)); bl = rank(fbm(2.6, 3, 120, seed=334))
    for lv, wd, k in ((.60, .010, 1.0), (.66, .006, .5), (.80, .009, .8), (.30, .008, .6)): q = t-lv; tide = np.maximum(tide, k*np.where(q > 0, np.exp(-q/(wd*5)), np.exp(-(q/(wd*.5))**2)))        # a tide line: sharp outside, fading inwards
    salt = np.clip(tide*(.35+.80*fine)*(.35+.85*bl)+ss(.70, 1.0, bl)*fine*.45, 0, 1); oil = rank(rough(3.0, 1.5, 160, 24, 341)); drop, i = worley(420, 1, 342); rr = np.random.default_rng(343).gamma(2., 4.5, 420)[i[..., 0]]; oil = np.clip(ss(.62, 1.0, oil)*.95+ss(1.1, .7, (drop[..., 0]+fbm(2, 20, 200, seed=344)*1.2)/np.maximum(rr, 1))*.7, 0, 1)
    worn = np.clip(ss(.62, .95, crest)*.8+ss(.70, 1.0, rank(rough(2.6, 3, 300, 16, 351)))*.6+scratches(260, (30, 300), seed=352)*.6, 0, 1); save("T_SuitCloth_M", np.stack([blur(salt, .6), oil, crest, worn], -1))
if __name__ == "__main__": main()
