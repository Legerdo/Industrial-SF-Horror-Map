"""Separates neighbouring modules that share a plane: gives placed meshes offsets of a few millimetres. Reads Game/Saved/zf/report.json, updates Tools/ue/nudge.json.
Offsets are searched greedily: the pair with the largest overlap first, the smallest move that satisfies every constraint of that mesh."""
import collections, json, os, numpy as np
R = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))); P = R+"/Tools/ue/nudge.json"; OLD = json.load(open(P)) if os.path.exists(P) else {}
E = [e for e in json.load(open(R+"/Game/Saved/zf/report.json")) if not e["same"]]; NEED = 2.0; off = collections.defaultdict(lambda: np.zeros(3)); con = collections.defaultdict(list); deg = collections.Counter()
for e in E: n = np.array(e["n"], float); n /= np.linalg.norm(n); c = (e["actor_a"], e["actor_b"], n, e["above"], e["area"]*(1 if e["visible"] else .05)); con[e["actor_a"]].append(c); con[e["actor_b"]].append(c); deg[e["actor_a"]] += 1; deg[e["actor_b"]] += 1
gap = lambda c: abs(c[3]+float((off[c[0]]-off[c[1]])@c[2]))
fixed = lambda a: a.startswith(("Use_", "Light_")) or a.endswith("_Glazing")
def cost(a): return sum(c[4]*max(0, NEED-gap(c)) for c in con[a])
for turn in range(6):
    bad = sorted((c for v in con.values() for c in v if gap(c) < NEED-.05), key=lambda c: -c[4])
    if not bad: break
    for c in bad:
        if gap(c) >= NEED-.05: continue
        best = None
        for a in sorted((c[0], c[1]), key=lambda q: deg[q]):
            if fixed(a): continue
            o0 = off[a].copy(); k0 = cost(a)
            for s in (1, -1, 2, -2, 3, -3): off[a] = o0+c[2]*2.2*s; k = cost(a)-k0+.4*abs(s)+.02*np.abs(off[a]).sum(); best = min([b for b in (best, (k, a, off[a].copy())) if b], key=lambda q: q[0])
            off[a] = o0
        if best and best[0] < 0: off[best[1]] = np.clip(best[2], -7, 7)
left = {id(c): c for v in con.values() for c in v if gap(c) < NEED-.05}.values(); N = dict(OLD)
for a, o in off.items():
    if np.abs(o).sum() > .01: v = np.array(N.get(a, [0, 0, 0]))+o/1000; N[a] = [round(float(q), 4) for q in v]
json.dump(dict(sorted(N.items())), open(P, "w"), indent=0); print(f"{len(E)} shared planes between modules, {len(off)} meshes involved, {sum(np.abs(o).sum() > .01 for o in off.values())} moved, largest {max([np.abs(o).max() for o in off.values()] or [0]):.1f} mm, unsolved {len(left)}"); [print("  ", c[0], c[1], np.round(c[2], 2), round(gap(c), 2), round(c[4])) for c in sorted(left, key=lambda c: -c[4])[:20]]
