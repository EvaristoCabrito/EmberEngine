"""Video -> sprite, step 1: every native frame of a stretch of a video and its alpha matte.

BiRefNet (general, 1024 x 1024, ONNX on the CPU) on each frame; the model is the one rembg 2.0.85 (the latest rembg
release) downloads to ~/.rembg/models/birefnet-general/. Writes <out>/src-NNNN.png (the video frame, RGB) and
<out>/alpha-NNNN.png (8-bit) for frames first..last (0-based, the video's own numbering). Resumable: frames already
written are skipped, so a run cut short (power) carries on where it stopped.

    python -I tools/scripts/sprites/video_matte.py <video.mp4> <out dir> <first> <last> [--threads N] [--model lite] [--crop x0,y0,x1,y1]

Without --crop the figure's place is found first (autocrop, 2026-12-01) and the model sees only it, never the whole 16:9 frame squeezed
into 1024 x 1024. There is no way to matte on the whole frame.

--model lite = BiRefNet general lite (rembg's birefnet-general-lite, same input size, a quarter of the weights; the user, 2026-10-22,
for the Giant Spider: "try again on light mode").

--device (the user, 2026-11-17: "why are we not using the graphics card at all"): cpu, dml (the graphics card through DirectML) or
auto (the default): the graphics card once build/ort-dml/GPU-OK is there (written after a test frame matched the CPU's), else the CPU.
DirectML lives in its own environment (build/ort-dml: the system one's onnxruntime files are held open by the running mattes), so a
run started with the system Python carries itself over to that environment's Python; if the card cannot run the model, the CPU.
"""
import argparse
import json
import re
import os
import subprocess
import sys
import time

import numpy as np
import onnxruntime as ort
from PIL import Image

MODELS = {
    "general": os.path.expanduser("~/.rembg/models/birefnet-general/birefnet-general.onnx"),
    "lite": os.path.expanduser("~/.rembg/models/birefnet-general-lite/birefnet-general-lite.onnx"),
}
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
DML_PY = os.path.join(ROOT, "build", "ort-dml", "Scripts", "python.exe")
DML_OK = os.path.join(ROOT, "build", "ort-dml", "GPU-OK")
MEAN = np.array([0.485, 0.456, 0.406], np.float32)
STD = np.array([0.229, 0.224, 0.225], np.float32)


def earlier_mattes():
    """The other video_matte.py processes started before this one (read-only: listed, never touched)."""
    me = os.getpid()
    ps = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | ? { $_.CommandLine -match 'video_matte\\.py' } | "
          "% { '' + $_.ProcessId + ' ' + $_.ParentProcessId + ' ' + $_.CreationDate.ToString('yyyyMMddHHmmss.fffffff') }")
    rows = [r.split() for r in subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True,
                                                creationflags=0x08000000).stdout.split("\n")
            if len(r.split()) == 3]
    mine = next((r[2] for r in rows if r[0] == str(me)), None)
    if mine is None:
        return []
    # a matte's own card child (gpu_run) has it as parent: not another matte
    return [r for r in rows if r[0] not in (str(me), str(os.getppid())) and r[1] != str(me) and (r[2], int(r[0])) < (mine, me)]


def video_size(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height",
                          "-of", "csv=p=0", path], capture_output=True, text=True, check=True).stdout.strip()
    w, h = out.split(",")[:2]
    return int(w), int(h)


def read_frames(path, first, last):
    """Every frame first..last, decoded in order (no seeking, so the numbering is the decoder's own)."""
    w, h = video_size(path)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         stdout=subprocess.PIPE)
    size = w * h * 3
    i = 0
    try:
        while i <= last:
            buf = p.stdout.read(size)
            if len(buf) < size:
                break
            if i >= first:
                yield i, np.frombuffer(buf, np.uint8).reshape(h, w, 3)
            i += 1
    finally:
        p.stdout.close()
        p.wait()


FIRST_FRAME_LIMIT = 180  # s: the graphics card's run must finish its first frame by then (loading the model on it included)
CPU_FALLBACK_THREADS = 2  # only when the card fails outright (the user, 2026-11-17: "burn this video card to the max ... leave my CPU alone")


