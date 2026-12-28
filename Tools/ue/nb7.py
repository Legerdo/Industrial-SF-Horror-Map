import unreal, os, json, hashlib
ROOT = os.environ["NB7_ROOT"].replace("\\", "/"); ARGS = os.environ.get("NB7_ARGS", "").split()
EA, TOOLS, REG = unreal.EditorAssetLibrary, unreal.AssetToolsHelpers.get_asset_tools(), unreal.AssetRegistryHelpers.get_asset_registry()
def log(*a): unreal.log("NB7 "+" ".join(str(x) for x in a))
def asset(path): return unreal.load_asset(path) if EA.does_asset_exist(path) else None
def make(path, cls, factory):
    a = asset(path)
    if a: return a
    d, n = path.rsplit("/", 1); return TOOLS.create_asset(n, d, cls, factory)
def save(o): EA.save_loaded_asset(o, False)
class Stamp:
    """Skips sources whose content was already imported."""
    def __init__(s, name): s.p = f"{ROOT}/Game/Saved/stamp_{name}.json"; s.d = json.load(open(s.p)) if os.path.exists(s.p) else {}; s.new = {}
    def key(s, f): return hashlib.md5(open(f, "rb").read()).hexdigest()
    def fresh(s, f, target): return asset(target) is not None and s.d.get(target) == s.key(f)
    def mark(s, f, target): s.d[target] = s.new[target] = s.key(f)
    def flush(s):
        d = json.load(open(s.p)) if os.path.exists(s.p) else {}; d.update(s.new); json.dump(d, open(s.p, "w"), indent=0)      # shards share the file
def imp(files_dst, options=None):
    ts = []
    for f, d, n in files_dst:
        t = unreal.AssetImportTask(); t.filename = f; t.destination_path = d; t.destination_name = n; t.replace_existing = True; t.replace_existing_settings = True; t.automated = True; t.save = False
        if options: t.options = options
        ts.append(t)
    TOOLS.import_asset_tasks(ts); return ts
