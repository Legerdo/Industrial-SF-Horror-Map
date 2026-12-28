# NB-7 layout, executed inside level.py. Sizes and planes are explained in Docs/DESIGN.md section 6.
E2 = 4.5                                                                       # floor of control room, lab and the upper landings
S = Frame(0, 0, 0)                                                             # spine axis
def wire_door(tag, x, y, z, yaw, infill=0, **k):
    d = door(x, y, z, yaw, tag, **k); n = (-math.sin(math.radians(yaw)), math.cos(math.radians(yaw)))
    if infill: sm("Shell_DoorInfill", x+n[0]*.17*infill, y+n[1]*.17*infill, z, yaw if infill > 0 else yaw+180, col=False)
    return d

# =============================================================== A  crew lock  x -8.12..-0.62
FOLDER[0] = "A_CrewLock"; ZONE = dict(grime=.1, wear=.1)
sm("Lock_OuterHatch", -8.12, 0, 0, 270); sm("Shell_Wall600x320Door", -.62, 0, 0, 90); wire_door("DoorA", -.36, 0, 0, 90, infill=-1, prompt="내부 문 열기", seconds=2.0)
for i, x in enumerate((-6.87, -4.37, -1.87)):
    sm(("Lock_WallA", "Lock_WallLocker", "Lock_WallA")[i], x, -3, 0, 0); sm(("Lock_WallA", "Lock_WallA", "Lock_WallLocker")[i], x, 3, 0, 180)
    for y, q in ((-1.5, 0), (1.5, 180)): on = (i, q) in ((1, 0), (2, 180)); sm("Lock_Ceil", x, y, 3.2, q, dim=0 if on else .985); sm("Lock_Floor", x, y, 0, q, wet=(.15, .20, .30)[i], wetx=(0, .04, .04)[i])
    for y, q in ((-1.5, 0), (1.5, 180)):
        if (i, q) in ((1, 0), (2, 180)): lamp(None, x, y, 3.12, kind="RECT", cd=150, color=COOL, rng=9, rect=(1.25, .2), offs=(0, 0, 0), mode="FAULTY" if i == 2 else "STEADY")
sm("Lock_DeconArch", -3.12, 0, 0, 90); sm("Lock_Bench", -5.3, -2.1, 0, 0); sm("Lock_Bench", -4.4, 1.55, 0, 172); sm("Prop_Helmet", -4.1, 1.5, .52, 200); sm("Prop_Boots", -4.95, 1.15, 0, 150); sm("Prop_Umbilical", -5.9, 1.9, .02, 30); sm("Prop_Extinguisher", -7.6, -2.82, 1.2, 0)
sm("Prop_Crate", -7.1, -2.45, 0, 4); sm("Prop_CrateSmall", -7.05, -2.45, .51, -14); sm("Prop_Umbilical", -.95+.0, -2.3, .01, 200)
lk = interact(unreal.BWLever, -7.25, 2.87, 1.42, 180, "Lock", prompt=T("외부 해치 가동"), locked_text=T("로크에 전원이 없다. 주 모선이 내려가 있다"), requires=["MainPower", "GateOpen"], event="Escaped", turn=Ro(0, 0), seconds=3.0, done_text=T("압력 평형. 외부 해치 개방"), use_sound=snd("S_PowerUp")); lk.get_editor_property("handle_").set_static_mesh(mesh("Lock_Panel"))
lamp("Light_Beacon", -7.7, 2.2, 3.18, roll=180, kind="POINT", cd=9, color=RED, rng=6, offs=(0, 0, .12), off="GateOpen", mode="PULSE")
lamp("Light_Beacon", -7.7, -2.2, 3.18, roll=180, kind="POINT", cd=22, color=(1, .55, .12), rng=8, offs=(0, 0, .12), on="GateOpen", mode="PULSE")
sm("Prop_Camera", -.75, -2.6, 2.75, 60); sm("Prop_Intercom", -.64, 1.75, 1.45, 90)
decal("ZoneA", -5.6, 0, 0, 1.5, 1.5, yaw=90); decal("Salt", -2.9, .3, 0, 2.6, 2.2); decal("Prints", -1.5, .1, 0, 2.4, 2.4, yaw=-90); decal("PuddleA", -3.4, .1, 0, 1.6, 1.5); decal("LeakSalt", -3.2, -2.98, 1.9, 1.2, 1.9, "N"); decal("Hazard", -.98, 0, 0, 1.7, .22, yaw=90)
sound("S_Hum_Elec", -4, 0, 3, .25, "Att_Small"); sound("S_Fan", -5, -2, 3, .22); sound("S_Knock", -8.4, 0, 1.5, .5, every=(38, 90)); fx("Dust", -4.3, 0, 1.6, count=60, extent=(330, 260, 140), speed=6, life=14, size_start=.5, size_end=1.3, opacity=.5)

# =============================================================== B  spine corridor  bays of 2.5 m
FOLDER[0] = "B_Spine"; ZONE = dict(grime=.15, wear=.2)
def spine_bay(F, u, n="A", s="A", fl="A", ce="A", dim=1, wet=.15, wetx=0, **k):
    W = dict(A="Spine_WallA", B="Spine_WallB", W="Spine_WallWindow", H="Spine_WallHatch")
    for side, q in ((n, 0), (s, 180)):
        if side: F(W[side], u, 0, 0, q, dim=dim if side != "H" else 0, wet=wet*.6, **k)
        if side == "W": F("Spine_WindowGlass", u, 0, 0, q, col=False, shadow=False)
    F(dict(A="Spine_FloorA", B="Spine_FloorB", G="Spine_FloorGrate")[fl], u, 0, 0, rnd.choice((0, 180)), wet=wet, wetx=wetx/2.5, **k); ce and F("Spine_Ceil"+ce, u, 0, 0, 0 if ce == "B" else rnd.choice((0, 180)), **k)
def foot(F, u, side, on=None, off=None, cd=7, color=(1, .52, .18), mode="STEADY"):
    """Real source behind a built-in plinth footlight."""
    x, y, z = F.at(u, side*1.30, .33); q = F.yaw+(0 if side < 0 else 180); lamp(None, x, y, z, q, "RECT", cd, color, 3.6, on=on, off=off, mode=mode, offs=(0, 0, 0), aim=(-24, 90), rect=(.8, .05), shadow=True, scatter=.6)
def tube(F, u, broken=False, cd=70, color=DAY, on=None, off=None, mode="STEADY", rng=7, z=2.75, delay=0):
    x, y, _ = F.at(u, 0); 
    if broken: sm("Light_TubeBroken", x, y, F.z+z, F.yaw); return
    lamp("Light_Tube", x, y, F.z+z, F.yaw, "RECT", cd, color, rng, on, off, mode, (0, 0, -.13), (-90, 0), rect=(1.15, .12), delay=delay)
SP = [("A", "B", "A", "A"), ("B", "A", "A", "A"), ("A", "A", "G", "A"), ("A", "W", "A", "A"), ("A", "B", "B", "B"), ("A", "W", "G", "A"), ("B", "A", "A", "B"), ("H", "A", "A", "A")]
LIT_N, LIT_S = {0, 3, 5, 6}, {1, 2, 4, 7}                                       # battery footlights still alive
SW = ends((.1, .15, .2, .35, .5, .6, .45, .4, .4, .4))
for i, (n, s, f, c) in enumerate(SP):
    u = 1.25+2.5*i; spine_bay(S, u, None, None, f, c, wet=SW[i][0], wetx=SW[i][1])
    for side, q, lit in ((n, 0, i in LIT_N), (s, 180, i in LIT_S)):
        S(dict(A="Spine_WallA", B="Spine_WallB", W="Spine_WallWindow", H="Spine_WallHatch")[side], u, 0, 0, q, dim=0 if lit or side == "H" else 1, wet=.2)
        if side == "W": S("Spine_WindowGlass", u, 0, 0, q, col=False, shadow=False)
        if lit and side != "H": foot(S, u, -1 if q == 0 else 1, cd=9 if i % 3 else 7)
