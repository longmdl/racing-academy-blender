"""Racing Academy Blender kit: track + racing line + cars + cameras + teaching overlays + QC gates + render CLI.

A project is a folder with project.json (see project_template/) and shots.py. shots.py does:

    import sys, os; sys.path.insert(0, os.environ["RA_KIT"]); from kit import *
    @shot(1)
    def s1(n):            # n = frames in the shot (from overlay.json)
        tr = train(1200, n, ["A"], [0], [0.0]); R = {"A": put("A", *tr["A"])}
        cam = camera("cam", 85); cam_track(cam, n, lambda i: car_point(R["A"], 1 + i, (-3, -8, 1.2)), lambda i: car_point(R["A"], 1 + i, (0, 4, 0.5)))
        return R          # cars to tag + check (dict code -> root)
    if __name__ == "__main__": main()

Commands (Blender 4.2+, Cycles):
    blender -b -P shots.py -- base                          build <project>/blender/base.blend (track, sky, render settings)
    blender -b <base.blend> -P shots.py -- shot 3 still [frame] [save]
    blender -b <base.blend> -P shots.py -- shot 3 anim      env QRES (0.5) QSPP (48) QSTEP (1|2) QOUT (dir)
    blender -b <base.blend> -P shots.py -- check 97|98|99 <code>   visor close-up / ride height / cockpit stills
    blender -b <base.blend> -P shots.py -- probe "s,d,h,lens[,ts,td]" name   look-dev still anywhere on the lap
    blender -b <base.blend> -P shots.py -- inventory          list mesh prefixes + materials (find helpers to hide)
Every shot prints CLIPCHECK / CAMCHECK / EYECHECK / FLYCHECK. All four must PASS before an anim render.
"""
import bpy, sys, os, json, math, time
import numpy as np
from mathutils import Vector, Matrix, Euler

# ------------------------------------------------------------------ project config
PROJ = os.environ.get("RA_PROJECT") or (os.path.dirname(os.path.abspath(sys.argv[sys.argv.index("-P") + 1])) if "-P" in sys.argv else os.getcwd())
CFG = json.load(open(os.path.join(PROJ, "project.json"), encoding="utf8"))
OV = json.load(open(os.path.join(PROJ, "overlay.json"), encoding="utf8")) if os.path.exists(os.path.join(PROJ, "overlay.json")) else {"shots": {}}
FPS = int(CFG.get("fps", 30))
RES = tuple(CFG.get("resolution", [1920, 1080]))
BUILD, STILLS, RENDER = (os.path.join(PROJ, d) for d in ("blender", "stills", "render"))
for d_ in (BUILD, STILLS, RENDER): os.makedirs(d_, exist_ok=True)
def P(rel): return rel if os.path.isabs(rel) else os.path.normpath(os.path.join(PROJ, rel))

# ------------------------------------------------------------------ racing line
class Line:
    """line json: {"s": [...m], "p": [[x,y,z],...], "lap": m, "left": [...m], "right": [...m], "axes": "blender"|"yup"}
    d > 0 = left of travel. 'yup' converts y-up exports (x, y, z) -> Blender (x, -z, y)."""
    def __init__(self, f):
        j = json.load(open(f)); self.s = np.array(j["s"], float); p = np.array(j["p"], float)
        self.p = np.c_[p[:, 0], -p[:, 2], p[:, 1]] if j.get("axes", "blender") == "yup" else p
        self.lap = float(j.get("lap", self.s[-1]))
        t = np.gradient(self.p[:, :2], axis=0); t /= np.linalg.norm(t, axis=1)[:, None]; self.t = t
        h = np.unwrap(np.arctan2(t[:, 1], t[:, 0])); self.k = np.gradient(h) / np.maximum(np.gradient(self.s), 1e-3)
        self.L = np.array(j.get("left", [6] * len(self.s)), float); self.R = np.array(j.get("right", [6] * len(self.s)), float)
    def idx(self, s):
        s = s % self.lap
        if s >= self.s[-1]: s = self.s[-1] - 1e-3
        i = int(np.clip(np.searchsorted(self.s, s) - 1, 0, len(self.s) - 2)); f = (s - self.s[i]) / max(1e-6, self.s[i + 1] - self.s[i])
        return i, f
    def pos(self, s, d=0.0):
        i, f = self.idx(s); p = self.p[i] * (1 - f) + self.p[i + 1] * f; t = self.t[i] * (1 - f) + self.t[i + 1] * f
        t /= np.linalg.norm(t); n = np.array([-t[1], t[0]])
        return Vector((p[0] + n[0] * d, p[1] + n[1] * d, p[2]))
    def tan(self, s):
        i, f = self.idx(s); t = self.t[i] * (1 - f) + self.t[i + 1] * f; t /= np.linalg.norm(t); return Vector((t[0], t[1], 0))
    def lat(self, s): t = self.tan(s); return Vector((-t.y, t.x, 0))
    def width(self, s): i, f = self.idx(s); return float(self.L[i]), float(self.R[i])

