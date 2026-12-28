"""Master materials and instances. usage: NB7_GPU=1 python Tools/ue.py materials.py [masters...] (none = all; masters: M_HS M_Suit M_Growth M_Emis M_Screen M_Sign M_Glass M_Dcl M_FX M_Brine; only these and their instances are rebuilt). Custom primitive data: 0 wet, 1 grime, 2 wear/rust, 3 tint, 4 dim (emissive level = 1-x), 5-7 status colour."""
import unreal
from nb7 import *
ME = unreal.MaterialEditingLibrary; T = unreal.MaterialSamplerType; P = unreal.MaterialProperty; O = unreal.CustomMaterialOutputType; U = unreal.MaterialUsage
E = lambda n: getattr(unreal, "MaterialExpression"+n)
tex = lambda n: unreal.load_asset("/Game/Tex/"+n)
class G:
    def __init__(s, name, usage=(), **props):
        s.m = make("/Game/Mat/"+name, unreal.Material, unreal.MaterialFactoryNew()); ME.get_statistics(s.m); ME.delete_all_material_expressions(s.m); s.y = 0; s.name = name  # statistics first: it waits for the running compile, whose locked nodes cannot be deleted
        for k, v in props.items(): s.m.set_editor_property(k, v)
        for u in usage: ME.set_base_material_usage(s.m, u, True)
    def n(s, cls, x=-900, **kw):
        e = ME.create_material_expression(s.m, E(cls), x, s.y); s.y += 90
        for k, v in kw.items(): e.set_editor_property(k, v)
        return e
    def sc(s, name, v, cpd=None): e = s.n("ScalarParameter", parameter_name=name, default_value=v); (e.set_editor_property("use_custom_primitive_data", True), e.set_editor_property("primitive_data_index", cpd)) if cpd is not None else None; return e
    def vec(s, name, c): return s.n("VectorParameter", parameter_name=name, default_value=unreal.LinearColor(*c))
    def rgba(s, e): a = s.n("AppendVector"); s.link(e, a, "A"); s.link((e, "A"), a, "B"); return a
    def link(s, a, b, pin): out, a = (a[1], a[0]) if isinstance(a, tuple) else ("", a); ME.connect_material_expressions(a, out, b, pin) or log("ERROR link", s.name, pin)
    def out(s, a, prop): out, a = (a[1], a[0]) if isinstance(a, tuple) else ("", a); ME.connect_material_property(a, out, prop) or log("ERROR out", s.name, prop)
    def tex(s, name, t, uv=None, kind=T.SAMPLERTYPE_MASKS): kind = T.SAMPLERTYPE_LINEAR_COLOR if t == "T_Grime" else kind; e = s.n("TextureSampleParameter2D", -1300, parameter_name=name, texture=tex(t), sampler_type=kind, sampler_source=unreal.SamplerSourceMode.SSM_WRAP_WORLD_GROUP_SETTINGS); s.link(uv, e, "UVs") if uv else None; return e
    def code(s, src, inputs, outs, ret=O.CMOT_FLOAT3, x=-400):
        e = s.n("Custom", x, code=src, output_type=ret); ins = []
        for k in inputs: c = unreal.CustomInput(); c.set_editor_property("input_name", k); ins.append(c)
        e.set_editor_property("inputs", ins); os_ = []
        for k, t in outs.items(): c = unreal.CustomOutput(); c.set_editor_property("output_name", k); c.set_editor_property("output_type", t); os_.append(c)
        e.set_editor_property("additional_outputs", os_)
        for k, v in inputs.items(): s.link(v, e, k)
        return e
    def done(s):
        er = ME.recompile_material(s.m); save(s.m); log("material", s.name, "errors" if er else "ok", *(er or []))
F1, F2, F3 = O.CMOT_FLOAT1, O.CMOT_FLOAT2, O.CMOT_FLOAT3; N_, C_, M_ = T.SAMPLERTYPE_NORMAL, T.SAMPLERTYPE_COLOR, T.SAMPLERTYPE_MASKS; MESH = (U.MATUSAGE_NANITE, U.MATUSAGE_STATIC_MESH, U.MATUSAGE_INSTANCED_STATIC_MESHES)
SK = (U.MATUSAGE_SKELETAL_MESH,)
# the same for the second strongest direction, and how much of it to mix in where both are nearly equal (no seam along round pipes)
WALLUV2 = "float3 a=abs(N); float lo=min(a.x,min(a.y,a.z)), hi=max(a.x,max(a.y,a.z)); bool z1=a.z>.72; float2 X=float2(P.y,-P.z), Y=float2(P.x,-P.z), Z=P.xy; float2 q=z1?(a.x>a.y?X:Y):(a.x>a.y?(a.y>a.z?Y:Z):(a.x>a.z?X:Z)); "
WALLMIX = "float3 a=abs(N); float h=max(a.x,a.y), l=min(a.x,a.y); float d=a.z>.72?(a.z-.72)+(.694-h):(l>a.z?h-l:min(.72-a.z,.4)+(h-.694)); return .5*saturate(1-max(d,0)/.16);"
WALLUV = "float3 a=abs(N); float2 q=a.z>.72?P.xy:(a.x>a.y?float2(P.y,-P.z):float2(P.x,-P.z)); "

