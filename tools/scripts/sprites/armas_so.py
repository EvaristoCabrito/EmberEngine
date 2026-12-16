"""THE WEAPONS PART of a human clip (the user, 2026-12-11 5:38 PM: "MatAnyone 2 for the body and VideoMaMa for the weapons FX ...
combine them"; ~7:15 PM "você não fez a máscara nas armas, você fez qualquer coisa aleatória"; ~7:25 PM "por que você junta todo o
podre e não só a parte que está faltando?"). Same recipe as build/video-cut/neera-ver-aqui/armas-so.py, for any clip folder:

  <clip>/armas.json   the weapons, marked by looking at the frames: {"objects": [{"frame": F, "obj": N, "box": [x0,y0,x1,y1],
                      "pos": [[x,y],...], "neg": [[x,y],...], "what": "the bow"}, ...]} (video-frame pixels). "objects": [] = no
                      weapon in that clip (the effects alone, if any).
  guide               SAM2 ONLY on those objects (never the figure), carried over the whole clip; then the EFFECTS: every piece brighter
                      than the clip's wall or of another colour, outside the body (MatAnyone 2's alpha) and outside the weapons, at
                      least 60 px (sam2_masks._fx_all's rule, with the body counted as covered, so the body never enters the guide).
  VideoMaMa           on that guide (video_matte_gpu.py --model videomama, MATTE_GUIDE=parts reuses the guide written here).
Writes <clip>/_armas-so-videomama/: src (linked), alpha-sam2-NNNN.png (weapons + effects), alpha-NNNN.png (VideoMaMa), sam2-masks.json.
A clip with no weapon and no effect in any frame writes an empty guide and no VideoMaMa: the join is then the body alone.
The body must already be in <clip>/_corpo-matanyone2 (video_matte.run_junto makes it first).

    build/ml/venv/Scripts/python.exe -I tools/scripts/sprites/armas_so.py <clip folder> <first> <last>
"""
import json
import os
import shutil
import subprocess
import sys
import time

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
SUB = "_armas-so-videomama"


def log(s):
    print(time.strftime("%I:%M:%S %p"), s, flush=True)


