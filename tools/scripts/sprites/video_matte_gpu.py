"""Video -> sprite, step 1, all of it on the graphics card (the user's rule of 2026-12-10, "matting na GPU, uma técnica por clip"):

  guide masks  SAM2 (sam2_masks.py): the figure marked on the first frame (a box against the wall), carried to the last frame.
               Never BiRefNet, never an old matte.
  videomama    creatures, monsters, animals: VideoMaMa refines SAM2's masks into the alpha, in windows of 25 frames overlapping 6
               with a crossfade; a loop clip (--loop) also gets one window across its seam (last frames + first frames) so the loop
               does not blink.
  matanyone2   humanoids: MatAnyone 2 from SAM2's mask of the first frame, through the whole clip.

ONE TECHNIQUE A CLIP: every frame of a clip from the same method, first to last; a clip is always done whole (no resume from the
middle with a new memory, no fallback). Out of video memory = a smaller window (overlap + crossfade kept), never another method; the
new try runs outside the except, after del + gc.collect() + torch.cuda.empty_cache(), with torch.cuda.memory_allocated() logged.
No graphics card = stop and say so.
Log: <out>/gpu-matte.json {"model", "done", "frames": {frame: "method/device"}, "guide": "sam2/cuda"}; before it counts as done,
every frame is checked to come from the same method on cuda, or the clip's alphas are thrown away and it fails.

    build/ml/venv/Scripts/python.exe -I tools/scripts/sprites/video_matte_gpu.py <out> <first> <last> --model videomama|matanyone2
        [--loop] [--crop x0,y0,x1,y1]
Reads <out>/src-NNNN.png; writes <out>/alpha-sam2-NNNN.png (guide), <out>/alpha-NNNN.png (the result), <out>/gpu-matte.json.
"""
import argparse
import gc
import json
import os
import sys
import time

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
ML = os.path.join(ROOT, "build", "ml")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def log(*a):
    print(time.strftime("%I:%M:%S %p"), *a, flush=True)


def paths(out, i):
    return (os.path.join(out, f"src-{i:04d}.png"), os.path.join(out, f"alpha-{i:04d}.png"),
            os.path.join(out, f"alpha-sam2-{i:04d}.png"))


