"""Looks for open gaps in the shell of the level: from eye points in every room it renders panoramas of the placed triangles (surface position per pixel)
and reports every patch that shows something outside the rooms: the void, or the outside of another room. Back faces and glass let rays through, as in the game.
Input: Game/Saved/zf/*.npz (Tests/zf/tris.py) and placements.json (Tools/ue/placements.py).
usage: python Tools/bl.py Tests/gaps.py [part of a room name ...] [width=1536] [min=6] [drop=actor,actor] [add=mesh:x,y,z,yaw]...
min: smallest patch in pixels of the panorama; drop / add: try a change before it is placed. Writes Game/Saved/zf/gaps.json; prints "open gaps: 0" when the shell is closed."""
import bpy, collections, json, math, os, sys, time, numpy as np
from mathutils import Matrix, Vector
R = os.environ["NB7_ROOT"]; Z = R+"/Game/Saved/zf/"; A = sys.argv[sys.argv.index("--")+1:]; KV = [a.split("=", 1) for a in A if "=" in a]; opt = dict(KV); want = [a for a in A if "=" not in a]; WID, MIN = int(opt.get("width", 1536)), int(opt.get("min", 6)); DROP = set(opt.get("drop", "").split(","))
# clear volumes in metres (x0, x1, y0, y1, z0, z1); a ray may end up to SKIN behind them, nowhere else
ROOMS = dict(A_lock=(-8.12, -.62, -3, 3, 0, 3.2), B_spine=(0, 22.5, -1.6, 1.6, 0, 3.1), B_vestibule=(17.5, 20, -6.92, -2.49, 0, 3.1), B_well=(10, 17.5, -4.235, -2.485, -4, 3.1), C_gallery=(2.5, 22.5, -1.3, 1.3, -4, -.6), D_hall=(6.25, 31.25, 2.4, 27.4, -5, 20.6),
             E_control=(32.25, 39.75, 12.4, 22.4, 4.5, 8), EF_link=(34.4, 37.6, 6.88, 11.88, 4.5, 7.6), F_lab=(32.25, 44.75, -3.64, 6.36, 4.5, 8.2), F_stair=(33.1, 44.75, -5.96, -4.16, 0, 7.5), F_lobby=(33.1, 36.2, -5.96, 1.6, 0, 3.15), B2_spine=(22.5, 32.5, -1.6, 1.6, 0, 3.1), B_bypass=(20, 27.5, -6.52, -3.32, 0, 3.1))
LINKS = [(-.7, .1, -1.3, 1.3, 0, 2.9), (32.4, 33.2, -1.3, 1.3, 0, 2.9), (10, 12.5, -2.6, -1.2, -4, -.6), (17.4, 20.1, 1.2, 2.5, -4, -1.2), (31.2, 32.4, 18.6, 21.2, 4.5, 7.3), (34.7, 37.3, 11.8, 12.5, 4.5, 7.3), (34.7, 37.3, 6.3, 7.0, 4.5, 7.3), (42.2, 44.8, -4.3, -3.5, 4.5, 7.3), (17.6, 20, -2.6, -1.5, 0, 2.3), (25.1, 27.4, -3.4, -1.5, 0, 2.3),
         (6.6, 11.4, 1.2, 2.6, 0, 2.6), (11, 16.5, 1.2, 2.6, 0, 2.6), (27, 31, 1.2, 2.6, 0, 2.6), (31, 32.4, 12.3, 17.6, 4.5, 8), (4.5, 8, -1, 1, -.7, .1), (12.3, 15.2, -1, 1, -.7, .1)]      # doorways, windows, floor gratings