for i in range(9): S("Spine_Frame", 2.5*i, 0)
S("Spine_Collapse", 22.5, 0)
for i in (8, 9): spine_bay(S, 1.25+2.5*i, "A", "A", "A" if i == 8 else "B", None, dim=1, wet=.4)   # the collapse module brings its own ceiling
tube(S, 1.25, cd=85, mode="FAULTY"); tube(S, 3.75, True); tube(S, 8.75, cd=60, on="MainPower"); tube(S, 11.25, cd=42, color=COOL, mode="FAULTY"); tube(S, 16.25, cd=95, mode="FLICKER"); tube(S, 6.25, cd=60, on="MainPower", delay=1.4)
lamp("Light_Caged", 18.75, -1.24, 2.35, 0, "POINT", 26, (1, .74, .42), 6); sm("Light_Work", 17.9, .72, 0, 205, dim=.9)
S("Cable_Droop25", 11.25, .75, 2.9); S("Cable_Torn", 12.6, -.8, 2.75, 40); S("Cable_Torn", 19.9, .5, 2.75, 120); S("Cable_Floor", 13.0, 1.02, 0, 4); S("Debris_Bolts", 19.4, .4, .002, 40); S("Debris_Insulation", 19.6, -.3, .002, 200); S("Debris_Plates", 20.0, .55, .002, 70); S("Debris_PanelLeaning", 16.58, 1.64, 0, 180)
S("Prop_ToolCart", 4.35, -.92, 0, 12); S("Prop_Toolbox", 3.2, -.75, 0, -28); S("Prop_Wrench", 3.55, -.28, 0, 66); S("Prop_Bucket", 11.9, -.95, 0, 40); S("Prop_HoseCoil", 7.35, 1.0, 0, 10); S("Prop_Barrier", 17.15, .84, 0, 24); S("Prop_Drum", 16.6, -.98, 0, 200); S("Prop_Extinguisher", 9.75, -1.33, 1.25, 0)
S("Prop_Camera", 12.6, -1.2, 2.45, 35); S("Prop_Jerrycan", 16.15, -1.02, 0, 80)
decal("ZoneB", 2.4, 0, 0, 1.35, 1.35, yaw=90)
decal("LeakWide", 11.0, -1.32, 1.6, 2.0, 1.5, "N"); decal("LeakB", 13.1, -1.33, 1.5, 1.0, 1.4, "N"); decal("LeakA", 5.6, 1.33, 1.45, .8, 1.3, "S"); decal("Oil", 4.0, -.45, 0, 1.3, 1.1, yaw=30); decal("DragDark", 17.6, -.35, 0, 1.3, 2.6, yaw=72); decal("PuddleB", 12.2, .3, 0, 2.0, 1.8, yaw=20); decal("PuddleA", 15.2, -.3, 0, 1.7, 1.4, yaw=100); decal("Prints", 9.0, .15, 0, 2.2, 2.2, yaw=90); decal("Prints", 14.7, -.1, 0, 2.2, 2.2, yaw=84); decal("Tide", 12.3, .3, 0, 2.6, 2.4); decal("HandDark", 18.0, -1.36, 1.35, .5, .6, "N"); decal("Spill", 16.75, -.75, 0, 1.4, 1.2)
trigger(16.6, 0, 1.2, 1.4, 2.6, 2.4, "Collapse", "통로가 무너져 있다. 북쪽 해치로 돌아가야 한다")
sound("S_Hum_Elec", 1.25, 0, 2.7, .3, "Att_Small"); sound("S_Creak", 21, 0, 2.5, .8, every=(14, 40)); sound("S_Spark", 20.4, .4, 2.5, .7, every=(2.5, 9)); sound("S_Amb_Bed", 10, 0, 2, .55, None); sound("S_Drip", 12.2, .3, 0, .5, every=(1.6, 4.2)); sound("S_Groan", 22, 0, 2, .6, "Att_Large", every=(45, 110))
fx("Sparks", 20.35, .45, 2.62, pitch=-70, yaw=170, count=34, speed=260, spread=38, life=.8, size_start=1.0, opacity=1, burst_every=4.2, extent=(2, 2, 2)); fx("Drip", 12.2, .3, 2.72, pitch=-90, count=2, speed=1, spread=2, life=.74, size_start=.7, opacity=.8, burst_every=1.4, extent=(20, 20, 0)); fx("Dust", 8, 0, 1.5, count=110, extent=(800, 120, 120), speed=6, life=14, size_start=.45, size_end=1.2, opacity=.45); fx("Dust", 19, 0, 1.6, count=70, extent=(200, 120, 120), speed=9, life=10, size_start=.5, size_end=1.8, opacity=.6)

# =============================================================== stair vestibule and well  (north of the spine)
FOLDER[0] = "B_StairWell"; ZONE = dict(grime=.3, wear=.25, wet=.2)
hatch(18.75, -1.62, 0, 0, "HatchN"); sm("Shell_HatchBack", 18.75, -2.485, 0, 180)
sm("Shell_Floor250x446", 18.75, -4.70, 0); sm("Shell_Ceil250x446", 18.75, -4.70, 3.1); sm("Shell_Wall270x315", 17.5, -5.585, 0, 270); sm("Shell_Wall250x315", 18.75, -6.92, 0, 0); sm("PG_Stair", 17.5, -3.36, FL, 180)
sm("Shell_StairN", 13.75, -4.235, FL, 0); sm("Shell_StairS", 13.75, -2.485, FL, 180); sm("Shell_Wall180x715", 10, -3.36, FL, 270); sm("Shell_Wall180x400", 17.5, -3.36, FL, 90); sm("Shell_Ceil750x180", 13.75, -3.36, 3.1); sm("Shell_Floor750x175", 13.75, -3.36, FL)
r_ = sm("Rail_250", 17.5+.05, -5.55, 0, 270); lamp("Light_Caged", 18.75, -6.80, 2.2, 0, "POINT", 30, (1, .78, .48), 6.5); lamp("Light_Caged", 10.12, -3.36, -1.55, 270, "POINT", 34, SODIUM, 7, mode="FLICKER"); lamp("Light_Caged", 14.9, -4.12, 1.15, 0, "POINT", 13, K(4600), 7)
sm("Prop_Shelf", 17.85, -6.1, 0, 270); sm("Prop_GasBottle", 19.6, -6.62, 0, 20); sm("Prop_CableReel", 19.45, -5.9, 0, 130); sm("Prop_Drum", 10.45, -4.0, FL, 40)
decal("LeakSalt", 14.6, -4.235, -1.0, 2.2, 3.4, "N"); decal("LeakB", 12.2, -2.485, -1.6, 1.8, 2.6, "S"); decal("PuddleA", 11.0, -3.3, FL, 1.8, 1.5); decal("Tide", 11.1, -3.3, FL, 2.2, 1.7); decal("HandDark", 17.52, -4.9, 1.3, .45, .55, "W")
sound("S_Drip", 11, -3.3, FL, .6, every=(1.2, 3.5)); fx("Drip", 11.0, -3.3, 2.9, pitch=-90, count=2, speed=1, spread=2, life=1.17, size_start=.8, opacity=.8, burst_every=2.2, extent=(15, 15, 0))

# bypass to the east part of the spine
FOLDER[0] = "B_Bypass"; ZONE = dict(grime=.25, wear=.3, wet=.1); BY = Frame(0, -4.92, 0)
for i, (n, s, f, c) in enumerate((("B", "A", "A", "A"), ("A", "A", "B", "B"), ("A", "H", "A", "A"))): spine_bay(BY, 21.25+2.5*i, n, s, f, c, dim=1)
for x in (22.5, 25.0): BY("Spine_Frame", x)
BY("Spine_GateFrame", 20.0); BY("Spine_EndWall", 27.5)
g = interact(unreal.BWDoor, 20.0, -4.92, 0, 90, "Gate", prompt=T("보안 게이트 열기"), locked_text=T("반대편에서 잠겨 있다"), requires=["Bypass"], motion=unreal.BWDoorMotion.SINGLE_SLIDE, travel=150.0, seconds=2.6, event="GateOpen", use_sound=snd("S_Door_Slide"), focus_offset=V(0, 0, 115)); g.leaf_a.set_static_mesh(mesh("Spine_GateLeaf")); g.leaf_a.set_relative_rotation(Ro(0, -90), False, False)
trigger(23.5, -4.92, 1.2, 2, 2.6, 2.4, "Bypass"); hatch(26.25, -2.46, 0, 0, "HatchE")
lamp("Light_Caged", 23.75, -6.2, 2.0, 0, "POINT", 9, RED, 6); tube(BY, 21.25, cd=44, color=COOL, mode="FAULTY"); BY("Light_TubeBroken", 26.25, 0, 2.75); BY("Prop_Crate", 24.4, -.9, 0, 5); BY("Prop_Crate", 24.45, -.88, .51, -7); BY("Prop_Shelf", 21.6, -1.0, 0, 0); BY("Prop_PalletJack", 26.9, .4, 0, 100); decal("DragDark", 23.6, -4.9, 0, 1.2, 2.6, yaw=90)

# =============================================================== C  pump gallery  axis y 0, floor -4
FOLDER[0] = "C_PumpGallery"; ZONE = dict(grime=.45, wear=.35, wet=.45); G_ = Frame(0, 0, FL)
for i in range(8):
    u = 3.75+2.5*i; w_ = ends((.35, .4, .5, .6, .85, .8, .7, .6))[i]; G_("PG_Floor", u, 0, 0, 0, wet=w_[0], wetx=w_[1]/2.5); G_("PG_CeilOpen" if u in (6.25, 13.75) else "PG_Ceil", u, 0, 3.4)
    if u == 11.25: G_("Shell_Passage", u, -2.485, 0, 180)
    else: G_("PG_WallA" if i % 2 else "PG_WallB", u, -1.3)
    if u == 18.75: G_("Shell_Wall250x340Door", u, 1.3, 0, 180)
    else: G_("PG_WallB" if i in (2, 5) else "PG_WallA", u, 1.3, 0, 180)
