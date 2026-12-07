"""voice.wav -> words.json word timings with faster-whisper (local). Everything in the short is timed to this file.

Run with the voice venv (faster-whisper):  python words.py out/voice.wav out/words.json
  --script SCRIPT.txt  replace recognised words by the script's own words (same count needed) so spelling is exact
  --model small.en     (tiny.en / base.en / small.en / medium.en; small.en is accurate enough for a clean TTS voice)
Output: [{"w": "This", "s": 0.02, "e": 0.21}, ...] in seconds, plus a frame column for convenience ("f": start frame at 30 fps).
Hand-check the hook and every number word afterwards; visual reactions land 0-3 frames before their word.
"""
import argparse, json, re

ap = argparse.ArgumentParser()
ap.add_argument("wav"); ap.add_argument("out")
ap.add_argument("--script"); ap.add_argument("--model", default="small.en"); ap.add_argument("--fps", type=int, default=30)
a = ap.parse_args()

from faster_whisper import WhisperModel
model = WhisperModel(a.model, device="cpu", compute_type="int8")
segs, _ = model.transcribe(a.wav, word_timestamps=True, vad_filter=False, beam_size=5)
words = [{"w": w.word.strip(), "s": round(w.start, 3), "e": round(w.end, 3)} for s in segs for w in s.words if w.word.strip()]

if a.script:
    # Align script tokens to whisper tokens (difflib on normalised words); unmatched script runs share the time span
    # of the whisper run they replace, so the output always has exactly the script's words with sensible times.
    import difflib
    ref = re.findall(r"\S+", open(a.script, encoding="utf8").read())
    norm = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())
    sm = difflib.SequenceMatcher(None, [norm(w["w"]) for w in words], [norm(r) for r in ref], autojunk=False)
    out = []
    for op, i0, i1, j0, j1 in sm.get_opcodes():
        if op == "equal":
            out += [{"w": ref[j0 + k], "s": words[i0 + k]["s"], "e": words[i0 + k]["e"]} for k in range(i1 - i0)]
        elif j1 > j0:  # replace / insert: spread the script words over the matching whisper span
            s = words[i0]["s"] if i1 > i0 else (out[-1]["e"] if out else 0.0)
            e = words[i1 - 1]["e"] if i1 > i0 else (words[i0]["s"] if i0 < len(words) else s + 0.3 * (j1 - j0))
            n = j1 - j0
            out += [{"w": ref[j0 + k], "s": round(s + (e - s) * k / n, 3), "e": round(s + (e - s) * (k + 1) / n, 3)} for k in range(n)]
    changed = sum(1 for op in sm.get_opcodes() if op[0] != "equal")
    words = out
    print(f"aligned to the script: {len(words)} words, {changed} mismatched runs (check those by hand)")
for w in words: w["f"] = round(w["s"] * a.fps)
json.dump(words, open(a.out, "w", encoding="utf8"), indent=0)
print(f"{a.out}: {len(words)} words, last word ends {words[-1]['e'] if words else 0:.2f} s")