def surface():
    g = G("M_HS", MESH+SK); uv = g.n("TextureCoordinate"); vc = g.n("VertexColor"); wp = g.n("WorldPosition"); vn = g.n("VertexNormalWS"); tile = g.sc("Tile", .7)
    uvT = g.code("return UV*Tile;", dict(UV=uv, Tile=tile), {}, F2, -1700); uvC = g.code("return UV*Tile*.83+.37*VC.b;", dict(UV=uv, Tile=tile, VC=vc), {}, F2, -1700); uvW = g.code(WALLUV+"return q*.0033;", dict(P=wp, N=vn), {}, F2, -1700); uvB = g.code(WALLUV+"return q*.00093+.31;", dict(P=wp, N=vn), {}, F2, -1700); uvW2 = g.code(WALLUV2+"return q*.0033;", dict(P=wp, N=vn), {}, F2, -1700); uvB2 = g.code(WALLUV2+"return q*.00093+.31;", dict(P=wp, N=vn), {}, F2, -1700); mix = g.code(WALLMIX, dict(N=vn), {}, F1, -1700)
    def moving(world, k, o):      # on a skeleton the grime has to follow the UVs, or it would swim over the cloth
        w = g.n("StaticSwitchParameter", parameter_name="GrimeOnUV", default_value=False); g.link(g.code(f"return UV*{k}+{o};", dict(UV=uv), {}, F2, -1700), w, "True"); g.link(world, w, "False"); return w
    uvW, uvB, uvW2, uvB2 = moving(uvW, .55, 0), moving(uvB, .21, .31), moving(uvW2, .55, 0), moving(uvB2, .21, .31)
    chips = g.tex("ChipsTex", "T_Chips", uvC, T.SAMPLERTYPE_LINEAR_COLOR); cn = g.tex("CoatN", "T_Paint_N", uvT, N_); cm = g.tex("CoatM", "T_Paint_M", uvT); sn = g.tex("SubN", "T_Metal_N", uvC, N_); rc = g.tex("RustC", "T_Rust_C", uvC, C_); rm = g.tex("RustM", "T_Rust_M", uvC); gr, gb = [g.code("return lerp(A, B, K);", dict(A=(g.tex("GrimeTex", "T_Grime", u), "RGBA"), B=(g.tex("GrimeTex", "T_Grime", v), "RGBA"), K=mix), {}, O.CMOT_FLOAT4, -1000) for u, v in ((uvW, uvW2), (uvB, uvB2))]
    ct = g.tex("ColorTex", "T_ConcA_C", uvT, C_); one = g.n("Constant3Vector", constant=unreal.LinearColor(1, 1, 1)); sw = g.n("StaticSwitchParameter", parameter_name="UseColorTex", default_value=False); g.link((ct, "RGB"), sw, "True"); g.link(one, sw, "False")
    def pick(name, default, a, b):      # static: the branch that is not used costs nothing
        w = g.n("StaticSwitchParameter", parameter_name=name, default_value=default); g.link(a, w, "True"); g.link(b, w, "False"); return w
    none = g.n("Constant4Vector", constant=unreal.LinearColor(0, .5, .5, .5)); chips = pick("Coated", True, (chips, "RGBA"), none); sn = pick("Coated", True, (sn, "RGB"), g.n("Constant3Vector", constant=unreal.LinearColor(0, 0, 1)))
    dry = g.n("Constant4Vector", constant=unreal.LinearColor(0, 0, 0, 1)); under = pick("SeesWater", False, g.n("DBufferTexture", d_buffer_texture_id=unreal.DBufferTextureId.DBT_C), dry)      # roughness, metallic, specular of the decals above this pixel, 1 - coverage
    I = dict(VC=g.rgba(vc), N=vn, Chips=chips, CN=(cn, "RGB"), CM=(cm, "RGBA"), SN=sn, RC=(rc, "RGB"), RM=(rm, "RGB"), GR=gr, GB=gb, CTex=sw, Dcl=under)
    for k, c in dict(Base=(.3, .3, .28, 1), GCol=(.6, .6, .58, 1), Sub=(.42, .41, .39, 1), Dirt=(.030, .024, .018, 1), DustC=(.24, .22, .19, 1)).items(): I[k] = g.vec(k, c)
    for k, v in dict(Metal=0, Rough=.5, RVar=.22, CVar=.10, GAmt=.25, GRough=.12, Bump=.6, Coat=1, SubRough=.38, Wear=.9, WearBase=0, WearPow=3.0, Rust=.35, Grime=.55, Drip=.35, Dust=.35, WetP=0, Puddle=0, Spec=.5, Macro=.22, ScrGate=1, Zinc=0, Film=1, Crease=1, Tread=0).items(): I[k] = g.sc(k, v)
    for k, i in dict(cWet=0, cGrime=1, cWear=2, cTint=3, cWetX=8, cWetY=9).items(): I[k] = g.sc(k, 0, i)      # 8, 9: change of the wetness per metre along X and Y, so neighbouring modules meet at the same value
    # flooded hall: water stands round the basin (centre x, y, radius, fade) and along the two drains (y, fade, x, fade), in centimetres; the amounts are 0 everywhere else
    I["PW"] = wp; I["Basin"] = g.rgba(g.vec("Basin", (0, 0, 0, 100))); I["Drain"] = g.rgba(g.vec("Drain", (0, 100, 0, 100))); I["BasinWet"] = g.sc("BasinWet", 0); I["DrainWet"] = g.sc("DrainWet", 0)
    I["PO"] = g.code("return P-O;", dict(P=wp, O=g.n("ObjectPositionWS")), {}, F3, -1700)
    e = g.code("""
float up = saturate(N.z), side = saturate(1-abs(N.z)*1.4);
float cloud = GR.r, big = GB.r;
// coat
float3 c = Base.rgb*CTex*lerp(.93, 1.07, VC.b)*(1+(CM.r-.5)*CVar*2)*(1+(big-.5)*Macro);
c *= lerp(float3(1,1,1), float3(1.12,.98,.84), saturate(cTint))*lerp(float3(1,1,1), float3(.86,.98,1.08), saturate(-cTint));
// handling marks only at convex edges and, in some areas, on open flat faces: never in recesses, on pipes (their wear mask is a constant .35) or undersides
float open_ = smoothstep(.72, .95, VC.g)*step(-.5, N.z), gate = saturate(smoothstep(.45, .85, VC.r)*.8+(1-smoothstep(.06, .22, VC.r))*smoothstep(.50, .66, (GB.b+GB.r)*.5))*open_;
float mark = CM.g*lerp(1, gate, ScrGate); mark = lerp(mark, saturate(mark*(.55+2.6*(1-VC.g))+.35*(1-VC.g)*GR.b), Zinc);     // Zinc: the channel is white rust, which starts from seams
c = lerp(c, GCol.rgb, saturate(mark*GAmt));
float r = Rough+(CM.r-.5)*RVar+mark*GRough+(CM.b-.5)*.12, m = Metal;
float3 n = float3(CN.xy*Bump, 1);
// chipped edges expose the substrate, rust bleeds from the rim
float w = saturate(pow(saturate(VC.r), WearPow)*(Wear+cWear*.6)+WearBase+cWear*.04+(Chips.a-.5)*.03*(WearBase+cWear));
float d = Chips.r-(1-w), chip = smoothstep(0, .045, d)*Coat, halo = smoothstep(-.16, 0, d)*(1-chip)*Coat*step(.004, w);
float rust = saturate((Rust+cWear*.45)*1.6*(.35+.9*RM.g)-.28+.35*(1-VC.g)*Rust);
float3 sub = lerp(Sub.rgb*(.82+.36*CM.b), RC, rust); float sr = lerp(SubRough+(SN.x)*.1, .82, rust), sm = 1-rust;
c = lerp(c, sub, chip); r = lerp(r, sr, chip); m = lerp(m, sm, chip); n.xy = lerp(n.xy, SN.xy*.7, chip);
n.xy -= (Chips.gb-.5)*3.2*chip*(1-smoothstep(.06, .14, d));
c = lerp(c, c*lerp(float3(1,1,1), RC*2.2+.12, .75), halo*saturate(Rust+cWear)*.8);
// bare metals rust from the creases
float bare = (1-Coat)*saturate((Rust+cWear*.5)*(1.25*(1-VC.g)+.65*RM.g*big*1.6)-.30)*1.6; bare = saturate(bare); c = lerp(c, RC, bare); r = lerp(r, .85, bare); m = lerp(m, 0, bare);
// gravity: streaks below edges, dirt held in creases, dust on ledges
float g_ = Grime*(1+cGrime*1.4)+cGrime*.18;
float crease = saturate((1-VC.g)*1.55*Crease+(cloud-.5)*.55-.10)*g_; float film = saturate(cloud*1.25-.52+big*.25)*g_*.55*Film;
float streak = GR.g*side*(Drip*(1+cGrime))*(.35+.9*big);
float dirt = saturate(crease+film); c = lerp(c, Dirt.rgb*(.7+.7*cloud), dirt*.86); r = lerp(r, .78, dirt*.75); m *= 1-dirt*.8;
c = lerp(c, lerp(Dirt.rgb*1.6, RC*.55, saturate(Rust+cWear)*.7), saturate(streak)*.72); r = lerp(r, .62, saturate(streak)*.6); m *= 1-saturate(streak)*.6;
float du = smoothstep(.62, .97, N.z)*saturate(Dust*(1+cGrime))*(.35+.75*GR.b); c = lerp(c, DustC.rgb, saturate(du)*.62); r = lerp(r, .92, saturate(du)); m *= 1-saturate(du)*.85;
// water
float qb = max(0, length(PW.xy-Basin.xy)-Basin.z)/Basin.w, qy = (PW.y-Drain.x)/Drain.y, qx = (PW.x-Drain.z)/Drain.w;
float wet = saturate(WetP+cWet+dot(PO.xy*.01, float2(cWetX, cWetY))+BasinWet*exp(-qb*qb)+DrainWet*max(exp(-qx*qx), exp(-qy*qy))); float level = saturate(wet*1.25-.18)*step(.9, N.z)*Puddle; float low = GB.a*.62+GR.a*.38; float pool = smoothstep(1-level-.05, 1-level+.045, low)*step(.01, level); float rim = smoothstep(1-level-.24, 1-level-.02, low)*step(.01, level);   // rim: soaked, drying margin
float damp = saturate(wet*(.55+.75*cloud)+rim*.55)*lerp(.75, 1, up)*(1-.35*VC.r); float porous = 1-m;
c *= lerp(1, .62, damp*porous*.8); r = lerp(r, max(.09, r*.42), damp*.85); c = lerp(c, c*.42+float3(.004,.005,.0045), pool); r = lerp(r, .025, pool); m *= 1-pool*.6; n.xy *= 1-pool*.97; n.xy *= 1-damp*.35;
// water decals: the decal buffer can only write gloss together with metal = 0, which would turn a steel floor into pale paint. So the floor darkens itself, lets the water lie flat between the treads and keeps their tips
float cov = 1-Dcl.a, fluid = saturate(cov*1.42)*(1-smoothstep(.26, .42, Dcl.r/max(cov, .01))); float bed = lerp(.10+.30*GR.b, saturate(CM.r*.95), Tread), lie = smoothstep(bed, bed+.26, fluid*1.12);
c *= lerp(1, lerp(.74, .30, m), max(lie, fluid*m)); c = lerp(c, c*float3(.82, .88, .86), lie); m *= 1-fluid; n.xy *= 1-lie*.95; r = lerp(r, .05, lie);
Normal = normalize(n); Metallic = saturate(m); Roughness = clamp(r, .02, 1); Occ = lerp(1, VC.g, .75); Specular = lerp(Spec, .35, dirt); return saturate(c);
""", I, dict(Normal=F3, Metallic=F1, Roughness=F1, Occ=F1, Specular=F1))
    g.out(e, P.MP_BASE_COLOR); [g.out((e, k), p) for k, p in (("Normal", P.MP_NORMAL), ("Metallic", P.MP_METALLIC), ("Roughness", P.MP_ROUGHNESS), ("Occ", P.MP_AMBIENT_OCCLUSION), ("Specular", P.MP_SPECULAR))]; g.done(); return g.m

