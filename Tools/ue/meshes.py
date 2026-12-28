import glob, os, re, json, unreal
from nb7 import *
unreal.load_module("StaticMeshEditor"); unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0")
SH = next((a[1:].split("/") for a in ARGS if a[0] == "%"), ("0", "1")); S = Stamp("mesh"); want = {a for a in ARGS if a[0] != "%"}   # %0/2 = shard 0 of 2
src = [f.replace("\\", "/") for f in sorted(glob.glob(ROOT+"/Art/out/SM_*.fbx"))]; SM = unreal.get_editor_subsystem(unreal.StaticMeshEditorSubsystem)
src = [f for f in src if (not want or os.path.basename(f)[:-4] in want) and os.path.exists(f[:-4]+".json")]
todo = [f for i, f in enumerate(src) if i % int(SH[1]) == int(SH[0]) and not S.fresh(f, "/Game/Mesh/"+os.path.basename(f)[:-4])]; NAN = {f: bool(json.load(open(f[:-4]+".json"))["nanite"]) for f in todo}; todo.sort(key=lambda f: (NAN[f], f)); log("meshes", len(src), "to import", len(todo))
o = unreal.FbxImportUI(); o.set_editor_property("import_mesh", True); o.set_editor_property("import_materials", False); o.set_editor_property("import_textures", False); o.set_editor_property("import_as_skeletal", False); o.set_editor_property("import_animations", False); o.set_editor_property("mesh_type_to_import", unreal.FBXImportType.FBXIT_STATIC_MESH); o.set_editor_property("automated_import_should_detect_type", False)
d = o.static_mesh_import_data
for k, v in dict(combine_meshes=True, auto_generate_collision=False, one_convex_hull_per_ucx=True, generate_lightmap_u_vs=False, build_nanite=True, remove_degenerates=False, normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS, normal_generation_method=unreal.FBXNormalGenerationMethod.MIKK_T_SPACE, vertex_color_import_option=unreal.VertexColorImportOption.REPLACE).items(): d.set_editor_property(k, v)
parts = [g[i:i+6] for g in ([f for f in todo if not NAN[f]], [f for f in todo if NAN[f]]) for i in range(0, len(g), 6)]; count = 0
for part in parts:
    for f in part:      # a slot that the module lost stays behind on re-import; a translucent one makes the engine drop Nanite and draw the collapsed fallback
        m = asset("/Game/Mesh/"+os.path.basename(f)[:-4]); left = {re.sub(r"_\d{3}$", "", str(s.material_slot_name)) for s in m.static_materials}-set(json.load(open(f[:-4]+".json"))["slots"]) if m else ()
        if left: log("removing", m.get_name(), "with left over slots", sorted(left)); m = None; EA.delete_asset("/Game/Mesh/"+os.path.basename(f)[:-4])
    d.set_editor_property("build_nanite", NAN[part[0]]); imp([(f, "/Game/Mesh", os.path.basename(f)[:-4]) for f in part], o)
    for f in part:
        n = os.path.basename(f)[:-4]; m = asset("/Game/Mesh/"+n); j = json.load(open(f[:-4]+".json"))
        if not m: log("ERROR no mesh", n); continue
        for k, s in enumerate(m.static_materials):
            mi = asset("/Game/Mat/MI_"+re.sub(r"_\d{3}$", "", str(s.material_slot_name)))
            if mi: m.set_material(k, mi)
            else: log("ERROR no material for slot", s.material_slot_name, "in", n)
        if m.get_editor_property("nanite_settings").get_editor_property("enabled") != NAN[f]: ns = m.get_editor_property("nanite_settings"); ns.set_editor_property("enabled", NAN[f]); SM.set_nanite_settings(m, ns, apply_changes=True)
        b = m.get_bounding_box(); lo, hi = j["min"], j["max"]; exp = (lo[0]*100, -hi[1]*100, lo[2]*100, hi[0]*100, -lo[1]*100, hi[2]*100); got = (b.min.x, b.min.y, b.min.z, b.max.x, b.max.y, b.max.z); err = max(abs(p-q) for p, q in zip(exp, got)); cols = SM.get_convex_collision_count(m)+SM.get_simple_collision_count(m)
        if err > 1 or cols != j["collision"]: log("CHECK", n, "bounds error cm", round(err, 1), "got", [round(v) for v in got], "expected", [round(v) for v in exp], "collision", cols, "of", j["collision"])
        save(m); S.mark(f, "/Game/Mesh/"+n)
    S.flush(); count += len(part); log("imported", count, "/", len(todo)); unreal.SystemLibrary.collect_garbage()
log("DONE")