G_("Shell_Wall270x340", 2.5, 0, 0, 270); G_("Shell_Wall270x340", 22.5, 0, 0, 90)
PY, HZ = -.68, 2.75; PUMPS = ((6.25, "Pump_Unit"), (14.2, "Pump_UnitBurst"), (17.35, "Pump_Unit"))
for x, n in PUMPS: G_(n, x, PY); [G_("Pipe200_100", x+dx, PY+dy, 1.45, pitch=90) for dx, dy in ((-.40, .31), (-.84, -.31))]
def run(y, z, x0, x1, tees, piece="Pipe200_250"):
    """Straight header along +X with tees (branch down) at the given x and pipe lengths fitted between them."""
    cur = x0
    for t in [*[q-.3 for q in tees], None]:
        end = t if t is not None else x1; gap = end-cur
        while gap > .05:
            L = 2.5 if gap > 3.1 or 2.0 < gap <= 3.1 else 1.0; L0 = L; 
            if gap <= 3.1 and L == 2.5: L = gap
            elif L == 1.0: L = gap if gap < 1.35 else gap/2
            G_(piece if L0 == 2.5 else "Pipe200_100", cur, y, z, scale=(L/L0, 1, 1)); cur += L; gap = end-cur
        if t is not None: G_("Pipe200_Tee", cur, y, z, roll=180); cur += .6
run(PY+.31, HZ, 2.5, 20.05, [x-.40 for x, _ in PUMPS]); run(PY-.31, HZ, 2.5, 20.45, [x-.84 for x, _ in PUMPS])
for i in range(8): G_("Pipe200_Foil250", 2.5+2.5*i, .98, 2.82)
for x in (4.9, 9.9, 12.4, 19.9): [G_("Pipe200_Hanger", x, y, z) for y, z in ((PY+.31, HZ), (PY-.31, HZ), (.98, 2.82))]
for u, k in ((3.75, "B"), (6.25, ""), (8.75, "C"), (11.25, ""), (13.75, "B"), (16.25, "C")): G_("Pipe80_Rack250"+k, u, 1.19, 1.75, 180)
G_("Pipe80_End", 17.5, 1.19, 1.75, 180); G_("Pipe80_Wall", 2.5, 1.19, 1.75, 180)
G_("PG_Manifold", 8.75, -1.17, 1.35, 0); G_("PG_Exchanger", 20.85, -.72, 0, 0); G_("PG_TagP101", 5.95, -.17, .5); G_("PG_TagP103", 17.05, -.17, .5)
# V-12 steam isolation on the west end wall
vx, vz = 2.90, FL+1.15; sm("Pipe200_100", vx, 1.3, vz, 270); sm("Pipe200_Valve", vx, .30, vz, 270); sm("Pipe200_100", vx, -.30, vz, 270); sm("Pipe200_Stand115", vx, .75, vz, 270); sm("Pipe200_Stand115", vx, -.75, vz, 270)
v = interact(unreal.BWLever, vx+.55, 0, vz, 270, "V12", prompt=T("V-12 증기 차단 밸브 잠그기"), event="SteamOff", turn=Ro(810, 0), seconds=3.4, done_text=T("분출이 멎었다. 동쪽으로 지나갈 수 있다"), use_sound=snd("S_Valve")); v.get_editor_property("handle_").set_static_mesh(mesh("Valve_Wheel"))
lamp("Light_Caged", 2.62, .45, FL+2.35, 270, "POINT", 26, SODIUM, 5.5); lamp("Light_Tube", 11.25, 0, FL+3.05, 0, "RECT", 75, K(5600), 8, offs=(0, 0, -.13), aim=(-90, 0), rect=(1.15, .12)); lamp("Light_Tube", 21.0, .2, FL+3.05, 0, "RECT", 60, K(5600), 7, offs=(0, 0, -.13), aim=(-90, 0), rect=(1.15, .12), mode="FAULTY"); lamp("Light_Tube", 8.75, .1, FL+3.05, 0, "RECT", 120, K(4700), 8, offs=(0, 0, -.13), aim=(-90, 0), rect=(1.15, .12), on="MainPower", delay=.9); lamp("Light_Tube", 16.25, .1, FL+3.05, 0, "RECT", 120, K(4700), 8, offs=(0, 0, -.13), aim=(-90, 0), rect=(1.15, .12), on="MainPower", delay=1.7, mode="FLICKER"); lamp("Light_Foot", 3.75, 1.28, FL+.34, 180, "RECT", 6, (1, .52, .18), 3.4, offs=(0, .06, 0), aim=(-20, 90), rect=(.5, .05), scatter=.6)
lamp("Light_Foot", 3.75, 1.23, FL+.36, 180, "RECT", 30, (1, .58, .24), 4.0, offs=(0, -.10, 0), aim=(-20, -90), rect=(.4, .05), scatter=.5); lamp("Light_Foot", 5.55, -1.23, FL+.36, 0, "RECT", 24, (1, .58, .24), 4.0, offs=(0, .10, 0), aim=(-20, 90), rect=(.4, .05), scatter=.5); lamp("Light_Caged", 6.2, 1.19, FL+2.45, 180, "POINT", 24, SODIUM, 6.5); lamp("Light_Caged", 20.2, 1.19, FL+2.35, 180, "POINT", 30, SODIUM, 6.5, mode="FLICKER")
lamp("Light_Work", 15.95, .62, FL, 118, "SPOT", 420, K(4000), 11, offs=(.15, .25, 1.55), aim=(-8, 90), cone=(20, 58), scatter=2.2)
G_("Prop_HoseRun", 9.6, .35, 0, 6); G_("Prop_Drum", 9.35, .95, 0, 70); G_("Prop_DrumTipped", 9.7, -.72, 0, 190); G_("Prop_Bucket", 8.6, .95, 0, 0); G_("Prop_Workbench", 4.09, -.85, 0, 0, scale=(.93, 1, 1)); G_("Prop_GrinderSet", 5.0, .35, 0, 30); G_("Prop_Toolbox", 16.4, .95, 0, 95); G_("Debris_Plates", 14.4, .45, .002, 20); G_("Debris_Bolts", 13.4, .3, .002, 80); G_("Debris_Conduit", 12.6, -.6, .002, 40)
decal("PuddleB", 14.0, .5, FL, 2.4, 1.9, yaw=15); decal("PuddleA", 17.0, .55, FL, 2.4, 1.6, yaw=80); decal("Salt", 13.6, .35, FL, 2.8, 2.2, yaw=40); decal("Tide", 14.0, .5, FL, 3.0, 2.4); decal("LeakSalt", 13.7, 1.3, FL+1.5, 2.3, 2.6, "S"); decal("LeakB", 16.3, 1.3, FL+1.5, 2.2, 2.4, "S"); decal("LeakWide", 5.9, -1.3, FL+1.8, 2.2, 2.2, "N"); decal("Oil", 6.4, .1, FL, 1.8, 1.2); decal("Oil", 17.4, .1, FL, 1.5, 1.0, yaw=70); decal("LeakA", 20.8, -1.3, FL+1.8, 1.8, 2.6, "N"); decal("Prints", 9.9, .2, FL, 2.2, 2.2, yaw=-90); decal("EdgeSalt", 14.9, 1.15, FL, 3.0, .9, yaw=180); decal("ZoneC", 11.25, .2, FL, 1.1, 1.1, yaw=180); decal("Spill", 9.3, -.3, FL, 1.6, 1.4)
fx("Steam", 13.8, -.30, FL+1.42, pitch=8, yaw=78, off="SteamOff", block=(.35, 1.3, 1.6), count=130, speed=820, spread=6, life=.95, size_start=8, size_end=150, opacity=.36, rise=150, jet=1); fx("Steam", 13.8, -.35, FL+1.75, pitch=78, yaw=70, off="SteamOff", count=64, speed=330, spread=15, life=2.4, size_start=12, size_end=190, opacity=.18, rise=80, jet=.5); fx("Steam", 13.8, -.35, FL+1.5, pitch=70, yaw=80, on="SteamOff", count=18, speed=50, spread=20, life=2.8, size_start=8, size_end=80, opacity=.12, rise=30)
fx("Steam", 20.0, -.6, FL+.25, pitch=80, yaw=0, count=12, speed=40, spread=30, life=3.2, size_start=14, size_end=110, opacity=.12, rise=22); fx("Drip", 17.3, .6, FL+3.1, pitch=-90, count=2, speed=1, spread=2, life=.79, size_start=.8, opacity=.8, burst_every=1.1, extent=(10, 10, 0)); fx("Dust", 12, .3, FL+1.6, count=80, extent=(900, 90, 130), speed=8, life=12, size_start=.5, size_end=1.4, opacity=.45)
sound("S_Steam", 13.9, 0, FL+1.4, 1.0, off="SteamOff", fade=1.2); sound("S_Drip", 17.3, .6, FL, .6, every=(.9, 2.6)); sound("S_Water", 12, 1, FL-.3, .35); sound("S_Knock", 21.5, -.7, FL+1, .8, every=(24, 60)); sound("S_Machine", 6.25, -.6, FL+1, .45, on="MainPower", fade=6)
door(18.75, 1.60, FL, 180, "DoorC", prompt="홀로 나가는 문 열기", seconds=2.4)