def suit():
    """Cloth of the player's suit. Three texture samples; UV0 is in metres and every limb is a whole number of 0.6 m tiles round.
    Vertex colour: R worn fold crests, G occlusion, B which cloth (quarters: canvas, dark reinforcement, webbing, reflective tape; the rest is the shade), A 1 clean .. 0 dirty and salted. The cloth shading model gives the fibres their rim light."""
    g = G("M_Suit", SK, shading_model=unreal.MaterialShadingModel.MSM_CLOTH); uv = g.n("TextureCoordinate"); vc = g.n("VertexColor"); a, b = g.code("return UV/.3;", dict(UV=uv), {}, F2, -1700), g.code("return UV/.6;", dict(UV=uv), {}, F2, -1700)
    I = dict(VC=g.rgba(vc), W=(g.tex("WeaveN", "T_SuitWeave_N", a, N_), "RGB"), F=(g.tex("FoldN", "T_SuitFold_N", b, N_), "RGB"), M=(g.tex("ClothM", "T_SuitCloth_M", b), "RGBA"))
    for k, c in dict(Canvas=(.190, .160, .113, 1), Patch=(.066, .070, .069, 1), Webbing=(.112, .106, .082, 1), Tape=(.36, .365, .35, 1), DirtC=(.036, .029, .021, 1), SaltC=(.47, .44, .37, 1)).items(): I[k] = g.vec(k, c)
    for k, v in dict(WeaveAmt=.9, FoldAmt=.75, Worn=.8, Dirt=.75, Salt=.85, Fuzz=.55, FuzzLift=1.35).items(): I[k] = g.sc(k, v)
    e = g.code("""
float id = saturate(VC.b)*3.9999, k = floor(id); float3 c = k < .5 ? Canvas.rgb : k < 1.5 ? Patch.rgb : k < 2.5 ? Webbing.rgb : Tape.rgb; c *= lerp(.86, 1.14, id-k); float foil = step(2.5, k), soil = saturate(1-VC.a);
float crest = saturate(M.b*2-1), valley = saturate(1-M.b*2), worn = saturate(VC.r*(.55+M.a)+crest*.30+M.a*(.25+.45*soil))*Worn;
c = lerp(c, lerp(dot(c, .3333), c, .65)*1.45+.022, worn*(1-foil)*.75);      // the coating is rubbed off: paler and greyer
float dirt = saturate((1-VC.g)*1.05-.12+valley*(.18+.35*soil)+M.g*(.12+.75*soil)+soil*.16)*Dirt; c = lerp(c, DirtC.rgb*(.8+.5*M.b), dirt*.78);
float salt = saturate(M.r*(.10+1.35*soil)*Salt)*saturate(VC.g*1.4-.2); c = lerp(c, SaltC.rgb, salt*.72);
Normal = normalize(float3(W.xy*WeaveAmt*(1-foil*.6)*(1-salt*.5)+F.xy*FoldAmt*(1-foil*.35), 1));
Roughness = saturate(lerp(.86, .50, foil*(1-dirt))-worn*.05+salt*.10-M.g*soil*.14); Occ = lerp(1, VC.g, .7); Cloth = Fuzz*(1-foil)*(1-dirt*.45); FuzzC = saturate(c*FuzzLift+.012); return saturate(c);
""", I, dict(Normal=F3, Roughness=F1, Occ=F1, Cloth=F1, FuzzC=F3))
    sp = g.n("Constant", r=.42); g.out(sp, P.MP_SPECULAR)
    g.out(e, P.MP_BASE_COLOR); [g.out((e, k), p) for k, p in (("Normal", P.MP_NORMAL), ("Roughness", P.MP_ROUGHNESS), ("Occ", P.MP_AMBIENT_OCCLUSION), ("FuzzC", P.MP_SUBSURFACE_COLOR), ("Cloth", P.MP_CUSTOM_DATA0))]; g.done(); return g.m

