# Kit specification — NB-7 BRINEWORKS

Read `Docs/DESIGN.md` (facility logic), `Art/lib/hs.py` (toolkit), `Art/kits/spine.py` (exemplar of code style and quality).

## Pipeline
- One file per kit: `Art/kits/<kit>.py`. Run with `python Tools/bl.py Art/kits/<kit>.py [asset names]`. Never start blender.exe directly: the launcher limits parallel Blender processes and checks free RAM. Never touch the user's open Blender window or the Blender MCP tools.
- `export("SM_X", parts, col=[...])` writes `Art/out/SM_X.fbx` + `.json`. `shot(...)` writes `Art/preview/*.png`. Name previews `<kit>_*.png`. Support building only the assets named in `sys.argv` after `--` so iterations stay under ~30 s.
- Do not edit `hs.py`, `signs.json` or another kit's files. If a helper is missing, write it inside your kit file.
- No downloads, no uploads, no external assets.

## Axes, units, origins
- Metres, Z up. **Front faces Blender −Y.** (UE mirrors Y on import; ignore it.)
- *Spine modules*: origin on the corridor axis at bay centre, floor z = 0 (see exemplar).
- *Wall modules elsewhere*: origin at bottom centre of the front reference plane y = 0. Structure goes back to y = +0.5 at most; features may protrude to y = −0.35 at most (−0.15 below z = 2.0 unless stated).
- *Floor modules*: origin at centre, walking surface z = 0, structure below. *Ceiling modules*: origin at centre, z = 0 is the lowest nominal ceiling plane, structure goes up; hanging items may drop as stated.
- *Free-standing props and machines*: origin at floor centre, front faces −Y. *Wall-mounted props*: back at y = 0, origin at the centre of the back. *Hanging lights*: origin at the mounting point, body goes down.
- Neighbouring modules must tile exactly on their stated width with no gap and no z-fighting (coplanar overlapping faces). Skins behind modules may overlap by up to 5 cm as long as they are not coplanar with visible faces.

## Quality bar
Target: environment art of a 2023 AAA sci-fi horror game seen in first person from 0.5 m to 15 m. Reference photos are in `references/`; extract principles, never copy a recognisable design.

1. **Structure first.** Every object must answer: what carries the load, how is it bolted down, where do pipe/cable/air come from and go to, how is it opened for service.
2. **Three scales.** Strong silhouette; medium forms (casings, ribs, flanges, hinges, hatches); small details (bolts, latches, labels, weld beads, cable glands). Leave calm surfaces: dense detail on 25–35 % of the area, grouped by function.
3. **Real depth.** Panels stand off a dark carcass with shadow gaps; recesses 3–15 cm; no detail that is only a line on a flat face. No bare boxes: every plain box needs a chamfered outline, a lip, or a purpose.
4. **Real bevels.** Sheet metal 1.5–4 mm, fabricated steel 4–10 mm, castings 10–25 mm with 3 segments. Nothing razor sharp, nothing pillowy.
5. **Shape language.** 45°/30° chamfers, trapezoid frames, pressed swages, ochre structural braces, thick bolted knuckles. Industrial and heavy, 1980s offshore/nuclear plant meets pressure hull. Avoid sci-fi greeble noise, glowing trim lines and random boxes.
6. **Correct contact.** No floating parts, no part that ends in mid-air, no visible interpenetration that a fabricator could not build. Pipes end in a flange, a wall sleeve, a machine or a cap.
7. **Asymmetry with reason.** One side has the gauge, the drip stain, the replaced panel. Variants must differ in function, not just mirrored.
8. **Budget.** 5k–60k triangles per module or prop, up to 400k for the separator column. Bolts are cheap. `grating()` is heavy: prefer pitch 0.034 only where a player stands close.
9. **Collision.** Simple boxes only. Walkable surfaces must be flat and exact; keep walk widths from the spec free of collision. Small clutter: `col=None`.