SKIN, OFF = .62, 100.
VOL = np.array(list(ROOMS.values())+LINKS); inside = lambda P: ((P[:, None, ::1] > VOL[None, :, 0::2]-SKIN) & (P[:, None, ::1] < VOL[None, :, 1::2]+SKIN)).all(2).any(1)
bpy.ops.wm.read_factory_settings(use_empty=True); sc = bpy.context.scene; t0 = time.time()
mt = bpy.data.materials.new("p"); mt.use_nodes = True; nt = mt.node_tree; nt.nodes.clear(); N = nt.nodes.new; L = nt.links.new; g, add, em, tr, mx, out = N("ShaderNodeNewGeometry"), N("ShaderNodeVectorMath"), N("ShaderNodeEmission"), N("ShaderNodeBsdfTransparent"), N("ShaderNodeMixShader"), N("ShaderNodeOutputMaterial")
add.inputs[1].default_value = (OFF,)*3; L(g.outputs["Position"], add.inputs[0]); L(add.outputs[0], em.inputs[0]); L(g.outputs["Backfacing"], mx.inputs[0]); L(em.outputs[0], mx.inputs[1]); L(tr.outputs[0], mx.inputs[2]); L(mx.outputs[0], out.inputs[0])
ME = {}
def mesh(n):
    if n not in ME:
        z = np.load(Z+n+".npz"); t = z["tri"][~np.array([str(q).startswith("Glass") for q in z["names"]])[z["mat"]]].astype(np.float32)/100; ME[n] = None
        if len(t): me = bpy.data.meshes.new(n); me.vertices.add(len(t)*3); me.vertices.foreach_set("co", t.ravel()); me.loops.add(len(t)*3); me.loops.foreach_set("vertex_index", np.arange(len(t)*3, dtype=np.int32)); me.polygons.add(len(t)); me.polygons.foreach_set("loop_start", np.arange(0, len(t)*3, 3, dtype=np.int32)); me.update(calc_edges=True); me.materials.append(mt); ME[n] = me
    return ME[n]
PL = [p for p in json.load(open(Z+"placements.json")) if p["actor"] not in DROP]
for a in (v for k, v in KV if k == "add"): n, q = a.split(":"); x, y, z, w = map(float, q.split(",")); c, k = math.cos(math.radians(w)), math.sin(math.radians(w)); PL.append(dict(actor="NEW_"+n, mesh=n, m=[[c, -k, 0, x*100], [k, c, 0, y*100], [0, 0, 1, z*100]]))
for p in PL:
    me = mesh(p["mesh"])
    if me: o = bpy.data.objects.new(p["actor"], me); m = p["m"]; o.matrix_world = Matrix([[*r[:3], r[3]/100] for r in m]+[[0, 0, 0, 1]]); sc.collection.objects.link(o)
print(f"{len(PL)} modules, {time.time()-t0:.0f} s")
sc.render.engine = "CYCLES"; pr = bpy.context.preferences.addons["cycles"].preferences
for t in ("OPTIX", "CUDA"):
    try: pr.compute_device_type = t; pr.get_devices(); break
    except Exception: pass
