"""The guide masks of a clip by SAM2 on the graphics card (the user, 2026-12-10 3 PM, the rule "matting na GPU, uma técnica por clip":
"Máscaras: gerar com SAM2 na GPU, marcando o alvo no 1º quadro e propagando para todos os quadros. Nunca usar BiRefNet como fonte de
máscara para o VideoMaMa"; "Sem GPU disponível: parar e avisar").

The mark on the first frame is a box around the figure, no other matting model: the pixels that differ from the wall's colour (the
median of the frame's border, the videos are shot on a plain wall), their bounding box with a margin. SAM2 (sam2.1 hiera large,
build/ml/checkpoints/sam2) takes that box and carries the figure to the last frame with its memory.

Writes <out>/alpha-sam2-NNNN.png (0/255) for frames first..last and <out>/sam2-masks.json {"frames": [...], "device": "cuda", "box": ...}.
Runs only in build/ml/venv's Python. No card = SystemExit with the reason, never anything in its place.
"""
import gc
import json
import os
import shutil
import time

import numpy as np
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
CKPT = os.path.join(ROOT, "build", "ml", "checkpoints", "sam2", "sam2.1_hiera_large.pt")
CFG = "configs/sam2.1/sam2.1_hiera_l.yaml"


def _wall_diff(src_png):
    a = np.asarray(Image.open(src_png).convert("RGB"), np.float32)
    h, w, _ = a.shape
    b = max(4, min(h, w) // 40)
    # the wall as a smooth SHADED surface fitted to the frame's border band, not one colour (12-11 3:2x PM: GaramIdleV2's wall is
    # lighter in the middle; against its single median colour the threshold rose to 120, the dark head and legs fell out of the
    # first-frame box and SAM2 + VideoMaMa erased the character). Quadratic in x, y per channel, refit without the outliers.
    ys, xs = np.mgrid[0:h, 0:w]
    band = np.zeros((h, w), bool)
    band[:b] = band[-b:] = True
    band[:, :b] = band[:, -b:] = True
    sub = band & ((ys % 3) == 0) & ((xs % 3) == 0)
    X, Y = xs[sub] / w, ys[sub] / h

    def design(x, y):
        return np.stack([np.ones_like(x), x, y, x * x, y * y, x * y], axis=-1)

    A = design(X, Y)
    v = a[sub]
    keep = np.ones(len(v), bool)
    for _ in range(2):
        coef, *_ = np.linalg.lstsq(A[keep], v[keep], rcond=None)
        res = np.abs(A @ coef - v).max(axis=1)
        keep = res < max(8.0, 3 * np.median(res))
    wall = design(xs / w, ys / h).astype(np.float32) @ coef.astype(np.float32)
    return np.abs(a - wall).max(axis=2), w, h


def first_box(src_png, margin=24, want_t=False):
    """The figure's box on the first frame: what differs from the wall (the border's median colour)."""
    diff, w, h = _wall_diff(src_png)

    def box_at(t):
        m = diff > t
        # the rows / columns with a real share of figure pixels (a few noisy pixels never stretch the box)
        return np.nonzero(m.sum(axis=1) > max(3, w // 400))[0], np.nonzero(m.sum(axis=0) > max(3, h // 400))[0]

    rows, cols = box_at(40)
    if not len(rows) or not len(cols):
        raise SystemExit(f"{src_png}: no figure found against the wall on the first frame")
    # a wall with a shaded gradient (Neera V2's idle, 12-11: box 303-1919 of 1920, SAM2 took the wall and the figure came out
    # erased) differs from the border's median over most of the frame: while the box covers more than half of the frame the
    # threshold goes up until the box holds the figure alone
    t = 40
    if (cols[-1] - cols[0]) * (rows[-1] - rows[0]) > 0.5 * w * h:
        while t < 140:
            t += 20
            r2, c2 = box_at(t)
            if not len(r2) or not len(c2):
                break
            rows, cols = r2, c2
            if (cols[-1] - cols[0]) * (rows[-1] - rows[0]) <= 0.3 * w * h:
                break
    box = [max(0, int(cols[0]) - margin), max(0, int(rows[0]) - margin), min(w - 1, int(cols[-1]) + margin),
           min(h - 1, int(rows[-1]) + margin)]
    # THE LOCK (the user, 12-11 ~9 PM, the Red Wolf erased in the game: "isso não deveria nem ser salvo"): a box over most of the frame
    # is the wall, and SAM2 given it takes the wall (Red Wolf 12-10: box 0,0-1919,1079). Stop here, nothing is made from it.
    if (box[2] - box[0]) * (box[3] - box[1]) > 0.6 * w * h:
        raise SystemExit(f"{src_png}: PARADO: a caixa do primeiro quadro {box} pega {100 * (box[2] - box[0]) * (box[3] - box[1]) / (w * h):.0f}% "
                         "do quadro, é a parede e não a figura; nada foi gravado")
    return (box, t) if want_t else box


def wall_kept(masks):
    """THE LOCK: the share of frames whose mask is the wall, not a figure (the Red Wolf, the Sapling's lash, 12-10): it covers more than
    60 % of the frame or three of its four corners. A figure covers ~8-45 % and at most two corners (a close-up cut by the edge)."""
    bad = 0
    for m in masks:
        m = np.asarray(m) > (127 if np.asarray(m).dtype == np.uint8 else 0)
        h, w = m.shape
        c = max(8, min(h, w) // 25)
        corners = sum(m[y:y + c, x:x + c].mean() > 0.5 for y in (4, h - c - 4) for x in (4, w - c - 4))
        bad += m.mean() > 0.6 or corners >= 3
    return bad / max(1, len(masks))


def _guides_wall(out_dir, frames):
    ms = [np.asarray(Image.open(os.path.join(out_dir, f"alpha-sam2-{i:04d}.png")).convert("L")) for i in frames[::max(1, len(frames) // 24)]]
    return wall_kept(ms)


def _drop_guides(out_dir, frames):
    for i in frames:
        try:
            os.remove(os.path.join(out_dir, f"alpha-sam2-{i:04d}.png"))
        except OSError:
            pass
    try:
        os.remove(os.path.join(out_dir, "sam2-masks.json"))
    except OSError:
        pass


def _parts_of(miss, top, min_px=150, margin=6):
    """The biggest pieces of figure the mask left out, each as a box [x0, y0, x1, y1] (a thin bow or quiver: a box beats a point)."""
    from scipy import ndimage
    lab, n = ndimage.label(miss)
    if not n:
        return []
    sizes = ndimage.sum(miss, lab, range(1, n + 1))
    sl = ndimage.find_objects(lab)
    h, w = miss.shape
    out = []
    for idx in np.argsort(sizes)[::-1][:top]:
        if sizes[idx] < min_px:
            break
        ys, xs = sl[idx]
        out.append([max(0, xs.start - margin), max(0, ys.start - margin), min(w - 1, xs.stop + margin), min(h - 1, ys.stop + margin)])
    return out


def _missing(src_png, t, mask, region):
    """Figure pixels (unlike the wall) inside the region that the mask does not hold, away from its edge."""
    from scipy import ndimage
    diff, w, h = _wall_diff(src_png)
    x0, y0, x1, y1 = region
    keep = np.zeros((h, w), bool)
    keep[y0:y1 + 1, x0:x1 + 1] = True
    return (diff > t) & keep & ~ndimage.binary_dilation(mask, iterations=4)


def _fx_all(src_pngs, masks, min_px=60, s=4):
    """THE SPECIAL EFFECTS (the user, 12-11 ~2:40 PM: "return the special FX too all videos"; "stop cutting special FX out of the video"):
    SAM2 follows the figure, never a glow, a spark or a spell that appears beside it. The wall is the clip's own plate (each point's
    median over the frames where the figure does not cover it: the camera is locked, so the backlight and the lit floor are in it); in
    each frame every piece BRIGHTER than the plate or of another COLOUR than it (not a darker shadow), outside the mask, at least `min_px`
    big, wherever it is in the frame, is joined to the guide mask, so VideoMaMa keeps it. Worked at 1/`s` size, then brought back."""
    from scipy import ndimage
    small = lambda p: np.asarray(Image.open(p).convert("RGB").reduce(s), np.float32)
    fr = np.stack([small(p) for p in src_pngs])
    n, h, w, _ = fr.shape
    cover = np.stack([ndimage.binary_dilation(np.asarray(Image.fromarray(m.astype(np.uint8) * 255).resize((w, h), Image.BOX)) > 0,
                                              iterations=3) for m in masks])
    vals = np.where(cover[..., None], np.nan, fr)
    plate = np.nanmedian(vals, axis=0)
    hole = np.isnan(plate[..., 0])
    if hole.any():  # points the figure covers in every frame: the nearest wall point's colour
        _d, (iy, ix) = ndimage.distance_transform_edt(hole, return_indices=True)
        plate = plate[iy, ix]
    out = []
    H, W = masks[0].shape
    for k in range(n):
        d = fr[k] - plate
        lum = d.mean(axis=2)
        fx = ((lum > 18) | ((np.abs(d - lum[..., None]) > 30).any(axis=2) & (lum > -10))) & ~cover[k]
        lab, cnt = ndimage.label(fx)
        if cnt:
            sizes = ndimage.sum(fx, lab, range(1, cnt + 1))
            fx = np.isin(lab, 1 + np.nonzero(sizes >= max(4, min_px // (s * s)))[0])
        if fx.any():
            big = np.asarray(Image.fromarray(ndimage.binary_closing(fx, iterations=1).astype(np.uint8) * 255).resize((W, H), Image.NEAREST)) > 0
            out.append(masks[k] | big)
        else:
            out.append(masks[k])
    return out


FX_ON = os.environ.get("MATTE_FX", "1") != "0"


def _parts_masks(pred, jpg, frames, src_dir, src_name, log, out_dir):
    """THE PARTS (the user, 12-11 9:40 AM, the method he sent: "Marque cada parte como um objeto separado no SAM2 e junte tudo no fim";
    "Uma queda brusca na área da máscara indica que um braço ou uma arma sumiu naquele frame. Corrija esses frames com novos cliques e
    propague de novo"): object 1 = the figure's box; every big piece of figure the first frame's mask left out (bow, quiver, axe, an
    arm) its own object with its own box; all objects joined per frame. Then the frames whose area falls under 85 % of the median get
    the pieces missing there as new objects at that frame, and the clip is carried again, forward and back (twice at most)."""
    import torch
    first_src = os.path.join(src_dir, src_name.format(frames[0]))
    box, t = first_box(first_src, want_t=True)
    prompts = [{"frame": 0, "obj": 1, "box": box}]
    state = pred.init_state(jpg, offload_video_to_cpu=True, offload_state_to_cpu=False)
    _f, _ids, lg = pred.add_new_points_or_box(state, frame_idx=0, obj_id=1, box=np.array(box, np.float32))
    m0 = (lg[0, 0] > 0).cpu().numpy()
    for b in _parts_of(_missing(first_src, t, m0, box), top=6):
        prompts.append({"frame": 0, "obj": len(prompts) + 1, "box": b})
    log(f"{out_dir}: SAM2 parts: figure box {box} + {len(prompts) - 1} parts the first mask left out {[p['box'] for p in prompts[1:]]}")

    def carry():
        pred.reset_state(state)
        for p in prompts:
            pred.add_new_points_or_box(state, frame_idx=p["frame"], obj_id=p["obj"], box=np.array(p["box"], np.float32))
        start = {p["obj"]: p["frame"] for p in prompts}
        masks = {}
        for rev in (False, True):
            if rev and all(p["frame"] == 0 for p in prompts):
                break
            for k, ids, logits in pred.propagate_in_video(state, reverse=rev):
                # an object counts only from its own frame on (forward) or up to it (back): no guess before it was marked
                ok = [n for n, o in enumerate(ids) if (k <= start[o] if rev else k >= start[o])]
                if not ok:
                    continue
                m = (logits[ok] > 0).any(dim=0)[0].cpu().numpy()
                masks[k] = masks[k] | m if k in masks else m
        return masks

    masks = carry()
    for rnd in (1, 2):
        areas = np.array([masks[k].sum() for k in range(len(frames))], np.float64)
        med = float(np.median(areas))
        low = [k for k in range(len(frames)) if areas[k] < 0.85 * med]
        log(f"{out_dir}: SAM2 parts: area median {med:.0f} px, {len(low)} frames under 85 %" + (f" ({[frames[k] for k in low][:20]})" if low else ""))
        if not low:
            break
        # each run of low frames: its lowest frame gets the missing pieces (8 runs at most a round)
        runs, cur = [], [low[0]]
        for k in low[1:]:
            if k == cur[-1] + 1:
                cur.append(k)
            else:
                runs.append(cur)
                cur = [k]
        runs.append(cur)
        added = 0
        for r in sorted(runs, key=lambda r: min(areas[k] for k in r))[:8]:
            k = min(r, key=lambda k: areas[k])
            ys, xs = np.nonzero(masks[k]) if masks[k].any() else (np.array([box[1], box[3]]), np.array([box[0], box[2]]))
            h, w = masks[k].shape
            reg = [max(0, int(xs.min()) - 80), max(0, int(ys.min()) - 80), min(w - 1, int(xs.max()) + 80), min(h - 1, int(ys.max()) + 80)]
            for b in _parts_of(_missing(os.path.join(src_dir, src_name.format(frames[k])), t, masks[k], reg), top=3):
                prompts.append({"frame": k, "obj": len(prompts) + 1, "box": b})
                added += 1
        if not added:
            break
        log(f"{out_dir}: SAM2 parts round {rnd}: {added} pieces marked again on the low frames, carried again forward and back")
        masks = carry()
    del state
    if FX_ON:
        before = sum(int(m.sum()) for m in masks.values())
        ks = sorted(masks)
        joined = _fx_all([os.path.join(src_dir, src_name.format(frames[k])) for k in ks], [masks[k] for k in ks])
        masks = dict(zip(ks, joined))
        log(f"{out_dir}: SAM2 parts: special effects joined, +{sum(int(m.sum()) for m in masks.values()) - before} px over the clip")
    return masks, {"box": box, "threshold": t, "objects": prompts, "fx": FX_ON}


def sam2_guides(src_dir, out_dir, first, last, log=print, src_name="src-{:04d}.png", parts=False):
    import torch
    if not torch.cuda.is_available():
        raise SystemExit("SAM2: no graphics card (CUDA) available: stopped, nothing used in its place (the user's rule, 2026-12-10)")
    frames = list(range(first, last + 1))
    os.makedirs(out_dir, exist_ok=True)
    done_p = os.path.join(out_dir, "sam2-masks.json")
    try:
        st = json.load(open(done_p, encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    # THE HAND PROMPT (the user, 12-12 ~4:45 AM, the Zombie Dog: "o cao zumbi ficou sem as pernas"): the grey dog on the grey wall
    # gave first_box a box without the legs, a strip of the back, the whole wall. MATTE_PROMPT = a json file {"box": [x0,y0,x1,y1],
    # "points": [[x, y, 1 figure | 0 wall], ...]} marked by eye on frame `first`: SAM2 starts from it instead of the wall's box
    hand = json.load(open(os.environ["MATTE_PROMPT"], encoding="utf-8")) if os.environ.get("MATTE_PROMPT") else None
    if st.get("frames") == frames and st.get("device") == "cuda" and (st.get("method") == "sam2-parts") == parts and \
            bool(st.get("fx")) == FX_ON and st.get("hand") == hand and \
            all(os.path.exists(os.path.join(out_dir, f"alpha-sam2-{i:04d}.png")) for i in frames):
        if _guides_wall(out_dir, frames) <= 0.1:
            return st
        # an old guide that took the wall (made before the shaded-wall box, 12-10) is never used again: thrown away, made again
        log(f"{out_dir}: TRAVA: a guia SAM2 guardada pegou a parede, não a figura; jogada fora e feita de novo")
        _drop_guides(out_dir, frames)
    from sam2.build_sam import build_sam2_video_predictor
    jpg = os.path.join(out_dir, "_sam2-jpg")
    shutil.rmtree(jpg, ignore_errors=True)
    os.makedirs(jpg)
    for k, i in enumerate(frames):        # SAM2 reads a folder of JPEGs named by their order
        Image.open(os.path.join(src_dir, src_name.format(i))).convert("RGB").save(os.path.join(jpg, f"{k:05d}.jpg"), quality=95)
    t0 = time.time()
    pred = build_sam2_video_predictor(CFG, CKPT, device="cuda")
    if parts:
        with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):
            masks, info = _parts_masks(pred, jpg, frames, src_dir, src_name, log, out_dir)
        for k, i in enumerate(frames):
            if k in masks:
                Image.fromarray(masks[k].astype(np.uint8) * 255).save(os.path.join(out_dir, f"alpha-sam2-{i:04d}.png"))
        del pred, masks
        gc.collect()
        torch.cuda.empty_cache()
        shutil.rmtree(jpg, ignore_errors=True)
        missing = [i for i in frames if not os.path.exists(os.path.join(out_dir, f"alpha-sam2-{i:04d}.png"))]
        if missing:
            raise SystemExit(f"{out_dir}: SAM2 parts left {len(missing)} frames without a mask ({missing[:5]}...): stopped")
        if _guides_wall(out_dir, frames) > 0.1:
            _drop_guides(out_dir, frames)
            raise SystemExit(f"{out_dir}: PARADO (trava): a guia SAM2 pegou a parede, não a figura; nada foi gravado")
        st = dict({"frames": frames, "device": "cuda", "method": "sam2-parts"}, **info)
        with open(done_p + ".tmp", "w", encoding="utf-8") as f:
            json.dump(st, f)
        os.replace(done_p + ".tmp", done_p)
        log(f"{out_dir}: SAM2 parts masks done, {len(frames)} frames in {time.time() - t0:.0f} s (cuda)")
        return st
    box = hand["box"] if hand else first_box(os.path.join(src_dir, src_name.format(first)))
    log(f"{out_dir}: SAM2 (cuda) from frame {first}, box {box}" + (f" + {len(hand['points'])} points marked by eye" if hand else "")
        + f", {len(frames)} frames")
    with torch.inference_mode(), torch.autocast("cuda", dtype=torch.bfloat16):
        state = pred.init_state(jpg, offload_video_to_cpu=True, offload_state_to_cpu=False)
        if hand and hand.get("points"):
            pts = np.array([p[:2] for p in hand["points"]], np.float32)
            lbl = np.array([int(p[2]) for p in hand["points"]], np.int32)
            pred.add_new_points_or_box(state, frame_idx=0, obj_id=1, points=pts, labels=lbl, box=np.array(box, np.float32))
        else:
            pred.add_new_points_or_box(state, frame_idx=0, obj_id=1, box=np.array(box, np.float32))
        n = 0
        for k, _ids, logits in pred.propagate_in_video(state):
            m = (logits[0, 0] > 0).cpu().numpy()
            Image.fromarray((m.astype(np.uint8) * 255)).save(os.path.join(out_dir, f"alpha-sam2-{frames[k]:04d}.png"))
            n += 1
    if FX_ON:  # the special effects joined over the whole clip (the user, 12-11: "return the special FX too all videos")
        paths = [os.path.join(out_dir, f"alpha-sam2-{i:04d}.png") for i in frames]
        if all(os.path.exists(p) for p in paths):
            ms = [np.asarray(Image.open(p).convert("L")) > 127 for p in paths]
            for p, m in zip(paths, _fx_all([os.path.join(src_dir, src_name.format(i)) for i in frames], ms)):
                Image.fromarray(m.astype(np.uint8) * 255).save(p)
            log(f"{out_dir}: SAM2: special effects joined")
    del state, pred
    gc.collect()
    torch.cuda.empty_cache()
    shutil.rmtree(jpg, ignore_errors=True)
    missing = [i for i in frames if not os.path.exists(os.path.join(out_dir, f"alpha-sam2-{i:04d}.png"))]
    if missing:
        raise SystemExit(f"{out_dir}: SAM2 left {len(missing)} frames without a mask ({missing[:5]}...): stopped")
    if _guides_wall(out_dir, frames) > 0.1:
        _drop_guides(out_dir, frames)
        raise SystemExit(f"{out_dir}: PARADO (trava): a guia SAM2 pegou a parede, não a figura; nada foi gravado")
    st = {"frames": frames, "device": "cuda", "method": "sam2.1_hiera_large", "box": box, "fx": FX_ON, "hand": hand}
    with open(done_p + ".tmp", "w", encoding="utf-8") as f:
        json.dump(st, f)
    os.replace(done_p + ".tmp", done_p)
    log(f"{out_dir}: SAM2 masks done, {n} frames in {time.time() - t0:.0f} s (cuda)")
    return st
