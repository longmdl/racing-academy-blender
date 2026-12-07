"""AI post for fast Blender renders: optional RIFE in-betweens + Real-ESRGAN x2 upscale to the final size.

python fast_post.py <raw_dir> <out_dir> <n_frames> [--interp] [--model anime2|x4plus] [--size 1920x1080]

raw_dir holds Blender frames rendered at HALF size: 0001, 0003, 0005 ... (QSTEP=2, use --interp) or 0001..n (QSTEP=1).
out_dir gets 0001..n.png at --size (default from project: RA_SIZE env, else 1920x1080).
Tools (see docs/setup.md): RA_RIFE = rife-ncnn-vulkan executable (model folder rife-v4.6 next to it),
RA_ESRGAN = realesrgan-ncnn-vulkan executable.
"""
import sys, os, glob, shutil, subprocess
from PIL import Image

RIFE = os.environ.get("RA_RIFE", "rife-ncnn-vulkan")
ESR = os.environ.get("RA_ESRGAN", "realesrgan-ncnn-vulkan")


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:])
        raise SystemExit(f"FAILED {cmd[0]}")


def main():
    raw, out, n = sys.argv[1], sys.argv[2], int(sys.argv[3])
    interp = "--interp" in sys.argv
    model = sys.argv[sys.argv.index("--model") + 1] if "--model" in sys.argv else "anime2"
    size = sys.argv[sys.argv.index("--size") + 1] if "--size" in sys.argv else os.environ.get("RA_SIZE", "1920x1080")
    W, H = (int(x) for x in size.lower().split("x"))
    work = out + "_work"; shutil.rmtree(work, ignore_errors=True)
    seq, ups = f"{work}/seq", f"{work}/up"; os.makedirs(seq); os.makedirs(ups); os.makedirs(out, exist_ok=True)
    src = sorted(glob.glob(f"{raw}/*.png"))
    if interp:
        ins = f"{work}/in"; os.makedirs(ins)
        for i, f in enumerate(src):
            Image.open(f).convert("RGB").save(f"{ins}/{i + 1:08d}.png")      # RGBA breaks RIFE
        m = 2 * len(src) - 1                                                   # rendered frame k lands on output 2k-1
        mdir = os.path.join(os.path.dirname(RIFE), "rife-v4.6") if os.path.dirname(RIFE) else "rife-v4.6"
        run([RIFE, "-i", ins, "-o", seq, "-n", str(m), "-m", mdir, "-f", "%08d.png"])
    else:
        for i, f in enumerate(src):
            Image.open(f).convert("RGB").save(f"{seq}/{i + 1:08d}.png")
    if model == "anime2":   # realesr-animevideov3 x2: fastest, keeps CG edges clean
        run([ESR, "-i", seq, "-o", ups, "-n", "realesr-animevideov3", "-s", "2", "-f", "png"])
    else:
        run([ESR, "-i", seq, "-o", ups, "-n", "realesrgan-x4plus", "-s", "4", "-f", "png"])
    frames = sorted(glob.glob(f"{ups}/*.png"))
    if not frames:
        raise SystemExit("no upscaled frames")
    for k in range(1, n + 1):
        f = frames[min(k, len(frames)) - 1]                                    # pad the tail with the last frame
        im = Image.open(f).convert("RGB")
        if im.size != (W, H):
            im = im.resize((W, H), Image.LANCZOS)
        im.save(f"{out}/{k:04d}.png", compress_level=1)
    shutil.rmtree(work, ignore_errors=True)
    print("FASTPOST_DONE", out, n, flush=True)


if __name__ == "__main__":
    main()
