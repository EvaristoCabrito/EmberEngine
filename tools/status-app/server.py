"""EmberEngineB background work: a read-only status page of every sprite job running on this PC.

    python -I tools/status-app/server.py [--port 8737] [--once] [--open]

STATUS.bat (in the EmberEngineB folder) starts it with pythonw (no window) and --open: the page opens in the default browser; when the reader is
already running, --open only opens the page.

http://127.0.0.1:8737/ is the page (index.html next to this file), /api/status the data it shows. The user, 2026-11-26: "cant you just
make a proper app that shows what youre doing and doesnt look like a DOS trash?"; it replaces the console progress tables.

It READS: the Windows process list (command lines and start times), the alpha-NNNN.png files in the matte folders, the clip folders
of a cut, the tails of the queue logs, the queue scripts (build/video-cut/*.ps1, run_all.ps1, the Python matte lanes fila-*.py) and
build/RODANDO.md. It never starts, stops, reorders or relaunches a job, opens no window and answers only this PC (127.0.0.1). One snapshot at
most every 10 s, whatever the number of open pages; queue scripts, specs, folder counts and log tails are cached until their files change.
Speeds and finish times are only measured ones: the time between the newest alpha files of a running matte (or the "s a frame" its log
writes), the time per part of a running cut.

The saved list (the user, 2026-11-29: "é para salvar tudo sempre nunca perder o tracking de nenhum trabalho programado"): every job any
queue script on disk puts in line, of any age, and every job seen running is kept in build/status-app/saved-list.json for good (a backup
copy beside it, hourly). Nothing is ever taken off it: a job only moves between running, in line, still to do and done. The reader records
every 30 s while it runs, page open or not; that file is the only thing it writes. --saved-list names another file (a test copy).
--once prints one snapshot as JSON (and records it) and exits.
"""
import argparse
import ast
import ctypes
import glob
import importlib.util
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import threading
import time
import traceback
import webbrowser
from ctypes import wintypes
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# the line the app owns (governor.py): the user's order, one matte and one cut, every job saved
_gs = importlib.util.spec_from_file_location("governor", os.path.join(os.path.dirname(os.path.abspath(__file__)), "governor.py"))
_gov = importlib.util.module_from_spec(_gs)
_gs.loader.exec_module(_gov)
_rs = importlib.util.spec_from_file_location("ready_to_cook", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ready_to_cook.py"))
_rtc = importlib.util.module_from_spec(_rs)
_rs.loader.exec_module(_rtc)
_rtc_at = os.path.getmtime(_rs.origin)
COOK_BUTTON = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "build", "video-cut", "cook-button.py")
COOK_LOG = COOK_BUTTON.replace(".py", ".log")


def ready_cook(procs, now, cards=()):
    """The "Ready to cook" list (the user, 2026-12-07: "deixa uma sessão de ready to cook com quais arquivos vão acumulando para não se
    perder"): what waits for the cook, whether a cook runs now and how far it is (the user, 2026-12-08: "não atualiza o card de cooking")."""
    global _rtc, _rtc_at
    # ready_to_cook.py read again when it changes on disk (the user, 2026-12-09 10:36 PM: "agora a informação de cook simplesmente
    # sumiu": another agent fixed a KeyError in it at 10:11 PM, and the app kept the copy it loaded at 9:40 PM)
    try:
        at = os.path.getmtime(_rs.origin)
        if at != _rtc_at:
            m = importlib.util.module_from_spec(_rs)
            _rs.loader.exec_module(m)
            _rtc, _rtc_at = m, at
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}
    try:
        r = _rtc.cached()
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}
    cooking = [p for p in procs if (p.get("name") or "").lower() == "cooker.exe" or "cook-button.py" in (p.get("cmd") or "")]
    ck = next((c for c in cards if c.get("act") == "Cook" or c.get("kind") == "cook" or c.get("unit") in ("Cook", "Cook Button")), None)
    progress = None
    if ck and cooking:
        fin = ck.get("finishAt") or next((f[1] for f in ck.get("facts") or [] if f[0] == "Done at about"), None)
        progress = {"text": ck.get("now") or ck.get("short") or "", "pct": ck.get("pct"), "done": ck.get("done"),
                    "total": ck.get("total"), "label": ck.get("label"), "finish": fin}
    g, s = r["ground"], r["sprites"]
    # ON THE WAY (the user, 12-10 7:18 PM: "eu quero que ela fiquem no app na sessão de cook"): a live job whose script writes its units
    # into build/video-cut/deferred-apply.jsonl when its cuts end shows here from the start, with what it is doing now
    coming = []
    for p in procs:
        jp = (p.get("job") or {}).get("path") or ""
        if not jp or "cook-button" in jp or not jp.endswith(".py"):
            continue
        try:
            src = open(jp if os.path.isabs(jp) else os.path.join(ROOT, jp), encoding="utf-8", errors="replace").read()
        except OSError:
            continue
        if "deferred-apply.jsonl" not in src:
            continue
        stem = os.path.splitext(os.path.basename(jp))[0]
        c = next((c for c in cards if c.get("pid") == p["pid"]), None) or {}
        name = SCRIPT_UNITS.get(stem) or c.get("unit") or stem
        if any(x["unit"] == name for x in coming):
            continue
        coming.append({"unit": name, "now": (c.get("short") or c.get("now") or "").strip(), "pct": c.get("pct"),
                       "waiting": c.get("state") == "waiting"})
    # WHAT THIS COOK ALREADY PUT IN THE GAME stays on the list, marked with its time (12-13 4:16 PM: the cook packed the Estalagem
    # table, the tall grass and the Farmlands wheat first and they left the list at once, the user: "o cook pode estar rodando mas
    # ainda nao lista os objetos 3D que estao na lista isso nao e aceitavel"): while a cook runs and for an hour after it ends
    cooked = []
    try:
        def _dec(b):        # the cook's log mixes UTF-8 and the console's cp1252 ("Estalagem � mesa" never matched its label)
            try:
                return b.decode("utf-8")
            except UnicodeDecodeError:
                return b.decode("cp1252", errors="replace")
        with open(COOK_LOG, "rb") as fh:
            lines = [_dec(b) for b in fh.read().splitlines()[-20000:]]
        ends = [i for i, ln in enumerate(lines) if re.match(r"\d\d:\d\d [AP]M cook: fim", ln)]
        if cooking:
            sec = lines[(ends[-1] + 1) if ends else 0:]
        elif ends and now - os.path.getmtime(COOK_LOG) < 3600:
            sec = lines[(ends[-2] + 1) if len(ends) > 1 else 0:ends[-1]]
        else:
            sec = []
        with open(_rtc.MESH_JOBS, encoding="utf-8") as fh:
            known = {j["label"]: j for j in json.load(fh)}
        waiting = {j["label"] for j in r["meshes"]}
        for ln in sec:
            x = re.match(r"(\d\d:\d\d [AP]M) modelos 3D: (.+)$", ln)
            if not x or x.group(2).startswith(("revis", "dispon")) or x.group(2) in waiting:
                continue
            j = known.get(x.group(2)) or {}
            if not any(c["label"] == x.group(2) for c in cooked):
                cooked.append({"label": x.group(2), "model": j.get("model", ""), "pack": j.get("pack", ""),
                               "cookedAt": x.group(1).lstrip("0")})
    except (OSError, ValueError, KeyError):
        pass
    return {"cooking": bool(cooking), "anything": _rtc.anything(r), "progress": progress, "coming": coming,
            "meshes": [{"label": j["label"], "model": j["model"], "pack": j["pack"]} for j in r["meshes"]] + cooked,
            "ground": {"pack": g["pack"], "packAt": clock(g["packAt"], now) if g["packAt"] else None, "count": len(g["files"]),
                       "files": g["files"][:40]},
            "sprites": {"pack": s["pack"], "packAt": clock(s["packAt"], now) if s["packAt"] else None,
                        "units": [{"heroes": u["heroes"], "sets": u["sets"], "since": clock(u["since"], now)} for u in s["units"]],
                        "manifestNewer": s["manifestNewer"], "recutCount": len(s["recut"]),
                        "recut": [{"set": x["set"], "clip": x["clip"], "at": clock(x["at"], now)} for x in s["recut"][:40]]}}


def _job_stem(k):
    return (re.findall(r"([\w.\-]+)\.py\b", k or "") or [""])[-1]


def _job_text(k):
    m = re.findall(r"([A-Za-z]:[\\/][^\s\"']+?\.py|build[\\/][^\s\"']+?\.py)", k or "")
    p = m[-1] if m else ""
    p = p if os.path.isabs(p) else os.path.join(ROOT, p)
    try:
        return open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return ""


def job_deps(k, live):
    """The live jobs this job's script waits for: its script names their script (neera-walk12.py waits while neera-fall-front-hr runs;
    summon-update-pack.py while greater-familiar-after-matte runs)."""
    src, mine = _job_text(k), _job_stem(k)
    return [o for o in live if o != k and _job_stem(o) and _job_stem(o) != mine and re.search(_dep_name(o), src)]


GENERIC_STEMS = {"run", "main", "go", "job", "jobs", "apply", "cut", "matte", "start", "all", "do", "task", "after-matte"}


def _dep_name(o):
    """How a script names the job it waits for. A plain-word script name (kael-v4-actions\\run.py) counts only with its folder:
    vossex.py says "subprocess.run" and play put both Kael jobs ahead of VossEX (the user, 12-08 6:30 PM: "cade o VOSSEX na prioridade")."""
    stem = _job_stem(o)
    if stem.lower() in GENERIC_STEMS or len(stem) <= 3:
        folder = (re.findall(r"([\w.\-]+)[\\/]" + re.escape(stem) + r"\.py\b", o or "") or [""])[-1]
        if not folder:
            return r"(?!x)x"            # never matches
        return r"(?<![\w\-])" + re.escape(folder) + r"[\\/]+" + re.escape(stem) + r"(?![\w\-])"
    return r"(?<![\w\-])" + re.escape(stem) + r"(?![\w\-])"


def play_chain(keys):
    """Play on a job that waits for another job inside its own script (Summon Update Pack waits for the Greater Familiar's job to end,
    its up/down part for summon-update-pack.py) did nothing: the job it waits for stayed behind in the line (the user, 2026-12-07
    10:00 PM: "TODA VEZ QUE EU APERTO O BOTÃO DE START ELE FINGE QUE VAI COMEÇAR DEPOIS PARA"). Play now puts the jobs it waits for
    first, then it: a job waits for another when its script names that job's script (greater-familiar-after-matte, summon-update-pack)."""
    live = [e["key"] for e in _gov.load_order()["jobs"] if e.get("live")]
    stem = _job_stem
    out, seen = [], set()

    def add(k, depth):
        if k in seen or depth > 6:
            return
        seen.add(k)
        for o in job_deps(k, live):
            add(o, depth + 1)
        out.append(k)

    for k in keys:
        add(k, 0)
    if len(out) > len(keys):
        _gov.log(f"play: it waits for {[stem(k) for k in out if k not in keys]}: they go first, then it")
    return out


def start_cook():
    """The Cook button: starts build/video-cut/cook-button.py hidden (its words in cook-button.log); never a second one while a cook runs."""
    out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq Cooker.exe", "/NH"], capture_output=True, text=True, creationflags=0x08000000).stdout
    busy = "cooker.exe" in out.lower()
    q = "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | Where-Object { $_.CommandLine -match 'cook-button' } | Measure-Object | % Count"
    mine = subprocess.run(["powershell", "-NoProfile", "-Command", q], capture_output=True, text=True, creationflags=0x08000000).stdout.strip()
    if busy or (mine.isdigit() and int(mine) > 0):
        return {"started": False, "why": "a cook is running now"}
    log = open(COOK_LOG, "a", encoding="utf-8")
    p = subprocess.Popen([sys.executable.replace("pythonw.exe", "python.exe"), "-u", "-I", COOK_BUTTON], cwd=ROOT, stdout=log,
                         stderr=subprocess.STDOUT, creationflags=0x08000000 | 0x00000200, close_fds=True)
    _rtc._cache["r"] = None
    _gov.log(f"the user pressed Cook: cook-button.py pid {p.pid} cooks everything ready to cook")
    return {"started": True, "pid": p.pid}

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
VC = os.path.join(ROOT, "build", "video-cut")
NOTES = os.path.join(ROOT, "build", "RODANDO.md")
SNAPSHOT_EVERY = 10.0      # seconds: the page asks every 15 s; more pages never mean more work
NC = os.path.normcase


_mt = {}


def matte_tek_name(out):
    """Which matte this folder gets, in words ("MatAnyone 2 (graphics card)"), by the one rule in tools/scripts/sprites/matte_tek.py."""
    try:
        p = os.path.join(ROOT, "tools", "scripts", "sprites", "matte_tek.py")
        if _mt.get("at") != os.path.getmtime(p):
            spec = importlib.util.spec_from_file_location("matte_tek", p)
            m = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(m)
            _mt.update(at=os.path.getmtime(p), m=m)
        m = _mt["m"]
        return m.NAMES[m.matte_tek(str(out).replace(ROOT + os.sep, "").replace(NC(ROOT) + os.sep, ""))]
    except Exception:  # noqa: BLE001
        return None


def real_names(root, unit, anim):
    """The unit and move a matte folder really is (the user, 12-10: "eu quero nomes de verdade"; "carnivorous is not updating the
    status": the Sapling's idle showed as the Plant's)."""
    low = NC(str(root)).replace("\\", "/")
    unit = next((v for k, v in (("planta-og", "Carnivorous Plant"), ("sapling-og", "Sapling"), ("goose", "Three Headed Goose"),
                                ("horror", "Mid Horror"), ("aldric", "Aldric"), ("voss-ex", "Voss EX")) if k in low), unit)
    anim = {"attcast": "attack and cast", "lash": "tendril lash", "vapor": "poison vapor", "hitdeath": "hit and death",
            "walkatk": "walk and attack", "att": "attack", "item": "use item", "hitfall": "hit and fall"}.get(
        os.path.basename(os.path.normpath(str(root))).lower(), anim)
    return unit, anim


def gpu_phase(out, first, last):
    """Where the graphics card's matte of this clip is (SAM2 masks, then the model), from its files: (text, done, total) or None."""
    total = last - first + 1
    try:
        st = json.load(open(os.path.join(out, "gpu-matte.json"), encoding="utf-8"))
    except (OSError, ValueError):
        st = {}
    model = str(st.get("model") or "")
    if model.endswith("-running"):
        name = ("Junto: " + str(st.get("step") or "") if model.startswith("junto") else
                "VideoMaMa" if "videomama" in model else "MatAnyone 2")
        if st.get("window") and st.get("windowNo"):
            name += f" · window {st['windowNo']}/{st.get('windows')} · frames {st['window'][0]}–{st['window'][-1]}"
        if st.get("stage"):
            name += " · " + str(st["stage"])
        if st.get("window") and st.get("windowNo"):
            name += f" · window {st['windowNo']}/{st.get('windows')} · frames {st['window'][0]}–{st['window'][-1]}"
        if st.get("stage"):
            name += " · " + str(st["stage"])
        return f"{name} on the graphics card", int(st.get("progress") or 0), total
    if model and not model.endswith("-running") and len(st.get("done") or []) >= total:
        return None
    try:
        n = sum(1 for f in os.listdir(out) if f.startswith("alpha-sam2-"))
    except OSError:
        n = 0
    if n:
        return ("SAM2 guide masks on the graphics card" if n < total else "SAM2 masks done; the model is loading on the graphics card"), \
            0 if n >= total else n, total
    return None


_ctd = {"at": 0, "rows": []}


