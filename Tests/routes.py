"""Generates the JSON routes the in-game runner plays (Game/Source/Brineworks/BWTestRunner.cpp). Metres, UE axes.
python Tests/routes.py -> Tests/route_*.json"""
import json, math, os
D = os.path.dirname(os.path.abspath(__file__))
S = []
def op(o, **k): S.append(dict(op=o, **k))
def go(*pts, z=0, run=False, tol=0, pitch=-4):
    for x, y in pts: op("move", p=[x, y, z], flag=run, value=tol, pitch=pitch)
def use(n, wait=0, refused=False, event=None):
    op("use", name=n, flag=refused)
    if wait: op("wait", value=wait)
    if event: op("event", name=event)
def zone(n): op("zone", name=n)
def dump(name):
    json.dump(S, open(os.path.join(D, f"route_{name}.json"), "w"), indent=0); print(name, len(S)); S.clear()

def main_route():
    """The whole intended playthrough including every lock that must refuse first."""
    op("hud", flag=True); op("perf", flag=True); zone("A_CrewLock"); go((-6.4, 1.4)); use("Lock", refused=True); go((-3.1, 0), (-1.4, 0)); use("DoorA", 2.4); zone("B_Spine"); go((1.0, 0), (6.0, .1), (12.0, .1), (15.6, -.05), (17.6, -.25)); op("event", name="Collapse")
    go((18.7, -.35)); use("HatchN", 2.6); zone("B_StairWell"); go((18.75, -1.6), (18.75, -3.4), (18.9, -4.9)); use("Gate", refused=True); go((18.3, -3.36), (17.2, -3.36), (11.25, -3.36)); zone("C_PumpGallery"); go((11.25, -1.8), (11.25, .45), (12.9, .5), z=-4); op("noevent", name="SteamOff")
    go((9.8, .4), (6.2, .35), (4.35, .1), z=-4); use("V12", 3.9, event="SteamOff"); go((6.2, .35), (11.0, .45), (14.0, .45), (18.6, .3), z=-4); use("DoorC", 2.7)
    zone("D_HallFloor"); go((18.75, 3.3), (17.0, 6.6), (12.8, 9.4), (11.0, 13.2), (10.0, 18.6), (7.75, 22.6), z=-4); go((7.75, 21.6), (7.75, 16.7), (7.75, 15.3)); zone("D_HallRing"); go((9.6, 14.9), (14.0, 14.9), (15.35, 16.7), (17.0, 18.3), (18.75, 18.72), (20.6, 18.25), (22.1, 16.7), (22.7, 14.95), (24.6, 14.9), (26.75, 14.4), (26.75, 12.05), (29.7, 11.4)); go((29.75, 12.7), (29.75, 18.8), (29.9, 19.9), z=4.5)
    go((30.9, 19.9), z=4.5); use("DoorE", 1.9); zone("E_Control"); go((33.0, 19.9), (36.0, 18.4), (36.0, 13.5), z=4.5); use("DoorE2", refused=True); go((34.75, 15.3), z=4.5); use("LogControl", 1.0); op("close"); go((36.4, 16.4), (38.1, 17.6), z=4.5); op("noevent", name="MainPower"); use("MB1", 2.0, event="MainPower"); go((36.2, 16.2), (36.0, 13.4), z=4.5); use("DoorE2", 1.9)
    zone("F_Link"); go((36.0, 12.0), (36.0, 8.0), z=4.5); use("DoorF", 1.9); zone("F_Lab"); go((36.0, 5.4), (35.0, 2.6), (34.6, -1.6), (36.8, -1.35), z=4.5); use("LogLab", 1.0); op("close"); go((38.4, -1.9), (39.7, -2.75), (41.0, -2.5), (43.4, -2.5), z=4.5); use("DoorF2", 1.9)
    zone("F_StairDown"); go((43.5, -4.9), (42.4, -5.06), z=4.5); go((36.2, -5.06), (34.6, -4.6), (34.3, -.6), (34.0, 0)); use("DoorB2", 1.9); zone("B2_SpineEast"); go((31.6, 0), (28.8, .1), (26.35, -.35)); use("HatchE", 2.6); zone("B_Bypass"); go((26.25, -1.6), (26.25, -4.6), (24.6, -5.0), (21.4, -4.92)); use("Gate", 3.0, event="GateOpen"); go((20.0, -4.92), (18.75, -4.6), (18.75, -1.6), (18.7, -.3), (17.2, -.25))
    zone("B_Return"); go((12.0, .1), (6.0, .1), (1.0, 0), (-1.4, 0), (-3.1, 0), (-6.3, 1.4), run=True); use("Lock", 3.4, event="Escaped"); op("perf", flag=False); op("wait", value=1.0); dump("main")

