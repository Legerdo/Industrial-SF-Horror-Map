"""Builds /Game/Maps/L_NB7 from scratch. Coordinates in metres, UE axes (X east, Y south, Z up). See Docs/DESIGN.md.
yaw 0: module front looks to +Y; 90: to -X; 180: to -Y; 270: to +X."""
import math, os, random, json, unreal
from nb7 import *
[unreal.load_module(m) for m in ("LevelEditor", "UnrealEd")]
V, Ro, LC = unreal.Vector, lambda p, y, r=0: unreal.Rotator(roll=r, pitch=p, yaw=y), unreal.LinearColor
ACT = unreal.get_editor_subsystem(unreal.EditorActorSubsystem); LEV = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem); MAP = "/Game/Maps/L_NB7"
HX, CX, CY, FL = 6.25, 18.75, 14.9, -4.0                                       # hall west wall plane, column axis, hall floor level
rnd = random.Random(77); COUNT = {}; MISSING = set(); FOLDER = [""]
if EA.does_asset_exist(MAP):                                                     # a deleted map cannot be created again in the same process: load it and clear it
    LEV.load_level(MAP); [ACT.destroy_actor(a) for a in ACT.get_all_level_actors() if not isinstance(a, (unreal.WorldSettings, unreal.Brush))]
else: LEV.new_level(MAP)
W = unreal.EditorLevelLibrary.get_editor_world() if hasattr(unreal, "EditorLevelLibrary") else None
_mesh = {}
def mesh(n):
    if n not in _mesh: _mesh[n] = asset("/Game/Mesh/SM_"+n)
    return _mesh[n]
def mat(n): return asset("/Game/Mat/MI_"+n)
def snd(n): return asset("/Game/Audio/"+n)
def T(*a): return unreal.Text(" ".join(a))
def spawn(cls, x, y, z, rot=None, label=None, scale=None):
    a = ACT.spawn_actor_from_class(cls, V(x*100, y*100, z*100), rot or Ro(0, 0)); a.set_folder_path(FOLDER[0]); 
    if label: a.set_actor_label(label)
    if scale is not None: a.set_actor_scale3d(V(*scale) if hasattr(scale, "__len__") else V(scale, scale, scale))
    return a
def cpd(c, **k):
    for n, v in k.items():
        i = dict(wet=0, grime=1, wear=2, tint=3, dim=4, wetx=8, wety=9)[n]
        if v: c.set_default_custom_primitive_data_float(i, float(v))
ZONE = dict()                                                                  # default surface state for the zone being built
NUDGE = json.load(open(ROOT+"/Tools/ue/nudge.json")) if os.path.exists(ROOT+"/Tools/ue/nudge.json") else {}    # millimetre offsets that keep neighbouring modules off each other's planes (Tests/zf/nudge.py)
def sm(n, x, y, z=0, yaw=0, scale=None, mats=None, pitch=0, roll=0, col=True, shadow=True, **k):
    m = mesh(n)
    if not m: MISSING.add(n); return None
    d = NUDGE.get(f"{n}_{COUNT.get(n, 0)+1:02d}")
    if d: x, y, z = x+d[0], y+d[1], z+d[2]
    if not n.endswith("_Glazing") and mesh(n+"_Glazing"): sm(n+"_Glazing", x, y, z, yaw, scale, None, pitch, roll, False, False)     # the glass of a Nanite mesh
    a = spawn(unreal.StaticMeshActor, x, y, z, Ro(pitch, yaw, roll), None, scale); c = a.static_mesh_component; c.set_static_mesh(m); COUNT[n] = COUNT.get(n, 0)+1; a.set_actor_label(f"{n}_{COUNT[n]:02d}")
    cpd(c, **{**ZONE, **k})
    if mats:
        for i, s in enumerate(m.static_materials):
            q = str(s.material_slot_name)
            if q in mats: c.set_material(i, mat(mats[q]))
    if not col: c.set_collision_enabled(unreal.CollisionEnabled.NO_COLLISION)
    if not shadow: c.set_cast_shadow(False)
    return a
def swap(n, after, x, y, z, yaw, event, delay=0):
    """A fitting with two states: shows mesh n, and mesh `after` once the event has fired."""
    for q in (n, after):
        if not mesh(q): MISSING.add(q); return None
    d = NUDGE.get(f"{n}_01") or (0, 0, 0); a = spawn(unreal.BWSwap, x+d[0], y+d[1], z+d[2], Ro(0, yaw), f"{n}_01"); a.mesh.set_static_mesh(mesh(n)); cpd(a.mesh, **ZONE); a.set_editor_property("after", mesh(after)); a.set_editor_property("on_event", event); a.set_editor_property("delay", delay); return a