def cuts_ready(job_keys, now):
    """CUTS TO DO, clip by clip (the user, 12-10 4:58 PM: "então deveria ter indo para lista de cuts"): every clip whose matte on the
    graphics card is whole (gpu-matte.json: all frames, one method) and whose job is still in line (its cut comes after its mattes).
    A clip belongs to a job when the job's script names the clip's folder. Read once a minute."""
    if now - _ctd["at"] < 60:
        return _ctd["rows"]
    texts = []
    for k in job_keys:
        for p in re.findall(r"[A-Za-z]:\\[^\"\s]*?\.py\b|[\w./\\-]+\.py\b", str(k)):
            p = p if os.path.isabs(p) else os.path.join(ROOT, p)
            try:
                t = open(p, encoding="utf-8", errors="replace").read().replace("\\", "/")
            except OSError:
                continue
            # only a job that really cuts (the cutter video_sprite.py in its code) has cuts to do (12-12 7:55 PM, the list showed 27
            # "waiting for their cut" from lobos-magias-fx and neera armas-so, which only matte and say "nothing cut")
            if "video_sprite" in t:
                texts.append(t)
    rows = []
    vc = os.path.join(ROOT, "build", "video-cut")
    for root, _d, files in os.walk(vc):
        if "gpu-matte.json" not in files or "gpu-matte-test" in root:
            continue
        try:
            st = json.load(open(os.path.join(root, "gpu-matte.json"), encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if str(st.get("model") or "").endswith("-running") or not st.get("done") or now - os.path.getmtime(os.path.join(root, "gpu-matte.json")) > 2 * 86400:
            continue
        rel = os.path.relpath(root, vc).replace("\\", "/")
        top = rel.split("/")[0]
        if "/_" in rel:      # a piece of a junção (_corpo-matanyone2, _armas-so-videomama): never cut by itself
            continue
        # the clip's own folder named in the cutting job, never only its top folder (a script naming build/video-cut/remake-zero
        # listed all 89 clips under it, 12-12 8 PM)
        if not any(re.search(re.escape(rel) + r"(?![\w-])", t) for t in texts):
            continue
        unit, anim = real_names(root, None, None)
        if not anim:
            anim = matte_names(NC(os.path.normpath(root)))[1] or os.path.basename(root)
        rows.append({"unit": unit or top, "move": anim, "frames": len(st["done"]),
                     "model": {"videomama": "VideoMaMa", "matanyone2": "MatAnyone 2",
                               "junto": "MatAnyone 2 + VideoMaMa, juntos"}.get(st.get("model"), st.get("model")),
                     "at": clock(os.path.getmtime(os.path.join(root, "gpu-matte.json")), now)})
    rows.sort(key=lambda r: (r["unit"], r["move"]))
    _ctd.update(at=now, rows=rows)
    return rows


def matte_actual(out, done):
    """What this folder's matte REALLY is, from its files, not from the rule (the user, 12-10 4 PM: Aldric's Buff said "MatAnyone 2
    (graphics card)" while BiRefNet ran on the processor, started before the switch): alpha frames with no gpu-matte.json and no
    SAM2 guide = the old BiRefNet on the processor."""
    gpu = os.path.exists(os.path.join(out, "gpu-matte.json")) or os.path.exists(os.path.join(out, "alpha-sam2-0000.png")) or \
        any(n.startswith("alpha-sam2-") for n in (os.listdir(out) if os.path.isdir(out) else [])[:4000])
    rule = matte_tek_name(out)
    if done and not gpu and rule and "birefnet" not in rule.lower():
        return "BiRefNet (processor) — the old matte, not the new one; it is done again on the graphics card before its cut"
    return rule


def remake_log(script, now):
    """A remake do zero job's own registro.log beside its script ("<clip>: N frames on <model> into <folder>", "<clip>: matte done in
    X min"), plus the live window count of the clip matting now (its gpu-matte.json): {done, total, clipNow, model}; the user 12-11
    3:56 AM: "cade o progresso do cao zumbi", "faz ele ler sempre, importantíssimo, é a razão do app existir"."""
    p = os.path.join(os.path.dirname(script if os.path.isabs(script) else os.path.join(ROOT, script)), "registro.log")
    if not os.path.exists(p):
        return None
    lines = open(p, encoding="utf-8", errors="replace").read().splitlines()[-400:]
    start = max((i for i, ln in enumerate(lines) if re.search(r": começa\s*$", ln)), default=None)
    if start is None:
        # a test job's log ("teste começa", "<model>: matte pronta em X min", then "corte exit" / "teste pronto"): when its mattes are
        # done and its cut has not run, the card says so (the user, 12-11 7:20 AM: the Neera B card said "Mattes", 0%, "not started yet"
        # with its matte done at 6:08)
        t0 = max((i for i, ln in enumerate(lines) if re.search(r"\bteste começa\s*$", ln)), default=None)
        if t0 is None:
            return None
        # while its mattes run: the frames done of each matte it declares (TEST_MATTES), the one matting now with its window (the
        # user, 12-11 8 AM, the Garam test card said "working, 0%" with two of its mattes done: "essa porra ainda não mostra status")
        try:
            sp = script if os.path.isabs(script) else os.path.join(ROOT, script)
            tm = re.search(r"^TEST_MATTES\s*=\s*(\[.*\])\s*$", open(sp, encoding="utf-8", errors="replace").read(), re.M)
            rows = json.loads(tm.group(1)) if tm else []
        except (OSError, ValueError):
            rows = []
        if rows:
            r, d_all, t_all = {}, 0, 0
            for rel, n in rows:
                t_all += int(n)
                try:
                    st = json.load(open(os.path.join(ROOT, "build", "video-cut", "remake-zero", rel, "gpu-matte.json"), encoding="utf-8"))
                except (OSError, ValueError):
                    continue
                if str(st.get("model") or "").endswith("-running"):
                    d_all += min(int(n), int(st.get("progress") or 0))
                    r["clipNow"], r["model"] = rel.split("/", 1)[-1].replace("/", " "), str(st["model"])[:-8]
                    if st.get("windows"):
                        r["window"] = f"{st.get('windowNo')} of {st.get('windows')}"
                else:
                    d_all += min(int(n), len(st.get("done") or []))
            if d_all < t_all:
                r.update(done=d_all, total=t_all)
                return r
        rest = lines[t0:]
        ready = [ln for ln in rest if re.search(r"matte pronta", ln)]
        if ready and not any(re.search(r"corte exit|teste pronto", ln) for ln in rest):
            at = re.search(r"(\d+:\d\d [AP]M)", ready[-1])
            return {"done": 1, "total": 2, "mattesDone": True, "test": True, "readyAt": at.group(1) if at else ""}
        return None
    clips, done_clips = {}, set()
    for ln in lines[start:]:
        m = re.search(r"\d [AP]M (\S+): (\d+) frames on (\S+) into (.+?)\s*$", ln)
        if m:
            clips[m.group(1)] = (int(m.group(2)), m.group(3), m.group(4))
        m = re.search(r"\d [AP]M (\S+): matte done", ln)
        if m:
            done_clips.add(m.group(1))
    total = 0
    try:
        mw = re.search(r"^MATTE_WORK\s*=\s*(\[.*?\])\s*(?:#.*)?$", open(script, encoding="utf-8", errors="replace").read(), re.M)
        total = sum(int(n) for _, n in json.loads(mw.group(1))) if mw else 0
    except (OSError, ValueError, TypeError):
        total = 0
    total = max(total, sum(n for n, _, _ in clips.values()))
    if not total:
        return None
    done = sum(clips[c][0] for c in done_clips if c in clips)
    r = {"done": done, "total": total}
    for c, (n, model, folder) in clips.items():
        if c in done_clips:
            continue
        r["clipNow"], r["model"] = c, model
        g = os.path.join(ROOT, folder, "gpu-matte.json")
        try:
            st = json.load(open(g, encoding="utf-8"))
            if str(st.get("model") or "").endswith("-running"):
                r["done"] = done + min(n, int(st.get("progress") or 0))
                r["window"] = f"{st.get('windowNo')} of {st.get('windows')}"
        except (OSError, ValueError, TypeError):
            pass
    if done >= total and not r.get("clipNow"):
        r["mattesDone"] = True
    return r


def clips_log(script, now):
    """A body + missing-parts job that goes clip by clip (lurking-horror.py, 12-12 8:15 PM, "i need the update on that lurking
    horror": its card said only "Matte (video_matte_gpu)"). The clips are the script's tuples ("name", "video.mp4", ..., first, last,
    ...); its log (<script>.log) says "starts:", then per clip "<name> (<video>) frames a-b", "<name>-ma (matanyone2) a-b: Ns",
    "<name>-mama (videomama) a-b: Ns", "<name>: PNGs ready". Frames of whole clips done, the clip at work weighted by its steps
    (MatAnyone 2 is quick, VideoMaMa is most of it). {done, total, clipNow, model, finish, clipsDone, clips}; None for other jobs."""
    sp = script if os.path.isabs(script) else os.path.join(ROOT, script)
    try:
        src = open(sp, encoding="utf-8", errors="replace").read()
        lines = open(os.path.splitext(sp)[0] + ".log", encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return None
    clips = [(m.group(1), int(m.group(3)) - int(m.group(2)) + 1)
             for m in re.finditer(r'^\s+\("([\w-]+)",\s*"[^"]+\.mp4",\s*"[^"]*",\s*(\d+),\s*(\d+)', src, re.M)]
    start = max((i for i, ln in enumerate(lines) if re.search(r"\bstarts:", ln)), default=None)
    if not clips or start is None:
        return None
    size = dict(clips)
    total = sum(n for _, n in clips)
    whole, cur, step, model, t0 = set(), None, 0.0, None, None
    mt = re.match(r"(\d\d/\d\d \d\d:\d\d:\d\d [AP]M)", lines[start])
    if mt:
        try:
            t0 = datetime.strptime(f"{datetime.now().year}/{mt.group(1)}", "%Y/%m/%d %I:%M:%S %p").timestamp()
        except ValueError:
            t0 = None
    for ln in lines[start + 1:]:
        m = re.search(r"[AP]M\s+([\w-]+) \([^)]*\.mp4\) frames \d+-\d+", ln)
        if m and m.group(1) in size:
            cur, step, model = m.group(1), 0.0, "MatAnyone 2"
            if not whole:       # the pace from the first clip's start: before it, the run only waited its turn in the line
                mt = re.match(r"(\d\d/\d\d \d\d:\d\d:\d\d [AP]M)", ln)
                if mt:
                    try:
                        t0 = datetime.strptime(f"{datetime.now().year}/{mt.group(1)}", "%Y/%m/%d %I:%M:%S %p").timestamp()
                    except ValueError:
                        pass
            continue
        m = re.search(r"\s([\w-]+)-ma \(matanyone2\) \d+-\d+: \d+s", ln)
        if m and m.group(1) == cur:
            step, model = 0.1, "VideoMaMa"
        m = re.search(r"\s([\w-]+)-mama \(videomama\) \d+-\d+: \d+s", ln)
        if m and m.group(1) == cur:
            step, model = 0.9, None
        m = re.search(r"\s([\w-]+): PNGs ready", ln)
        if m and m.group(1) in size:
            whole.add(m.group(1))
            if m.group(1) == cur:
                cur = None
    done = sum(size[c] for c in whole) + (size[cur] * step if cur else 0)
    r = {"done": int(done), "total": total, "clipsDone": len(whole), "clips": len(clips), "model": model,
         "clipNow": (f"{cur} (clip {len(whole) + 1} of {len(clips)})" + (", making its transparent PNGs" if step >= 0.9 else ""))
         if cur else None}
    if t0 and done > 0 and done < total:
        r["finish"] = now + (total - done) * (now - t0) / done
    return r


def matte_steps_log(script, now):
    """A matte job whose log says "começa:" and then one line per matte it finishes ("<folder> videomama|matanyone2 <a>-<b>: <s>s",
    garam-todo-mama.py), with its whole work declared in the script (MATTE_WORK = [[name, frames], ...], one row per matte); the user,
    12-12 4:35 AM: "esse garam não anda, não atualiza no app" (its card said 0 % for 8 h while it matted clip after clip).
    {done, total, clipNow, model, finish}; None for any other job."""
    sp = script if os.path.isabs(script) else os.path.join(ROOT, script)
    lp = os.path.splitext(sp)[0] + ".log"
    try:
        src = open(sp, encoding="utf-8", errors="replace").read()
        mw = re.search(r"^MATTE_WORK\s*=\s*(\[.*?\])\s*(?:#.*)?$", src, re.M | re.S)
        total = sum(int(n) for _, n in json.loads(mw.group(1))) if mw else 0
        lines = open(lp, encoding="utf-8", errors="replace").read().splitlines()
    except (OSError, ValueError, TypeError):
        return None
    start = max((i for i, ln in enumerate(lines) if re.match(r"\d\d:\d\d:\d\d [AP]M começa:", ln)), default=None)
    if not total or start is None:
        return None
    done, secs, last, span = 0, 0.0, "", 0
    timed = 0
    for ln in lines[start:]:
        m = re.search(r"\s(\S+) (videomama|matanyone2) (\d+)-(\d+): (\d+)s\s*$", ln)
        if m:
            done += int(m.group(4)) - int(m.group(3)) + 1
            timed += int(m.group(4)) - int(m.group(3)) + 1
            secs += float(m.group(5))
        # a matte already made before this run ("<folder>: já feito (<model>)") counts as done too (the user, 12-12 10:45 AM: "its all
        # forzen": the card said 0 of 6819 while the run skipped the mattes already made and wrote their PNGs)
        if re.search(r":\s+j\S+ feito \((videomama|matanyone2)\)\s*$", ln):
            done += span
        m = re.search(r"^\d\d:\d\d:\d\d [AP]M\s+(Garam|lobisomem) (\S+) \(.*?\)\s+(\d+)-(\d+)\s*$", ln) or \
            re.search(r"^\d\d:\d\d:\d\d [AP]M\s+(Garam|lobisomem) (\S+) \(", ln)
        if m:
            last = f"{m.group(1)} {m.group(2)}"
            span = int(m.group(4)) - int(m.group(3)) + 1 if m.lastindex and m.lastindex >= 4 else 0
    r = {"done": min(done, total), "total": total}
    tail = lines[-1] if lines else ""
    live = None
    for g in glob.glob(os.path.join(VC, "remake-zero", "teste-partes", "*", "*", "gpu-matte.json")):
        try:
            if now - os.path.getmtime(g) > 900:
                continue
            with open(g, "rb") as fh:        # read and closed at once: the matte replaces this file while it runs
                st = json.loads(fh.read().decode("utf-8"))
        except (OSError, ValueError):
            continue
        if str(st.get("model") or "").endswith("-running"):
            live = (os.path.basename(os.path.dirname(g)), st)
    if live:
        st = live[1]
        r["done"] = min(total, done + int(st.get("progress") or 0))
        r["model"] = "VideoMaMa" if "videomama" in str(st["model"]) else "MatAnyone 2"
        r["clipNow"] = f"{last} ({live[0]}): {int(st.get('progress') or 0)} of {st.get('of') or '?'} frames" + \
            (f", window {st.get('windowNo')} of {st.get('windows')}" if st.get("windows") else "")
    elif re.search(r"waiting for the heavy turn", tail):
        r["clipNow"] = "waiting its turn in the matte line"
    elif last and re.search(r"((videomama|matanyone2) \d+-\d+: \d+s|j\S+ feito \((videomama|matanyone2)\))\s*$", tail):
        r["clipNow"] = f"{last}: both mattes done, making its transparent PNGs (processor)"
    elif last and re.search(r"PNGs prontos", tail):
        r["clipNow"] = f"{last}: PNGs done, the next clip starts"
    elif last:
        r["clipNow"] = f"{last}: SAM2 masks / the model loading on the graphics card"
    if timed and secs and done < total:
        r["finish"] = now + (total - done) * secs / timed
    return r


def clock_hm(hms):
    """'16:20:08' -> '4:20 PM' (the time of a log line, his way)."""
    try:
        h, m = int(hms[:2]), int(hms[3:5])
    except ValueError:
        return hms
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def mateforu_fase(p, now, argv=None):
    """A MateforU test run (MateforU/rodar_faseN.py; the user, 12-12 11:25 AM: "eu preciso do status nesse tipo de trabalho tbm": its
    card said 0 % for 6 h 39 min). Its clips are the script's CLIPES names; its log saidas/faseN/log.txt says "<clip>: comeca",
    "<clip>: N quadros ... lidos", "<clip>: passada 1|2: quadro t/T", "<clip>: fim:" / "ja feito", "FIM". Two passes a clip.
    {done, total (clips), pct, clipNow, finish, waiting}; None for any other job."""
    # any MateforU run script (rodar_fase1.py, and a unit's own run, rodar_<unit>.py): its log is <its --saida>/log.txt
    m = re.search(r"Matefor?U/rodar_(?:fase(\d+)|[\w-]+)\.py$", (p or "").replace("\\", "/"), re.I)
    if not m:
        return None
    sp = p if os.path.isabs(p) else os.path.join(ROOT, p)
    # its own output folder: "--saida <dir>" when it was given one (the second run wrote saidas\fase1-v2, and the card read the first
    # run's ended log; the user, 12-12 1:42 PM: "as fases do mateforu não estao atualizando no app")
    av = [str(a) for a in (argv or [])]
    out = next((av[i + 1] for i, a in enumerate(av[:-1]) if a == "--saida"), None) or \
        next((a.split("=", 1)[1] for a in av if a.startswith("--saida=")), None)
    out = out.strip('"') if out else os.path.join(os.path.dirname(sp), "saidas", f"fase{m.group(1) or ''}" if m.group(1) else
                                                  re.sub(r"^rodar_", "", os.path.splitext(os.path.basename(sp))[0]))
    lp = os.path.join(out if os.path.isabs(out) else os.path.join(os.path.dirname(sp), out), "log.txt")
    try:
        names = re.findall(r'^\s+\("([\w.-]+)",', open(sp, encoding="utf-8", errors="replace").read(), re.M)
        lines = open(lp, encoding="utf-8", errors="replace").read().splitlines()
    except OSError:
        return None
    if not names:
        return None
    start = max((i for i, ln in enumerate(lines) if "esperando a vez do matte" in ln), default=0)
    lines = lines[start:]
    done, cur, frac, T, got, t0 = set(), None, 0.0, 0, None, None
    for ln in lines:
        x = re.match(r"(\d\d):(\d\d):(\d\d) (.*)$", ln)
        if not x:
            continue
        body = x.group(4)
        if body.startswith("vez do matte recebida"):
            got = ln[:8]
        c = re.match(r"([\w.-]+): (.*)$", body)
        if not c or c.group(1) not in names:
            continue
        n, what = c.group(1), c.group(2)
        if what.startswith(("fim:", "ja feito")):
            done.add(n)
            cur, frac = None, 0.0
        elif what.startswith(("comeca", "continua de onde parou")):
            # a clip picked up where it stopped (12-13 4:19 PM, after the restart: the card lost its frame line, the user: "eu nunca
            # vou aceitar menos informação")
            cur, frac, T = n, 0.0, 0
        elif n == cur:
            q = re.match(r"(?:retomando: )?passada (\d)(?::| continua do) quadro (\d+)/(\d+)", what)
            if q:
                T = int(q.group(3))
                frac = (int(q.group(1)) - 1) / 2 + int(q.group(2)) / int(q.group(3)) / 2
                cur_txt = f"{n}: pass {q.group(1)} of 2, frame {q.group(2)} of {q.group(3)} (at {clock_hm(ln[:8])})"
            elif re.match(r"\d+ quadros", what):
                T = int(what.split()[0])
    total = len(names)
    prog = len(done) + (frac if cur else 0)
    r = {"done": len(done), "total": total, "pct": round(100 * prog / total), "waiting": got is None and not done and cur is None,
         "out": os.path.dirname(lp), "results": []}
    # each clip it finished: its own report (relatorio.json "resumo": frames approved of all, the clip's verdict) and its check video
    # (the user, 12-12 5:30 PM: "gostaria de uma integração maior entre os dois apps": app de status + MateforU)
    for n in names:
        if n not in done:
            continue
        cd = os.path.join(os.path.dirname(lp), n)
        try:
            with open(os.path.join(cd, "relatorio.json"), encoding="utf-8") as fh:
                rel = json.load(fh)
        except (OSError, ValueError):
            continue
        rs = rel.get("resumo") or {}
        mp4 = os.path.join(cd, "conferencia.mp4")
        r["results"].append({"name": n, "ok": rs.get("aprovados"), "of": rs.get("total"), "verdict": rs.get("clipe"),
                             "secs": rel.get("segundos"), "video": mp4 if os.path.exists(mp4) else None})
    if r["waiting"]:
        r["clipNow"] = "waiting its turn in the matte line"
    elif cur:
        r["clipNow"] = cur_txt if frac else f"{cur}: reading its frames and the background"
    elif lines and lines[-1][9:].startswith("FIM"):
        r["clipNow"] = "all clips done"
    if got and 0 < prog < total:
        try:
            hh, mm, ss = (int(v) for v in got.split(":"))
            lt = time.localtime(now)
            began = time.mktime((lt.tm_year, lt.tm_mon, lt.tm_mday, hh, mm, ss, 0, 0, -1))
            if began > now:
                began -= 86400
            if now - began > 60:
                r["finish"] = now + (now - began) * (total - prog) / prog
        except ValueError:
            pass
    return r


def triposr_pieces(p, now):
    """A TripoSR props run (tools/scripts/models/build_*_triposr.py; the user, 12-12 ~2 AM: "o status não está atualizando"): its 3D
    pieces done of the pieces it makes. A piece is done when its blender.log in the script's STAGE folder has the JSON_END report.
    {done, total, per (s a piece), finish}; None for any other job."""
    # any script that runs TripoSR, whatever its name (12-13: build_handout.py showed only "Its own script (run)", the user: "estou
    # rodando tripo3D e nenhum sinal de aparecer no app")
    if not re.search(r"\.py$", p or ""):
        return None
    p = os.path.join(ROOT, p) if not os.path.isabs(p) else p
    try:
        src = open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    if "triposr" not in src.lower():
        return None
    st = re.search(r"^STAGE = ROOT / '([^']+)'", src, re.M)
    sp = re.search(r"^SPECS = \{\n(.*?)^\}", src, re.M | re.S)
    if not st or not sp:
        return None
    keys = re.findall(r"^\s+'([\w-]+)': \(", sp.group(1), re.M)
    if not keys:
        return None
    stage = os.path.join(ROOT, st.group(1))
    done, first, last = 0, None, None
    for key in keys:
        d = os.path.join(stage, key)
        if not os.path.isdir(d):
            continue
        first = min(first or os.path.getctime(d), os.path.getctime(d))
        lg = os.path.join(d, "blender.log")
        try:
            if b"JSON_END" in open(lg, "rb").read():
                done += 1
                last = max(last or 0, os.path.getmtime(lg))
        except OSError:
            pass
    r = {"done": done, "total": len(keys)}
    names = dict(re.findall(r"^\s+'([\w-]+)': \(.*'([^']+)'\),?\s*$", sp.group(1), re.M))
    going = next((k for k in keys if os.path.isdir(os.path.join(stage, k)) and
                  not os.path.exists(os.path.join(stage, k, "blender.log"))), None) or \
        next((k for k in keys if not os.path.isdir(os.path.join(stage, k))), None)
    if going and done < len(keys):
        r["pieceNow"] = names.get(going) or going
    if done and first and last and done < len(keys):
        r["per"] = (last - first) / done
        r["finish"] = now + (len(keys) - done) * r["per"]
    return r


def job_unit(job, stem=None):
    """The unit a job works on, for every card (the user, 2026-12-14: "TODOS OS CARDS PRECISAM DIZER EXATAMENTE QUAL UNIDADE"; "nenhum
    card me diz qual unidade"): from the video it reads (the folders under Desktop / Characters / Monsters, plus the move it writes:
    "Curset Treant CrossBow — idle"), else from the folder its script lives in ("lobo-cinza-invertidos-20261214\\refazer.py" -> "Lobo
    Cinza Invertidos"). None when its script already names a known unit."""
    stem = stem if stem is not None else script_stem(job.get("path") or job.get("script") or "")
    folder = os.path.basename(os.path.dirname(job.get("path") or "")).lower()
    if folder.startswith("vossex"):
        return "Voss EX"
    line = " ".join(a for a in (job.get("argv") or []))
    m = re.search(r'"?([A-Za-z]:[\\/][^"]*?\.(?:mp4|mov|webm|mkv))"?', line, re.I)
    if m:
        parts = re.split(r"[\\/]", m.group(1))
        i = next((k for k, x in enumerate(parts) if x.lower() in ("characters", "monsters")), None)
        if i is None:
            i = next((k for k, x in enumerate(parts) if x.lower() in ("desktop", "attachments")), None)
        who = " ".join(parts[i + 1:-1]) if i is not None else ""
        rest = line[m.end():].split()
        out = next((a.strip('"') for a in rest if re.search(r"[\\/]", a)), "")
        move = os.path.basename(out.rstrip("\\/")) if out else os.path.splitext(parts[-1])[0]
        if who:
            return f"{who} — {move}"
    if stem in SCRIPT_UNITS:
        return None
    if folder and folder not in ("video-cut", "build", "mateforu", "sprites", "scripts", "status-app", "tools", "emberengineb"):
        return unit_of_folder(re.sub(r"-\d{8}[a-z]?$", "", folder))
    return None


def argv_frames(job, now):
    """Any job whose arguments name an output folder and a first/last frame ("... C:\\...\\kael-idle-engine2 0 142"): the frames it has
    written there (alpha-*.png, else *.png, also in a png\\ subfolder) of last - first + 1, with its pace from the files' own times.
    The fallback that gives every card a frame-by-frame bar (the user, 2026-12-14)."""
    av = [a.strip('"') for a in (job.get("argv") or [])]
    nums = [int(a) for a in av if re.fullmatch(r"\d{1,5}", a)]
    dirs = [a for a in av if re.search(r"[\\/]", a) and not re.search(r"\.\w{2,4}$", a)]
    if len(nums) < 2 or not dirs:
        return None
    total = nums[1] - nums[0] + 1
    if total <= 0:
        return None
    for d in dirs:
        d = d if os.path.isabs(d) else os.path.join(ROOT, d)
        if not os.path.isdir(d):
            continue
        files = glob.glob(os.path.join(d, "alpha-*.png")) or glob.glob(os.path.join(d, "png", "*.png")) or glob.glob(os.path.join(d, "*.png"))
        r = {"done": min(len(files), total), "total": total, "folder": os.path.basename(d.rstrip("\\/"))}
        if len(files) >= 2:
            ts = sorted(os.path.getmtime(f) for f in files)
            recent = ts[-min(len(ts), 20):]
            if recent[-1] > recent[0] and now - ts[-1] < 1800:
                r["per"] = (recent[-1] - recent[0]) / (len(recent) - 1)
                r["finish"] = now + (total - r["done"]) * r["per"]
        return r
    return None


def quadros_log(script, now):
    """A CPU matte job that logs in Portuguese (vossex-engine2/refazer.py, 2026-12-14): its registro.log says "<N> clipes, <M> quadros",
    "<clip>: matte de <n> quadros", "<clip>: matte pronto em ..."; its <script>.out says "quadro i (<k> feitos, <s> s por quadro)" for
    the clip matting now. {done, total, clipNow, per, finish}; the user, 12-14: "eu não aguento mais esses cards sem informação nenhuma"."""
    sp = script if os.path.isabs(script) else os.path.join(ROOT, script)
    reg = os.path.join(os.path.dirname(sp), "registro.log")
    if not os.path.exists(reg):
        return None
    lines = open(reg, encoding="utf-8", errors="replace").read().splitlines()[-600:]
    start = max((i for i, ln in enumerate(lines) if re.search(r"\d+ clipes, \d+ quadros", ln)), default=None)
    if start is None:
        return None
    total = int(re.search(r"(\d+) clipes, (\d+) quadros", lines[start]).group(2))
    n_clips = int(re.search(r"(\d+) clipes", lines[start]).group(1))
    sizes, ready, now_clip = {}, set(), None
    for ln in lines[start:]:
        m = re.search(r"\s(\S+): matte de (\d+) quadros", ln)
        if m:
            sizes[m.group(1)] = int(m.group(2))
            now_clip = m.group(1)
        m = re.search(r"\s(\S+): matte (?:pronto|já feito|NÃO terminou)", ln)
        if m:
            ready.add(m.group(1))
    done = sum(n for c, n in sizes.items() if c in ready)
    per, live = None, 0
    if now_clip and now_clip not in ready:
        out = os.path.splitext(sp)[0] + ".out"
        try:
            with open(out, "rb") as f:
                f.seek(max(0, os.path.getsize(out) - 4000))
                tail = f.read().decode("utf-8", "replace").splitlines()
        except OSError:
            tail = []
        for ln in reversed(tail):
            m = re.search(r"\((\d+) feitos, ([\d.]+) s por quadro\)", ln)
            if m:
                live, per = int(m.group(1)), float(m.group(2))
                break
        done += min(live, sizes.get(now_clip, live))
    r = {"done": min(done, total), "total": total, "clipsDone": len(ready), "clips": n_clips}
    if now_clip and now_clip not in ready:
        r["clipNow"] = f"{now_clip} (clip {len(ready) + 1} of {n_clips}), {live} of {sizes.get(now_clip, '?')} frames"
    if per:
        r["per"] = per
        r["finish"] = now + (total - r["done"]) * per
    return r


def frames_log(p, now):
    """A job log that counts frames (wolves-mama.log: "HH:MM:SS PM start ...", "N clips, M frames", then "(x of M frames)" after each
    clip): {done, total, per (s a frame), finish}; None when there is no such log or it is over 3 h old."""
    p = os.path.join(ROOT, p) if not os.path.isabs(p) else p
    if not os.path.exists(p) or now - os.path.getmtime(p) > 3 * 3600:
        return None
    lines = open(p, encoding="utf-8", errors="replace").read().splitlines()[-400:]
    start = max((i for i, ln in enumerate(lines) if re.match(r"\d\d:\d\d:\d\d [AP]M start", ln)), default=None)
    if start is None:
        return None
    def at(ln):
        t = datetime.strptime(datetime.now().strftime("%Y/%m/%d ") + ln[:11], "%Y/%m/%d %I:%M:%S %p").timestamp()
        return t - 86400 if t > now + 60 else t

    total = done = 0
    t_last = None
    secs = 0.0
    before = 0     # the clips a restart found done ("<set> <clip>: already done"): their frames, read from each clip's gpu-matte.json
    for ln in lines[start:]:
        m = re.search(r"(\d+) clips, (\d+) frames", ln)
        if m:
            total = int(m.group(2))
        m = re.search(r"\s(\S+) (\S+): already done on", ln)
        if m:
            try:
                st = json.load(open(os.path.join(VC, f"{m.group(1)}-mama", m.group(2), "gpu-matte.json"), encoding="utf-8"))
                before += len(st.get("done") or [])
            except (OSError, ValueError):
                pass
        m = re.search(r"\((\d+) of (\d+) frames\)", ln)
        if m:
            done, total = int(m.group(1)), int(m.group(2))
            s = re.search(r":\s*(\d+(?:\.\d+)?)s\b", ln)       # the clip's own measured seconds ("base 0-142 +loop seam: 765s")
            if s:
                secs += float(s.group(1))
            try:
                t_last = at(ln)
            except ValueError:
                pass
    if not total:
        return None
    t0 = at(lines[start])
    # its "(x of N)" counts the clips found done too, but only once a clip is matted after the restart: until then, those clips
    done = max(done, before)
    r = {"done": done, "total": total}
    # the clip matting now, window by window (the user, 12-10 7:22 PM: "nao mostra mais o progresso que raiva"): its frames count too;
    # video_matte_gpu.py writes gpu-matte.json {"model": "videomama-running", "progress", "of"} after every window
    live = None
    for g in glob.glob(os.path.join(VC, "*-mama", "*", "gpu-matte.json")):
        try:
            if now - os.path.getmtime(g) > 900:
                continue
            st = json.load(open(g, encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if str(st.get("model") or "").endswith("-running") and st.get("of"):
            live = (os.path.basename(os.path.dirname(os.path.dirname(g))).replace("-mama", ""),
                    os.path.basename(os.path.dirname(g)), int(st.get("progress") or 0), int(st["of"]), st)
    if live:
        r["done"] = done + live[2]
        st = live[4]
        step = ""
        if st.get("windowStarted") and st.get("window"):     # the window running now and for how long (measured, never guessed)
            step = (f"; window {st.get('windowNo')} of {st.get('windows')} (frames {st['window'][0]}-{st['window'][1]}) running "
                    f"{int(now - st['windowStarted'])} s" + (f", the last one took {st['lastWindowSecs']:.0f} s" if st.get("lastWindowSecs") else ""))
        r["clipNow"] = f"{live[0]} {live[1]}: {live[2]} of {live[3]} frames of this clip{step}"
    else:
        # a clip just begun: no window has ended yet; its SAM2 masks (alpha-sam2-*) and src frames say how far it is
        dirs = [d for d in glob.glob(os.path.join(VC, "*-mama", "*")) if os.path.isdir(d) and now - os.path.getmtime(d) < 900
                and not os.path.exists(os.path.join(d, "gpu-matte.json"))]
        if dirs:
            d = max(dirs, key=os.path.getmtime)
            n_src = len(glob.glob(os.path.join(d, "src-*.png")))
            n_sam = len(glob.glob(os.path.join(d, "alpha-sam2-*.png")))
            name = f"{os.path.basename(os.path.dirname(d)).replace('-mama', '')} {os.path.basename(d)}"
            if n_src and n_sam < n_src:
                r["clipNow"] = f"{name}: SAM2 marking the figure, {n_sam} of {n_src} masks"
            elif n_src:
                r["clipNow"] = (f"{name}: SAM2 masks done ({n_sam}); VideoMaMa's first window running "
                                f"{int(now - os.path.getmtime(os.path.join(d, 'sam2-masks.json')))} s"
                                if os.path.exists(os.path.join(d, "sam2-masks.json")) else f"{name}: starting")
    # the pace from the clips' own measured seconds (the job waited its turn from 4:36 to 7:07 PM: from its start line the pace was
    # hours off); the old way only when the log has no seconds
    if done and secs:
        r["per"] = secs / done
        r["finish"] = now + max(0, total - r["done"]) * r["per"]
    elif done and t_last and t_last > t0:
        r["per"] = (t_last - t0) / done
        r["finish"] = max(now, t_last + (total - done) * r["per"])
    return r


def mark_what(pid):
    """What the governor's mark of this process says it is (build/heavy-turn/<pid>.json "what"), or ""."""
    try:
        with open(os.path.join(ROOT, "build", "heavy-turn", f"{int(pid)}.json"), encoding="utf-8") as f:
            return str(json.load(f).get("what") or "")
    except (OSError, ValueError, TypeError):
        return ""


def matte_mark(pid):
    """True when the governor's mark of this process (build/heavy-turn/<pid>.json) says it is a matte."""
    try:
        with open(os.path.join(ROOT, "build", "heavy-turn", f"{int(pid)}.json"), encoding="utf-8") as f:
            m = json.load(f)
        # a render / ForgeForU / 3D run is no matte even with kind "matte": it runs free, never held by the hour (12-15)
        return m.get("kind") == "matte" and bool(_gov._LINE_WHAT.search(str(m.get("what") or "")))
    except (OSError, ValueError, TypeError, AttributeError):
        return False


def cut_marks():
    """The governor's marks (build/heavy-turn/<pid>.json) that are cuts."""
    d = os.path.join(ROOT, "build", "heavy-turn")
    out = []
    try:
        for f in os.listdir(d):
            if re.fullmatch(r"\d+\.json", f):
                try:
                    with open(os.path.join(d, f), encoding="utf-8") as h:
                        if json.load(h).get("kind") == "cut":
                            out.append(f)
                except (OSError, ValueError):
                    pass
    except OSError:
        pass
    return out


def hour_now():
    """The governor's hour: "matte" or "cut" (None if it can't be read)."""
    try:
        return _gov.mode()
    except Exception:  # noqa: BLE001
        return None


def gpu_matte_bits(now):
    """The graphics-card mattes in the headline (the user, 2026-12-10 2 PM: "preciso de informação do andamento dos mattes no mama e
    matanyone"): the wolves' VideoMaMa run (build/video-cut/wolves-mama.log: "N clips, M frames" at its start, "(x of M frames)" after
    each clip) and every folder video_matte_gpu.py wrote in the last half hour (gpu-matte.json: model + frames done; src-*.png = all)."""
    out = []
    vc = os.path.join(ROOT, "build", "video-cut")
    fl = frames_log(os.path.join(vc, "wolves-mama.log"), now)
    if fl:
        b = f"VideoMaMa (graphics card), the two wolves: {fl['done']} of {fl['total']} frames, {round(100 * fl['done'] / fl['total'])}%"
        if fl.get("finish"):
            b += f", {fl['per']:.1f} s a frame, done about {clock(fl['finish'], now)}"
        out.append(b)
    try:
        for root, _dirs, files in os.walk(vc):
            if "gpu-matte.json" not in files or "gpu-matte-test" in root:
                continue
            j = os.path.join(root, "gpu-matte.json")
            if now - os.path.getmtime(j) > 1800:
                continue
            st = json.load(open(j, encoding="utf-8"))
            total = sum(1 for f in files if f.startswith("src-") and f.endswith(".png"))
            done = st.get("progress") or len(st.get("done", []))
            name = {"matanyone2": "MatAnyone 2", "videomama": "VideoMaMa", "videomama-running": "VideoMaMa",
                    "matanyone2-running": "MatAnyone 2", "junto": "Junto (MatAnyone 2 body + VideoMaMa weapons/effects)",
                    "junto-running": "Junto: " + str(st.get("step") or "")}.get(st.get("model"), st.get("model"))
            unit, anim = matte_names(NC(os.path.normpath(root)))      # real names (the user, 12-10: "eu quero nomes de verdade")
            unit, anim = real_names(root, unit, anim)
            who = f"{unit or os.path.basename(os.path.dirname(root))} — {anim or os.path.basename(root)}"
            ended = "" if str(st.get("model") or "").endswith("-running") else ", done"
            # in the cut hour the running matte is paused where it is: it read "25 of 144 frames" as if it worked (12-12 7:40 PM)
            if not ended and hour_now() == "cut":
                ended = ", paused for the cut hour"
            out.append(f"{who}: {name} (graphics card), {done} of {total} frames{ended}")
    except (OSError, ValueError):
        pass
    return out


# ------------------------------------------------------------------------------------------------------------------- words for people
def clock(ts, now):
    """12-hour clock, the day named when it is not today (the user reads 3:45 PM, never 15:45)."""
    if not ts:
        return None
    dt = datetime.fromtimestamp(ts)
    s = dt.strftime("%I:%M %p").lstrip("0")
    days = (dt.date() - datetime.fromtimestamp(now).date()).days
    if days == 0:
        return s
    if days == 1:
        return "tomorrow " + s
    if days == -1:
        return "yesterday " + s
    return f"{dt.strftime('%a %b')} {dt.day}, {s}"


def span(sec):
    sec = max(0, int(round(sec)))
    if sec < 60:
        return "under a minute"
    m = sec // 60
    if m < 60:
        return f"{m} min"
    h, m = divmod(m, 60)
    if h < 48:
        return f"{h} h {m:02d} min"
    return f"{h // 24} days {h % 24} h"


def cap(s):
    return s[:1].upper() + s[1:] if s else s


def titled(s):
    return " ".join(w[:1].upper() + w[1:] for w in re.sub(r"[-_]+", " ", s).split())


FOLDER_UNITS = {
    "garran-human": "Garam", "garam-r": "Garam", "garam": "Garam", "moonwarden-v01": "Garam", "neera": "Neera", "vespera": "Vespera",
    "vespera-src": "Vespera", "carnivorous-plant": "Carnivorous Plant", "sapling": "Sapling", "radiant-r": "Radiant Familiar",
    "ember-mushroom": "Ember Mushroom", "cave-troll": "Cave Troll", "horse": "Horse", "skeleton-warrior": "Skeleton Warrior",
    "deepground-beetle": "Deepground Beetle", "embered-vanguard": "Embered Vanguard", "isolde": "Isolde", "kael": "Kael",
    "aldric": "Aldric", "birolho-1": "Birolho", "birolho-legs": "Birolho Legs", "big-blue-ox": "Big Blue Ox",
    "bandit-horseman": "Bandit Horseman", "classic-boar": "Boar", "classic-stag": "Stag", "giant-beetle": "Giant Beetle",
    "giant-spider": "Giant Spider", "corrosive-slime": "Corrosive Slime", "ashes-crawler": "Ashes Crawler",
    "apparition-centre": "Apparition", "hypostasis": "Hypostasis", "telesm": "Telesm", "sickrat": "Sick Rat", "nekomata": "Nekomata",
    "omnieye": "Omnieye", "garran": "Garam", "voss": "Voss", "witch": "Witch", "bat": "Bat", "sahagin": "Sahagin",
    "garam-wolfa": "Garam Full Wolf", "garam-wolfb": "Garam Red Wolf", "garam-werewolf": "Garam Werewolf", "familiar-base": "Familiar Base",
    "garam-wolf-a": "Garam Full Wolf", "garam-wolf-b": "Garam Red Wolf", "isolde-veo-34": "Isolde", "salazar-v2": "Salazar",
}
SCRIPT_UNITS = {
    # names that say what the job is (the user, 2026-12-10 noon: "esses nomes são tudo escrotos, colocar nomes que dizem algo")
    "planta-og": "Carnivorous Plant and Sapling", "og": "Carnivorous Plant and Sapling", "build-deep-mist": "Deep Mist ground and tiles",
    "vossex": "Voss EX", "wolves-mama": "Garam's two wolves (Red Wolf, Grey Wolf)", "mid-horror": "Mid Horror",
    "plants-to-game": "Carnivorous Plant and Sapling into the game (4 qualities each)",
    "garam": "Garam", "garran": "Garam", "neera": "Neera", "neera2": "Neera", "neera3": "Neera", "vespera": "Vespera",
    "mushroom-r": "Ember Mushroom", "troll-r": "Cave Troll", "horse-r": "Horse", "horses": "Horses", "vanguard-r": "Embered Vanguard",
    "sahagin-r": "Sahagin", "radiant-r": "Radiant Familiar", "planta-sapling": "Carnivorous Plant and Sapling",
    "birolhos-r": "Birolhos", "birolho1": "Birolho", "birolho": "Birolho", "skeleton-r": "Skeleton Warrior", "bat": "Bat",
    "isolde": "Isolde", "kael": "Kael", "aldric": "Aldric", "beetle": "Beetle", "beetle-1080": "Deepground Beetle",
    "animals": "Animals", "hypostasis": "Hypostasis", "telesm": "Telesm", "voss": "Voss", "witch": "Witch",
    "garam-wolfa": "Garam Full Wolf", "garam-wolfb": "Garam Red Wolf", "garam-werewolf": "Garam Werewolf",
    "familiar-base": "Familiar Base", "salazar-v2": "Salazar", "salazar": "Salazar", "apostasis": "Apostasis",
}
# a script whose first word names the unit (corte-unidade.py familiar: build the Familiar Base for the game)
UNIT_ARG_SCRIPTS = {"corte-unidade": ("cut it and put it into the game", "cutting it and putting it into the game")}
KEY_UNITS = {"familiar": "Familiar Base", "garam-werewolf": "Garam Werewolf", "salazar": "Salazar", "wolfa": "Garam Full Wolf",
             "wolfb": "Garam Red Wolf", "apostasis": "Apostasis"}
SPECIAL_SCRIPTS = {
    "seamless-cut": ("Every unit", "longest seamless walk loops"),
    "seamless-loops": ("Every unit", "measuring the walk loops"),
    "cook-once": ("The game", "pack every new sprite into the game (cook), once"),
    "max-loops": ("Every unit", "longest loops"),
    "max-loops-fim": ("Every unit", "longest loops, last part"),
    "redo-sonnet": ("Older units", "remake"),
    "heroes-cut": ("Heroes", "cut the sprites"),
    "iso34-cortes": ("3/4 walks", "cut the 3/4 walks: Salazar, Red Wolf, Full Wolf, Garam werewolf, Garam, Vespera, Aldric"),
}
TOOLS = {
    "match_set_light.py": "matching the light of the videos", "match_light.py": "matching the light of the videos",
    "quality_copies.py": "making the 64, 36 and Cinematic copies", "apply_sprite_overrides.py": "putting the sprites into the game's tables",
    "walk_stride.py": "measuring the walking steps", "video_sounds.py": "making the sounds", "check_big.py": "making the check pictures",
    "hr_matte.py": "HR matte",
}
ANIMS = {
    "idle": "standing (idle)", "base": "standing (idle)", "att": "attack", "atk": "attack", "attp": "attack", "att-shield": "shield attack",
    "hit-special": "hit and special", "special": "special attack", "cast": "spell", "idle-cast": "idle and spell",
    "moonlight-cast": "moonlight spell", "hit-react": "hit reaction", "hit": "hit reaction", "fall": "fall", "hitfall": "hit and fall",
    "hit-fall": "hit and fall", "hitandfall": "hit and fall", "hitdeath": "hit and death", "turn": "turn around",
    "leftright": "walk left and right", "lr": "walk left and right", "updown": "walk up and down", "ud": "walk up and down",
    "right": "walk right", "left": "walk left", "leftclean": "walk left", "walk-left": "walk left", "walk-right": "walk right",
    "walk": "walk", "up": "walk up (back view)", "back": "walk up (back view)", "down": "walk down (front view)",
    "shield-bash": "shield bash", "shield-defend": "shield block", "block": "block", "ds": "dagger and special",
    "glow": "glowing arrow", "triple": "three arrows", "walkatk": "walk and attack", "melee-spell": "attack and spell",
    "main": "main moves", "jaws": "snapping jaws", "studio": "flying", "side-fly": "flying sideways",
}
CLIPS = {
    "base": "standing (idle)", "atk": "attack", "atk2": "second attack", "special": "special attack", "block": "block",
    "shield-bash": "shield bash", "cast": "spell", "cast2": "second spell", "hit": "hit reaction", "turn": "turn around",
    "move": "walk right", "move-left": "walk left", "move-up": "walk up", "move-down": "walk down", "fall": "fall", "death": "death",
}
STEP_TODO = {
    "spec": "prepare the cut (sizes and light)", "light": "match the light of the videos", "cut": "cut the sprites",
    "strides": "measure the walking steps", "overrides": "add it to the game's sprite list", "apply": "put it into the game",
    "cook": "pack the sprites into the game (cook)", "previews": "make the check pictures", "clean": "clean up old frames",
    "prep": "prepare and cut", "finish": "put it into the game", "all": "the whole job", "check": "make the check pictures",
    "sounds": "make the sounds",
}
STEP_NOW = {
    "spec": "preparing the cut (sizes and light)", "light": "matching the light of the videos", "cut": "cutting the sprites",
    "strides": "measuring the walking steps", "overrides": "adding it to the game's sprite list", "apply": "putting it into the game",
    "cook": "packing the sprites into the game (cook)", "previews": "making the check pictures", "clean": "cleaning up old frames",
    "prep": "preparing and cutting", "finish": "putting it into the game", "all": "doing the whole job",
    "check": "making the check pictures", "sounds": "making the sounds",
}
STEP_SHORT = {
    "spec": "prepare", "light": "light", "cut": "cut", "strides": "steps", "overrides": "game list", "apply": "into the game",
    "cook": "cook", "previews": "check pictures", "clean": "clean up", "prep": "prepare and cut", "finish": "into the game",
    "all": "finish everything", "check": "check pictures", "sounds": "sounds",
}
VERSIONS = {"cut.json": "High (Alta)", "cut-64-media.json": "Medium 64 (Média)", "cut-36-media.json": "Light 36 (Leve)",
            "cut-cine-media.json": "Cinematic (Cinemática)"}


def unit_of_folder(name):
    n = name.lower()
    if n in FOLDER_UNITS:
        return FOLDER_UNITS[n]
    base = re.sub(r"-(r\d*|veo|hr|1080|v\d+|src)$", "", n)
    if base in FOLDER_UNITS:
        return FOLDER_UNITS[base]
    for k in sorted(FOLDER_UNITS, key=len, reverse=True):     # voss-recoil, voss-castv3 -> Voss
        if base.startswith(k + "-"):
            return FOLDER_UNITS[k]
    return titled(base)


def anim_of(name):
    n = name.lower()
    if n in ANIMS:
        return ANIMS[n]
    m = re.sub(r"v?\d+$", "", n)
    if m in ANIMS:
        return ANIMS[m]
    return titled(n).lower()


def matte_names(out):
    """(unit, animation) of a matte folder: build/video-cut/vespera-r/ud3 -> Vespera, walk up and down."""
    rel = os.path.relpath(out, NC(VC)) if out.startswith(NC(VC)) else os.path.basename(os.path.dirname(out)) + os.sep + os.path.basename(out)
    parts = [p for p in rel.split(os.sep) if p and p != ".."]
    if len(parts) >= 3 and re.search(r"\d{8}", parts[0]):  # achados-20261129\telesm\idle: a dated batch folder, the unit below it
        parts = parts[1:]
    if len(parts) == 1:
        return unit_of_folder(parts[0]), ""
    if len(parts) == 2 and parts[0].lower() in ANIMS:      # updown\sickrat: the move first, the unit second
        return unit_of_folder(parts[1]), anim_of(parts[0])
    if len(parts) == 2 and re.fullmatch(r"(novos|mc)-34", parts[0].lower()):   # novos-34\birolho-legs: a 3/4 walk of that unit
        return unit_of_folder(parts[1]), "3/4 walk"
    return unit_of_folder(parts[0]), anim_of(parts[-1])


def script_stem(name):
    s = os.path.basename(name).lower()
    s = re.sub(r"\.(py|ps1)$", "", s)
    s = re.sub(r"-after-matte.*$", "", s)
    s = re.sub(r"-(chain|finish\d*)$", "", s)
    s = re.sub(r"-?extra-mattes.*$", "", s)
    s = re.sub(r"-\d{8}b?$", "", s)
    return s


def unit_of_script(name):
    s = script_stem(name)
    # a remake-zero job (teste-matte.py / corte.py): its folder is its name, so two tests never show as the same "Teste Matte"
    # (the user, 12-11 7:45 AM, two "Teste Matte" cards in Running now: "dupe line no information")
    parent = os.path.dirname(name or "")
    if os.path.basename(os.path.dirname(parent)).lower() == "remake-zero" and s in ("teste-matte", "corte"):
        f = re.sub(r"-\d{8}$", "", os.path.basename(parent)).strip()
        return f[:1].upper() + f[1:]
    # a script with a word that says nothing (planta-og\og-chain.py was "Og"): the name of the folder it lives in
    folder = os.path.basename(os.path.dirname(name or "")).lower()
    if (len(s) <= 3 or s in ("run", "build", "chain", "cut", "matte", "next", "all", "go")) and folder not in ("", "video-cut", "build"):
        return unit_of_script(folder)
    if s in SCRIPT_UNITS:
        return SCRIPT_UNITS[s]
    for k in sorted(SCRIPT_UNITS, key=len, reverse=True):
        if s.startswith(k + "-"):
            return SCRIPT_UNITS[k]
    if s.startswith("queue-"):
        return unit_of_script(s[6:])
    return unit_of_folder(s) if s else "Sprites"       # deepground-beetle-r -> Deepground Beetle, armored-lancer -> Armored Lancer


_moves_cache = {}


def script_moves(script):
    """The real move names a script declares (the user, 2026-12-05: "they should start putting real names of the moves in line"):
    a module-level VIDEOS / MOVES / CLIPS list of names (new-moves-1204/mattes.py: "AldricSpearDefense", ...), shown as words
    ("Aldric Spear Defense"). Empty when it declares none."""
    path = script if os.path.isabs(script) else os.path.join(ROOT, script)
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return []
    hit = _moves_cache.get(path)
    if hit and hit[0] == mt:
        return hit[1]
    names = []
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            src = f.read(200000)
        import ast
        for m in re.finditer(r"^(?:VIDEOS|MOVES|CLIPS)\s*=\s*([\(\[][^\]\)]*[\)\]])", src, re.M):
            try:
                val = ast.literal_eval(m.group(1))
            except (ValueError, SyntaxError):
                continue
            for v in val if isinstance(val, (list, tuple)) else []:
                if isinstance(v, str) and v.strip():
                    w = re.sub(r"\.(mp4|mov|webm)$", "", os.path.basename(v), flags=re.I)
                    w = re.sub(r"(?<=[a-z])(?=[A-Z])|[-_]+", " ", w).strip()
                    names.append(w)
    except OSError:
        pass
    _moves_cache[path] = (mt, names)
    return names


_frames_cache = {}


def video_frames(v):
    """A video's frame count (ffprobe, cached by file time)."""
    try:
        mt = os.path.getmtime(v)
    except OSError:
        return None
    hit = _frames_cache.get(v)
    if hit and hit[0] == mt:
        return hit[1]
    n = None
    try:
        out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_packets", "-show_entries",
                              "stream=nb_read_packets", "-of", "csv=p=0", v], capture_output=True, text=True, timeout=30,
                             creationflags=0x08000000).stdout.strip()
        n = int(out.split(",")[0]) if out else None
    except (OSError, ValueError, subprocess.SubprocessError):
        n = None
    _frames_cache[v] = (mt, n)
    return n


# each model's speed on this card, seconds a frame, measured 12-10 (docs/REMAKE-SPRITES-PLACA.md): the line's time per model
MODEL_SECS = {"videomama": 5.0, "matanyone2": 2.0, "junto": 7.0}   # junto = both models on every frame
MODEL_WORD = {"videomama": "VideoMaMa", "matanyone2": "MatAnyone 2", "junto": "MatAnyone 2 + VideoMaMa, juntos"}


def pending_mattes(script, matting=""):
    """The matte frames a waiting script still has to do, from its own source (the user, 2026-12-05: "I need a bit more of preview on
    how long are the lines"): its SRC folder and VIDEOS list (or every video in SRC), each video's frames, less the ones its log says
    ended. None when the script names no videos (its size is not known)."""
    path = script if os.path.isabs(script) else os.path.join(ROOT, script)
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as f:
            src = f.read(200000)
    except OSError:
        return None
    # a script that says its own work (the remake do zero cards, 12-11: "faz esse app calcular melhor"): MATTE_WORK = [[model, frames],
    # ...], less what its log (registro.log beside it) says is done: each "N frames on <model> into" followed by its "matte done in"
    mw = re.search(r"^MATTE_WORK\s*=\s*(\[.*?\])\s*(?:#.*)?$", src, re.M)
    if mw:
        import ast
        try:
            work = {}
            for k, v in ast.literal_eval(mw.group(1)):
                work[str(k)] = work.get(str(k), 0) + int(v)
        except (ValueError, SyntaxError, TypeError):
            work = None
        if work is not None:
            try:
                with open(os.path.join(os.path.dirname(path), "registro.log"), encoding="utf-8", errors="replace") as f:
                    cur = None
                    for ln in f.read()[-400000:].splitlines():
                        mm = re.search(r"(\d+) frames on (\w+) into", ln)
                        if mm:
                            cur = (mm.group(2), int(mm.group(1)))
                        elif cur and "matte done in" in ln:
                            work[cur[0]] = max(0, work.get(cur[0], 0) - cur[1])
                            cur = None
            except OSError:
                pass
            return {"frames": sum(work.values()), "videos": None, "byModel": {k: v for k, v in work.items() if v}}
    m = re.search(r"^SRC\s*=\s*r?[\"']([^\"']+)[\"']", src, re.M)
    if not m or not os.path.isdir(m.group(1)):
        return None
    folder = m.group(1)
    raw = []
    vm = re.search(r"^VIDEOS\s*=\s*([\(\[][^\]\)]*[\)\]])", src, re.M)
    if vm:
        import ast
        try:
            raw = [v for v in ast.literal_eval(vm.group(1)) if isinstance(v, str)]
        except (ValueError, SyntaxError):
            raw = []
    if not raw:  # the videos the script names anywhere (garam-wolfa-new.py: 4 of the 12 in its folder, in tuples), before "all of SRC"
        named = []
        for v in re.findall(r"[\"']([\w\-. ]+\.mp4)[\"']", src):
            if v not in named and os.path.exists(os.path.join(folder, v)):
                named.append(v)
        raw = named
    vids = [os.path.join(folder, v if v.lower().endswith(".mp4") else v + ".mp4") for v in raw] if raw else \
        sorted(os.path.join(folder, f) for f in os.listdir(folder) if f.lower().endswith(".mp4"))
    logtext = ""
    here = os.path.dirname(path)
    for lf in {os.path.splitext(path)[0] + ".log"} | {os.path.join(here, x) for x in re.findall(r"[\"']([\w\-]+\.log)[\"']", src)}:
        try:
            with open(lf, encoding="utf-8", errors="replace") as f:
                logtext += f.read()[-200000:].lower()
        except OSError:
            pass
    # a script that mattes one video at a time logs "matte <video>" as each starts: a started video with no matte of it running now
    # has ended (garam-wolfa-new.log: its 4 started, the last at 1:06 AM, all 4 done by 1:43 AM, but no "done" line)
    total, n = 0, 0
    for v in vids:
        stem = os.path.splitext(os.path.basename(v))[0].lower()
        if re.search(r"(exit|done)[^\n]*" + re.escape(stem) + r"[^\n]*(\b0\b|already|s a frame)", logtext):
            continue
        if re.search(r"\bmatte\s+\(?" + re.escape(stem) + r"\b", logtext) and stem not in matting:
            continue
        fr = video_frames(v)
        if fr:
            total += fr
            n += 1
    return {"frames": total, "videos": n}


_ACTS = [("HR matte", r"hair_hr_matte|\bhr_matte|hr_chain|hr_all"), ("ViTMatte", r"vit_matte"),
         ("matte", r"video_matte|\bmattes?\b"), ("cut", r"video_sprite|cut_turn|\bcut\.json|corte"), ("cook", r"Cooker\.exe|cook_game|run_cook")]


_actions_cache = {}


def script_actions(script):
    """What a script really does, read from its own text, kept by the file's time: the page took 100 s a refresh on 12-11 1:45 AM
    (88 thousand readings of the scripts' whole text, 59 GPU remakes in line; the user: "quantos dias para fazer um app funcionar")."""
    p = script if os.path.isabs(script) else os.path.join(ROOT, "build", "video-cut", os.path.basename(script))
    try:
        mt = os.path.getmtime(p)
    except OSError:
        mt = None
    hit = _actions_cache.get(script)
    if hit and hit[0] == mt:
        return hit[1]
    out = _script_actions(script)
    _actions_cache[script] = (mt, out)
    return out


def _script_actions(script):
    """What a script really does, read from its own text: "matte, then cut" (the user, 2026-12-05: "whats step ???? why not say the
    real action that is happening aka matte")."""
    if re.search(r"apply_sprite_overrides|cook", os.path.basename(script), re.I):
        return "cook"                # the cook's own steps (the user, 2:05 PM: "this is not cut this is cook")
    if re.search(r"-apply\.py$", os.path.basename(script), re.I):
        return "into the game"       # salazar-cor-do-video-apply.py: it puts the cut sets into the game, no matte, no cut
    base = os.path.basename(script).lower()
    own = {"hair_hr_matte.py": "HR matte", "hr_matte.py": "HR matte", "vit_matte.py": "ViTMatte", "video_matte.py": "matte",
           "video_sprite.py": "cut"}
    if base in own:                  # a tool itself: what it is, not the words in its text (hr_chain's card said "ViTMatte, then cook")
        return own[base]
    p = script if os.path.isabs(script) else os.path.join(ROOT, "build", "video-cut", os.path.basename(script))
    try:
        text = open(p, encoding="utf-8", errors="replace").read()
    except OSError:
        text = os.path.basename(script)
    # only the tools the script really starts (a path to them: "tools/scripts/sprites/hair_hr_matte.py", "bin\Cooker.exe"), never a
    # word in its notes or in a process probe (the user, 2026-12-07: "what is the difference between HR chain and HR matte? it doesnt
    # say anything")
    calls = [("HR matte", r"[\\/](hair_hr_matte|hr_matte)\.py"), ("ViTMatte", r"[\\/]vit_matte\.py"), ("matte", r"[\\/]_?video_matte\.py"),
             ("cut", r"[\\/]video_sprite\.py|corte-unidade\.py"), ("cook", r"[\\/]Cooker\.exe|[\\/]cook-once\.py")]
    # a script that leaves the cook for later (SPRITES_DEFER_COOK = "1") does no cook: its card said "Cut + cook" from a process probe
    # naming cook-once.py (the user, 2026-12-07 9:38 PM: "eu so nao querto cook a cada processo")
    defers = re.search(r"SPRITES_DEFER_COOK\"?\]?\s*=\s*\"1\"", text) is not None
    # a script whose HR step is switched off (vossex.py: USE_HR = False) does no HR matte (the user, 2026-12-10 2 PM: "you havent updated
    # all jobs from what I see in the cards": Voss EX's card said "HR matte + matte + cut")
    no_hr = re.search(r"(?m)^USE_HR\s*=\s*False", text) is not None
    found = []
    for name, rx in calls:
        m = re.search(rx, text, re.I)
        if m and not (name == "cook" and defers) and not (name == "HR matte" and no_hr):
            found.append((m.start(), name))
    if not found and re.search(r"check", base):
        # a check that starts no tool only makes videos to watch (wolves-sam2-check.py: its card said "Matte, then cut" from the words
        # in its notes; the user, 12-11 2:45 PM: "o que é e para que serve?")
        return "check videos only (no matte, no cut)"
    if not found:                    # a script that names no tool by path: the old reading of its words
        for name, rx in _ACTS:
            m = re.search(rx, text, re.I)
            if m and not (name == "matte" and any(n == "HR matte" for _, n in found)) and not (name == "cook" and defers):
                found.append((m.start(), name))
    # in the pipeline's own order, never the order the words come in the file (the user, 2026-12-07: "it should say Cut and Cook and not
    # the other way around")
    rank = {"HR matte": 0, "ViTMatte": 1, "matte": 2, "cut": 3, "cook": 4}
    names = []
    for n in sorted((n for _, n in found), key=lambda n: rank.get(n, 9)):
        if n not in names:
            names.append(n)
    return ", then ".join(names) or None


_parts = {}


def script_parts(path):
    """A script's own numbered parts, from its docstring ("  1. Voss and VossFinal: HR mattes ...", "  2. Vespera v3: ..."): what a
    long job will do, in its order, so its card says it."""
    try:
        mt = os.path.getmtime(path)
    except (OSError, TypeError):
        return []
    c = _parts.get(path)
    if c and c[0] == mt:
        return c[1]
    out = []
    try:
        doc = ast.get_docstring(ast.parse(open(path, encoding="utf-8", errors="replace").read())) or ""
        for m in re.finditer(r"(?m)^\s*(\d+)\.\s+(.+?)(?=\n\s*\d+\.\s|\n\s*\n|\Z)", doc, re.S):
            t = re.sub(r"\s+", " ", m.group(2)).strip()
            t = re.split(r" \(the user|\s\(o usuário", t)[0]
            out.append(f"{m.group(1)}. " + (t if len(t) <= 110 else t[:107].rsplit(" ", 1)[0] + "…"))
    except (OSError, SyntaxError, ValueError):
        out = []
    _parts[path] = (mt, out)
    return out


def hr_progress(job):
    """hair_hr_matte.py / hr_matte.py / vit_matte.py <in folder> <out folder> ...: the frames written in the out folder of the frames in
    the in folder (the user, 12:52 PM: "essa merda não mostra mais o progresso")."""
    if not re.search(r"(hair_hr_matte|hr_matte|vit_matte)\.py", str(job.get("script") or ""), re.I):
        return None
    dirs = [a.strip('"') for a in (job.get("argv") or []) if not a.startswith("-")][:2]
    if len(dirs) < 2:
        return None
    def pngs(d):
        d = d if os.path.isabs(d) else os.path.join(ROOT, d)
        try:
            return [os.path.join(d, f) for f in os.listdir(d) if f.lower().endswith(".png")]
        except OSError:
            return []
    total, out = len(pngs(dirs[0])), pngs(dirs[1])
    if not total:
        return None
    done = min(len(out), total)
    r = {"done": done, "total": total, "label": "frames", "pct": round(100 * done / total)}
    # the end time from its own pace: the newest 20 frames it wrote, first to last (measured, never guessed)
    try:
        ts = sorted(os.path.getmtime(f) for f in out)[-20:]
    except OSError:
        ts = []
    if len(ts) >= 3 and ts[-1] > ts[0] and done < total and time.time() - ts[-1] < 600:
        r["finish"] = time.time() + (total - done) * (ts[-1] - ts[0]) / (len(ts) - 1)
    return r


_COOK_IDX = {"mtime": 0, "idx": {}, "total": 0}


def cook_progress(start, now):
    """The cook's bar (the user, 2026-12-07: "isnt there a way to show the progress on cook ?"). Cooker.exe works in two parts:
    1. each clip of build/sprites/battle.sprites.json, in its order, written to build/sprites/cook-cache/sprites/<set>/<clip>.clip
       (an unchanged clip is taken from the cache, nothing written): done = the furthest clip in that order written since the cook began;
    2. the pack, build/sprites/battle-new.pak.tmp, growing to about the size of the last pack: its bytes of that size.
    The end time from its own pace since it began (measured)."""
    sp = os.path.join(ROOT, "build", "sprites")
    man = os.path.join(sp, "battle.sprites.json")
    tmp = os.path.join(sp, "battle-new.pak.tmp")
    try:
        if os.path.exists(tmp):
            size = os.stat(tmp).st_size
            last = max((os.stat(os.path.join(sp, n)).st_size for n in ("battle-new.pak", "battle.pak") if os.path.exists(os.path.join(sp, n))),
                       default=0)
            if not last:
                return None
            began = os.path.getctime(tmp)
            pct = min(99, 50 + round(50 * size / last))     # the bar's second half: it never goes back
            r = {"done": round(size / 2**30, 1), "total": round(last / 2**30, 1), "label": "GB of the pack (part 2 of 2)", "pct": pct,
                 "part": 2}
            if size > 0 and now - began > 20:
                r["finish"] = now + (last - size) * (now - began) / size
            return r
        mt = os.path.getmtime(man)
        if _COOK_IDX["mtime"] != mt:
            m = json.load(open(man, encoding="utf-8"))
            idx, n = {}, 0
            for s in m.get("sets") or []:
                for c in s.get("clips") or []:
                    fr = c.get("frames") or {}
                    path = fr.get("pattern") or fr.get("file") or ""
                    parts = path.replace("\\", "/").split("/")
                    if len(parts) >= 2:
                        idx[(parts[1].lower(), str(c.get("name") or "").lower())] = n
                    n += 1
            _COOK_IDX.update(mtime=mt, idx=idx, total=n)
        idx, total = _COOK_IDX["idx"], _COOK_IDX["total"]
        if not total:
            return None
        far = -1
        cache = os.path.join(sp, "cook-cache", "sprites")
        for d in os.scandir(cache):
            if not d.is_dir():
                continue
            for f in os.scandir(d.path):
                if f.name.endswith(".clip") and f.stat().st_mtime >= start - 5:
                    far = max(far, idx.get((d.name.lower(), f.name[:-5].lower()), -1))
        done = far + 1
        # the bar's first half; no end time yet: the whole cook's end is known only once the pack is being written
        return {"done": done, "total": total, "label": "clips (part 1 of 2)", "pct": round(50 * done / total), "part": 1}
    except (OSError, ValueError):
        return None


def cook_card(card, start, now):
    """The cook's bar and which part it is in, on its card (the user, 2026-12-07: "o cook ainda não me diz em que parte do processo
    anda, preciso dos percentuais"): the cook started on its own (cook-once.py's Cooker.exe) had no bar, only one started under a step."""
    hp = cook_progress(start, now)
    if not hp:
        return False
    fin, n = hp.pop("finish", None), hp.pop("part", 1)
    card.update(hp)
    part = (f"Part 2 of 2, writing the pack: {hp['done']} of about {hp['total']} GB" if n == 2 else
            f"Part 1 of 2, the clips: {hp['done']} of {hp['total']}")
    card["now"] = f"{part} ({hp['pct']}% of the whole cook)"
    card["short"] = f"part {n} of 2, {hp['pct']}%"
    card["facts"] = [f for f in card.get("facts", []) if f[0] not in ("Done at about", "Part")] + [["Part", part, "measured on disk"]]
    if fin:
        card["finish"] = fin
        card["facts"].append(["Done at about", clock(fin, now), "from its own measured pace"])
    return True


def cut_pace(script, now):
    """A cut writes its frames only at its end, so its bar moves by time: minutes on it now out of the minutes the same quality took in
    this job's own log ("12:21 PM cut salazar-v2 cut.json --only atk" ... next line 12:41 PM) — measured, never guessed (the user,
    12:58 PM: "barra que não se mexe não é barra", "nada some, tudo funciona")."""
    if not script:
        return None
    log = os.path.splitext(script)[0] + ".log"
    try:
        lines = open(log, encoding="utf-8", errors="replace").read().splitlines()[-400:]
    except OSError:
        return None
    rows, day, last = [], datetime.fromtimestamp(now).replace(hour=0, minute=0, second=0, microsecond=0).timestamp(), None
    for ln in lines:
        m = re.match(r"(\d{1,2}):(\d\d) ([AP]M) (.*)$", ln)
        if not m:
            continue
        h = int(m.group(1)) % 12 + (12 if m.group(3) == "PM" else 0)
        rows.append((h * 3600 + int(m.group(2)) * 60, m.group(4)))
    if not rows:
        return None
    # clock times only: walk back from the newest, a later time than the one after it is the day before
    stamps, t = [], None
    for sec, text in reversed(rows):
        s = day + sec
        if t is not None and s > t:
            s -= 86400
        while s > now + 120:
            s -= 86400
        stamps.append((s, text))
        t = s
    stamps.reverse()
    cuts = [(s, txt) for s, txt in stamps if re.match(r"cut\b", txt)]
    if not cuts or stamps[-1][1] != cuts[-1][1]:
        return None             # the newest line is no cut start: no cut runs from this job's log
    start, cur = cuts[-1]
    kind = (re.search(r"(\S+\.json)", cur) or [None, ""])[1]
    took = []
    for i, (s, txt) in enumerate(stamps[:-1]):
        if re.match(r"cut\b", txt) and (re.search(r"(\S+\.json)", txt) or [None, ""])[1] == kind:
            took.append(stamps[i + 1][0] - s)
    took = [x for x in took if 30 <= x <= 4 * 3600]
    if not took:
        return None
    took.sort()
    expect = took[len(took) // 2]
    on = max(0, now - start)
    return {"done": round(on / 60), "total": max(1, round(expect / 60)), "label": f"min (its earlier {kind} cuts took {round(expect / 60)} min)",
            "pct": min(99, round(100 * on / expect)), "finish": start + expect if on < expect else None}


def open_app(url):
    """Its own app window, not a browser tab (the user, 2026-12-05: "quando essa porra vai ter cara de app e não webpage"): Edge or
    Chrome in app mode, no address bar, no tabs, its own icon on the taskbar; the default browser only if neither is found."""
    for exe in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe", r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
                r"C:\Program Files\Google\Chrome\Application\chrome.exe",
                os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe")):
        if os.path.isfile(exe):
            subprocess.Popen([exe, f"--app={url}", "--window-size=1180,940"], close_fds=True)
            return
    webbrowser.open(url)


def step_words(script, args, table):
    """(unit, what) of a script step: garam-after-matte.py cut -> Garam, cut the sprites."""
    name = os.path.basename(script).lower()
    stem = name[:-3] if name.endswith(".py") else name
    if name in TOOLS:
        return None, TOOLS[name]
    # a job's own plain name, written in tools/status-app/card-names.json (script path from the repo -> [unit, what]); the user, 12-11
    # 2:50 PM: "nomear tudo corretamente, eu não sei o que é Run New"
    try:
        names = load_json(os.path.join(os.path.dirname(os.path.abspath(__file__)), "card-names.json")) or {}
        rp = os.path.relpath(os.path.abspath(script if os.path.isabs(script) else os.path.join(ROOT, script)), ROOT).replace("\\", "/").lower()
        own = names.get(" ".join([rp] + [str(a).lower() for a in args])) or names.get(rp)     # "<script> <args>" first (run.py walks / rest)
    except ValueError:
        own = None
    if isinstance(own, list) and len(own) == 2:
        return own[0], own[1]
    # process ids a script gets only to wait for them (new-moves-1204/mattes.py 14188 14864 ...) are no move names
    args = [a for a in args if not a.isdigit()]
    moves = script_moves(script)
    if moves:
        folder = os.path.basename(os.path.dirname(os.path.abspath(script)))
        unit = titled(re.sub(r"-\d{4,8}$", "", folder)) if re.search(r"-\d{4,8}$", folder) else unit_of_script(name)
        kind = "Mattes" if re.search(r"matte", stem) else "Cuts" if re.search(r"cut|corte", stem) else "Moves"
        return unit, f"{kind}: " + ", ".join(moves)
    if stem in SPECIAL_SCRIPTS:
        unit, what = SPECIAL_SCRIPTS[stem]
        words = [table.get(a.lower(), a) for a in args]
        return unit, what + (": " + ", then ".join(words) if words else "")
    if stem in UNIT_ARG_SCRIPTS and args:
        key = args[0].lower()
        return KEY_UNITS.get(key) or unit_of_folder(key), UNIT_ARG_SCRIPTS[stem][0 if table is STEP_TODO else 1]
    unit = unit_of_script(script if os.path.basename(os.path.dirname(os.path.dirname(os.path.abspath(script)))).lower() == "remake-zero"
                          else name)     # a remake-zero test/cut: named by its own folder, never the bare "Teste Matte"
    # a script with a plain name (kael-v4-idle12\run.py, \mattes.py, \go.py): the unit is its folder's (the user, 2026-12-07: "who is
    # this Run ??"); a "-fila" / "-queue" word is no part of a name (Undead Huntsman Fila -> Undead Huntsman)
    if re.fullmatch(r"((run|main|go|start|finish)([_-]\w+)?|all|fila|queue|chain|mattes?\d*|cuts?\d*|after-matte|whole|todo|steps?)", stem):
        folder = os.path.basename(os.path.dirname(os.path.abspath(script)))
        if os.path.isabs(script) and folder.lower() not in ("video-cut", "build", "scripts", "emberengineb", ""):
            unit = titled(re.sub(r"-\d{4,8}$", "", folder))
    unit = re.sub(r"(?i)\s+(fila|queue)$", "", unit or "") or unit
    words = [table.get(a.lower(), a) for a in args if a.lower() not in ("both",)]
    if not words:
        parts = script_parts(script) if os.path.isabs(script) else []
        if parts:                    # a long job: its own parts, in order (hr_chain: Voss's HR, then Vespera's, then the others')
            return unit, " · ".join(parts)
        return unit, f"{cap(script_actions(script) or 'its own script')} ({stem})"
    return unit, ", then ".join(words)


def version_of(spec):
    return VERSIONS.get(os.path.basename(spec).lower(), titled(os.path.basename(spec)[:-5]))


def unit_of_spec(spec):
    return unit_of_folder(os.path.basename(os.path.dirname(spec)))


# ------------------------------------------------------------------------------------------------------------------- the process list
class PROCESSENTRY32W(ctypes.Structure):
    _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD), ("th32ProcessID", wintypes.DWORD),
                ("th32DefaultHeapID", ctypes.c_size_t), ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                ("th32ParentProcessID", wintypes.DWORD), ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                ("szExeFile", ctypes.c_wchar * 260)]


class UNICODE_STRING(ctypes.Structure):
    _fields_ = [("Length", ctypes.c_ushort), ("MaximumLength", ctypes.c_ushort), ("Buffer", ctypes.c_void_p)]


WANT = {"python.exe", "pythonw.exe", "powershell.exe", "pwsh.exe", "cmd.exe", "cooker.exe"}
_api = None


def _bind():
    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    nt = ctypes.WinDLL("ntdll")
    k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
    k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
    for f in (k32.Process32FirstW, k32.Process32NextW):
        f.argtypes = [wintypes.HANDLE, ctypes.POINTER(PROCESSENTRY32W)]
        f.restype = wintypes.BOOL
    k32.OpenProcess.restype = wintypes.HANDLE
    k32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    k32.CloseHandle.argtypes = [wintypes.HANDLE]
    k32.GetProcessTimes.argtypes = [wintypes.HANDLE] + [ctypes.POINTER(ctypes.c_ulonglong)] * 4
    k32.GetProcessTimes.restype = wintypes.BOOL
    nt.NtQueryInformationProcess.restype = ctypes.c_long
    nt.NtQueryInformationProcess.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, ctypes.c_ulong, ctypes.POINTER(ctypes.c_ulong)]
    return k32, nt


def _cmdline(nt, h):
    size = ctypes.c_ulong(0)
    buf = ctypes.create_string_buffer(8192)
    st = nt.NtQueryInformationProcess(h, 60, buf, len(buf), ctypes.byref(size))   # ProcessCommandLineInformation
    if st != 0 and size.value > len(buf):
        buf = ctypes.create_string_buffer(size.value + 64)
        st = nt.NtQueryInformationProcess(h, 60, buf, len(buf), ctypes.byref(size))
    if st != 0:
        return ""
    us = UNICODE_STRING.from_buffer(buf)
    if not us.Buffer or not us.Length:
        return ""
    return ctypes.wstring_at(us.Buffer, us.Length // 2)


def _started(k32, h):
    """(when it started, the processor seconds it has used so far)."""
    c, e, k, u = (ctypes.c_ulonglong() for _ in range(4))
    if not k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u)):
        return None, None
    return (c.value - 116444736000000000) / 1e7, (k.value + u.value) / 1e7


