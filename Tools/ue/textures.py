import glob, os, unreal
from nb7 import *
S = Stamp("tex"); C = unreal.TextureCompressionSettings; G = unreal.TextureGroup
src = {os.path.splitext(os.path.basename(f))[0]: f.replace("\\", "/") for f in glob.glob(ROOT+"/Art/tex/out/T_*.png")}
for k, n in (("concrete_layers_02", "ConcA"), ("concrete_floor_worn_001", "ConcF"), ("concrete_wall_008", "ConcB")):
    for a, b in (("diff", "C"), ("nor", "N"), ("arm", "M")): src[f"T_{n}_{b}"] = f"{ROOT}/Art/tex/polyhaven/{k}_{a}.jpg"
todo = [(f, "/Game/Tex", n) for n, f in src.items() if not S.fresh(f, "/Game/Tex/"+n)]; log("textures to import", len(todo)); imp(todo)
for f, d, n in todo:
    t = asset(d+"/"+n); kind = n.rsplit("_", 1)[-1]
    if kind == "N": t.set_editor_property("compression_settings", C.TC_NORMALMAP); t.set_editor_property("srgb", False); t.set_editor_property("lod_group", G.TEXTUREGROUP_WORLD_NORMAL_MAP)
    elif kind == "C": t.set_editor_property("compression_settings", C.TC_BC7 if n in ("T_Signs_C", "T_Screens_C") else C.TC_DEFAULT); t.set_editor_property("srgb", True)
    else: t.set_editor_property("compression_settings", C.TC_BC7 if n in ("T_Chips", "T_Smoke", "T_Dcl_Mask", "T_Grime") else C.TC_MASKS); t.set_editor_property("srgb", False)
    if n in ("T_Screens_C", "T_Smoke"): t.set_editor_property("address_x", unreal.TextureAddress.TA_CLAMP); t.set_editor_property("address_y", unreal.TextureAddress.TA_CLAMP)
    save(t); S.mark(f, d+"/"+n)
S.flush()
A = Stamp("snd"); snd = [(f.replace("\\", "/"), "/Game/Audio", os.path.splitext(os.path.basename(f))[0]) for f in glob.glob(ROOT+"/Art/audio/out/*.wav")]; snd = [k for k in snd if not A.fresh(k[0], k[1]+"/"+k[2])]; imp(snd); LOOP = ("S_Amb_Bed", "S_Amb_Hall", "S_Hum_Elec", "S_Fan", "S_Steam", "S_Machine", "S_Water", "S_Breath")
for f, d, n in snd: s = asset(d+"/"+n); s.set_editor_property("looping", n in LOOP); save(s); A.mark(f, d+"/"+n)
A.flush(); log("sounds", len(snd))
def att(name, inner, falloff, spatial=True, lpf=True):
    a = make("/Game/Audio/"+name, unreal.SoundAttenuation, unreal.SoundAttenuationFactory()); p = a.get_editor_property("attenuation")
    p.set_editor_property("attenuation_shape_extents", unreal.Vector(inner, 0, 0)); p.set_editor_property("falloff_distance", falloff); p.set_editor_property("distance_algorithm", unreal.AttenuationDistanceModel.NATURAL_SOUND); p.set_editor_property("d_b_attenuation_at_max", -50.0)
    p.set_editor_property("spatialize", spatial); p.set_editor_property("attenuate_with_lpf", lpf); p.set_editor_property("lpf_radius_min", inner*1.5); p.set_editor_property("lpf_radius_max", inner+falloff); p.set_editor_property("enable_occlusion", True); p.set_editor_property("occlusion_low_pass_filter_frequency", 1400.0); p.set_editor_property("occlusion_volume_attenuation", .55); p.set_editor_property("occlusion_interpolation_time", .3)
    a.set_editor_property("attenuation", p); save(a)
att("Att_Small", 60, 900); att("Att_Medium", 180, 2200); att("Att_Large", 500, 4500)
log("DONE")