# =============================================================== D  separation hall  x 6.25..31.25, y 2.4..27.4
FOLDER[0] = "D_Hall"; ZONE = dict(grime=.35, wear=.3, wet=.2); XS = [8.75+5*i for i in range(5)]; YS = [4.9+5*i for i in range(5)]; WETHALL = dict(Concrete="ConcreteHall", FloorPlate="FloorPlateHall")      # these know where the basin and the drains are
LOW = dict(N="BADAB", E="ABABA", S="BABAB", W="ABABA"); MID = dict(N="WWAAW", E="BAAAC", S="ABCAB", W="CBAAB"); TOP = dict(N="ABACA", E="ABGDA", S="BAWAC", W="ACABA")
LN = dict(A="WallLow", B="WallLowB", D="WallLowDoor"); MN = dict(A="WallMidA", B="WallMidB", C="WallMidC", D="WallMidDoor", G="WallMidGlazing", W="WallMidWindow")
for side, yaw in (("N", 0), ("S", 180), ("W", 270), ("E", 90)):
    for i in range(5):
        x, y = (XS[i], 2.4 if side == "N" else 27.4) if side in "NS" else (HX if side == "W" else HX+25, YS[i])
        sm("Hall_"+LN[LOW[side][i]], x, y, FL, yaw, wet=.4); sm("Hall_"+MN[MID[side][i]], x, y, 0, yaw); sm("Hall_"+MN[TOP[side][i]], x, y, E2, yaw); sm("Hall_WallHigh", x, y, 9, yaw, grime=.2)
        if i < 4: bx, by = (x+2.5, y) if side in "NS" else (x, y+2.5); sm("Hall_Buttress", bx, by, FL, yaw)
        if side in "WE": sm("Hall_CraneRail", x+(.63 if side == "W" else -.63), y, 9.0, yaw)
for x, y, q in ((HX, 2.4, 0), (HX+25, 2.4, 90), (HX+25, 27.4, 180), (HX, 27.4, 270)): sm("Hall_Corner", x, y, FL, q)
for i, x in enumerate(XS):
    for j, y in enumerate(YS):
        if abs(i-2) > 1 or abs(j-2) > 1: sm("Hall_FloorGrate" if j == 0 or i == 4 else "Hall_Floor", x, y, FL, 90 if i == 4 and 0 < j < 4 else 0, wet=.29, mats=WETHALL)
sm("Hall_FloorSump", CX, CY, FL, wet=.29, mats=WETHALL)
sm("Hall_SumpRim", CX, CY, FL, 180, wet=.5); sm("Shell_Water", CX, CY, FL-.42, col=False, mats=dict(Epoxy="Brine")); sm("Hall_Roof", CX, CY, 14, grime=.1); sm("Hall_Shaft", CX, CY, 15.6, dim=0); sm("Hall_FanHousing", CX, CY, 14.75); sm("Hall_Gantry", CX, CY+8.2, 9.47); sm("Hall_CableLoop", CX, 2.9, 8); sm("Hall_CableLoop", XS[1], 26.95, 8, 180); sm("Hall_CableLoop", XS[3], 2.9, 7.6)
fan = spawn(unreal.BWSpinner, CX, CY, 14.75, label="Fan"); fan.mesh.set_static_mesh(mesh("Hall_FanBlades")); [fan.set_editor_property(k, v) for k, v in dict(idle_rate=9.0, full_rate=44.0, spin_up_seconds=14.0, on_event="MainPower").items()]
# C-01
for n in ("Sep_Base", "Sep_Drum", "Sep_Head", "Sep_Drive", "Sep_Ring"): sm(n, CX, CY, FL, wet=.55 if n == "Sep_Base" else .2, grime=.45 if n == "Sep_Base" else .25, mats=dict(FloorRubber="FloorRubberWorn") if n == "Sep_Ring" else None)
sm("Sep_DrumGlass", CX, CY, FL, col=False, shadow=False)
for k in range(4): sm("Sep_ArcPipe" if k else "Sep_ArcPipeUp", CX, CY, FL, 90*k)                 # the east line is a vent riser: a wall line would cross the stair
ro = spawn(unreal.BWSpinner, CX, CY, FL, label="Rotor"); ro.mesh.set_static_mesh(mesh("Sep_Rotor")); [ro.set_editor_property(k, v) for k, v in dict(idle_rate=0.0, full_rate=150.0, spin_up_seconds=18.0, on_event="MainPower").items()]
# walkways: level 0 from the west stair round the ring to the east stair, then level +4.5
sm("Stair_400", 7.75, 16.5, FL, 90); sm("Cat_Landing", 7.75, 15.25, 0); [sm("Cat_Deck250", 9.0+2.625*(k+.5), CY, 0, scale=(1.05, 1, 1)) for k in range(2)]
sm("Cat_Deck250", 24.375, CY, 0, scale=(.9, 1, 1)); sm("Cat_Landing", 26.75, 14.55, 0); sm("Cat_Landing", 26.75, 12.05, 0, 90); sm("Cat_Landing", 29.25, 11.31, 0); sm("Stair_450", 29.75, 18.65, 0, 270); sm("Cat_Landing", 30.0, 19.9, E2); sm("Cat_Deck250Solid", 27.5, 19.9, E2)
rails([(6.5, 14.0, 9.0, 16.5, 0), (9.0, 14.0, 14.25, 15.8, 1)], [(7.16, 16.4, 8.34, 16.6), (14.2, 14, 14.3, 15.8)])
rails([(23.25, 14.0, 25.5, 15.8, 1), (25.5, 13.3, 28.0, 15.8, 0), (25.5, 10.8, 28.0, 13.3, 0), (28.0, 10.06, 30.5, 12.56, 0)], [(23.2, 14, 23.3, 15.8), (29.05, 12.5, 30.45, 12.6)])
rails([(28.75, 18.65, 31.25, 21.15, 0), (26.25, 19.0, 28.75, 20.8, 1)], [(29.16, 18.6, 30.34, 18.7), (31.2, 18.6, 31.3, 21.2)], z=E2)
for x, y in ((6.55, 14.05), (6.55, 16.45), (7.157, 16.45), (8.343, 16.45), (8.95, 16.45), (8.95, 15.75), (27.95, 15.75), (25.55, 14.05), (25.55, 10.85), (28.05, 10.85), (28.05, 10.11), (30.45, 10.11), (30.45, 12.47), (29.03, 12.51), (27.95, 12.51)): sm("Rail_Post", x, y, 0)
for x, y in ((26.30, 19.05), (26.30, 20.75), (28.80, 19.05), (28.80, 20.75), (28.80, 18.70), (28.80, 21.10), (29.157, 18.70), (30.343, 18.70)): sm("Rail_Post", x, y, E2)
sm("Hall_DuctRiser", 6.25, 21.2, FL, 270)
sm("Hall_BigNumber", 23.75, 2.4, 1.78, 0)
sm("Hall_CableTray15", 18.75, 2.4, 4.32, 0)
sm("Hall_SignPressure", 17.55, 2.4, 1.72, 0); sm("Hall_SignPressure", 6.25, 15.9, 1.72, 270); sm("Hall_SignClear", 24.2, 27.4, 1.75, 180); sm("Hall_SignCorrosive", 6.25, 25.3, -2.7, 270)
for x, y in ((9.3, 14.2), (9.3, 15.6), (11.7, 14.2), (11.7, 15.6), (6.75, 14.25), (6.75, 16.2), (25.7, 13.5), (25.7, 15.6), (27.8, 15.6), (27.8, 13.3), (25.7, 11.0), (27.8, 11.0), (30.2, 10.3), (30.2, 12.2)): sm("Shell_Post382", x, y, FL)
for x, y in ((26.45, 19.15), (26.45, 20.65)): sm("Shell_Post382", x, y, FL, scale=(1, 1, 8.32/3.82))
for y in (18.95, 20.85): sm("Cat_Bracket", 31.25, y, E2, 90)
sm("Ladder_400", 21.6, 27.3, FL, 180); sm("Cat_Platform", 24.2, 26.35, FL, 180); sm("Flood_Mast", 9.2, 7.4, FL, 300, dim=.3); sm("Flood_Mast", 26.6, 22.6, FL, 330, dim=0)
# floor dressing: descaling station, cargo, lost work
for n, x, y, q in (("Prop_Drum", 14.6, 3.6, 10), ("Prop_Drum", 15.25, 3.45, 90), ("Prop_Drum", 14.95, 4.1, 200), ("Prop_DrumTipped", 13.2, 5.0, 120), ("Prop_HoseRun", 16.2, 6.6, 70), ("Prop_HoseCoil", 15.9, 4.4, 0), ("Prop_PalletJack", 23.6, 4.2, 150), ("Prop_Crate", 24.9, 3.5, 3), ("Prop_Crate", 26.05, 3.45, -6), ("Prop_CrateSmall", 25.6, 4.4, 40), ("Prop_Barrier", 21.4, 7.3, 24), ("Prop_Barrier", 13.9, 21.2, -40), ("Prop_ToolCart", 9.4, 10.6, 60), ("Prop_Workbench", 9.0, 3.05, 0), ("Prop_Shelf", 11.0, 26.9, 180), ("Prop_Shelf", 12.4, 26.9, 180), ("Prop_GasBottle", 10.0, 26.95, 0), ("Prop_CableReel", 10.3, 22.4, 30), ("Prop_Ladder", 26.9, 26.95, 180), ("Debris_Chunks", 22.6, 21.6, 0), ("Debris_Plates", 20.2, 22.4, 60), ("Debris_Insulation", 11.8, 12.2, 10), ("Cable_Floor", 13.0, 8.4, 60), ("Prop_Toolbox", 18.2, 21.0, 20), ("Prop_Wrench", 17.9, 21.6, 80)):
    o_ = sm(n, x, y, FL, q)
    if n == "Debris_Chunks": o_.static_mesh_component.set_editor_property("receives_decals", False)      # floor stains would paint the lumps in the colour of the floor