def list_processes():
    """Every process (id, parent, name); command line and start time for the python / shell / Cooker ones. Read-only, no window."""
    global _api
    if _api is None:
        _api = _bind()
    k32, nt = _api
    snap = k32.CreateToolhelp32Snapshot(2, 0)
    if not snap or snap == ctypes.c_void_p(-1).value:
        raise OSError("process snapshot failed")
    out = []
    try:
        e = PROCESSENTRY32W()
        e.dwSize = ctypes.sizeof(e)
        ok = k32.Process32FirstW(snap, ctypes.byref(e))
        while ok:
            out.append({"pid": e.th32ProcessID, "ppid": e.th32ParentProcessID, "name": e.szExeFile, "cmd": "", "start": None})
            ok = k32.Process32NextW(snap, ctypes.byref(e))
    finally:
        k32.CloseHandle(snap)
    for p in out:
        if p["name"].lower() not in WANT:
            # its start time too (12-13 5:30 PM, "ESTA TODO VAZIO": the 237 MC cards' launcher had ended, a conhost.exe got its pid, and
            # with no start time the reused-pid check let it be their parent: they all hung under another job and left the page)
            h = k32.OpenProcess(0x1000, False, p["pid"])
            if h:
                try:
                    p["start"] = _started(k32, h)[0]
                except Exception:  # noqa: BLE001
                    pass
                finally:
                    k32.CloseHandle(h)
            continue
        h = k32.OpenProcess(0x1000, False, p["pid"])   # PROCESS_QUERY_LIMITED_INFORMATION: reading only
        if not h:
            p["unreadable"] = True
            continue
        try:
            p["cmd"] = _cmdline(nt, h)
            p["start"], p["cpu"] = _started(k32, h)
        finally:
            k32.CloseHandle(h)
    return out


def matte_lock(procs):
    """Mattes that wait for each other and so never start (the user, 2026-11-30 3:05 AM: "matte is not running"): video_matte.py waits
    until every python process whose command line has the word video_matte.py and started before it has ended (its own parent and
    children aside), and a lane waits for the matte it runs. A lane that carries the word itself (fila-salazar-primeiro.py
    --holds-the-turn-of video_matte.py) is older than every matte another lane starts while it lives: its next matte then waits for that
    one, which waits for the lane. Returns the circle, each process once, or []."""
    word = [p for p in procs if p["name"].lower() == "python.exe" and p.get("start") and "video_matte.py" in (p.get("cmd") or "").lower()]
    real = {p["pid"] for p in word if re.search(r"sprites[\\/]+video_matte\.py", p.get("cmd") or "", re.I)}
    waits = {}
    for m in word:
        if m["pid"] in real:
            waits[m["pid"]] = [e["pid"] for e in word if e is not m and e["pid"] != m["ppid"] and e["ppid"] != m["pid"]
                               and (e["start"], e["pid"]) < (m["start"], m["pid"])]
        else:
            waits[m["pid"]] = [e["pid"] for e in word if e["ppid"] == m["pid"]]
    state, path = {}, []

    def visit(pid):
        state[pid] = 1
        path.append(pid)
        for nxt in waits.get(pid, ()):
            if state.get(nxt) == 1:
                return path[path.index(nxt):]
            if not state.get(nxt):
                found = visit(nxt)
                if found:
                    return found
        state[pid] = 2
        path.pop()
        return None

    for pid in waits:
        if not state.get(pid):
            found = visit(pid)
            if found:
                return [next(p for p in word if p["pid"] == x) for x in found]
    return []


def cut_turn_block(procs, act):
    """After-matte steps held behind one that only waits (the user, 2026-11-30 10:50 AM: "no cuts running"): every after-matte step
    waits at its start for each after-matte step started before it (animals-after-matte.py, one cut step at a time), so a step that sits
    in its own wait for mattes hours away (isolde-v2-after-matte.py all, 4:40 AM) holds every cut started after it. Only when nothing of
    the cut side moves (no cut, apply, sizes or cook, no after-matte step using the processor). Returns (since when, [the waiting steps])
    or None."""
    py = [p for p in procs if p["name"].lower() == "python.exe" and p.get("start")]
    if any(p["name"].lower() == "cooker.exe" for p in procs) or any(
            re.search(r"video_sprite\.py|apply_sprite|cook-once|cook-now|frame_scale", p.get("cmd") or "", re.I) for p in py):
        return None
    # a step whose child mattes now is in its matte part, not waiting to cut (the user, 2026-12-08 1:10 AM, pasting "yet 1 cut step
    # waits: greater-familiar-after-matte.py all ... its log: matte GreaterFamiliarWalkDown.mp4": it was matting)
    kids = {}
    for p in procs:
        kids.setdefault(p.get("ppid"), []).append(p)

    def matting(pid, n=0):
        return n < 8 and any(re.search(r"video_matte|hair_hr_matte|vit_matte", k.get("cmd") or "", re.I) or matting(k["pid"], n + 1)
                             for k in kids.get(pid, []))
    steps = sorted([p for p in py if re.search(r"-after-matte\.py", p.get("cmd") or "", re.I) and not matting(p["pid"])],
                   key=lambda p: (p["start"], p["pid"]))
    if not steps or any(act.get(p["pid"], 0) > 0.05 for p in steps):
        _cut_idle.clear()
        return None
    # since 2026-11-30 5 PM a step no longer waits for the older ones (animals-after-matte.py); what holds a step now is its own wait
    # (Isolde V2's probe counted itself and saw a cut forever, 11:30 PM, the user: "always a mess in this line"): steps that wait while
    # no cut, apply or cook runs, for 3 minutes or more (a gap between two cuts is not a stall), each with its log's last line
    t0 = _cut_idle.setdefault("since", time.time())
    if time.time() - t0 < 180:
        return None
    return t0, steps


_cut_idle = {}


_cpu = {}       # process id -> (start, processor seconds, when read): how busy each job is between two readings

