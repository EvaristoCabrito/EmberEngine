"""The 3/4 walk's OFFSET, one unit per run (the user, 2026-12-11: "todos andares 3/4 estão dando saltinhos"; "arruma off set não é
recorte"; "cortar nunca resolve nada"). No cut, no matte, no new picture: only a number per frame the game reads.

    python -I tools/scripts/sprites/walk_lift.py <heroKey> [--pose walkDownLeft] [--write]

Why it hops: the cut moved every frame up or down so the boot sat on one line; walking toward the camera the near foot is lower, so
the whole body jumped each step. Here, read only: the figure's height in the video (its matte's alpha, never changed) against the same
frame in the game's picture gives how far the cut pushed each frame; the game puts each frame back at the video's height (`bodyLift`,
a share of the pose's height, up = +), the slow drift (circular mean of 31 frames) left out so the walk never climbs or sinks.
Without --write it only prints the numbers and draws build/video-cut/<hero>-<pose>-offset.jpg (before / now). With --write: the pose's
"bodyLift" in build/scenes/roster.json (the game reads it when it opens; no cook) and in the hero's reuse poses file when its poses come
from one (Kael V4), each copied aside first; and content/sprites/<set>/frame-lift.json (the clip's picture pattern + the numbers)."""
import argparse
import datetime
import json
import os
import shutil

import numpy as np
from PIL import Image, ImageDraw

ROOT = r"C:\EmberEngineB"
ROSTER = os.path.join(ROOT, "build", "scenes", "roster.json")
OVERRIDES = os.path.join(ROOT, "content", "sprite-overrides.json")


def read(p):
    return json.load(open(p, encoding="utf-8"))


