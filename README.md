# racing-academy-blender

A Claude skill for photoreal motorsport explainer videos made in Blender with Python: study 5 reference
videos -> measured style bible -> researched script -> voice -> shots on a real racing line -> automatic QC
gates -> fast AI-assisted render -> teaching graphics -> cinematic score -> final video, thumbnail, chapters,
captions.

Install: copy this folder to `~/.claude/skills/racing-academy-blender/`, then follow `docs/setup.md`.
Use: ask Claude for "a racing academy video about ..." (it reads `SKILL.md`).

| Folder | What |
|---|---|
| `SKILL.md` | the workflow Claude follows (incl. the fast render trick) |
| `STYLE_BIBLE_TEMPLATE.md` | default look, teaching grammar, structure, sound |
| `docs/` | setup, QC gates |
| `project_template/` | example project: config, 5 teaching shots, graphics, sound |
| `scripts/study` | reference-video study + style draft |
| `scripts/blender` | `kit.py` (scene, motion, cameras, overlays, QC, CLI), `line_tools.py` |
| `scripts/render` | `render_shots.py` + `fast_post.py` (half-res + RIFE + Real-ESRGAN) |
| `scripts/graphics` | `overlay.py` (chapters, callouts, terms, charts, bars, panels, tags, captions) |
| `scripts/audio` | `cine.py` score, `f1_engine.py` synth, `sound_mix.py` |
| `scripts/voice` | Kokoro / Fish TTS, faster-whisper word timings |
| `scripts/qa`, `scripts/deliver` | video QA, finish (mux, chapters, srt), thumbnail |

Use only footage, models and voices you have the rights to.