LINE = Line(P(CFG["line"])) if CFG.get("line") and os.path.exists(P(CFG["line"])) else None
LAP = LINE.lap if LINE else 1.0

# ------------------------------------------------------------------ helpers
def sc(): return bpy.context.scene
def look_at(obj, eye, tgt, roll=0.0):
    obj.location = eye; obj.rotation_mode = 'XYZ'; obj.rotation_euler = (tgt - eye).to_track_quat('-Z', 'Y').to_euler()
    if roll: obj.rotation_euler.rotate_axis('Z', math.radians(roll))
def key(obj, f, rot=True):
    obj.keyframe_insert("location", frame=f)
    if rot: obj.keyframe_insert("rotation_euler", frame=f)
def linear(obj):
    ad = obj.animation_data
    if ad and ad.action:
        for fc in ad.action.fcurves:
            for k in fc.keyframe_points: k.interpolation = 'LINEAR'
TRACKSET = set()                 # scenery mesh names (filled at shot time); names starting ghost/groove/teach are ignored by checks
IGNORE = ("ghost", "groove", "teach")
def scenery(ob): return ob.name in TRACKSET and not ob.hide_render and not ob.name.startswith(IGNORE)

def _down_hits(p, top=12.0):
    dg = bpy.context.evaluated_depsgraph_get(); o_ = Vector((p.x, p.y, p.z + top)); hits = []
    for _ in range(20):
        hit, loc, nrm, idx, ob, mt = sc().ray_cast(dg, o_, Vector((0, 0, -1)), distance=80)
        if not hit: break
        if scenery(ob) and nrm.z > 0.5: hits.append(loc.z)
        o_ = loc - Vector((0, 0, 0.001))
    return hits
def ground(p, ref=None):
    """road under p: of all upward surfaces in the vertical, the one nearest ref (default p.z = the line height).
    Never snaps to a bridge deck above or a tunnel floor below the racing line."""
    hits = _down_hits(p); ref = p.z if ref is None else ref
    return min(hits, key=lambda z: abs(z - ref)) if hits else p.z
def below(p):
    hits = [z for z in _down_hits(p, top=0.0)]
    return max(hits) if hits else -1e9

def gpu():
    try:
        pr = bpy.context.preferences.addons['cycles'].preferences
        for kind in ("OPTIX", "CUDA", "HIP", "METAL", "ONEAPI"):
            try:
                pr.compute_device_type = kind; pr.get_devices()
                if any(d.type == kind for d in pr.devices):
                    for d in pr.devices: d.use = d.type == kind
                    sc().cycles.device = 'GPU'; print("GPU", kind, flush=True); return
            except TypeError: continue
    except Exception as e: print("GPU fallback CPU", e, flush=True)

def mat(name, col, rough=0.5, metal=0.0, emit=None, estr=0.0, alpha=1.0):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]; b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal; b.inputs["Alpha"].default_value = alpha
    if emit: b.inputs["Emission Color"].default_value = (*emit, 1); b.inputs["Emission Strength"].default_value = estr
    return m