Material slots: use only keys of `hs.MATS`. Paint = PaintGrey (primary hull panels), PaintDark (structure), PaintAccent (ochre braces, handrails, guards), PaintGreen (machines, electrical cabinets), PaintWhite (lab), PaintRed (fire/steam only), PaintBlue (coolant, motors). Metals = SteelRaw (machined), SteelGalv (ducts, gratings, conduit), SteelDark (fasteners, cast iron), Stainless (lab, process vessels), Brass/Copper (fittings). Foil = quilted insulation jackets. Emis* only for real lamps and indicator lenses. Screens: `screen(w, h, at, ui)`. Printed signs: `sign(id, w, at)`; ids in `signs.json`.

## Working method for each kit
1. View the listed reference images (Read tool) at full size; note proportions and layering.
2. Build the first version of all assets, look at every preview image, list concrete faults (floating, flat, boxy, wrong scale, unreadable function), fix them. Do at least three look-and-fix rounds per hero asset, two per other asset.
3. Preview with a 1.75 m scale figure (simple capsule, preview only) at least once per asset, and once with neighbouring modules tiled together.
4. Delete scratch previews; keep one good preview per asset, plus one assembled view.

## Kits

### spine (corridor, half-width 1.6, height 3.1, bay 2.5; walls between frames are 2.5 − 0.34 wide)
Exists: SM_Spine_Frame, SM_Spine_WallA. Improve them if you see faults, keep their dimensions. To build in `Art/kits/spine.py`:
- SM_Spine_WallB: service panel removed; open cavity shows pipes with elbows, valve, wire looms, junction box with hanging leads; removed panel leans against the plinth.
- SM_Spine_WallWindow: deep embrasure with 1.50 × 0.85 m glass centred at z = 1.55 (separate asset SM_Spine_WindowGlass, slot Glass), opening goes through to y = +2.45; heavy bolted frame, sill, wiper-blown condensation tray.
- SM_Spine_WallHatch: bay with a clear opening 1.10 wide × 2.05 high at floor level, opening goes through to y = +2.45, trimmed jambs, threshold.
- SM_Spine_FloorA: 2.5 × 3.2 floor: central removable plates (FloorPlate), side gutters with small gratings, longitudinal cable covers, countersunk bolts, lifting eyes. SM_Spine_FloorB: worn variant, one plate lifted and shifted showing cables below. SM_Spine_FloorGrate: centre 1.5 × 2.2 open grating (see-through to below), beams under it, no closed underside.
- SM_Spine_CeilA: at z = 2.75–3.1 (origin at floor like walls): rectangular duct, two cable trays with real cables, conduit, sprinkler pipe, light bracket at centre. SM_Spine_CeilB: same services, one panel hanging on its hinge, cables drooping to z = 2.15 at most on the +Y side.
- SM_Spine_Collapse (hero, 4.5 m long, fills the whole section): fallen duct section crushed diagonally, bent ceiling frame, sheared panels, torn cable bundles, insulation, debris pile. Must read as blocked, with gaps to see light through. Collision: closed wall.
- SM_Spine_GateFrame + SM_Spine_GateLeaf: security gate across the corridor; leaf slides sideways (+Y) 1.5 m; vertical bars in a heavy frame, lock box with status lens. Clear opening 1.4 × 2.2.
- SM_Spine_EndWall: closes the corridor section; bulkhead with frame number.
References: dead_space/006, 008, 009; callisto/044.