# graphics-card memory per process (the user, 2026-12-10: "deveria colocar quando esse processo novo gasta de Vram tbm", the new
# VideoMaMa/MatAnyone mattes run on the card, not the CPU). Windows' own counter "GPU Process Memory\Dedicated Usage" (nvidia-smi
# shows N/A per process under WDDM); typeperf takes ~3 s, so a thread reads it every 5 s and the cards use the last reading.
_vram = {"by": {}, "at": 0.0, "total": None, "started": False}


def _vram_reader():
    import csv
    try:
        out = subprocess.run(["nvidia-smi", "--query-gpu=memory.total", "--format=csv,noheader,nounits"], capture_output=True,
                             text=True, creationflags=0x08000000, timeout=20).stdout
        _vram["total"] = float(out.split()[0]) / 1024
    except Exception:
        pass
    while True:
        try:
            out = subprocess.run(["typeperf", r"\GPU Process Memory(*)\Dedicated Usage", "-sc", "1"], capture_output=True,
                                 text=True, creationflags=0x08000000, timeout=30).stdout
            rows = [r for r in csv.reader(l for l in out.splitlines() if l.startswith('"'))]
            by = {}
            if len(rows) >= 2:
                for h, v in zip(rows[0][1:], rows[1][1:]):
                    m = re.search(r"pid_(\d+)_", h)
                    if m:
                        try:
                            by[int(m.group(1))] = by.get(int(m.group(1)), 0.0) + float(v)
                        except ValueError:
                            pass
            _vram["by"], _vram["at"] = by, time.time()
        except Exception:
            pass
        time.sleep(5)


def vram_now():
    """{process id: graphics-card bytes} from the last reading (empty until the first one, or if it is older than 30 s)."""
    if not _vram["started"]:
        _vram["started"] = True
        threading.Thread(target=_vram_reader, daemon=True).start()
    return _vram["by"] if time.time() - _vram["at"] < 30 else {}


def busy_now(procs, now):
    """{process id: processor cores in use since the reading at least 5 s before} for the processes read before; a job that sleeps
    while it waits its turn uses ~0 (the user, 2026-11-29: "diz que tem 5 trabalhos em andamento mas nenhum deles se move")."""
    out, alive = {}, set()
    for p in procs:
        if p.get("cpu") is None or not p.get("start"):
            continue
        alive.add(p["pid"])
        prev = _cpu.get(p["pid"])
        if prev and abs(prev[0] - p["start"]) < 1 and now - prev[2] >= 5:
            out[p["pid"]] = max(0.0, p["cpu"] - prev[1]) / (now - prev[2])
        if not prev or abs(prev[0] - p["start"]) >= 1 or now - prev[2] >= 5:
            _cpu[p["pid"]] = (p["start"], p["cpu"], now)
    for pid in [k for k in _cpu if k not in alive]:
        del _cpu[pid]
    for pid in [k for k in _cutwrites if k not in alive]:
        del _cutwrites[pid]
    return out


def list_processes_ps():
    """The same through Get-CimInstance, only if the direct read above ever fails (hidden: no window)."""
    import subprocess
    q = ("Get-CimInstance Win32_Process -Filter \"Name='python.exe' OR Name='pythonw.exe' OR Name='powershell.exe' OR Name='pwsh.exe' "
         "OR Name='cmd.exe' OR Name='Cooker.exe'\" | ForEach-Object { [pscustomobject]@{pid=[int]$_.ProcessId; ppid=[int]$_.ParentProcessId; "
         "name=$_.Name; cmd=$_.CommandLine; start=([DateTimeOffset]$_.CreationDate).ToUnixTimeSeconds()} } | ConvertTo-Json -Compress")
    r = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", q], capture_output=True, text=True, timeout=60,
                       creationflags=0x08000000)
    rows = json.loads(r.stdout or "[]")
    rows = rows if isinstance(rows, list) else [rows]
    return [{"pid": x["pid"], "ppid": x["ppid"], "name": x["name"], "cmd": x.get("cmd") or "", "start": x.get("start")} for x in rows]


# ------------------------------------------------------------------------------------------------------------------- files, cached
def norm(p):
    if not p:
        return ""
    p = p.strip().strip('"').strip("'")
    if not os.path.isabs(p):
        p = os.path.join(ROOT, p)
    return NC(os.path.normpath(p))


_frames = {}


def frames_in(folder, first, last, fresh=False):
    """(how many alpha-NNNN.png of first..last are in the folder, their times sorted)."""
    try:
        mt = os.stat(folder).st_mtime_ns
    except OSError:
        return 0, []
    key = (folder, first, last)
    c = _frames.get(key)
    if c and c[0] == mt and not fresh:
        return c[1], c[2]
    times = []
    try:
        with os.scandir(folder) as it:
            for e in it:
                n = e.name
                if n.startswith("alpha-") and n.endswith(".png"):
                    try:
                        i = int(n[6:-4])
                    except ValueError:
                        continue
                    if first <= i <= last:
                        times.append(e.stat().st_mtime)
    except OSError:
        return 0, []
    times.sort()
    n = len(times)
    # the graphics card's matte writes its frames only at the end of a window (VideoMaMa) or of the clip: its own count is in
    # gpu-matte.json (the user, 12-10 4 PM: "a informação ta sempre incompleta em todos os cards": the Plant showed 0 of 143 at 82)
    try:
        st = json.load(open(os.path.join(folder, "gpu-matte.json"), encoding="utf-8"))
        if str(st.get("model") or "").endswith("-running") and st.get("progress"):
            n = max(n, min(int(st["progress"]), last - first + 1))
            times = times or [os.path.getmtime(os.path.join(folder, "gpu-matte.json"))]
    except (OSError, ValueError, TypeError):
        pass
    _frames[key] = (mt, n, times)
    return n, times


_pngs = {}


def newest_png(folder):
    try:
        mt = os.stat(folder).st_mtime_ns
    except OSError:
        return None
    c = _pngs.get(folder)
    if c and c[0] == mt:
        return c[1]
    best = None
    try:
        with os.scandir(folder) as it:
            for e in it:
                if e.name.endswith(".png"):
                    t = e.stat().st_mtime
                    best = t if best is None or t > best else best
    except OSError:
        return None
    _pngs[folder] = (mt, best)
    return best


_tails = {}
_quiet = {}      # queue process id -> when it was first seen with nothing running under it


def tail(path, nbytes=8192):
    """The end of a log, NUL bytes dropped (the queue logs mix UTF-16 and UTF-8 lines). (text, modified time)."""
    try:
        st = os.stat(path)
    except OSError:
        return "", None
    key = (st.st_size, st.st_mtime_ns)
    c = _tails.get(path)
    if c and c[0] == key:
        return c[1], st.st_mtime
    try:
        with open(path, "rb") as f:
            f.seek(max(0, st.st_size - nbytes))
            b = f.read()
    except OSError:
        return "", st.st_mtime
    t = b.replace(b"\x00", b"").decode("utf-8", "replace").replace("\ufeff", "").replace("\r", "")
    _tails[path] = (key, t)
    return t, st.st_mtime


def last_line(text):
    for line in reversed(text.split("\n")):
        if line.strip():
            return line.strip()
    return ""


_json = {}


def load_json(path):
    try:
        mt = os.stat(path).st_mtime_ns
    except OSError:
        return None
    c = _json.get(path)
    if c and c[0] == mt:
        return c[1]
    try:
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
    except (OSError, ValueError):
        d = None
    _json[path] = (mt, d)
    return d


# ------------------------------------------------------------------------------------------------------------------- queue scripts
# The queues are PowerShell scripts written by many sessions in a few shapes: Matte "out" "video" first last [crop] through a function;
# a $jobs array walked by foreach; Step "name" "command"; foreach ($s in 'spec', 'cut', ...) over an after-matte script; run_all.ps1's
# @{ Name = ...; Commands = @((M ...), (P 'x.py' 'step')) }. This reads them as far as they can be read: the variables, the loops over
# literal lists, the calls of its own functions, then the commands in order. Nothing in a script is ever run.
VARREF = re.compile(r"\$\(\s*\$(\w+)(?:\[(\d+)\])?\s*\)|\$\{(\w+)\}|\$(\w+)(?:\[(\d+)\])?")
BARE = re.compile(r"\$(\w+)(?:\[(\d+)\])?")
SKIP_LINE = re.compile(r"(?i)-match\b|-eq\b|-like\b|Get-CimInstance|Get-Process|Remove-Item|Out-File|Write-Host|ReadAllText|"
                       r"WriteAllText|Test-Path|\.Replace\(")
RX_MATTE = re.compile(r"(?i)_?video_matte(?:_now)?\.py[\"']?")
RX_CUT = re.compile(r"(?i)video_sprite\.py[\"']?")
RX_PY = re.compile(r"(?i)(?<![\w.\-])([\w\-][\w.\-]*)\.py\b[\"']?")
RX_COOK = re.compile(r"(?i)\bCooker\.exe\b")
RX_FUNC = re.compile(r"(?im)^[ \t]*function[ \t]+([\w-]+)[ \t]*(\(([^)]*)\))?[ \t]*\{")
RX_ASSIGN = re.compile(r"(?m)^[ \t]*\$(\w+)[ \t]*=[ \t]*")
RX_FOREACH = re.compile(r"(?i)\bforeach[ \t]*\([ \t]*\$(\w+)[ \t]+in[ \t]+")
RX_PIPE = re.compile(r"(?i)\|[ \t]*(?:ForEach-Object|%)[ \t]*\{")
RX_LIST_BEFORE = re.compile(r"((?:'[^'\n]*'|\"[^\"\n]*\")(?:[ \t]*,[ \t]*(?:'[^'\n]*'|\"[^\"\n]*\"))*|\$\w+)[ \t]*$")
RX_NAME = re.compile(r"(?m)\bName[ \t]*=[ \t]*(\"[^\"\n]*\"|'[^'\n]*')")


def strip_comments(t):
    t = re.sub(r"<#.*?#>", lambda m: re.sub(r"[^\n]", " ", m.group(0)), t, flags=re.S)
    out = []
    for line in t.split("\n"):
        q, cut, i = None, len(line), 0
        while i < len(line):
            ch = line[i]
            if q:
                if ch == "`" and q == '"':
                    i += 2
                    continue
                if ch == q:
                    q = None
            elif ch in "\"'":
                q = ch
            elif ch == "#" and (i == 0 or line[i - 1] in " \t;{(,"):
                cut = i
                break
            i += 1
        out.append(line[:cut] + " " * (len(line) - cut))
    return "\n".join(out)


def close_of(t, i, o, c):
    """Index just after the bracket that closes the one at t[i] (strings skipped)."""
    depth, q, n = 0, None, len(t)
    while i < n:
        ch = t[i]
        if q:
            if ch == "`" and q == '"':
                i += 2
                continue
            if ch == q:
                q = None
        elif ch in "\"'":
            q = ch
        elif ch == o:
            depth += 1
        elif ch == c:
            depth -= 1
            if depth == 0:
                return i + 1
        i += 1
    return n


def string_mask(t):
    m = bytearray(len(t))
    q, s, i, n = None, 0, 0, len(t)
    while i < n:
        ch = t[i]
        if q:
            if ch == "`" and q == '"':
                i += 2
                continue
            if ch == q or ch == "\n":
                m[s:i + 1] = b"\x01" * (i + 1 - s)
                q = None
        elif ch in "\"'":
            q, s = ch, i
        i += 1
    return m


def args_of(t, i, multiline=False):
    """The argument tokens from t[i] to the end of the statement: quoted strings, (...) / @(...) groups, bare words."""
    toks, n = [], len(t)
    while i < n:
        ch = t[i]
        if ch in " \t," or (multiline and ch in "\r\n"):
            i += 1
            continue
        if ch in "\r\n;|})>{" or t.startswith("*>", i) or t.startswith("2>", i):
            break
        if ch in "\"'":
            j = i + 1
            while j < n and t[j] != ch:
                j += 2 if (ch == '"' and t[j] == "`") else 1
            toks.append(t[i:j + 1])
            i = j + 1
            continue
        if ch == "(" or t.startswith("@(", i):
            j = close_of(t, i + (1 if ch == "@" else 0), "(", ")")
            toks.append(t[i:j])
            i = j
            continue
        j = i
        while j < n and t[j] not in " \t,;|(){}\"'\r\n":
            j += 1
        if j == i:
            i += 1
            continue
        toks.append(t[i:j])
        i = j
    return toks


def lookup(env, name, idx):
    v = env.get(name.lower())
    if v is None:
        return None
    if idx is not None:
        return v[int(idx)] if isinstance(v, list) and int(idx) < len(v) else None
    return v


def flat(v):
    return " ".join(flat(x) for x in v) if isinstance(v, list) else str(v)


def expand_dq(s, env):
    def rep(m):
        if m.group(1):
            v = lookup(env, m.group(1), m.group(2))
        elif m.group(3):
            v = lookup(env, m.group(3), None)
        else:
            v = lookup(env, m.group(4), None)          # "$j[0]" is $j and then the text [0]
            if v is not None and m.group(5) is not None:
                return flat(v) + "[" + m.group(5) + "]"
        return m.group(0) if v is None else flat(v)
    return VARREF.sub(rep, s)


def val(tok, env):
    if not tok:
        return ""
    if tok[0] == '"':
        return expand_dq(tok[1:-1], env).replace("`", "")
    if tok[0] == "'":
        return tok[1:-1]
    if tok.startswith("@(") or tok.startswith("("):
        inner = tok[2:-1] if tok[0] == "@" else tok[1:-1]
        parts = args_of(inner, 0, multiline=True)
        if tok[0] == "(" and parts and not re.match(r"[\"'$@(\d-]", parts[0]):
            return tok                                   # a command, like (Pick $P "Sapling Idle*")
        return [val(p, env) for p in parts]
    m = BARE.fullmatch(tok)
    if m:
        v = lookup(env, m.group(1), m.group(2))
        return tok if v is None else v
    return tok


def quote(v):
    if isinstance(v, list):
        return "@(" + ", ".join(quote(x) for x in v) + ")"
    return '"' + str(v).replace('"', "'") + '"'


def expand_text(t, env):
    out, i, n = [], 0, len(t)
    while i < n:
        ch = t[i]
        if ch == '"':
            j = i + 1
            while j < n and t[j] != '"' and t[j] != "\n":
                j += 2 if t[j] == "`" else 1
            out.append('"' + expand_dq(t[i + 1:j], env) + '"')
            i = j + 1
            continue
        if ch == "'":
            j = t.find("'", i + 1)
            j = n - 1 if j < 0 else j
            out.append(t[i:j + 1])
            i = j + 1
            continue
        if ch == "$" or (ch == "@" and (i == 0 or t[i - 1] in " \t(,")):   # $name, and @name (splatting: & python @cmd)
            m = BARE.match("$" + t[i + 1:i + 80]) if ch == "@" else BARE.match(t, i)
            end = (i + m.end()) if (m and ch == "@") else (m.end() if m else 0)
            if m and not t.startswith(".", end) and not t.startswith("(", i + 1):
                v = lookup(env, m.group(1), m.group(2))
                if v is not None:
                    out.append(" ".join(quote(x) for x in v) if ch == "@" and isinstance(v, list) else quote(v))
                    i = end
                    continue
        out.append(ch)
        i += 1
    return "".join(out)


def blank(t, a, b):
    return t[:a] + re.sub(r"[^\n]", " ", t[a:b]) + t[b:]


def as_int(v):
    try:
        return int(str(v).strip())
    except ValueError:
        return None


def direct_items(text, env):
    """The commands written out in these lines (variables expanded): mattes, cuts, script steps, cooks."""
    items = []
    for line in text.split("\n"):
        if not line.strip() or SKIP_LINE.search(line):
            continue
        x = expand_text(line, env)
        found = []
        for m in RX_MATTE.finditer(x):
            a = [val(k, env) for k in args_of(x, m.end())]
            if len(a) >= 4 and as_int(a[2]) is not None and as_int(a[3]) is not None:
                found.append((m.start(), {"kind": "matte", "video": flat(a[0]), "out": norm(flat(a[1])),
                                          "first": as_int(a[2]), "last": as_int(a[3])}))
        for m in RX_CUT.finditer(x):
            a = [flat(val(k, env)) for k in args_of(x, m.end())]
            if a and a[0].lower().endswith(".json"):
                only = a[a.index("--only") + 1] if "--only" in a and a.index("--only") + 1 < len(a) else ""
                found.append((m.start(), {"kind": "cut", "spec": norm(a[0]), "only": only}))
        for m in RX_PY.finditer(x):
            name = m.group(1).lower()
            if "video_matte" in name or "video_sprite" in name:
                continue
            args = []
            for k in args_of(x, m.end()):
                v = flat(val(k, env))
                if not re.fullmatch(r"[\w][\w\-]*", v):
                    break
                args.append(v)
            found.append((m.start(), {"kind": "step", "script": name + ".py", "args": args}))
        for m in RX_COOK.finditer(x):
            found.append((m.start(), {"kind": "cook"}))
        items += [it for _, it in sorted(found, key=lambda f: f[0])]
    return items


def scan(t, env, funcs, depth=0):
    """Items in order, each (position, item); t has function bodies already blanked."""
    chunks = []
    if depth > 4:
        return chunks
    smask = string_mask(t)
    work = t
    # loops over a list: foreach ($x in 'a', 'b') { ... } and 'a', 'b' | ForEach-Object { ... $_ ... }
    loops = []
    for m in RX_FOREACH.finditer(t):
        if smask[m.start()]:
            continue
        close = close_of(t, m.start() + t[m.start():].index("("), "(", ")")
        coll = [val(k, env) for k in args_of(t, m.end())]
        brace = t.find("{", close - 1)
        if brace < 0:
            continue
        end = close_of(t, brace, "{", "}")
        loops.append((m.start(), end, m.group(1), coll, t[brace + 1:end - 1]))
    for m in RX_PIPE.finditer(t):
        if smask[m.start()]:
            continue
        lm = RX_LIST_BEFORE.search(t[:m.start()])
        if not lm:
            continue
        coll = [val(k, env) for k in args_of(lm.group(1), 0)]
        brace = m.end() - 1
        end = close_of(t, brace, "{", "}")
        loops.append((lm.start(1), end, "_", coll, t[brace + 1:end - 1]))
    loops.sort(key=lambda x: x[0])
    last_end = -1
    for start, end, var, coll, body in loops:
        if start < last_end:
            continue                                         # nested inside an earlier loop: handled by its own scan
        last_end = end
        work = blank(work, start, end)
        if len(coll) == 1 and isinstance(coll[0], list):
            coll = coll[0]
        if any(isinstance(c, str) and c.startswith("$") for c in coll) or not coll:
            continue                                         # a list we can't read (files found at run time): left out
        sub = []
        for k, c in enumerate(coll):
            e2 = dict(env)
            e2[var.lower()] = c
            sub += [it for _, its in scan(body, e2, funcs, depth + 1) for it in its]
        chunks.append((start, sub))
    # calls of the script's own functions
    smask = string_mask(work)
    calls = []
    for fname, (params, body, inline) in funcs.items():
        for m in re.finditer(r"(?:(?<=^)|(?<=[\s(;,{]))" + re.escape(fname) + r"(?=[ \t]+[^\s=|])", work, re.M):
            if smask[m.start()]:
                continue
            toks = args_of(work, m.end())
            end = m.end()
            if toks:
                last = toks[-1]
                end = work.index(last, end) + len(last)
            calls.append((m.start(), end, fname, toks))
    calls.sort(key=lambda x: x[0])
    for start, end, fname, toks in calls:
        params, body, inline = funcs[fname]
        work = blank(work, start, end)
        if inline is None:
            continue                                         # a check like Busy 'video_matte\.py|...': it runs nothing
        vals = [val(k, env) for k in toks]
        py = next((i for i, v in enumerate(vals) if isinstance(v, str) and re.fullmatch(r"[^|*?\s]*[\w\-]\.py", v.strip(), re.I)), None)
        if py is not None:                                   # (P 'garam-after-matte.py' 'spec'): the step itself
            name = os.path.basename(vals[py]).lower()
            args = [a for v in vals[py + 1:] for a in (v if isinstance(v, list) else [v]) if re.fullmatch(r"[\w][\w\-]*", str(a))]
            if "video_matte" not in name and "video_sprite" not in name:
                chunks.append((start, [{"kind": "step", "script": name, "args": args}]))
            continue
        if not inline:
            continue
        e2 = dict(env)
        for k, p in enumerate(params):
            e2[p.lower()] = vals[k] if k < len(vals) else ""
        chunks.append((start, [it for _, its in scan(body, e2, funcs, depth + 1) for it in its]))
    # what is left: the commands written out
    pos = 0
    for line in work.split("\n"):
        its = direct_items(line, env)
        if its:
            chunks.append((pos, its))
        pos += len(line) + 1
    chunks.sort(key=lambda c: c[0])
    return chunks


_plans = {}


# Python queues (the matte lanes, fila-recortes*.py, 2026-11-29): a script in build/video-cut that runs video_matte.py itself, one video
# after another, from its own matte("unit", video, "out", first, last) lines, from_list("unit", "x-after-matte.py") (that script's VIDEOS
# rows and D folder) and a json.load(...) list of {out, first, last}. Read with ast and regexes; nothing in it is ever run.
RX_PQ_FROM = re.compile(r'^\s*from_list\(\s*"[^"\n]*"\s*,\s*"([^"\n]+\.py)"\s*\)')
RX_PQ_MATTE = re.compile(r'^\s*matte\(\s*"[^"\n]*"\s*,\s*[^,\n]+,\s*"([^"\n]+)"\s*,\s*(\d+)\s*,\s*(\d+)')
RX_PQ_JSON = re.compile(r'json\.load\(\s*open\(\s*os\.path\.join\(\s*\w+\s*,\s*"([^"\n]+\.json)"')
RX_PQ_LOG = re.compile(r'(?m)^LOG\s*=\s*os\.path\.join\(\s*\w+\s*,\s*"([^"\n]+)"\s*\)')
RX_PQ_SUB = re.compile(r'subprocess\.run\(.*os\.path\.join\(\s*V\s*,\s*"([\w\-]+\.py)"\s*\)')   # a lane that runs another lane at its end
_pyconsts, _pyq = {}, {}


def py_consts(path):
    """The literal top-level constants of a Python script (VIDEOS, D, ...), read with ast, cached until the file changes."""
    try:
        mt = os.stat(path).st_mtime_ns
    except OSError:
        return {}
    c = _pyconsts.get(path)
    if c and c[0] == mt:
        return c[1]
    out = {}
    try:
        tree = ast.parse(open(path, encoding="utf-8", errors="replace").read())
        for node in tree.body:
            if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
                try:
                    out[node.targets[0].id] = ast.literal_eval(node.value)
                except (ValueError, TypeError, SyntaxError, RecursionError):
                    pass
    except (OSError, SyntaxError, ValueError):
        pass
    _pyconsts[path] = (mt, out)
    return out


def py_queue_text(path):
    """The text of a Python script in build/video-cut that runs mattes itself (a matte lane), else None. Cached until it changes."""
    if not path.lower().endswith(".py") or NC(os.path.dirname(path)) != NC(VC) or "after-matte" in os.path.basename(path).lower():
        return None
    try:
        mt = os.stat(path).st_mtime_ns
    except OSError:
        return None
    c = _pyq.get(path)
    if c and c[0] == mt:
        return c[1]
    try:
        t = open(path, "rb").read().decode("utf-8-sig", "replace").replace("\r", "")
    except OSError:
        t = ""
    lane = os.path.exists(os.path.splitext(path)[0] + ".status.json")      # a lane that writes its own list and states (fila-cortes-mc2.py)
    t = t if (lane or ("video_matte.py" in t and "subprocess" in t and (RX_PQ_JSON.search(t) or "def matte(" in t))) else None
    _pyq[path] = (mt, t)
    return t


_autoq = {}
_lane_scripts_now = set()   # the scripts running as queues at the last reading (a step record of one of them is not "ended")


def auto_lane_text(path):
    """A Python script in build/video-cut that calls video_matte.py itself (a list of videos and a loop: novos-34-fila.py, mc-34-fila.py,
    birolho-legs-r03.py, 2026-12-02) in a shape the line reader above can't read, else None. Only a real call counts (a string with
    video_matte.py inside a call), never a word in a comment or a docstring. Used for running scripts only (the user, 2026-12-02: "none of
    the newly added jobs appear in the list, it must auto update"): their list comes from a dry run (auto_lane_plan)."""
    if not path.lower().endswith(".py") or NC(os.path.dirname(path)) != NC(VC) or "after-matte" in os.path.basename(path).lower():
        return None
    try:
        mt = os.stat(path).st_mtime_ns
    except OSError:
        return None
    c = _autoq.get(path)
    if c and c[0] == mt:
        return c[1]
    t = None
    try:
        import ast
        src = open(path, "rb").read().decode("utf-8-sig", "replace")
        for node in ast.walk(ast.parse(src)):
            if isinstance(node, ast.Call) and any(isinstance(s, ast.Constant) and isinstance(s.value, str) and "video_matte" in s.value
                                                  for a in list(node.args) + [k.value for k in node.keywords] for s in ast.walk(a)):
                t = src.replace("\r", "")
                break
    except (OSError, SyntaxError, ValueError):
        t = None
    _autoq[path] = (mt, t)
    return t


AUTO_PLANS_DIR = os.path.join(ROOT, "build", "status-app", "plans")


def auto_lane_plan(path):
    """The mattes a running auto lane will make, in order, from a dry run of it (lane_plan.py, nothing run or changed), refreshed every 2
    minutes into build/status-app/plans/<lane>.plan.json; the lane's log from its LOG line."""
    text = auto_lane_text(path)
    if text is None:
        return None
    os.makedirs(AUTO_PLANS_DIR, exist_ok=True)
    pfile = os.path.join(AUTO_PLANS_DIR, os.path.splitext(os.path.basename(path))[0] + ".plan.json")
    if not os.path.exists(pfile) or time.time() - os.path.getmtime(pfile) > 120 or os.path.getmtime(pfile) < os.path.getmtime(path):
        try:
            import subprocess
            subprocess.run([sys.executable, "-I", os.path.join(HERE, "lane_plan.py"), path, pfile], cwd=ROOT, timeout=30,
                           capture_output=True, creationflags=0x08000000)
        except Exception:
            pass
        if os.path.exists(pfile) and time.time() - os.path.getmtime(pfile) > 120:
            os.utime(pfile)
    items = []
    pj = load_json(pfile)
    for i, it in enumerate(pj if isinstance(pj, list) else []):
        if isinstance(it, dict) and it.get("out") and isinstance(it.get("first"), int) and isinstance(it.get("last"), int):
            items.append({"kind": "matte", "out": norm(it["out"]), "first": it["first"], "last": it["last"], "pos": i, "group": -1})
    lm = RX_PQ_LOG.search(text) or re.search(r'(?m)^LOG\s*=\s*os\.path\.join\([^\n]*"([^"\n]+\.log)"\s*\)', text)
    return {"items": items, "groups": [], "log": norm(os.path.join(VC, os.path.basename(lm.group(1)))) if lm else None, "path": path}


def parse_py_queue(path, depth=0):
    """The plan of a matte lane, read fresh each time (the lists it reads live in other files)."""
    text = py_queue_text(path)
    if text is None:
        return auto_lane_plan(path)
    items = []

    def add(out, first, last, pos):
        items.append({"kind": "matte", "out": norm(out), "first": first, "last": last, "pos": pos, "group": -1})

    # <lane>.status.json beside it (fila-cortes-mc2.py): its own list with each job's state (it runs the first READY job, not the next)
    sj = load_json(os.path.splitext(path)[0] + ".status.json")
    if isinstance(sj, list):
        for i, it in enumerate(sj):
            if isinstance(it, dict) and it.get("script"):
                items.append({"kind": "step", "script": it["script"], "args": [str(a) for a in it.get("args") or []], "pos": i, "group": -1,
                              "lane_state": it.get("state") or "waiting"})
        lm = RX_PQ_LOG.search(text)
        return {"items": items, "groups": [], "log": norm(os.path.join(VC, lm.group(1))) if lm else None, "path": path}
    # <lane>.plan.json beside it (fila-mc.py: its whole list in order, Salazar's loop included): the list, not the lines; rebuilt by a
    # dry run of the lane (lane_plan.py) every 2 minutes, so what the lane reads from other files is never missed
    pfile = os.path.splitext(path)[0] + ".plan.json"
    if os.path.exists(pfile) and time.time() - os.path.getmtime(pfile) > 120:
        try:
            import subprocess
            subprocess.run([sys.executable, "-I", os.path.join(HERE, "lane_plan.py"), path, pfile], cwd=ROOT, timeout=30,
                           capture_output=True, creationflags=0x08000000)
        except Exception:
            pass
        if time.time() - os.path.getmtime(pfile) > 120:
            os.utime(pfile)                     # a failed dry run waits 2 minutes before the next try, the old list stays
    pj = load_json(pfile)
    if isinstance(pj, list):
        for i, it in enumerate(pj):
            if isinstance(it, dict) and it.get("out") and isinstance(it.get("first"), int) and isinstance(it.get("last"), int):
                add(it["out"], it["first"], it["last"], i)
    for pos, line in enumerate(text.split("\n")):
        if isinstance(pj, list) and not RX_PQ_SUB.search(line):
            continue
        m = RX_PQ_FROM.match(line)
        if m:
            c = py_consts(os.path.join(VC, m.group(1)))
            d = c.get("D")
            for row in c.get("VIDEOS") or []:
                if isinstance(d, str) and isinstance(row, (list, tuple)) and len(row) >= 3 and isinstance(row[2], int):
                    add(f"{d}/{row[1]}", 0, row[2], pos)
            continue
        m = RX_PQ_MATTE.match(line)
        if m:
            add(m.group(1), int(m.group(2)), int(m.group(3)), pos)
            continue
        m = RX_PQ_SUB.search(line)
        if m and depth < 2:                 # fila-metades.py ends by running fila-recortes.py: its list follows, the mattes not in ours
            sub = parse_py_queue(norm(os.path.join(VC, m.group(1))), depth + 1)
            for it in (sub or {}).get("items", []):
                if not any(same(it, x) for x in items):
                    items.append(dict(it, pos=pos))
            continue
        m = RX_PQ_JSON.search(line)
        if m:
            lst = load_json(os.path.join(VC, m.group(1)))
            for it in lst if isinstance(lst, list) else []:
                if isinstance(it, dict) and not it.get("dup") and it.get("out") and isinstance(it.get("first"), int) \
                        and isinstance(it.get("last"), int):
                    add(it["out"], it["first"], it["last"], pos)
    lm = RX_PQ_LOG.search(text)
    return {"items": items, "groups": [], "log": norm(os.path.join(VC, lm.group(1))) if lm else None, "path": path}


def step_mattes(it):
    """The mattes a unit's finishing script makes itself when a queue runs it whole ("all", "matte" or no word): its MATTES rows
    (name, first, last, ...) or VIDEOS rows (video, folder, last, ...) under its D folder, read with ast. The Radiant's step 24 of
    run_all.ps1 mattes its hover, walk up/down and recoil itself; they are listed before the step, so they are seen and saved."""
    if it["kind"] != "step" or not it["script"].lower().endswith("after-matte.py"):
        return []
    words = [a.lower() for a in it.get("args") or []]
    if words and not ({"all", "matte"} & set(words)):
        return []
    c = py_consts(os.path.join(VC, it["script"]))
    d = c.get("D")
    if not isinstance(d, str):
        return []
    out = []
    for row in c.get("MATTES") or []:
        if isinstance(row, (list, tuple)) and len(row) >= 3 and isinstance(row[0], str) and isinstance(row[1], int) and isinstance(row[2], int):
            out.append({"kind": "matte", "out": norm(f"{d}/{row[0]}"), "first": row[1], "last": row[2], "pos": it["pos"], "inside": it["script"]})
    if not out:
        for row in c.get("VIDEOS") or []:
            if isinstance(row, (list, tuple)) and len(row) >= 3 and isinstance(row[1], str) and isinstance(row[2], int):
                out.append({"kind": "matte", "out": norm(f"{d}/{row[1]}"), "first": 0, "last": row[2], "pos": it["pos"], "inside": it["script"]})
    return out