def film():
    """The full playthrough again for the video: seen over the shoulder in the hall and in the laboratory, with the game's sound recorded."""
    main_route(); s = json.load(open(os.path.join(D, "route_main.json"))); out = [dict(op="audio", flag=True)]; third = {"D_HallRing": True, "E_Control": False, "F_Lab": True, "F_StairDown": False}
    for q in s:
        if q["op"] == "perf": continue
        out.append(q)
        if q["op"] == "zone" and q["name"] in third: out.append(dict(op="view", flag=third[q["name"]]))
    S.extend(out+[dict(op="wait", value=2.0), dict(op="audio", flag=False), dict(op="wait", value=3.0)]); dump("film")

VIEWS = [   # name, x, y, z(floor), yaw, pitch
    ("01_lock", -1.6, .5, 0, 176, -3), ("02_spine", 1.6, .25, 0, 1, -2), ("03_spine_window", 10.6, -.4, 0, 28, -2), ("04_collapse", 15.7, .1, 0, -4, -3), ("05_vestibule", 18.5, -3.2, 0, -62, -4), ("06_stairwell", 17.2, -3.36, 0, 180, -18),
    ("07_pumps", 10.4, .75, -4, -14, -3), ("08_steam", 11.6, .6, -4, -6, -2), ("09_valve", 5.2, .35, -4, 184, -5), ("10_hall_entry", 18.75, 3.1, -4, 90, 14), ("11_hall_low", 11.4, 6.0, -4, 52, 10), ("12_hall_bridge", 9.4, 15.2, 0, -8, -3), ("13_hall_ring", 24.8, 14.6, 0, 172, 6), ("14_hall_overlook", 28.0, 19.9, 4.5, 208, -10),
    ("15_control", 38.6, 21.4, 4.5, 222, -4), ("16_console", 35.0, 15.4, 4.5, 186, -10), ("17_link", 36.0, 11.4, 4.5, -90, -3), ("18_lab", 33.2, 5.6, 4.5, -38, -5), ("19_quarantine", 40.6, -2.2, 4.5, 58, -3), ("20_lab_stair", 43.2, -5.0, 4.5, 184, -16), ("21_spine_east", 32.0, .1, 0, 180, -2), ("22_bypass", 26.6, -4.7, 0, 182, -3)]
def views(name, pick=None, power=False, settle=70, third=False):
    op("hud", flag=False)
    if power: [op("fire", name=n) for n in ("SteamOff", "MainPower", "GateOpen")]; op("wait", value=14)
    if third: op("view", flag=True)
    for n, x, y, z, yaw, pitch in VIEWS:
        if pick and n[:2] not in pick: continue
        if third and n[:2] in ("18", "21"): x, y = x+math.cos(math.radians(yaw)), y+math.sin(math.radians(yaw))      # these two stand with the back 0.5 m from a wall, where no camera can have the 90 cm that "body" asks for: one metre forward
        op("place", p=[x, y, z], value=yaw, pitch=pitch); op("shot", name=("p_" if power else "")+("t_" if third else "")+n, value=settle)
        if third: op("body", value=90)
    dump(name)
def perf(name="perf", pick=("01", "03", "04", "07", "10", "11", "13", "14", "16", "18", "19", "21")):
    """Frame cost with everything running: at each stop the camera settles, then sweeps a full turn while frames are recorded."""
    import math
    op("hud", flag=True); op("fire", name="SteamOff"); op("fire", name="MainPower"); op("wait", value=16); op("perf", flag=True)
    for n in pick:
        v = next(q for q in VIEWS if q[0].startswith(n)); zone("settle"); op("place", p=list(v[1:4]), value=v[4], pitch=v[5]); op("wait", value=1.0); zone(v[0])
        for k in (90, 180, 270, 360): a = math.radians(v[4]+k); op("look", p=[v[1]+6*math.cos(a), v[2]+6*math.sin(a), v[3]+1.6+(1.5 if v[0][:2] in ("10", "11", "13") else 0)], value=5)
    zone("settle"); op("perf", flag=False); op("wait", value=.5); dump(name)
