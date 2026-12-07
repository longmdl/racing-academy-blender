"""Render shots one after another (ONE Blender at a time: two Blenders on one GPU thrash VRAM and both crawl).

python render_shots.py <project_dir> <ids...> [--native] [--no-interp 3,7,9]

Fast mode (default): Cycles at half size, 48 spp -> (RIFE in-betweens for shots not in --no-interp, rendering every
2nd frame) -> Real-ESRGAN x2 -> render/S##/0001..n.png at full size. About 3-4x faster than native.
  Use --no-interp for shots with fast camera moves past near objects, wheel close-ups, crashes (RIFE smears them).
--native: full-size Cycles at the project's samples, no AI post (hero shots, thumbnails).
Blender path: RA_BLENDER env or 'blender' on PATH. The shot script: project.json "shots_script" (default shots.py).
Each shot's QC lines are echoed; a shot whose QC fails is skipped (kit.py refuses to render it) and listed at the end.
"""
import json, os, subprocess, sys, time, shutil

proj = os.path.abspath(sys.argv[1]); args = sys.argv[2:]
native = "--native" in args
noint = set()
if "--no-interp" in args: noint = {int(x) for x in args[args.index("--no-interp") + 1].split(",") if x}
ids = [int(x) for x in args if x.isdigit()]
cfg = json.load(open(os.path.join(proj, "project.json"), encoding="utf8"))
ov = json.load(open(os.path.join(proj, "overlay.json"), encoding="utf8"))
BL = os.environ.get("RA_BLENDER", "blender"); fps = int(cfg.get("fps", 30)); W, H = cfg.get("resolution", [1920, 1080])
script = os.path.join(proj, cfg.get("shots_script", "shots.py")); base = os.path.join(proj, "blender", "base.blend")
post = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fast_post.py")
env = dict(os.environ, RA_PROJECT=proj, RA_KIT=os.environ.get("RA_KIT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "blender")))
failed = []
for i in ids:
    sid = f"S{i:02d}"; a, b = ov["shots"][str(i)]; n = round(b * fps) - round(a * fps); t0 = time.time()
    out = os.path.join(proj, "render", sid); raw = os.path.join(proj, "render_raw", sid)
    e = dict(env)
    if native:
        e.update(QOUT=out)
    else:
        step = 1 if i in noint else 2; e.update(QRES="0.5", QSPP="48", QSTEP=str(step), QOUT=raw); shutil.rmtree(raw, ignore_errors=True)
    p = subprocess.run([BL, "-b", base, "-P", script, "--", "shot", str(i), "anim"], env=e, capture_output=True, text=True)
    for line in p.stdout.splitlines():
        if line.startswith(("BUILT", "CLIPCHECK", "CAMCHECK", "EYECHECK", "FLYCHECK", "ANIM", "QC FAIL")) or "Error" in line or "Traceback" in line: print(line, flush=True)
    if "ANIM" not in p.stdout:
        print(p.stderr[-1500:]); failed.append(i); print(f"SHOT {i} FAILED", flush=True); continue
    if not native:
        cmd = [sys.executable, post, raw, out, str(n), "--size", f"{W}x{H}"] + ([] if i in noint else ["--interp"])
        subprocess.run(cmd, check=True); shutil.copy(os.path.join(raw, "tags.json"), out)
    got = len([f for f in os.listdir(out) if f.endswith(".png")])
    print(f"SHOT {i} done in {time.time() - t0:.0f}s ({got}/{n} frames)", flush=True)
print("ALL_RENDERS_DONE", "failed:", failed)