# ------------------------------------------------------------------ BASE: track + sky + render settings
def build_base():
    bpy.ops.wm.read_factory_settings(use_empty=True); S = sc(); T = CFG["track"]
    for f in T["files"]:
        f = P(f); ext = os.path.splitext(f)[1].lower()
        if ext in (".glb", ".gltf"): bpy.ops.import_scene.gltf(filepath=f)
        elif ext == ".fbx": bpy.ops.import_scene.fbx(filepath=f)
        elif ext == ".blend":
            with bpy.data.libraries.load(f) as (src, dst): dst.objects = src.objects
            for o in dst.objects:
                if o: S.collection.objects.link(o)
        print("track", os.path.basename(f), flush=True)
    for m in bpy.data.materials:            # game-asset tracks come in too shiny: matte the road furniture
        b = m.node_tree.nodes.get("Principled BSDF") if m.use_nodes else None
        if b: b.inputs["Roughness"].default_value = max(T.get("min_rough", 0.6), b.inputs["Roughness"].default_value)
    L = CFG.get("light", {}); el, rot = L.get("sun_el", 38), L.get("sun_rot", 230)
    w = bpy.data.worlds.new("sky"); S.world = w; w.use_nodes = True; nt = w.node_tree
    sky = nt.nodes.new("ShaderNodeTexSky"); sky.sky_type = 'NISHITA'; sky.sun_disc = False
    sky.sun_elevation = math.radians(el); sky.sun_rotation = math.radians(rot); sky.air_density = 1.0; sky.dust_density = 0.5
    nt.links.new(sky.outputs[0], nt.nodes["Background"].inputs[0]); nt.nodes["Background"].inputs["Strength"].default_value = L.get("sky", 0.16)
    ld = bpy.data.lights.new("sun", 'SUN'); ld.energy = L.get("sun", 4.2); ld.angle = math.radians(0.8); ld.color = (1.0, 0.96, 0.9)
    so = bpy.data.objects.new("sun", ld); S.collection.objects.link(so); so.rotation_euler = Euler((math.radians(90 - el), 0, math.radians(rot + 90)), 'XYZ')
    S.render.engine = 'CYCLES'; gpu(); c = S.cycles
    c.samples = 128; c.adaptive_threshold = 0.1; c.use_denoising = True
    c.max_bounces = 4; c.diffuse_bounces = 2; c.glossy_bounces = 2; c.transmission_bounces = 4; c.transparent_max_bounces = 8
    S.render.use_persistent_data = True; S.render.use_simplify = True; c.texture_limit_render = '2048'
    S.render.use_motion_blur = True; S.render.motion_blur_shutter = 0.5
    S.render.resolution_x, S.render.resolution_y = RES; S.render.fps = FPS
    S.view_settings.view_transform = 'AgX'; S.view_settings.look = 'AgX - Medium High Contrast'
    S.render.image_settings.file_format = 'PNG'; S.render.image_settings.color_mode = 'RGB'
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BUILD, "base.blend"), compress=False); print("BASE_DONE", flush=True)

def look():
    S = sc(); S.view_settings.exposure = float(os.environ.get("QEXP", CFG.get("light", {}).get("exposure", -0.25)))

def cleanup():
    """hide helper meshes listed in project.json track.hide_prefixes (collision, physics, LODs, grid markers) and all-transparent cards."""
    pre = tuple(CFG["track"].get("hide_prefixes", [])); k = 0
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        ms = [m.name.split(".")[0] for m in o.data.materials if m]
        if (pre and o.name.startswith(pre)) or (ms and all(m.lower() in ("physics", "collision", "transparent") for m in ms)):
            o.hide_render = True; o.hide_viewport = True; k += 1
    print("cleanup hid", k, flush=True)

# ------------------------------------------------------------------ cars + seated drivers
CARS_CFG = CFG.get("cars", {})          # code -> {"file": glb, "driver": glb|null, "team": "", "color": [r,g,b]}
CK = CFG.get("car_kit", {})
R_WHEEL = CK.get("wheel_radius", 0.36)
SPIN = tuple(CK.get("spin_names", ["spinLF", "spinRF", "spinLR", "spinRR"])); STEER = tuple(CK.get("steer_names", ["steerLF", "steerRF"]))
TYRE = CK.get("tyre_prefix", "TYRE"); HIDE = tuple(h.lower() for h in CK.get("hide", []))
SEAT = CK.get("seat", {"x": 0.0, "y": 0.53, "z": -0.31, "rot_z": 180, "cut_z": 0.50, "hide": ["boots"]})

def _import(path):
    before = set(bpy.data.objects); bpy.ops.import_scene.gltf(filepath=path)
    return [o for o in bpy.data.objects if o not in before]

def seat_driver(root, path):
    """seated driver GLB, TORSO ONLY: every vertex below driver-local cut_z is deleted (no legs/feet through the floor)."""
    import bmesh
    objs = _import(path); sc().frame_set(1); bpy.context.view_layer.update(); dg = bpy.context.evaluated_depsgraph_get()
    for o in list(objs):
        if o.type != 'MESH': continue
        n = o.name.lower()
        if any(h in n for h in SEAT.get("hide", [])): o.hide_render = True; o.hide_viewport = True; continue
        if "helmet" in n or "visor" in n: continue
        oe = o.evaluated_get(dg); me = oe.to_mesh(); cut = {i for i, v in enumerate(me.vertices) if (oe.matrix_world @ v.co).z < SEAT["cut_z"]}; oe.to_mesh_clear()
        if cut:
            bm = bmesh.new(); bm.from_mesh(o.data); bm.verts.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[bm.verts[i] for i in cut if i < len(bm.verts)], context='VERTS'); bm.to_mesh(o.data); bm.free()
    drv = [o for o in objs if o.parent is None][0]
    drv.parent = root; drv.location = (SEAT["x"], SEAT["y"], SEAT["z"]); drv.rotation_mode = 'XYZ'; drv.rotation_euler = (0, 0, math.radians(SEAT.get("rot_z", 180)))
    return objs

