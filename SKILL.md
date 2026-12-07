---
name: racing-academy-blender
description: Make "racing academy" style motorsport explainer videos (long-form 16:9 or 9:16 shorts) in photoreal Blender (Cycles) driven by Python, timed to a narration, with teaching overlays (racing-line ribbons, braking/clipping zones, apex markers, ghost cars), flat 2D data graphics (speed-trace charts, comparison bars, term cards, chapter cards, callouts), automatic QC gates, a fast AI-assisted render path, a procedural cinematic score and a full deliverables set. Starts by studying 5 reference videos the user supplies and writing a measured style bible. Use when the user asks for a racing explainer, racing academy video, motorsport tech/rules breakdown, racing-line or braking tutorial in 3D, or "a Blender racing video".
---

# Racing Academy explainer videos (Blender + Python)

SKILL = the folder this file is in. Code: `SKILL/scripts/`, example project: `SKILL/project_template/`,
style defaults: `SKILL/STYLE_BIBLE_TEMPLATE.md`, gates: `SKILL/docs/qc_gates.md`, install: `SKILL/docs/setup.md`.

A video is a project folder (copy `project_template/`): `project.json` (resolution, track, cars, line, light),
`shots.py` (one function per shot), `overlay.json` (shot timing + graphics), `sound.json` (score + SFX),
`script.txt` -> `voice.wav` + `words.json`. Everything is timed to `words.json`.

## House rules (always)
- **One Blender at a time.** Never start a second render while one runs (same GPU = both crawl or crash).
- **Every number on screen is a researched fact** with a source listed at the top of `SCRIPT.md`. Hedge what you
  cannot confirm ("by the end of the season" instead of a race you have no report for).
- **Footage and assets must be licensed for the user's use.** Build everything in Blender, or use clips/models the
  user owns or licenses. Never download broadcast footage from piracy sites and never blur or crop logos or
  watermarks to dodge copyright detection. Ripping models or audio out of games usually breaks their licence:
  only use what the user has the rights to.
- **Respectful likenesses:** real people are shown in helmets / race suits, neutral; no caricature features,
  no blackface tropes (never red lips on a dark-skinned face), no voice clones of real people without consent.
- **Captions on** (burned-in for shorts; `captions.srt` always delivered for long-form).
- Save after every step; the user approves the script before any voice or render work.

## Pipeline

