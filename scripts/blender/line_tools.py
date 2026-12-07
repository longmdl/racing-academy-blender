"""Make the racing-line json the kit drives everything from:  {"s", "p", "lap", "left", "right", "axes"}.

A) From a curve you draw in Blender over the imported track (most general; works for any track model):
     blender -b <project>/blender/base.blend -P line_tools.py -- curve <CurveObjectName> <out.json> [--step 2]
   Draw a closed Bezier/NURBS/poly curve along the racing line (Shift+A > Curve, then edit), save the .blend first.
   Track edges are measured automatically: rays left and right along the road surface until the road material ends
   (materials whose name contains any of --road "asphalt,road,track,tarmac"; adjust per track with inventory).
B) From a CSV (x,y,z[,left,right] per row, metres, Blender axes Z-up), e.g. exported from a sim's telemetry tool:
     python line_tools.py csv <in.csv> <out.json> [--yup]  (--yup if the CSV is Y-up: x, y=height, z)
The json must be a CLOSED loop for circuits (last point near the first); 'lap' = total length in metres.
"""
import sys, json, math


def resample(pts, step):
    """pts [(x,y,z)] closed loop -> evenly spaced s + p."""
    import numpy as np
    P = np.array(pts, float); P = np.vstack([P, P[:1]]); seg = np.linalg.norm(np.diff(P, axis=0), axis=1); s = np.r_[0, np.cumsum(seg)]
    lap = float(s[-1]); ss = np.arange(0, lap, step)
    out = np.c_[[np.interp(ss, s, P[:, k]) for k in range(3)]].T
    return ss, out, lap


def from_csv(src, dst, yup=False, step=2.0):
    import csv, numpy as np
    rows = [[float(x) for x in r[:5]] for r in csv.reader(open(src)) if r and r[0].strip() and r[0].strip()[0] in "-0123456789."]
    pts = [(r[0], r[1], r[2]) for r in rows]
    if yup: pts = [(x, -z, y) for x, y, z in pts]
    ss, P, lap = resample(pts, step)
    L = R = [6.0] * len(ss)
    if len(rows[0]) >= 5:                            # widths follow the ORIGINAL rows' arc length
        Q = np.array(pts + pts[:1], float); s0 = np.r_[0, np.cumsum(np.linalg.norm(np.diff(Q, axis=0), axis=1))]
        lw = [r[3] for r in rows] + [rows[0][3]]; rw = [r[4] for r in rows] + [rows[0][4]]
        L, R = np.interp(ss, s0, lw).tolist(), np.interp(ss, s0, rw).tolist()
    json.dump({"s": ss.tolist(), "p": P.tolist(), "lap": lap, "left": L, "right": R, "axes": "blender"}, open(dst, "w"))
    print("LINE", dst, f"{lap:.0f} m", len(ss), "pts")


def from_curve(name, dst, step=2.0, road=("asphalt", "road", "track", "tarmac")):
    import bpy, numpy as np
    from mathutils import Vector
    ob = bpy.data.objects[name]; dg = bpy.context.evaluated_depsgraph_get(); me = ob.evaluated_get(dg).to_mesh()
    pts = [tuple(ob.matrix_world @ v.co) for v in me.vertices]          # curve -> mesh vertices in order
    ss, P, lap = resample(pts, step); S = bpy.context.scene

    def on_road(p):
        o = Vector((p.x, p.y, p.z + 5))
        for _ in range(10):
            hit, loc, nrm, idx, obj, mt = S.ray_cast(dg, o, Vector((0, 0, -1)), distance=30)
            if not hit: return False
            if obj is not ob and nrm.z > 0.5:
                ms = [m.name.lower() for m in obj.data.materials if m] if obj.type == 'MESH' else []
                mi = obj.data.polygons[idx].material_index if obj.type == 'MESH' and idx < len(obj.data.polygons) else 0
                return bool(ms) and any(r in ms[min(mi, len(ms) - 1)] for r in road)
            o = loc - Vector((0, 0, 0.001))
        return False
    L, R = [], []
    for i in range(len(ss)):
        p = Vector(P[i]); t = Vector(P[(i + 1) % len(ss)] - P[i - 1]); t.z = 0; t.normalize(); n = Vector((-t.y, t.x, 0))
        for side, acc in ((1, L), (-1, R)):
            d = 0.5
            while d < 25 and on_road(p + n * side * d): d += 0.5
            acc.append(max(2.0, d - 0.5))
    k = 9; L = np.convolve(np.r_[L[-k:], L, L[:k]], np.ones(k) / k, 'same')[k:-k]; R = np.convolve(np.r_[R[-k:], R, R[:k]], np.ones(k) / k, 'same')[k:-k]
    json.dump({"s": ss.tolist(), "p": P.tolist(), "lap": lap, "left": L.tolist(), "right": R.tolist(), "axes": "blender"}, open(dst, "w"))
    print("LINE", dst, f"{lap:.0f} m", len(ss), "pts, median width", round(float(np.median(L + R)), 1), "m")


if __name__ == "__main__":
    A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    step = float(A[A.index("--step") + 1]) if "--step" in A else 2.0
    if A[0] == "csv": from_csv(A[1], A[2], "--yup" in A, step)
    elif A[0] == "curve":
        road = tuple(A[A.index("--road") + 1].split(",")) if "--road" in A else ("asphalt", "road", "track", "tarmac")
        from_curve(A[1], A[2], step, road)
    else: print(__doc__)