def load_car(code, driver=True):
    c = CARS_CFG[code]; objs = _import(P(c["file"])); root = [o for o in objs if o.parent is None][0]
    root.name = f"car_{code}"; root.rotation_mode = 'XYZ'; root["code"] = code
    for o in objs:
        if HIDE and any(h in o.name.lower() for h in HIDE): o.hide_render = True; o.hide_viewport = True
        if o.animation_data: o.animation_data.action = None
    bpy.context.view_layer.update()
    tyres = [o for o in objs if o.type == 'MESH' and o.name.upper().startswith(TYRE.upper())]
    root["low"] = min((o.matrix_world @ v.co).z for o in tyres for v in o.data.vertices) if tyres else 0.0   # tyres sit ON the road
    if driver and c.get("driver"): seat_driver(root, P(c["driver"]))
    spins = [o for o in objs if o.name.split(".")[0] in SPIN]; steers = [o for o in objs if o.name.split(".")[0] in STEER]
    root["parts"] = [o.name for o in objs]
    return root, objs, spins, steers

CARS_LOADED = {}
def place(code, mats, f0=1, spin=True, driver=True):
    """keyframe a car from world matrices (origin on the road, nose +Y). Wheels roll with distance; fronts steer with yaw rate."""
    root, objs, spins, steers = load_car(code, driver); dist = 0.0; CARS_LOADED[code] = root
    for st in steers: st.rotation_mode = 'XYZ'
    for i, M in enumerate(mats):
        M = Matrix.Translation((0, 0, -root["low"])) @ M
        loc, rot, _ = M.decompose(); root.location = loc; root.rotation_euler = rot.to_euler('XYZ', root.rotation_euler); key(root, f0 + i)
        if i: dist += (M.translation - mats[i - 1].translation).length
        if spin:
            for sp in spins: sp.rotation_mode = 'XYZ'; sp.rotation_euler = (-dist / R_WHEEL, 0, 0); sp.keyframe_insert("rotation_euler", frame=f0 + i)
            j, k = min(i + 1, len(mats) - 1), max(i - 1, 0)
            dyaw = (mats[j].to_euler().z - mats[k].to_euler().z + math.pi) % (2 * math.pi) - math.pi; ds = (mats[j].translation - mats[k].translation).length
            ang = max(-0.3, min(0.3, math.atan(3.6 * dyaw / ds))) if ds > 0.05 else 0.0
            for st in steers: st.rotation_euler = (0, 0, ang); st.keyframe_insert("rotation_euler", frame=f0 + i)
    linear(root); [linear(sp) for sp in spins]
    return root

def road_mats(sd_list):
    """[(s, d)] along LINE -> world matrices; yaw from the trajectory (clamped to +-20 deg off the line), z from ground()."""
    pts = [LINE.pos(s, d) for s, d in sd_list]; zs = [ground(p) for p in pts]; out = []
    for i, p in enumerate(pts):
        j = min(i + 1, len(pts) - 1); k = max(i - 1, 0); dv = pts[j] - pts[k]; dv.z = 0
        T_ = LINE.tan(sd_list[i][0]); w = min(1.0, dv.length / 0.5)
        dv = (dv.normalized() * w + T_ * (1 - w)) if dv.length > 1e-6 else T_
        rel = max(-0.35, min(0.35, (math.atan2(dv.y, dv.x) - math.atan2(T_.y, T_.x) + math.pi) % (2 * math.pi) - math.pi))
        yaw = math.atan2(T_.y, T_.x) + rel - math.pi / 2
        out.append(Matrix.Translation((p.x, p.y, zs[i])) @ Euler((0, 0, yaw)).to_matrix().to_4x4())
    return out
def put(code, S_, D_, spin=True, driver=True): return place(code, road_mats(list(zip(S_, D_))), spin=spin, driver=driver)
def car_point(root, f, local): sc().frame_set(f); return root.matrix_world @ Vector(local)
def mid(a, b, f, z=0.6): return (car_point(a, f, (0, 0, z)) + car_point(b, f, (0, 0, z))) / 2