def stability():
    """Consecutive frames from a still and from a slowly moving camera with all lamps held steady: whatever still changes from frame to frame is an artefact (Tests/flicker.py)."""
    op("hud", flag=False); op("console", name="bw.LampHold 1"); op("console", name="r.FilmGrain 0"); op("fire", name="SteamOff"); op("wait", value=2)
    for n in ("02", "05", "07", "11", "13", "15", "18", "19"):
        v = next(q for q in VIEWS if q[0].startswith(n))
        for tag, speed in (("still", 0), ("move", 25)): op("place", p=list(v[1:4]), value=v[4], pitch=v[5]); op("burst", name=f"{v[0]}_{tag}", value=14, pitch=speed)
    dump("stability")
def flick():
    """Two seconds of the damaged lamps as the player sees them (nothing held), 60 pictures per second."""
    op("hud", flag=False); op("console", name="r.FilmGrain 0"); op("wait", value=3)
    for n in ("02", "07", "19"): v = next(q for q in VIEWS if q[0].startswith(n)); op("place", p=list(v[1:4]), value=v[4], pitch=v[5]); op("burst", name=v[0], value=150)
    dump("flick")
def lumen():
    """Diagnostic pictures of what the ray tracing scene and the Lumen surface cache really contain."""
    op("hud", flag=False); op("console", name="bw.BodyInRays 0"); op("wait", value=2)
    for n in ("02", "07", "11", "13", "15", "18"):
        v = next(q for q in VIEWS if q[0].startswith(n)); op("place", p=list(v[1:4]), value=v[4], pitch=v[5])
        for m, c in (("lit", 0), ("scene", 3), ("geo", 6), ("cache", 5), ("refl", 4)): op("console", name=f"r.Lumen.Visualize {c}"); op("shot", name=f"{v[0]}_{m}", value=50)
        op("console", name="r.Lumen.Visualize 0")
    dump("lumen")
_C, _H, _S = {"r.RayTracing.Nanite.Mode": 2}, {"r.Lumen.HardwareRayTracing.LightingMode": 2}, {"r.MegaLights.DownsampleMode": 1}; _P = {"r.ScreenPercentage": 67}
RT = {   # rendering set-ups that are compared with each other in one run; every one is a change against the engine's Epic defaults
    "epic": {}, "r67": _P, "r75": {"r.ScreenPercentage": 75}, "r85": {"r.ScreenPercentage": 85}, "native": {"r.ScreenPercentage": 100},
    "base": _P, "clas": {**_P, **_C}, "hit": {**_P, **_C, **_H}, "shadow": {**_P, **_C, **_S}, "gather": {**_P, **_C, "r.Lumen.ScreenProbeGather.DownsampleFactor": 8},
    "glass": {**_P, **_C, "r.Lumen.TranslucencyReflections.FrontLayer.Enable": 1, "r.MegaLights.FrontLayerTranslucency.SpecularOnly": 0, "r.MegaLights.FrontLayerTranslucency.SoftShadows": 1, "r.MegaLights.FrontLayerTranslucency.TexturedRectLights": 1}}
