"""One gate for everything that loads the GPU or writes project assets, so the game never runs together with a Blender bake (both at once reset the graphics driver) or with an import.
Blender and editor scripts take one of a few seats; the game takes all of them."""
import msvcrt, os, tempfile, time
SEATS = int(os.environ.get("NB7_SLOTS", 3)); ALL = 3
FIRST = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Game", "Saved", "gate_first")
def _behind():
    """While Game/Saved/gate_first exists only jobs started with NB7_FIRST=1 get in; the others keep waiting."""
    return os.path.exists(FIRST) and not os.environ.get("NB7_FIRST")
def _lock(i):
    f = open(os.path.join(tempfile.gettempdir(), f"nb7_blender_{i}.lock"), "a+b")
    try: f.seek(0); msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1); return f
    except OSError: f.close(); return None
def seat(limit=900):
    """One seat; None after limit seconds."""
    t = time.time()
    while time.time()-t < limit:
        if _behind(): time.sleep(1); continue
        q = _lock("turn")      # held by a waiting or running game: it goes first
        if not q: time.sleep(1); continue
        q.close()
        for i in range(min(SEATS, ALL)):
            f = _lock(i)
            if f: return f
        time.sleep(1)
def whole(limit=900):
    """Every seat, taken in order so that two callers cannot block each other; None after limit seconds."""
    t = time.time(); held = []
    for i in ("turn", *range(ALL)):
        while (not held and _behind()) or not (f := _lock(i)):
            if time.time()-t > limit: [h.close() for h in held]; return None
            time.sleep(1)
        held.append(f)
    return held
