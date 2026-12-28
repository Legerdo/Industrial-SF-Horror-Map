"""Writes every placed static mesh (name, world matrix, material slots) of L_NB7 for Tests/zf."""
import json, unreal
from nb7 import *
[unreal.load_module(m) for m in ("LevelEditor", "UnrealEd")]; LEV = unreal.get_editor_subsystem(unreal.LevelEditorSubsystem); LEV.load_level("/Game/Maps/L_NB7"); O = []
def add(a, c, t, k=""):
    m = c.static_mesh if hasattr(c, "static_mesh") else None
    if not m or not m.get_name().startswith("SM_") or not c.get_editor_property("visible"): return
    x, y, z = (unreal.MathLibrary.transform_direction(t, v) for v in (unreal.Vector(1, 0, 0), unreal.Vector(0, 1, 0), unreal.Vector(0, 0, 1))); s = t.scale3d; l = t.translation
    O.append(dict(actor=a.get_actor_label(), comp=c.get_name()+k, folder=str(a.get_folder_path()), mesh=m.get_name()[3:], m=[[x.x*s.x, y.x*s.y, z.x*s.z, l.x], [x.y*s.x, y.y*s.y, z.y*s.z, l.y], [x.z*s.x, y.z*s.y, z.z*s.z, l.z]], mats=[(c.get_material(i).get_name() if c.get_material(i) else "") for i in range(c.get_num_materials())], nanite=bool(m.get_editor_property("nanite_settings").get_editor_property("enabled"))))
for a in unreal.get_editor_subsystem(unreal.EditorActorSubsystem).get_all_level_actors():
    for c in a.get_components_by_class(unreal.StaticMeshComponent):
        if isinstance(c, unreal.InstancedStaticMeshComponent): [add(a, c, c.get_instance_transform(i, True), f"[{i}]") for i in range(c.get_instance_count())]
        else: add(a, c, c.get_world_transform())
json.dump(O, open(ROOT+"/Game/Saved/zf/placements.json", "w")); log("placed", len(O)); log("DONE")