sm("Prop_Crate", 25.4, 3.5, FL+.51, 8)
lamp(None, CX, CY, 20.0, kind="SPOT", cd=52000, color=(.78, .90, 1), rng=30, offs=(0, 0, 0), cone=(22, 40), src=60, scatter=.32, off="MainPower"); lamp(None, CX, CY, 20.0, kind="SPOT", cd=95000, color=(.80, .92, 1), rng=30, offs=(0, 0, 0), cone=(22, 40), src=60, scatter=.24, on="MainPower", delay=1.2)
lamp(None, 26.6, 22.6, FL, 330, "SPOT", 8000, K(4100), 24, offs=(-.05, .35, 3.0), aim=(-14, 90), cone=(18, 46), scatter=.6); lamp(None, 9.2, 7.4, FL, 300, "SPOT", 4200, K(4100), 18, offs=(.1, .35, 3.0), aim=(-12, 90), cone=(16, 44), scatter=.8, mode="FLICKER")
for i, (x, y) in enumerate(((11.25, 9.9), (26.25, 9.9), (11.25, 19.9), (26.25, 17.4))): lamp("Light_Pendant", x, y, 11.6, kind="SPOT", cd=7500, color=K(4300), rng=22, offs=(0, 0, -1.22), cone=(24, 55), on="MainPower", delay=.6+i*.7, scatter=.35, standby=.62 if i in (1, 2) else 0)      # 1 and 2 hang on the battery circuit
for x, y, z, q, c in ((16.0, 2.55, FL+2.7, 0, SODIUM), (21.5, 2.55, FL+2.7, 0, SODIUM), (6.4, 19.0, FL+2.4, 270, SODIUM), (31.1, 8.6, FL+2.6, 90, SODIUM), (20.3, 27.25, FL+2.6, 180, SODIUM), (6.4, 9.9, 2.2, 270, RED), (31.1, 21.6, E2+2.5, 90, COOL), (31.1, 10.4, 2.3, 90, SODIUM), (11.5, 27.25, 2.4, 180, RED)): lamp("Light_Caged", x, y, z, q, "POINT", 105 if c is not RED else 40, c, 10)
for k in range(4):                                                             # daylight that passes the fan annulus beside the drive
    a_ = math.radians(45+90*k); lamp(None, CX+2.9*math.cos(a_), CY+2.9*math.sin(a_), 14.0, 45+90*k, "SPOT", 17000, (.74, .88, 1), 26, offs=(0, 0, 0), aim=(-74, 0), cone=(14, 36), src=40, scatter=.40)
lamp(None, CX, CY, FL+8.35, kind="POINT", cd=110, color=(1, .72, .40), rng=6, offs=(0, 0, 0), src=20); lamp(None, CX, CY, FL+5.0, kind="POINT", cd=130, color=TEAL, rng=6, offs=(0, 0, 0), on="MainPower", src=20); lamp(None, CX, CY-3.6, FL+.2, kind="POINT", cd=30, color=(.62, .95, .84), rng=7, offs=(0, 0, 0), scatter=.5)
decal("ZoneD", 18.75, 5.0, FL, 2.2, 2.2, yaw=180); decal("Hazard", 18.75, 2.95, FL, 1.7, .22); decal("KeepClear", 23.2, 6.0, FL, 1.5, 1.5, yaw=180); decal("C01", 18.75, 8.15, FL, 2.6, 2.6, yaw=180); decal("L1", 9.6, 21.9, FL, 1.2, 1.2, yaw=90); decal("L2", 28.2, 11.4, .01, .9, .9, yaw=90); decal("Line", 13.0, 6.6, FL, 5.0, 5.0, yaw=0); decal("Line", 23.5, 6.6, FL, 5.0, 5.0)
for n, x, y, w, h, q in (("PuddleB", 17.2, 5.8, 3.2, 2.6, 20), ("PuddleA", 20.9, 6.4, 3.0, 2.4, 100), ("PuddleA", 12.6, 12.6, 3.0, 2.6, 0), ("PuddleB", 10.3, 17.6, 2.8, 2.6, 60), ("Salt", 18.4, 8.6, 4.0, 3.0, 0), ("Tide", 18.6, 6.2, 5.2, 4.2, 0), ("Salt", 14.0, 11.6, 3.5, 3.2, 70), ("Oil", 23.8, 5.2, 2.0, 1.6, 0), ("Oil", 12.4, 23.2, 2.4, 2.0, 40), ("Spill", 13.8, 4.6, 2.2, 2.0, 0), ("DragDark", 17.6, 4.4, 1.6, 3.4, 200), ("Gouge", 22.8, 22.3, 2.4, 2.0, 20), ("Prints", 16.6, 4.6, 2.3, 2.3, 200), ("Tide", 24.0, 20.0, 4.4, 4.0, 30)): decal(n, x, y, FL, w, h, yaw=q)
for n, x, y, z, w, h, f in (("LeakB", 9.3, 2.42, -1.4, 3.4, 3.6, "N"), ("LeakSalt", 13.2, 2.42, -1.2, 3.8, 3.4, "N"), ("LeakWide", 23.9, 2.42, -1.2, 4.0, 3.4, "N"), ("LeakSalt", 6.27, 9.6, 2.6, 4.2, 4.0, "W"), ("LeakB", 6.27, 24.6, 2.2, 4.0, 4.2, "W"), ("LeakWide", 31.23, 6.0, 1.4, 4.0, 4.4, "E"), ("LeakB", 14.0, 27.38, 1.8, 4.0, 4.4, "S"), ("LeakSalt", 24.6, 27.38, 2.6, 4.2, 4.4, "S"), ("LeakWide", 28.9, 2.42, 8.0, 4.4, 4.4, "N")): decal(n, x, y, z, w, h, f, depth=.9)
fx("Dust", CX, CY, 4, count=220, extent=(700, 700, 800), speed=12, life=16, size_start=.8, size_end=2.6, opacity=.6); fx("Steam", CX-1.5, CY-3.8, FL-.1, pitch=85, count=26, speed=30, spread=35, life=6, size_start=40, size_end=230, opacity=.13, rise=10, extent=(150, 60, 5)); fx("Steam", CX+2.6, CY+3.2, FL-.1, pitch=85, count=22, speed=30, spread=35, life=6, size_start=40, size_end=230, opacity=.13, rise=10, extent=(120, 80, 5)); fx("Steam", CX+.20, CY+2.70, FL+11.32, pitch=-28, yaw=62, count=48, speed=260, spread=9, life=2.6, size_start=6, size_end=170, opacity=.13, rise=55); fx("Drip", 17.2, 5.8, 13.6, pitch=-90, count=3, speed=1, spread=1, life=1.9, size_start=1.0, opacity=.8, burst_every=1.7, extent=(60, 60, 0))
sound("S_Amb_Hall", CX, CY, 2, 1.0, "Att_Large"); sound("S_Fan", CX, CY, 13, .6, "Att_Large"); sound("S_Water", CX, CY-4, FL, .6); sound("S_Machine", CX, CY, 8, 1.0, "Att_Large", on="MainPower", fade=9); sound("S_Groan", CX, CY, -3, .9, "Att_Large", every=(28, 70)); sound("S_Drip", 17.2, 5.8, FL, .7, every=(1.4, 3.8)); sound("S_Clank", 26, 24, 9, .6, "Att_Large", every=(35, 95)); sound("S_Creak", 9, 24, 9, .5, "Att_Large", every=(30, 80))
door(32.03, 19.9, E2, 90, "DoorE", prompt="제어실 문 열기")

# =============================================================== E  control room  x 32.25..39.75, y 12.4..22.4, z 4.5..8
FOLDER[0] = "E_Control"; ZONE = dict(grime=0, wear=.05); EX = [33.5, 36.0, 38.5]; EY = [13.65, 16.15, 18.65, 21.15]; CEIL = {}
for i, x in enumerate(EX):
    for j, y in enumerate(EY): op = (i, j) == (2, 0); sm("Ctrl_Floor" if (i, j) != (1, 3) else "Ctrl_FloorOpen", x, y, E2); lit = (i, j) in ((0, 1), (2, 2)); CEIL[i, j] = sm("Ctrl_CeilOpen" if op else "Ctrl_Ceil", x, y, E2+3.5, dim=1)