def gpu_run(cmd):
    """The run on the graphics card (DirectML's own Python), watched: its lines passed on; stopped only when it has no frame done
    within FIRST_FRAME_LIMIT or fails (never for being slow: the card works flat out, the CPU stays free). True = it finished the
    whole stretch. Never two at once: this process only waits while it runs, and frames it finished are kept (the CPU skips them)."""
    import re
    import threading
    child = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, bufsize=1)
    first = threading.Event()

    def watch():
        for line in child.stdout:
            print(line.rstrip(), flush=True)
            m = re.search(r"\((\d+) done, ([\d.]+) s a frame\)", line)
            if m:
                first.set()

    t = threading.Thread(target=watch, daemon=True)
    t.start()
    if not first.wait(FIRST_FRAME_LIMIT):
        print(f"graphics card: no frame in {FIRST_FRAME_LIMIT} s", flush=True)
        child.kill()
    code = child.wait()
    t.join(5)
    return code == 0


def model_alpha(sess, name, part):
    x = np.asarray(part.resize((1024, 1024), Image.BICUBIC), np.float32) / 255
    x = ((x - MEAN) / STD).transpose(2, 0, 1)[None]
    y = sess.run(None, {name: x})[0][0, 0]
    return 1 / (1 + np.exp(-np.clip(y, -40, 40)))


AUTOCROP_SAMPLES = 12
AUTOCROP_MARGIN = 0.08  # of the frame's height, on every side


def autocrop(a, sess, name):
    """The crop when none is given (the user, 2026-12-01: the sprites came out soft, haloed, the staff fading, because the whole 16:9
    frame was squeezed into the model's 1024 x 1024; docs/SPRITE_STANDARD.md 1: "--crop no lugar onde a figura fica (a caixa dela +
    margem)"; then "deveriam": every queue too). The figure's box over AUTOCROP_SAMPLES frames spread over the stretch, found by the model
    on the whole frame, joined, plus AUTOCROP_MARGIN of the frame's height on every side, inside the frame. Written to <out>/autocrop.txt
    and read back from there, so a run carried on after a stop keeps the same crop."""
    saved = os.path.join(a.out, "autocrop.txt")
    if os.path.exists(saved):
        return open(saved).read().strip()
    if any(f.startswith("alpha-") for f in os.listdir(a.out)):
        # a stretch begun on the whole frame (before the autocrop) ends on the whole frame: one clip never mixes two kinds of matte
        print(f"{a.out}: begun without a crop; carried on without one", flush=True)
        return ""
    want = set(int(round(v)) for v in np.linspace(a.first, a.last, AUTOCROP_SAMPLES))
    box = None
    w = h = 0
    for i, rgb in read_frames(a.video, a.first, a.last):
        if i not in want:
            continue
        im = Image.fromarray(rgb)
        w, h = im.size
        m = np.asarray(Image.fromarray((model_alpha(sess, name, im) * 255).astype(np.uint8)).resize(im.size, Image.BILINEAR)) > 26
        ys, xs = np.nonzero(m)
        if len(ys):
            b = (xs.min(), ys.min(), xs.max() + 1, ys.max() + 1)
            box = b if box is None else (min(box[0], b[0]), min(box[1], b[1]), max(box[2], b[2]), max(box[3], b[3]))
    if box is None:
        return ""
    pad = int(AUTOCROP_MARGIN * h)
    crop = f"{max(0, box[0] - pad)},{max(0, box[1] - pad)},{min(w, box[2] + pad)},{min(h, box[3] + pad)}"
    open(saved, "w").write(crop + "\n")
    print(f"{a.out}: autocrop {crop} (the figure's box over {len(want)} frames + {pad} px)", flush=True)
    return crop


VENV_PY = os.path.join(ROOT, "build", "ml", "venv", "Scripts", "python.exe")
GPU_TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), "video_matte_gpu.py")
# which matte a folder gets (the user, 2026-12-10): the one rule in matte_tek.py, shared with video_sprite.py and the status app
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from matte_tek import matte_tek  # noqa: E402


