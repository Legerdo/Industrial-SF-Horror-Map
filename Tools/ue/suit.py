"""Imports the work suit as a skeletal mesh on the mannequin skeleton (so the stock animations drive it) and gives it its materials."""
import json, unreal
from nb7 import *
unreal.SystemLibrary.execute_console_command(None, "Interchange.FeatureFlags.Import.FBX 0"); F = ROOT+"/Art/out_skel/SKM_Suit.fbx"; J = json.load(open(F[:-4]+".json")); SKEL = asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin"); MANNY = asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple")
o = unreal.FbxImportUI(); [o.set_editor_property(k, v) for k, v in dict(import_mesh=True, import_materials=False, import_textures=False, import_as_skeletal=True, import_animations=False, mesh_type_to_import=unreal.FBXImportType.FBXIT_SKELETAL_MESH, automated_import_should_detect_type=False, skeleton=SKEL, create_physics_asset=False, physics_asset=MANNY.get_editor_property("physics_asset")).items()]
d = o.skeletal_mesh_import_data; [d.set_editor_property(k, v) for k, v in dict(normal_import_method=unreal.FBXNormalImportMethod.FBXNIM_IMPORT_NORMALS, normal_generation_method=unreal.FBXNormalGenerationMethod.MIKK_T_SPACE, vertex_color_import_option=unreal.VertexColorImportOption.REPLACE, update_skeleton_reference_pose=False, use_t0_as_ref_pose=False, preserve_smoothing_groups=True, import_morph_targets=False).items()]
before = asset("/Game/Characters/Mannequins/Meshes/SK_Mannequin").get_path_name(); imp([(F, "/Game/Char", "SKM_Suit")], o); m = asset("/Game/Char/SKM_Suit"); assert m, "no mesh"
ms = m.get_editor_property("materials"); out = []
for s in ms:
    n = str(s.get_editor_property("material_slot_name")).split(".")[0]; mi = asset("/Game/Mat/MI_"+("Sign" if n == "Sign" else "Suit_"+n))
    if not mi: log("ERROR no material for slot", n)
    s.set_editor_property("material_interface", mi); out.append(s)
m.set_editor_property("materials", out); b = m.get_bounds(); S = unreal.get_editor_subsystem(unreal.SkeletalMeshEditorSubsystem)
log("suit", "skeleton", m.get_editor_property("skeleton").get_path_name(), "slots", [str(s.get_editor_property("material_slot_name")) for s in out], "verts", S.get_num_verts(m, 0), "bounds", b.origin, b.box_extent)
if m.get_editor_property("skeleton") != SKEL: log("ERROR wrong skeleton")
save(m); log("DONE")
