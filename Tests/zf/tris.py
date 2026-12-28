"""Blender: writes the triangles of every exported mesh (UE axes, cm) for the coplanar-face check. args: %shard/count [names]"""
import bpy, glob, os, sys, numpy as np
R = os.environ["NB7_ROOT"]; a = sys.argv[sys.argv.index("--")+1:]; i, n = map(int, a[0][1:].split("/")); want = set(a[1:]); OUT = R+"/Game/Saved/zf"
fs = sorted(glob.glob(R+"/Art/out/SM_*.fbx"), key=os.path.getsize, reverse=True); done = 0
for f in [f for k, f in enumerate(fs) if k % n == i]:
    nm = os.path.basename(f)[3:-4]; o = f"{OUT}/{nm}.npz"
    if want and nm not in want or os.path.exists(o) and os.path.getmtime(o) > os.path.getmtime(f): continue
    bpy.ops.wm.read_factory_settings(use_empty=True); bpy.ops.wm.fbx_import(filepath=f); P = []; M = []; names = []
    for ob in bpy.data.objects:
        if ob.type != "MESH" or ob.name.startswith("UCX"): continue
        me = ob.data; me.calc_loop_triangles(); v = np.empty(len(me.vertices)*3, np.float32); me.vertices.foreach_get("co", v); v = v.reshape(-1, 3); mw = np.array(ob.matrix_world, np.float64); v = v@mw[:3, :3].T+mw[:3, 3]
        t = np.empty(len(me.loop_triangles)*3, np.int32); me.loop_triangles.foreach_get("vertices", t); m = np.empty(len(me.loop_triangles), np.int32); me.loop_triangles.foreach_get("material_index", m)
        base = len(names); names += [s.name if s else "?" for s in me.materials] or ["?"]; p = v[t].reshape(-1, 3, 3)*100; p[..., 1] *= -1; P.append(p[:, [0, 2, 1]]); M.append(m+base)     # mirrored axis: swap winding so normals point out
    P = np.concatenate(P).astype(np.float32); M = np.concatenate(M).astype(np.int16); c = np.cross(P[:, 1]-P[:, 0], P[:, 2]-P[:, 0]); A = np.linalg.norm(c, axis=1)/2; k = A > .15
    np.savez(o, tri=P[k], mat=M[k], names=np.array(names)); done += 1
print("written", done)