# ------------------------------------------------------------------ motion: speed trace from line curvature (lap-sim lite)
SP = CFG.get("speed", {})
def speed_map(vmax=SP.get("vmax", 91.0), alat=SP.get("alat", 36.0), brake=SP.get("brake", 38.0), acc=SP.get("acc", 11.0)):
    """m/s per line sample: corner limit sqrt(alat/k), then backward braking + forward acceleration passes."""
    k = np.abs(LINE.k); k = np.convolve(np.r_[k[-8:], k, k[:8]], np.ones(17) / 17, 'same')[8:-8]
    v = np.maximum(np.minimum(vmax, np.sqrt(alat / np.maximum(k, 1e-4))), 18.0); ds = np.maximum(np.gradient(LINE.s), 1e-3)
    for _ in range(3):
        for i in range(len(v) - 2, -1, -1): v[i] = min(v[i], math.sqrt(v[i + 1] ** 2 + 2 * brake * ds[i]))
        v[-1] = min(v[-1], math.sqrt(v[0] ** 2 + 2 * brake * ds[-1]))
        for i in range(1, len(v)): v[i] = min(v[i], math.sqrt(v[i - 1] ** 2 + 2 * acc * ds[i]))
        v[0] = min(v[0], math.sqrt(v[-1] ** 2 + 2 * acc * ds[0]))
    return v
VLINE = speed_map() if LINE else None
SPEED_MOD = []                  # [(s0, s1, factor)] e.g. a clipping / lift-and-coast zone; applied in vat()
def vat(s):
    i, f = LINE.idx(s % LAP); v = float(VLINE[i] * (1 - f) + VLINE[i + 1] * f)
    for a, b, k in SPEED_MOD:
        if a <= s % LAP <= b: v *= k
    return v
def run(s0, nframes, k=1.0):
    out, s = [], s0
    for _ in range(nframes + 1): out.append(s); s += vat(s) * k / FPS
    return np.array(out)
def interp(table, x): xs, ys = zip(*table); return float(np.interp(x, xs, ys))
def clamp_d(s, d, m=1.2): L, R = LINE.width(s % LAP); return max(-(R - m), min(L - m, d))
def smooth(a, k=9):
    if k < 2: return a
    pad = np.r_[[a[0]] * k, a, [a[-1]] * k]; return np.convolve(pad, np.ones(k) / k, 'same')[k:-k]
def dc(s_, x):
    """lateral offset x metres left of the TRACK CENTRE (racing lines hug one edge on straights; use this for side-by-side)."""
    L, R = LINE.width(s_ % LAP); return (L - R) / 2 + x
def CEN(x): return [(q, dc(q, x)) for q in np.arange(-LAP, 2 * LAP, 8.0)]

def train(s0, n, order, delays, lanes, k=1.0):
    """cars in order, car j delays[j] seconds behind the leader on the same speed trace (time gaps keep corners honest).
    lanes[j] = constant lateral offset or [(s, d)] table. -> {code: (S, D)}"""
    dmax = int(max(delays) * FPS) + 2; full = run(s0 - 2 * vat(s0) * max(delays) - 50, n + dmax * 3 + 200, k)
    i0 = int(np.searchsorted(full, s0)); out = {}
    for code, dl, ln in zip(order, delays, lanes):
        a = i0 - int(round(dl * FPS)); fr = dl * FPS - round(dl * FPS)
        S = full[a:a + n + 1] - fr * np.gradient(full)[a:a + n + 1]
        D = np.array([clamp_d(x, interp(ln, x) if isinstance(ln, list) else ln) for x in S]); out[code] = (S, smooth(D, 15))
    return out
def separate(tr, need_x=2.25, need_y=5.6):
    """no two cars inside each other's box: a follower alongside moves sideways away from the car ahead."""
    codes = list(tr)
    for _ in range(4):
        for j, cj in enumerate(codes):
            S, D = tr[cj]; D = D.copy()
            for ck in codes[:j]:
                Sk, Dk = tr[ck]; ov = np.abs(Sk - S) < need_y; gap = D - Dk; side = np.where(gap >= 0, 1.0, -1.0)
                D = D + np.where(ov & (np.abs(gap) < need_x), side * (need_x - np.abs(gap)), 0.0)
            tr[cj] = (S, smooth(np.array([clamp_d(a, b, 1.0) for a, b in zip(S, D)]), 7))
    return tr

# ------------------------------------------------------------------ cameras
def camera(name, lens=50, fstop=None):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.clip_start = 0.05; cd.clip_end = 6000; cd.sensor_width = 36
    o = bpy.data.objects.new(name, cd); sc().collection.objects.link(o); sc().camera = o
    if fstop: cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    return o
