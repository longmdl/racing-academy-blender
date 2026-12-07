"""script.txt -> voice.wav with Fish Audio (cloud TTS), chunked 3 lines per request, silence-trimmed, -16 LUFS.

python tts_fish.py <project_dir> [--speed 1.1] [--gap 0.35]
Env: FISH_API_KEY (never print it, never commit it), FISH_VOICE_ID (a voice model you own or have the right to use).
Never clone a real person's voice without their consent. Kokoro (tts_kokoro.py) is the free local alternative.
script.txt: narration only, one sentence group per line, numbers written the way they are spoken.
pron.json (optional, in the project): {"written": "spoken"} respellings for names the voice gets wrong.
If a name is still wrong, regenerate the WHOLE chunk (never splice single words) and re-time with words.py.
"""
import os, sys, subprocess, json

proj = sys.argv[1]; args = sys.argv[2:]
speed = float(args[args.index("--speed") + 1]) if "--speed" in args else 1.1
gap_s = float(args[args.index("--gap") + 1]) if "--gap" in args else 0.35
KEY, VID = os.environ.get("FISH_API_KEY"), os.environ.get("FISH_VOICE_ID")
if not KEY or not VID: raise SystemExit("set FISH_API_KEY and FISH_VOICE_ID (or use tts_kokoro.py)")
import requests

lines = [l.strip() for l in open(os.path.join(proj, "script.txt"), encoding="utf8") if l.strip()]
pf = os.path.join(proj, "pron.json"); pron = json.load(open(pf, encoding="utf8")) if os.path.exists(pf) else {}
W = os.path.join(proj, "voice_work"); os.makedirs(W, exist_ok=True)
ff = lambda *a: subprocess.run(["ffmpeg", "-y", "-v", "error", *a], check=True)
parts = []
for k in range(0, len(lines), 3):
    c = " ".join(lines[k:k + 3])
    for a, b in pron.items(): c = c.replace(a, b)
    w = os.path.join(W, f"c{k // 3:03d}.wav")
    if not os.path.exists(w):                        # cached: delete a chunk's wav to regenerate only that chunk
        r = requests.post("https://api.fish.audio/v1/tts", timeout=240, headers={"Authorization": f"Bearer {KEY}"},
                          json={"text": c, "reference_id": VID, "format": "wav", "prosody": {"speed": speed}})
        r.raise_for_status(); open(w, "wb").write(r.content)
    t = w.replace(".wav", "_trim.wav")
    ff("-i", w, "-af", "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.02,areverse,"
       "silenceremove=start_periods=1:start_threshold=-45dB:start_silence=0.05,areverse", "-ar", "48000", "-ac", "1", t)
    parts.append(t); print("chunk", k // 3, "ok", flush=True)
gap = os.path.join(W, "gap.wav"); ff("-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", str(gap_s), gap)
lst = os.path.join(W, "list.txt")
open(lst, "w").write("".join(f"file '{p.replace(os.sep, '/')}'\nfile '{gap.replace(os.sep, '/')}'\n" for p in parts))
raw = os.path.join(W, "raw.wav"); ff("-f", "concat", "-safe", "0", "-i", lst, "-ar", "48000", "-ac", "1", raw)
ff("-i", raw, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", "-ac", "1", "-c:a", "pcm_s16le", os.path.join(proj, "voice.wav"))
print("VOICE_DONE", os.path.join(proj, "voice.wav"))