def write(p, d, indent):
    open(p + ".tmp", "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=indent) + ("\n" if indent else ""))
    os.replace(p + ".tmp", p)


def figure(path):
    """(centre row, area) of the solid figure (alpha > 128)."""
    im = Image.open(path)
    a = np.asarray(im.convert("RGBA"))[:, :, 3] if "A" in im.getbands() else np.asarray(im.convert("L"))  # a matte file is grey
    a = a > 128
    ys = np.nonzero(a)[0]
    return float(ys.mean()), float(len(ys)), int(ys.min()), int(ys.max())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("hero")
    ap.add_argument("--pose", default="walkDownLeft")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    os.chdir(ROOT)
    roster = read(ROSTER)
    hero = next(h for h in roster["heroes"] if h["key"] == a.hero)
    pose = next(p for p in hero["poses"] if p["pose"] == a.pose)
    st, clip = pose["set"], pose["clip"]
    res = read(os.path.join(ROOT, "content", "sprites", st, "cut-result.json"))["clips"][clip]
    spec = next(c for c in read(os.path.join(ROOT, "content", "sprites", st, "cut.json"))["clips"] if c["clip"] == clip)
    pat, n, first = res["pattern"], res["frames"], res["first"]
    if pose["frames"] != n:
        raise SystemExit(f"{a.hero} {a.pose}: the roster has {pose['frames']} frames, the cut {n}: not the same picture, nothing measured")
    src = os.path.join(ROOT, spec["src"])
    vid = [figure(os.path.join(src, f"alpha-{first + i:04d}.png")) for i in range(n)]
    out = [figure(os.path.join(ROOT, pat.replace("{}", str(i + 1)))) for i in range(n)]
    H = Image.open(os.path.join(ROOT, pat.replace("{}", "1"))).height
    s = float(np.median([np.sqrt(o[1] / v[1]) for o, v in zip(out, vid)]))  # game picture px per video px
    e = np.array([o[0] - s * v[0] for o, v in zip(out, vid)])  # how far down the cut pushed each frame (game px)
    smooth = np.array([np.mean([e[(i + d) % n] for d in range(-15, 16)]) for i in range(n)])
    lift_px = e - smooth  # up = +
    lift = [round(float(x) / H, 5) for x in lift_px]
    upp = pose["box"]["h"] / H  # game units per picture px
    top_before = np.array([o[2] for o in out], float)
    top_now = top_before - lift_px
    print(f"{a.hero} {a.pose} ({st}/{clip}, {n} frames, scale {s:.3f}, picture {H} px = {pose['box']['h']:.3f} units)")
    print(f"  pushed by the cut: {e.min() - e.mean():+.1f}..{e.max() - e.mean():+.1f} px; offset {lift_px.min():+.1f}..{lift_px.max():+.1f} px "
          f"({lift_px.min() * upp:+.3f}..{lift_px.max() * upp:+.3f} units)")
    print(f"  head top in the game: before {np.ptp(top_before) * upp:.3f} units up/down, now {np.ptp(top_now) * upp:.3f} "
          f"(in the video {np.ptp([v[2] for v in vid]) * s * upp:.3f})")
    print(f"  biggest jump between two frames: before {np.abs(np.diff(top_before)).max() * upp:.3f}, now {np.abs(np.diff(top_now)).max() * upp:.3f}")

    # the picture: a frame every 12, before / now, on the ground line and the head line of frame 1
    idx, TH, TW = list(range(0, n, 12)), 300, 150
    k = TH / H
    rows = []
    for label, sh in (("antes", np.zeros(n)), ("agora", lift_px)):
        row = Image.new("RGB", (TW * len(idx), TH + 24), (24, 24, 30))
        d = ImageDraw.Draw(row)
        for j, i in enumerate(idx):
            im = Image.open(os.path.join(ROOT, pat.replace("{}", str(i + 1)))).convert("RGBA")
            im = im.resize((max(1, int(im.width * k)), TH), Image.LANCZOS)
            y = 24 - int(round(sh[i] * k))
            layer = Image.new("RGBA", row.size, (0, 0, 0, 0))
            layer.alpha_composite(im, (max(0, j * TW + TW // 2 - im.width // 2), max(0, y)) if y >= 0 else (max(0, j * TW + TW // 2 - im.width // 2), 0))
            row.paste(layer.convert("RGB"), (0, 0), layer)
        for yy, col in ((24 + top_before[0] * k, (255, 210, 0)), (24 + max(o[3] for o in out) * k, (0, 200, 255))):
            d.line([(0, yy), (row.width, yy)], fill=col, width=1)
        d.text((4, 4), f"{a.hero} {a.pose} {label}", fill="white")
        rows.append(row)
    pic = Image.new("RGB", (rows[0].width, sum(r.height + 4 for r in rows)), (255, 210, 0))
    y = 0
    for r in rows:
        pic.paste(r, (0, y))
        y += r.height + 4
    pic_path = os.path.join(ROOT, "build", "video-cut", f"{a.hero}-{a.pose}-offset.jpg")
    pic.save(pic_path, quality=92)
    print("picture:", pic_path)
    if not a.write:
        print("measured only (--write writes it)")
        return

    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M") + f"-before-offset-{a.hero}"
    over = read(OVERRIDES)
    reuse = next((ru for ru in over.get("reuse", []) if a.hero in ru.get("heroes", [])), None)
    files = [ROSTER] + ([os.path.join(ROOT, reuse["poses"])] if reuse else [])
    for f in files:
        shutil.copy2(f, f.replace(".json", f"-{stamp}.json"))
    pose["bodyLift"] = lift
    write(ROSTER, roster, None)
    if reuse:
        pf = os.path.join(ROOT, reuse["poses"])
        d = read(pf)
        for p in d["poses"] if "poses" in d else d["hero"]["poses"]:
            if p["pose"] == a.pose and p.get("clip") == clip:
                p["bodyLift"] = lift
        write(pf, d, 1)
    fl = os.path.join(ROOT, "content", "sprites", st, "frame-lift.json")
    d = read(fl) if os.path.exists(fl) else {"clips": {}}
    d["clips"][clip] = {"pattern": pat, "lift": lift, "why": "the user 2026-12-11: \"arruma off set não é recorte\" (walk_lift.py)"}
    write(fl, d, 1)
    print("written:", ", ".join(os.path.relpath(f, ROOT) for f in files + [fl]))


if __name__ == "__main__":
    main()