def parse_queue(path):
    """{'items': [...], 'groups': [(position, title)], 'log': path or None} of a queue script, cached until the file changes."""
    if path.lower().endswith(".py"):
        return parse_py_queue(path)
    try:
        mt = os.stat(path).st_mtime_ns
    except OSError:
        return None
    c = _plans.get(NC(path))
    if c and c[0] == mt:
        return c[1]
    try:
        raw = open(path, "rb").read().decode("utf-8-sig", "replace").replace("\r", "")
    except OSError:
        return None
    t = strip_comments(raw)
    funcs, top = {}, t
    for m in RX_FUNC.finditer(t):
        brace = m.end() - 1
        end = close_of(t, brace, "{", "}")
        body = t[brace + 1:end - 1]
        plist = m.group(3)
        if plist is None:
            pm = re.match(r"\s*param\s*\(([^)]*)\)", body, re.I)
            plist = pm.group(1) if pm else ""
            if pm:
                body = body[pm.end():]
        params = re.findall(r"\$(\w+)", plist or "")
        # inline: a function that runs a command (Matte, M, P, Step); None: a check (Busy, EarlierMatting, Pick) that runs nothing
        if re.search(r"(?i)Get-CimInstance|Get-Process|Get-ChildItem", body):
            inline = None
        else:
            inline = bool(re.search(r"(?i)video_matte|video_sprite|\.py\b|Cooker|cmd /c|python|\$Matte\b", body))
        funcs[m.group(1)] = (params, body, inline)
        top = blank(top, m.start(), end)
    env = {"psscriptroot": os.path.dirname(path)}
    for m in RX_ASSIGN.finditer(top):
        name, i = m.group(1), m.end()
        rest = top[i:]
        if rest.startswith("@(") or rest.startswith("("):
            expr = top[i:close_of(top, i + (1 if rest[0] == "@" else 0), "(", ")")]
            v = val(expr, env)
        else:
            toks = args_of(top, i)
            if len(toks) == 1 and re.match(r"[\"'$\d]", toks[0]):
                v = val(toks[0], env)
            elif len(toks) > 1 and all(k[0] in "\"'" for k in toks):
                v = [val(k, env) for k in toks]
            else:
                continue
        if isinstance(v, str) and v.startswith("$") and BARE.fullmatch(v):
            continue
        env[name.lower()] = v
    items = []
    for pos, its in scan(top, env, funcs):
        for it in its:
            it["pos"] = pos
            items += step_mattes(it)
            items.append(it)
    groups = [(m.start(), val(m.group(1), env)) for m in RX_NAME.finditer(top)]
    for it in items:   # run_all.ps1: the step (@{ Name = ... }) each command belongs to, for -From N
        it["group"] = max((g for g, (gpos, _) in enumerate(groups) if gpos <= it["pos"]), default=-1)
    log = env.get("log") if isinstance(env.get("log"), str) else None
    if not log:   # the extra-mattes scripts: the log their Out-File lines write
        for m in re.finditer(r"(?i)Out-File[^\n]*?(\"[^\"\n]+\.log\"|\$\w+)", top):
            v = flat(val(m.group(1), env))
            if v.lower().endswith(".log"):
                log = v
                break
    if not log:
        stem = os.path.splitext(os.path.basename(path))[0]
        log = next((c for c in (os.path.join(VC, stem + "-log.txt"), os.path.join(VC, stem + ".log")) if os.path.isfile(c)), None)
    plan = {"items": items, "groups": groups, "log": norm(log) if log else None, "path": path}
    _plans[NC(path)] = (mt, plan)
    return plan


# ------------------------------------------------------------------------------------------------------------------- jobs
RX_P_MATTE = re.compile(r"(?i)_?video_matte(?:_now)?\.py[\"']?\s+(\"[^\"]*\"|\S+)\s+(\"[^\"]*\"|\S+)\s+(\d+)\s+(\d+)")
RX_P_CUT = re.compile(r"(?i)video_sprite\.py[\"']?\s+(\"[^\"]*\"|\S+)")
RX_P_ONLY = re.compile(r"--only\s+(\"[^\"]*\"|\S+)")
RX_P_PY = re.compile(r"(?i)(\"[^\"]*\.py\"|[^\s\"]+\.py)(?=[\s\"]|$)(.*)$")
RX_P_PS1 = re.compile(r"(?i)(?:-File\s+|&\s*)(\"[^\"]+\.ps1\"|'[^']+\.ps1'|[^\s'\"]+\.ps1)")
RX_P_TEE = re.compile(r"(?i)Tee-Object\s+(?:-FilePath\s+)?('[^']+'|\"[^\"]+\"|\S+)")
RX_P_REDIRECT = re.compile(r">>\s*`?\\?\"?([^\"<>|`]+?\.log)")
QUEUE_SKIP = ("progresso", "build-", "capture-", "cine-progress")


def under_root(p):
    return p.startswith(NC(ROOT) + os.sep)


SCRATCH = os.path.join(os.environ.get("LOCALAPPDATA", r"C:\Users\evari\AppData\Local"), "Temp", "claude")
_found = {}


def find_script(rel):
    """Where a script named in a command line really is: the EmberEngineB folder, build/video-cut, or a Claude conversation's scratch
    folder (an agent's own script run from there, like garam_seams.py at 9:23 PM). Looked up once per name, again after 10 minutes."""
    if os.path.isabs(rel) and os.path.isfile(rel):
        return norm(rel)
    for c in (os.path.join(ROOT, rel), os.path.join(VC, rel)):
        if os.path.isfile(c):
            return norm(c)
    hit = _found.get(rel)
    if hit and time.time() - hit[1] < 600:
        return hit[0]
    import glob
    paths = glob.glob(os.path.join(SCRATCH, "*", "*", "scratchpad", os.path.basename(rel)))
    best = max(paths, key=os.path.getmtime) if paths else None
    _found[rel] = (norm(best) if best else None, time.time())
    return _found[rel][0]


_about = {}


def script_about(path):
    """What a script says it does: its docstring's first paragraph (Python) or its first comment lines (PowerShell), in its author's words."""
    if not path:
        return None
    try:
        mt = os.path.getmtime(path)
    except OSError:
        return None
    c = _about.get(path)
    if c and c[0] == mt:
        return c[1]
    text, src = None, ""
    try:
        src = open(path, encoding="utf-8", errors="replace").read()
        if path.lower().endswith(".py"):
            doc = ast.get_docstring(ast.parse(src))
            text = doc.split("\n\n")[0] if doc else None
        else:
            lines = []
            for line in src.splitlines():
                if line.startswith("#"):
                    lines.append(line.lstrip("# ").rstrip())
                elif lines:
                    break
            text = " ".join(lines) or None
    except (OSError, SyntaxError, ValueError):
        text = None
    if text:
        text = re.sub(r"\s+", " ", text).strip()
        text = text if len(text) <= 300 else text[:297].rsplit(" ", 1)[0] + "…"
    if not text and path.lower().endswith(".py"):
        text = script_guess(src)
    _about[path] = (mt, text)
    return text


def script_guess(src):
    """A script with no description of its own (the user, 2026-12-07, a 'Drift' card that said nothing: "you cant start shit without
    information"): what its code shows: the files it reads, whether it writes anything, the heavy tools it calls and the names it
    looks for."""
    if not src:
        return None
    lits = re.findall(r"""['"]([^'"\n]{2,120})['"]""", src)
    files = []
    for s in lits:
        if re.search(r"\.(json|png|txt|log|mp4|csv)$", s, re.I) and s not in files:
            files.append(s)
    writes = re.search(r"open\([^)]*['\"][wa]b?['\"]|\.save\(|json\.dump\(|jsave\(|shutil\.|os\.(remove|replace|rename|unlink)|"
                       r"\.write\(|copyfile|rmtree", src)
    heavy = script_actions_text(src)
    names = []
    for s in re.findall(r"""(?:==|in \(|,)\s*['"]([A-Za-z][\w\-]{2,30})['"]""", src):
        if s not in names and not re.search(r"\.\w+$", s) and s.lower() not in ("png", "json", "rgba", "rgb", "utf-8", "pose", "clip"):
            names.append(s)
    parts = ["No description written by the agent that made it; from its code:"]
    if files:
        parts.append("reads " + ", ".join(files[:4]) + ("…" if len(files) > 4 else ""))
    parts.append("WRITES files" if writes else "writes nothing (only prints numbers)")
    if heavy:
        parts.append("runs " + heavy)
    if names:
        parts.append("looks at " + ", ".join(names[:6]))
    return parts[0] + " " + "; ".join(parts[1:]) + "."


def script_actions_text(src):
    """The heavy tools a script's own text calls (the same names script_actions gives)."""
    found = []
    for rx, word in ((r"[\\/]?video_matte\.py", "a matte"), (r"hair_hr_matte\.py|[^_]hr_matte\.py", "an HR matte"),
                     (r"vit_matte\.py", "a ViTMatte"), (r"video_sprite\.py", "a cut"), (r"Cooker\.exe|cook-once\.py", "a cook")):
        if re.search(rx, src) and word not in found:
            found.append(word)
    if re.search(r"SPRITES_DEFER_COOK\"?\]?\s*=\s*\"1\"", src) and "a cook" in found:
        found.remove("a cook")       # it leaves the cook for later: no cook of its own
    return ", ".join(found)


def classify(p):
    name, cmd = p["name"].lower(), p["cmd"] or ""
    if name == "cooker.exe":
        p["job"] = {"kind": "cook"}
        return
    if name == "cmd.exe":
        m = RX_P_REDIRECT.search(cmd)
        if m:
            p["redirect"] = norm(m.group(1))
        return
    if name in ("python.exe", "pythonw.exe"):
        if "status-app" in cmd.lower():
            return
        m = RX_P_MATTE.search(cmd)
        if m:
            crop = re.search(r"--crop\s+\"?(\d+,\d+,\d+,\d+)", cmd)
            p["job"] = {"kind": "matte", "video": m.group(1).strip('"'), "out": norm(m.group(2)), "first": int(m.group(3)),
                        "last": int(m.group(4)), "crop": crop.group(1) if crop else None}
            return
        m = RX_P_CUT.search(cmd)
        if m:
            o = RX_P_ONLY.search(cmd)
            p["job"] = {"kind": "cut", "spec": norm(m.group(1)), "only": o.group(1).strip('"') if o else ""}
            return
        m = RX_P_PY.search(cmd)
        if m and under_root(norm(m.group(1))) and (py_queue_text(norm(m.group(1))) is not None or
                                                   (auto_lane_plan(norm(m.group(1))) or {}).get("items")):
            p["queue"] = norm(m.group(1))                     # a matte lane: a queue, its mattes are its jobs
            return
        if m:
            raw = m.group(1).strip('"')
            path = find_script(raw)
            if not (under_root(norm(raw)) or path):
                return
            args = []
            for a in m.group(2).split():
                if a.startswith("-") or ">" in a or not re.fullmatch(r"[\w][\w\-]*", a):
                    break
                args.append(a)
            p["job"] = {"kind": "step", "script": os.path.basename(norm(raw)), "args": args, "path": path,
                        "outside": not (path and under_root(path)), "argv": m.group(2).split()}
        return
    if name in ("powershell.exe", "pwsh.exe"):
        m = RX_P_PS1.search(cmd)
        if not m:
            return
        s = m.group(1).strip('"').strip("'")
        cands = [s] if os.path.isabs(s) else [os.path.join(ROOT, s), os.path.join(VC, s)]
        for c in cands:
            c = norm(c)
            if under_root(c) and os.path.isfile(c) and not os.path.basename(c).startswith(QUEUE_SKIP):
                p["queue"] = c
                tee = RX_P_TEE.search(cmd)
                if tee:
                    p["qlog"] = norm(tee.group(1))
                return


def same(a, b):
    """The same piece of work (a plan item and a running job, or two plan items)."""
    if a["kind"] != b["kind"]:
        return False
    if a["kind"] == "matte":
        return a["out"] == b["out"] and not (a["last"] < b["first"] or b["last"] < a["first"])
    if a["kind"] == "cut":
        return a["spec"] == b["spec"] and (a.get("only") or "") == (b.get("only") or "")
    if a["kind"] == "step":
        return a["script"].lower() == b["script"].lower() and [x.lower() for x in a["args"][:1]] == [x.lower() for x in b["args"][:1]]
    return True


def describe_item(it, now_words=False):
    """(unit, what) of a plan item or a job, in plain words."""
    k = it["kind"]
    if k == "matte":
        unit, anim = matte_names(it["out"])
        return unit, (anim + " — matte" if anim else "matte")
    if k == "cut":
        v = version_of(it["spec"])
        return unit_of_spec(it["spec"]), (f"cutting the {v} version" if now_words else f"cut the {v} version")
    if k == "step":
        base = os.path.basename(it.get("path") or it["script"]).lower()
        av = [a.strip('"') for a in (it.get("argv") or [])]
        if base in ("hair_hr_matte.py", "hr_matte.py", "vit_matte.py") and av:
            # an HR run on its own (the one frame of Vespera's idle done again): whose, which clip, which frames
            folder = next((a for a in av if not a.startswith("-")), "")
            unit, anim = matte_names(NC(os.path.normpath(folder if os.path.isabs(folder) else os.path.join(ROOT, folder))))
            only = av[av.index("--only") + 1] if "--only" in av and av.index("--only") + 1 < len(av) else ""
            tool = "HR matte" if "hr" in base else "ViTMatte"
            what = f"{tool} of the {anim or os.path.basename(folder)} video" + (f", only frame {only}" if only and "," not in only else
                                                                             f", only frames {only}" if only else ", every frame")
            return unit, ("doing the " if now_words else "do the ") + what
        return step_words(it.get("path") or it["script"], it["args"], STEP_NOW if now_words else STEP_TODO)
    return None, ("packing the sprites into the game (cook)" if now_words else "pack the sprites into the game (cook)")


def matte_speed_from_logs(job, logs, now):
    tailname = os.sep.join(job["out"].split(os.sep)[-2:])
    best = None
    for lp in logs:
        if not lp:
            continue
        text, mt = tail(lp, 16384)
        if not text or mt is None or now - mt > 86400:      # a log held open by its writer can show an old time: a day is the limit
            continue
        for m in re.finditer(r"(?m)^(.*?): frame (\d+) \((\d+) done, ([\d.]+) s a frame\)", text):
            if NC(os.path.normpath(m.group(1).strip())).endswith(tailname):
                best = float(m.group(4))
    return best


def matte_job(p, all_mattes, logs, now):
    j = p["job"]
    total = j["last"] - j["first"] + 1
    done, times = frames_in(j["out"], j["first"], j["last"], fresh=True)
    start = p["start"] or 0
    recent = [t for t in times if t >= start - 1]
    speed, newest = None, (times[-1] if times else None)
    if len(recent) >= 6:
        k = min(len(recent), 21)
        speed = (recent[-1] - recent[-k]) / (k - 1)
    if speed is None:
        speed = matte_speed_from_logs(j, logs, now)
    unit, anim = matte_names(j["out"])
    tek = matte_actual(j["out"], done)
    card = {"kind": "matte", "unit": unit, "what": (cap(anim) if anim else "Matte") + (f" — {tek}" if tek else ""),
            "action": "Matte: cutting the figure out of the video", "done": done, "total": total, "label": "frames",
            "facts": [["Matte with", tek, "tools/scripts/sprites/matte_tek.py, the user's rule of 2026-12-10"]] if tek else [],
            "started": clock(p["start"], now), "warn": None, "speed": speed}
    waiting_for = [q for q in all_mattes if q is not p and (q["start"] or 0) < start]
    if not recent and waiting_for and done < total:
        card["action"] = "Matte: waiting for the matte before it to finish"
        card["state"] = "waiting"
    elif not recent and now - start < 300:
        card["action"] = "Matte: starting up"
    if speed:
        card["facts"].append(["Speed", f"{speed:.1f} s a frame", "measured"])
        if done < total and recent:
            fin = (newest or now) + (total - done) * speed
            card["facts"].append(["Done at about", clock(fin, now), "in " + span(fin - now)])
            card["finish"] = fin
    elif done < total:
        card["facts"].append(["Speed", "not measured yet", ""])
    if recent and newest and done < total and now - newest > max(600, 10 * (speed or 0)):
        card["warn"] = f"No new frame since {clock(newest, now)}."
    card["pct"] = round(100 * done / total) if total else 0
    return card


_cutwrites = {}   # running cut process id -> {output folder: the distinct times its newest frame was written since the cut started}


def cut_job(p, now):
    j = p["job"]
    spec = load_json(j["spec"]) or {}
    only = set(filter(None, j["only"].split(",")))
    clips = [c for c in spec.get("clips", []) if isinstance(c, dict) and (not only or c.get("clip") in only)]
    here = os.path.dirname(j["spec"])
    start = p["start"] or 0
    # a clip listed twice in a spec (Vespera's cut.json: special2, hit2, hit3, death2) is cut twice into the same folder, so "its folder was
    # written" cannot say how far the cut is (the user, 2026-11-29: "Vespera is done and the lane stoped" when it was not). A cut goes
    # through its list in order: how many parts are done is the largest count whose folders were all written since the cut started, with
    # each folder's last write in the same order as its last place in the list.
    occ = [os.path.join(here, f"{c.get('clip')}-{c.get('version', spec.get('version', ''))}") for c in clips]
    writes = {}
    for od in occ:
        if od not in writes:
            t = newest_png(od)
            writes[od] = t if t is not None and t >= start - 1 else None
    written = {od for od, t in writes.items() if t is not None}
    best, best_t = 0, []
    for n in range(len(occ), 0, -1):
        seen = occ[:n]
        if any(writes[od] is None for od in seen) or not written <= set(seen):
            continue
        last = {}
        for i, od in enumerate(seen):
            last[od] = i
        times = [writes[od] for od, _ in sorted(last.items(), key=lambda kv: kv[1])]
        if all(times[i] <= times[i + 1] + 1 for i in range(len(times) - 1)):
            best, best_t = n, times
            break
    parts = [(c.get("clip"), i < best) for i, c in enumerate(clips)]
    done_t = best_t
    done = sum(1 for _, ok in parts if ok)
    total = len(parts)
    cur = next((name for name, ok in parts if not ok), None)
    v = version_of(j["spec"])
    card = {"kind": "cut", "unit": unit_of_spec(j["spec"]), "what": f"Cutting the {v} version",
            "action": "Cut: making the game's sprites", "done": done, "total": total, "label": "parts", "facts": [],
            "started": clock(p["start"], now), "warn": None}
    if cur:
        part = CLIPS.get(cur, titled(cur).lower())
        # a part writes all its frames at once when it ends (Neera's idle, 2026-11-29: ~5 min of work, then its 64-144 frames in
        # 10 s), so the time on the part is what moves meanwhile
        since = max(done_t) if done_t else start
        card["now"] = f"Part {done + 1} of {total}: {part}, on it for {span(now - since)} (its frames are written all at once when it ends)"
        card["short"] = f"cutting the {v} version, part {done + 1} of {total} ({part})"
    elif total:
        card["now"] = "Every part is cut; writing the results"
    if done and done < total:
        pace = (max(done_t) - start) / done
        fin = start + pace * total
        card["facts"].append(["Pace", f"{span(pace)} a part", "measured"])
        card["facts"].append(["Done at about", clock(fin, now), "in " + span(fin - now)])
        card["finish"] = fin
    card["pct"] = round(100 * done / total) if total else 0
    return card


TIER_WORDS = {"cut.json": "Alta (+ Cinemática)", "cut-64-media.json": "Média 64", "cut-36-media.json": "Leve 36",
              "cut-cine-media.json": "Cinemática"}


def cut_log(path, start, now):
    """A job that cuts its moves one by one and logs "cut <spec> <move> try n" / "done <spec> <move>" / "GAVE UP <spec> <move>"
    (vespera-v3-hr.py, hr_chain.py): every tier's moves with their state, the cuts done of all, the measured minutes a move in the
    tier cutting now and the end from that pace. Only the lines of this run (the log's clock times since the job started)."""
    try:
        text = open(path, encoding="utf-8", errors="replace").read()
    except OSError:
        return None
    m = re.search(r"""LOG\s*=.*?["']([\w.\-]+\.log)["']""", text)
    if not m:
        return None
    logp = os.path.join(VC, m.group(1))
    # several jobs write one log (vespera-v3-whole.log: "[hair]" and "[hr]"): only this script's own tag
    tg = re.search(r"""["']\[([\w\-]+)\] ["']""", text)
    tag = f"[{tg.group(1)}]" if tg else None
    specs = None
    for lm in re.finditer(r"for \w+ in (\[[^\]]*\.json[^\]]*\])", text):
        specs = re.findall(r"""["']([\w.\-]+\.json)["']""", lm.group(1))
    cm = re.search(r"CLIPS\s*=\s*\[([^\]]*)\]", text)
    clips = re.findall(r"""["']([\w\-]+)["']""", cm.group(1)) if cm else []
    if not specs or not clips:
        return None
    body, _ = tail(logp, 400000)
    if not body:
        return None
    lt = time.localtime(start)
    s_min = lt.tm_hour * 60 + lt.tm_min
    span_min = (now - start) / 60.0
    if span_min > 23 * 60:
        return None
    lines = []
    for line in reversed(body.split("\n")):
        tm = re.match(r"\s*(\d{1,2}):(\d\d)\s*([AP]M)", line)
        if not tm:
            continue
        mins = (int(tm.group(1)) % 12 + (12 if tm.group(3) == "PM" else 0)) * 60 + int(tm.group(2))
        if (mins - s_min) % 1440 > span_min + 1:
            break
        if tag and tag not in line:
            continue
        lines.append((mins, line))
    lines.reverse()
    state = {s: {c: "wait" for c in clips} for s in specs}
    began, took, cur = {}, {}, None
    for mins, line in lines:
        x = re.search(r"\bcut (\S+\.json) (\S+) try (\d+)", line)
        if x and x.group(1) in state and x.group(2) in state[x.group(1)]:
            cur = (x.group(1), x.group(2))
            began[cur] = mins
            if state[cur[0]][cur[1]] != "done":
                state[cur[0]][cur[1]] = "now"
            continue
        x = re.search(r"\bdone (\S+\.json) (\S+)\s*$", line)
        if x and x.group(1) in state and x.group(2) in state[x.group(1)]:
            key = (x.group(1), x.group(2))
            state[key[0]][key[1]] = "done"
            if key in began:
                took.setdefault(key[0], []).append((mins - began[key]) % 1440)
            if cur == key:
                cur = None
            continue
        x = re.search(r"GAVE UP (\S+\.json) (\S+)", line)
        if x and x.group(1) in state and x.group(2) in state[x.group(1)]:
            state[x.group(1)][x.group(2)] = "bad"
            cur = None
            continue
        x = re.search(r"failed (\S+\.json) (\S+) exit", line)
        if x and x.group(1) in state and x.group(2) in state[x.group(1)] and state[x.group(1)][x.group(2)] != "done":
            state[x.group(1)][x.group(2)] = "now"
    done = sum(v == "done" for s in state.values() for v in s.values())
    total = len(specs) * len(clips)
    tiers = []
    for s in specs:
        t = took.get(s) or []
        tiers.append({"spec": s, "name": TIER_WORDS.get(s, s), "done": sum(v == "done" for v in state[s].values()),
                      "total": len(clips), "clips": [{"t": c, "s": state[s][c]} for c in clips],
                      "minutes": round(sum(t) / len(t)) if t else None})
    out = {"tiers": tiers, "done": done, "total": total, "now": list(cur) if cur else None}
    # the end: only from measured paces; a tier not cut yet has none, then no end is given
    left_min, known = 0.0, True
    for t in tiers:
        rest = sum(c["s"] in ("wait", "now") for c in t["clips"])
        if rest and t["minutes"] is None:
            known = False
        left_min += rest * (t["minutes"] or 0)
    if known and left_min:
        out["finish"] = now + left_min * 60
    return out


def cut_stage(pid, now):
    """Where a cut is right now, from its own report (video_sprite.py writes build/heavy-turn/cut-progress/<pid>.json; the user,
    2026-12-07: "sometimes it feels like its not even moving"): itself, or its Cinematic copy started under it, whichever wrote last.
    -> {"text", "clipIndex", "clips", "frame", "frames"} or None."""
    d = os.path.join(ROOT, "build", "heavy-turn", "cut-progress")
    best = None
    try:
        names = os.listdir(d)
    except OSError:
        return None
    for n in names:
        if not n.endswith(".json"):
            continue
        r = load_json(os.path.join(d, n))
        if not isinstance(r, dict) or pid not in (r.get("pid"), r.get("ppid")):
            continue
        if now - (r.get("at") or 0) > 3600:
            continue
        if best is None or (r.get("at") or 0) > (best.get("at") or 0):
            best = r
    if not best or not best.get("clip"):
        return None
    clips = best.get("clips") or []
    n_all, n = len(clips), best.get("clipIndex") or 0
    words = f"clip {n} of {n_all} ({best['clip']})" if n_all > 1 else f"clip {best['clip']}"
    stage = best.get("stage") or "working"
    if best.get("stageAt"):
        stage += f" for {span(now - best['stageAt'])}"
    if best.get("frames"):
        stage += f", frame {best.get('frame') or 0} of {best['frames']}"
    if best.get("clipAt"):
        words += f", this clip for {span(now - best['clipAt'])}"
    spec = os.path.basename(os.path.dirname(best.get("spec") or "")) + "/" + os.path.basename(best.get("spec") or "") if best.get("spec") else ""
    return {"text": cap(f"{words}: {stage}") + (f" ({spec})" if spec else ""), "clipIndex": n, "clips": n_all, "clipNames": clips,
            "frame": best.get("frame"), "frames": best.get("frames"), "at": best.get("at"),
            "move": best["clip"], "stage": best.get("stage"), "spec": best.get("spec")}


def cut_frames(cs):
    """Frames cut so far of the set a cut works on now: the clips it already passed (their first..last in the spec) + the frame it
    writes in the clip of now. cs = cut_stage(...). -> {"done", "total", "set"} or None."""
    if not cs or not cs.get("spec") or not cs.get("clips"):
        return None
    spec = load_json(os.path.join(ROOT, cs["spec"]))
    if not isinstance(spec, dict):
        return None
    span_of = {c.get("clip"): int(c["last"]) - int(c["first"]) + 1 for c in spec.get("clips", [])
               if isinstance(c, dict) and "first" in c and "last" in c}
    names = cs.get("clipNames") or []
    if not names:
        return None
    n = max(0, (cs.get("clipIndex") or 1) - 1)
    total = sum(span_of.get(c, 0) for c in names)
    done = sum(span_of.get(c, 0) for c in names[:n]) + (cs.get("frame") or 0 if cs.get("frames") else 0)
    if not total:
        return None
    return {"done": min(done, total), "total": total, "set": os.path.basename(os.path.dirname(cs["spec"]))}


def cut_with_copy(p, jobs, now):
    """A cut job's card; a High (Alta) cut whose parts are all done goes on to its Cinematic copy as a job under it (video_sprite.py runs
    quality_copies.py, then itself on cut-cine-media.json): that copy's parts, pace and finish time, not "every part is cut" (the user,
    2026-11-29: "done and stuck", and Vespera's card frozen on it while its copy cut part after part)."""
    card = cut_job(p, now)
    kids = [k for k in jobs if k.get("jobparent") is p]
    if not (kids and card.get("total") and card.get("done") == card.get("total")):
        return card
    mv = version_of(p["job"]["spec"])
    head = f"{mv} version done ({card['total']} parts). "
    subcut = [kd for kd in kids if kd["job"]["kind"] == "cut"]
    if subcut:
        sub = cut_job(subcut[-1], now)
        sv = version_of(subcut[-1]["job"]["spec"])
        card["what"] = f"Cutting the {mv} version, then its {sv} copy"
        card["now"] = head + f"Now the {sv} copy: " + (sub.get("now") or "starting")
        card.update({x: sub[x] for x in ("done", "total", "label", "pct") if x in sub})
        card["facts"] = sub["facts"]
        card["short"] = f"{mv} version done; {sv} copy, " + (sub.get("short") or "writing the results").replace(f"cutting the {sv} version, ", "")
        card.pop("finish", None)
        if sub.get("finish"):
            card["finish"] = sub["finish"]
    else:
        card["now"] = head + "Now " + describe_item(kids[-1]["job"], now_words=True)[1]
        card["short"] = f"{mv} version done; preparing its copies"
    return card


LOG_WORDS = [(r"(?i)esperando:? outro corte", "waiting while another cut runs"), (r"(?i)esperando:? outro recorte", "waiting while another matte runs"),
             (r"(?i)esperando", "waiting"), (r"(?i)^start\b", "started"), (r"(?i)^done\b", "finished")]


def step_log(script, now):
    """The last line of a step's own log (build/video-cut/<name>.log or <name>-log.txt), in plain words where it says a known thing."""
    stem = os.path.splitext(os.path.basename(script))[0]
    # radiant-r-after-matte.py writes radiant-r.log (the app said "its log says nothing", 2026-12-03): the name without -after-matte too
    short = re.sub(r"-after-matte$", "", stem)
    for c in (os.path.join(VC, stem + ".log"), os.path.join(VC, stem + "-log.txt"), os.path.join(VC, short + ".log")):
        text, mt = tail(c, 4096)
        if mt is None:
            continue
        # a log two scripts share (summon-update-pack.log: part 1's lines and "[up/down]" part 2's): only this script's own lines
        # (the user, 2026-12-07: Summon Update Pack's card said "[up/down] waiting for part 1", its other part's words)
        try:
            src = open(os.path.join(VC, stem + ".py"), encoding="utf-8", errors="replace").read()
        except OSError:
            src = None
        line = None
        for ln in reversed([x for x in (text or "").split("\n") if x.strip()]):
            tg = re.match(r"\s*\d{1,2}:\d\d(?::\d\d)?\s*[AP]M\s*\[([^\]]+)\]", ln)
            if src is not None and tg and f"[{tg.group(1)}]" not in src:
                continue
            line = ln.strip()
            break
        if not line:
            return None
        body = re.sub(r"^\d{1,2}:\d\d(:\d\d)?\s*[AP]M\s*", "", line)
        for rx, w in LOG_WORDS:
            if re.search(rx, body):
                body = f"{w} ({body})" if w not in body else body
                break
        return {"at": clock(mt, now), "text": body[:200]}
    return None


def lane_tries(plan, job, now):
    """A lane step tried again after a failure (fila-cortes-mc2.py: up to 5 tries a minute apart, each from the step's start): which try
    this is and when the last one failed, read from the lane's own list and log (Salazar V2, 2026-11-30: its 4 cuts were done at 3:00 PM,
    the next step failed, and the second try cut them all again while the card said only "Cutting the sprites")."""
    if not plan or not plan.get("log") or not plan.get("path"):
        return None
    rows = load_json(os.path.splitext(plan["path"])[0] + ".status.json")
    name = next((r.get("name") for r in rows or [] if isinstance(r, dict) and r.get("script") == job.get("script")
                 and [str(a) for a in r.get("args") or []] == [str(a) for a in job.get("args") or []]), None)
    if not name:
        return None
    text, _ = tail(plan["log"], 200000)
    lines = (text or "").split("\n")
    starts = [i for i, l in enumerate(lines) if f" start {name}: " in l]
    if not starts:
        return None
    fails = [l for l in lines[starts[-1]:] if f" failed {name} (" in l]
    if not fails:
        return None
    m = re.match(r"\s*0?(\d{1,2}:\d\d)(?::\d\d)?\s*([AP]M)", fails[-1])
    code = re.search(r"\(exit (-?\d+)\)", fails[-1])
    return ["Try", f"{len(fails) + 1} of 5",
            f"the last try failed at {m.group(1) + ' ' + m.group(2) if m else '?'}" + (f" (exit {code.group(1)})" if code else "")
            + "; the lane started the step again from its beginning"]


def step_cuts_words(kid_specs, start, now):
    """The versions a step already cut while it runs: each spec of the set whose result file was written after the step started (each
    cut writes its result when it ends). A one-part cut shows "0 of 1" until it ends, so these are what visibly moves (the user,
    2026-11-29: "that fucking horse is still on zero since forever")."""
    if not kid_specs or not start:
        return None
    d = os.path.dirname(kid_specs[0])
    rows = []
    for f in VERSIONS:                  # the set's own versions: cut.json, cut-64-media.json, cut-36-media.json, cut-cine-media.json
        sp = norm(os.path.join(d, f))
        spec = load_json(sp)
        if sp in kid_specs or not isinstance(spec, dict):
            continue
        try:
            mt = os.path.getmtime(os.path.join(d, spec.get("result", "cut-result.json")))
        except OSError:
            continue
        if mt >= start:
            rows.append((mt, sp))
    if not rows:
        return None
    rows.sort()
    return "Done so far: " + ", ".join(f"{version_of(sp)} at {clock(mt, now)}" for mt, sp in rows)


def simple_job(p, now):
    unit, what = describe_item(p["job"], now_words=True)
    # a CPU matte job named after what it does, not whose it is ("Refazer", "Cpu Receita"; the user, 12-14: "QUAIS UNIDADES ?????"):
    # the unit comes from its folder (vossex-engine2 -> Voss EX) or from the video it mattes (Characters\Kael\V4\KaelIdle.mp4)
    stem = script_stem(p["job"].get("path") or p["job"].get("script") or "")
    unit = job_unit(p["job"], stem) or unit
    is_cook = p["job"]["kind"] == "cook" or script_actions(p["job"].get("path") or p["job"].get("script") or "") == "cook"
    card = {"kind": p["job"]["kind"], "unit": unit or ("Cook" if is_cook else "Sprites"), "what": cap(what),
            "action": "Cook: packing the game" if p["job"]["kind"] == "cook" else
                      cap(script_actions(p["job"].get("path") or p["job"].get("script") or "") or "its own script"), "facts": [],
            "started": clock(p["start"], now), "warn": None}
    if p["job"]["kind"] == "step":
        card["log"] = step_log(p["job"]["script"], now)
        card["about"] = script_about(p["job"].get("path"))
        if p["job"].get("outside"):
            path = p["job"].get("path") or ""
            conv = re.search(r"[\\/]claude[\\/][^\\/]+[\\/]([0-9a-f]{8})", path)
            card["action"] = "Another conversation's script" + (f" ({conv.group(1)})" if conv else "")
            if not card["about"]:
                card["about"] = ("Its script was not found on disk, so it can't say what it does: " + (path or p["job"]["script"])
                                 + "; it is shown so nothing running is hidden.")
            elif path:
                card["about"] += f" File: {path}"
    return card