def cam_track(cam, n, eye_f, look_f, f0=1, focus_f=None, roll=0.0, lens_f=None):
    for i in range(n + 1):
        e, t = eye_f(i), look_f(i); look_at(cam, e, t, roll(i) if callable(roll) else roll); key(cam, f0 + i)
        if focus_f: cam.data.dof.focus_distance = focus_f(i) if callable(focus_f) else (t - e).length; cam.data.dof.keyframe_insert("focus_distance", frame=f0 + i)
        if lens_f: cam.data.lens = lens_f(i); cam.data.keyframe_insert("lens", frame=f0 + i)
    linear(cam)
def eye_at(s_, d_, h): p = LINE.pos(s_, d_); p.z = ground(p) + h; return p
def look_road(s_, d_=0.0, h=0.5): p = LINE.pos(s_, d_); p.z = ground(p) + h; return p

# ------------------------------------------------------------------ teaching overlays (in-scene, ignored by the QC rays)
def _strip(name, pts_l, pts_r, m):
    me = bpy.data.meshes.new(name); vs = []; fs = []
    for a, b in zip(pts_l, pts_r): vs += [a, b]
    for i in range(len(pts_l) - 1): fs.append((2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2))
    me.from_pydata(vs, [], fs); me.materials.append(m); o = bpy.data.objects.new(name, me); sc().collection.objects.link(o); return o
def line_ribbon(s0, s1, d=0.0, width=0.45, color=(0.1, 0.6, 1.0), lift=0.03, step=1.0, by_speed=False, name="teach_line"):
    """glowing racing-line ribbon on the asphalt from s0 to s1 (lateral offset d: number or [(s, d)]). by_speed = green fast -> red slow."""
    ss = np.arange(s0, s1, step); L_, R_ = [], []
    for s in ss:
        dd = interp(d, s) if isinstance(d, list) else d; c = LINE.pos(s, dd); n_ = LINE.lat(s) * (width / 2); z = ground(c) + lift
        L_.append(Vector((c.x + n_.x, c.y + n_.y, z))); R_.append(Vector((c.x - n_.x, c.y - n_.y, z)))
    o = _strip(name, L_, R_, mat(name + "_m", color, 0.4, emit=color, estr=3.0))
    if by_speed:                       # vertex colours from the speed trace
        vmax = max(vat(s) for s in ss); vmin = min(vat(s) for s in ss); ca = o.data.color_attributes.new("spd", 'FLOAT_COLOR', 'POINT')
        for i, s in enumerate(ss):
            k = (vat(s) - vmin) / max(1e-3, vmax - vmin); col = (1 - k, k, 0.1, 1)
            ca.data[2 * i].color = col; ca.data[2 * i + 1].color = col
        nt = o.active_material.node_tree; at = nt.nodes.new("ShaderNodeVertexColor"); at.layer_name = "spd"; b = nt.nodes["Principled BSDF"]
        nt.links.new(at.outputs[0], b.inputs["Base Color"]); nt.links.new(at.outputs[0], b.inputs["Emission Color"])
    return o
def zone(s0, s1, color=(1.0, 0.15, 0.1), alpha=0.45, name="teach_zone"):
    """translucent painted zone across the full track width (braking zone, clipping zone, DRS zone)."""
    ss = np.arange(s0, s1, 1.0); L_, R_ = [], []
    for s in ss:
        l, r = LINE.width(s); a = LINE.pos(s, l - 0.4); b = LINE.pos(s, -(r - 0.4))     # inset: an edge point may miss the road and drop to the verge
        c = LINE.pos(s, 0); zc = ground(c); a.z = ground(a, zc) + 0.04; b.z = ground(b, zc) + 0.04; L_.append(a); R_.append(b)
    m = mat(name + "_m", color, 0.5, emit=color, estr=1.5, alpha=alpha)
    return _strip(name, L_, R_, m)
def marker(s, d=0.0, h=1.2, color=(1, 0.5, 0), name="teach_marker"):
    """apex / turn-in / braking-point pole with a glowing cap."""
    p = LINE.pos(s, d); p.z = ground(p)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.08, depth=h, location=(p.x, p.y, p.z + h / 2)); o = bpy.context.object; o.name = name
    o.data.materials.append(mat(name + "_m", color, 0.4, emit=color, estr=4.0)); return o
def ghost(code, S_, D_, alpha=0.25, color=(0.3, 0.7, 1.0)):
    """transparent comparison car (other lap, other rules) on its own trace. Not checked for clipping."""
    root = put(code, S_, D_, driver=False); root.name = f"ghost_{code}"; m = mat("ghost_m", color, 0.2, emit=color, estr=0.6, alpha=alpha)
    for nm in root["parts"]:
        o = bpy.data.objects.get(nm)
        if o and o.type == 'MESH':
            o.name = "ghost_" + o.name; o.data.materials.clear(); o.data.materials.append(m)
    root.pop("parts", None); return root