def growth():
    """Mineral scale. World position with a soft three axis blend (no UVs), one main layer (Tile metres) and a close layer of crystal facets.
    Vertex colour: R convexity, G occlusion, B height above the host (0 at the rim), A 1 crust / 0 crystal. Output normal is in world space."""
    g = G("M_Growth", MESH+SK, two_sided=False, shading_model=unreal.MaterialShadingModel.MSM_SUBSURFACE, tangent_space_normal=False); vc = g.n("VertexColor"); vn = g.n("VertexNormalWS"); wp = g.n("WorldPosition"); pd = g.n("PixelDepth"); tile = g.sc("Tile", .52); fine = g.sc("FineTile", .115); I = dict(P=wp, N=vn, VC=g.rgba(vc), D=pd)
    for a, q, o in (("X", "P.yz", ".13,.71"), ("Y", "P.xz", ".47,.29"), ("Z", "P.xy", ".83,.05")):
        u = g.code(f"return {q}/(Tile*100)+float2({o});", dict(P=wp, Tile=tile), {}, F2, -1700); f = g.code(f"return {q}/(Tile*100)+float2({o});", dict(P=wp, Tile=fine), {}, F2, -1700)
        I["C"+a] = (g.tex("C", "T_Growth_C", u, C_), "RGB"); I["N"+a] = (g.tex("N", "T_Growth_N", u, N_), "RGB"); I["M"+a] = (g.tex("M", "T_Growth_M", u), "RGB"); I["F"+a] = (g.tex("FineN", "T_GrowthD_N", f, N_), "RGB")
    I["G1"] = (g.tex("GrimeTex", "T_Grime", g.code(WALLUV+"return q*.0061;", dict(P=wp, N=vn), {}, F2, -1700)), "RGBA"); I["G2"] = (g.tex("GrimeTex", "T_Grime", g.code("return float2(P.x+P.y, P.z*1.3)*.0013+.37;", dict(P=wp), {}, F2, -1700)), "RGBA")
    for k, c in dict(Tint=(1, 1, 1, 1), Ochre=(.98, .82, .60, 1), WetC=(.50, .505, .455, 1), RustC=(.200, .082, .030, 1)).items(): I[k] = g.vec(k, c)
    for k, v in dict(Wet=.5, Bump=1.0, FineBump=.55, Stain=.8, Dry=.80).items(): I[k] = g.sc(k, v)
    I["cWet"] = g.sc("cWet", 0, 0)
    e = g.code("""
float3 n0 = normalize(N), w = pow(abs(n0), 5); w /= dot(w, 1); w *= float3(MX.g, MY.g, MZ.g)+.35; w = pow(w, 1.6); w /= dot(w, 1);     // the higher bump wins, so no ghosting between two projections
float3 col = CX*w.x+CY*w.y+CZ*w.z, m = MX*w.x+MY*w.y+MZ*w.z; float near = saturate(1.25-D/450), xtal = 1-VC.a;
float3 g1 = w.x*float3(0, NX.xy)+w.y*float3(NY.x, 0, NY.y)+w.z*float3(NZ.xy, 0), g2 = w.x*float3(0, FX.xy)+w.y*float3(FY.x, 0, FY.y)+w.z*float3(FZ.xy, 0);
float ao = saturate(VC.g), tip = saturate(VC.r), up = n0.z, side = saturate(1-abs(up)*1.2);
// where the brine still runs: creases, undersides, damp fields
float wet = smoothstep(.40, .82, (1-ao)*.95+(G1.r-.5)*.55+(G2.r-.5)*.45+saturate(-up)*.30+(Wet+cWet*.6)*.55-tip*.35+(.5-m.b)*.22); wet *= 1-xtal;
float sugar = smoothstep(.50, .78, G1.b*.6+m.g*.4)*(1-wet);
float3 n = normalize(n0+g1*Bump*(1-.35*wet)*(1-xtal)+g2*FineBump*near*(.25+.75*sugar)*(1-.8*wet)*(1-.8*xtal));
// chalk, ochre growth bands on steep faces, green grey film in the wet grooves, rust only at the rim
float3 c = col*Tint.rgb; float band = sin(P.z*.62+(G2.r-.5)*11+(G1.r-.5)*3.5)*.5+.5; band = band*band*side*(.35+.65*G2.b);
c *= lerp(1, Ochre.rgb, saturate(band*.75+(1-m.b)*.35+saturate(G2.r*1.6-.85)*.6)); c *= lerp(.80, 1.10, saturate(tip*1.3+m.b*.25));
c = lerp(c, c*WetC.rgb*lerp(1.0, 1.35, m.b), wet*.92);
float edge = saturate(.90-VC.b*7+(m.g-.5)*.9+(G1.r-.5)*1.1)*Stain; edge *= VC.a; float run = saturate(G1.g*side*1.4-.25)*saturate(G2.r*2-.9)*Stain; float rust = saturate(max(edge, run*.8)); c = lerp(c, lerp(c*float3(.88, .57, .32), RustC.rgb*(.6+1.2*m.b), rust*rust*.6), saturate(rust*1.25)*.9);     // first a stain that lets the chalk show, solid rust only where it is thick
c = lerp(c, float3(.70, .73, .68)*Tint.rgb*(.80+.35*col.g), xtal); c *= lerp(.40, 1, ao*ao*(3-2*ao));
Roughness = lerp(Dry+(m.r-.55)*.45-tip*.06, .17+m.r*.14, wet); Roughness = lerp(Roughness, .30+m.r*.18, sugar*near*.55); Roughness = lerp(Roughness, .80, rust*.6*(1-wet)); Roughness = lerp(Roughness, .13+.12*m.r, xtal);
Normal = n; Occ = saturate(ao*1.15); Specular = lerp(.42, .55, max(wet, xtal)); SSS = saturate(c)*lerp(float3(.95, .72, .48), float3(.70, .85, .70), max(wet, xtal)*.8)*.75; Op = lerp(.96, .62, saturate(max(tip*.9, xtal)+wet*.25)); return saturate(c);
""", I, dict(Normal=F3, Roughness=F1, Occ=F1, Specular=F1, SSS=F3, Op=F1))
    g.out(e, P.MP_BASE_COLOR); [g.out((e, k), p) for k, p in (("Normal", P.MP_NORMAL), ("Roughness", P.MP_ROUGHNESS), ("Occ", P.MP_AMBIENT_OCCLUSION), ("Specular", P.MP_SPECULAR), ("SSS", P.MP_SUBSURFACE_COLOR), ("Op", P.MP_OPACITY))]; g.done(); return g.m

def emissive():
    g = G("M_Emis", MESH); uv = g.n("TextureCoordinate"); vn = g.n("PixelNormalWS"); cv = g.n("CameraVectorWS")
    e = g.code("""float3 s = float3(sR, sG, sB); float3 col = dot(s, 1) > .01 ? s : Color.rgb; float f = saturate(dot(N, V)); Emit = col*Nits*saturate(1-Dim)*lerp(.55, 1, f); return lerp(float3(.52,.52,.49), col, .35)*lerp(.26, .06, saturate((1-Dim)*3));""",      # the glass of a burning lamp is seen by its own light, not by the lamp in front of it
        dict(Color=g.vec("Color", (1, 1, 1, 1)), Nits=g.sc("Nits", 120), Dim=g.sc("cDim", 0, 4), sR=g.sc("cR", 0, 5), sG=g.sc("cG", 0, 6), sB=g.sc("cB", 0, 7), N=vn, V=cv), dict(Emit=F3)); r = g.n("Constant", r=.32)
    g.out(e, P.MP_BASE_COLOR); g.out((e, "Emit"), P.MP_EMISSIVE_COLOR); g.out(r, P.MP_ROUGHNESS); g.done(); return g.m

def screen():
    g = G("M_Screen", MESH); uv = g.n("TextureCoordinate"); t = g.tex("Atlas", "T_Screens_C", uv, C_); tm = g.n("Time"); gr = g.tex("GrimeTex", "T_Grime", g.code("return UV*3.1;", dict(UV=uv), {}, F2, -1700))
    e = g.code("""float2 c = frac(UV*4)-.5; float2 px = UV*4*float2(420, 270); float lod = saturate(1-max(length(ddx(px)), length(ddy(px)))*.7); float scan = lerp(1, .78+.22*sin(px.y*6.283), lod*.6);
float id = floor(UV.x*4)+floor(UV.y*4)*4; float roll = 1+.10*smoothstep(.985, 1, sin(T*.9+id*1.7-UV.y*18)); float fl = 1-.05*step(.93, frac(sin(floor(T*13)+id*7.1)*43758.5));
float vig = 1-dot(c, c)*.55; float smudge = saturate(GR.r*1.2-.35); Emit = A*Nits*scan*roll*fl*vig*(1-smudge*.25)*saturate(1-Dim); Rough = lerp(.10, .42, smudge); return float3(.012, .013, .014)+smudge*.02;""",
        dict(UV=uv, A=(t, "RGB"), T=tm, GR=(gr, "RGBA"), Nits=g.sc("Nits", 42), Dim=g.sc("cDim", 0, 4)), dict(Emit=F3, Rough=F1)); g.out(e, P.MP_BASE_COLOR); g.out((e, "Emit"), P.MP_EMISSIVE_COLOR); g.out((e, "Rough"), P.MP_ROUGHNESS); g.done(); return g.m

