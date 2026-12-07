# Style bible (template): Racing Academy explainer, photoreal Blender

Defaults below are a proven starting point. Step 1 of the skill replaces the numbers with the ones measured from
the user's 5 reference videos (`study.py` -> `STYLE_DRAFT.md`) and fills the [LOOK] items from their sheets.

## 1. Format
| | Long-form | Short |
|---|---|---|
| Size / fps | 1920x1080 (or 3840x2160) / 30 | 1080x1920 or 1440x2560 / 30 |
| Length | 8-12 min | 45-75 s |
| Words per minute | 140-160 | 220-260 |
| Average shot | 3-6 s (holds to 10 s under a chart) | 2-4 s |
| Chapters | 3-5 (+ YouTube chapter list) | 2-3 cards |
| Callouts / charts | 1 per 30-60 s | 4-6 total |

## 2. Look
- Photoreal game-engine realism: PBR cars, the track's own textures, sun 30-50° (day) or floodlight rigs (night).
- Natural, slightly desaturated grade: AgX, Medium High Contrast, exposure about -0.25, sky strength about 0.16.
- Motion blur on (shutter 0.5) on every moving shot. Light vignette, no stylised filters.
- Lenses: broadcast 85-300 mm low from the outside of corners; chase 28-50 mm; onboard/T-cam 24-35 mm
  over the shoulder; drone 30-40 mm high behind; macro 50-100 mm at f/2-4 on the part being explained.

## 3. Teaching grammar (the "academy" part)
- **Show, then explain, then show again**: the phenomenon in a broadcast shot -> the mechanism (diagram, chart,
  zone on the road, slow motion) -> the same shot again with the overlay switched on.
- **In-scene overlays** (Blender, they sit on the track): racing-line ribbon coloured by speed (green fast,
  red slow), translucent zones (braking, clipping, DRS) across the full width, braking-point and apex poles,
  ghost car (translucent, cool blue) for before/after or two techniques side by side.
- **2D graphics** (overlay.py, flat, crisp, never 3D text):
  1. Chapter card top-left: accent number + caps title + a thin rule.
  2. Callout: huge number + small unit, rule, caps label, grey sub-label. Accent colour for the key number.
  3. Term card (lower third, accent-2 bar): jargon defined in one line the first time it is spoken.
  4. Charts: speed traces / energy / deltas revealed left to right in sync with the voice, event marks labelled.
  5. Bars: before vs after values growing to size (bad = red, good = green).
  6. Panels: small tables (rule values, standings), rows sliding in on their words.
  7. Tags: 3-letter code + team over each car in wide shots.
  8. Captions: 1-4 words, bold white caps, no box, soft shadow (86 % down on 16:9, 64 % on 9:16).
- Colour roles: accent orange-red (#ff5c2a) = the key number; accent-2 blue (#2896ff) = definitions/diagrams;
  red = bad/before; green = good/after; white text; grey sub-text; panels deep navy 80 % opacity.

## 4. Narration
- Calm, clear, British or neutral English; short declaratives; one idea per sentence.
- Hook = the strange picture or the result ("These cars are flat out... and slowing down."), then why it matters.
- Signpost the chapters; explain the mechanism in plain words with one analogy; numbers spoken as people say them.
- End on the answer in one line, then a one-line recap of what the viewer learnt.

## 5. Structure (long-form)
1. Cold open 10-20 s: the phenomenon on screen, the question.
2. Chapter 1, the problem (evidence: data, on-screen comparison).
3. Chapter 2, the mechanism (diagram, chart, zone, slow motion).
4. Chapter 3, the change or the technique (before/after ghost, bars).
5. Chapter 4, the result (back to the opening shot, now understood).
6. Recap line + outro (no long sign-off).

## 6. Sound
- Voice on top; music 13 LU under, SFX 12 LU under; -14 LUFS integrated, true peak <= -1.2 dBTP.
- Cinematic score: drone/pad for context, pulse for build, percussion for the action, tension bed under the
  mechanism, braam on each chapter, riser into each reveal. Synthesised engines, wind, crowd.

## 7. [LOOK] from the references (fill in from the study)
- Shot-type mix:
- Graphics differences from the defaults:
- Pacing numbers (cuts/min, shot-length p10/median/p90):
- Grade numbers (luma, contrast, saturation):
- Narration numbers (wpm, sentence length):