def rot(x, y, yaw): t = math.radians(yaw); return x*math.cos(t)-y*math.sin(t), x*math.sin(t)+y*math.cos(t)
class Frame:
    """Places things in a local frame (used for the spine modules in three orientations)."""
    def __init__(s, x, y, z, yaw=0): s.x, s.y, s.z, s.yaw = x, y, z, yaw
    def __call__(s, n, u, v=0, w=0, yaw=0, **k): x, y = rot(u, v, s.yaw); return sm(n, s.x+x, s.y+y, s.z+w, s.yaw+yaw, **k)
    def at(s, u, v, w=0): x, y = rot(u, v, s.yaw); return s.x+x, s.y+y, s.z+w
def K(t):
    """Black-body colour, linear, normalised to max 1."""
    t /= 100.; r = 255 if t <= 66 else 329.7*(t-60)**-.1332; g = 99.47*math.log(t)-161.12 if t <= 66 else 288.12*(t-60)**-.0755; b = 255 if t >= 66 else 0 if t <= 19 else 138.52*math.log(t-10)-305.04
    c = [max(0, min(255, q))/255. for q in (r, g, b)]; c = [q**2.2 for q in c]; m = max(c); return tuple(q/m for q in c)
COOL, DAY, WARM, SODIUM, RED, TEAL = K(6800), K(5200), K(3000), (1, .55, .22), (1, .11, .055), (.35, .9, .85)
GAIN = dict(A_CrewLock=.9, B_Spine=2.1, B_StairWell=2.8, B_Bypass=2.2, C_PumpGallery=1.0, D_Hall=1.0, E_Control=2.3, EF_Link=1.0, F_Lab=.36, F_StairDown=2.8, B2_SpineEast=2.4)   # exposure balance per zone
def source(fix, kind, mode, cd, color):
    """What kind of lamp it is: decides how it flickers, dims and comes back on."""
    S_ = unreal.BWLampSource
    if fix == "Light_Caged": return S_.FILAMENT
    if fix == "Light_Beacon" or fix is None and (kind == "POINT" or cd < 100 and kind == "SPOT" or cd < 30): return S_.LED
    if kind == "SPOT" and cd < 20000 and FOLDER[0] == "D_Hall": return S_.DISCHARGE
    return S_.LED if kind == "SPOT" else S_.TUBE
def lamp(fix, x, y, z, yaw=0, kind="SPOT", cd=60, color=COOL, rng=9, on=None, off=None, mode="STEADY", offs=(0, 0, -.08), aim=(-90, 0), cone=(28, 60), rect=None, src=4, scatter=1, shadow=True, delay=0, spin=0, roll=0, pitch=0, dim=None, glow=(), glow_level=1, standby=0, **state):
    """glow: placed modules whose lit parts (tubes, diffusers) follow this lamp; glow_level: their brightness at full output. standby: share of the output on the battery circuit until `on` happens."""
    if fix == "Light_Caged": offs, src = (0, .26, 0), 7      # in front of the guard and as large as the globe: the housing keeps a soft shadow, the wall round the lamp stays bright
    a = spawn(unreal.BWLight, x, y, z, Ro(pitch, yaw, roll), None); COUNT["light"] = COUNT.get("light", 0)+1; a.set_actor_label(f"Light_{COUNT['light']:03d}_{fix or kind}")
    for k, v in dict(kind=getattr(unreal.BWLightKind, kind), mode=getattr(unreal.BWLightMode, mode), candela=float(cd)*GAIN.get(FOLDER[0], 1), color=LC(*color, 1), range=rng*100., cone_inner=float(cone[0]), cone_outer=float(cone[1]), source_radius=float(src), scatter=float(scatter), shadows=shadow, light_offset=V(*[q*100 for q in offs]), light_aim=Ro(aim[0], aim[1]), on_delay=float(delay), spin_rate=float(spin), source=source(fix, kind, mode, cd, color)).items(): a.set_editor_property(k, v)
    if a.get_editor_property("source") in (unreal.BWLampSource.TUBE, unreal.BWLampSource.DISCHARGE) and (mode == "FAULTY" or on) and cd > 30: a.set_editor_property("strike_sound", snd("S_LampClick")); a.set_editor_property("attenuation", asset("/Game/Audio/Att_Small"))
    if rect: a.set_editor_property("rect_size", unreal.Vector2D(rect[0]*100, rect[1]*100))
    if on: a.set_editor_property("on_event", on)
    if off: a.set_editor_property("off_event", off)
    if standby: a.set_editor_property("standby", float(standby))
    if glow: a.set_editor_property("glow", [q for q in glow if q]); a.set_editor_property("glow_level", float(glow_level))
    if fix:
        m = mesh(fix)
        if m: a.fixture.set_static_mesh(m); cpd(a.fixture, **{**ZONE, **state})
        else: MISSING.add(fix)
        if fix == "Light_Caged": [a.fixture.set_default_custom_primitive_data_float(5+i, q*.14) for i, q in enumerate(color)]      # the globe shows the colour it throws
    return a
