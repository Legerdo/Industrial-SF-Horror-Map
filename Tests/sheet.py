"""Contact sheet: one row per view, one column per run and picture kind. usage: python Tests/sheet.py out.jpg <run[:kind,kind]> ... [--views 02,07] [--w 640] [--crop x0,y0,x1,y1 (0..1)]"""
import cv2, glob, os, sys, numpy as np
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+"/Game/Saved/BWTest/"; a = sys.argv[1:]
def opt(k, d):
    if k in a: i = a.index(k); v = a[i+1]; del a[i:i+2]; return v
    return d
V = opt("--views", ""); W = int(opt("--w", "640")); C = [float(x) for x in opt("--crop", "0,0,1,1").split(",")]; out = a.pop(0); col = [(r.split(":")[0], k) for r in a for k in (r.split(":")[1].split(",") if ":" in r else [""])]
names = sorted({os.path.basename(f).split("_")[0] for f in glob.glob(R+col[0][0]+"/*.png")}); names = [n for n in names if not V or n in V.split(",")]; rows = []
for n in names:
    r = []
    for d, k in col:
        f = sorted(glob.glob(f"{R}{d}/{n}_*{('_'+k) if k else ''}.png")); im = cv2.imread(f[0]) if f else np.zeros((1080, 1920, 3), np.uint8); h, w = im.shape[:2]; im = im[int(C[1]*h):int(C[3]*h), int(C[0]*w):int(C[2]*w)]; im = cv2.resize(im, (W, round(W*im.shape[0]/im.shape[1])), interpolation=cv2.INTER_AREA if im.shape[1] > W else cv2.INTER_CUBIC)
        cv2.putText(im, f"{n} {d} {k}", (6, 16), 0, .45, (0, 255, 255), 1); r.append(im)
    rows.append(np.hstack(r))
cv2.imwrite(R+out if not os.path.isabs(out) else out, np.vstack(rows), [1, 90])