# ------------------------------------------------------------------ shot registry
SHOTS_FN = {}
def shot(sid, static=False):
    def deco(fn): SHOTS_FN[sid] = (fn, static); return fn
    return deco
def shot_frames(sid):
    a, b = OV["shots"][str(sid)]; return int(round(b * FPS)) - int(round(a * FPS))

def export_tags(tags, cam, path):
    from bpy_extras.object_utils import world_to_camera_view
    S = sc(); data = {}
    for j, i in enumerate(range(S.frame_start, S.frame_end + 1), 1):
        S.frame_set(i); fr = []
        for code, r in tags.items():
            v = world_to_camera_view(S, cam, r.matrix_world @ Vector((0, 0, 1.25)))
            if 0 < v.x < 1 and 0 < v.y < 1 and v.z > 0: fr.append([code, round(v.x, 4), round(1 - v.y, 4), round(v.z, 2)])
        data[j] = fr
    json.dump(data, open(path, "w"))

# ------------------------------------------------------------------ QC gates
def qc(tags, cam):
    """CLIPCHECK cars overlapping | CAMCHECK scenery between camera and a car | EYECHECK camera under the road |
    FLYCHECK camera path passes THROUGH scenery (bridges, gantries, signs) or skims within 0.6 m of it."""
    S = sc(); res = {}
    roots = [o for o in bpy.data.objects if "parts" in o.keys()]; worst = None
    if len(roots) > 1:
        for f in range(S.frame_start, S.frame_end + 1):
            S.frame_set(f); Ms = [(r_.get("code", r_.name), r_.matrix_world.copy()) for r_ in roots]
            for a_ in range(len(Ms)):
                inv = Ms[a_][1].inverted()
                for b_ in range(a_ + 1, len(Ms)):
                    p_ = inv @ Ms[b_][1].translation
                    if abs(p_.x) < 1.95 and abs(p_.y) < 5.3: worst = (f, Ms[a_][0], Ms[b_][0]); break
                if worst: break
            if worst: break
    res["CLIPCHECK"] = worst
    bad = []
    for f in range(S.frame_start, S.frame_end + 1, 2):
        S.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); ce = cam.matrix_world.translation
        for code_, r_ in tags.items():
            d_ = r_.matrix_world @ Vector((0, 0, 0.5)) - ce; o_, rem = ce.copy(), d_.length - 3.0
            while rem > 0.1:
                hit, loc, nrm, idx, ob, mt = S.ray_cast(dg, o_, d_.normalized(), distance=rem)
                if not hit: break
                if scenery(ob): bad.append((f, code_, ob.name)); break
                rem -= (loc - o_).length + 0.02; o_ = loc + d_.normalized() * 0.02
    res["CAMCHECK"] = bad
    under = []
    for f in range(S.frame_start, S.frame_end + 1, 3):
        S.frame_set(f); ce = cam.matrix_world.translation
        if ce.z < below(ce) + 0.25: under.append(f)
    res["EYECHECK"] = under
    fly = []; S.frame_set(S.frame_start); prev = cam.matrix_world.translation.copy()
    dirs = [Vector(v) for v in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0), (0, 0, 1), (0, 0, -1))]
    for f in range(S.frame_start + 1, S.frame_end + 1):
        S.frame_set(f); dg = bpy.context.evaluated_depsgraph_get(); ce = cam.matrix_world.translation.copy(); mv = ce - prev
        if mv.length > 1e-4:
            hit, loc, nrm, idx, ob, mt = S.ray_cast(dg, prev, mv.normalized(), distance=mv.length + 0.3)
            if hit and scenery(ob): fly.append((f, ob.name, "through"))
        for dv in dirs:
            if dv.z < 0: continue                         # the road under a low camera is fine (EYECHECK covers it)
            hit, loc, nrm, idx, ob, mt = S.ray_cast(dg, ce, dv, distance=0.6)
            if hit and scenery(ob): fly.append((f, ob.name, "skim")); break
        prev = ce
    res["FLYCHECK"] = fly
    for k_, v_ in res.items():
        print(k_, ("FAIL %s" % (v_ if k_ == "CLIPCHECK" else f"{len(v_)} frames, first {v_[:3]}")) if v_ else "PASS", flush=True)
    return res