def sign():
    g = G("M_Sign", MESH+SK); uv = g.n("TextureCoordinate"); vc = g.n("VertexColor"); wp = g.n("WorldPosition"); vn = g.n("VertexNormalWS"); w1 = g.code(WALLUV+"return q*.011;", dict(P=wp, N=vn), {}, F2, -1700); w2 = g.code(WALLUV+"return q*.0052;", dict(P=wp, N=vn), {}, F2, -1700)
    t = g.tex("Atlas", "T_Signs_C", uv, C_); ch = g.tex("ChipsTex", "T_Chips", w1, T.SAMPLERTYPE_LINEAR_COLOR); gr = g.tex("GrimeTex", "T_Grime", w2); rc = g.tex("RustC", "T_Rust_C", w1, C_); pm = g.tex("PaintM", "T_Paint_M", w1)
    e = g.code("""float w = saturate(.035+pow(VC.r, 2)*.35+cWear*.12); float chip = smoothstep(0, .03, Ch.r-(1-w)); float3 c = A*A*0+A*(.86+.22*GR.r); float r = .42+.2*(PM.r-.5)+PM.g*.15;
c = lerp(c, lerp(float3(.4,.39,.37), RC, .7), chip); r = lerp(r, .7, chip); float d = saturate(GR.r*1.15-.62+GR.g*.45)*(.55+cGrime); c = lerp(c, float3(.035,.028,.02), d*.7); r = lerp(r, .75, d); Rough = r*lerp(1, .6, cWet); return c;""",
        dict(A=(t, "RGB"), VC=g.rgba(vc), Ch=(ch, "RGBA"), GR=(gr, "RGBA"), RC=(rc, "RGB"), PM=(pm, "RGBA"), cWet=g.sc("cWet", 0, 0), cGrime=g.sc("cGrime", 0, 1), cWear=g.sc("cWear", 0, 2)), dict(Rough=F1)); g.out(e, P.MP_BASE_COLOR); g.out((e, "Rough"), P.MP_ROUGHNESS); g.done(); return g.m

def glass():
    """Dirt is a soft film: it changes gloss and opacity a little and never cuts a reflection into pieces. Pane (observation windows): also wipe marks, salt that creeps in from the frame and a green tint. Two panes side by side in one mesh are mirrored about its middle."""
    g = G("M_Glass", (U.MATUSAGE_STATIC_MESH, U.MATUSAGE_INSTANCED_STATIC_MESHES), blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, translucency_lighting_mode=unreal.TranslucencyLightingMode.TLM_SURFACE_PER_PIXEL_LIGHTING, two_sided=False); wp = g.n("WorldPosition"); vn = g.n("VertexNormalWS"); cv = g.n("CameraVectorWS")
    def soft(uv, bias): e = g.tex("GrimeTex", "T_Grime", uv); e.set_editor_property("mip_value_mode", unreal.TextureMipValueMode.TMVM_MIP_BIAS); e.set_editor_property("const_mip_value", bias); return e
    gr = soft(g.code(WALLUV+"return q*.006;", dict(P=wp, N=vn), {}, F2, -1700), 3); lb = g.n("ObjectLocalBounds")
    fr = g.code("""float3 q = P-(Lo+Hi)*.5; float3 h = (Hi-Lo)*.5; float u = abs(q.x), in_ = h.x > 100 ? 5. : -1e3; Rim = max(min(min(h.x-u, u-in_), h.z-abs(q.z)), 0); Low = saturate(.5-q.z/(2*h.z));
float k = frac(sin(dot(floor(O3.xyz*.1)+sign(q.x), float3(12.99, 78.23, 37.7)))*43758.5); float2 a = float2(u-h.x*(.42+.25*k), q.z+h.z*(.55-.35*k)); float d = length(a), t = atan2(a.x, a.y); float band = smoothstep(12, 17, d)*(1-smoothstep(48+14*k, 56+14*k, d))*smoothstep(-1.15, -.95, t)*(1-smoothstep(.75, 1.0, t)); Wipe = band; End = band*(smoothstep(.45, .85, t)+smoothstep(-.9, -1.1, t)); return float2(d*.0145+k, t*.045);""", dict(P=g.n("LocalPosition"), Lo=(lb, "Min"), Hi=(lb, "Max"), O3=g.n("ObjectPositionWS")), dict(Rim=F1, Low=F1, Wipe=F1, End=F1), F2, -1700)
    st = soft(fr, 1); off = g.n("Constant4Vector", constant=unreal.LinearColor(0, 0, 0, 0)); far = g.n("Constant4Vector", constant=unreal.LinearColor(1000, 0, 0, 0))
    pack = g.code("return float4(Rim, Low, Wipe, End);", dict(Rim=(fr, "Rim"), Low=(fr, "Low"), Wipe=(fr, "Wipe"), End=(fr, "End")), {}, O.CMOT_FLOAT4, -1000)
    def pane(a, b): w = g.n("StaticSwitchParameter", parameter_name="Pane", default_value=False); g.link(a, w, "True"); g.link(b, w, "False"); return w
    e = g.code("""float f = pow(1-saturate(abs(dot(N, V))), 5), d = saturate(GR.r*.75-.22+GR.g*.45)*(Dirt+cGrime);
float wipe = Q.z, streak = saturate(St.r*.75+St.b*.45-.42)*wipe; d = lerp(d, d*.30+streak*.34, wipe)+Q.w*.16*St.r;     // a rubbed arc: cleaner, with fine streaks and a dirty end
float reach = (1.2+6.5*GR.r*GR.r+5*GR.b*Q.y)*Creep, salt = smoothstep(reach, reach*.25, Q.x)*saturate(.35+.9*GR.b)*step(.01, Creep);
Op = saturate(Opacity+f*.50+d*.34+salt*.62); Rough = lerp(.11+d*.24, .62, salt); Spec = lerp(lerp(.5, .34, saturate(d*1.6)), .12, salt); return lerp(lerp(Tint.rgb*.12, float3(.15, .145, .12), saturate(d*1.1)), float3(.46, .45, .39), salt);""", dict(N=vn, V=cv, GR=(gr, "RGBA"), Q=pane(pack, far), St=pane((st, "RGBA"), off), Tint=g.vec("Tint", (.62, .78, .74, 1)), Opacity=g.sc("Opacity", .10), Dirt=g.sc("Dirt", .55), Creep=g.sc("Creep", 0), cGrime=g.sc("cGrime", 0, 1)), dict(Op=F1, Rough=F1, Spec=F1))
    g.out(e, P.MP_BASE_COLOR); g.out((e, "Op"), P.MP_OPACITY); g.out((e, "Rough"), P.MP_ROUGHNESS); g.out((e, "Spec"), P.MP_SPECULAR); g.done(); return g.m

def decals():
    """Mask: stains and crusts. Paint: stencils. Water: only gloss; its amount tells floor materials (switch SeesWater) how deep they lie under water, they darken and flatten themselves. Dark: only the colour of soaked ground, so it cannot roughen the water.
    The engine maps U to the height of a decal and V to its width: turned back here, so that picture up is world up on walls and "up" of level.py on floors.
    All fade out on faces that turn away from the projection; otherwise a floor stain runs up door leaves and drums as stripes."""
    out = []
    for name, t in (("M_DclMask", "T_Dcl_Mask"), ("M_DclPaint", "T_Dcl_Paint"), ("M_DclWater", "T_Dcl_Mask"), ("M_DclDark", "T_Dcl_Mask")):
        water = name == "M_DclWater"; g = G(name, blend_mode=unreal.BlendMode.BLEND_TRANSLUCENT, material_domain=unreal.MaterialDomain.MD_DEFERRED_DECAL); uv = g.n("TextureCoordinate"); cell = g.sc("Cell", 0); w = g.sc("CellsWide", 1); rep = g.sc("Repeat", 1)
        q = g.code("float2 u = float2(UV.y, 1-UV.x); u.x = frac(u.x*Repeat); u = clamp(u, .003, .997); return (u*float2(CellsWide,1)+float2(fmod(Cell, 4), floor(Cell/4)))*.25;", dict(UV=uv, Cell=cell, CellsWide=w, Repeat=rep), {}, F2, -1700); m = g.tex("Atlas", t, q, T.SAMPLERTYPE_LINEAR_COLOR if t.endswith("Mask") else M_)
        wp = g.n("WorldPosition", world_position_shader_offset=unreal.WorldPositionIncludedOffsets.WPT_CAMERA_RELATIVE); face = g.code("float3 n = cross(ddx(P), ddy(P)); return smoothstep(.55, .80, abs(dot(n, D))/max(length(n), 1e-6));", dict(P=wp, D=g.n("ObjectOrientation")), {}, F1)
        if water:
            e = g.code("Op = saturate(M.r*1.25)*Opacity*Face; return lerp(Rough1, Rough0, saturate(M.r*1.6));", dict(M=(m, "RGB"), Face=face, Opacity=g.sc("Opacity", .70), Rough0=g.sc("Rough0", .05), Rough1=g.sc("Rough1", .10)), dict(Op=F1), F1)
            g.out(e, P.MP_ROUGHNESS); g.out((e, "Op"), P.MP_OPACITY)
        else:
            e = g.code("Op = saturate(pow(max(M.r, 1e-4), Sharp)*Opacity)*Face; Rough = lerp(Rough0, Rough1, M.g); return lerp(ColA.rgb, ColB.rgb, M.g);", dict(M=(m, "RGB"), Face=face, ColA=g.vec("ColA", (.05, .035, .02, 1)), ColB=g.vec("ColB", (.14, .08, .04, 1)), Opacity=g.sc("Opacity", .9), Sharp=g.sc("Sharp", 1), Rough0=g.sc("Rough0", .7), Rough1=g.sc("Rough1", .85)), dict(Op=F1, Rough=F1))
            g.out(e, P.MP_BASE_COLOR); g.out((e, "Op"), P.MP_OPACITY); name == "M_DclDark" or (g.out((e, "Rough"), P.MP_ROUGHNESS), g.out(g.sc("Metal", 0), P.MP_METALLIC))
        g.done(); out.append(g.m)
    return out