for d in pr.devices: d.use = d.type in ("OPTIX", "CUDA")
c = sc.cycles; c.device = "GPU"; c.samples = 1; c.use_denoising = False; c.use_adaptive_sampling = False; c.max_bounces = 0; c.transparent_max_bounces = 128; c.pixel_filter_type = "BOX"; c.filter_width = .01; sc.render.use_persistent_data = True
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True; b = next((n for n in sc.world.node_tree.nodes if n.type == "BACKGROUND"), None)
if b: b.inputs[0].default_value = (0, 0, 0, 1)
sc.view_settings.view_transform = "Raw"; sc.render.resolution_x, sc.render.resolution_y = WID, WID//2; q = sc.render.image_settings; q.file_format = "OPEN_EXR"; q.color_depth = "32"; q.color_mode = "RGB"; TMP = Z+"gaps_tmp.exr"; sc.render.filepath = TMP
cam = bpy.data.cameras.new("c"); cam.type = "PANO"; cam.clip_start = .001; cam.clip_end = 1000
try: cam.panorama_type = "EQUIRECTANGULAR"
except Exception: cam.cycles.panorama_type = "EQUIRECTANGULAR"
co = bpy.data.objects.new("c", cam); sc.collection.objects.link(co); sc.camera = co; co.rotation_euler = (math.pi/2, 0, 0)
def look(e):
    co.location = e; fd = os.dup(1); nul = os.open(os.devnull, os.O_WRONLY); sys.stdout.flush(); os.dup2(nul, 1); bpy.ops.render.render(write_still=True); os.dup2(fd, 1); os.close(fd); os.close(nul); im = bpy.data.images.load(TMP); a = np.empty(WID*(WID//2)*4, np.float32); im.pixels.foreach_get(a); bpy.data.images.remove(im); a = a.reshape(WID//2, WID, 4)[..., :3]; void = a.max(2) < 1; return a-OFF, void
def label(M):
    """Connected patches of a mask (eight neighbours, the panorama wraps round)."""
    lab = np.where(M, np.arange(1, M.size+1).reshape(M.shape), 0)
    while True:
        P = np.pad(np.pad(lab, ((0, 0), (1, 1)), mode="wrap"), ((1, 1), (0, 0))); n = np.max([P[1+i:P.shape[0]-1+i, 1+j:P.shape[1]-1+j] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)*M
        if (n == lab).all(): return lab
        lab = n
def grow(M, n):
    for _ in range(n): P = np.pad(np.pad(M, ((0, 0), (1, 1)), mode="wrap"), ((1, 1), (0, 0))); M = np.any([P[1+i:P.shape[0]-1+i, 1+j:P.shape[1]-1+j] for i in (-1, 0, 1) for j in (-1, 0, 1)], 0)
    return M
def eyes(b):
    x0, x1, y0, y1, z0, z1 = b; m = .35; f = lambda a, c: np.linspace(a+m, c-m, max(2, int((c-a)/max(4, (c-a)/3.99))+1)); z0 = max(z0, -4); return [(x, y, z0+h) for x in f(x0, x1) for y in f(y0, y1) for h in (.6, 1.62)]
G = []
def name_at(e, p):
    d = Vector(p)-Vector(e); ok, _, _, _, ob, _ = sc.ray_cast(bpy.context.evaluated_depsgraph_get(), Vector(p)-d.normalized()*.004, d.normalized(), distance=.02); return ob.name if ok else "?"
for n, b in ROOMS.items():
    if want and not any(q in n for q in want): continue
    k0 = len(G); skipped = 0; E = eyes(b)
    for e in E:
        P, void = look(e); d = np.linalg.norm(P-np.array(e), axis=2); d[void] = 1e4
        if (d < .06).mean() > .02 or np.median(d) < .2: skipped += 1; continue       # the eye stands inside something
        M = void | ~inside(P.reshape(-1, 3)).reshape(void.shape)
        if not M.any(): continue
        lab = label(M); ids, cnt = np.unique(lab[lab > 0], return_counts=True)
        for i, px in zip(ids, cnt):
            if px < MIN: continue
            m = lab == i; r = grow(m, 2) & ~M; Q = P[r]; dq = d[r]
            if not len(Q): continue
            Q = Q[dq < np.median(dq)*1.5+.2]; s = Q[np.linspace(0, len(Q)-1, min(24, len(Q))).astype(int)]; C = collections.Counter(name_at(e, p) for p in s)
            G.append(dict(room=n, eye=[round(float(q), 2) for q in e], pixels=int(px), at=np.median(Q, 0).round(2).tolist(), lo=Q.min(0).round(2).tolist(), hi=Q.max(0).round(2).tolist(), beside=[k for k, _ in C.most_common(3)], void=round(float(void[m].mean()), 2), ends=(np.median(P[m & ~void], 0).round(2).tolist() if (m & ~void).any() else None)))
    print(f"{n}: {len(E)-skipped} eye points, {len(G)-k0} patches, {time.time()-t0:.0f} s", flush=True)
S = collections.defaultdict(list)
for g in G: S[g["room"], tuple(sorted(g["beside"][:2]))].append(g)
S = sorted(S.items(), key=lambda q: -max(g["pixels"] for g in q[1])); json.dump(G, open(Z+"gaps.json", "w"), indent=0)
if os.path.exists(TMP): os.remove(TMP)
for (rm, nm), v in S[:70]: g = max(v, key=lambda q: q["pixels"]); print(f"{rm:12s} {g['pixels']:6d} px from {g['eye']} seen {len(v)}x  at {g['at']}  {g['lo']}..{g['hi']}  void {g['void']} ends {g['ends']}  beside {', '.join(g['beside'])}")
print("open gaps:", len(S))
