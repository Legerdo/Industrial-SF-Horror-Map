"""What rays see of the Nanite modules (Lumen, MegaLights shadows, reflections); run after meshes.py whenever modules were imported again.
- the copy that rays hit keeps every triangle (default: heavily simplified, with holes and lumps that show up as wrong shadows and reflections)
- more surface cache cards (default 12), so fewer faces are missing in bounce light
Also reports material slots that no longer belong to the module.
usage: python Tools/ue.py raymesh.py [%shard/count] [SM_names...]"""
import glob, json, os, re, unreal
from nb7 import *
unreal.load_module("StaticMeshEditor")
S = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem); sh = next((a[1:].split("/") for a in ARGS if a[0] == "%"), ("0", "1")); n = k = 0; names = {a for a in ARGS if a[0] != "%"}
for i, f in enumerate(sorted(glob.glob(ROOT+"/Art/out/SM_*.json"))):
    if i % int(sh[1]) != int(sh[0]): continue
    if names and os.path.basename(f)[:-5] not in names: continue
    j = json.load(open(f)); m = asset("/Game/Mesh/"+os.path.basename(f)[:-5])
    if not m or not j["nanite"]: continue
    old = [str(s.material_slot_name) for s in m.static_materials if "Glass" in str(s.material_slot_name)]
    if old: log("old glass slot in", m.get_name(), old, "sections", m.get_num_sections(0), "slots", len(m.static_materials))
    change = False; want = 32 if max(b-a for a, b in zip(j["min"], j["max"])) > 1.4 else 16; b = S.get_lod_build_settings(m, 0)
    if b.get_editor_property("max_lumen_mesh_cards") != want: b.set_editor_property("max_lumen_mesh_cards", want); S.set_lod_build_settings(m, 0, b); change = True; n += 1
    r = m.get_editor_property("ray_tracing_proxy_settings")
    if not r.get_editor_property("enabled") or r.get_editor_property("fallback_target") != unreal.NaniteFallbackTarget.PERCENT_TRIANGLES or r.get_editor_property("fallback_percent_triangles") < 1:
        r = unreal.MeshRayTracingProxySettings(); r.set_editor_property("enabled", True); r.set_editor_property("fallback_target", unreal.NaniteFallbackTarget.PERCENT_TRIANGLES); r.set_editor_property("fallback_percent_triangles", 1.0); m.set_editor_property("ray_tracing_proxy_settings", r); change = True; k += 1
    if change: save(m)
log("new card count", n, "full detail for rays", k); log("DONE")