RT["hitmat"] = {**RT["hit"], "r.Lumen.HardwareRayTracing.HitLighting.DirectLighting": 0}; RT["hitlow"] = {**RT["hit"], "r.Lumen.HardwareRayTracing.HitLighting.ShadowMode": 1, "r.Lumen.Reflections.MaxRoughnessToTraceClamp": .25}
RT["hithalf"] = {**RT["hitlow"], "r.Lumen.Reflections.DownsampleFactor": 2, "r.Lumen.Reflections.DownsampleCheckerboard": 1}; RT["hitmatlow"] = {**RT["hitmat"], "r.Lumen.Reflections.MaxRoughnessToTraceClamp": .3}
RT0 = {"r.Lumen.HardwareRayTracing.HitLighting.DirectLighting": 1, "r.Lumen.HardwareRayTracing.HitLighting.ShadowMode": 2, "r.Lumen.Reflections.MaxRoughnessToTraceClamp": 1, "r.Lumen.Reflections.DownsampleFactor": 1, "r.Lumen.Reflections.DownsampleCheckerboard": 0, "r.ScreenPercentage": 0, "r.RayTracing.Nanite.Mode": 0, "r.Lumen.HardwareRayTracing.LightingMode": 0, "r.MegaLights.DownsampleMode": 2, "r.Lumen.ScreenProbeGather.DownsampleFactor": 16, "r.Lumen.TranslucencyReflections.FrontLayer.Enable": 0, "r.MegaLights.FrontLayerTranslucency.SpecularOnly": 1, "r.MegaLights.FrontLayerTranslucency.SoftShadows": 0, "r.MegaLights.FrontLayerTranslucency.TexturedRectLights": 0}
def compare(name, sets, pick=("07", "11", "14", "18", "19"), shots=False, RT=RT, RT0=RT0, turn=(0,)):
    """Same views with several rendering set-ups one after the other, so that all of them meet the same conditions; zone = set-up. Read with Tests/cost.py."""
    op("hud", flag=False); op("console", name="bw.LampHold 1"); op("console", name="r.FilmGrain 0"); op("fire", name="SteamOff"); op("fire", name="MainPower"); op("wait", value=8)
    last = dict(RT0)
    for n, dy in [(n, dy) for n in pick for dy in turn]:
        v = next(q for q in VIEWS if q[0].startswith(n)); op("place", p=list(v[1:4]), value=v[4]+dy, pitch=v[5])
        for c in sets:
            want = {**RT0, **RT[c]}; [op("console", name=f"{k} {x}") for k, x in want.items() if last.get(k) != x]; last = want
            zone("settle"); op("wait", value=.8); zone(c); op("perf", flag=True); op("wait", value=.9); op("perf", flag=False)
            if shots: op("shot", name=f"{v[0]}_{c}", value=30)
    dump(name)
def lampstep():
    """Lamps that can flicker are switched from full to dark and back in one frame; shows how long bounce light, reflections and fog lag behind."""
    op("hud", flag=False); op("console", name="r.FilmGrain 0"); op("wait", value=1)
    for n in ("02", "07", "19"):
        v = next(q for q in VIEWS if q[0].startswith(n)); op("place", p=list(v[1:4]), value=v[4], pitch=v[5])
        op("console", name="bw.LampHold 1"); op("burst", name=f"{v[0]}_on", value=2); op("console", name="bw.LampHold 0"); op("follow", name=f"{v[0]}_off", value=24); op("console", name="bw.LampHold 1"); op("follow", name=f"{v[0]}_back", value=24)
    dump("lampstep")
def gpu():
    """Writes the engine's GPU cost breakdown for the most expensive directions into the log; read with Tests/gpu.py."""
    op("hud", flag=True); op("fire", name="SteamOff"); op("fire", name="MainPower"); op("wait", value=10)
    for n, dy in (("19", 0), ("19", 90), ("19", 180), ("19", 270), ("16", 90), ("10", 0)):
        v = next(q for q in VIEWS if q[0].startswith(n)); op("place", p=list(v[1:4]), value=v[4]+dy, pitch=0); zone(f"{n}+{dy}"); op("wait", value=1.0); op("console", name="ProfileGPU"); op("wait", value=.4)
    dump("gpu")
_F = {"r.ScreenPercentage": 75, "r.RayTracing.Nanite.Mode": 2}; _U = {"r.LumenScene.DirectLighting.UpdateFactor": 8, "r.LumenScene.Radiosity.UpdateFactor": 16}
LAG = {"epic": _F, "scene4": {**_F, **_U}, "short": {**_F, **_U, "r.Lumen.ScreenProbeGather.Temporal.MaxFramesAccumulated": 5, "r.Lumen.Reflections.Temporal.MaxFramesAccumulated": 8, "r.VolumetricFog.HistoryWeight": .75, "r.Lumen.TranslucencyVolume.Temporal.HistoryWeight": .75}}
TRIM0 = {"r.LumenScene.DirectLighting.UpdateFactor": 8, "r.LumenScene.Radiosity.UpdateFactor": 16, "r.MegaLights.DownsampleMode": 1, "r.MegaLights.FrontLayerTranslucency.SpecularOnly": 0, "r.MegaLights.FrontLayerTranslucency.SoftShadows": 1, "r.MegaLights.FrontLayerTranslucency.TexturedRectLights": 1,
    "r.Lumen.Reflections.MaxRoughnessToTraceClamp": .25, "r.ScreenPercentage": 0, "r.Lumen.ScreenProbeGather.TracingOctahedronResolution": 8, "r.Lumen.TranslucencyReflections.FrontLayer.Enable": 1, "r.RayTracing.Nanite.Mode": 0, "r.Lumen.Reflections.DownsampleFactor": 1}
