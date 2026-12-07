"""Example shot script (Racing Academy explainer). One function per shot; n = frames in the shot (from overlay.json).
Return {code: car_root} for every car that should get a floating tag AND be checked by CAMCHECK.

Run (RA_KIT = <skill>/scripts/blender):
  blender -b -P shots.py -- base
  blender -b blender/base.blend -P shots.py -- shot 2 still          # look + QC lines, writes stills/S02_###.png
  python <skill>/scripts/render/render_shots.py . 1 2 3 4 5         # fast render of all shots
s values are metres along the racing line (line.json); find good spots with `probe` stills first.
"""
import os, sys
sys.path.insert(0, os.environ.get("RA_KIT", os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts", "blender")))
from kit import *

STRAIGHT = 300.0      # metres along the line where the main straight starts (set from probes)
BRAKE = 820.0         # braking point for turn 1

@shot(1)
def hook(n):
    """HOOK: one car at full speed, low 3/4 chase, long-ish lens. Show the subject in frame 1."""
    tr = train(STRAIGHT + 100, n, ["A"], [0], [0.0]); R = {"A": put("A", *tr["A"])}
    cam = camera("cam", 50)
    cam_track(cam, n, lambda i: car_point(R["A"], 1 + i, (-2.4, -7.0, 1.0)), lambda i: car_point(R["A"], 1 + i, (-0.3, 1.0, 0.6)))
    return R

@shot(2)
def drone_line(n):
    """WHERE: high drone over the straight + glowing racing line coloured by speed (green fast, red slow)."""
    line_ribbon(STRAIGHT, BRAKE + 150, d=0.0, by_speed=True)
    tr = train(STRAIGHT + 60, n, ["A"], [0], [0.0]); R = {"A": put("A", *tr["A"])}
    cam = camera("cam", 35)
    cam_track(cam, n, lambda i: car_point(R["A"], 1 + i, (6.0, -22.0, 16.0)), lambda i: car_point(R["A"], 1 + i, (0, 25, 0)))
    return R

@shot(3)
def clipping_zone(n):
    """MECHANISM: the clipping zone painted on the road; the car visibly bleeds speed through it (SPEED_MOD)."""
    zone(BRAKE - 260, BRAKE - 40, color=(1.0, 0.15, 0.1), alpha=0.35, name="teach_clip")
    SPEED_MOD.append((BRAKE - 260, BRAKE - 40, 0.86))        # 14 % slower through the zone: a visual explainer, not a sim
    tr = train(BRAKE - 330, n, ["A"], [0], [0.0]); R = {"A": put("A", *tr["A"])}
    c0 = look_road(BRAKE - 150, 0, 0); cam = camera("cam", 28)
    cam_track(cam, n, lambda i: c0 + Vector((0, 0, 60)), lambda i: c0 + Vector((0, 0.01, 0)))   # top-down: the zone reads as a map
    return R

@shot(4)
def ghost_compare(n):
    """BEFORE vs AFTER: solid car on the old trace, translucent ghost on the new one, side by side from behind."""
    SPEED_MOD.append((BRAKE - 260, BRAKE - 40, 0.86))
    old = train(BRAKE - 300, n, ["A"], [0], [dc(BRAKE, -1.6)])
    SPEED_MOD.clear()
    new = train(BRAKE - 300, n, ["B"], [0], [dc(BRAKE, 1.6)])
    R = {"A": put("A", *old["A"])}; ghost("B", *new["B"])
    cam = camera("cam", 40)
    cam_track(cam, n, lambda i: car_point(R["A"], 1 + i, (1.6, -11.0, 2.4)), lambda i: car_point(R["A"], 1 + i, (1.6, 20, 0.3)))
    return R

@shot(5)
def braking_markers(n):
    """TECHNIQUE: braking-point and apex markers, two cars into the corner, broadcast long lens from the outside."""
    marker(BRAKE, dc(BRAKE, 0), name="teach_brake"); marker(BRAKE + 120, -3.0, color=(0.2, 0.8, 1.0), name="teach_apex")
    tr = separate(train(BRAKE - 200, n, ["A", "B"], [0, 0.45], [0.0, 0.4])); R = {c: put(c, *tr[c]) for c in tr}
    e = eye_at(BRAKE + 40, -18.0, 3.0); cam = camera("cam", 135)
    cam_track(cam, n, lambda i: e, lambda i: mid(R["A"], R["B"], 1 + i, 0.4))
    return R

if __name__ == "__main__":
    main()
