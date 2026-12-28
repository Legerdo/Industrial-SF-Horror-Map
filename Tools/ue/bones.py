"""Reference pose of the body in component space and an FBX of it, only used to fit the suit parts."""
import unreal, json
from nb7 import *
[unreal.load_module(m) for m in ("LevelEditor", "UnrealEd")]
m = asset("/Game/Characters/Mannequins/Meshes/SKM_Manny_Simple"); A = unreal.get_editor_subsystem(unreal.EditorActorSubsystem); a = A.spawn_actor_from_class(unreal.SkeletalMeshActor, unreal.Vector(0, 0, 0)); c = a.skeletal_mesh_component; c.set_skeletal_mesh_asset(m); o = {}
for b in ("pelvis", "spine_01", "spine_02", "spine_03", "spine_04", "spine_05", "neck_01", "head", "clavicle_l", "upperarm_l", "lowerarm_l", "hand_l", "upperarm_r", "lowerarm_r", "hand_r", "thigh_l", "calf_l", "foot_l", "ball_l", "thigh_r", "calf_r", "foot_r", "ball_r"):
    t = c.get_socket_transform(b, unreal.RelativeTransformSpace.RTS_COMPONENT); p, q = t.translation, t.rotation.rotator(); o[b] = [round(v, 2) for v in (p.x, p.y, p.z, q.roll, q.pitch, q.yaw)]; log(b, o[b])
json.dump(o, open(ROOT+"/Art/lib/manny_bones.json", "w"), indent=0)
t = unreal.AssetExportTask(); t.object = m; t.filename = ROOT+"/Game/Saved/manny_fit.fbx"; t.automated = True; t.prompt = False; t.replace_identical = True; t.exporter = unreal.SkeletalMeshExporterFBX(); t.options = unreal.FbxExportOption(); log("export", unreal.Exporter.run_asset_export_task(t)); log("materials", [str(s.material_slot_name) for s in m.materials]); log("DONE")
