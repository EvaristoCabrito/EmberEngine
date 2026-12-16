# MateforU v0.1 | Unlimited Data Games

Local experimental matting engine for controlled-background sprite videos.
No MatAnyone, VideoMaMa, external model weights, cloud calls or Git remote.

## Windows

Python 3.10+ recommended. From PowerShell in this folder:

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe ember_matte.py "input.mp4" "output" --background 606060 --window 2 --backend cpu
```

Alternatively: `run_windows.bat "input.mp4" "output" --background 606060 --window 2`.
Input may be a video or directory of numbered RGB images. Output must be new or empty. Omit `--background` to estimate background color from frame borders. A flat uniform background is required for best results.

## Existing CPU alpha masks

Use a folder of grayscale alpha PNGs or RGBA PNGs matching source frame order and resolution:

```powershell
.\.venv\Scripts\python.exe ember_matte.py "input.mp4" "review_output" --baseline "old_masks" --window 2 --review-only
.\.venv\Scripts\python.exe ember_matte.py "input.mp4" "repair_output" --baseline "old_masks" --window 2
```

Review-only leaves the alpha unchanged but still reconstructs RGB. In repair mode, only pixels that satisfy temporal and current RGB checks have their alpha modified. No frame interpolation or frame deletion is performed.

## Optional GPU

Install a compatible CuPy CUDA wheel for the installed NVIDIA driver and CUDA runtime; see https://docs.cupy.dev/en/stable/install.html. For example, with a compatible CUDA 12 environment:

```powershell
.\.venv\Scripts\python.exe -m pip install cupy-cuda12x
```

Use `--backend cuda` to require CuPy or `--backend auto` to allow CPU fallback. This prototype accelerates color-distance and alpha projection calculations only. Optical flow, nearest-color estimation and PNG export remain on CPU. GPU performance and correctness have not been tested in this environment. No full GPU implementation is claimed.

## Parameters and output

- `--window 15`: up to 15 preceding and 15 following frames; default 2 for quicker initial testing. Distant flow may be unreliable and costly.
- `--noise`, `--solid`, `--delta`, `--residual`: tune detection thresholds. Run `--help` for defaults.
- `sprites/`: full-resolution RGBA PNGs, one per input frame.
- `review/`: diagnostic overlays for suspect pixels (red) and candidate repairs (yellow).
- `report.json`: per-frame counts, backend and settings.

## Validation

```powershell
.\.venv\Scripts\python.exe test_smoke.py
```

The included synthetic regression test passed on CPU: controlled flat background, moving subject with fine lines, a deliberately damaged baseline, and review-only mode. Real wolf fur, rapid motion, weapons, shadows and magic effects still require testing on representative footage. Single-image alpha recovery is inherently ambiguous where foreground and background colors match. This is not yet a production-ready replacement for the existing tool. It uses local color projection, not a closed-form sparse alpha solver, and has no dedicated fur profile or graphical interface yet.

Keep original videos and alpha masks; use separate output directories. Do not overwrite production assets until reviewed. Dependencies: NumPy (BSD), OpenCV (Apache 2.0 for current OpenCV versions, with additional third-party notices), optional CuPy (MIT) and applicable NVIDIA runtime terms. The upstream notices must be retained if distributing relevant software components.