TRIM0["r.Lumen.ScreenProbeGather.RadianceCache.NumProbesToTraceBudget"] = 1200
TRIM = {"final": {}, "probes350": {"r.Lumen.ScreenProbeGather.RadianceCache.NumProbesToTraceBudget": 350}, "scene4": {"r.LumenScene.DirectLighting.UpdateFactor": 4, "r.LumenScene.Radiosity.UpdateFactor": 8}, "scene16": {"r.LumenScene.DirectLighting.UpdateFactor": 16, "r.LumenScene.Radiosity.UpdateFactor": 32}, "front1": {"r.MegaLights.FrontLayerTranslucency.SpecularOnly": 1, "r.MegaLights.FrontLayerTranslucency.SoftShadows": 0, "r.MegaLights.FrontLayerTranslucency.TexturedRectLights": 0},
    "front0": {"r.Lumen.TranslucencyReflections.FrontLayer.Enable": 0}, "ml2": {"r.MegaLights.DownsampleMode": 2}, "rough2": {"r.Lumen.Reflections.MaxRoughnessToTraceClamp": .2}, "sp70": {"r.ScreenPercentage": 70}, "gather7": {"r.Lumen.ScreenProbeGather.TracingOctahedronResolution": 7}, "clas": {"r.RayTracing.Nanite.Mode": 2}}  # single savings against the shipped settings
LAG["final"] = {"r.LumenScene.DirectLighting.UpdateFactor": 8, "r.LumenScene.Radiosity.UpdateFactor": 16, "r.Lumen.ScreenProbeGather.Temporal.MaxFramesAccumulated": 5, "r.Lumen.Reflections.Temporal.MaxFramesAccumulated": 8, "r.VolumetricFog.HistoryWeight": .75, "r.Lumen.TranslucencyVolume.Temporal.HistoryWeight": .75}  # what the project ships with (Game/Config/DefaultScalability.ini)
LAG0 = {"r.LumenScene.DirectLighting.UpdateFactor": 32, "r.LumenScene.Radiosity.UpdateFactor": 64, "r.Lumen.ScreenProbeGather.Temporal.MaxFramesAccumulated": 10, "r.Lumen.Reflections.Temporal.MaxFramesAccumulated": 12, "r.VolumetricFog.HistoryWeight": .9, "r.Lumen.TranslucencyVolume.Temporal.HistoryWeight": .9}
LAG0["r.Lumen.ScreenProbeGather.RadianceCache.NumProbesToTraceBudget"] = 350; LAG0["r.LumenScene.Radiosity.Temporal.MaxFramesAccumulated"] = 4; LAG0["r.MegaLights.Temporal.MaxFramesAccumulated"] = 12
LAG["probes"] = {**LAG["final"], "r.Lumen.ScreenProbeGather.RadianceCache.NumProbesToTraceBudget": 2000}; LAG["fastscene"] = {**LAG["probes"], "r.LumenScene.DirectLighting.UpdateFactor": 2, "r.LumenScene.Radiosity.UpdateFactor": 2}
LAG["nohist"] = {**LAG["fastscene"], "r.Lumen.ScreenProbeGather.Temporal.MaxFramesAccumulated": 1, "r.Lumen.Reflections.Temporal.MaxFramesAccumulated": 2, "r.LumenScene.Radiosity.Temporal.MaxFramesAccumulated": 1}  # upper limit, not usable
def lag(name, sets, pick=("02", "07", "19")):
    """lampstep for several history set-ups in one run; read with Tests/lag.py."""
    op("hud", flag=False); op("console", name="r.FilmGrain 0"); op("wait", value=1); last = {}
    for n in pick:
        v = next(q for q in VIEWS if q[0].startswith(n)); op("place", p=list(v[1:4]), value=v[4], pitch=v[5])
        for c in sets:
            want = {**LAG0, **LAG[c]}; [op("console", name=f"{k} {x}") for k, x in want.items() if last.get(k) != x]; last = want
            op("console", name="bw.LampHold 1"); op("burst", name=f"{v[0]}_{c}_on", value=6); op("console", name="bw.LampHold 0"); op("follow", name=f"{v[0]}_{c}_off", value=30); op("burst", name=f"{v[0]}_{c}_dark", value=4)
    dump(name)