# ------------------------------------------------------------------------------------------------------------------- plans, live
_steps = {}


def steps_log(path):
    """run_all.ps1's log, read incrementally: {'done': {step numbers}, 'failed': n, 'current': n, 'all': bool, 'from': n}."""
    if not path:
        return None
    try:
        st = os.stat(path)
    except OSError:
        return None
    s = _steps.get(path)
    if not s or st.st_size < s["offset"]:
        s = {"offset": 0, "rest": "", "done": set(), "failed": None, "current": None, "all": False, "from": None, "seen": False}
        _steps[path] = s
    if st.st_size > s["offset"]:
        try:
            with open(path, "rb") as f:
                f.seek(s["offset"])
                b = f.read(st.st_size - s["offset"])
        except OSError:
            return s if s["seen"] else None
        s["offset"] += len(b)
        text = s["rest"] + b.replace(b"\x00", b"").decode("utf-8", "replace").replace("\r", "")
        lines = text.split("\n")
        s["rest"] = lines.pop()
        for line in lines:
            m = re.match(r"\s*PASSO (\d+) de \d+(.*)$", line)
            if m:
                s["seen"] = True
                s["current"] = int(m.group(1))
                if "PRONTO" in m.group(2):
                    s["done"].add(int(m.group(1)))
                elif int(m.group(1)) == 1:                         # a new run from the start: an old run's error is over
                    s.update(failed=None, all=False, done=set(), **{"from": None})
                continue
            m = re.match(r"\s*FALHOU: passo (\d+)\.", line)
            if m:
                s["failed"] = int(m.group(1))
                continue
            m = re.match(r"\s*Recome\S* no passo (\d+)", line)
            if m:                                                 # a new run from step N: an old run's error is over
                s.update(failed=None, all=False, done=set(), current=None)
                s["from"] = int(m.group(1))
            if re.match(r"\s*TUDO PRONTO", line):
                s["all"] = True
    return s if s["seen"] else None


def apply_steps(items, sts, sl, running):
    """Statuses from run_all.ps1's log: its finished steps are done, the failed one failed, the ones after it never ran."""
    upto = sl["failed"] or sl["current"] or 0
    for i, it in enumerate(items):
        g = it.get("group", -1) + 1
        if g <= 0 or sts[i] == "done":
            continue
        if sl["all"] or g in sl["done"]:
            sts[i] = "done"
        elif sl["from"] and g < sl["from"]:
            sts[i] = "done"
        elif g == sl["failed"]:
            sts[i] = "failed"
        elif g == upto and not running:
            sts[i] = "stopped"
        elif g > upto:
            sts[i] = "waiting"
    return sts


def lane_states(items, sts):
    """A lane that writes its own states (fila-cortes-mc2.py's status.json): those, not the order guessed from the list."""
    m = {"running": "now", "done": "done", "failed": "failed", "waiting": "waiting"}
    return [m.get(it["lane_state"], "waiting") if "lane_state" in it else st for it, st in zip(items, sts)]


def exit_names(text):
    """The steps a queue log says ended well: "exit spec 0", "exit neera prep 0"."""
    return {m.group(1).strip().lower() for m in re.finditer(r"(?im)^exit\s+(.+?)\s+0(?:\s|$)", text)}


def exited(it, names):
    a = "cook" if it["kind"] == "cook" else (it["args"][0].lower() if it.get("args") else "")
    return bool(a) and any(n == a or n.endswith(" " + a) or n.endswith("\\" + a) for n in names)


def row_status(items, mode, mine=(), start_at=0, exits=()):
    """Each plan item: done / now / waiting / stopped / unknown, from the frames on disk, the jobs this queue runs now and its log.
    mode: running (one of its jobs runs, or it waits its turn), idle (its window is open but its script ended), stopped, finished.
    A queue runs its list in order and ends at the first failure, so in an idle queue the steps after the first unfinished matte did
    not run, and the ones before it may or may not have (its window says): unknown."""
    n = len(items)
    if mode == "finished":
        return ["done"] * n, None
    cur = next((i for i, it in enumerate(items) if any(same(it, j["job"]) for j in mine)), None) if mine else None
    first_open = next((i for i, it in enumerate(items) if i >= start_at and it["kind"] == "matte" and it["count"] < it["total"]), None)
    sts = []
    for i, it in enumerate(items):
        complete = it["kind"] == "matte" and it["count"] >= it["total"]
        partial = it["kind"] == "matte" and 0 < it["count"] < it["total"]
        if i < start_at or complete:
            st = "done"
        elif cur is not None:
            st = "now" if i == cur else ("done" if i < cur and it["kind"] != "matte" else "waiting")
        elif mode == "idle":
            if first_open is None or i < first_open:
                st = "unknown"
            elif i == first_open:
                st = "stopped" if partial else "waiting"
            else:
                st = "waiting"
        else:
            if it["kind"] != "matte" and exits and exited(it, exits):
                st = "done"
            elif first_open is not None and i < first_open:
                st = "done"
            else:
                st = "stopped" if (partial and mode == "stopped") else "waiting"
        sts.append(st)
    return sts, cur


def item_view(it, st):
    unit, what = describe_item(it)
    v = {"unit": unit, "what": cap(what), "status": st}
    if it["kind"] == "matte":
        v["done"], v["total"] = it["count"], it["total"]
    return v


def unit_list(items):
    units = []
    for it in items:
        u = describe_item(it)[0]
        if u and u not in units:
            units.append(u)
    # "Carnivorous Plant and Sapling" (the finishing script) beside "Carnivorous Plant" and "Sapling" (their mattes): said once
    return [u for u in units if not (" and " in u and all(x in units for x in u.split(" and ")))]


def group_title(items):
    units = unit_list(items)
    mattes = [matte_names(it["out"])[1] for it in items if it["kind"] == "matte"]
    steps = []
    for it in items:
        if it["kind"] == "step":
            name = it["script"].lower()[:-3]
            if name in SPECIAL_SCRIPTS:
                steps.append(SPECIAL_SCRIPTS[name][1])
            elif it["script"].lower() in TOOLS:
                steps.append(TOOLS[it["script"].lower()])
            else:
                steps += [STEP_SHORT.get(a.lower(), a) for a in it["args"] if a.lower() != "both"] or ["finish everything"]
        elif it["kind"] == "cut":
            steps.append("cut " + version_of(it["spec"]))
        elif it["kind"] == "cook":
            steps.append("cook")
    bits = []
    if mattes:
        bits.append(("mattes: " if len(mattes) > 1 else "matte: ") + ", ".join(m or "?" for m in mattes))
    if steps:
        seen = []
        for s in steps:
            if s not in seen:
                seen.append(s)
        bits.append(("then " if mattes else "") + ", ".join(seen))
    title = " and ".join(units[:2]) + (" and more" if len(units) > 2 else "") if units else "Sprites"
    return title, cap("; ".join(bits))


def build_rows(plan, sts):
    items = plan["items"]
    groups = plan["groups"]
    if not groups:
        rows = []
        for it, st in zip(items, sts):
            v = item_view(it, st)
            rows.append({"title": v["unit"] or "Sprites", "sub": v["what"], "status": st, "done": v.get("done"), "total": v.get("total")})
        return rows
    rows = []
    for gi, (gpos, gname) in enumerate(groups):
        nxt = groups[gi + 1][0] if gi + 1 < len(groups) else 1 << 60
        idx = [i for i, it in enumerate(items) if gpos <= it["pos"] < nxt]
        if not idx:
            continue
        gitems = [items[i] for i in idx]
        gst = [sts[i] for i in idx]
        st = "now" if "now" in gst else "failed" if "failed" in gst else "done" if all(s == "done" for s in gst) \
            else "stopped" if "stopped" in gst else "unknown" if "unknown" in gst else "waiting"
        title, sub = group_title(gitems)
        fr = [items[i] for i in idx if items[i]["kind"] == "matte"]
        rows.append({"title": title, "sub": sub, "status": st, "original": flat(gname), "doneCount": gst.count("done"),
                     "count": len(gst), "items": [item_view(items[i], sts[i]) for i in idx],
                     "done": sum(x["count"] for x in fr) if fr else None, "total": sum(x["total"] for x in fr) if fr else None})
    return rows


_qname = {}


def queue_name(plan):
    """A queue's name, kept a minute per script (the page took 33 s a refresh with 59 remakes in line, 1,300 calls each reading every
    item; the user, 12-11 2:05 AM: "eu vou lotar de monstro, mais de 400 unidades")."""
    key = (plan.get("path"), len(plan.get("items") or []))
    hit = _qname.get(key)
    if hit and time.time() - hit[0] < 60:
        return hit[1]
    out = _queue_name(plan)
    _qname[key] = (time.time(), out)
    return out


def _queue_name(plan):
    if os.path.basename(plan["path"]).lower() == "run_all.ps1":
        return "Main sprite queue"
    units = unit_list(plan["items"])
    if not units:
        units = [unit_of_script(plan["path"])]
    names = " and ".join(units[:2]) + (" and more" if len(units) > 2 else "")
    if plan["path"].lower().endswith(".py"):
        return names        # the unit itself: "Matte lane (Three Headed Goose)" said nothing (the user, 2026-12-10 noon)
    return names + " queue"


def line_time(line):
    t = re.search(r"(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)", line or "")
    if not t:
        return None
    try:
        return datetime.strptime(t.group(1), "%Y-%m-%dT%H:%M:%S").timestamp()
    except ValueError:
        return None


def log_event(s, now):
    """One log line in plain words, or None when it says nothing a person needs (a tool's own output)."""
    s = s.strip()
    tt = line_time(s)
    when = clock(tt, now) if tt else ""
    at = f" at {when}" if when else ""
    low = s.lower()
    m = re.match(r"(?i)^(.*?): frame (\d+) \((\d+) done", s)
    if m:
        unit, anim = matte_names(norm(m.group(1)))
        return f"matting {unit}'s {anim or 'video'}, frame {m.group(2)}"
    m = re.match(r"^\[([^\]]+)\] passo (\d+)\.(\d+) de (\d+):\s*(.*)$", s)
    if m:
        cmd = m.group(5)
        job = None
        mm = RX_P_MATTE.search(cmd)
        if mm:
            unit, anim = matte_names(norm(mm.group(2)))
            job = f"{unit}'s {anim} matte"
        else:
            mp = RX_P_PY.search(cmd)
            if mp:
                args = [x for x in mp.group(2).split() if re.fullmatch(r"[\w][\w\-]*", x)]
                u, w = step_words(os.path.basename(mp.group(1)), args, STEP_TODO)
                job = f"{u}: {w}" if u else w
        hm = re.sub(r"(\d+:\d\d):\d\d", r"\1", m.group(1))
        return f"step {m.group(2)}, part {m.group(3)} of {m.group(4)} started at {hm}" + (f" ({job})" if job else "")
    m = re.match(r"\s*PASSO (\d+) de (\d+) PRONTO", s)
    if m:
        return f"finished step {m.group(1)} of {m.group(2)}"
    m = re.match(r"\s*PASSO (\d+) de (\d+)\s+(\S+ \S+)", s)
    if m:
        return f"started step {m.group(1)} of {m.group(2)} at {re.sub(r'(\d+:\d\d):\d\d', r'\1', m.group(3))}"
    m = re.match(r"\s*FALHOU: passo (\d+)\.(\d+)", s)
    if m:
        return f"an error stopped it in step {m.group(1)}"
    if low.startswith("tudo pronto") or "all done" in low:
        return "finished everything" + at
    if low.startswith("stopped") or "falhou" in low:
        return "stopped after a step failed" + (f" ({when})" if when else "")
    if "mattes done" in low:
        return "all its mattes were done" + at
    if low.startswith(("waiting", "queued")) or re.match(r"^\d\d:\d\d:\d\d waiting", low) or ("waiting" in low and tt and len(s) < 160):
        return "waiting for its turn" + (f" (since {when})" if when else "")
    m = re.match(r"(?i)^(start|exit)\s+(.+?)(?:\s+(-?\d+))?\s+\d{4}-", s)
    if m:
        what = m.group(2)
        if "\\" in what or "/" in what:
            u, a2 = matte_names(norm(os.path.join(VC, what.split()[0])))
            word = f"{u}'s {a2} matte"
        else:
            word = STEP_TODO.get(what.lower(), what)
        if m.group(1).lower() == "start":
            return f"started: {word}" + at
        return (f"finished: {word}" if m.group(3) in (None, "0") else f"failed: {word}") + at
    return None


def log_words(line, now, text=""):
    """What a queue log says last, in plain words: the newest line that means something."""
    lines = [x for x in (text or line).split("\n") if x.strip()][-400:]
    steps = [x for x in lines if re.match(r"^\s*(\[[^\]]+\] passo \d+\.\d+ de|PASSO \d+ de|FALHOU:|TUDO PRONTO)", x)]
    if steps:   # run_all.ps1: its own step lines speak; the tools' output between them does not
        lines = steps
    for s in reversed(lines[-60:]):
        w = log_event(s, now)
        if w:
            return w
    s = (line or "").strip()
    return (s[:120] + "…") if len(s) > 120 else s


# ------------------------------------------------------------------------------------------------------------------- the saved list
# The user, 2026-11-29: "eu criei esse app de lista para SALVAR tudo"; "cada dia perde tudo e fica só o que estiver no cache atual do
# chat"; "é para salvar tudo sempre nunca perder o tracking de nenhum trabalho programado essa lista so vai aumentar mais e mais"; and on
# the "stopped, work left" tile: "this should never be a thing nothing gets stoped at all".
# Every piece of work any queue script puts in line (any age, running or not) and every job seen running is kept in
# build/status-app/saved-list.json for good: an entry is never removed, it only moves between running, in line, still to do and done.
# The reader records every 30 s while it runs, page open or not. It writes only that file and its backup; it never starts, stops or
# changes a job.
SAVED_DIR = os.path.join(ROOT, "build", "status-app")
SAVED = os.path.join(SAVED_DIR, "saved-list.json")
RECORD_EVERY = 30.0
PAK = os.path.join(ROOT, "build", "sprites", "battle.pak")
_book = {"items": None, "dirty": False, "backup": 0.0, "path": SAVED}


def rel(p):
    try:
        return os.path.relpath(p, NC(ROOT))
    except ValueError:
        return p


def word_args(args):
    out = []
    for a in args or []:
        if a.startswith("-") or not re.fullmatch(r"[\w][\w\-]*", a):
            break
        out.append(a.lower())
    return out


def work_key(it, qfile=None, n=0, start=None):
    """One piece of work, the same whichever queue lists it: a matte by its folder and frames, a cut by its spec, a step by its script
    and words, a cook by its queue and place in it (or by when it ran, when no queue ran it)."""
    k = it["kind"]
    if k == "matte":
        return f"matte|{rel(it['out'])}|{it['first']}-{it['last']}"
    if k == "cut":
        return f"cut|{rel(it['spec'])}|{(it.get('only') or '').lower()}"
    if k == "step":
        return f"step|{it['script'].lower()}|{' '.join(word_args(it.get('args')))}"
    return f"cook|{rel(qfile)}|{n}" if qfile else f"cook|own|{int(start or 0)}"


def work_fields(it):
    """What an entry keeps of its work, to look for its traces on disk later."""
    k = it["kind"]
    if k == "matte":
        return {"kind": k, "out": it["out"], "first": it["first"], "last": it["last"]}
    if k == "cut":
        return {"kind": k, "spec": it["spec"], "only": it.get("only") or ""}
    if k == "step":
        return {"kind": k, "script": it["script"], "args": list(it.get("args") or [])}
    return {"kind": k}


def traces(w, after):
    """(done, when, frames done, frames in all) from what the work leaves on disk: every frame of a matte in its folder; a cut's result
    file written after `after`; the game's sprite pack written after `after` (a cook). A step leaves nothing this page can read."""
    k = w.get("kind")
    if k == "matte":
        total = w["last"] - w["first"] + 1
        c, times = frames_in(w["out"], w["first"], w["last"])
        return (total > 0 and c >= total), (times[-1] if times else None), c, total
    if k in ("cut", "cook"):
        if k == "cut":
            spec = load_json(w["spec"])
            name = spec.get("result", "cut-result.json") if isinstance(spec, dict) else "cut-result.json"
            res = os.path.join(os.path.dirname(w["spec"]), name)
        else:
            res = PAK
        try:
            mt = os.path.getmtime(res)
        except OSError:
            return False, None, None, None
        return (after is not None and mt > after), mt, None, None
    return False, None, None, None


def observe(obs, it, state, plan=None, n=0, why=None, added=None, start=None, t=None):
    """One sighting of a piece of work in this round: running, inline, done or todo."""
    key = work_key(it, plan["path"] if (plan and it["kind"] == "cook") else None, n, start)
    unit, what = describe_item(it)
    g = it.get("group", -1)
    label = flat(plan["groups"][g][1]) if plan and plan.get("groups") and 0 <= g < len(plan["groups"]) else None
    o = {"state": state, "t": t, "why": why, "queue": queue_name(plan) if plan else None, "file": rel(plan["path"]) if plan else None,
         "unit": unit, "what": cap(what), "w": work_fields(it), "start": start, "added": added,
         "label": label if isinstance(label, str) and label.strip() else None}    # the queue's own name for the step (run_all.ps1)
    if it["kind"] == "matte" and it.get("total"):
        o["count"], o["total"] = it.get("count"), it["total"]
    obs.setdefault(key, []).append(o)


def book_load():
    if _book["items"] is not None:
        return
    items = {}
    for p in (_book["path"], _book["path"][:-5] + "-backup.json"):
        try:
            with open(p, encoding="utf-8") as f:
                d = json.load(f)
            items = {e["key"]: e for e in d.get("items", []) if isinstance(e, dict) and e.get("key")}
            break
        except (OSError, ValueError, AttributeError):
            continue
    _book["items"] = items


def book_save(now):
    """Write the list when it changed: merged with the file first (an entry another copy of the reader saved is kept, never dropped),
    then a new file put in place in one move, so a crash never leaves half a list. A copy of the last list is kept as the backup, hourly."""
    if not _book["dirty"]:
        return
    path = _book["path"]
    items = _book["items"]
    try:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path) and os.path.getsize(path) > 0:
            try:
                with open(path, encoding="utf-8") as f:
                    disk = json.load(f)
            except (OSError, ValueError):
                return                                       # the file can't be read right now: write nothing, try again next round
            for e in disk.get("items", []) if isinstance(disk, dict) else []:
                if isinstance(e, dict) and e.get("key") and e["key"] not in items:
                    items[e["key"]] = e
            if now - _book["backup"] >= 3600:
                shutil.copyfile(path, path[:-5] + "-backup.json")
                _book["backup"] = now
        rows = sorted(items.values(), key=lambda e: (e.get("added") or 0, e["key"]))
        head = {"about": "EmberEngineB background work: every job ever put in line or seen running, kept for good (tools/status-app).",
                "saved": datetime.fromtimestamp(now).strftime("%Y-%m-%d %I:%M:%S %p"), "count": len(rows)}
        body = json.dumps(head, ensure_ascii=False)[:-1] + ', "items": [\n' + \
            ",\n".join(json.dumps(e, ensure_ascii=False, sort_keys=True) for e in rows) + "\n]}\n"
        tmp = path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            f.write(body)
        os.replace(tmp, path)
        _book["dirty"] = False
    except OSError:
        traceback.print_exc()                                # kept as changed: written on the next round


def book_update(obs, now, boot):
    """Fold this round's sightings into the saved list. Running or in line anywhere wins; then done, when something shows it was done
    after it was last put in line (a queue that got past it, every matte frame on disk, a newer cut result or sprite pack); else it is
    still to do. Nothing ever leaves the list."""
    book_load()
    items = _book["items"]
    for key in set(obs) | set(items):
        o = obs.get(key, [])
        e = items.get(key)
        before = json.dumps(e, sort_keys=True) if e else None
        if e is None:
            e = {"key": key, "kind": o[0]["w"]["kind"], "w": o[0]["w"], "added": min((x["added"] or now) for x in o),
                 "state": None, "history": []}
            items[key] = e
        prev = e.get("state")
        if o:
            e["unit"] = next((x["unit"] for x in o if x["unit"]), e.get("unit"))
            e["what"] = o[0]["what"]
            e["w"] = o[0]["w"]
            e["added"] = min([e.get("added") or now] + [x["added"] for x in o if x["added"]])
            for field, name in (("queues", "queue"), ("files", "file"), ("labels", "label")):
                have = e.setdefault(field, [])
                for x in o:
                    if x[name] and x[name] not in have:
                        have.append(x[name])
            cnt = next((x for x in o if x.get("total")), None)
            if cnt:
                e["count"], e["total"] = cnt["count"], cnt["total"]
        states = {x["state"] for x in o}
        new, why, where = prev, e.get("why"), None
        if "running" in states:
            x = next(x for x in o if x["state"] == "running")
            new, why, where = "running", None, x["queue"]
            if prev != "running":
                e["runStart"] = x["start"] or now
            e["lastRun"] = now
            e["own"] = not any(y["queue"] for y in o if y["state"] == "running")
        elif "inline" in states:
            new, why, where = "inline", None, next(x["queue"] for x in o if x["state"] == "inline")
        elif e.get("kind") == "step" and os.path.basename(str((e.get("w") or {}).get("script") or "")).lower() in _lane_scripts_now:
            # a step that is now read as a queue (novos-34-fila.py, 2026-12-02: its mattes listed one by one) still runs: never "ended"
            new, why, where = "running", None, "its own queue (its mattes are listed one by one)"
            e["lastRun"] = now
        else:
            todo = [x for x in o if x["state"] == "todo"]
            done = [x for x in o if x["state"] == "done"]
            after = max((x["added"] for x in todo if x["added"]), default=None)
            since = after if after is not None else (e.get("runStart") if prev == "running" else e.get("added"))
            ok, when, c, tot = traces(e.get("w") or {}, since)
            if c is not None:
                e["count"], e["total"] = c, tot
            cands = [x["t"] for x in done if x["t"]]       # a finished queue's last word: done by then
            if prev == "done" and e.get("doneAt"):
                cands.append(e["doneAt"])
            if ok and when:
                cands.append(when)
            live_done = False
            if not cands and any(x["t"] is None for x in done):   # done in a queue open now, with no time on disk
                if prev in ("running", "inline"):
                    cands.append(now)                        # seen finishing now
                else:
                    live_done = True                         # already done when first seen: when is not known
            best = max(cands) if cands else None
            if ok and when and e["kind"] == "matte":         # every frame is there: done when the last one was written, and a queue
                best, after = when, None                     # written later skips it
            unknown_time = prev == "done" and not e.get("doneAt") and e.get("doneSeen") and not (ok and e["kind"] == "matte")
            if unknown_time and (after is None or e["doneSeen"] >= after):
                new, why = "done", None                      # done, when not known: a later log time is not its time
            elif best and (after is None or best >= after):
                new, why = "done", None
                e["doneAt"] = best
            elif live_done:
                new, why = "done", None
                e["doneAt"] = None
                e["doneSeen"] = e.get("doneSeen") or now
            # not running, not in line in any open queue, nothing shows it done: its queue ended (the user, 2026-11-29: "atualiza essa
            # merda" on the stale "Still to do" lines): kept in the list as ended, with why, never as work still waiting
            elif todo:
                new, why = "ended", max(todo, key=lambda x: x["added"] or 0)["why"]
            elif prev == "running":                          # seen running, gone now, and no queue tells how it ended
                ran = {"from": e.get("runStart"), "to": e.get("lastRun")}
                new, why = "ended", dict(ran, code="ranUnfinished" if e["kind"] in ("matte", "cut") else "ended", own=e.get("own", False))
            elif prev == "inline":
                new, why = "ended", {"code": "queueGone"}
            elif prev in (None, "todo"):
                new, why = "ended", why if prev == "todo" and why else {"code": "noWord"}
        e["state"], e["why"], e["where"] = new, why, where
        if new != prev:
            e.setdefault("history", []).append([round(now), new])
            del e["history"][:-40]
            e["since"] = now
        if before != json.dumps(e, sort_keys=True):
            _book["dirty"] = True


def why_words(e, now, boot):
    w = e.get("why") or {}
    code = w.get("code")
    if code == "queueEnded":
        s = f"its queue ended before this, {clock(w.get('at'), now)}" if w.get("at") else "its queue ended before this"
        if boot and w.get("at") and boot - 12 * 3600 < w["at"] < boot:
            s += f" (the PC restarted after that, at {clock(boot, now)})"
        return s
    if code == "listEnded":
        return f"the {w.get('queue') or 'queue'}'s list ended before this; its own window says why"
    if code == "error":
        return f"its step hit an error in the {w.get('queue') or 'queue'}"
    if code == "unfinished":
        return "it didn't finish, and nothing is running it"
    if code == "noLog":
        return "its queue's log isn't there, so nothing shows it ran"
    if code == "ranUnfinished":
        return f"it ran {clock(w.get('from'), now)} to {clock(w.get('to'), now)} and didn't finish"
    if code == "ended":
        return f"ran {clock(w.get('from'), now)} to {clock(w.get('to'), now)}" + (", started on its own (not from a queue)" if w.get("own") else "")
    if code == "queueGone":
        return "its queue's file is gone, and nothing shows it was done"
    return "nothing shows it was done"


def saved_view(now, boot):
    out, counts = [], {"running": 0, "inline": 0, "done": 0}
    for e in (_book["items"] or {}).values():
        st = e.get("state") or "ended"
        st = "ended" if st == "todo" else st
        group = "done" if st in ("done", "ended") else st if st in counts else "done"
        counts[group] += 1
        if st == "running":
            side, ts = "Running now" + (f" in the {e['where']}" if e.get("where") else ""), e.get("runStart") or e.get("added")
        elif st == "inline":
            side, ts = f"In line in the {e['where']}" if e.get("where") else "In line", e.get("added")
        elif st == "done":
            side, ts = f"Done {clock(e.get('doneAt'), now)}" if e.get("doneAt") else "Done", \
                e.get("doneAt") or e.get("added")             # done at a time not known: sorted by when it was put in line
        elif st == "ended":
            side, ts = cap(why_words(e, now, boot)), (e.get("why") or {}).get("to") or e.get("added")
        else:
            side, ts = "Ended", e.get("added")
        out.append({"key": e["key"], "unit": e.get("unit") or "Sprites", "what": e.get("what") or "", "state": st, "group": group,
                    "side": side, "why": None,
                    "added": clock(e.get("added"), now), "queues": (e.get("queues") or [])[-3:], "labels": (e.get("labels") or [])[-2:],
                    "done": e.get("count"), "total": e.get("total"), "ts": ts or 0})
    out.sort(key=lambda v: -v["ts"])
    return {"counts": counts, "total": len(out), "items": out}


# ------------------------------------------------------------------------------------------------------------------- the snapshot
def page_version():
    """When index.html last changed: an open page that sees a new one reloads itself, so nobody looks at an old page."""
    try:
        return os.stat(os.path.join(HERE, "index.html")).st_mtime_ns
    except OSError:
        return None


_frame_sources = {}


def frame_readings(sources):
    """Read only the active workers' progress, never rescan the queue on a frame tick."""
    readings = {}
    for parent, workers in sources.items():
        for pid, job, start, unit in workers:
            try:
                if job["kind"] == "cut":
                    s = cut_stage(pid, time.time())
                    if not s or s["at"] < start - 1:
                        continue
                    who = unit_of_spec(os.path.join(ROOT, s.get("spec") or job["spec"])) or unit
                    move, stage = s["move"], "Cut · " + (s["stage"] or "processing")
                    done, total = s["frame"], s["frames"]
                else:
                    out, first, last = job["out"], job["first"], job["last"]
                    who, move = real_names(out, *matte_names(out))
                    stage, done, total = gpu_phase(out, first, last) or (
                        "Matte · alpha", frames_in(out, first, last, fresh=True)[0], last-first+1)
                readings.setdefault(parent, []).append(dict(unit=who or unit, move=move or os.path.basename(job.get("out", "")),
                                                            stage=stage, done=done, total=total))
            except (OSError, ValueError, TypeError, KeyError, AttributeError):
                continue
    return readings


