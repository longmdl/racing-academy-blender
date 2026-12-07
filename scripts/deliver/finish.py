"""comp/ frames + mix.wav -> final.mp4, preview.mp4, chapters.txt (YouTube timestamps), captions.srt.

python finish.py <project_dir> [--crf 17]
final.mp4  : H.264 high, yuv420p, AAC 256k, +faststart, project resolution/fps (YouTube re-encodes; feed it quality).
preview.mp4: 720p (or 720x1280) small copy for phones / quick review.
chapters.txt: "0:00 Intro" lines from overlay.json chapters (first one forced to 0:00; YouTube needs >= 3 chapters, >= 10 s each).
captions.srt: from words.json in 1-7 word lines (upload as subtitles; burned-in captions are optional in the theme).
"""
import json, os, subprocess, sys

D = sys.argv[1]; crf = sys.argv[sys.argv.index("--crf") + 1] if "--crf" in sys.argv else "17"
proj = json.load(open(os.path.join(D, "project.json"), encoding="utf8")); ov = json.load(open(os.path.join(D, "overlay.json"), encoding="utf8"))
fps = int(proj.get("fps", 30)); W, H = proj.get("resolution", [1920, 1080])
ff = lambda *a: subprocess.run(["ffmpeg", "-y", "-v", "error", *a], check=True)
final, prev = os.path.join(D, "final.mp4"), os.path.join(D, "preview.mp4")
ff("-framerate", str(fps), "-i", os.path.join(D, "comp", "%05d.png"), "-i", os.path.join(D, "mix.wav"), "-map", "0:v:0", "-map", "1:a:0",
   "-c:v", "libx264", "-profile:v", "high", "-crf", crf, "-preset", "slow", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "256k",
   "-movflags", "+faststart", "-shortest", final)
ff("-i", final, "-vf", "scale=1280:720" if W >= H else "scale=720:1280", "-c:v", "libx264", "-crf", "26", "-c:a", "aac", "-b:a", "128k", prev)

def ts(t):
    t = int(t); return f"{t // 3600}:{t % 3600 // 60:02d}:{t % 60:02d}" if t >= 3600 else f"{t // 60}:{t % 60:02d}"
ch = sorted(ov.get("chapters", []), key=lambda c: c["t"])
lines = ["0:00 " + ov.get("intro_title", "Intro")] if not ch or ch[0]["t"] > 1 else []
lines += [f"{ts(0 if (i == 0 and not lines) else c['t'])} {c.get('yt', c['title']).title()}" for i, c in enumerate(ch)]
open(os.path.join(D, "chapters.txt"), "w", encoding="utf8").write("\n".join(lines) + "\n")
if len(lines) < 3: print("NOTE: YouTube shows chapters only with 3+ entries")

words = json.load(open(os.path.join(D, "words.json"), encoding="utf8")) if os.path.exists(os.path.join(D, "words.json")) else []
def srt_t(t): ms = int(round(t * 1000)); return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"
cues, cur = [], []
for i, w in enumerate(words):
    cur.append(w); nxt = words[i + 1]["s"] if i + 1 < len(words) else 1e9
    if w["w"][-1] in ".?!" or len(cur) == 7 or nxt - w["e"] > 0.5:
        cues.append((cur[0]["s"], min(cur[-1]["e"] + 0.3, nxt), " ".join(x["w"] for x in cur))); cur = []
open(os.path.join(D, "captions.srt"), "w", encoding="utf8").write("".join(f"{i}\n{srt_t(a)} --> {srt_t(b)}\n{t}\n\n" for i, (a, b, t) in enumerate(cues, 1)))
r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=width,height,nb_frames:format=duration", "-of", "compact", final], capture_output=True, text=True).stdout
print("FINISH_DONE", final, r.replace("\n", " | "))