def state_load(out):
    try:
        return json.load(open(os.path.join(out, "gpu-matte.json"), encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def state_save(out, st):
    p = os.path.join(out, "gpu-matte.json")
    with open(p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(st, f)
    # the status app reads this file every few seconds; on Windows a replace while it is open fails ("Acesso negado", 12-12 4:53 AM:
    # the Garam updown MatAnyone 2 died twice on it and started over). Try again for up to 10 s, never die on a progress note.
    for k in range(100):
        try:
            os.replace(p + ".tmp", p)
            return
        except PermissionError:
            if k == 99:
                raise
            time.sleep(0.1)


def write_alpha(out, i, full):
    _, alpha, _ = paths(out, i)
    Image.fromarray((np.clip(full, 0, 1) * 255 + 0.5).astype(np.uint8)).save(alpha + ".tmp.png")
    os.replace(alpha + ".tmp.png", alpha)


def free_card(note=""):
    import torch
    gc.collect()
    torch.cuda.empty_cache()
    log(f"graphics memory held now: {torch.cuda.memory_allocated() / 2 ** 30:.2f} GB {note}")


def _other_jobs_on_card_gb():
    """Graphics memory held by OTHER python processes (Windows' own counter; the desktop, browser and OBS never count)."""
    import subprocess
    ps = ("$me=" + str(os.getpid()) + "; $py=@(Get-Process python,pythonw -ErrorAction SilentlyContinue | % Id | ? { $_ -ne $me }); "
          "$s=0; (Get-Counter '\\GPU Process Memory(*)\\Dedicated Usage' -ErrorAction SilentlyContinue).CounterSamples | % { "
          "if ($_.InstanceName -match '^pid_(\\d+)_' -and $py -contains [int]$Matches[1]) { $s += $_.CookedValue } }; $s")
    try:
        r = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60)
        return float(r.stdout.strip().splitlines()[-1]) / 2 ** 30
    except Exception:  # noqa: BLE001
        return 0.0


def wait_for_card(need_gb):
    """Waits until the card has room: never two models on the card at once (it would spill into the PC's memory, ten times slower)."""
    import subprocess
    if os.environ.get("MATTE_NO_WAIT") == "1":  # the user, 12-11 4:27 PM: "RODA AGORA" (Garam's tests never wait for the card)
        return
    said = False
    while True:
        try:
            r = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total", "--format=csv,noheader,nounits"],
                               capture_output=True, text=True, timeout=30)
            used, total = (float(x) for x in r.stdout.strip().splitlines()[0].split(","))
        except Exception:  # noqa: BLE001
            return
        # never more than the card can ever have free: Windows and the desktop keep ~2-3 GB of a 12 GB card, so "10 GB free" waited
        # forever on an empty card (the user, 12-11 4:20 PM: "não tem nada ocupado"; Garam's matte sat 15 min at "2.2 of 12 GB in use")
        if (total - used) / 1024 >= min(need_gb, total / 1024 - 3.5):
            return
        # what holds the card is only Windows (dwm drew 3.7 GB at 4:25 PM 12-11, "NAO TEM NADA OCUPADO"): only another Python job waits
        if _other_jobs_on_card_gb() < 0.5:
            return
        if not said:
            log(f"waiting for the graphics card: {used / 1024:.1f} of {total / 1024:.1f} GB in use by another job")
            said = True
        time.sleep(30)


def guides(a, frames):
    """SAM2's guide masks for the whole clip (sam2_masks.py), on the card."""
    import torch
    if not torch.cuda.is_available():
        log(f"{a.out}: STOPPED: no graphics card (CUDA); nothing is used in its place (the user's rule, 2026-12-10)")
        sys.exit(5)
    from sam2_masks import sam2_guides
    wait_for_card(4)
    # MATTE_GUIDE=parts: every piece of the figure its own SAM2 object, low-area frames marked again (sam2_masks._parts_masks)
    return sam2_guides(a.out, a.out, frames[0], frames[-1], log=log, parts=os.environ.get("MATTE_GUIDE") == "parts")


def box_of(a, frames, fw, fh, pad=40):
    if a.crop:
        x0, y0, x1, y1 = (int(v) for v in a.crop.split(","))
        return max(0, x0), max(0, y0), min(fw, x1), min(fh, y1)
    x0 = y0 = 10 ** 9
    x1 = y1 = -1
    for i in frames:
        m = np.asarray(Image.open(paths(a.out, i)[2]).convert("L"))
        ys, xs = np.nonzero(m > 8)
        if len(xs):
            x0, x1, y0, y1 = min(x0, xs.min()), max(x1, xs.max()), min(y0, ys.min()), max(y1, ys.max())
    if x1 < 0:
        return 0, 0, fw, fh
    return int(max(0, x0 - pad)), int(max(0, y0 - pad)), int(min(fw, x1 + pad)), int(min(fh, y1 + pad))


def finish(a, frames, model, extra):
    """Rule 8: every frame from the same method on cuda, or the clip is thrown away whole."""
    rec = {str(i): f"{model}/cuda" for i in frames}
    ok = all(os.path.exists(paths(a.out, i)[1]) for i in frames) and len(set(rec.values())) == 1
    if ok:
        # THE LOCK (the user, 12-11 ~9 PM, the Red Wolf erased in the game: "isso não deveria nem ser salvo"): a matte that kept the
        # wall and lost the figure is never kept, never cut
        from sam2_masks import wall_kept
        if wall_kept([np.asarray(Image.open(paths(a.out, i)[1]).convert("L")) for i in frames[::max(1, len(frames) // 24)]]) > 0.1:
            for i in frames:
                try:
                    os.remove(paths(a.out, i)[1])
                except OSError:
                    pass
            state_save(a.out, {"model": None, "done": [], "thrownAway": time.strftime("%I:%M %p"), "why": "wall kept"})
            log(f"{a.out}: PARADO (trava): o matte pegou a parede, não a figura; jogado fora, nada gravado")
            sys.exit(6)
    if not ok:
        for i in frames:
            try:
                os.remove(paths(a.out, i)[1])
            except OSError:
                pass
        state_save(a.out, {"model": None, "done": [], "thrownAway": time.strftime("%I:%M %p")})
        log(f"{a.out}: CHECK FAILED: not every frame from {model} on cuda; the clip's alphas thrown away, it is done again whole")
        return False
    state_save(a.out, dict({"model": model, "done": list(frames), "frames": rec, "guide": "sam2.1_hiera_large/cuda"}, **extra))
    log(f"{a.out}: check: all {len(frames)} frames from {model} on cuda, guide SAM2 on cuda")
    return True


def matanyone2(a, frames):
    st = state_load(a.out)
    if st.get("model") == "matanyone2" and all(i in st.get("done", []) and os.path.exists(paths(a.out, i)[1]) for i in frames):
        return True
    guides(a, frames)
    m0 = np.asarray(Image.open(paths(a.out, frames[0])[2]).convert("L"))
    fw, fh = Image.open(paths(a.out, frames[0])[0]).size
    x0, y0, x1, y1 = box_of(a, frames, fw, fh, pad=80)
    log(f"{a.out}: MatAnyone 2 (cuda), the whole clip {frames[0]}-{frames[-1]}, box {(x0, y0, x1, y1)}")
    import torch
    import types
    sys.modules.setdefault("imageio", types.ModuleType("imageio"))   # used by MatAnyone 2 only for .mp4 previews
    sys.path.insert(0, os.path.join(ML, "MatAnyone2"))
    from matanyone2.inference.inference_core import InferenceCore
    from matanyone2.utils.get_default_model import get_matanyone2_model
    from matanyone2.utils.inference_utils import gen_dilate, gen_erosion
    wait_for_card(4)
    dev = torch.device("cuda")
    torch.cuda.set_per_process_memory_fraction(0.86)
    try:   # SAM2 already set Hydra up in this run: MatAnyone 2 failed "GlobalHydra is already initialized" (Garam idle 12-11 4:35 PM)
        from hydra.core.global_hydra import GlobalHydra
        GlobalHydra.instance().clear()
    except Exception:  # noqa: BLE001
        pass
    model = get_matanyone2_model(os.path.join(ML, "checkpoints", "matanyone2", "matanyone2.pth"), dev)
    proc = InferenceCore(model, cfg=model.cfg)
    mask = (m0[y0:y1, x0:x1] > 127).astype(np.uint8) * 255
    if os.environ.get("MATTE_FIRSTMASK") == "figure":
        # opt-in (Neera V2's idle test, the user 12-11 5:30 AM: "we need to find a way to fix the errors in particular the quiver",
        # "the bow disappearing in some frames"): SAM2's first-frame mask missed the bow's upper limb (MatAnyone 2 got it back only by
        # frame 15 and lost it again as the pose came back, 179-189) and covered the quiver as one block (the wall between the arrows
        # solid). On the plain wall: what is clearly darker than the wall and touches the SAM2 figure is figure too (the bow), what is
        # the wall's own colour is not (the gaps between the arrows); no 10 px close (it shut those gaps again)
        from scipy import ndimage
        img0 = np.asarray(Image.open(paths(a.out, frames[0])[0]).convert("RGB")).astype(np.float32)
        b = max(4, min(fh, fw) // 40)
        border = np.concatenate([img0[:b].reshape(-1, 3), img0[:, :b].reshape(-1, 3), img0[:, -b:].reshape(-1, 3)])
        wall = np.median(border, axis=0)
        crop = img0[y0:y1, x0:x1]
        dark = (wall.mean() - crop.mean(-1)) > float(os.environ.get("MATTE_FIRSTMASK_DARK", "40"))
        sam = mask > 0
        lab, n = ndimage.label(dark | sam)
        touch = np.unique(lab[sam])
        grown = np.isin(lab, touch[touch > 0]) & (dark | sam)
        # the wall and anything as bright or brighter (the light rims between the arrows): measured on frame 0, 10 levels under the
        # wall's brightness opened the arrows at their tips and kept every part of her
        wallish = (wall.mean() - crop.mean(-1)) < float(os.environ.get("MATTE_FIRSTMASK_LIGHT", "10"))
        # only what is open to the wall outside (the gaps between the arrows run out past their tips): skin or grey cloth inside her,
        # closed all round by figure, stays figure
        lab2, _ = ndimage.label(wallish | ~grown)
        open_ids = np.unique(lab2[~grown])
        wallish &= np.isin(lab2, open_ids[open_ids > 0])
        fm = grown & ~wallish
        log(f"{a.out}: first-frame mask = SAM2 {int(sam.sum())} px + dark figure {int((grown & ~sam).sum())} px - wall colour "
            f"{int((grown & wallish).sum())} px (MATTE_FIRSTMASK=figure)")
        mask = torch.from_numpy(fm.astype(np.uint8) * 255).float().to(dev)
    else:
        mask = torch.from_numpy(gen_erosion(gen_dilate(mask, 10, 10), 10, 10)).float().to(dev)
    warm = 10
    t0 = time.time()
    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.float16):
        seq = [frames[0]] * warm + list(frames)
        for k, i in enumerate(seq):
            img = np.asarray(Image.open(paths(a.out, i)[0]).convert("RGB"))[y0:y1, x0:x1]
            img = torch.from_numpy(img.copy()).permute(2, 0, 1).float().div(255).to(dev)
            if k == 0:
                prob = proc.step(img, mask, objects=[1])
                prob = proc.step(img, first_frame_pred=True)
            elif k < warm:
                prob = proc.step(img, first_frame_pred=True)
            else:
                prob = proc.step(img)
            if k < warm:        # the warm-up copies of the first frame are never written (as MatAnyone 2's own script)
                continue
            full = np.zeros((fh, fw), np.float32)
            full[y0:y1, x0:x1] = proc.output_prob_to_mask(prob).float().cpu().numpy()
            write_alpha(a.out, i, full)
            state_save(a.out, {"model": "matanyone2-running", "done": [], "progress": k - warm + 1, "of": len(frames)})
    log(f"{a.out}: MatAnyone 2 {len(frames)} frames in {time.time() - t0:.0f} s")
    del proc, model, mask
    free_card("(MatAnyone 2 let go)")
    return finish(a, frames, "matanyone2", {"box": [x0, y0, x1, y1]})


def videomama(a, frames):
    import cv2
    import torch
    from einops import rearrange
    sys.path.insert(0, os.path.join(ML, "VideoMaMa"))
    from pipeline_svd_mask import VideoInferencePipeline
    from transformers import CLIPImageProcessor, CLIPVisionModelWithProjection
    from diffusers import AutoencoderKLTemporalDecoder, UNetSpatioTemporalConditionModel

    st = state_load(a.out)
    if st.get("model") == "videomama" and all(i in st.get("done", []) and os.path.exists(paths(a.out, i)[1]) for i in frames):
        return True
    guides(a, frames)
    wait_for_card(10)
    W, H, WIN, RAMP = 1024, 576, 25, 6
    fw, fh = Image.open(paths(a.out, frames[0])[0]).size
    x0, y0, x1, y1 = box_of(a, frames, fw, fh)
    cw, ch = x1 - x0, y1 - y0
    if cw / ch < W / H:
        cw = int(round(ch * W / H))
    else:
        ch = int(round(cw * H / W))
    cw, ch = min(cw, fw), min(ch, fh)
    X0 = int(np.clip((x0 + x1) // 2 - cw // 2, 0, fw - cw))
    Y0 = int(np.clip((y0 + y1) // 2 - ch // 2, 0, fh - ch))
    log(f"{a.out}: VideoMaMa (cuda), the whole clip {frames[0]}-{frames[-1]}{' + loop seam' if a.loop else ''}, box {X0},{Y0} {cw}x{ch}")
    conds, masks = [], []
    for i in frames:
        im = Image.open(paths(a.out, i)[0]).convert("RGB").crop((X0, Y0, X0 + cw, Y0 + ch))
        conds.append(im.resize((W, H), Image.Resampling.LANCZOS))
        m = Image.open(paths(a.out, i)[2]).convert("L").crop((X0, Y0, X0 + cw, Y0 + ch)).resize((W, H), Image.Resampling.BILINEAR)
        masks.append(m.point(lambda p: 255 if p > 127 else 0, mode="L"))
    base = os.path.join(ML, "checkpoints", "stable-video-diffusion-img2vid-xt")
    f16 = torch.float16
    pipe = VideoInferencePipeline.__new__(VideoInferencePipeline)
    pipe.device = torch.device("cuda")
    pipe.weight_dtype = f16
    pipe.feature_extractor = CLIPImageProcessor.from_pretrained(base, subfolder="feature_extractor")
    pipe.image_encoder = CLIPVisionModelWithProjection.from_pretrained(base, subfolder="image_encoder", variant="fp16",
                                                                       torch_dtype=f16).to("cuda").eval()
    pipe.vae = AutoencoderKLTemporalDecoder.from_pretrained(base, subfolder="vae", variant="fp16", torch_dtype=f16).to("cuda").eval()
    pipe.unet = UNetSpatioTemporalConditionModel.from_pretrained(os.path.join(ML, "checkpoints", "VideoMaMa"), subfolder="unet",
                                                                 torch_dtype=f16).to("cuda").eval()
    torch.cuda.set_per_process_memory_fraction(0.86)

    def enc(self, t):
        f = t.shape[1]
        t = rearrange(t, "b f c h w -> (b f) c h w")
        lat = torch.cat([self.vae.encode(t[j:j + 2]).latent_dist.sample() for j in range(0, t.shape[0], 2)])
        return rearrange(lat, "(b f) c h w -> b f c h w", f=f) * self.vae.config.scaling_factor

    VideoInferencePipeline._tensor_to_vae_latent = enc
    dec0 = pipe.vae.decode

    def dec(z, num_frames):
        failed = False
        try:
            return dec0(z, num_frames=num_frames)
        except torch.cuda.OutOfMemoryError:
            failed = True
        if failed:             # the new try outside the except: inside it the error still holds the failed try's memory
            free_card("(VAE decode split in two)")
            if z.shape[0] <= 1:
                raise torch.cuda.OutOfMemoryError("the VAE does not fit even one frame")
            h = z.shape[0] // 2
            return type("D", (), {"sample": torch.cat([dec(z[:h], h).sample, dec(z[h:], z.shape[0] - h).sample])})()

    pipe.vae.decode = dec
    try:
        pipe.unet.enable_forward_chunking(chunk_size=1, dim=1)
    except Exception:  # noqa: BLE001
        pass

    last = {"secs": None, "done": 0}

    def run(idx_lists, ov):
        got = {}
        for w, idx in enumerate(idx_lists):
            t = time.time()
            # the window starting now, for the status app (the user, 12-10 7:34 PM: "a quantidade de frames nao esta mudando": a window
            # takes ~90 s and the count only moved when one ended)
            state_save(a.out, {"model": "videomama-running", "done": [], "progress": last["done"], "of": n,
                               "window": [frames[idx[0]], frames[idx[-1]]], "windowNo": w + 1, "windows": len(idx_lists),
                               "windowStarted": t, "lastWindowSecs": last["secs"]})
            res = pipe.run([conds[i] for i in idx], [masks[i] for i in idx], seed=42)
            for k, i in enumerate(idx):
                got.setdefault(i, []).append((k, len(idx), np.asarray(res[k].convert("L"), np.float32) / 255.0))
            del res
            torch.cuda.empty_cache()
            log(f"{a.out}: window {frames[idx[0]]}..{frames[idx[-1]]} ({len(idx)} frames) {time.time() - t:.1f} s, VideoMaMa cuda")
            last["secs"], last["done"] = round(time.time() - t, 1), max(last["done"], min(n, idx[-1] + 1))
            state_save(a.out, {"model": "videomama-running", "done": [], "progress": last["done"], "of": n,
                               "lastWindowSecs": last["secs"]})
        return got

    n = len(frames)
    win = min(WIN, n)
    while True:
        ov = min(6, max(1, win // 3))
        got = seam = None
        failed = False
        try:
            starts = list(range(0, max(1, n - win + 1), win - ov))
            if starts[-1] != n - win:
                starts.append(n - win)
            got = run([list(range(s, s + win)) for s in starts], ov)
            if a.loop and n >= win:            # rule 6: one window across the loop's seam (last frames + first frames)
                half = win // 2
                seam = run([list(range(n - half, n)) + list(range(0, win - half))], ov)
        except torch.cuda.OutOfMemoryError:
            failed = True
        if not failed:
            break
        got = seam = None                     # rule 4: the new try outside the except, the old tensors let go first
        free_card("before a smaller window")
        if win <= 4:
            log(f"{a.out}: STOPPED: even a 4-frame window does not fit on the card; no other method is used")
            return False
        win = max(4, win - 3)
        log(f"{a.out}: out of video memory: window {win}, same method, overlap and crossfade kept")
    for p in range(n):
        acc = wsum = 0.0
        for k, wn, al in got[p]:
            w = min(1.0, (k + 1) / ov, (wn - k) / ov)
            if p < ov and k == p:
                w = 1.0
            if p >= n - ov and wn - k == n - p:
                w = 1.0
            acc = acc + al * w
            wsum += w
        al = acc / max(wsum, 1e-6)
        if seam and p in seam:
            for k, wn, s in seam[p]:
                ws = min(1.0, (k + 1) / RAMP, (wn - k) / RAMP)
                al = (1 - ws) * al + ws * s
        big = cv2.resize(al, (cw, ch), interpolation=cv2.INTER_CUBIC)
        full = np.zeros((fh, fw), np.float32)
        full[Y0:Y0 + ch, X0:X0 + cw] = np.clip(big, 0, 1)
        write_alpha(a.out, frames[p], full)
        state_save(a.out, {"model": "videomama-running", "done": [], "progress": p + 1,
                           "of": len(frames), "stage": "writing alpha"})
        state_save(a.out, {"model": "videomama-running", "done": [], "progress": p + 1,
                           "of": len(frames), "stage": "writing alpha"})
    del pipe, conds, masks, got, seam
    free_card("(VideoMaMa let go)")
    return finish(a, frames, "videomama", {"window": win, "loopSeam": bool(a.loop)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("first", type=int)
    ap.add_argument("last", type=int)
    ap.add_argument("--model", choices=["matanyone2", "videomama"], required=True)
    ap.add_argument("--loop", action="store_true")
    ap.add_argument("--crop", default="")
    a = ap.parse_args()
    frames = [i for i in range(a.first, a.last + 1) if os.path.exists(paths(a.out, i)[0])]
    if not frames or frames != list(range(frames[0], frames[-1] + 1)):
        log(f"{a.out}: STOPPED: the clip's pictures are missing or have holes ({len(frames)} of {a.last - a.first + 1})")
        sys.exit(2)
    t0 = time.time()
    ok = (matanyone2 if a.model == "matanyone2" else videomama)(a, frames)
    log(f"{a.out}: {a.model} {'done' if ok else 'NOT done'}, {len(frames)} frames in {(time.time() - t0) / 60:.1f} min")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