def check_still(sid, code):
    """97 = visor / front 3/4 close-up, 98 = side view at wheel height (ride height, floating?), 99 = cockpit from behind-above (one helmet, nothing poking through)."""
    s0 = LINE.s[len(LINE.s) // 5]; M = road_mats([(s0, 0.0)] * 4)[0]; place(code, [M] * 4, spin=False)
    cam = camera("cam", 35)
    if sid == 98: cam.data.lens = 28; cam_track(cam, 3, lambda i: M @ Vector((-6.5, 0, 0.25)), lambda i: M @ Vector((0, 0, 0.25)))
    elif sid == 99: cam_track(cam, 3, lambda i: M @ Vector((0.9, -2.2, 1.9)), lambda i: M @ Vector((0, 0.3, 0.75)))
    else: cam.data.lens = 60; cam_track(cam, 3, lambda i: M @ Vector((-0.9, 1.4, 1.1)), lambda i: M @ Vector((0, 0.3, 0.8)))

def probe(spec):
    v = [float(x) for x in spec.split(",")]; s, d, hgt, lens = v[:4]; cam = camera("cam", lens); p = LINE.pos(s, d); p.z = ground(p)
    if len(v) > 4: q = LINE.pos(v[4], v[5]); q.z = ground(q) + 0.5; look_at(cam, p + Vector((0, 0, hgt)), q)
    else: look_at(cam, p + Vector((0, 0, hgt)) - LINE.tan(s) * 0.01, p)

def inventory():
    import collections
    pre = collections.Counter(); mats = collections.Counter()
    for o in bpy.data.objects:
        if o.type != 'MESH': continue
        pre[''.join(c for c in o.name.split('.')[0] if not c.isdigit())[:18]] += 1
        for m in o.data.materials:
            if m: mats[m.name.split('.')[0]] += len(o.data.polygons)
    print("PREFIX", pre.most_common(80), flush=True); print("MATS", mats.most_common(90), flush=True)

# ------------------------------------------------------------------ CLI
def _prep():
    gpu(); TRACKSET.update(o.name for o in bpy.data.objects if o.type == 'MESH'); cleanup()

def main():
    A = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not A: print(__doc__); return
    S = sc()
    if A[0] == "base": build_base()
    elif A[0] == "inventory": inventory()
    elif A[0] == "shot":
        _prep(); sid = int(A[1]); mode = A[2] if len(A) > 2 else "still"; fn, static = SHOTS_FN[sid]
        n = shot_frames(sid); S.frame_start, S.frame_end = 1, n; t0 = time.time(); tags = fn(n) or {}; cam = S.camera
        print(f"BUILT S{sid} n={n} in {time.time()-t0:.1f}s", flush=True)
        res = qc(tags, cam); look()
        if os.environ.get("QSPP"): S.cycles.samples = int(os.environ["QSPP"])
        if os.environ.get("QRES"): S.render.resolution_percentage = int(float(os.environ["QRES"]) * 100)
        if mode == "still":
            fr = (int(A[3]) if len(A) > 3 else max(1, n // 2)); S.frame_set(fr)
            S.render.filepath = os.path.join(STILLS, f"S{sid:02d}_{fr:03d}.png"); bpy.ops.render.render(write_still=True); print(f"STILL S{sid} f{fr}", flush=True)
            if len(A) > 4 and A[4] == "save": bpy.ops.wm.save_as_mainfile(filepath=os.path.join(BUILD, f"S{sid:02d}.blend"))
        else:
            if any(res[k] for k in res if k != "CAMCHECK") and not os.environ.get("QFORCE"):
                raise SystemExit("QC FAIL: fix the shot (or set QFORCE=1 after reviewing stills of every failing frame)")
            S.frame_step = int(os.environ.get("QSTEP", "1"))
            d = os.path.abspath(os.environ["QOUT"]) if os.environ.get("QOUT") else os.path.join(RENDER, f"S{sid:02d}"); os.makedirs(d, exist_ok=True)
            export_tags(tags, cam, os.path.join(d, "tags.json")); S.render.filepath = d + "/"; t = time.time()
            bpy.ops.render.render(animation=True); print(f"ANIM S{sid} {n} frames {time.time()-t:.1f}s", flush=True)
    elif A[0] == "check":
        _prep(); sid = int(A[1]); code = A[2]; S.frame_start, S.frame_end = 1, 3; check_still(sid, code); S.frame_set(2); look()
        S.render.use_motion_blur = False; S.render.resolution_percentage = 50; S.cycles.samples = 48
        S.render.filepath = os.path.join(STILLS, f"check_{sid}_{code}.png"); bpy.ops.render.render(write_still=True); print("CHECK", sid, code, flush=True)
    elif A[0] == "probe":
        _prep(); S.render.resolution_percentage = 50; S.cycles.samples = 32; look(); probe(A[1])
        S.render.filepath = os.path.join(STILLS, f"probe_{A[2]}.png"); bpy.ops.render.render(write_still=True); print("PROBE", A[2], flush=True)