def menu():
    """The title, every menu page and the key strip, driven with real key events on both devices, then a short piece of play to prove that the controls work afterwards."""
    def key(*n, hold=0): [op("key", name=k, value=hold) for k in n]
    def page(n, paused=False, title=False, wait=3): op("menu", name=n, pitch=1 if paused else 0, flag=title, value=wait)
    def pic(n, wait=45): op("uishot", name=n, value=wait)
    op("hud", flag=True); page("None"); op("title"); op("wait", value=4.0); page("Title"); pic("01_title"); key("SpaceBar"); page("Main"); op("wait", value=1); pic("02_main")
    key("Down", "Down", "Enter"); page("Controls", title=True); pic("03_controls"); key("Escape"); page("Main"); key("Up", "Enter"); page("Settings", title=True); op("setting", name="RenderScale", value=75); pic("04_settings_graphics")
    key("Down", "Down", "Right"); op("setting", name="RenderScale", value=100); op("wait", value=1); pic("05_settings_cinematic"); key("Left"); op("setting", name="RenderScale", value=75); key("Down", "Left"); op("setting", name="RenderScale", value=70); key("Up", "Right"); op("setting", name="RenderScale", value=75)
    key("E"); pic("06_settings_sound"); key("Left"); op("setting", name="Volume", value=.95); key("Right"); op("setting", name="Volume", value=1); key("Gamepad_RightShoulder"); pic("07_settings_controls"); key("E"); pic("08_settings_display"); key("Escape"); page("Main"); key("Up", "Enter"); page("None", wait=6)
    op("input", flag=True); op("wait", value=3); pic("09_play"); op("mouse", value=30, pitch=0); op("mouse", value=-30, pitch=12); op("place", p=[-6.0, 1.4, 0], value=160); op("wait", value=.6); pic("10_prompt")
    key("H"); op("setting", name="bShowKeys", value=0); pic("11_strip_off"); key("Gamepad_DPad_Down"); op("setting", name="bShowKeys", value=1); pic("12_strip_gamepad"); key("W", hold=.5); key("V"); op("wait", value=1.2); pic("13_third"); key("V")
    key("Escape"); page("Pause", paused=True); op("wait", value=.6); pic("14_pause"); key("Down", "Enter"); page("Settings", paused=True); pic("15_pause_settings"); key("Escape"); page("Pause", paused=True); key("Escape"); page("None"); op("wait", value=.5)
    key("Gamepad_Special_Right"); page("Pause", paused=True); key("Up", "Enter"); page("Confirm", paused=True); pic("16_confirm"); key("Enter"); page("Pause", paused=True); key("Gamepad_FaceButton_Right"); page("None"); op("fire", name="Escaped"); page("Ending", wait=5); op("wait", value=1); pic("17_ending"); dump("menu")
if __name__ == "__main__":
    menu(); stability(); flick(); lumen(); lampstep(); lag("lag", ("final", "probes", "fastscene", "nohist"), ("02",)); compare("cost_a", ("epic", "r67", "r75", "r85", "native")); compare("cost_b", ("base", "clas", "hit", "shadow", "gather", "glass")); compare("cost_c", ("clas", "hit", "hitmat", "hitmatlow", "hitlow", "hithalf"), ("05", "11", "18", "19"), shots=True)
    film(); views("views"); views("views_power", power=True); gpu(); compare("trim", ("final", "probes350", "scene4", "rough2", "front1"), ("19", "10"), RT=TRIM, RT0=TRIM0, turn=(0, 90)); perf(); perf("hitch", ("01", "04", "16", "19")); views("views_third", ("02", "05", "07", "12", "16"), third=True); views("views_third_power", ("13", "16", "18", "21"), third=True, power=True)