def ends(w):
    """Wetness of consecutive modules -> (value at the centre, change per module) so that neighbours meet at the same value."""
    e = [w[0], *[(a+b)/2 for a, b in zip(w, w[1:])], w[-1]]; return [((a+b)/2, b-a) for a, b in zip(e, e[1:])]
def rails(rects, opens=(), z=0, bent=()):
    """Guard rails and kick plates along the outer boundary of axis aligned platforms. rects: (x0, y0, x1, y1, has_kick)."""
    for i, (x0, y0, x1, y1, kick) in enumerate(rects):
        for side, (a, b, c) in dict(N=(x0, x1, y0), S=(x0, x1, y1), W=(y0, y1, x0), E=(y0, y1, x1)).items():
            cut = []
            for j, (p0, q0, p1, q1, _) in enumerate(rects):
                if j == i: continue
                if side in "NS" and abs((q1 if side == "N" else q0)-c) < .06: cut.append((p0, p1))
                if side in "WE" and abs((p1 if side == "W" else p0)-c) < .06: cut.append((q0, q1))
            for p0, q0, p1, q1 in opens:
                if side in "NS" and q0-.05 <= c <= q1+.05: cut.append((p0, p1))
                if side in "WE" and p0-.05 <= c <= p1+.05: cut.append((q0, q1))
            run = [(a, b)]
            for p, q in cut: run = [r for s, e in run for r in ((s, min(e, p)), (max(s, q), e)) if r[1]-r[0] > .22]
            for s, e in run:
                L = e-s; best = min(((abs(L/(n*p)-1)+.015*n, p, n) for p in (2.5, 1.8, 1.25, .6) for n in (1, 2, 3, 4)), key=lambda q: q[0]); _, p, n = best; sc = L/(n*p)
                for k in range(n):
                    m = s+L*(k+.5)/n; yaw = dict(N=0, S=180, E=90, W=270)[side]; x, y = (m, c+(.05 if side == "N" else -.05)) if side in "NS" else (c+(.05 if side == "W" else -.05), m)
                    nm = f"Rail_{int(round(p*100)):03d}"; nm = "Rail_250Bent" if p == 2.5 and any(abs(x-u)+abs(y-v) < .8 for u, v in bent) else nm
                    sm(nm, x, y, z, yaw, scale=(sc, 1, 1))
                    if not kick and p > .7: sm(f"Cat_Kick_{int(round(p*100)):03d}", x, y, z, yaw, scale=(sc, 1, 1))
def interact(cls, x, y, z, yaw=0, tag=None, **k):
    a = spawn(cls, x, y, z, Ro(0, yaw)); a.set_editor_property("tags", [tag] if tag else [])
    for n, v in k.items(): a.set_editor_property(n, v)
    if tag: a.set_actor_label("Use_"+tag)
    a.set_editor_property("attenuation", asset("/Game/Audio/Att_Medium")); a.set_editor_property("locked_sound", snd("S_Locked")); return a
def door(x, y, z, yaw, tag, requires=(), locked="잠겨 있다", prompt="문 열기", event=None, seconds=1.6, start_open=False):
    sm("Door_Frame", x, y, z, yaw); a = interact(unreal.BWDoor, x, y, z, yaw, tag, prompt=T(prompt), locked_text=T(locked), requires=list(requires), motion=unreal.BWDoorMotion.SPLIT_SLIDE, travel=72.0, seconds=seconds, use_sound=snd("S_Door_Slide"), start_open=start_open, focus_offset=V(0, 0, 125))
    if event: a.set_editor_property("event", event)
    a.leaf_a.set_static_mesh(mesh("Door_LeafL")); a.leaf_b.set_static_mesh(mesh("Door_LeafR"))
    for c, s, q in ((a.status, 1, 0), (a.status_back, -1, 180)): c.set_static_mesh(mesh("Door_Status")); c.set_relative_location(V(0, s*22.3, 240), False, False); c.set_relative_rotation(Ro(0, q), False, False)
    return a