### doorlock (doors and crew lock)
- SM_Door_Frame (outer 2.4 w × 2.75 h × 0.5 deep, clear opening 1.40 × 2.20, centred on y = 0, both sides finished) + SM_Door_LeafL + SM_Door_LeafR (split leaves meeting in an interlocking stepped seam, 0.12 thick, each slides 0.72 outward into the frame; origin at floor, centre of opening; recessed panels, locking lug, rubber seals, window slit 0.10 × 0.45 in one leaf) + SM_Door_Status (light bar 0.5 × 0.05, slot EmisWhite, separate mesh above opening).
- SM_Hatch_Frame + SM_Hatch_Leaf: small manual hatch, clear opening 1.00 × 1.95, swing leaf hinged at x = −0.5 (leaf origin on hinge axis at floor), dogs and central handwheel.
- SM_Lock_OuterHatch (hero, end wall 6.0 w × 3.2 h): thick pressure door 1.9 × 2.3 with rounded corners, radial locking bolts, hydraulic arms, frosted porthole, gauge cluster, warning lamps; closed. Collision: closed wall.
- SM_Lock_WallA (2.5 w × 3.2 h), SM_Lock_WallLocker (2.5 w: three open suit bays with rails, hooks, charging umbilicals, one empty; hanging EVA hardsuit torso with helmet in one bay, second bay's suit half pulled out), SM_Lock_Ceil (2.5 × 3.0 with spray nozzles and recessed light housing), SM_Lock_Floor (2.5 × 3.0, drain grating channel in the middle), SM_Lock_Bench (1.8 m), SM_Lock_DeconArch (spray ring gantry, clear opening 1.5 × 2.2), SM_Lock_Panel (wall control panel 0.45 × 0.6 with lever/buttons, screen ui=doors), SM_Prop_Helmet, SM_Prop_Boots, SM_Prop_Umbilical (coiled).
References: callisto/022, dead_space/009, dead_space/029.

### pump (pump gallery: clear width 1.3–2.5 m, floor to ceiling 3.4 m, bay 2.5 m)
- SM_Pump_Unit (hero, 2.4 L × 1.0 W × 1.5 H along X): horizontal split-case pump, coupling guard, finned electric motor with terminal box, fabricated baseplate on a grouted plinth, suction and discharge flanges DN200 facing up at z = 1.45, drain lines, pressure gauges, seal-flush tubing. SM_Pump_UnitBurst: same unit with the discharge flange torn open, bolts sheared, plate peeled outward (−Y).
- Pipe kit DN200 (r = 0.11, slot SteelGalv with a painted band), all flanged, origin at one end, run along +X: SM_Pipe200_100, _250 (lengths 1.0, 2.5 m), SM_Pipe200_Elbow (90°, from +X to +Z, centre-line radius 0.30), SM_Pipe200_Tee, SM_Pipe200_Valve (gate valve 0.6 m long without wheel), SM_Valve_Wheel (wheel only, spin axis = −Y, origin at hub), SM_Pipe200_Foil250 (insulated with quilted Foil jackets, straps, seams), SM_Pipe200_Hanger (ceiling hanger, origin at pipe axis, rod 0.9 m up), SM_Pipe200_Stand (floor support, origin at pipe axis, height 0.8 down). DN80 bundle: SM_Pipe80_Rack250 (five parallel lines with unistrut brackets, wall-mounted).
- SM_PG_Manifold (2.5 m wall-mounted header with six valves, gauges, drain funnels, drip tray).
- SM_PG_Exchanger (E-201: horizontal shell-and-tube, 3.0 m long, 0.8 m diameter on saddles, bolted channel heads, partly stripped insulation).
- SM_PG_WallA (2.5 × 3.4: concrete with steel formwork ribs, embedded plates, cast-in conduit), SM_PG_WallB (steel bulkhead with stiffeners and a fuse cabinet), SM_PG_Ceil (2.5 × 2.6 I-beams, corrugated deck, conduit; clear height 3.4, beams drop 0.25), SM_PG_CeilOpen (2.5 × 3.2, same beams but the centre 1.5 × 2.2 is open for the spine grating above), SM_PG_Floor (2.5 × 2.6 concrete with a 0.4 wide trench covered by grating along X on the −Y side, kerbs).
- SM_PG_Stair (rise 4.0 m, 1.1 m clear width, run along +X going down from z = 4.0 at x = 0 to z = 0, riser 0.20, tread 0.27, steel stringers, chequer treads, handrails both sides). Collision: a smooth ramp plus rails.
References: real_industrial/048 (primary), 050; dead_space/008.

### hall (separation hall shell: 25 × 25 m, bays 5.0 m, floor −4, levels 0, +4.5, +9, roof +14)
- SM_Hall_WallLow (5.0 × 4.0): heavy concrete/steel retaining wall with pipe penetrations and embedded rails. SM_Hall_WallLowDoor: same with opening 1.4 × 2.2 centred at floor level.
- SM_Hall_WallMidA, _B, _C (5.0 × 4.5): A large pressed hull panels with an off-centre service riser; B big ventilation louvre bank with actuator; C electrical switch wall with cabinets and tray. SM_Hall_WallMidDoor (opening 1.4 × 2.2 centred, threshold at z = 0), SM_Hall_WallMidWindow (opening 1.7 × 1.05 centred at z = 1.55), SM_Hall_WallMidGlazing (opening 4.4 × 2.6 from z = 0.55 for the control-room glass).
- SM_Hall_WallHigh (5.0 × 5.0): calm, large ribs, few details.
- SM_Hall_Buttress (full height, z 0 to 18.0, 0.9 wide × 0.75 deep, tapered fabricated box column with bolted splice plates, haunches at 4.0, 8.5 and 13.0, cable riser on one side). Sits on bay lines in front of the wall plane.
- SM_Hall_Roof (one piece 25 × 25, origin centre at z = 0 underside of trusses, 1.6 deep): four main trusses each way, deck plates above, square central opening 8.4 × 8.4 with a kerb ring. SM_Hall_Shaft: vent/light shaft above it (8.4 square, 5 m tall, ribbed lining, ring of eight floodlight housings at the top with EmisWhite lenses). SM_Hall_FanHousing (ring and struts, fits the opening) + SM_Hall_FanBlades (six broad blades, radius 3.7, spin axis Z, origin at hub).
- SM_Hall_Floor (5 × 5, concrete slab with a cable trench, steel edge angles, drain) and SM_Hall_FloorGrate (5 × 5 with a 1.2 m grated channel), SM_Hall_SumpRim (circular pool kerb, inner radius 4.6, outer 5.4, 0.45 high, with a gap and three steps at −Y, overflow slots; pool bottom at z = −1.0).
- SM_Hall_Gantry (overhead crane: 24 m twin box girder along X, end trucks, trolley, hook block hanging 5 m, festoon cable). SM_Hall_CableLoop (heavy cable bundle draped 5 m between two brackets, sag 1.2).
References: dead_space/002, 019, 023; callisto/021, 043.

### catwalk (industrial walkways and stairs)
- SM_Cat_Deck250 (2.5 along X × 1.8 along Y, grating surface z = 0, edge channels 0.18 deep, cross beams, kick plates), SM_Cat_Deck250Solid (chequer plate variant with wear), SM_Cat_Corner (1.8 × 1.8), SM_Cat_Landing (2.5 × 2.5).
- SM_Rail_250, SM_Rail_180, SM_Rail_125 (height 1.10, runs along X, origin at base centre; round top rail PaintAccent with couplings, mid rail, cast stanchions, one variant SM_Rail_250Bent torn outward), SM_Rail_Post, SM_Rail_Gate.
- SM_Cat_Bracket (knee brace from wall, supports 1.8 m deck; wall plane y = 0, deck extends to −Y, top at z = −0.18), SM_Cat_Hanger (rod hanger 4.5 m).
- SM_Stair_400 and SM_Stair_450 (rise 4.0 / 4.5, 1.1 clear width, descend along +X from the top at x = 0, risers ≤ 0.20, tread 0.27; stringers, open grating treads with nosing, rails; include a top connection plate). Collision: smooth ramp + side rails.
- SM_Ladder_400 (caged vertical ladder), SM_Cat_Platform (2.5 × 1.8 service platform on four legs, 4.0 high).
- SM_Flood_Head (heavy floodlight on yoke with fins and lens), SM_Flood_Mast (floor mast with two heads).
References: callisto/021, 043; dead_space/002; real_industrial/049.

### separator (landmark C-01)
Axis at origin, z = 0 is the hall floor (level −4), total height 17.5 m, main body radius 2.1–2.6 m. Must read from 25 m by silhouette and reward a look from 1 m.
- SM_Sep_Base (z 0–4.2): foundation ring with anchor bolts, conical skirt with ribs, four DN400 nozzles with isolation valves at 45°, manway hatch, drain header, instrument stands.
- SM_Sep_Drum (static casing z 4.2–9.0 with a wide annular window 5.4–7.9 framed by eight heavy ochre columns) + SM_Sep_Rotor (rotating centrifuge stack visible inside, radius ≤ 1.55, z 4.6–8.8, vertical vanes and balance rings, spin axis Z, origin at column axis and z = 0).
- SM_Sep_Head (z 9.0–14.0): bearing housing, gear case, four large pipes that arc outward and down, lube-oil skid, lifting lugs, ring platform bracket stubs.
- SM_Sep_Drive (z 14.0–17.5): vertical motor, cooling jackets, cable crown.
- SM_Sep_ArcPipe (DN400: from the head nozzle at radius 2.4, z = 11.5, arcs out to radius 12.4 at z = 6.7, ends in a wall flange), SM_Sep_Ring (circular walkway z = 4.0, inner radius 2.9, outer 4.5, grated, supports down to the base, rails with two gaps 1.8 wide at ±X). SM_Sep_Ring collision: deck segments and rail boxes (16-gon).
References: dead_space/019, 023; callisto/021; real_industrial/050.

### control (control room 8.5 × 10 m, height 3.5)
- SM_Ctrl_Console (hero, 2.4 w × 1.0 d × 1.25 h): operator desk with sloped instrument panel, key switches, analog gauges, two monitors on arms, cable duct, kick plate. SM_Ctrl_ConsoleEnd (1.2 w variant with printer/plotter), SM_Ctrl_Chair (worn swivel chair), SM_Ctrl_Mimic (2.5 w × 1.6 h wall process board with pipe tracks, lamps, screen insets).
- SM_Ctrl_Breaker (hero, main bus MB-1, 1.6 w × 2.2 h × 0.6 d: heavy switchgear cabinet, bus-bar window, meters, interlock; separate SM_Ctrl_BreakerLever, origin at pivot, rotates about X, 0.55 long, hand grip PaintRed), SM_Ctrl_Rack (relay rack 0.8 × 2.1 × 0.6, open door variant SM_Ctrl_RackOpen with cards and looms).
- SM_Ctrl_Glazing (2.5 w × 3.5 h module, glass leaning outward at the top, heavy mullions, sill desk; glass separate SM_Ctrl_GlazingGlass), SM_Ctrl_WallA (2.5 × 3.5), SM_Ctrl_WallB (with shelving and binders), SM_Ctrl_Ceil (2.5 × 2.5 grid with diffusers, light trough and one missing tile variant SM_Ctrl_CeilOpen), SM_Ctrl_Floor (2.5 × 2.5 raised floor tiles 0.625, one lifted tile variant SM_Ctrl_FloorOpen with cables).
- Props: SM_Prop_Mug, SM_Prop_Binders, SM_Prop_Clipboard, SM_Prop_Papers (scattered sheets, slot Paper), SM_Prop_Handset (corded phone), SM_Prop_DeskLamp, SM_Prop_Headset, SM_Prop_Keyboard, SM_Prop_Thermos.
References: dead_space/004, 019 (raised console); callisto/022.

### lab (assay lab 12 × 11 m, height 3.7; clean contrast zone)
- SM_Lab_WallA (2.5 × 3.7 enamel panels with coved base, flush gasketed joints, return-air grille), SM_Lab_WallB (built-in cabinets and pass-through chamber), SM_Lab_WallGlass (2.5 w observation partition; glass separate SM_Lab_PartitionGlass), SM_Lab_Column, SM_Lab_Ceil (2.5 × 2.5: flush filter grilles, recessed light panel EmisWhite, sprinkler) and SM_Lab_CeilDark (lamp off, panel hanging), SM_Lab_Floor (2.5 × 2.5 epoxy with welded seams; variant SM_Lab_FloorDrain).
- SM_Lab_Isolator (hero, 2.2 w × 1.0 d × 2.1 h stainless glovebox isolator: glazed chamber with sleeve ports and gloves, transfer hatch, filters, gauges, control panel, service undercarriage on castors; glass separate SM_Lab_IsolatorGlass).
- SM_Lab_Tank (hero T-07: vertical specimen tank, 1.3 m diameter, 2.7 m high, stainless base with pumps and valves, top cap with manifold and lamp; glass cylinder separate SM_Lab_TankGlass) and SM_Lab_TankBroken (glass shards remaining in the lower ring; shard glass included as slot Glass).
- SM_Lab_Bench (2.4 w with sink and reagent shelf), SM_Lab_Spectrometer (bench-top instrument, screen ui=spectrum), SM_Lab_Centrifuge, SM_Lab_Cart, SM_Lab_GasRack (three cylinders with regulators and chain), SM_Lab_Stool, SM_Lab_CoreRack (rack of brine-ice core tubes), SM_Lab_Shower (emergency shower and eyewash), SM_Lab_LampArm, SM_Lab_Glassware (set).
References: real_industrial/049, 050; dead_space/004, 029.

### props (lights, tools, clutter)
- Lights: SM_Light_Caged (bulkhead lamp, wall-mounted), SM_Light_Tube (1.25 m twin-tube ceiling fixture with wire guard, lens slot EmisWhite) and SM_Light_TubeBroken (one end hanging, tubes dark, slot Lens), SM_Light_Work (tripod work lamp, 1.7 m, two heads, slot EmisWarm), SM_Light_Beacon (rotating beacon housing, lens EmisRed), SM_Light_Foot, SM_Light_Pendant (hall pendant high-bay).
- Tools and storage: SM_Prop_Drum (ribbed steel drum, descaling acid, sign CORROSIVE), SM_Prop_DrumTipped, SM_Prop_Crate (moulded equipment case, 1.0 × 0.6 × 0.5), SM_Prop_CrateSmall, SM_Prop_ToolCart (drawers, one open, tools on top), SM_Prop_Toolbox (open, with tools), SM_Prop_Wrench, SM_Prop_GrinderSet, SM_Prop_Workbench (2.0 m with vice, pegboard, drawers), SM_Prop_Shelf (1.2 × 2.0 loaded), SM_Prop_PalletJack, SM_Prop_HoseCoil, SM_Prop_HoseRun (4 m on the floor, S-curve), SM_Prop_CableReel, SM_Prop_Jerrycan, SM_Prop_Bucket, SM_Prop_Barrier (folding), SM_Prop_Ladder (leaning 2.6 m), SM_Prop_Extinguisher (with bracket), SM_Prop_FireCabinet, SM_Prop_FuseBox, SM_Prop_FuseBoxOpen, SM_Prop_Intercom, SM_Prop_Camera, SM_Prop_GasBottle.
- Debris: SM_Debris_Bolts, SM_Debris_Plates (bent panels), SM_Debris_Glass, SM_Debris_Insulation, SM_Debris_Conduit, SM_Debris_Chunks (concrete), each a 1.2–1.8 m scatter patch, flat on z = 0; SM_Debris_PanelLeaning, SM_Cable_Droop25 (2.5 m span bundle), SM_Cable_Floor (3 m run on the floor), SM_Cable_Torn (hanging 1.2 m, frayed).
References: callisto/035, 038, 044; dead_space/002, 008; real_industrial/048.