def fx_outside(src_pngs, cover_full, min_px=60, s=4):
    """sam2_masks._fx_all's effects, with `cover_full` (weapons + body) as what is already the figure."""
    from scipy import ndimage
    small = lambda p: np.asarray(Image.open(p).convert("RGB").reduce(s), np.float32)
    fr = np.stack([small(p) for p in src_pngs])
    n, h, w, _ = fr.shape
    cover = np.stack([ndimage.binary_dilation(np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((w, h), Image.BOX)) > 0,
                                              iterations=3) for m in cover_full])
    vals = np.where(cover[..., None], np.nan, fr)
    plate = np.nanmedian(vals, axis=0)
    hole = np.isnan(plate[..., 0])
    if hole.any():
        _d, (iy, ix) = ndimage.distance_transform_edt(hole, return_indices=True)
        plate = plate[iy, ix]
    H, W = cover_full[0].shape
    out = []
    for k in range(n):
        d = fr[k] - plate
        lum = d.mean(axis=2)
        fx = ((lum > 18) | ((np.abs(d - lum[..., None]) > 30).any(axis=2) & (lum > -10))) & ~cover[k]
        lab, cnt = ndimage.label(fx)
        if cnt:
            sizes = ndimage.sum(fx, lab, range(1, cnt + 1))
            fx = np.isin(lab, 1 + np.nonzero(sizes >= max(4, min_px // (s * s)))[0])
        out.append(np.asarray(Image.fromarray(ndimage.binary_closing(fx, iterations=1).astype(np.uint8) * 255).resize((W, H), Image.NEAREST)) > 0
                   if fx.any() else np.zeros((H, W), bool))
    return out


def main():
    clip, first, last = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    frames = list(range(first, last + 1))
    body = os.path.join(clip, "_corpo-matanyone2")
    out = os.path.join(clip, SUB)
    os.makedirs(out, exist_ok=True)
    marks = json.load(open(os.path.join(clip, "armas.json"), encoding="utf-8"))
    objs = marks.get("objects", [])
    for i in frames:
        s, d = os.path.join(clip, f"src-{i:04d}.png"), os.path.join(out, f"src-{i:04d}.png")
        if not os.path.exists(d):
            try:
                os.link(s, d)
            except OSError:
                shutil.copyfile(s, d)
    done_p = os.path.join(out, "sam2-masks.json")
    try:
        st = json.load(open(done_p, encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    if not (st.get("frames") == frames and st.get("weaponsOnly") and st.get("marks") == objs and
            all(os.path.exists(os.path.join(out, f"alpha-sam2-{i:04d}.png")) for i in frames)):
        import torch
        if not torch.cuda.is_available():
            log(f"{clip}: STOPPED: no graphics card (CUDA); nothing used in its place")
            return 5
        H, W = np.asarray(Image.open(os.path.join(out, f"src-{first:04d}.png")).convert("L")).shape
        masks = {i: np.zeros((H, W), bool) for i in frames}
        if objs:
            import sam2_masks as sm
            from sam2.build_sam import build_sam2_video_predictor
            jpg = os.path.join(out, "_sam2-jpg")
            shutil.rmtree(jpg, ignore_errors=True)
            os.makedirs(jpg)
            for k, i in enumerate(frames):
                Image.open(os.path.join(out, f"src-{i:04d}.png")).convert("RGB").save(os.path.join(jpg, f"{k:05d}.jpg"), quality=95)
            pred = build_sam2_video_predictor(sm.CFG, sm.CKPT, device="cuda")
            with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):
                state = pred.init_state(jpg, offload_video_to_cpu=True, offload_state_to_cpu=False)
                for o in objs:
                    pos, neg = o.get("pos", []), o.get("neg", [])
                    kw = {"box": np.array(o["box"], np.float32)} if o.get("box") else {}
                    if pos or neg:
                        kw.update(points=np.array(pos + neg, np.float32), labels=np.array([1] * len(pos) + [0] * len(neg), np.int32))
                    pred.add_new_points_or_box(state, frame_idx=o["frame"] - first, obj_id=o["obj"], **kw)
                for rev in (False, True):
                    for k, _ids, logits in pred.propagate_in_video(state, reverse=rev):
                        masks[frames[k]] |= (logits > 0).any(dim=0)[0].cpu().numpy()
            del state, pred
            torch.cuda.empty_cache()
            shutil.rmtree(jpg, ignore_errors=True)
        bodies = [np.asarray(Image.open(os.path.join(body, f"alpha-{i:04d}.png")).convert("L")) > 24 for i in frames]
        fx = fx_outside([os.path.join(out, f"src-{i:04d}.png") for i in frames], [masks[i] | b for i, b in zip(frames, bodies)])
        for i, f in zip(frames, fx):
            masks[i] |= f
            Image.fromarray(masks[i].astype(np.uint8) * 255).save(os.path.join(out, f"alpha-sam2-{i:04d}.png"))
        area = [int(masks[i].sum()) for i in frames]
        st = {"frames": frames, "device": "cuda", "method": "sam2-parts", "fx": True, "weaponsOnly": True, "marks": objs,
              "threshold": 40, "box": (objs[0]["box"] if objs else None), "areaMedian": int(np.median(area)), "areaMax": max(area)}
        json.dump(st, open(done_p, "w", encoding="utf-8"))
        log(f"{clip}: guide = {len(objs)} weapon object(s) + effects outside the body; area median {st['areaMedian']} px, max {st['areaMax']}")
    if st.get("areaMax", 1) == 0:
        log(f"{clip}: no weapon and no effect in any frame: nothing for VideoMaMa, the body alone")
        return 0
    env = dict(os.environ, MATTE_GUIDE="parts", MATTE_FX="1", MATTE_LOOP=os.environ.get("MATTE_LOOP", "0"))
    env.pop("MATTE_TEK", None)
    venv = sys.executable
    r = subprocess.run([venv, "-u", "-I", os.path.join(HERE, "video_matte_gpu.py"), out, str(first), str(last), "--model", "videomama"]
                       + (["--loop"] if env["MATTE_LOOP"] == "1" else []), env=env)
    ok = r.returncode == 0 and all(os.path.exists(os.path.join(out, f"alpha-{i:04d}.png")) for i in frames)
    log(f"{clip}: VideoMaMa on the weapons {'done' if ok else 'NOT done'}")
    return 0 if ok else 4


if __name__ == "__main__":
    sys.exit(main())