def particles():
    B = unreal.BlendMode; LM = unreal.TranslucencyLightingMode
    def pic(g): return [g.n("PerInstanceCustomData", data_index=i, const_default_value=v) for i, v in enumerate((.5, .3, .5))]
    g = G("M_Steam", (U.MATUSAGE_INSTANCED_STATIC_MESHES, U.MATUSAGE_STATIC_MESH), blend_mode=B.BLEND_TRANSLUCENT, translucency_lighting_mode=LM.TLM_VOLUMETRIC_DIRECTIONAL, two_sided=True); uv = g.n("TextureCoordinate"); a, sd, k = pic(g); pd = g.n("PixelDepth")
    q = g.code("float c = floor(S*3.999); return (clamp(UV, .004, .996)+float2(fmod(c, 2), floor(c/2)))*.5;", dict(UV=uv, S=sd), {}, F2, -1700); t = g.tex("Puff", "T_Smoke", q, T.SAMPLERTYPE_LINEAR_COLOR)
    e = g.code("float er = K*.45; Op = saturate(saturate((M.r-er)/(1-er))*A*saturate((D-18)/110)); Nrm = normalize(float3((M.gb-.5)*2.4, .75)); return Tint.rgb;", dict(M=(t, "RGB"), A=a, D=pd, K=k, Tint=g.vec("Tint", (.82, .85, .86, 1))), dict(Op=F1, Nrm=F3)); g.out((e, "Nrm"), P.MP_NORMAL); df = g.n("DepthFade", fade_distance_default=45.0); g.link((e, "Op"), df, "Opacity"); g.out(e, P.MP_BASE_COLOR); g.out(df, P.MP_OPACITY); g.done()
    g = G("M_Dust", (U.MATUSAGE_INSTANCED_STATIC_MESHES, U.MATUSAGE_STATIC_MESH), blend_mode=B.BLEND_TRANSLUCENT, translucency_lighting_mode=LM.TLM_VOLUMETRIC_NON_DIRECTIONAL, two_sided=True); uv = g.n("TextureCoordinate"); a, sd, k = pic(g); pd = g.n("PixelDepth")
    e = g.code("float r = length(UV-.5)*2; Op = saturate(exp(-r*r*5)*A*saturate((D-30)/80)*saturate((900-D)/500)); return float3(.9,.86,.78);", dict(UV=uv, A=a, D=pd), dict(Op=F1)); g.out(e, P.MP_BASE_COLOR); g.out((e, "Op"), P.MP_OPACITY); g.done()
    g = G("M_Spark", (U.MATUSAGE_INSTANCED_STATIC_MESHES, U.MATUSAGE_STATIC_MESH), blend_mode=B.BLEND_ADDITIVE, shading_model=unreal.MaterialShadingModel.MSM_UNLIT, two_sided=True); uv = g.n("TextureCoordinate"); a, sd, k = pic(g)
    e = g.code("float2 q = (UV-.5)*2; float s = exp(-q.y*q.y*9)*saturate(1-q.x*q.x); return Tint.rgb*Nits*s*A;", dict(UV=uv, A=a, Tint=g.vec("Tint", (1, .55, .2, 1)), Nits=g.sc("Nits", 900)), {}); g.out(e, P.MP_EMISSIVE_COLOR); g.done()
    g = G("M_Drip", (U.MATUSAGE_INSTANCED_STATIC_MESHES, U.MATUSAGE_STATIC_MESH), blend_mode=B.BLEND_TRANSLUCENT, translucency_lighting_mode=LM.TLM_VOLUMETRIC_NON_DIRECTIONAL, two_sided=True); uv = g.n("TextureCoordinate"); a, sd, k = pic(g)
    e = g.code("float2 q = (UV-.5)*2; Op = saturate(exp(-q.y*q.y*6)*saturate(1-q.x*q.x)*A); return float3(1,1,1);", dict(UV=uv, A=a), dict(Op=F1)); g.out(e, P.MP_BASE_COLOR); g.out((e, "Op"), P.MP_OPACITY); g.done()

def brine():
    g = G("M_Brine", MESH); wp = g.n("WorldPosition"); tm = g.n("Time"); u = lambda sc_, dx, dy: g.code(f"return P.xy*{sc_}+T*float2({dx},{dy});", dict(P=wp, T=tm), {}, F2, -1700)
    a, b = g.tex("NA", "T_Growth_N", u(.0021, .006, .004), N_), g.tex("NB", "T_Growth_N", u(.0047, -.009, .007), N_); gr = g.tex("GrimeTex", "T_Grime", u(.0016, .0012, -.0008)); gc = g.tex("GrimeTex", "T_Grime", u(.0061, -.0015, .001))
    e = g.code("""float s = smoothstep(.56, .80, GR.r*.65+GC.b*.35+(GC.r-.5)*.35); Normal = normalize(float3((A.xy+B.xy)*lerp(.075, .5, s), 1)); Rough = lerp(.035, .62, s); return lerp(Deep.rgb, Scum.rgb*(.55+.8*GC.r), s*.85);""", dict(A=(a, "RGB"), B=(b, "RGB"), GR=(gr, "RGBA"), GC=(gc, "RGBA"), Deep=g.vec("Deep", (.006, .016, .013, 1)), Scum=g.vec("Scum", (.24, .22, .16, 1))), dict(Normal=F3, Rough=F1))
    g.out(e, P.MP_BASE_COLOR); g.out((e, "Normal"), P.MP_NORMAL); g.out((e, "Rough"), P.MP_ROUGHNESS); g.done(); return g.m

WANT = set(ARGS); GROUP = lambda n: "M_Dcl" if n.startswith("M_Dcl") else "M_FX" if n in ("M_Steam", "M_Dust", "M_Spark", "M_Drip") else n
def master(name, build):
    if not WANT or name in WANT: return build()
    return [asset("/Game/Mat/M_Dcl"+k) for k in ("Mask", "Paint", "Water", "Dark")] if name == "M_Dcl" else asset("/Game/Mat/"+name)