def hatch(x, y, z, yaw, tag, start_open=False, **k):
    sm("Hatch_Frame", x, y, z, yaw); a = interact(unreal.BWDoor, x, y, z, yaw, tag, prompt=T("해치 열기"), motion=unreal.BWDoorMotion.SWING, travel=98.0, seconds=2.2, use_sound=snd("S_Door_Swing"), start_open=start_open, focus_offset=V(0, 0, 110), **k)
    a.leaf_a.set_static_mesh(mesh("Hatch_Leaf")); a.leaf_a.set_relative_location(V(-50, 0, 0), False, False); return a
def sound(n, x, y, z, vol=1, att="Att_Medium", on=None, off=None, every=None, fade=2):
    a = spawn(unreal.BWSound, x, y, z, label="Snd_"+n); c = a.audio; c.set_editor_property("sound", snd(n)); a.set_editor_property("volume", float(vol)); a.set_editor_property("fade_seconds", float(fade))
    if att: c.set_editor_property("attenuation_settings", asset("/Game/Audio/"+att))
    else: c.set_editor_property("allow_spatialization", False)
    if on: a.set_editor_property("on_event", on)
    if off: a.set_editor_property("off_event", off)
    if every: a.set_editor_property("interval", unreal.Vector2D(*every))
    return a
def fx(kind, x, y, z, pitch=90, yaw=0, on=None, off=None, block=None, **k):
    a = spawn(unreal.BWParticles, x, y, z, Ro(pitch, yaw), "FX_"+kind); a.set_editor_property("kind", getattr(unreal.BWParticleKind, kind.upper())); a.set_editor_property("material", mat("FX_"+dict(STEAM="Steam", SPARKS="Spark", DRIP="Drip", DUST="Dust")[kind.upper()]))
    for n, v in k.items(): a.set_editor_property(n, V(*v) if isinstance(v, tuple) else v if isinstance(v, int) and n == "count" else float(v))
    if on: a.set_editor_property("on_event", on)
    if off: a.set_editor_property("off_event", off)
    if block: a.set_editor_property("blocker_extent", V(*[q*100 for q in block]))
    return a
def decal(n, x, y, z, w, h, face="floor", yaw=0, depth=.25, sort=0):
    """w x h metres. face floor: image up points to -Y at yaw 0. N/S/E/W: on a wall whose front looks to that side."""
    if n in ("PuddleA", "PuddleB"): decal("Damp"+n[-1], x, y, z, w*1.22, h*1.22, face, yaw, depth, sort); sort += 2      # the water comes last, above salt and stains
    if face == "floor" and depth == .25: depth = .12
    a = spawn(unreal.DecalActor, x, y, z, label="D_"+n); c = a.decal; c.set_decal_material(mat("D_"+n)); c.set_editor_property("decal_size", V(depth*50, w*50, h*50)); c.set_editor_property("sort_order", sort); c.set_editor_property("fade_screen_size", .002)
    if face == "floor": q = unreal.MathLibrary.make_rot_from_xz(V(0, 0, -1), V(*(lambda t: (math.sin(t), -math.cos(t), 0))(math.radians(yaw))))
    else: f = dict(N=(0, 1, 0), S=(0, -1, 0), E=(-1, 0, 0), W=(1, 0, 0))[face]; q = unreal.MathLibrary.make_rot_from_xz(V(*f), V(0, 0, 1)); q = unreal.MathLibrary.compose_rotators(Ro(0, 0, yaw), q)
    a.set_actor_rotation(q, False); return a
def trigger(x, y, z, sx, sy, sz, event, text=None, requires=(), sound_=None):
    a = spawn(unreal.BWTrigger, x, y, z, label="Trigger_"+(event or "text")); a.box.set_box_extent(V(sx*50, sy*50, sz*50), False)
    if event: a.set_editor_property("event", event)
    if text: a.set_editor_property("text", T(text))
    if requires: a.set_editor_property("requires", list(requires))
    if sound_: a.set_editor_property("sound", snd(sound_))
    return a
def terminal(x, y, z, tag, title, body, prompt="기록 읽기", event=None):
    a = interact(unreal.BWTerminal, x, y, z, 0, tag, title=T(title), body=T(body), prompt=T(prompt), focus_offset=V(0, 0, 0), use_sound=snd("S_UI")); 
    if event: a.set_editor_property("event", event)
    return a
exec(open(ROOT+"/Tools/ue/layout.py", encoding="utf-8").read(), globals())
ok = LEV.save_current_level(); ok or unreal.log_error("NB7 map was not saved"); log("actors", len(ACT.get_all_level_actors()), "missing", sorted(MISSING)); json.dump(COUNT, open(ROOT+"/Game/Saved/level_counts.json", "w"), indent=0); ok and log("DONE")