for y in EY[:2]: sm("Ctrl_Glazing", 32.25, y, E2, 270); sm("Ctrl_GlazingGlass", 32.25, y, E2, 270, col=False, shadow=False, mats=dict(Glass="GlassLab"))
sm("Ctrl_GlazingCheek", 32.25, 12.40, E2, 270); sm("Ctrl_GlazingCheek", 32.25, 17.46, E2, 270)
sm("Shell_Wall500x350Door", 32.29, 19.9, E2, 270); sm("Ctrl_WallA", EX[0], 12.4, E2, 0); sm("Shell_Wall250x350Door", EX[1], 12.4, E2, 0); sm("Ctrl_WallB", EX[2], 12.4, E2, 0)
for i, x in enumerate(EX): sm("Ctrl_WallA" if i < 2 else "Ctrl_WallB", x, 22.4, E2, 180)
for y in EY: sm("Ctrl_WallA", 39.75, y, E2, 90)
sm("Ctrl_Console", 33.42, 13.72, E2, 270, dim=0); sm("Ctrl_Console", 33.42, 16.14, E2, 270, dim=0); sm("Ctrl_ConsoleEnd", 33.42, 17.96, E2, 270); sm("Ctrl_Chair", 34.45, 13.9, E2, 60); sm("Ctrl_Chair", 34.9, 16.6, E2, 215); swap("Ctrl_Mimic", "Ctrl_MimicOn", 36.0, 22.34, E2+1.65, 180, "MainPower", 1.6)
for x, y, n in ((39.35, 13.0, "Ctrl_Rack"), (39.35, 13.84, "Ctrl_RackOpen"), (39.35, 14.68, "Ctrl_Rack")): sm(n, x, y, E2, 90)
bx_, by_ = 39.35, 17.6; sm("Ctrl_Breaker", bx_, by_, E2, 90); b = interact(unreal.BWLever, bx_-.375, by_, E2+1.16, 90, "MB1", prompt=T("주 모선 MB-1 투입"), event="MainPower", turn=Ro(0, 0, 148), seconds=1.5, done_text=T("모선 투입. 분리 홀에 전원이 들어온다"), use_sound=snd("S_Lever")); b.get_editor_property("handle_").set_static_mesh(mesh("Ctrl_BreakerLever")); b.get_editor_property("handle_").set_relative_rotation(Ro(0, 0, -160), False, False)
for n, x, y, z, q in (("Prop_Mug", 33.85, 14.55, .75, 40), ("Prop_Binders", 33.55, 21.9, 0, 180), ("Prop_Clipboard", 33.72, 15.66, .752, 275), ("Prop_Papers", 35.6, 15.4, .003, 30), ("Prop_PapersC", 34.45, 19.05, .003, 200), ("Prop_Handset", 33.8, 17.0, .752, 265), ("Prop_DeskLamp", 33.70, 15.12, .752, 195), ("Prop_Headset", 33.85, 13.15, .752, 20), ("Prop_Keyboard", 33.85, 16.4, .752, 270), ("Prop_Thermos", 33.75, 12.75, .752, 0), ("Prop_Extinguisher", 34.55, 12.55, 1.2, 0), ("Prop_CrateSmall", 38.9, 21.7, 0, 100), ("Prop_ToolCart", 38.4, 14.9, 0, 200)): sm(n, x, y, E2+z, q)
for i, j in ((0, 1), (2, 2)): lamp(None, EX[i], EY[j], E2+3.42, kind="RECT", cd=55 if i == 0 else 40, color=K(4600), rng=8, rect=(1.6, 1.2), offs=(0, 0, 0), mode="STEADY" if i else "FLICKER", glow=[CEIL[i, j]])
for i, j, c_, md in ((0, 0, 60, "STEADY"), (0, 2, 60, "STEADY"), (1, 1, 26, "STEADY"), (2, 0, 34, "FAULTY")): lamp(None, EX[i], EY[j], E2+3.42, kind="RECT", cd=c_, color=K(4600), rng=7, rect=(1.6, 1.2), offs=(0, 0, 0), on="MainPower", mode=md, delay=.8+.5*i+.3*j, glow=[CEIL[i, j]])
lamp(None, 33.73, 15.01, E2+1.12, kind="SPOT", cd=26, color=K(2900), rng=2.5, offs=(0, 0, 0), cone=(35, 65), src=3)
for y in (13.6, 16.0): lamp(None, 33.75, y, E2+1.15, 270, "RECT", 6, TEAL, 2.0, offs=(0, 0, 0), aim=(0, 90), rect=(.6, .3))
lamp(None, 36.0, 21.9, E2+1.65, 180, "RECT", 10, (.75, .95, .85), 3.4, offs=(0, 0, 0), aim=(0, 90), rect=(2.2, 1.2))
decal("ZoneE", 33.6, 19.9, E2, 1.2, 1.2, yaw=-90); decal("Prints", 34.6, 20.0, E2, 2.0, 2.0, yaw=90); decal("Edge", 35.5, 22.3, E2, 5, .5, yaw=0)
sound("S_Hum_Elec", 39.3, 14, E2+1, .4, "Att_Small"); sound("S_Fan", 36, 17, E2+3.3, .25, "Att_Small"); sound("S_UI", 33.5, 15, E2+1, .35, "Att_Small", every=(4, 11)); fx("Dust", 36, 17.4, E2+1.7, count=60, extent=(330, 450, 150), speed=5, life=14, size_start=.4, size_end=1.0, opacity=.4)
terminal(33.75, 16.0, E2+1.05, "LogControl", "제어실 운전 기록  3.23", "02:10  C-01 차압 상승. 산세척 지시.\n03:40  세척수가 돌아오지 않음. 배관 안쪽이 막힌 것이 아니라 안쪽에서 두꺼워지고 있다.\n04:31  주 모선 차단. 모든 펌프 정지.\n04:40  펌프가 멈췄는데 유량이 있다.\n04:52  바닥 진동의 주기가 사람 호흡과 같다. 전원을 다시 넣지 말 것.\n\n아래에 다른 글씨: 전원이 없으면 로크가 열리지 않는다.", "운전 기록 읽기")
door(36.0, 12.14, E2, 0, "DoorE2", requires=["MainPower"], locked="문 구동부에 전원이 없다. 주 모선을 먼저 투입해야 한다", prompt="연결 통로 문 열기")

# =============================================================== corridor E-F  axis x 36, y 6.88..11.88
FOLDER[0] = "EF_Link"; ZONE = dict(grime=.05, wear=.1); LK = Frame(36.0, 0, E2, 90)
for i, v0 in enumerate((8.13, 10.63)): spine_bay(LK, v0, "B" if i else "A", "A", "A", "A", dim=0 if i else 1, wet=.1)
for v0 in (6.98, 9.38, 11.78): LK("Spine_Frame", v0, scale=(.75 if v0 != 9.38 else 1, 1, 1))
tube(LK, 9.38, cd=70, mode="FLICKER"); foot(LK, 10.63, -1); foot(LK, 10.63, 1); decal("Drag", 36.1, 8.6, E2, 1.3, 3.2, yaw=0); decal("Salt", 36, 7.4, E2, 2.0, 1.6)

# =============================================================== F  assay lab  x 32.25..44.75, y -3.64..6.36, z 4.5..8.2
FOLDER[0] = "F_Lab"; ZONE = dict(grime=0, wear=0); FX_ = [33.5+2.5*i for i in range(5)]; FY = [5.11-2.5*i for i in range(4)]
DARK = {(3, 1), (4, 1), (4, 0), (0, 3), (1, 0), (2, 0)}
for i, x in enumerate(FX_):
    for j, y in enumerate(FY): dk = (i, j) in DARK; CEIL["L", i, j] = sm("Lab_CeilDark" if (i, j) in ((3, 1), (0, 3)) else "Lab_Ceil", x, y, E2+3.7, 0 if (i+j) % 2 else 180, dim=.99 if dk else .55); sm("Lab_FloorDrain" if (i, j) in ((3, 1), (1, 2)) else "Lab_Floor", x, y, E2, wet=.05)
