import unreal
from nb7 import *
for m in ("StaticMeshEditor", "UnrealEd", "LevelEditor", "MaterialEditor"):
    try: log("module", m, unreal.load_module(m))
    except Exception as e: log("module", m, e)
for c in ("StaticMeshEditorSubsystem", "EditorActorSubsystem", "LevelEditorSubsystem", "UnrealEditorSubsystem", "EditorAssetSubsystem"): log("subsystem", c, unreal.get_editor_subsystem(getattr(unreal, c)))
m = asset("/Game/Mesh/SM_Spine_WallA"); log("mesh", m, [a for a in dir(m) if "coll" in a or "nanite" in a or "body" in a]); b = m.get_editor_property("body_setup"); log("body", b, [a for a in dir(b) if "agg" in a or "elem" in a or "conv" in a])
try: g = b.get_editor_property("agg_geom"); log("agg", len(g.get_editor_property("convex_elems")), len(g.get_editor_property("box_elems")))
except Exception as e: log("agg", e)
log("EditorLevelLibrary", hasattr(unreal, "EditorLevelLibrary"), "EditorStaticMeshLibrary", hasattr(unreal, "EditorStaticMeshLibrary"))
log("DONE")