def snapshot():
    global _frame_sources
    frame_sources = {}
    now = time.time()
    try:
        procs = list_processes()
        source = "direct"
    except Exception:
        procs = list_processes_ps()
        source = "cim"
    by = {p["pid"]: p for p in procs}
    for p in procs:
        classify(p)

    def parent(p):
        q = by.get(p["ppid"])
        if not q or q is p:
            return None
        if p["start"] and q["start"] and q["start"] > p["start"] + 1:
            return None                                       # a newer process that reused the parent's id
        return q

    def ancestors(p):
        seen, q = set(), parent(p)
        while q and q["pid"] not in seen and len(seen) < 25:
            seen.add(q["pid"])
            yield q
            q = parent(q)

    jobs = [p for p in procs if p.get("job")]
    qprocs = [p for p in procs if p.get("queue")]
    for j in jobs:
        anc = list(ancestors(j))
        j["jobparent"] = next((a for a in anc if a.get("job")), None)
        j["queueproc"] = next((a for a in anc if a.get("queue")), None)
        j["redirect"] = next((a["redirect"] for a in anc if a.get("redirect")), None)
    # busy or only waiting its turn: the processor a job and the jobs under it used since the last reading
    act = busy_now(procs, now)
    for j in jobs:
        j["busy"] = act.get(j["pid"])
    # every process under a job counts for it, a job or not (the user, 12-11 6:00 AM: "essa merda fica pausando sozinha": Garam's remake
    # mattes in a grandchild, the venv's python under video_matte under the script; only job processes counted, so the card said
    # "Waiting" while its frames went 2642 -> 2725 in 30 s, and he pressed play on a job that was working)
    for p in procs:
        b = act.get(p["pid"])
        if b is None or p.get("job"):
            continue
        for a in ancestors(p):
            if a.get("job"):
                a["treebusy"] = (a.get("treebusy") or 0.0) + b
    for j in jobs:
        for a in ancestors(j):
            if a.get("job") and j["busy"] is not None:
                a["treebusy"] = (a.get("treebusy") or 0.0) + j["busy"]
    # graphics-card memory of a job and every process under it (a venv python runs the script in a child process)
    vr = vram_now()
    for p in procs:
        b = vr.get(p["pid"])
        if b:
            for a in [p] + list(ancestors(p)):
                if a.get("job"):
                    a["treevram"] = (a.get("treevram") or 0.0) + b
    for j in jobs:
        # not measured yet (the first read after the reader starts) = not working: never "Working" on a guess (the user, 12:58 PM:
        # "do nada ativou tudo")
        j["idle"] = j["busy"] is None or j["busy"] + (j.get("treebusy") or 0.0) < 0.01
        # a job that opened a process under it in the last 20 s (its next clip starting, not measured yet) is working (the user, 12-11
        # 6:00 AM: "essa merda fica pausando sozinha": Garam's card blinked to "Waiting" between clips); never by graphics-card memory
        # (a frozen run keeps its memory: the wolves, frozen since 3:40 AM, showed as running)
        if j["idle"] and any(p.get("start") and now - p["start"] < 20 and any(a is j for a in ancestors(p)) for p in procs):
            j["idle"] = False
    mattes = [j for j in jobs if j["job"]["kind"] == "matte"]
    unreadable =[p for p in procs if p.get("unreadable") and p["name"].lower() in ("python.exe", "cooker.exe")]

    # the queues running now, and their plans
    plans = {}
    for q in qprocs:
        if q["queue"] not in plans:
            plans[q["queue"]] = parse_queue(q["queue"])

    def counted(plan):
        for it in plan["items"]:
            if it["kind"] == "matte":
                it["total"] = it["last"] - it["first"] + 1
                it["count"] = frames_in(it["out"], it["first"], it["last"])[0]
        return plan

    # job cards: one per top job (a job with no job above it); a job below (the cut a finishing step runs) is its "now"
    cards, speed_now = [], None
    tops = [j for j in jobs if not j["jobparent"]]
    def expand(k, n=0):
        """a step that runs a step (the cut lane's corte-unidade.py -> salazar-v2-after-matte.py cut -> video_sprite.py): the cut or matte
        under it, not "Cutting the sprites" (the user, 2026-11-30 4:15 PM: "its doesnt tell me anything of whats going on in that cut")"""
        sub = [x for x in jobs if x["jobparent"] is k]
        if k["job"]["kind"] == "step" and sub and n < 4:
            return [d for x in sub for d in expand(x, n + 1)]
        return [k]

    for j in sorted(tops, key=lambda x: x["start"] or 0):
        kids = [d for k in jobs if k["jobparent"] is j for d in expand(k)]
        logs = [j.get("redirect")]
        qp = j["queueproc"]
        if qp and plans.get(qp["queue"]):
            ql = plans[qp["queue"]]["log"]
            logs.append(ql)
            if ql and os.path.isdir(os.path.dirname(ql)):
                logs += [os.path.join(os.path.dirname(ql), f) for f in os.listdir(os.path.dirname(ql))
                         if f.lower().endswith(".log") and now - os.path.getmtime(os.path.join(os.path.dirname(ql), f)) < 900][:12]
        k = j["job"]["kind"]
        if k == "matte":
            card = matte_job(j, mattes, logs, now)
            if card.get("speed") and card.get("state") != "waiting" and speed_now is None:
                speed_now = card["speed"]
        elif k == "cut":
            card = cut_with_copy(j, jobs, now)
        else:
            card = simple_job(j, now)
            if k == "cook":                   # a Cooker started on its own (cook-once.py): its bar and part too
                cook_card(card, j["start"] or now, now)
            if k == "step" and not j["job"].get("outside"):
                card["action"] = cap(script_actions(j["job"].get("path") or j["job"]["script"]) or "its own script")
                # the action running this second, when a matte or cut runs under it
                live = [kd["job"]["kind"] if kd["job"]["kind"] in ("matte", "cut") else
                        script_actions(kd["job"].get("script") or "") for kd in kids]
                live = [a for a in live if a]
                if live:
                    card["action"] = cap(live[0]) + " now"
                kid_specs = [kd["job"]["spec"] for kd in kids if kd["job"]["kind"] == "cut"]
                so_far = step_cuts_words(kid_specs, j["start"], now)
                # the unit's own set too, named by the step's word (corte-unidade.py garam-werewolf -> content/sprites/garam-werewolf),
                # when the cut running now is another set's (the werewolf's build ends cutting Garam's human "transform" clip: the card
                # showed those times as the werewolf's; the user, 2026-12-02: "seriously this one is busted")
                own = []
                for a in j["job"].get("args") or []:
                    d = os.path.join(ROOT, "content", "sprites", a)
                    if os.path.isdir(d) and not any(NC(os.path.dirname(s)) == NC(d) for s in kid_specs):
                        w = step_cuts_words([norm(os.path.join(d, "-"))], j["start"], now)
                        if w:
                            own.append(f"{unit_of_folder(a)}: " + w.replace("Done so far: ", "done ") + "")
                if own:
                    cur_unit = unit_of_spec(kid_specs[0]) if kid_specs else ""
                    so_far = "; ".join(own) + (f". Now {cur_unit}: " + so_far.replace("Done so far: ", "done ") if so_far and cur_unit else
                                               (". " + so_far if so_far else ""))
                if so_far:
                    card["soFar"] = so_far
                tries = lane_tries(plans.get(qp["queue"]) if qp else None, j["job"], now)
                if tries:
                    card["facts"].append(tries)
            for kid in kids:
                kk = kid["job"]["kind"]
                if kk == "cut":
                    sub = cut_with_copy(kid, jobs, now)      # Vespera's step -> its Alta cut -> that cut's Cinematic copy
                    card.update({x: sub[x] for x in ("done", "total", "label", "pct") if x in sub})
                    card["facts"] += sub["facts"]
                    card["now"] = sub["what"] + (" — " + sub["now"] if sub.get("now") else "")
                    if (card.get("total") or 0) <= 1:       # one part: its bar moves by its measured time instead
                        cp = cut_pace(j["job"].get("path"), now)
                        if cp:
                            fin = cp.pop("finish", None)
                            card.update(cp)
                            if fin:
                                sub["finish"] = fin
                    cs = cut_stage(kid.get("pid"), now)   # its own report: the clip, the step, the frame
                    if cs:
                        card["now"] = cs["text"]
                        card["facts"] = [f for f in card["facts"] if f[0] != "Right now"] + [["Right now", cs["text"], "the cut's own report"]]
                        if (card.get("total") or 0) <= 1 and cs["clips"] > 1:     # no measured pace: the bar by clips and frames
                            part = (cs["frame"] or 0) / cs["frames"] if cs.get("frames") else 0
                            card.update(done=cs["clipIndex"] - 1, total=cs["clips"], label="clips",
                                        pct=round(100 * (cs["clipIndex"] - 1 + part) / cs["clips"]))
                    if sub.get("unit") and sub["unit"] != card.get("unit"):       # another set than the card's unit: say whose
                        card["now"] = f"{sub['unit']}: " + card["now"][0].lower() + card["now"][1:]
                    if sub.get("short"):
                        card["short"] = sub["short"]
                    if sub.get("finish"):
                        card["finish"] = sub["finish"]
                elif kk == "matte":
                    sub = matte_job(kid, mattes, logs, now)
                    card.update({x: sub[x] for x in ("done", "total", "label", "pct") if x in sub})
                    card["facts"] += sub["facts"]
                    # a finishing step that finds a video not cut out yet mattes it first, then cuts (the Skeleton Warrior, 9:02 PM)
                    ru, ra = real_names(kid["job"]["out"], sub.get("unit"), None)
                    who = f"{ru}'s " if ru else "its "
                    move = (ra or sub["what"].split(" — ")[0]).lower()
                    ph = gpu_phase(kid["job"]["out"], kid["job"]["first"], kid["job"]["last"])
                    how = sub["what"].split(" — ", 1)[1] if " — " in sub["what"] else ""
                    if ph:
                        card.update(done=ph[1], total=ph[2], label="frames", pct=round(100 * ph[1] / max(1, ph[2])))
                    step = f"{ph[0]}, {ph[1]} of {ph[2]} frames" if ph and ph[1] else (ph[0] if ph else how)
                    card["now"] = f"Matting {who}{move}" + (f" ({step})" if step else "") + ", then it cuts"
                    card["short"] = f"{who}{move}: {step or 'matte'}, {card.get('pct', 0)}%, then the cut"
                    if sub.get("finish"):
                        card["finish"] = sub["finish"]
                    if sub.get("speed") and speed_now is None:
                        speed_now = sub["speed"]
                else:
                    card["now"] = cap(describe_item(kid["job"], now_words=True)[1])
                    hp = hr_progress(kid["job"])     # an HR / ViTMatte run: its frames out of the frames it reads
                    if not hp and kk == "cook":       # the Cooker: its clips, then its pack, and which part
                        cook_card(card, kid.get("start") or j["start"] or now, now)
                    elif hp:
                        fin = hp.pop("finish", None)
                        card.update(hp)
                        if fin:
                            card["finish"] = fin
                            card["facts"] = [f for f in card.get("facts", []) if f[0] != "Done at about"] + \
                                [["Done at about", clock(fin, now), "from its own measured pace"]]
        # a job that cuts many moves one after another (vespera-v3-hr.py: 14 moves x Alta, Média 64, Leve 36): its own log says which
        # are done, which one cuts now and which failed (the user, 2026-12-07: "essa merda nao se mexe nunca parece que esta sempre
        # recortando"): the card's bar counts the cuts of the whole job, not the one move cutting now
        if k == "step" and j["job"].get("path"):
            cl = cut_log(j["job"]["path"], j["start"], now)
            if cl:
                card["cutlog"] = cl
                card.update(done=cl["done"], total=cl["total"], label="cuts", pct=round(100 * cl["done"] / max(1, cl["total"])))
                if cl.get("finish"):
                    card["finish"] = cl["finish"]
        # a graphics-card matte job that counts its frames in its own log ("(x of N frames)": wolves-mama.py, VideoMaMa), the user
        # 2026-12-10 2 PM: "ainda não tem barra de progresso nos cortes com Mama": its bar = frames done of the whole job
        tp = triposr_pieces(j["job"].get("path"), now) if not card.get("cutlog") else None
        mf = None if tp or card.get("cutlog") else mateforu_fase(j["job"].get("path"), now, j["job"].get("argv"))
        if mf:      # a MateforU test run: its bar = its clips, each two passes over its frames
            card.update(done=mf["done"], total=mf["total"], label="clips matted by MateforU", pct=mf["pct"])
            if mf.get("finish"):
                card["finish"] = mf["finish"]
                card["facts"] = [f for f in card.get("facts", []) if f[0] != "Done at about"] + \
                    [["Done at about", clock(mf["finish"], now), "from its own measured pace"]]
            if mf.get("clipNow") and not j["idle"]:
                card["now"] = f"MateforU ({os.path.basename(mf['out'])}): {mf['clipNow']}"
            # each finished clip on its card: frames approved by its own validator, the verdict, the time, its check video
            card["facts"] = [f for f in card.get("facts", []) if not f[0].startswith("MateforU ")] + [
                [f"MateforU {x['name']}", f"{x['ok']} of {x['of']} frames approved, clip {x['verdict']}" +
                 (f", {round(x['secs'] / 60)} min" if x.get("secs") else ""), x["video"] or "no check video"]
                for x in mf["results"]] + [["MateforU output", mf["out"], "one folder a clip, PNG with real alpha"]]
        elif tp:    # a TripoSR props run: its bar = 3D pieces made of the whole run
            card.update(done=tp["done"], total=tp["total"], label="3D pieces", pct=round(100 * tp["done"] / tp["total"]))
            if tp.get("finish"):
                card["finish"] = tp["finish"]
                card["facts"] = [f for f in card.get("facts", []) if f[0] != "Done at about"] + \
                    [["Done at about", clock(tp["finish"], now), "from its own measured pace"]]
            if not j["idle"]:
                card["now"] = f"Making 3D piece {min(tp['done'] + 1, tp['total'])} of {tp['total']} (TripoSR)" + \
                    (f": {tp['pieceNow']}" if tp.get("pieceNow") else "")
        elif j["job"].get("path") and not card.get("cutlog"):
            fl = frames_log(os.path.splitext(j["job"]["path"])[0] + ".log", now)
            ms = None if fl else matte_steps_log(j["job"]["path"], now) or clips_log(j["job"]["path"], now)
            if ms:      # a matte job that logs one line per matte it finishes (garam-todo-mama.py): frames matted of the whole job
                card.update(done=ms["done"], total=ms["total"], label="frames matted on the graphics card",
                            pct=round(100 * ms["done"] / ms["total"]))
                if ms.get("finish"):
                    card["finish"] = ms["finish"]
                    card["facts"] = [f for f in card.get("facts", []) if f[0] != "Done at about"] + \
                        [["Done at about", clock(ms["finish"], now), "from its own measured pace"]]
                if ms.get("clipNow") and not j["idle"]:
                    card["now"] = f"Matting {ms['clipNow']}" + (f" ({ms['model']} on the graphics card)" if ms.get("model") else "")
            elif fl:
                card.update(done=fl["done"], total=fl["total"], label="frames matted on the graphics card",
                            pct=round(100 * fl["done"] / fl["total"]))
                if fl.get("finish"):
                    card["finish"] = fl["finish"]
                if fl.get("clipNow") and not j["idle"]:
                    card["now"] = f"Matting {fl['clipNow']} (VideoMaMa on the graphics card)"
            else:
                rl = remake_log(j["job"]["path"], now)    # a remake do zero job: its registro.log + the live window count
                ql = None if rl else quadros_log(j["job"]["path"], now)
                if ql:      # a CPU matte job logging in Portuguese (Voss EX Engine2, 12-14): frames matted of the whole job
                    card.update(done=ql["done"], total=ql["total"], label="frames matted on the CPU",
                                pct=round(100 * ql["done"] / max(1, ql["total"])))
                    if ql.get("finish"):
                        card["finish"] = ql["finish"]
                        card["facts"] = [f for f in card.get("facts", []) if f[0] != "Done at about"] + \
                            [["Done at about", clock(ql["finish"], now), f"from its own measured pace, {ql['per']:.1f} s a frame"]]
                    if ql.get("clipNow") and not j["idle"]:
                        card["now"] = f"Matting {ql['clipNow']} on the CPU"
                # a job that CUTS (lobo-vermelho-corte, 12-15: "zero atualização nos cortes"; the card said 0 of 1698 while the cutter was
                # on clip 11 of 15): frames cut of the set it cuts now, from the cutter's own report and the spec's clip lengths
                cf = None if j["idle"] or (ql and ql["done"]) else cut_frames(cut_stage(j.get("pid"), now))
                if cf:
                    card.update(done=cf["done"], total=cf["total"], label=f"frames cut ({cf['set']})",
                                pct=round(100 * cf["done"] / max(1, cf["total"])))
                cm = re.search(r"\bclip (\d+) of (\d+)\b", card.get("now") or "")
                def _in_cut(pid):
                    # its own mark in the line says what it waits for or does now: "cut ..." only once its mattes are all done
                    try:
                        return str(json.load(open(os.path.join(ROOT, "build", "heavy-turn", f"{pid}.json"), encoding="utf-8")).get("what") or "").startswith("cut")
                    except (OSError, ValueError, TypeError):
                        return False
                if rl and rl.get("test") and not _in_cut(j.get("pid")):
                    rl = None       # a test still matting (the Garam test at 8 AM: base done, cast matting) is no cut yet
                if rl and rl.get("test"):
                    card.update(done=1, total=2, pct=50, label=f"steps: the matte is done ({rl['readyAt']}), only the cut is left",
                                testCutLeft=True)
                elif rl and rl["done"] >= rl["total"] and cm and not j["idle"]:
                    # its mattes are all done and it cuts now: the bar counts the cut's clips (the user, 12-11 4:55 AM)
                    card.update(done=int(cm.group(1)) - 1, total=int(cm.group(2)), label="clips cut (the mattes are done)",
                                pct=round(100 * (int(cm.group(1)) - 1) / int(cm.group(2))))
                elif rl:
                    card.update(done=rl["done"], total=rl["total"], label="frames matted on the graphics card",
                                pct=round(100 * rl["done"] / rl["total"]))
                    if rl.get("clipNow") and not j["idle"]:
                        card["now"] = (f"Matting {rl['clipNow']} ({rl['model']} on the graphics card"
                                       f"{', window ' + rl['window'] if rl.get('window') else ''})")
        # EVERY CARD SAYS THE UNIT, WHAT IT DOES AND ITS PROGRESS FRAME BY FRAME (the user, 2026-12-14: "TODOS OS CARDS PRECISAM DIZER
        # EXATAMENTE QUAL UNIDADE E O QUE ESTAO FAZENDO ALEM DO PROGRESSO FRAME POR FRAME"): a card no reader above gave a bar counts
        # the frames its job (or the job running under it) has written into the output folder its arguments name, of the frames asked
        if not card.get("total"):
            for jb in [j["job"]] + [kd["job"] for kd in kids]:
                gf = argv_frames(jb, now)
                if gf:
                    card.update(done=gf["done"], total=gf["total"], label="frames done", pct=round(100 * gf["done"] / max(1, gf["total"])))
                    if gf.get("finish"):
                        card["finish"] = gf["finish"]
                        card["facts"] = [f for f in card.get("facts", []) if f[0] != "Done at about"] + \
                            [["Done at about", clock(gf["finish"], now), f"from its own measured pace, {gf['per']:.1f} s a frame"]]
                    if not j["idle"]:
                        card["now"] = f"{card.get('unit') or 'Sprites'}: frame {gf['done']} of {gf['total']} written to {gf['folder']}"
                    break
        # the real action for the line board (matte / cut / HR matte), kept when the tag below turns to "Waiting its turn"
        card["act"] = ("Matte" if k == "matte" else "Cut" if k == "cut" else "Cook" if k == "cook" else
                       re.sub(r" now$", "", card.get("action") or "")).replace(", then ", " + ")
        if tp:              # a TripoSR props run: its own pixel picture on the card (a cube being built)
            card["act"] = "3D"
        if mf:              # a MateforU run: its own pixel picture on the card (a light scan cutting the figure out of the wall)
            card["act"] = "MateforU"
        # a ForgeForU job (F:\ForgeForU, its worker in the line as "ForgeForU ..."): its forge picture on the card (12-13)
        if re.search(r"(?i)forgeforu", " ".join(str(x or "") for x in (j.get("cmd"), j["job"].get("path"), card.get("what"),
                                                                         card.get("unit"), mark_what(j["pid"])))):
            card["act"] = "ForgeForU"
        if card.get("testCutLeft") or re.match(r"(run: )?cut\b", str(card.get("jobKey") or ""), re.I):
            # only its cut is left (the user, 12-11 7:28 AM: "eu não quero o card dela parado ali como se estivesse travado, manda ela
            # para cuts"): the card says so, in the Cut line
            card["act"] = "Cut (matte done)"
            if not j["idle"]:
                card["act"] = "Cut"
            if card.get("what"):
                card["what"] = re.sub(r"^Mattes:", "Matte done, cut left:", card["what"])
        if j["idle"]:                 # it sleeps until the jobs ahead of it end: in line, not working
            card["state"], card["action"] = "waiting", "Waiting its turn"
            # what it waits for, when its own log says (Vespera V3 waited 4 h for free memory, 2026-12-01, and the card said only "the
            # jobs ahead of it"; the user: "ela me parece travada")
            lg = card.get("log")
            if lg and re.search(r"(?i)\bwaiting\b|esperando", lg.get("text") or ""):
                card["now"] = f"Not using the PC right now. Its log ({lg['at']}): {lg['text']}"
            else:
                card["now"] = "Not using the PC right now: it starts its work when the jobs ahead of it end"
            # the hour holds it (the user, 12-10 7:20 PM: "ta tudo sem informação"): a cut in the matte hour or a matte in the cut hour
            # says so, not "not its turn yet"
            try:
                hour = _gov.mode()
            except Exception:  # noqa: BLE001
                hour = None
            lt = (lg or {}).get("text") or ""
            if hour == "matte" and re.search(r"\bcut line\b|waiting for the cut hour", lt):
                card["now"] = ("Not using the PC right now: it is the MATTE HOUR, and cuts start only in the cut hour. "
                               "Press \"Switch to the cut hour\" and it starts at once")
            elif hour == "cut" and (re.search(r"\bmatte line\b|waiting for the matte hour", lt) or matte_mark(j["pid"]) or any(
                    matte_mark(p["pid"]) or any(matte_mark(q["pid"]) for q in procs if q.get("ppid") == p["pid"])
                    for p in procs if p.get("ppid") == j["pid"])):
                # a matte of the line in the cut hour (12-12 7:40 PM, "activated cutting and nothing started": every card said only
                # "the jobs ahead of it", and none of the 252 was a cut)
                card["now"] = ("Not using the PC right now: it is the CUT HOUR, and mattes start only in the matte hour. "
                               "Press \"Switch to the matte hour\" and it starts at once")
            # a script started with process ids waits for those to end by its own code; play can't start it before (the user,
            # 2026-12-07: "every time i press play things just stop and nothing is moving now", on New Moves' mattes.py)
            # frame numbers in its arguments ("0 239") are not process ids: pid 0 is the System Idle Process, and the card said it
            # "waits for [System Process] (pid 0)" (12-12 10:50 AM); real process ids of a running job are in the thousands
            ids = [int(a) for a in (j.get("job") or {}).get("argv") or [] if a.isdigit() and int(a) >= 1000]
            names = []
            for x in ids:
                q = next((p for p in procs if p["pid"] == x), None)
                if q:
                    m = re.findall(r"([\w.-]+\.(?:py|ps1|exe))", q.get("cmd") or "")
                    names.append(f"{m[-1] if m else q.get('name')} (pid {x})")
            if names:
                card["now"] = ("Not using the PC right now: its own script waits for " + ", ".join(names) +
                               " to end, then it starts. Play can't start it before that; it only moves it in the line.")
            card.pop("finish", None)
            card.pop("short", None)
            card["facts"] = [f for f in card.get("facts", []) if f[0] not in ("Done at about", "Pace", "Speed")]
        if card.get("finish") and card.get("state") != "waiting":
            card["finishAt"] = clock(card["finish"], now)      # the line board's "done about"
        card["startTs"] = j["start"]      # a character's steps in the order they came in (the line board's one card per unit)
        card["id"] = f"job-{j['pid']}"
        card["running"] = span(now - j["start"]) if j["start"] else None
        if card.get("started"):
            if j["idle"]:
                card["facts"].append(["In line since", card["started"], "waiting " + card["running"] if card["running"] else ""])
            else:
                card["facts"].append(["Started", card["started"], "running " + card["running"] if card["running"] else ""])
        if not j["idle"] and j["busy"] is not None:     # what it is doing to the PC right now, so even a job with no steps shows it is alive
            use = j["busy"] + (j.get("treebusy") or 0.0)
            card["facts"].append(["Using the PC now", f"{use:.1f} of {os.cpu_count()} CPU cores" if use >= 0.1 else "almost nothing",
                                  "measured over the last seconds"])
        gb = (j.get("treevram") or 0.0) / 2 ** 30
        if gb >= 0.05:
            tot = _vram.get("total")
            card["facts"].append(["Graphics card now", f"{gb:.1f} of {tot:.0f} GB of video memory" if tot else f"{gb:.1f} GB of video memory",
                                  "Windows' reading, every 5 s"])
        card["queue"] = queue_name(plans[qp["queue"]]) if qp and plans.get(qp["queue"]) else None
        card["queueId"] = f"q-{qp['pid']}" if qp else None
        card["pid"] = j["pid"]
        if not j["idle"]:
            workers = [(p["pid"], p["job"], p.get("start") or 0, card.get("unit"))
                       for p in [j, *kids] if not p.get("idle") and p["job"]["kind"] in ("cut", "matte")]
            if workers:
                frame_sources[j["pid"]] = workers
        cards.append(card)

    _frame_sources = frame_sources
    # the queues: running (working, waiting its turn, or a window left open after its list ended), then the ones not running
    boot = None
    try:
        k32 = ctypes.windll.kernel32
        k32.GetTickCount64.restype = ctypes.c_ulonglong
        boot = now - k32.GetTickCount64() / 1000.0
    except Exception:
        pass
    queues, live_plans = [], []
    log_users = {}      # a log several running lanes write (vespera-v3-mattes2..5.ps1 and vespera-v3-depois-salazar.py): its last word is not each one's
    for q in qprocs:
        if plans.get(q["queue"]):
            lg = q.get("qlog") or plans[q["queue"]]["log"]
            log_users[lg] = log_users.get(lg, 0) + 1
    for q in qprocs:
        plan = plans.get(q["queue"])
        if not plan:
            continue
        counted(plan)
        mine = [j for j in jobs if j["queueproc"] is q]
        working = any(not j["jobparent"] and not j["idle"] for j in mine)
        if working:
            _quiet.pop(q["pid"], None)
        else:
            _quiet.setdefault(q["pid"], now)
        noexit = "-noexit" in (q["cmd"] or "").lower()
        idle = not working and noexit and now - _quiet[q["pid"]] >= 20     # seen empty twice: not a gap between two commands
        fm = re.search(r"(?i)-From\s+(\d+)", q["cmd"] or "")
        start_at = 0
        if fm and plan["groups"]:
            f = int(fm.group(1)) - 1
            start_at = next((i for i, it in enumerate(plan["items"]) if it["group"] >= f), len(plan["items"]))
        qlog = q.get("qlog") or plan["log"]
        text, mt = tail(qlog, 32768) if qlog else ("", None)
        sts, cur = row_status(plan["items"], "idle" if idle else "running", mine, start_at, () if mine else exit_names(text))
        sl = steps_log(qlog)
        if sl:
            sts = apply_steps(plan["items"], sts, sl, not idle)
        sts = lane_states(plan["items"], sts)
        rows = build_rows(plan, sts)
        left = sum(it["total"] - it["count"] for it, st in zip(plan["items"], sts) if it["kind"] == "matte" and st != "done")
        if working:
            state, stext = "working", "Working"
        elif idle:
            state, stext = "idle", ("Its window is open, but nothing is running in it: its list reached its end (it finished, or an "
                                    "error ended it). Its own window says which.")
        elif noexit:
            state, stext = "waiting", "Between two steps"
        else:
            state, stext = "waiting", "Waiting for its turn" + (": another job is using the PC" if jobs else "")
        started = f"Started {clock(q['start'], now)}" if q["start"] else ""
        if fm:
            started += f", from step {fm.group(1)} (the steps before it were already done)"
        entry = {"id": f"q-{q['pid']}", "name": queue_name(plan), "file": os.path.relpath(plan["path"], ROOT), "state": state,
                 "stateText": stext, "started": started, "rows": rows, "framesLeft": left,
                 "summary": None if plan["groups"] else group_title(plan["items"])[1]}
        if left and speed_now:
            entry["mattesLeft"] = f"{left:,} matte frames still to do in this queue: about {span(left * speed_now)} at " \
                                  f"{speed_now:.1f} s a frame (the speed measured now)"
        elif left:
            entry["mattesLeft"] = f"{left:,} matte frames still to do in this queue (no matte runs now, so no speed is measured)"
        nxt = [r for r in rows if r["status"] == "waiting"][:3]
        entry["next"] = [r["title"] + (": " + r["sub"] if r.get("sub") else "") for r in nxt]
        if mt:
            last = last_line(text)
            entry["lastWord"] = log_words(last, now, text)
            if line_time(last):     # a log still held open by its queue keeps an old file time: only a time the line itself says
                entry["lastWordAt"] = clock(line_time(last), now)
            # a lane whose last word says what it waits for (vespera-v3-depois-salazar.py: "waiting for the whole Salazar V2 set ..."):
            # that, not a generic "waiting for its turn"
            said = re.sub(r"\s*\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\s*$", "", last.strip())
            said = re.sub(r"^\d{1,2}:\d\d(:\d\d)?\s*[AP]M\s+", "", said)
            if not working and said.lower().startswith("waiting for") and log_users.get(qlog, 0) <= 1:
                entry["stateText"] = said[:1].upper() + said[1:]
        # a lane that first waits for another one's end (vespera-v3-mattes3.ps1: "... CommandLine -match 'vespera-v3-mattes2\.ps1' ...
        # Wait-Process"): which one
        if not working and not mine:
            try:
                with open(plan["path"], encoding="utf-8-sig", errors="replace") as f:
                    src = f.read(65536)
            except OSError:
                src = ""
            for wm in re.finditer(r"CommandLine\s+-match[\s\"]*'([^']+)'", src):
                other = wm.group(1).replace("\\", "")
                if "video_matte" in other or not re.search(r"\.(py|ps1)$", other) and not re.search(r"^[\w\-]+$", other):
                    continue
                if re.search(r"Wait-Process|WaitForSingleObject", src[wm.end():wm.end() + 900]):
                    entry["stateText"] = f"Waiting for {other} to end: it starts the moment that one ends"
                    break
        if sl and sl["failed"] and not working:
            entry["state"], entry["stateText"] = "failed", f"An error ended it in step {sl['failed']}. Its log says which command failed."
        # a lane that says what it waits for (<lane>.note.txt, fila-cortes-mc2.py): that, not a generic "waiting for its turn"
        nf = os.path.splitext(plan["path"])[0] + ".note.txt"
        if os.path.exists(nf):
            ntext, _ = tail(nf, 2048)
            if ntext.strip():
                entry["note"] = ntext.strip()
                if not working:
                    entry["stateText"] = entry["note"]
        # a lane whose own status file says a job of it runs now (one it adopted after a restart is not its child process): working
        if entry["state"] == "waiting" and any(r.get("status") == "now" for r in rows):
            entry["state"] = "working"
        queues.append(entry)
        live_plans.append((plan, sts, entry, idle, mine))
    # jobs no lane started (another agent's own step: greater-familiar-after-matte.py, summon-update-pack.py, kael cut-queue.py ...):
    # one more queue block, in the order they started, so every job shows in the queues (the user, 2026-12-04: "queue is not updating
    # with the jobs")
    # a cut held by the one cut turn (tools/scripts/sprites/cut_turn.py, 2026-12-05: "só nao deixar invadirem anymore") waits: its card
    # (the cut's own, or the job that started it) says so, never "cutting"
    tdir = os.path.join(ROOT, "build", "video-cut", "cut-turn")
    try:
        held = [load_json(os.path.join(tdir, f)) for f in os.listdir(tdir) if f.endswith(".json")]
    except OSError:
        held = []
    ppid = {p["pid"]: p.get("ppid") for p in procs}
    for h in held:
        if not isinstance(h, dict) or h.get("pid") not in ppid or now - (h.get("at") or 0) > 120:
            continue
        chain, x = [], h["pid"]
        while x and x not in chain and len(chain) < 4:
            chain.append(x)
            x = ppid.get(x)
        c = next((c for pid in chain for c in cards if c.get("pid") == pid), None)
        if c:
            # heavy_turn.py (2026-12-05, after the PC shut itself down: one heavy job at a time, mattes and cuts in one line)
            turn = "the heavy turn" if h.get("turn") == "heavy" else "the cut turn"
            words = f"Waiting for {turn} since {clock(h.get('since') or now, now)}: {h.get('why')}"
            # the hour holds it (the user, 12-10 7:20 PM: "ta tudo sem informação"): said plainly, with the button that starts it
            try:
                hour = _gov.mode()
            except Exception:  # noqa: BLE001
                hour = None
            why = str(h.get("why") or "")
            if hour == "matte" and re.search(r"\bcut line\b", why):
                words = (f"It is the MATTE HOUR: cuts start only in the cut hour (waiting since {clock(h.get('since') or now, now)}). "
                         "Press \"Switch to the cut hour\" and it starts at once, two cuts at a time")
            elif hour == "cut" and re.search(r"\bmatte line\b", why):
                words = (f"It is the CUT HOUR: mattes start only in the matte hour (waiting since {clock(h.get('since') or now, now)}). "
                         "Press \"Switch to the matte hour\" and it starts at once")
            c["state"], c["now"], c["short"], c["action"] = "waiting", words, f"waiting for {turn}", f"Waiting for {turn}"
            if words.startswith("It is the MATTE HOUR"):
                c["short"] = "waits for the cut hour (press \"Switch to the cut hour\")"
            elif words.startswith("It is the CUT HOUR"):
                c["short"] = "waits for the matte hour (press \"Switch to the matte hour\")"
            c.pop("finish", None)
    # every waiting card says why (the user, 12-10 7:20 PM: "ta tudo sem informação"): one with no words of its own waits for the job
    # holding the graphics card or the processor now, in his order
    holding = [c for c in cards if c.get("state") not in ("waiting", "done") and c.get("unit") and not c.get("held")]
    for c in cards:
        if c.get("state") == "waiting" and not (c.get("now") or "").strip() and not c.get("held"):
            who = ", ".join(dict.fromkeys(b["unit"] for b in holding if b is not c)) or "nothing"
            c["now"] = (f"Not using the PC right now: one matte at a time, and {who} holds the turn now; it starts when the jobs "
                        "ahead of it in your order end")
    # the queues' own entries on the line board (Three Headed Goose, Mid Horror, Emote Pack) too: their log's last words, or who holds it
    who_all = ", ".join(dict.fromkeys(b["unit"] for b in holding)) or "nothing"
    for q in queues:
        if q.get("state") == "waiting" and not q.get("now") and not q.get("held"):
            lw = re.sub(r"^\d\d/\d\d \d\d:\d\d [AP]M\s*", "", q.get("lastWord") or "")
            if lw:
                q["now"] = f"Not using the PC right now. Its log: {lw}; {who_all} holds the turn now"
            else:
                q["now"] = (f"Not using the PC right now: {who_all} holds the turn now (one matte at a time); it starts when the jobs "
                            "ahead of it in your order end")
    pstart = {p["pid"]: p.get("start") or 0 for p in procs}
    # a job whose log says it waits at the very end of the line (undead-huntsman-fila.py, the user 2026-12-04: "put the huntsman last
    # on this line") stays last, whatever starts after it
    def at_end(c):
        return 1 if "end of the line" in ((c.get("log") or {}).get("text") or "").lower() else 0
    loose = sorted([c for c in cards if not c.get("queueId")], key=lambda c: (at_end(c), pstart.get(c.get("pid"), 0), c.get("pid") or 0))
    if loose:
        rows = [{"title": c["unit"], "sub": c["what"], "status": "waiting" if c.get("state") == "waiting" else "now",
                 "done": c.get("done"), "total": c.get("total")} for c in loose]
        busy = any(r["status"] == "now" for r in rows)
        queues.append({"id": "q-loose", "name": "Jobs started on their own (not in a lane)", "file": "", "state": "working" if busy else "waiting",
                       "stateText": "Working" if busy else "Waiting for its turn", "started": "", "rows": rows, "framesLeft": 0,
                       "summary": None, "next": [r["title"] + ": " + r["sub"] for r in rows if r["status"] == "waiting"][:3]})
    # how long the line is (the user, 2026-12-05: "I need a bit more of preview on how long are the lines"): every waiting job's own
    # matte frames (its videos, less those its log says ended) at the matte speed measured now; mattes run one at a time, so the
    # line's mattes end at about now + all of them back to back. Cuts and steps that name no videos are counted apart, not timed.
    jobpath = {p["pid"]: (p.get("job") or {}).get("path") for p in procs}
    line_frames, unknown, line_rows = 0, 0, []
    # the time is counted per model (the user, 12-11: "faz esse app calcular melhor"): a job that says its models (MATTE_WORK) is
    # timed at each model's own speed, measured 12-10 on this card (docs/REMAKE-SPRITES-PLACA.md); the rest at the speed measured now
    line_secs, untimed = 0.0, 0
    sp_run = speed_now or MODEL_SECS["videomama"]   # no matte speed measured this moment: the slower model's measured speed
    for c in cards:
        if c.get("kind") == "matte" and c.get("state") != "waiting" and c.get("total"):
            f_ = max(0, c["total"] - (c.get("done") or 0))
            line_frames += f_
            line_secs += f_ * sp_run
    for q in queues:
        if q["id"] != "q-loose":
            line_frames += q.get("framesLeft") or 0
            line_secs += (q.get("framesLeft") or 0) * sp_run
    for c in cards:
        if c.get("state") != "waiting" or c.get("queueId"):
            continue
        matting = " ".join((p.get("cmd") or "").lower() for p in procs if "video_matte.py" in (p.get("cmd") or "").lower())
        pm = pending_mattes(jobpath.get(c.get("pid")) or "", matting) if jobpath.get(c.get("pid")) else None
        if pm and pm["frames"] and pm.get("byModel"):
            line_frames += pm["frames"]
            secs = sum(n * MODEL_SECS.get(k, MODEL_SECS["videomama"]) for k, n in pm["byModel"].items())
            line_secs += secs
            words = " + ".join(f"{n:,} frames on {MODEL_WORD.get(k, k)}" for k, n in pm["byModel"].items())
            when = "about " + span(secs) + " of mattes (" + ", ".join(f"{MODEL_WORD.get(k, k)} {MODEL_SECS.get(k, 5.0):.0f} s a frame"
                                                                       for k in pm["byModel"]) + ")"
            c.setdefault("facts", []).append(["Its mattes", words, when])
            c["lineSize"] = f"{words}, {when}"
        elif pm and pm["frames"]:
            line_frames += pm["frames"]
            line_secs += pm["frames"] * sp_run
            words = f"{pm['frames']:,} frames in {pm['videos']} video{'s' if pm['videos'] != 1 else ''}"
            when = f"about {span(pm['frames'] * speed_now)} of mattes at {speed_now:.1f} s a frame" if speed_now else "no matte speed measured now"
            c.setdefault("facts", []).append(["Its mattes", words, when])
            c["lineSize"] = f"{words}, {when}"
        elif pm:
            unknown += 1
            c["lineSize"] = "its mattes are all done; only its cuts are left (not timed)"
        else:
            unknown += 1
            c["lineSize"] = "its size is not known (it names no videos)"
    line = None
    if line_frames:
        if line_secs:
            fin = now + line_secs
            line = (f"The line: {line_frames:,} matte frames still to do (running, in the queues and in the waiting jobs), about "
                    f"{span(line_secs)} back to back, each model at its own speed (VideoMaMa {MODEL_SECS['videomama']:.0f} s, MatAnyone 2 "
                    f"{MODEL_SECS['matanyone2']:.0f} s a frame; the others at {sp_run:.1f} s"
                    f"{' measured now' if speed_now else ', no matte running this moment'}): the last matte ends "
                    f"about {clock(fin, now)}.")
            if untimed:
                line += f" {untimed} waiting job{'s' if untimed != 1 else ''} not timed (no matte speed measured now)."
        else:
            line = f"The line: {line_frames:,} matte frames still to do (no matte runs now, so no speed is measured)."
        if unknown:
            line += f" Not counted: the cuts, and {unknown} waiting job{'s' if unknown != 1 else ''} whose size is not known."
    # the two turns the PC runs (tools/scripts/sprites/heavy_turn.py; the user, 2026-12-05 11:40 AM: "um corte e um matte sempre foi
    # assim", "para que serve esse app se ele não vai controlar as filas direito"): one matte and one cut at a time, each in arrival
    # order. The first alive mark of each line is the one working; the rest are its line, in order.
    hdir = os.path.join(ROOT, "build", "heavy-turn")
    alive = {p["pid"] for p in procs}
    marks = []
    try:
        for f in os.listdir(hdir):
            m = load_json(os.path.join(hdir, f)) if f.endswith(".json") else None
            if isinstance(m, dict) and m.get("pid") in alive:
                marks.append(m)
    except OSError:
        pass
    # the lines as the app holds them (governor.py): the user's order, the one with the turn first; each with its buttons on the page
    gst = _gov.state()
    turns = []
    for kind, name in (("matte", "Matte line (one at a time: mattes, HR, ViTMatte)"), ("cut", "Cut line (one at a time)")):
        rows_ = []
        for r in (gst.get("lines") or {}).get(kind, []):
            st = ("working now" if r["turn"] and not r.get("idleSince") else
                  f"its turn, starting (nothing done yet since {clock(r['idleSince'], now)})" if r["turn"] else
                  "keeps its place: it had the turn but its own script waits inside, so the next one works; it gets the turn back "
                  "when the line frees" if r.get("blocked") else
                  "held by the app until its turn (it came in outside the line)" if r.get("paused") else "waiting its turn")
            rows_.append({"key": r["key"], "what": r["what"], "job": r.get("job") or "", "state": st, "turn": r["turn"],
                          "since": clock(r.get("arrived") or now, now)})
        turns.append({"kind": kind, "name": name, "rows": rows_, "cooking": bool(gst.get("cooking"))})
    lost_jobs = [{"cmd": j["cmd"], "started": clock(j.get("started") or now, now)} for j in gst.get("lost") or []]
    # each card's job in the user's order (order.json "jobs"): its key for the ↑ ↓ and Hold buttons, its place, held or not
    jp, jpos, jheld = gst.get("jobpids") or {}, gst.get("jobpos") or {}, set(gst.get("held") or [])
    up = {p["pid"]: p.get("ppid") for p in procs}
    # a run the line paused (another one took the turn, by play or by his order) is no "Working" card: it waits, where it is (the user,
    # 2026-12-07 10:10 PM: "nao mudou nada": Neera's HR matte, paused for the Greater Familiar he played, still said it was working)
    holder = {ln: next((r for r in rows if r.get("turn")), None) for ln, rows in (gst.get("lines") or {}).items()}
    for ln, rows in (gst.get("lines") or {}).items():
        for r in rows:
            if not r.get("paused") or r.get("turn"):
                continue
            for c in cards:
                x, n, hit = r["pid"], 0, False
                while x and n < 10 and not hit:
                    hit, x, n = x == c.get("pid"), up.get(x), n + 1
                if hit and c.get("state") != "waiting":
                    h = holder.get(ln)
                    c["state"], c["action"] = "waiting", "Waiting its turn"
                    c["now"] = ("Paused by the line where it is, nothing lost: " +
                                (f"{h.get('what') or 'another job'} has the {ln} turn now" if h else f"another job has the {ln} turn now") +
                                "; it goes on from there after it")
                    c.pop("finish", None)
                    c.pop("short", None)
    for c in cards:
        x, k, n = c.get("pid"), None, 0
        while x and n < 8 and not k:
            k, x, n = jp.get(x) or jp.get(str(x)), up.get(x), n + 1
        # a script whose own run in the line is a child of it (lurking-horror's pipeline starts "run: matte Lurking Horror Idle.mp4"):
        # the card stands at that run's place, and his drag moves that run, the one that really waits for the turn (the user, 12-12
        # 5:10 PM: "o lurking horror ... fica travado em ultimo, eu pedi para ele mover para segundo mas isso não reflete na lista")
        if c.get("pid"):
            kids = []
            for xp, xk in jp.items():
                try:
                    y, n = up.get(int(xp)), 0
                except (TypeError, ValueError):
                    continue
                while y and n < 8:
                    if y == c["pid"]:
                        kids.append(xk)
                        break
                    y, n = up.get(y), n + 1
            kids = [x for x in kids if x != k and jpos.get(x) is not None]
            if kids:
                k = min(kids, key=lambda x: jpos[x])
        if k:
            c["jobKey"], c["jobPos"], c["held"] = k, jpos.get(k), k in jheld
            if re.match(r"(run: )?cut\b", k, re.I):     # only its cut is left: the card in CORTES says so (the user, 12-11 7:28 AM)
                c["act"] = "Cut (matte done)" if c.get("state") == "waiting" or c["held"] else "Cut"
    for q in queues:    # a queue no card stands for (Birolho's matte lane): its own place and buttons in the line too
        m = re.match(r"q-(\d+)$", str(q.get("id") or ""))
        x, k, n = int(m.group(1)) if m else None, None, 0
        while x and n < 8 and not k:
            k, x, n = jp.get(x), up.get(x), n + 1
        if not k and q.get("file"):
            # a queue script that is no job itself (a PowerShell file waiting to start one, vossex-next.ps1): the place and buttons of
            # the job it starts, so his ↑ ↓ and top move that one (the user, 2026-12-09: "quero mandar o vossex para o topo de fila
            # mas ele está travado como último")
            # its OWN script's job first: three-headed-goose.py names wolves-mama.py inside (it waits for it), and its card took the
            # wolves' key, "Working", while the goose was held (the user, 12-11 9:10 AM: "quando essas criaturas vão entender que eu não
            # quero elas")
            try:
                with open(os.path.join(ROOT, q["file"]), encoding="utf-8", errors="replace") as f:
                    scripts = re.findall(r"build[\\/]+video-cut[\\/]+[\w.\-]+\.py", f.read(), re.I)
            except OSError:
                scripts = []
            scripts = [q["file"]] + [s_ for s_ in scripts if s_.lower() != str(q["file"]).lower()]
            for s_ in scripts:
                q_script = re.sub(r"[\\/]+", "/", s_).lower()
                k = next((key for key in jpos if re.sub(r"[\\/]+", "/", key).lower().rstrip().endswith(q_script)), None)
                if k:
                    break
        if k:
            q["jobKey"], q["jobPos"], q["held"] = k, jpos.get(k), k in jheld
    # a waiting card whose script waits for another job says which one and how far that one is (the user, 2026-12-08 1:10 AM: "to
    # clicando em cut fazem horas e nada acontece": Neera's cuts wait inside their scripts for neera-fall-front-hr, whose HR matte runs)
    live_keys = [e["key"] for e in _gov.load_order()["jobs"] if e.get("live")]
    by_key = {}
    for c in cards:
        if c.get("jobKey"):
            by_key.setdefault(c["jobKey"], c)

    def dep_words(dk):
        dc = by_key.get(dk)
        name = _job_stem(dk)
        if not dc:
            return f"{name} (waiting)"
        fin = next((f[1] for f in dc.get("facts") or [] if f[0] == "Done at about"), None)
        if dc.get("state") != "waiting":
            return f"{name} (running now{', done about ' + fin if fin else ''}{', ' + str(dc.get('pct')) + '%' if dc.get('pct') is not None else ''})"
        return f"{name} (waiting its turn)"
    for c in cards + queues:
        k = c.get("jobKey")
        if not k or (c.get("state") not in ("waiting", None) and c in cards):
            continue
        if c in cards and c.get("state") != "waiting":
            continue
        deps = job_deps(k, live_keys)
        if deps:
            txt = ("Not using the PC right now: its own script starts only after " + ", ".join(dep_words(d) for d in deps) +
                   " ends. Play on this card runs that one first; this one starts right after it.")
            c["now"] = txt
    for card in cards:
        qe = next((e for e in queues if e["id"] == card.get("queueId")), None)
        if qe:
            card["next"] = qe["next"]
    # a waiting job: what is working ahead of it right now, each with its measured finish time, so its card moves while it waits
    ahead = []
    for c in cards:
        if c.get("state") != "waiting":
            if c["kind"] == "matte":
                words = f"{c['what'][:1].lower() + c['what'][1:]} matte, {c.get('pct', 0)}%"
            else:
                words = c.get("short") or (c.get("now") or c["what"])
                words = words[:1].lower() + words[1:]
            ahead.append(f"{c['unit']}: {words}" + (f", done about {clock(c['finish'], now)}" if c.get("finish") and
                                                    "done about" not in words else ""))
    for c in cards:
        if c.get("state") == "waiting":
            c["ahead"] = ahead

    # the saved list: what the open queues say of each piece of their work, the jobs running now, and every queue script on disk
    # (any age): nothing seen once is ever dropped
    obs = {}
    for plan, sts, entry, idle, mine in live_plans:
        try:
            smt = os.path.getmtime(plan["path"])
        except OSError:
            smt = None
        ended = idle or entry["state"] == "failed"
        n = 0
        for it, st in zip(plan["items"], sts):
            start = None
            if st == "now":
                jn = next((j for j in mine if same(it, j["job"])), None)
                state, why = ("inline" if jn and jn["idle"] else "running"), None
                start = (jn and jn["start"]) or now
            elif st == "done":
                state, why = "done", None
            elif st == "waiting" and not ended:
                state, why = "inline", None
            elif st == "failed":
                state, why = "todo", {"code": "error", "queue": entry["name"]}
            elif st == "stopped":
                state, why = "todo", {"code": "unfinished"}
            else:
                state, why = "todo", {"code": "listEnded", "queue": entry["name"]}
            observe(obs, it, state, plan, n, why, added=smt, start=start)
            if it["kind"] == "cook":
                n += 1
    for j in jobs:                    # a job no open queue's list shows as its current step: seen running on its own account
        qp = j["queueproc"]
        lp = next((x for x in live_plans if qp and x[0]["path"] == qp["queue"]), None)
        if lp and any(st == "now" and same(it, j["job"]) for it, st in zip(lp[0]["items"], lp[1])):
            continue
        jb = dict(j["job"])
        if jb["kind"] == "matte":
            jb["total"] = jb["last"] - jb["first"] + 1
            jb["count"] = frames_in(jb["out"], jb["first"], jb["last"])[0]
        observe(obs, jb, "inline" if j["idle"] else "running", None, 0, None, added=j["start"] or now, start=j["start"] or now)
        if lp:
            obs[work_key(jb, None, 0, j["start"] or now)][-1]["queue"] = lp[2]["name"]
    running_paths = {q["queue"] for q in qprocs}
    _lane_scripts_now.clear()
    _lane_scripts_now.update(os.path.basename(p).lower() for p in running_paths if p)
    running_logs = {plans[p]["log"] for p in plans if plans[p] and plans[p]["log"]} | {q["qlog"] for q in qprocs if q.get("qlog")}
    try:
        names = [os.path.join(VC, f) for f in os.listdir(VC) if f.lower().endswith((".ps1", ".py")) and not f.lower().startswith(QUEUE_SKIP)]
    except OSError:
        names = []
    names = [f for f in names if f.lower().endswith(".ps1") or py_queue_text(norm(f)) is not None]
    names.append(os.path.join(ROOT, "run_all.ps1"))
    cands = []
    for f in names:
        path = norm(f)
        if path in running_paths:
            continue
        plan = parse_queue(path)
        if not plan or not plan["items"]:
            continue
        try:
            smt = os.path.getmtime(path)
        except OSError:
            continue
        cands.append((plan, smt))
    seen_logs = set()
    for plan, smt in sorted(cands, key=lambda x: -x[1]):
        counted(plan)
        log, lmt = plan["log"], None
        if log:
            try:
                lmt = os.path.getmtime(log)
            except OSError:
                lmt = None
        if lmt is None:               # no log: only the frames on disk tell anything
            sts = ["done" if it["kind"] == "matte" and it["count"] >= it["total"] else "nolog" for it in plan["items"]]
            lt = None
        else:
            shared = log in seen_logs or log in running_logs       # a log another (newer or running) script writes: its end is not ours
            seen_logs.add(log)
            text, _ = tail(log, 32768)
            last = last_line(text)
            lt = line_time(last) or lmt
            sl = None if shared else steps_log(log)
            done_all = not shared and ("all done" in last.lower() or bool(sl and sl["all"]))
            sts, _ = row_status(plan["items"], "finished" if done_all else "stopped", (), 0, exit_names(text))
            if sl and not done_all:
                sts = apply_steps(plan["items"], sts, sl, False)
            sts = lane_states(plan["items"], sts)
        n = 0
        for it, st in zip(plan["items"], sts):
            if st == "done":
                observe(obs, it, "done", plan, n, None, added=smt, t=lt or smt)
            else:
                why = {"code": "noLog"} if st == "nolog" else {"code": "error", "queue": queue_name(plan)} if st == "failed" \
                    else {"code": "queueEnded", "at": lt}
                observe(obs, it, "todo", plan, n, why, added=smt)
            if it["kind"] == "cook":
                n += 1
    book_update(obs, now, boot)
    book_save(now)
    saved = saved_view(now, boot)
    # a lane that stopped at an error says so at the top of the page, never in silence (the user, 2026-11-29 11:28 PM: "cutting not running
    # again": the cut lane had stopped at 11:05 PM on a failed write and nothing on the page said it)
    problems = []
    try:
        lane_states_files = [f for f in os.listdir(VC) if f.endswith(".status.json")]
    except OSError:
        lane_states_files = []
    for f in lane_states_files:
        lane = norm(os.path.join(VC, f[:-len(".status.json")] + ".py"))
        if lane in running_paths:
            continue
        rows = load_json(os.path.join(VC, f)) or []
        bad = [r for r in rows if isinstance(r, dict) and r.get("state") == "failed"]
        if bad:
            b = bad[0]
            when = clock(os.path.getmtime(os.path.join(VC, f)), now)
            problems.append(f"The cut lane stopped at an error at {when}: “{b.get('name')}” ({b.get('script')} {' '.join(map(str, b.get('args') or []))}) "
                            f"failed. Nothing after it runs until that step is fixed and the lane is started again.")
    # a lane that carries the word video_matte.py in its own command line without a matte of its own running holds every matte started
    # after it (video_matte.py waits for every older process with the word): kael-v3e/final-walk-fila.py --turn=...video_matte.py, 2026-12-03
    # 2:05 AM, waited for iso-34-fila.py while iso-34-fila.py's next matte waited for it (the user: "não tem nada rodando agora")
    word = [p for p in procs if p["name"].lower() == "python.exe" and p.get("start") and "video_matte.py" in (p.get("cmd") or "").lower()]
    real_m = [p for p in word if re.search(r"sprites[\\/]+video_matte\.py", p.get("cmd") or "", re.I)]
    for p in word:
        if p in real_m or any(m["ppid"] == p["pid"] for m in real_m):
            continue
        held = [m for m in real_m if (m["start"], m["pid"]) > (p["start"], p["pid"]) and m["ppid"] != p["pid"]
                and act.get(m["pid"], 0) < 0.05]
        if held:
            s = re.search(r"([\w\-]+\.py)", (p.get("cmd") or "").split(".exe", 1)[-1])
            problems.append(f"No matte can start: {s.group(1) if s else p['pid']} (started {clock(p['start'], now)}) carries the word "
                            f"video_matte.py in its command line and runs no matte, so the {len(held)} matte{'s' if len(held) != 1 else ''} "
                            f"started after it wait for it. It has to be started again without that word.")
    lock = matte_lock(procs)
    if lock:
        def who(p):
            if p.get("job") and p["job"].get("kind") == "matte":
                unit, anim = matte_names(p["job"]["out"])
                return f"{unit} {anim or ''} matte (started {clock(p['start'], now)})".replace("  ", " ")
            s = re.search(r"([\w\-]+\.py)", (p.get("cmd") or "").split(".exe", 1)[-1])
            return f"the lane {s.group(1) if s else p['pid']} (started {clock(p['start'], now)})"
        names = [who(p) for p in lock]
        chain = "; ".join(f"{a} waits for {b}" for a, b in zip(names, names[1:] + names[:1]))
        problems.append(f"No matte can start: they wait for each other ({chain}). It never ends by itself: one of them has to be ended "
                        f"and started again after the others.")
    held = cut_turn_block(procs, act)
    if held:
        def step_name(p):
            s = re.search(r"([\w\-]+-after-matte\.py)((?:\s+[\w\-]+)*)", p.get("cmd") or "", re.I)
            return f"{s.group(1)}{s.group(2)}" if s else str(p["pid"])
        since, ys = held

        def says(p):
            lg = step_log(step_name(p).split()[0], now)
            return f"its log: “{lg['text']}”" if lg else "its log says nothing"
        problems.append(f"No cut has run since {clock(since, now)}, yet {len(ys)} cut step{'s' if len(ys) != 1 else ''} "
                        f"{'wait' if len(ys) != 1 else 'waits'}: " + "; ".join(f"{step_name(y)} (started {clock(y['start'], now)}), {says(y)}"
                                                                          for y in ys) + ".")

    # the headline
    bits = []
    for c in [c for c in cards if c.get("state") != "waiting"]:    # only what works: the waiting ones are listed apart on the page
        if c["kind"] == "matte":
            b = f"{c['unit']}: {c['what'].lower()} matte, {c.get('pct', 0)}%"
            if c.get("finish"):
                b += f", done about {clock(c['finish'], now)}"
        elif c.get("short"):
            b = f"{c['unit']}: {c['short']}"
            if c.get("finish"):
                b += f", done about {clock(c['finish'], now)}"
        elif c.get("now"):
            b = f"{c['unit']}: {c['now'][:1].lower() + c['now'][1:]}"
            if c.get("total"):
                b += f" ({c.get('done', 0)} of {c['total']} {c.get('label', '')})"
            if c.get("finish"):
                b += f", done about {clock(c['finish'], now)}"
        else:
            b = f"{c['unit']}: {c['what'].lower()}"
        bits.append(b)
    # the graphics-card mattes (the user, 2026-12-10 2 PM: "preciso de informação do andamento dos mattes no mama e matanyone"):
    # VideoMaMa / MatAnyone 2, how many frames of how many and when they end
    try:
        bits[:0] = gpu_matte_bits(now)
    except Exception:  # noqa: BLE001
        pass
    # the cut hour with no cut in the line says so first (12-12 7:40 PM, "activated cutting and nothing started": all 252 waiting
    # jobs were mattes, and the headline showed a paused matte's frames as if it ran)
    if hour_now() == "cut":
        if not [c for c in cards if c.get("kind") == "cut"] and not cut_marks():
            n = sum(1 for c in cards if c.get("state") == "waiting")
            bits[:0] = [f"CUT HOUR: there is no cut in the line, nothing to start; the {n} jobs waiting are mattes and wait paused "
                        "until you switch back to the matte hour"]
    # the whole line's end, roughly (the user, 2026-12-07 8:10 PM: "aproximated time : 20 hours to finish", "no need for precision"):
    # today's pace = the jobs that ended in the last 12 hours (or since the PC started); what is in line now at that pace
    line_end = None
    try:
        # the last 12 hours, the PC going down in the middle or not (the user, 2026-12-10 1 PM: "porque tirou a previsão geral de horas
        # da fila? é a informação principal": after the 11:30 AM restart the pace counted only since the PC started, under 3 jobs, and
        # the tile went away)
        # ... and only the hours the PC was on: the time it was off (from the last line of the governor's log before each "governor
        # started" to that start) is taken off the window (12-10: off from about 3 AM to 11:30 AM)
        win = 24 * 3600
        off = 0.0
        try:
            prev_t = None
            with open(os.path.join(ROOT, "build", "heavy-turn", "governor.log"), encoding="utf-8", errors="replace") as f:
                for ln in f.readlines()[-3000:]:
                    mt = re.match(r"(\d\d/\d\d \d\d:\d\d:\d\d [AP]M)", ln)
                    if not mt:
                        continue
                    t = datetime.strptime(f"{datetime.now().year}/{mt.group(1)}", "%Y/%m/%d %I:%M:%S %p").timestamp()
                    if t > now + 86400:
                        t = datetime.strptime(f"{datetime.now().year - 1}/{mt.group(1)}", "%Y/%m/%d %I:%M:%S %p").timestamp()
                    if "governor started" in ln and prev_t is not None and t > now - win and t - prev_t > 600:
                        off += t - max(prev_t, now - win)
                    prev_t = t
        except (OSError, ValueError):
            off = 0.0
        # the jobs that ended (build/heavy-turn/ended-jobs.jsonl, written by the governor): only real work, 10 minutes or more
        # (the quick previews and tests would make the pace look ten times faster); what is in line = the live jobs of the saved line
        ended = []
        try:
            with open(_gov.ENDED, encoding="utf-8") as f:
                for ln in f:
                    try:
                        e = json.loads(ln)
                    except ValueError:
                        continue
                    if now - (e.get("ended") or 0) < win and (e.get("ended") or 0) - (e.get("started") or now) >= 600:
                        ended.append(e)
        except OSError:
            pass
        left = sum(1 for e in _gov.load_order()["jobs"] if e.get("live"))
        on = win - off
        # the work, not the count of cards (the user, 12-11: "nem fudendo que é só 7 horas para todas as unidades", "faz esse app
        # calcular melhor"): a card of 3,000 frames is not one of 140. The line's matte frames at each model's speed (line_secs
        # above), plus the waiting jobs whose size is not known at the average length of the jobs that ended
        if line_secs:
            avg = (sum((e.get("ended") or 0) - (e.get("started") or 0) for e in ended) / len(ended)) if ended else 0
            extra = (unknown + untimed) * avg
            hours = (line_secs + extra) / 3600
            line_end = {"hours": max(1, round(hours)), "at": clock(now + hours * 3600, now), "left": left,
                        "basis": f"{line_frames:,} matte frames at each model's speed"
                                 + (f" + {unknown + untimed} jobs of unknown size at {span(avg)} each (the jobs that ended)"
                                    if unknown + untimed and avg else "") + "; the cuts are not counted"}
        elif left and len(ended) >= 3 and on > 1800:
            hours = left / (len(ended) / (on / 3600))
            line_end = {"hours": max(1, round(hours)), "at": clock(now + hours * 3600, now), "left": left,
                        "basis": f"{len(ended)} jobs ended in the last {round(on / 3600)} h the PC was on"}
    except Exception:
        line_end = None
    notes = None
    try:
        st = os.stat(NOTES)
        with open(NOTES, encoding="utf-8", errors="replace") as f:
            notes = {"updated": clock(st.st_mtime, now), "text": f.read(120000)}
    except OSError:
        pass
    return {
        "now": clock(now, now), "nowFull": datetime.fromtimestamp(now).strftime("%I:%M:%S %p").lstrip("0"), "ts": now,
        "headline": bits, "jobs": cards, "queues": queues, "saved": saved, "notes": notes, "page": page_version(), "problems": problems,
        "line": line, "turns": turns, "mode": _gov.mode(),
        "cutsReady": cuts_ready([e["key"] for e in (gst.get("jobs") or [])] +
                                [p.get("cmd") or "" for p in procs if "video-cut" in (p.get("cmd") or "").replace("\\", "/")], now),
        "lostJobs": lost_jobs, "lineEnd": line_end, "readyToCook": ready_cook(procs, now, cards),
        "laneNotes": [f"{q['name']}: {q['note']}" for q in queues if q.get("note") and q["state"] != "working"],
        "unreadable": len(unreadable), "source": source, "boot": clock(boot, now) if boot else None,
        "counts": {"working": sum(1 for c in cards if c.get("state") != "waiting"),
                   "waitingJobs": sum(1 for c in cards if c.get("state") == "waiting"), "queues": len(queues), "waiting": sum(1 for q in queues if q["state"] == "waiting"),
                   "idle": sum(1 for q in queues if q["state"] == "idle"),
                   "inline": saved["counts"]["inline"], "saved": saved["total"]},
    }