for i, x in enumerate(FX_): sm("Shell_Wall250x370Door" if i == 1 else "Lab_WallB" if i in (0, 3) else "Lab_WallA", x, 6.36, E2, 180); sm("Shell_Wall250x370Door" if i == 4 else "Lab_WallB" if i == 1 else "Lab_WallA", x, -3.64, E2, 0)
for j, y in enumerate(FY): sm("Lab_WallA" if j != 2 else "Lab_WallB", 32.25, y, E2, 270); sm("Lab_WallA" if j != 1 else "Lab_WallB", 44.75, y, E2, 90)
sm("Lock_WallLockerGlass", -4.37, -3, 0, 0, col=False, shadow=False); sm("Lock_WallLockerGlass", -1.87, 3, 0, 180, col=False, shadow=False)
for y in FY[:3]: sm("Lab_WallGlass", 39.75, y, E2, 270); sm("Lab_PartitionGlass", 39.75, y, E2, 270, col=False, shadow=False, mats=dict(Glass="GlassLab"))
sm("Lab_Column", 39.7, -1.55, E2, 0); door(36.0, 6.62, E2, 0, "DoorF", prompt="분석실 문 열기")
lamp(None, 33.34, 2.6, E2+1.50, 270, "RECT", 16, COOL, 1.6, offs=(0, 0, 0), aim=(-90, 0), rect=(.9, .1), scatter=0); sm("Lab_Isolator", 33.15, 2.5, E2, 270); sm("Lab_IsolatorGlass", 33.15, 2.5, E2, 270, col=False, shadow=False, mats=dict(Glass="GlassLab")); sm("Lab_Bench", 36.8, -3.1, E2, 0); sm("Lab_Bench", 33.0, -.9, E2, 270); sm("Lab_Spectrometer", 36.9, .12, E2+.90, 180)
sm("Lab_Bench", 36.9, .2, E2, 180, scale=(.8, 1, 1)); sm("Lab_Bench", 36.9, .98, E2, 0, scale=(.8, 1, 1)); sm("Lab_Centrifuge", 36.3, 1.1, E2+.90, 0); sm("Lab_Stool", 36.2, 2.05, E2, 30); sm("Lab_Stool", 37.75, -.85, E2, 200); sm("Lab_Cart", 38.7, 4.5, E2, 70); sm("Lab_GasRack", 34.9, -3.3, E2, 0); sm("Lab_CoreRack", 38.95, 2.4, E2, 90); sm("Lab_Shower", 32.55, 5.2, E2, 270); sm("Lab_Glassware", 33.0, -1.2, E2+.90, 270); sm("Lab_LampArm", 37.65, .05, E2+3.7, 180); lamp(None, 37.53, .07, E2+2.22, kind="SPOT", cd=70, color=K(4300), rng=4, offs=(0, 0, 0), cone=(25, 55), src=4)
sm("Lab_TankBroken", 42.2, 2.7, E2, 200, wet=.4); sm("Lab_TankT05", 43.6, 5.2, E2, 215); sm("Lab_TankGlass", 43.6, 5.2, E2, 215, col=False, shadow=False); sm("Lab_TankT06", 41.1, 5.35, E2, 170); sm("Lab_TankGlass", 41.1, 5.35, E2, 170, col=False, shadow=False); sm("Lab_Cart", 43.9, -.6, E2, 20); sm("Debris_Glass", 41.7, 1.4, E2+.004, 0); sm("Prop_PapersB", 37.8, 3.6, E2+.003, 80); sm("Prop_Crate", 44.2, -1.9, E2, 92)
for i, x in enumerate(FX_):
    for j, y in enumerate(FY):
        if (i, j) not in DARK and (i, j) != (3, 0): lamp(None, x+(-.625 if (i+j) % 2 else .625), y, E2+3.62, kind="RECT", cd=105 if i < 3 else 60, color=K(5600), rng=7.5, rect=(1.1, .55), offs=(0, 0, 0), mode="FAULTY" if (i, j) == (3, 2) else "FLICKER" if (i, j) == (2, 2) else "STEADY", scatter=.6, glow=[CEIL["L", i, j]], glow_level=.45 if i < 3 else .8)
lamp(None, 43.6, 5.2, E2+2.0, kind="POINT", cd=16, color=(.55, 1, .82), rng=4.5, offs=(0, 0, 0), scatter=1.5); lamp(None, 41.1, 5.35, E2+2.0, kind="POINT", cd=14, color=(.55, 1, .82), rng=4.5, offs=(0, 0, 0), mode="FLICKER"); lamp(None, 42.2, 2.7, E2+2.35, kind="SPOT", cd=60, color=(.6, 1, .85), rng=4, offs=(0, 0, 0), cone=(20, 45), mode="FAULTY")
decal("ZoneF", 36, 5.2, E2, 1.4, 1.4, yaw=180); decal("PuddleB", 41.8, 1.5, E2, 3.0, 2.6, yaw=25); decal("PuddleA", 40.9, -.2, E2, 2.6, 2.9, yaw=140); decal("PuddleA", 43.2, 1.2, E2, 2.4, 2.8, yaw=60); decal("Tide", 41.8, 1.4, E2, 3.8, 3.4); decal("Salt", 42.0, 2.0, E2, 3.0, 2.8); decal("Drag", 41.4, -1.0, E2, 1.4, 3.2, yaw=200); decal("Prints", 38.4, -2.0, E2, 2.4, 2.4, yaw=95); decal("Prints", 36.1, 3.7, E2, 2.3, 2.3, yaw=0); decal("Hand", 39.68, .7, E2+1.5, .55, .7, "E", depth=.2); decal("LeakSalt", 42.9, 6.36, E2+1.6, 2.2, 2.6, "S")
terminal(36.9, -.1, E2+1.3, "LogLab", "분석 S-0419  배이나", "C-01 내부 침전물. 무기물이다. 세포도 단백질도 없다.\n그런데 절단면이 열두 시간 만에 메워진다. 열과 누수가 있는 쪽으로만 자란다.\n\nT-07 수조에 조각을 넣었다. 다음 날 수조보다 컸다.\n\n이것은 살아 있지 않다. 다만 우리가 전원을 넣을 때마다 어디로 자라야 하는지 알게 된다.", "분석 결과 읽기")
sound("S_Hum_Elec", 36, 1, E2+3.4, .25, "Att_Small"); sound("S_Water", 42.2, 2.7, E2+.5, .5, "Att_Small"); sound("S_Drip", 42.2, 1.9, E2, .5, "Att_Small", every=(1, 3)); fx("Dust", 38, 1.4, E2+1.8, count=70, extent=(600, 450, 150), speed=4, life=14, size_start=.35, size_end=.8, opacity=.3); fx("Drip", 42.0, 2.1, E2+1.1, pitch=-90, count=2, speed=1, spread=1, life=.44, size_start=.6, opacity=.8, burst_every=.9, extent=(8, 8, 0))
door(43.5, -3.90, E2, 0, "DoorF2", prompt="비상 계단 문 열기")
FOLDER[0] = "Door_Signs"; ZONE = dict(grime=.1, wear=.1)                      # room name plates on the blank header plates; each names the room behind the door
for k, x, y, z, q in (("B", -.36, 0, 0, 90), ("A", -.36, 0, 0, 270), ("D", 18.75, 1.60, FL, 180), ("C", 18.75, 1.60, FL, 0), ("E", 32.03, 19.9, E2, 90), ("D", 32.03, 19.9, E2, 270), ("F", 36.0, 12.14, E2, 0), ("E", 36.0, 12.14, E2, 180), ("F", 36.0, 6.62, E2, 0), ("E", 36.0, 6.62, E2, 180), ("B", 43.5, -3.90, E2, 0), ("F", 43.5, -3.90, E2, 180), ("B", 32.84, 0, 0, 270), ("F", 32.84, 0, 0, 90)): sm("Sign_Door_"+k, x, y, z, q, col=False)

# =============================================================== stair F -> B2 and its lobby
FOLDER[0] = "F_StairDown"; ZONE = dict(grime=.2, wear=.2, wet=.1)
sm("Shell_LabStairN", 38.925, -5.96, 0, 0); sm("Shell_LabStairS", 38.925, -4.16, 0, 180); sm("Shell_Wall180x750", 44.75, -5.06, 0, 90); sm("Shell_Wall180x435", 33.1, -5.06, 3.15, 270); sm("Shell_Wall756x315Door", 33.1, -2.18, 0, 270); sm("Shell_Wall310x315", 34.65, 1.6, 0, 180); sm("Shell_Wall576x315", 36.2, -1.28, 0, 90)
sm("Shell_Floor310x756", 34.65, -2.18, 0); sm("Shell_Floor855x180", 40.475, -5.06, 0); sm("Shell_Ceil310x756", 34.65, -.38, 3.15, scale=(1, 3.96/7.56*1.0, 1)); sm("Shell_Ceil1165x180", 38.925, -5.06, 7.5); sm("Cat_Deck250Solid", 43.5, -5.06, E2); sm("Stair_450", 42.25, -5.06, 0, 180)
rails([(42.25, -5.96, 44.75, -4.16, 1)], [(42.2, -5.75, 42.3, -4.4), (42.2, -4.2, 44.8, -4.1), (42.2, -6.0, 44.8, -5.9), (44.7, -6, 44.8, -4.1)], z=E2)
for x in (42.45, 44.5): sm("Cat_Bracket", x, -5.96, E2, 0)
lamp("Light_Caged", 44.63, -5.3, E2+2.2, 90, "POINT", 26, COOL, 7); lamp("Light_Caged", 38.5, -5.84, 2.6, 0, "POINT", 24, (1, .74, .42), 7); lamp("Light_Caged", 33.25, -5.06, 5.7, 270, "POINT", 22, (1, .80, .54), 6.5); lamp("Light_Caged", 36.08, -1.4, 2.35, 90, "POINT", 16, RED, 7)
sm("Prop_Shelf", 35.7, .6, 0, 90); sm("Prop_Crate", 34.0, 1.15, 0, 3); sm("Prop_GasBottle", 35.0, 1.4, 0); sm("Prop_CableReel", 40.5, -5.0, 0, 70); decal("LeakB", 40.5, -5.96, 4.2, 3.0, 4.4, "N"); decal("LeakSalt", 37.5, -5.96, 3.4, 2.4, 4.6, "N"); decal("PuddleA", 35.0, -3.6, 0, 2.2, 1.8); decal("LeakWide", 36.2, -2.4, 1.7, 3, 2.4, "E")
sound("S_Creak", 40, -5, 4, .5, every=(25, 60)); sound("S_Drip", 35, -3.6, 0, .5, every=(1.5, 4))
wire_door("DoorB2", 32.84, 0, 0, 270, infill=-1, prompt="스파인 동단 문 열기")

