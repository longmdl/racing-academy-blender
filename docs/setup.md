# Setup

## Install
1. **Blender 4.2+** (Cycles). GPU: NVIDIA (OptiX/CUDA), AMD (HIP), Apple (Metal) or Intel (oneAPI); the kit picks
   the first that works. 8 GB+ VRAM recommended for full-detail cars + tracks.
2. **Python 3.10+**: `pip install numpy scipy pillow requests`
3. **ffmpeg + ffprobe** on PATH.
4. **Fast render tools** (free, portable, Vulkan):
   - rife-ncnn-vulkan: https://github.com/nihui/rife-ncnn-vulkan/releases (keep the `rife-v4.6` model folder next to the exe)
   - realesrgan-ncnn-vulkan: https://github.com/xinntao/Real-ESRGAN/releases (ncnn-vulkan build, includes `realesr-animevideov3`)
5. **Voice timings**: `pip install faster-whisper` (CPU is fine).
6. **TTS**, one of:
   - Kokoro (local, free): `pip install kokoro soundfile` (+ espeak-ng for some voices)
   - Fish Audio (cloud): your own API key and a voice model you have the rights to.

## Environment variables
| Variable | Meaning |
|---|---|
| `RA_KIT` | `<skill>/scripts/blender` (shots.py imports `kit` from here) |
| `RA_BLENDER` | path to the blender executable |
| `RA_RIFE` | path to rife-ncnn-vulkan executable |
| `RA_ESRGAN` | path to realesrgan-ncnn-vulkan executable |
| `FISH_API_KEY`, `FISH_VOICE_ID` | only for tts_fish.py; never commit or print the key |

## Assets (bring your own, licensed)
- Track: GLB/FBX/.blend with real-world scale (metres), Z-up after import. Name or list helper meshes to hide.
- Cars: GLB, nose +Y, origin on the ground, 4 wheel empties for spin + 2 for steering (names in `car_kit`).
- Drivers: seated GLB (helmet + suit), positioned with `car_kit.seat`; the kit cuts it to the torso.
- Racing line: drawn in Blender (`line_tools.py curve`) or a CSV export (`line_tools.py csv`).
Low-detail models (<50k triangles) are fine for wide shots only; flag close-ups that need better assets.

## Quick test (5 minutes)
Copy `project_template/` to a new folder, put a track/car in `assets/`, make `line.json`, then:
```
blender -b -P shots.py -- base
blender -b blender/base.blend -P shots.py -- shot 1 still
```
You should see `BUILT`, four `PASS` lines and a still in `stills/`.