# ------------------------------------------------------------------------------------------------------------------- the server
_lock = threading.Lock()
_last = {"t": 0.0, "body": b""}


def status_body():
    with _lock:
        if time.time() - _last["t"] >= SNAPSHOT_EVERY or not _last["body"]:
            try:
                data = snapshot()
            except Exception as e:                            # the page shows it; the server keeps running
                traceback.print_exc()
                data = {"error": f"{type(e).__name__}: {e}", "now": clock(time.time(), time.time())}
            _last["body"] = json.dumps(data, ensure_ascii=False).encode("utf-8")
            _last["t"] = time.time()
        return _last["body"]


class Handler(BaseHTTPRequestHandler):
    def _send(self, code, body, ctype):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path in ("/", "/index.html"):
            try:
                with open(os.path.join(HERE, "index.html"), "rb") as f:
                    body = f.read()
            except OSError:
                body = b"index.html is missing"
            self._send(200, body, "text/html; charset=utf-8")
        elif path == "/api/frames":
            self._send(200, json.dumps(frame_readings(_frame_sources)).encode(), "application/json; charset=utf-8")
        elif path == "/api/status":
            self._send(200, status_body(), "application/json; charset=utf-8")
        else:
            self._send(404, b"not found", "text/plain; charset=utf-8")

    do_HEAD = do_GET

    def do_POST(self):
        """The user's own hand on the line (2026-12-05: "EU ESCOLHO A FILA E A ORDEM E A PRIORIDADE EU QUERO MUDAR A FILA MANUALMENTE"):
        /api/move {lane, key, how: top|up|down|bottom}; /api/relaunch-lost starts the jobs the PC lost, in order. Only from this PC."""
        if self.client_address[0] not in ("127.0.0.1", "::1"):
            return self._send(403, b"only from this PC", "text/plain; charset=utf-8")
        path = self.path.split("?", 1)[0]
        try:
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}")
            if path == "/api/move" and "shown" in body:     # a card dragged: the line becomes what the page shows, in one write
                out = {"order": _gov.set_order(body["shown"], body.get("keys") or [])}
                # the next reading has his new order at once, never one made before the drag ("fica voltando os cards pra baixo")
                gs = _gov.state()
                gs["jobpos"] = {k: n for n, k in enumerate(out["order"])}
                _last["t"] = 0
            elif path == "/api/move":
                out = {"order": _gov.move(body["lane"], body["key"], body["how"])}
            elif path == "/api/remove":     # the card's Apagar: its job stops (every process of it) and leaves the line
                out = {"order": _gov.remove(body.get("keys") or [])}
            elif path == "/api/hold":
                out = {"held": _gov.hold(body["key"], bool(body.get("on")))}
            elif path == "/api/play":       # run now: released, first in the line, the turn at once (with the jobs it waits for)
                out = {"order": _gov.go_now(play_chain(body.get("keys") or []))}
            elif path == "/api/cook":       # the Cook button: everything ready to cook, in one cook (build/video-cut/cook-button.py)
                # only his click on the page cooks (the user, 2026-12-10 11:4x AM: "it shouldnt cook automatic now we have two cooks at
                # the same time"): a browser's fetch from the page carries the page's own Origin; an agent's curl or script does not
                src = self.headers.get("Origin") or self.headers.get("Referer") or ""
                if not re.match(r"https?://(localhost|127\.0\.0\.1):8737(/|$)", src) or self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
                    _gov.log(f"a cook asked from outside the page was refused (Origin {src or 'none'}, {self.headers.get('User-Agent') or 'no agent'})")
                    out = {"started": False, "why": "only the Cook button on this page cooks"}
                else:
                    _gov.log(f"Cook pressed on the page ({(self.headers.get('User-Agent') or '')[:60]})")
                    out = start_cook()
            elif path == "/api/mode":       # the hour button (matte hour / cut hour): only his click on the page switches it
                src = self.headers.get("Origin") or self.headers.get("Referer") or ""
                if not re.match(r"https?://(localhost|127\.0\.0\.1):8737(/|$)", src) or self.headers.get("Sec-Fetch-Site", "same-origin") != "same-origin":
                    out = {"mode": _gov.mode(), "why": "only the button on this page switches the hour"}
                else:
                    out = {"mode": _gov.set_mode(str(body.get("mode") or ""))}
            elif path == "/api/relaunch-lost":
                out = {"started": _gov.relaunch_lost()}
            else:
                return self._send(404, b"not found", "text/plain; charset=utf-8")
            _last["t"] = 0
            self._send(200, json.dumps(out, ensure_ascii=False).encode("utf-8"), "application/json; charset=utf-8")
        except Exception as e:
            self._send(400, f"{type(e).__name__}: {e}".encode("utf-8"), "text/plain; charset=utf-8")

    def log_message(self, *a):
        pass


class Server(ThreadingHTTPServer):
    """One reader per port: on Windows a reused address would let a second copy share the port, so the port is held exclusively."""
    allow_reuse_address = False
    daemon_threads = True

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


def recorder():
    """Keeps the saved list up to date while the reader runs, whether or not a page is open."""
    while True:
        try:
            status_body()
        except Exception:
            traceback.print_exc()
        time.sleep(RECORD_EVERY)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8737)
    ap.add_argument("--once", action="store_true")
    ap.add_argument("--open", action="store_true", help="open the page in the default browser")
    ap.add_argument("--saved-list", help="the saved list's file (build/status-app/saved-list.json unless another is named)")
    a = ap.parse_args()
    if a.saved_list:
        _book["path"] = os.path.abspath(a.saved_list)
    if a.once:
        sys.stdout.reconfigure(encoding="utf-8")
        print(json.dumps(snapshot(), ensure_ascii=False, indent=1))
        return
    url = f"http://127.0.0.1:{a.port}/"
    try:
        srv = Server(("127.0.0.1", a.port), Handler)
    except OSError:
        if a.open:                 # the reader already runs (STATUS.bat clicked again, or the app's own preview): only show the page
            open_app(url)
            return
        raise
    print(f"status page on {url} (it starts, stops or changes no job; it saves only its own list, {_book['path']})", flush=True)
    # one processor reading before the first page: without it the first page after a start showed every waiting job as working
    try:
        busy_now(list_processes(), time.time())
        time.sleep(5.5)
    except Exception:
        traceback.print_exc()
    threading.Thread(target=recorder, daemon=True).start()
    # the app holds the line itself (governor.py; the user, 2026-12-05: "the app has to control the flow and stop them from crowding
    # it", "most agents dont read anything"): one matte and one cut at a time, a run outside the line paused until its turn
    _gov.start(list_processes, pending_fn=pending_mattes)
    if a.open:
        threading.Timer(0.3, open_app, args=(url,)).start()
    srv.serve_forever()


if __name__ == "__main__":
    main()