# =============================================================== B2  spine east end
FOLDER[0] = "B2_SpineEast"; ZONE = dict(grime=.25, wear=.3, wet=.2)
for i, (n, s, f, c) in enumerate((("H", "A", "A", "B"), ("A", "W", "A", "A"), ("A", "B", "B", "A"))): spine_bay(S, 26.25+2.5*i, n, s, f, c, dim=1, wet=.35)
for x in (25.0, 27.5, 30.0, 32.5): S("Spine_Frame", x)
lamp("Light_Beacon", 29.9, -1.15, 2.72, roll=180, kind="SPOT", cd=160, color=RED, rng=9, offs=(0, 0, .12), aim=(-6, 0), cone=(16, 42), spin=190, scatter=3); lamp("Light_Caged", 26.25, -1.24, 2.35, 0, "POINT", 13, RED, 6); S("Light_TubeBroken", 28.75, 0, 2.75); tube(S, 31.25, cd=60, on="MainPower", mode="FAULTY")
lamp(None, 24.3, .35, 1.75, 0, "SPOT", 520, K(4800), 12, offs=(0, 0, 0), aim=(-4, -3), cone=(20, 48), scatter=1.6)      # a work light left burning behind the collapse: shines through its gaps
lamp(None, 28.75, 0, 2.62, 0, "POINT", 5, COOL, 5, offs=(0, 0, 0), mode="FAULTY", scatter=.6); foot(S, 27.6, -1, cd=6); foot(S, 31.3, 1, cd=6)
S("Debris_Plates", 25.6, .3, .002, 210); S("Debris_Insulation", 26.0, -.4, .002, 0); S("Cable_Torn", 25.4, .3, 2.75, 60); S("Prop_Drum", 31.9, .95, 0, 0); decal("Drag", 29.2, .1, 0, 1.2, 3.4, yaw=90); decal("HandDark", 27.0, -1.36, 1.3, .5, .65, "N"); decal("LeakWide", 31.2, -1.33, 1.5, 1.9, 1.5, "N"); decal("PuddleB", 28.6, .2, 0, 2.0, 1.7)
fx("Dust", 28, 0, 1.6, count=60, extent=(330, 120, 120), speed=7, life=12, size_start=.5, size_end=1.5, opacity=.6); sound("S_Spark", 25.3, .3, 2.5, .6, every=(3, 11))
trigger(29.5, 0, 1.2, 1.2, 2.6, 2.4, None, "붕괴부 반대편이다. 북쪽 해치 너머에 우회 통로가 있다")

# =============================================================== mineral growth: only where heat, leaks and power meet. Faint west, dense at C-01 and T-07
FOLDER[0] = "Growth"; ZONE = dict(wet=.2)
def grow(n, x, y, z, yaw=0, s=1, dark=False, **k):
    a = sm("Growth_"+n, x, y, z, yaw, scale=s if hasattr(s, "__len__") else (s, s, s), col=False, mats=dict(Growth="GrowthDark") if dark else None, **k)
    if a: a.static_mesh_component.set_editor_property("receives_decals", False)
    return a
grow("FloorB", 12.55, .78, -.02, 40, (.55, .5, .5)); grow("StalB", 12.3, .32, 2.93, 0, (.7, .7, .6)); grow("Needles", 14.9, -1.02, 0, 0, .8); grow("WallB", 19.6, -1.46, 1.5, 0, (.8, .8, .8)); grow("FloorB", 19.7, -.5, -.02, 10, .8)
grow("WallB", 14.5, -4.235, -.9, 0, (1.2, 1, 1.15)); grow("StalA", 12.4, -3.4, 3.09, 90, (.8, .9, .8)); grow("FloorB", 11.0, -3.85, FL-.02, 0, .7)
grow("Pipe", 15.75, PY+.31, FL+HZ, 0); grow("PipeShort", 12.1, PY-.31, FL+HZ, 0); grow("Pipe", 19.0, PY-.31, FL+HZ, 0, (.8, 1, 1)); grow("StalB", 16.2, .35, FL+3.39, 20, .9); grow("Corner", 15.6, 1.29, FL, 180, (1, .55, .75)); grow("Needles", 14.75, -.1, FL, 0, 1.1); grow("FloorB", 17.35, .85, FL-.02, 70, .6)
grow("Column", CX, CY, FL, 180, 1); grow("Column", CX, CY, FL, 55, 1, dark=True)
for a, d, n, sc_ in ((262, 6.3, "FloorA", 1), (292, 6.6, "FloorB", 1.2), (238, 6.8, "FloorB", .9), (205, 6.4, "FloorA", .8), (70, 6.5, "FloorB", 1)): grow(n, CX+d*math.cos(math.radians(a)), CY+d*math.sin(math.radians(a)), FL-.02, a, sc_)
grow("Corner", 24.6, 2.41, FL, 0, (1.4, 1.1, 1.5)); grow("WallA", 12.9, 2.42, -1.7, 0, 1.25); grow("Corner", 6.27, 9.4, FL, 270, (1.2, .9, 1.2)); grow("Needles", 16.4, 7.4, FL, 0, 1.6); grow("Needles", 21.0, 7.9, FL, 90, 1.3)
grow("FloorA", 42.15, 2.2, E2-.02, 30, (.85, .85, .8)); grow("StalA", 42.3, 2.9, E2+3.69, 0, 1); grow("WallA", 44.74, 2.0, E2+1.12, 90, (1.0, 1, 1.0)); grow("Corner", 44.73, 1.9, E2, 90, (.85, .7, .8)); grow("WallB", 44.74, .35, E2+1.45, 90, (.75, .8, .95)); grow("Corner", 42.35, 6.34, E2, 180, (.8, .8, .9)); grow("Needles", 41.0, .9, E2, 0, 1.3); grow("Needles", 43.1, .5, E2, 0, 1); grow("FloorB", 43.6, 3.6, E2-.02, 100, .8); grow("Needles", 38.95, 2.0, E2+.0, 0, .7)
grow("WallB", 40.4, -5.95, 3.6, 0, (1.3, 1, 1.3)); grow("StalB", 35.0, -3.6, 3.13, 0, 1)

# =============================================================== world
FOLDER[0] = "World"
ps = spawn(unreal.PlayerStart, -6.6, .2, .95, Ro(0, 0))
fog = spawn(unreal.ExponentialHeightFog, 0, 0, FL); fc = fog.component
for k, v_ in dict(fog_density=.05, fog_height_falloff=.02, fog_max_opacity=.01, start_distance=0.0, enable_volumetric_fog=True, volumetric_fog_scattering_distribution=.35, volumetric_fog_albedo=unreal.Color(r=205, g=214, b=218, a=255), volumetric_fog_extinction_scale=1.0, volumetric_fog_distance=4200.0, fog_inscattering_luminance=LC(0, 0, 0, 1)).items():
    try: fc.set_editor_property(k, v_)
    except Exception as ex: log("fog property", k, ex)
pp = spawn(unreal.PostProcessVolume, 0, 0, 0); pp.set_editor_property("unbound", True); st = pp.get_editor_property("settings")
PP = dict(auto_exposure_method=unreal.AutoExposureMethod.AEM_MANUAL, auto_exposure_bias=-2.4, auto_exposure_apply_physical_camera_exposure=False, bloom_intensity=.38, bloom_threshold=-1.0, vignette_intensity=.28, film_grain_intensity=.10, lens_flare_intensity=0.0, motion_blur_amount=0.0, ambient_occlusion_intensity=.4, ambient_occlusion_radius=60.0, scene_fringe_intensity=0.0,
    lumen_scene_lighting_quality=1.0, lumen_scene_detail=1.5, lumen_final_gather_quality=1.5, lumen_reflection_quality=1.25, lumen_max_reflection_bounces=2, lumen_max_roughness_to_trace_reflections=.45, white_temp=5750.0, film_toe=.52, film_slope=.86, film_shoulder=.26, color_saturation=unreal.Vector4(.96, .96, .96, 1), color_contrast=unreal.Vector4(1.03, 1.03, 1.03, 1))
for k, v_ in PP.items():
    try: st.set_editor_property("override_"+k, True); st.set_editor_property(k, v_)
    except Exception as ex: log("post property", k, str(ex)[:120])
pp.set_editor_property("settings", st)
ws = W.get_world_settings() if W else None
if ws: ws.set_editor_property("force_no_precomputed_lighting", True)