def inst(name, parent, tex_=None, vec=None, sw=None, **sc):
    if WANT and GROUP(parent.get_base_material().get_name()) not in WANT: return asset("/Game/Mat/MI_"+name)
    i = make("/Game/Mat/MI_"+name, unreal.MaterialInstanceConstant, unreal.MaterialInstanceConstantFactoryNew()); ME.set_material_instance_parent(i, parent); ME.clear_all_material_instance_parameters(i)
    for k, v in sc.items(): ME.set_material_instance_scalar_parameter_value(i, k, v) or log("ERROR scalar", name, k)
    for k, v in (vec or {}).items(): ME.set_material_instance_vector_parameter_value(i, k, unreal.LinearColor(*(*v, 1)[:4])) or log("ERROR vector", name, k)
    for k, v in (tex_ or {}).items(): ME.set_material_instance_texture_parameter_value(i, k, tex(v)) or log("ERROR texture", name, k)
    for k, v in (sw or {}).items(): ME.set_material_instance_static_switch_parameter_value(i, k, v, unreal.MaterialParameterAssociation.GLOBAL_PARAMETER, False)
    ME.update_material_instance(i); save(i); return i

hs, gw, em, scn, sg, gl = [master(n, f) for n, f in (("M_HS", surface), ("M_Growth", growth), ("M_Emis", emissive), ("M_Screen", screen), ("M_Sign", sign), ("M_Glass", glass))]; dm, dp, dw, dd = master("M_Dcl", decals); master("M_FX", particles); br = master("M_Brine", brine)
BARE, FLOOR = dict(Coated=False, SeesWater=True), dict(SeesWater=True)      # static switches: nothing can chip off / water decals lie on it
MET = dict(CoatN="T_Metal_N", CoatM="T_Metal_M"); GALV = dict(CoatN="T_Galv_N", CoatM="T_Galv_M"); PLT = dict(CoatN="T_Plate_N", CoatM="T_Plate_M")
for n, c, k in (("PaintGrey", (.235, .245, .232), {}), ("PaintDark", (.050, .056, .058), dict(Rough=.46)), ("PaintAccent", (.50, .245, .030), dict(Wear=1.05)), ("PaintGreen", (.082, .150, .128), {}), ("PaintWhite", (.60, .61, .58), dict(Rough=.27, RVar=.10, CVar=.04, Macro=.07, Bump=.35, Wear=.55, Rust=.12, Grime=.26, Drip=.20)), ("PaintRed", (.34, .030, .022), dict(Wear=1.0)), ("PaintBlue", (.055, .115, .21), {})): inst(n, hs, None, dict(Base=c), **k)
B = dict(Metal=1, Coat=0, Wear=0)
inst("SteelRaw", hs, MET, dict(Base=(.52, .51, .49), GCol=(.7, .69, .67)), BARE, **B, ScrGate=.6, Rough=.40, RVar=.30, CVar=.16, GAmt=.16, GRough=-.10, Bump=.7, Rust=.34, Grime=.5)
inst("SteelDark", hs, MET, dict(Base=(.145, .140, .135), GCol=(.40, .39, .37)), BARE, **B, ScrGate=.6, Rough=.46, RVar=.28, CVar=.2, GAmt=.18, GRough=-.08, Bump=.7, Rust=.30, Grime=.5)
inst("SteelGalv", hs, GALV, dict(Base=(.46, .48, .49), GCol=(.60, .61, .60)), BARE, **B, Rough=.43, RVar=.30, CVar=.09, GAmt=.42, GRough=.26, Bump=1.0, Rust=.20, Grime=.5, Drip=.50, Macro=.10, Tile=1.0, ScrGate=0, Zinc=.8, Film=.45)
inst("Stainless", hs, MET, dict(Base=(.60, .59, .57), GCol=(.7, .7, .68)), BARE, **B, ScrGate=.6, Rough=.30, RVar=.18, CVar=.07, GAmt=.10, GRough=.06, Bump=.35, Rust=.03, Grime=.30, Drip=.22)
inst("Brass", hs, MET, dict(Base=(.56, .39, .16), Dirt=(.030, .034, .020)), dict(Coated=False), **B, Rough=.36, RVar=.3, CVar=.2, GAmt=0, Bump=.5, Rust=0, Grime=.8)
inst("Copper", hs, MET, dict(Base=(.60, .30, .18), Dirt=(.055, .10, .080)), dict(Coated=False), **B, Rough=.36, RVar=.3, CVar=.22, GAmt=0, Bump=.5, Rust=0, Grime=.8)
inst("Rust", hs, dict(CoatN="T_Rust_N", CoatM="T_Rust_M", ColorTex="T_Rust_C"), dict(Base=(1, 1, 1)), dict(UseColorTex=True, Coated=False), Coat=0, Wear=0, Rough=.84, RVar=.14, GAmt=0, GRough=0, CVar=.1, Bump=1.0, Rust=0, Grime=.45)
inst("Rubber", hs, dict(CoatN="T_Rubber_N"), dict(Base=(.022, .022, .022)), dict(Coated=False), Coat=0, Wear=0, Rough=.68, GAmt=.03, Bump=.8, Rust=0, Dust=.5); inst("FloorRubberWorn", hs, dict(CoatN="T_Rubber_N"), dict(Base=(.032, .033, .033)), BARE, Coat=0, Wear=0, Rough=.62, GAmt=.05, Bump=1, Rust=0, Dust=.08, Puddle=1, Tile=1.0); inst("FloorRubber", hs, dict(CoatN="T_Rubber_N"), dict(Base=(.032, .033, .033)), BARE, Coat=0, Wear=0, Rough=.62, GAmt=.05, Bump=1, Rust=0, Dust=.35, Puddle=1, Tile=1.0)
inst("PlasticBlack", hs, None, dict(Base=(.026, .026, .028), Sub=(.05, .05, .05)), dict(Coated=False), Coat=0, Wear=0, Rough=.44, Bump=.5, GAmt=.06, Rust=0); inst("PlasticGrey", hs, None, dict(Base=(.23, .23, .215)), dict(Coated=False), Coat=0, Wear=0, Rough=.48, Bump=.5, GAmt=.08, Rust=0)
inst("Foil", hs, dict(CoatN="T_Foil_N", CoatM="T_Foil_M"), dict(Base=(.62, .62, .61)), dict(Coated=False), **B, ScrGate=0, Rough=.29, RVar=.2, CVar=.06, GAmt=0, GRough=0, Bump=1.0, Rust=0, Grime=.6, Tile=.9)
inst("Concrete", hs, dict(CoatN="T_ConcA_N", CoatM="T_ConcA_M", ColorTex="T_ConcA_C"), dict(Base=(.72, .72, .70)), dict(UseColorTex=True, **BARE), Coat=0, Crease=.45, Wear=0, Rough=.86, RVar=.05, CVar=0, GAmt=0, GRough=0, Bump=1, Rust=0, Grime=.8, Drip=.7, Tile=.40, Puddle=1)
HALL = dict(BasinWet=.36, DrainWet=.30); HV = dict(Basin=(1875, 1490, 500, 270), Drain=(490, 200, 2875, 170))
inst("ConcreteHall", hs, dict(CoatN="T_ConcA_N", CoatM="T_ConcA_M", ColorTex="T_ConcA_C"), dict(Base=(.72, .72, .70), **HV), dict(UseColorTex=True, **BARE), **HALL, Coat=0, Crease=.45, Wear=0, Rough=.86, RVar=.05, CVar=0, GAmt=0, GRough=0, Bump=1, Rust=0, Grime=.8, Drip=.7, Tile=.40, Puddle=1)
inst("FloorPlateHall", hs, PLT, dict(Base=(.30, .30, .29), GCol=(.52, .51, .49), **HV), BARE, **HALL, **B, ScrGate=0, Tread=1, Rough=.50, RVar=-.22, CVar=.10, GAmt=.5, GRough=-.16, Bump=1.0, Rust=.36, Grime=.85, Dust=.25, Puddle=1, Tile=1.0)
inst("FloorPlate", hs, PLT, dict(Base=(.30, .30, .29), GCol=(.52, .51, .49)), BARE, **B, ScrGate=0, Tread=1, Rough=.50, RVar=-.22, CVar=.10, GAmt=.5, GRough=-.16, Bump=1.0, Rust=.36, Grime=.85, Dust=.25, Puddle=1, Tile=1.0)
inst("Epoxy", hs, dict(CoatN="T_ConcF_N"), dict(Base=(.27, .315, .285)), FLOOR, Coat=.6, Wear=.5, WearBase=.02, Rough=.11, RVar=.07, CVar=.05, Macro=.10, GAmt=.10, GRough=.12, Bump=.16, Rust=.05, Grime=.30, Dust=.05, Puddle=1, Tile=.5, WearPow=2)
inst("Fabric", hs, dict(CoatN="T_Fabric_N"), dict(Base=(.095, .095, .085)), dict(Coated=False), Coat=0, Wear=0, Rough=.92, GAmt=0, Bump=1, Rust=0, Tile=2.2); inst("Paper", hs, None, dict(Base=(.62, .58, .48)), dict(Coated=False), Coat=0, Wear=0, Rough=.86, GAmt=0, Bump=.2, Rust=0, Grime=.5)
inst("SuitFabric", hs, dict(CoatN="T_Fabric_N"), dict(Base=(.150, .134, .102)), dict(Coated=False), Coat=0, Wear=0, Rough=.90, RVar=.10, CVar=.16, GAmt=0, Bump=1, Rust=0, Tile=2.2)
inst("Rock", hs, dict(CoatN="T_Growth_N", CoatM="T_ConcB_M", ColorTex="T_ConcB_C"), dict(Base=(.34, .36, .38)), dict(UseColorTex=True, Coated=False), Coat=0, Wear=0, Rough=.82, RVar=.05, CVar=0, GAmt=0, GRough=0, Bump=1.2, Rust=0, Tile=.35)
inst("Lens", hs, None, dict(Base=(.46, .47, .45)), dict(Coated=False), Coat=0, Wear=0, Rough=.16, GAmt=.05, Bump=.1, Rust=0, Grime=.7); inst("Growth", gw); inst("GrowthDark", gw, None, dict(Tint=(.74, .70, .62)), Wet=.85); inst("Glass", gl); inst("GlassLab", gl, None, dict(Tint=(.50, 1.05, .78)), dict(Pane=True), Opacity=.085, Dirt=.34, Creep=1); inst("Brine", br); inst("Screen", scn); inst("Sign", sg)
for n, c, v in (("EmisWhite", (.80, .92, 1.0), 260), ("EmisWarm", (1.0, .56, .22), 200), ("EmisRed", (1.0, .045, .02), 90), ("EmisGreen", (.08, 1.0, .38), 60), ("EmisAmber", (1.0, .40, .05), 100), ("EmisCyan", (.26, .80, 1.0), 70)): inst(n, em, None, dict(Color=c), Nits=v)
RU, OIL, SALT, INK_ = ((.10, .042, .016), (.20, .095, .040)), ((.010, .009, .008), (.026, .022, .017)), ((.42, .38, .31), (.60, .56, .48)), ((.018, .014, .012), (.05, .038, .030))
for n, c, (a, b), op, r0, r1, sh in (("LeakA", 0, RU, .9, .5, .75, 1), ("LeakB", 1, RU, .85, .5, .8, 1), ("LeakC", 2, SALT, .85, .5, .8, 1), ("LeakWide", 3, INK_, .85, .5, .8, 1), ("LeakSalt", 1, SALT, .72, .5, .8, 1), ("Oil", 4, OIL, .93, .12, .34, .8), ("Spill", 5, INK_, .95, .10, .35, .7), ("Tide", 6, SALT, .85, .7, .9, 1), ("Salt", 7, SALT, .95, .75, .95, .9), ("Prints", 8, SALT, .72, .7, .9, 1), ("PrintsDark", 8, INK_, .8, .4, .7, 1), ("Drag", 9, ((.26, .24, .21), (.38, .36, .32)), .55, .6, .9, 1), ("DragDark", 9, INK_, .75, .3, .6, 1), ("Hand", 10, SALT, .75, .7, .9, 1), ("HandDark", 10, INK_, .8, .3, .6, 1), ("Soot", 11, ((.008, .007, .006), (.02, .017, .014)), .92, .8, .95, 1), ("Edge", 14, INK_, .85, .6, .9, 1), ("EdgeSalt", 14, SALT, .8, .7, .95, 1), ("Gouge", 15, ((.24, .235, .22), (.36, .35, .33)), .75, .6, .85, 1)): inst("D_"+n, dm, None, dict(ColA=a, ColB=b), None, Cell=c, Opacity=op, Rough0=r0, Rough1=r1, Sharp=sh)
for n, c in (("PuddleA", 12), ("PuddleB", 13)): inst("D_"+n, dw, None, None, None, Cell=c); inst("D_Damp"+n[-1], dd, None, dict(ColA=(.006, .006, .005), ColB=(.010, .010, .008)), None, Cell=c, Opacity=.40, Sharp=.30)
W_, Y_, R_ = ((.55, .55, .52), (.44, .44, .41)), ((.50, .27, .030), (.40, .21, .026)), ((.36, .035, .022), (.28, .03, .02))
for n, c, (a, b), op, w, rep in tuple((f"Zone{k}", i, W_, .82, 1, 1) for i, k in enumerate("ABCDEF"))+(("Arrow", 6, Y_, .85, 1, 1), ("Hazard", 7, Y_, .9, 1, 3), ("KeepClear", 8, Y_, .85, 1, 1), ("L1", 9, W_, .8, 1, 1), ("L2", 10, W_, .8, 1, 1), ("C01", 11, W_, .8, 1, 1), ("Dash", 12, Y_, .85, 1, 3), ("Line", 13, Y_, .85, 1, 1), ("Seven", 14, W_, .75, 1, 1), ("NB7", 15, W_, .8, 1, 1)): inst("D_"+n, dp, None, dict(ColA=a, ColB=b), None, Cell=c, Opacity=op, CellsWide=w, Repeat=rep, Rough0=.5, Rough1=.65)
for n in ("Steam", "Dust", "Spark", "Drip"): inst("FX_"+n, unreal.load_asset("/Game/Mat/M_"+n))
# the work suit: cloth of its own; the hard parts take the level's materials without anything that depends on the world position or on which way is up, with finer and more wear, and no black deeper than about .04, or the player would be a hole in front of a light
inst("Suit_SuitFabric", asset("/Game/Mat/MI_SuitFabric"), None, None, dict(GrimeOnUV=True), Drip=0, Dust=0, Grime=.45)      # suit() above is a finer cloth for the next version of the suit mesh; it needs other vertex colours than SKM_Suit has now
SUIT = dict(PaintWhite=(dict(Base=(.520, .490, .405), GCol=(.20, .175, .135), Dirt=(.060, .047, .031)), dict(GAmt=.75, GRough=.10, Rough=.40, RVar=.18, CVar=.10, Macro=.30, Wear=.85, Rust=.18, Grime=.78)), PaintAccent=(dict(Base=(.46, .235, .038), GCol=(.17, .11, .05)), dict(GAmt=.55, Wear=.85)), PaintDark=(dict(Base=(.060, .064, .064)), dict(Wear=.8)),
    Rubber=(dict(Base=(.040, .040, .038)), {}), PlasticBlack=(dict(Base=(.043, .043, .044)), {}), SteelDark=(None, {}), SteelRaw=(None, {}), Stainless=(None, {}), Lens=(None, {}))
for n, (v, k) in SUIT.items(): inst("Suit_"+n, asset("/Game/Mat/MI_"+n), None, v, dict(GrimeOnUV=True), **dict(dict(Drip=0, Dust=0, Grime=.45), **k))
log("DONE")
