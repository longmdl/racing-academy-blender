# QC gates

Every `shot <id> still|anim` run prints four automatic checks. `anim` refuses to render while CLIPCHECK,
EYECHECK or FLYCHECK fail (override with `QFORCE=1` only after looking at stills of every flagged frame).

| Gate | What it catches | Typical fix |
|---|---|---|
| CLIPCHECK | two cars' boxes overlap (1.95 m x 5.3 m) on any frame | `separate()`, larger time gap, other lanes via `dc()` |
| CAMCHECK | scenery between the camera and a tagged car (rays every 2nd frame) | move the camera to the open side; lower/raise it; shorter lens closer in |
| EYECHECK | camera below the road surface / inside the ground | raise the eye; check `ground()` picked the right deck on multi-level tracks |
| FLYCHECK | camera path passes THROUGH scenery or skims within 0.6 m of it (bridges, gantries, signs, trees) | raise the camera above the structure or route it beside it |

Objects named `ghost*`, `groove*`, `teach*` are ignored (overlays, ghost cars, decals).

## Manual checks (stills)
- `check 97 <code>`: visor / front 3/4 close-up: one helmet, visor glossy, nothing poking through the halo.
- `check 98 <code>`: side view at wheel height: tyres touching the road (no float, no sinking).
- `check 99 <code>`: cockpit from behind-above: one driver, torso only, no boots/legs through the floor.
- One mid-shot still of every shot at 25-50 % size before the anim render; first rendered shot at 100 %.
- Look for: wrong livery/number for the era, low-detail models in close-ups, flicker in alpha cards (trees,
  fences: raise transparent bounces), floating signs, empty grandstands in hero shots, likeness problems.

## Known traps
- Multi-level tracks (tunnels under, bridges over): `ground()` keeps the surface nearest the line height; never
  snap cars to the highest hit.
- Racing lines hug one edge on straights: side-by-side lanes must be measured from the centre (`dc`/`CEN`).
- Low drone/helicopter shots at 5-10 m fly into bridges and gantries: FLYCHECK catches it; CAMCHECK does not.
- A sign crossing the car for 1-3 frames in a long-lens shot reads as natural; a blocked span of 10+ frames does not.