### 0. Setup (once per machine)
Follow `docs/setup.md`: Blender 4.2+ (Cycles GPU), Python 3.10+ with numpy/scipy/Pillow, ffmpeg,
rife-ncnn-vulkan + realesrgan-ncnn-vulkan (for the fast render), faster-whisper, a TTS (Kokoro local or
Fish Audio with the user's own key). Set `RA_KIT=SKILL/scripts/blender`, `RA_BLENDER`, `RA_RIFE`, `RA_ESRGAN`.

### 1. Study 5 reference videos -> style bible
Ask the user for **5 videos** whose style the channel should follow (their own uploads, or videos they want to
match). Put them in `<refs>/vids/`, then:
```
python SKILL/scripts/study/study.py <refs>
```
It writes contact sheets (overview + 1 frame/s per minute), 6 full stills per video, transcripts, and
`measure/summary.json` + `STYLE_DRAFT.md` with the measured numbers: cuts/min, shot-length percentiles,
hold-vs-move share, grade (luma, contrast, saturation, hues), loudness, speech rate, sentence length, hook shapes.
Then **look at every sheet** and fill the [LOOK] section (shot types and their share, lenses, graphics grammar,
teaching devices, transitions, captions, music role, structure). Merge it into `STYLE_BIBLE_TEMPLATE.md` ->
`<project>/STYLE_BIBLE.md`. Numbers beat adjectives. Learn the craft only: never copy their script lines,
shots, branding, watermark, music or channel name. Show the user the style bible before scripting.

### 2. Topic, research, script (stop for approval)
- One question the video answers ("Why did super clipping vanish by the end of 2026?").
- Research with sources; collect every number (each becomes a callout, chart or bar).
- Long-form (8-12 min, ~140-160 words/min): cold-open hook (result or the strange picture, no intro), "what you
  will learn" in one line, 3-5 chapters (problem -> mechanism -> evidence -> fix/technique -> what it means),
  a 1-line recap, short outro. Shorts (45-75 s): hook, 2-3 chapters, payoff on the last word.
- Explain one idea per shot. Every jargon term gets a term card the first time it is spoken.
- Write `SCRIPT.md` (sources + script with shot notes) and `script.txt` (narration only, numbers as spoken).
- **Stop and let the user approve the script.**

### 3. Voice + word timings
```
python SKILL/scripts/voice/tts_kokoro.py script.txt voice.wav --voice bm_george --lang b     (local, free)
python SKILL/scripts/voice/tts_fish.py <project>                                              (FISH_API_KEY + FISH_VOICE_ID)
python SKILL/scripts/voice/words.py voice.wav words.json --script script.txt
```
Hand-check names and number words; regenerate a whole chunk for a mispronounced name (never splice words).
Let the user hear `voice.wav` before building shots: the picture is cut to it.

### 4. Shot plan -> overlay.json
- `shots`: {id: [t0, t1]} on word boundaries from words.json. Long-form average 3-6 s per shot, holds up to
  10 s while a chart or panel animates; shorts 2-4 s. A new picture for every new idea.
- Graphics (see `project_template/overlay.json`): `chapters`, `callouts` (big number + label), `terms`
  (lower-third definitions), `charts` (speed traces, energy, deltas, revealed left->right), `bars`
  (before/after), `panels` (tables), `teams` (tag colours), `capfix` (caption spellings), `theme`.
- Driver/car tags come automatically from Blender (`tags.json`) in every shot with 2+ cars (`no_tags` to skip).

### 5. Scene: track, line, cars
- Track: user-supplied GLB/FBX/.blend in `project.json track.files`. `blender -b -P shots.py -- base`, then
  `-- inventory` to find helper meshes (collision, LODs, markers) for `track.hide_prefixes`.
- Racing line (`line.json`): draw a closed curve over the track in Blender and run
  `line_tools.py -- curve <Curve> line.json` (edges measured on the road material), or `line_tools.py csv`.
- Cars: GLB, nose +Y, origin at ground, wheel empties for spin/steer (names in `car_kit`). Drivers: seated GLB,
  **torso only** (the kit deletes everything below `seat.cut_z`: no legs or feet through the floor).
- Look-dev with `probe` stills ("s,d,height,lens[,target_s,target_d]") to pick camera spots before writing shots.

### 6. Shots (`shots.py`, see the template)
Motion: `train()` puts cars on one curvature-based speed trace with time gaps (corners stay honest);
`separate()` stops overlaps; `dc(s, x)` = offset from the track CENTRE (lines hug one edge on straights);
`SPEED_MOD` slows a stretch (clipping / lift-and-coast explainer). Cameras: `cam_track(eye_fn, look_fn)` with
`car_point()` / `eye_at()` / `look_road()`; broadcast 85-300 mm, chase 28-50 mm, onboard 24-35 mm, drone 30-40 mm.
Teaching overlays (in-scene, ignored by QC): `line_ribbon(by_speed=True)`, `zone()`, `marker()`, `ghost()`.

### 7. QC gates (every shot, before every render) — see `docs/qc_gates.md`
`shot <id> still` prints CLIPCHECK / CAMCHECK / EYECHECK / FLYCHECK. **anim refuses to render unless
CLIP/EYE/FLY pass**; CAMCHECK fails must be fixed or every flagged frame reviewed as a still. Also: check
stills 97/98/99 per car model (visor close-up, ride height side view, cockpit = one driver, nothing poking through)
and a mid-shot still of every shot. Look for: cars floating or sinking, feet/legs visible, camera inside or
skimming scenery, a sign or barrier covering the subject, wrong team colours, likeness problems.

### 8. Render — THE FAST RENDER TRICK (use it by default)
```
python SKILL/scripts/render/render_shots.py <project> 1 2 3 ... [--no-interp 4,9] [--native]
```
Native Cycles at 1920x1080 / 128 spp costs ~10-30 s a frame; a 10-minute video is ~18,000 frames. The fast
path renders 4x fewer pixels, ~2.7x fewer samples and (on calm shots) half the frames, and lets two AI models fill the gap:
1. **Half resolution** (`QRES=0.5` -> 960x540): 4x fewer pixels.
2. **48 samples + OptiX/OIDN denoiser** instead of 128: ~2.7x fewer samples; the denoiser cleans the noise.
3. **Every second frame only** (`QSTEP=2`) on calm shots, then **RIFE** (rife-ncnn-vulkan, model rife-v4.6)
   synthesises the in-betweens: 2x fewer renders. Rendered frame k lands exactly on output 2k-1, so timing and
   tag positions stay exact. Skip RIFE (`--no-interp`) on whip pans, fast fly-bys of near objects, wheel/close
   macro shots and crashes: it smears them.
4. **Real-ESRGAN x2** (realesrgan-ncnn-vulkan, model `realesr-animevideov3`) upscales 960x540 -> 1920x1080. That
   model keeps clean CG edges and is far faster than x4plus. Final LANCZOS fit to the exact project size.
5. Persistent data + simplify (texture limit 2048), motion blur shutter 0.5, adaptive sampling threshold 0.1.
Measured on an RTX 3070 with full-detail cars on a full circuit: ~3 s per final 1440x2560 frame; native is several times slower. Use `--native` only for the thumbnail
frame and hero macro shots. Check the first rendered shot at 100 % before letting the rest run.

### 9. Graphics, sound, finish
```
python SKILL/scripts/graphics/overlay.py <project>          -> comp/
python SKILL/scripts/audio/sound_mix.py <project>           -> mix.wav (-14 LUFS, TP <= -1.2 dBTP)
python SKILL/scripts/deliver/finish.py <project>            -> final.mp4, preview.mp4, chapters.txt, captions.srt
python SKILL/scripts/qa/video_qa.py final.mp4 qa/           -> report.md + contact sheets
python SKILL/scripts/deliver/thumbnail.py <frame.png> thumbnail.jpg --lines "WHY IT|VANISHED" --arrow x0,y0,x1,y1
```
Score: `cine.py` (procedural cinematic: drone/pulse/percussion levels, braams on chapters, risers into reveals,
tension bed under the mechanism), ducked 3 dB under the voice, music 13 LU and SFX 12 LU under the voice.
Engines are synthesised (`f1_engine.py`: v6h hybrid, v8, v10, v12). QA: no black/frozen/flash frames, loudness on
target, every shot looked at in the contact sheets, captions spelled right.

### 10. Deliverables
`final.mp4` (+ `preview.mp4`), `thumbnail.jpg` (hook text + red arrow), `chapters.txt` (paste into the
description), `captions.srt`, `social media captions.txt` (YouTube title + description with chapters and
sources; Instagram/shorts caption + hashtags), `SCRIPT.md` with sources.