def gpu_done(out, first, last, tek):
    try:
        st = json.load(open(os.path.join(out, "gpu-matte.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return False
    done = set(st.get("done", []))
    return st.get("model") == tek and all(i in done for i in range(first, last + 1))


BODY_SUB, ARMS_SUB, JOIN_GROW = "_corpo-matanyone2", "_armas-so-videomama", 12


def run_junto(a, last):
    """HUMANS WITH MARKED WEAPONS: the CLEAN body on MatAnyone 2 stays; from VideoMaMa ONLY what the body is missing, ONLY inside the
    SAM2 weapons-only mask grown 12 px (the user, 2026-12-11 ~7:25 PM: "por que você junta todo o podre e não só a parte que está
    faltando? tinha um sprite limpo, chegou com um sujão e juntou tudo"). Never the most opaque of the two over the whole frame.
    The weapons part (<clip>/_armas-so-videomama: alpha-sam2-NNNN.png = the weapons-only guide, alpha-NNNN.png = VideoMaMa on it) is
    made from the clip's marks (<clip>/armas.json, written by looking at its frames) by armas_so.py, after the body: SAM2 only on
    the marked weapons + the effects outside the body, then VideoMaMa on that. No armas.json = this stops, nothing invented.
    The body (<clip>/_corpo-matanyone2) is made here first. The clip's alpha-NNNN.png = the join; gpu-matte.json model "junto"."""
    from scipy import ndimage
    arms = os.path.join(a.out, ARMS_SUB)
    rng = range(a.first, last + 1)
    if not os.path.exists(os.path.join(a.out, "armas.json")) and not os.path.isdir(arms):
        print(f"{a.out}: its weapons are not marked (armas.json); the join needs them, nothing joined", flush=True)
        return False
    body = os.path.join(a.out, BODY_SUB)
    os.makedirs(body, exist_ok=True)
    for i in rng:
        s, b = os.path.join(a.out, f"src-{i:04d}.png"), os.path.join(body, f"src-{i:04d}.png")
        if not os.path.exists(b):
            try:
                os.link(s, b)
            except OSError:
                import shutil
                shutil.copyfile(s, b)
    keep = {k: os.environ.get(k) for k in ("MATTE_GUIDE", "MATTE_FX", "MATTE_LOOP")}
    try:
        os.environ["MATTE_LOOP"] = "1" if _loop_of(a.out) else "0"
        os.environ.pop("MATTE_GUIDE", None)
        os.environ["MATTE_FX"] = "0"                                       # the body alone, clean
        json.dump({"model": "junto-running", "step": f"matanyone2 ({BODY_SUB})", "of": last - a.first + 1},
                  open(os.path.join(a.out, "gpu-matte.json"), "w", encoding="utf-8"))
        if not gpu_done(body, a.first, last, "matanyone2") and not run_gpu(type(a)(**{**vars(a), "out": body}), last, "matanyone2"):
            return False
        if os.path.exists(os.path.join(a.out, "armas.json")):
            json.dump({"model": "junto-running", "step": f"videomama ({ARMS_SUB})", "of": last - a.first + 1},
                      open(os.path.join(a.out, "gpu-matte.json"), "w", encoding="utf-8"))
            for _ in range(3):
                r = subprocess.run([VENV_PY, "-u", "-I", os.path.join(os.path.dirname(os.path.abspath(__file__)), "armas_so.py"), a.out,
                                    str(a.first), str(last)], cwd=ROOT)
                if r.returncode == 0:
                    break
                time.sleep(20)
            else:
                return False
    finally:
        for k, v in keep.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v

    def L(p):
        return np.asarray(Image.open(p).convert("L"))
    done = []
    for i in rng:
        b = L(os.path.join(body, f"alpha-{i:04d}.png"))
        vp = os.path.join(arms, f"alpha-{i:04d}.png")
        if os.path.exists(vp):
            v = L(vp)
            area = ndimage.binary_dilation(L(os.path.join(arms, f"alpha-sam2-{i:04d}.png")) > 127, iterations=JOIN_GROW)
            j = np.maximum(b, np.where(area & (v > b), v, 0).astype(np.uint8))   # only what is missing, only on the weapons
        else:
            j = b      # no weapon and no effect anywhere in the clip (armas_so.py wrote no VideoMaMa): the body alone
        dst = os.path.join(a.out, f"alpha-{i:04d}.png")
        Image.fromarray(j).save(dst + ".tmp.png")
        os.replace(dst + ".tmp.png", dst)
        done.append(i)
    json.dump({"model": "junto", "parts": ["matanyone2 body", "videomama weapons only, only what is missing"], "guide": "sam2",
               "done": done, "at": time.strftime("%Y-%m-%d %I:%M %p")},
              open(os.path.join(a.out, "gpu-matte.json"), "w", encoding="utf-8"))
    print(f"{a.out}: joined {a.first}-{last}: clean MatAnyone 2 body + only the missing weapon pixels from VideoMaMa", flush=True)
    return True


def _loop_of(out):
    loop = os.environ.get("MATTE_LOOP", "").strip()
    return loop == "1" if loop in ("0", "1") else bool(re.search(r"idle|walk|move|loop|base|stand|wait|run\b|up$|down$|left$|right$",
                                                                 os.path.basename(os.path.normpath(out)), re.I))


def run_gpu(a, last, tek):
    """The new matte on the graphics card, inside this matte's turn; no CPU fallback (the user, 12-10: "a placa não vai falhar"): a
    failed try is tried again on the card, from the frame it stopped."""
    if tek == "junto":
        return run_junto(a, last)
    # a loop clip (idle, walk...) gets the window across its seam (the user's rule 6, 2026-12-10); MATTE_LOOP=1/0 says it outright
    loop = _loop_of(a.out)
    # the hour (status app's button): in the cut hour no new clip goes on the card, even a matte inside a cut (video_sprite.py)
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import heavy_turn
    heavy_turn.clip_gate("matte", f"{tek} {os.path.basename(os.path.normpath(a.out))}")
    for attempt in range(1, 4):
        cmd = [VENV_PY, "-I", GPU_TOOL, a.out, str(a.first), str(last), "--model", tek] + (["--crop", a.crop] if a.crop else []) + \
            (["--loop"] if loop else [])
        print(f"{a.out}: {tek} on the graphics card, try {attempt}", flush=True)
        if subprocess.run(cmd, cwd=ROOT).returncode == 0 and gpu_done(a.out, a.first, last, tek):
            return True
        time.sleep(30)
    print(f"{a.out}: {tek} did not finish after 3 tries", flush=True)
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("out")
    ap.add_argument("first", type=int)
    ap.add_argument("last", type=int)
    ap.add_argument("--threads", type=int, default=12)
    ap.add_argument("--model", choices=sorted(MODELS), default="general")
    ap.add_argument("--device", choices=["auto", "cpu", "dml"], default="auto")
    # --crop x0,y0,x1,y1 (the user, 2026-11-17, the Cão Zumbi's idle: "cutting over"): the model sees only this part of the frame,
    # so a figure much smaller than the frame gets the model's whole 1024 px (the teeth no longer a few pixels); the alpha is written
    # at the frame's size, clear outside the crop
    ap.add_argument("--crop", default="")
    a = ap.parse_args()
    # one matte at a time (the user, 2026-11-17: "move on to 12 cores in a single process as soon as possible"): however many queue
    # lanes call it, a matte waits until every video_matte started before it has ended (first come, first served), then only does the
    # frames still missing, so two never run together and none is done twice
    os.makedirs(a.out, exist_ok=True)
    # ... only with the status app closed: while its line runs (turn.json fresh), the user's order there decides who goes, and play
    # starts a matte at once (the user, 2026-12-07: "você nao vai travar processos quando eu estou mandando rodar"; New Moves' played
    # matte sat here behind the Undead Huntsman one that started before it)
    def line_on():
        try:
            t = json.load(open(os.path.join(ROOT, "build", "heavy-turn", "turn.json"), encoding="utf-8"))
            return time.time() - (t.get("at") or 0) < 15
        except (OSError, ValueError):
            return False
    while not line_on() and earlier_mattes():
        time.sleep(30)
    # build/video-cut/matte-threads.txt (the user's to set, read when the matte's turn comes): the CPU threads, whatever the queue
    # started with, so a change never needs a running queue stopped (2026-11-17: "dont stop any processes ever")
    setting = os.path.join(ROOT, "build", "video-cut", "matte-threads.txt")
    if os.path.exists(setting) and open(setting).read().strip().isdigit():
        a.threads = int(open(setting).read().strip())
    # a stretch already whole (a queue run again after a stop): nothing to load, nothing to do
    frames = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=nb_frames", "-of", "csv=p=0",
                             a.video], capture_output=True, text=True).stdout.strip()
    last = min(a.last, int(frames) - 1) if frames.isdigit() else a.last
    tek = matte_tek(a.out, a.video)
    if (tek == "birefnet" and all(os.path.exists(os.path.join(a.out, f"{k}-{i:04d}.png")) for i in range(a.first, last + 1)
                                  for k in ("src", "alpha"))) or (tek != "birefnet" and gpu_done(a.out, a.first, last, tek)):
        print(f"{a.out}: frames {a.first}-{last} already done", flush=True)
        return
    # one heavy job at a time on the PC, mattes and cuts in one line (the user, 2026-12-05, after the PC shut itself down: "stop doing
    # all heavy processes at once"): heavy_turn.py; its graphics-card copy below runs inside this turn
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import heavy_turn
    heavy_turn.enter(f"matte {os.path.basename(a.video)}")
    if tek != "birefnet":
        # the new matte, all of it on the graphics card, nothing of BiRefNet (the user, 2026-12-10 2 PM: "BiRefNet não está em uso";
        # "jogar fora, faz do zero no mama"; "sem esse de misturar"): here only the video's pictures are written (src-NNNN.png), the
        # rest is video_matte_gpu.py (BEN2 marks the figure, then VideoMaMa / MatAnyone 2)
        for i, rgb in read_frames(a.video, a.first, a.last):
            src = os.path.join(a.out, f"src-{i:04d}.png")
            if not os.path.exists(src):
                Image.fromarray(rgb).save(src + ".tmp.png")
                os.replace(src + ".tmp.png", src)
        print(f"{a.out}: frames {a.first}-{last} written, now {tek} on the graphics card", flush=True)
        if not gpu_done(a.out, a.first, last, tek) and not run_gpu(a, last, tek):
            sys.exit(4)
        return
    if a.device == "auto":
        a.device = "dml" if os.path.exists(DML_OK) else "cpu"
    if a.device == "dml" and "DmlExecutionProvider" not in ort.get_available_providers():
        if os.path.exists(DML_PY) and os.path.normcase(os.path.abspath(sys.executable)) != os.path.normcase(DML_PY):
            if gpu_run([DML_PY, "-I", os.path.abspath(__file__), *sys.argv[1:], "--device", "dml"]):
                return
            print(f"{a.out}: the graphics card failed; the rest on the CPU at {CPU_FALLBACK_THREADS} threads", flush=True)
            a.threads = min(a.threads, CPU_FALLBACK_THREADS)
        a.device = "cpu"
    os.makedirs(a.out, exist_ok=True)
    so = ort.SessionOptions()
    so.intra_op_num_threads = 1 if a.device == "dml" else a.threads  # on the card: the CPU only for the small steps around it
    sess = None
    if a.device == "dml":
        so.enable_mem_pattern = False
        so.execution_mode = ort.ExecutionMode.ORT_SEQUENTIAL
        try:
            sess = ort.InferenceSession(MODELS[a.model], so, providers=["DmlExecutionProvider", "CPUExecutionProvider"])
            print(f"{a.out}: on the graphics card (DirectML)", flush=True)
        except Exception as e:  # the card cannot hold the model: the CPU (the watching run carries on there)
            print(f"{a.out}: graphics card failed ({str(e)[:120]})", flush=True)
            sys.exit(3)
    if sess is None:
        sess = ort.InferenceSession(MODELS[a.model], so, providers=["CPUExecutionProvider"])
    name = sess.get_inputs()[0].name
    if not a.crop:
        a.crop = autocrop(a, sess, name)
    t0 = time.time()
    done = 0
    for i, rgb in read_frames(a.video, a.first, a.last):
        src = os.path.join(a.out, f"src-{i:04d}.png")
        alpha = os.path.join(a.out, f"alpha-{i:04d}.png")
        if os.path.exists(src) and (os.path.exists(alpha) or os.path.exists(os.path.join(a.out, f"alpha-birefnet-{i:04d}.png"))):
            continue
        im = Image.fromarray(rgb)
        box = tuple(int(v) for v in a.crop.split(",")) if a.crop else (0, 0, im.width, im.height)
        part = im.crop(box)
        x = np.asarray(part.resize((1024, 1024), Image.BICUBIC), np.float32) / 255
        x = ((x - MEAN) / STD).transpose(2, 0, 1)[None]
        y = sess.run(None, {name: x})[0][0, 0]
        m = 1 / (1 + np.exp(-np.clip(y, -40, 40)))
        m = Image.fromarray((m * 255 + 0.5).astype(np.uint8)).resize(part.size, Image.BICUBIC)
        if a.crop:
            full = Image.new("L", im.size, 0)
            full.paste(m, box[:2])
            m = full
        im.save(src)
        m.save(alpha + ".tmp.png")
        os.replace(alpha + ".tmp.png", alpha)  # the alpha last: a frame counts as done only when both are whole
        done += 1
        print(f"{a.out}: frame {i} ({done} done, {(time.time() - t0) / done:.1f} s a frame)", flush=True)


if __name__ == "__main__":
    main()
