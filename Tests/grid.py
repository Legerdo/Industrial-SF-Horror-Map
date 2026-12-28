"""Contact sheet of one picture folder. usage: python Tests/grid.py <folder in Game/Saved/BWTest> [columns=3] [width=640] [names...] -> <folder>/grid.jpg"""
import cv2, glob, os, sys, numpy as np
R = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))+"/Game/Saved/BWTest/"; a = sys.argv[1:]; d = R+a[0]; n = int(a[1]) if len(a) > 1 else 3; w = int(a[2]) if len(a) > 2 else 640; pick = a[3:]
P = [f for f in sorted(glob.glob(d+"/*.png")) if not pick or any(os.path.basename(f).startswith(q) for q in pick)]; T = []
for f in P: im = cv2.imread(f); h = round(w*im.shape[0]/im.shape[1]); im = cv2.resize(im, (w, h), interpolation=cv2.INTER_AREA); cv2.putText(im, os.path.basename(f)[:-4], (8, 20), 0, .55, (0, 255, 255), 1, cv2.LINE_AA); T.append(im)
while len(T) % n: T.append(np.zeros_like(T[0]))
cv2.imwrite(d+"/grid.jpg", np.vstack([np.hstack(T[i:i+n]) for i in range(0, len(T), n)]), [1, 88]); print(d+"/grid.jpg", len(P))
