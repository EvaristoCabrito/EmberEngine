"""The status app OWNS the line (the user, 2026-12-05: "the app has to control the flow and stop them from crowding it", "most agents
dont read anything", "and even if you ask they forget", "um matte e um cut sempre, nunca diferente", "EU ESCOLHO A FILA E A ORDEM E A
PRIORIDADE EU QUERO MUDAR A FILA MANUALMENTE QUANDO E COMO EU BEM ENTENDER", "salva tudo de verdade sem você precisar ficar escaneando
por coisas perdidas").

Two lines, ONE run each at a time: the matte line (every model run: video_matte, hair_hr_matte, hr_matte, vit_matte) and the cut line
(video_sprite). Every 2 s:

1. Every heavy run on the PC is in a line: one that took its place itself (tools/scripts/sprites/heavy_turn.py, its mark in
   build/heavy-turn/<pid>.json) or one the app found outside the line (any of those scripts, or any other python using 4+ cores for
   15 s): the app writes its mark.
2. THE ORDER IS THE USER'S: build/heavy-turn/order.json, one list per line, changed by the buttons on the page (top, up, down,
   bottom). A run new to the line goes to the end. The order is kept by the run's name ("matte UndeadHuntsmanWalkright.mp4"), so a
   job relaunched after a crash keeps its place.
3. The first of each line is ITS TURN (build/heavy-turn/turn.json, which heavy_turn.enter obeys). Every other run of the line that is
   working is PAUSED (NtSuspendProcess: nothing is killed, nothing is lost) and resumed when its turn comes. Strictly in order:
   nobody is passed over ("FILA É FILA"); the page says when the first does nothing, and the user moves it. Nothing new starts while
   Cooker.exe runs.
4. EVERY JOB IS SAVED: build/heavy-turn/jobs.json, every queue script running (its command line, when it started, the order it came
   in). A job that ends while the PC runs leaves the list; a job the PC lost (a shutdown, a crash) stays, marked lost, and the page
   offers to start the lost ones again in their order, each one's waits pointed at the new copies.
Its log: build/heavy-turn/governor.log.
"""
import ctypes
import json
import os
import re
import shutil
import subprocess
import threading
import time
from ctypes import wintypes

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
DIR = os.path.join(ROOT, "build", "heavy-turn")
LOG = os.path.join(DIR, "governor.log")
ORDER = os.path.join(DIR, "order.json")
TURN = os.path.join(DIR, "turn.json")
JOBS = os.path.join(DIR, "jobs.json")
PLAYED = os.path.join(DIR, "played.json")         # the runs the user started with play, per line (survive an app restart)
STARTED = os.path.join(DIR, "started-jobs.json")  # jobs that started: each finishes before a job that has not (never half done)
PIDKEYS = os.path.join(DIR, "pid-keys.json")       # each run's last name in the line: a new name takes the old one's place
ENDED = os.path.join(DIR, "ended-jobs.jsonl")     # every job that ended: its command, start and end (the line's rough end time)
# MateforU's runs too (12-13: fase1-v5 was started with --sem-fila, ran hidden from the app, and was lost at 3:08 PM): a run of it
# outside the line is caught and put in his line like any matte
HEAVY = re.compile(r"sprites[\\/]+(video_matte|video_sprite|hair_hr_matte|hr_matte|vit_matte)\.py|Matefor?U[\\/]+rodar_[\w-]+\.py", re.I)
JOB = re.compile(r"build[\\/]+video-cut[\\/]+\S+\.py", re.I)
# what is SAVED to start again after the PC goes down: any script under build\ (not only video-cut: the Deep Mist ground build in
# build\ground was lost on 12-10 and nothing showed it), and a matte or cut started on its own, outside any script (the user, 2026-12-10
# noon: "precisamos que tudo fique salvo em algum arquivo sem se perder, eu devo poder desligar e ligar quando quiser, só perdendo o
# frame em andamento")
# every MateforU script too (12-15: the 10 Vespera mattes of MateforU\cpu_receita.py were never saved, the PC restarted at 3:07 PM and they
# left the app without a trace: "cade o resto da fila", "para que serve esse app se ele perde tudo toda vez")
SAVE = re.compile(r"build[\\/]+\S+\.py|Matefor?U[\\/]+[\w-]+\.py", re.I)
GONE_KEEP = 1200     # s: a job that ended with an error stays saved this long; if the PC goes down meanwhile, it was lost, not ended
RETRY_AFTER = 60     # s: a job that ended with an error starts again this long after (never gives up)
REMOVED = os.path.join(DIR, "removed.json")     # the cards he erased (kept across app restarts): never started again
BOOT_SEEN = os.path.join(DIR, "boot-seen.json")  # when this PC session started, as the app last saw it (a new one = the PC restarted)
try:
    _REMOVED = set(json.load(open(REMOVED, encoding="utf-8")))
except (OSError, ValueError, TypeError):
    _REMOVED = set()
NEVER = re.compile(r"status-app|blender|claude|pip |ensurepip", re.I)
HOT_CORES, HOT_SECONDS, IDLE_HEAD, RETRY = 4.0, 15, 180, 600
LANES = ("matte", "cut")

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenProcess.restype = wintypes.HANDLE
_k32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]
_nt = ctypes.WinDLL("ntdll")
_lock = threading.Lock()


def log(s):
    os.makedirs(DIR, exist_ok=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"{time.strftime('%m/%d %I:%M:%S %p')} {s}\n")


def _read(path, default):
    # the PC switched itself off at 3:37 AM, 2026-12-07, while jobs.json was being written: it came back empty and every saved job
    # was gone. A file that does not read falls back to its last good copy (.bak) before the default.
    for p in (path, path + ".bak"):
        try:
            with open(p, encoding="utf-8") as f:
                return json.load(f)
        except (OSError, ValueError):
            pass
    return default


def _write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=1, ensure_ascii=False)
        f.flush()
        os.fsync(f.fileno())        # on the disk before the swap, so a sudden power-off leaves the old file or the new one, never an empty one
    try:
        if path not in (JOBS, ORDER):
            raise OSError("no copy kept")      # only the saved jobs and his order get a .bak (a run's mark file comes and goes)
        with open(path, encoding="utf-8") as f:
            json.load(f)
        shutil.copyfile(path, path + ".bak")   # the last good copy (copied: the file itself never goes missing for a reader)
    except (OSError, ValueError):
        pass
    # a reader holding the file for a moment (the page, another agent) gives "Acesso negado" on Windows: tried again, not an error
    # (the user, 2026-12-09 9:38 PM: "seu app não está iniciando e nem acompanhando a cozinha")
    for n in range(20):
        try:
            os.replace(tmp, path)
            return
        except PermissionError:
            if n == 19:
                raise
            time.sleep(0.1)


def _times(pid):
    """(creation FILETIME int, processor seconds) or (None, None)."""
    h = _k32.OpenProcess(0x1000, False, int(pid))
    if not h:
        return None, None
    try:
        c, e, k, u = (wintypes.FILETIME() for _ in range(4))
        if not _k32.GetProcessTimes(h, ctypes.byref(c), ctypes.byref(e), ctypes.byref(k), ctypes.byref(u)):
            return None, None
        ft = lambda t: (t.dwHighDateTime << 32) | t.dwLowDateTime
        return ft(c), (ft(k) + ft(u)) / 1e7
    finally:
        _k32.CloseHandle(h)


def _pause(pids, on):
    """Windows counts pauses: a run paused by the line and again by the page's pause needed two resumes, so one play left it
    standing still (the user, 2026-12-07 10:05 AM: "clicando play e nada acontecer"; the Voss HR sat with all 47 threads
    suspended). A resume now lets go of every pause it has; the line's own waits are kept by the callers (pausedpids)."""
    for pid in pids:
        h = _k32.OpenProcess(0x0800, False, int(pid))   # PROCESS_SUSPEND_RESUME
        if h:
            try:
                if on:
                    _nt.NtSuspendProcess(h)
                else:
                    for _ in range(16):                 # a resume on a running process changes nothing
                        _nt.NtResumeProcess(h)
            finally:
                _k32.CloseHandle(h)


_held = {}      # pid -> a handle kept open on each saved job, so its exit code can still be read after it ends


def _hold_handle(pid):
    if pid not in _held:
        h = _k32.OpenProcess(0x1000 | 0x00100000, False, int(pid))   # PROCESS_QUERY_LIMITED_INFORMATION | SYNCHRONIZE
        if h:
            _held[pid] = h


def _exit_code(pid):
    """The exit code of a saved job that ended (None when the governor had no handle on it, e.g. it ended before the app started)."""
    h = _held.pop(pid, None)
    if not h:
        return None
    try:
        code = wintypes.DWORD()
        return code.value if _k32.GetExitCodeProcess(h, ctypes.byref(code)) and code.value != 259 else None
    finally:
        _k32.CloseHandle(h)


def _boot():
    ctypes.windll.kernel32.GetTickCount64.restype = ctypes.c_ulonglong
    return time.time() - ctypes.windll.kernel32.GetTickCount64() / 1000.0


def kind_of(what):
    return "cut" if str(what).startswith("cut ") else "matte"


def _short(cmd):
    m = HEAVY.search(cmd or "")
    tail = (cmd or "")[m.end():].strip() if m else (cmd or "")[-120:]
    head = "cut" if m and m.group(1).lower() == "video_sprite" else (m.group(1) if m else "python")
    return f"{head} {tail}"[:160]


def key_of(m):
    return str(m.get("what") or m.get("pid"))


# what makes a script heavy (a matte, a cut, 3D, a build, a cook, a model on the CPU or the card); a script with none of these in its own
# text only changes data / the roster and runs at once, never held (the user, 2026-12-15: "esse tipo de script não tem que pedir
# permissão nem esperar fila, tem que rodar na hora")
_HEAVY_TEXT = re.compile(r"video_matte|video_sprite|hair_hr_matte|hr_matte|vit_matte|heavy_turn|Matefor?U|rodar_|cpu_receita|triposr|"
                         r"matanyone|videomama|sam2|rembg|onnx|torch|build\.bat|cmake|ffmpeg|cook|\.ps1|after-matte", re.I)
_light_cache = {}


# THE LINE IS ONLY MATTE, CUT AND COOK (the user, 2026-12-15: "ele só controla MATTE CUT AND COOK todo os resto funciona normalmente sem
# fila sem esperar sem travar"): a script is held for his start only when its own text mattes or cuts; renders, 3D, ForgeForU, ground
# builds, roster / data scripts run at once
_LINE_TEXT = re.compile(r"video_matte|video_sprite|hair_hr_matte|hr_matte|vit_matte|Matefor?U|rodar_|cpu_receita|matanyone|videomama|"
                        r"sam2|rembg|birefnet|after-matte|cook-button", re.I)
_LINE_WHAT = re.compile(r"^\s*(run:\s*)?(matte|cut|cook|corte|cortar|recorte|teste)\b|matanyone|videomama|\bmama\b|sam2|rembg|birefnet|"
                        r"mateforu|video_matte|video_sprite|cpu_receita", re.I)


def _line_job(key):
    """True for a matte, a cut or a cook (held until his start); everything else runs free."""
    key = str(key or "")
    if key.startswith("run: "):
        return bool(_LINE_WHAT.search(key))
    if HEAVY.search(key) or _LINE_WHAT.search(key):
        return True
    paths = [m.group(0) for m in re.finditer(r"[A-Za-z]:[\\/][^\s\"']*?\.py|build[\\/]+\S+?\.py", key)]
    for p in paths:
        full = p if os.path.isabs(p) else os.path.join(ROOT, p)
        try:
            if _LINE_TEXT.search(open(full, encoding="utf-8", errors="replace").read()):
                return True
        except OSError:
            pass
    return False


def _light_script(cmd):
    """True when every script the command names (build\\...py) is light: none of _HEAVY_TEXT in its text. Unknown = not light."""
    paths = [m.group(0) for m in re.finditer(r"[A-Za-z]:[\\/][^\s\"']*?build[\\/]+\S+?\.py|build[\\/]+\S+?\.py", cmd or "")]
    if not paths:
        return False
    for p in paths:
        full = p if os.path.isabs(p) else os.path.join(ROOT, p)
        try:
            st = os.stat(full)
        except OSError:
            return False
        hit = _light_cache.get(full)
        if not hit or hit[0] != st.st_mtime:
            try:
                text = open(full, encoding="utf-8", errors="replace").read()
            except OSError:
                return False
            hit = (st.st_mtime, not _HEAVY_TEXT.search(text))
            _light_cache[full] = hit
        if not hit[1]:
            return False
    return True


# ---- the user's order (the page's buttons) ----

def load_order():
    """{"jobs": [...], "matte": [...], "cut": [...], "held": [keys]}: "jobs" is THE line (the user, 12:25 PM: "eu quero controle total
    de toda a fila"): every job in his order; each matte and cut takes its turn by its job's place."""
    o = _read(ORDER, {})
    out = {lane: [e for e in o.get(lane, []) if isinstance(e, dict) and e.get("key")] for lane in LANES + ("jobs",)}
    # a job's key is its command line without the blanks at its ends: the same script started again by a queue (PowerShell's `&`
    # writes no trailing blank) keeps its place in his line, not a new one at the end (the user, 2026-12-09 1:3x AM: "quero mandar o
    # vossex para o topo de fila mas ele está travado como último": vossex-next.ps1's vossex.py would have come in last)
    seen = set()
    jobs = []
    for e in out["jobs"]:
        e["key"] = str(e["key"]).strip()
        if e["key"] not in seen:
            seen.add(e["key"])
            jobs.append(e)
    out["jobs"] = jobs
    out["held"] = [k.strip() for k in o.get("held", []) if isinstance(k, str)]
    return out


MODE = os.path.join(DIR, "mode.json")
BESIDE = os.path.join(DIR, "beside.json")   # words of runs he wants all at once (12-11 5:45 PM: the wolves)
AT_ONCE = os.path.join(DIR, "at-once.json")  # how many runs of a line at once (12-11 6:10 PM: {"cut": 3})


def mode():
    """THE HOUR: matte or cut (the user, 2026-12-10 4:40 PM: "separar a hora de cortar da hora dos mattes, porque eu vou precisar da
    placa de video para testar o jogo, então vai revezar"; "logicamente não vai interromper nenhum processo, o matting em andamento vai
    terminar o clipe"). Matte hour: mattes on the graphics card, no new cut starts. Cut hour: no new matte clip starts (the card is
    free for the game), the cuts run on the processor. What already runs finishes its clip / its cut."""
    m = (_read(MODE, {}) or {}).get("mode")
    return m if m in ("matte", "cut") else "matte"


def set_mode(m):
    if m not in ("matte", "cut"):
        raise ValueError("mode is matte or cut")
    if m != mode():
        _write(MODE, {"mode": m, "at": time.time()})
        log(f"the user switched to the {m.upper()} HOUR: " + ("mattes on the graphics card; no new cut starts, the running cut ends" if
                                                               m == "matte" else
                                                               "no new matte clip starts (the card frees for the game when the "
                                                               "running clip ends); the cuts run on the processor"))
    return mode()


def hold(key, on):
    """The page's Hold / Release: a held job is paused whole (every process of it) until he releases it."""
    with _lock:
        o = load_order()
        held = [k for k in o["held"] if k != key] + ([key] if on else [])
        o["held"] = held
        _write(ORDER, o)
        log(f"the user {'held' if on else 'released'} '{key}'")
        if _g is not None:
            _g.apply_hold(key, on)      # at once, not on the next round (the user, 2026-12-07: "não tão travados")
        return held


def remove(keys):
    """The card's Apagar (the user, 2026-12-11: "eu preciso poder apagar coisa", "por isso eu preciso organizar os cards"): the job
    stops, every process of it (the whole tree), its marks in the line go, and its card leaves the line (its place, its hold). Nothing
    on disk is erased."""
    keys = [k for k in keys if isinstance(k, str)]
    pids = [p for p, k in (_g.state.get("jobpids", {}).items() if _g is not None else []) if k in keys]
    # the saved job ABOVE the run goes too (12-13 4:40 PM: MateforU's card was erased, its run stopped, and 1 min later "try again"
    # started its cmd wrapper's saved job again: an erased card came back by itself)
    try:
        by = {p["pid"]: p for p in (_g.list_processes() if _g is not None else [])}
        up = set()
        for p in pids:
            x = by.get(int(p), {}).get("ppid")
            while x in by and x not in up and len(up) < 64:
                up.add(x)
                x = by[x].get("ppid")
        with _lock:
            jobs = _read(JOBS, {})
            for k, j in list(jobs.items()):
                if int(k) in up or int(k) in {int(p) for p in pids} or (j.get("cmd") or "") in keys:
                    _REMOVED.update([j.get("cmd") or "", int(k)])
                    jobs.pop(k)
                    if int(k) not in {int(p) for p in pids}:
                        pids.append(int(k))
            _write(JOBS, jobs)
    except Exception as e:  # noqa: BLE001
        log(f"remove: could not read the saved job above the run: {e!r}")
    _REMOVED.update(keys)
    _REMOVED.update(int(p) for p in pids if str(p).isdigit())
    _write(REMOVED, sorted(_REMOVED, key=str))
    for p in pids:
        try:
            subprocess.run(["taskkill", "/PID", str(p), "/T", "/F"], capture_output=True, timeout=20)
        except (OSError, subprocess.SubprocessError):
            pass
        try:
            os.remove(os.path.join(DIR, f"{p}.json"))
        except OSError:
            pass
    with _lock:
        o = load_order()
        o["jobs"] = [e for e in o["jobs"] if e["key"] not in keys]
        o["held"] = [k for k in o["held"] if k not in keys]
        _write(ORDER, o)
        log(f"the user removed {len(keys)} card(s) ({len(pids)} processes stopped): {[k[-60:] for k in keys]}")
        return [e["key"] for e in o["jobs"]]


def go_now(keys):
    """The page's play (the user, 2026-12-07 10:00 AM: "clicando play e nada acontecer"): the job runs NOW: released, put first in
    the line, and in each line where it has a run that run takes the turn at once; the run that had it waits, paused where it is
    (nothing lost), and takes the turn back after it. The other line keeps running."""
    keys = [k for k in keys if isinstance(k, str)]
    with _lock:
        o = load_order()
        o["held"] = [k for k in o["held"] if k not in keys]
        mine = [e for k in keys for e in o["jobs"] if e["key"] == k]
        o["jobs"] = mine + [e for e in o["jobs"] if e["key"] not in keys]
        _write(ORDER, o)
        log(f"the user pressed play: runs now, first in the line: {[k[-60:] for k in keys]}")
        if _g is not None:
            for k in keys:
                _g.apply_hold(k, False)
            _g.now = {"keys": set(keys), "at": time.time(), "lanes": set()}
        return [e["key"] for e in o["jobs"]]


def set_order(shown, moved=()):
    """A card dragged in the line (the user, 12-07 2:43 PM: "essa fila fica bugando toda vez mudo alguma ordem"): the line is now
    exactly what he sees after the drop. Before, the card was placed next to one script of the target card, but a card is a
    character's whole job with its scripts scattered in the line, and the working cards always show on top whatever their place,
    so the dropped card landed elsewhere and jumped on the next redraw. shown = every card's scripts, top to bottom, as the page
    shows them; the scripts not on the page (ended, dead) keep their old order after them."""
    shown = [k for k in shown if isinstance(k, str)]
    with _lock:
        o = load_order()
        by = {e["key"]: e for e in o["jobs"]}
        seen = set()
        first = []
        for k in shown:
            if k in by and k not in seen:
                first.append(by[k])
                seen.add(k)
        if not first:
            return [e["key"] for e in o["jobs"]]
        o["jobs"] = first + [e for e in o["jobs"] if e["key"] not in seen]
        _write(ORDER, o)
        log(f"the user moved {[k[-50:] for k in moved]}: the line is now as the page shows it ({len(first)} scripts)")
        return [e["key"] for e in o["jobs"]]


def move(lane, key, how):
    """The page's buttons: top / up / down / bottom. Returns the new order of that line (keys).
    The line is o["jobs"] (one line of scripts since 12-07); this moved the old per-lane list o[lane] that nothing reads, so every
    "move it up" from an agent did nothing (the user, 12-13: "o APP NUNCA ME OBEDECE"; the Lurking Horror stayed last on 12-12)."""
    lane = "jobs"
    with _lock:
        o = load_order()
        line = o.get(lane, [])
        i = next((n for n, e in enumerate(line) if e["key"] == key), None)
        if i is None:
            return [e["key"] for e in line]
        e = line.pop(i)
        live = [n for n, x in enumerate(line) if x.get("live")]
        if how.startswith("before:") or how.startswith("after:"):   # dragged onto another card: right before / after it
            ref = how.split(":", 1)[1]
            r = next((n for n, x in enumerate(line) if x["key"] == ref), None)
            j = len(line) if r is None else r + (1 if how.startswith("after:") else 0)
        elif how == "top":
            j = 0
        elif how == "bottom":
            j = len(line)
        elif how == "up":   # above the live one just before it (dead keys in between are skipped)
            before = [n for n in live if n < i]
            j = before[-1] if before else 0
        else:               # down: below the live one just after it
            after = [n for n in live if n >= i]
            j = after[0] + 1 if after else len(line)
        line.insert(j, e)
        o[lane] = line
        _write(ORDER, o)
        log(f"the user moved {lane} '{key}' {how}: now {[x['key'][:40] for x in line if x.get('live')]}")
        return [x["key"] for x in line]


_gpu = {"t": 0.0, "pids": set()}


_gmem = {"t": 0.0, "by": {}}


def gpu_mem():
    """{pid: bytes of the graphics card's own memory it holds now} (Windows' GPU counters), read at most every 10 s."""
    if time.time() - _gmem["t"] < 10:
        return _gmem["by"]
    by = {}
    try:
        q = ("(Get-Counter '\\GPU Process Memory(*)\\Dedicated Usage' -ErrorAction SilentlyContinue).CounterSamples | "
             "? { $_.CookedValue -gt 268435456 } | % { $_.InstanceName + '=' + [int64]$_.CookedValue }")
        out = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", q], capture_output=True, text=True,
                             timeout=20, creationflags=0x08000000).stdout
        for m in re.finditer(r"pid_(\d+)_\S*=(\d+)", out):
            by[int(m.group(1))] = by.get(int(m.group(1)), 0) + int(m.group(2))
    except (OSError, subprocess.SubprocessError, ValueError):
        by = _gmem["by"]
    _gmem["t"], _gmem["by"] = time.time(), by
    return by


def gpu_pids():
    """The processes using the graphics card now (nvidia-smi), read at most every 6 s."""
    if time.time() - _gpu["t"] < 6:
        return _gpu["pids"]
    pids = set()
    try:
        out = subprocess.run(["nvidia-smi", "--query-compute-apps=pid", "--format=csv,noheader"], capture_output=True, text=True,
                             timeout=10, creationflags=0x08000000).stdout
        pids = {int(x) for x in re.findall(r"\d+", out)}
    except (OSError, subprocess.SubprocessError, ValueError):
        pids = _gpu["pids"]
    _gpu["t"], _gpu["pids"] = time.time(), pids
    return pids


# ---- the saved jobs (survive a crash) ----

def relaunch_lost():
    """Start every job the PC lost again, in the order they came in, hidden; a job's pid arguments (the job it waits for) point at the
    new copy of that job. Returns the lines it started."""
    with _lock:
        jobs = _read(JOBS, {})
        lost = sorted([j for j in jobs.values() if j.get("lost")], key=lambda j: (j.get("started") or 0, j.get("pid") or 0))
        new_pid, out = {}, []
        for j in lost:
            cmd = j["cmd"]
            for old, new in new_pid.items():
                cmd = re.sub(rf"(?<!\d){old}(?!\d)", str(new), cmd)
            p = subprocess.Popen(cmd, cwd=ROOT, creationflags=0x08000000 | 0x00000200, close_fds=True)
            new_pid[j["pid"]] = p.pid
            jobs.pop(str(j["pid"]), None)
            out.append(f"{p.pid}: {cmd}")
            log(f"relaunched lost job (was pid {j['pid']}): pid {p.pid} {cmd}")
            time.sleep(1.5)
        _write(JOBS, jobs)
        return out


class Governor:
    def __init__(self, list_processes):
        self.list_processes = list_processes
        self.cpu = {}       # pid -> [(when, processor seconds), ...]
        self.idle = {}      # pid -> since when the first of the line did nothing
        # line -> the pid that has the turn (keeps it until it ends). Read back from turn.json at start: a restart of the app gave
        # the cut turn to Salazar while Vespera's cut still worked through its child (two cuts at once, 12:33 PM, the user: "TEM 3
        # TRABALHOS RODANDO")
        t = _read(TURN, {})
        self.current = {lane: t.get(lane) for lane in LANES} if isinstance(t, dict) and time.time() - (t.get("at") or 0) < 300 else {}
        self.blocked = {}   # line -> {pid: since}: had the turn, did nothing (its own script waits inside); keeps its place
        self.held_now = {}  # job key -> True while the app keeps it paused for the user
        self.pending_fn = None   # the server's pending_mattes(script) -> {"videos": n, ...}
        self.pend = {}           # job key -> (when read, videos still to matte)
        self.why_waits = {}      # pid -> the job ahead it waits for (logged once)
        self.now = None          # the page's play: {"keys", "at", "lanes" where it already took the turn}
        # lane -> pid of the run the user started with play: it keeps the turn (even beside a cook) until it ends; kept on disk, so a
        # restart of the app never forgets his play (the user, 2026-12-07 10:13 PM: a restart gave the turn back to the cook)
        self.played = {k: int(v) for k, v in (_read(PLAYED, {}) or {}).items() if str(v).isdigit()}
        # EVERY RUN HE PLAYS RUNS, TOGETHER (the user, 2026-12-10 3:50 PM: "EU TO FALANDO PARA RODAR AS DUAS MERDA AO MESMO TEMPO E
        # ELA SE RECUSA"; "PARA QUE SERVE UM APP QUE NAO ME OBEDECE"): a new play never pauses the run he played before; both keep the
        # turn (turn.json "<lane>Also") until each ends
        self.closed_said = {}
        # the jobs that started (kept on disk, a restart never forgets them): each goes to its end before a job that has not started
        self.started = [k for k in (_read(STARTED, []) or []) if isinstance(k, str)]
        self.second = {}         # the second cut of the cut hour, per lane
        self.finishing = set()   # pids let go to finish the matte they hold the graphics card for (never paused again)
        self.also = {k: [int(p) for p in v] for k, v in (_read(PLAYED + ".also", {}) or {}).items() if isinstance(v, list)}
        for lane, pid in self.played.items():
            self.current[lane] = pid
        self.state = {"turns": [], "lost": []}

    def apply_hold(self, key, on):
        """Pause / resume a job's processes right when he clicks (the round every 2 s does the same if this missed any). A release
        resumes only what the line itself had not paused (a run waiting its turn stays paused until its turn)."""
        pids = [p for p, k in self.state.get("jobpids", {}).items() if k == key]
        if not pids:
            return
        if on:
            _pause(pids, True)
            self.held_now[key] = True
            log(f"held by the user (on the click): {key}")
        else:
            keep = self.state.get("pausedpids", set())
            _pause([p for p in pids if p not in keep], False)
            self.held_now.pop(key, None)
            log(f"released by the user (on the click): {key}")

    def pending(self, key):
        """Mattes a job still has to do (the server's pending_mattes on its script), read again at most once a minute."""
        if not self.pending_fn:
            return 0
        t, n = self.pend.get(key, (0, 0))
        if time.time() - t < 60:
            return n
        m = re.search(r"[A-Za-z]:\\[^\s\"]+?\.py", key)
        try:
            n = (self.pending_fn(m.group(0)) or {}).get("videos", 0) if m else 0
        except Exception:
            n = 0
        self.pend[key] = (time.time(), n)
        return n

    def matte_job_ahead(self, m, jpos, held, live_keys, line):
        """The first live job ahead of this run's job in the user's order that still has mattes to do and no run in the line."""
        mine = jpos.get(m.get("_jobkey"), 1e9)
        in_line = {x.get("_jobkey") for x in line}
        for k in sorted([k for k in live_keys if jpos.get(k, 1e9) < mine and k not in held and k not in in_line],
                        key=lambda k: jpos[k]):
            if self.pending(k) > 0:
                return k
        return None

    def marks(self):
        out = []
        try:
            names = os.listdir(DIR)
        except OSError:
            return out
        for n in names:
            if not re.fullmatch(r"\d+\.json", n):
                continue
            p = os.path.join(DIR, n)
            m = _read(p, None)
            if not isinstance(m, dict):
                continue
            if _times(m.get("pid") or 0)[0] != m.get("created"):
                if m.get("governor"):
                    try:
                        os.remove(p)
                    except OSError:
                        pass
                continue
            m["_path"] = p
            out.append(m)
        return out

    def save(self, m):
        _write(m.get("_path") or os.path.join(DIR, f"{m['pid']}.json"), {k: v for k, v in m.items() if not k.startswith("_")})

    def step(self):
        procs = self.list_processes()
        now = time.time()
        by = {p["pid"]: p for p in procs}
        kids = {}

        def _real_parent(p):
            # a parent id reused by a newer process is no parent (12-13: a conhost.exe took a dead launcher's pid and 237 jobs hung under it)
            q = by.get(p.get("ppid"))
            return bool(q) and not (p.get("start") and q.get("start") and q["start"] > p["start"] + 1)
        for p in procs:
            if _real_parent(p):
                kids.setdefault(p["ppid"], []).append(p["pid"])

        def tree(pid):
            out, todo = [], [pid]
            while todo:
                x = todo.pop()
                if x in out:
                    continue
                out.append(x)
                todo += kids.get(x, [])
            return out

        def ancestors(pid):
            out, cur = [], by.get(pid)
            while cur and _real_parent(cur) and cur["ppid"] not in out and len(out) < 8:
                out.append(cur["ppid"])
                cur = by.get(cur["ppid"])
            return out

        def cores(pids):
            busy = 0.0
            for x in pids:
                h = [s for s in self.cpu.get(x, []) if now - s[0] <= 12]
                if len(h) >= 2 and h[-1][0] > h[0][0]:
                    busy += (h[-1][1] - h[0][1]) / (h[-1][0] - h[0][0])
            return busy

        # python.exe AND pythonw.exe (the user, 12-13: "nao foi falta de eu pedir para os trabalhos nunca se perderem ao reiniciar"): the
        # 120 MC body cards and the zombie dog ran under pythonw.exe, were never saved, and were all lost when the PC restarted
        py = [p for p in procs if p["name"].lower() in ("python.exe", "pythonw.exe") and p.get("cmd") and not NEVER.search(p["cmd"])]
        for p in py:
            if p.get("cpu") is not None:
                h = self.cpu.setdefault(p["pid"], [])
                h.append((now, p["cpu"]))
                del h[:-10]
        for pid in [k for k in self.cpu if k not in by]:
            self.cpu.pop(pid, None)

        # 4. every queue job saved (the top script of each job; a cmd.exe wrapper kept with its own line, for its "> out")
        with _lock:
            jobs = _read(JOBS, {})
            boot = _boot()
            for j in jobs.values():
                if not j.get("lost") and (j.get("seen") or 0) < boot - 5:
                    j["lost"] = True        # alive when the PC went down
            # a script under build\ with no script above it, or a matte / cut with no script and no other matte / cut above it
            roots = [p for p in py if (SAVE.search(p["cmd"]) or HEAVY.search(p["cmd"]))
                     and not any(SAVE.search(by[a].get("cmd") or "") or HEAVY.search(by[a].get("cmd") or "") for a in ancestors(p["pid"])
                                 if a in by and (by[a].get("name") or "").lower() != "cmd.exe")]   # its own cmd wrapper is no job above it
            live_jobs = []      # (key, pid of its top process, every pid of it, started)
            for p in roots:
                wrap = by.get(p["ppid"])
                cmd = wrap["cmd"] if wrap and wrap["name"].lower() == "cmd.exe" and (SAVE.search(wrap.get("cmd") or "") or HEAVY.search(wrap.get("cmd") or "")) else p["cmd"]
                pid = wrap["pid"] if cmd is not p["cmd"] else p["pid"]
                cmd = (cmd or "").strip()       # the key without the blanks at its ends (load_order)
                j = jobs.setdefault(str(pid), {"pid": pid, "cmd": cmd, "started": p.get("start") or now})
                j["seen"], j["lost"] = now, False
                j.pop("gone", None)
                _hold_handle(pid)
                if HEAVY.search(cmd):
                    continue            # a matte / cut on its own is saved; its place in the line comes from part 2 below
                live_jobs.append((cmd, pid, tree(pid), p.get("start") or now))
            for k in [k for k, j in jobs.items() if not j.get("lost") and int(k) not in by]:
                j = jobs[k]
                if "gone" not in j:
                    j["exit"] = _exit_code(int(k))
                    j["gone"] = now
                # ended with an error (a matte killed when the PC went down: Planta/Sapling's chain, 12-10 2:43 AM, exit 1073807364, and
                # the page called it ended): it stays saved GONE_KEEP seconds; if the PC goes down meanwhile it is offered again as lost
                # NEVER GIVES UP (the user, 12-11 ~12:20 PM: "se o app está ligado ele vai tentar rodar full time e nunca vai
                # desistir"): a job that ended with an error starts again on its own, RETRY_AFTER s later, as often as it takes; only a
                # card he erased (Apagar) stays gone
                # (not when a copy of it already runs: the app's restart at 11:57 AM ended three runs that it had started again)
                same = lambda c: " ".join((c or "").replace('"', "").lower().split())
                again = any(o is not j and not o.get("gone") and same(o.get("cmd")) == same(j.get("cmd")) for o in jobs.values())
                if j.get("exit") not in (None, 0) and int(k) not in _REMOVED and (j.get("cmd") or "") not in _REMOVED and not again:
                    if now - j["gone"] >= RETRY_AFTER and False:   # NOTHING STARTS ON ITS OWN (12-14): no try again
                        try:
                            p = subprocess.Popen(j["cmd"], cwd=ROOT, creationflags=0x08000000 | 0x00000200, close_fds=True)
                            jobs.pop(k)
                            jobs[str(p.pid)] = {"pid": p.pid, "cmd": j["cmd"], "started": now, "seen": now, "lost": False,
                                                "tries": (j.get("tries") or 0) + 1}
                            log(f"try again (ended with exit {j.get('exit')}, try {(j.get('tries') or 0) + 1}): pid {p.pid} {j['cmd']}")
                        except OSError as e:
                            j["gone"] = now
                            log(f"try again failed to start ({e!r}), next try in {RETRY_AFTER} s: {j['cmd']}")
                    if now - j["gone"] >= RETRY_AFTER and not j.get("lost"):
                        j["lost"] = True        # the page's lost list: it starts again only on his button (12-14)
                        log(f"ended with exit {j.get('exit')}: waits in the lost list for his start: {j['cmd']}")
                    continue
                if j.get("exit") not in (None, 0) and now - j["gone"] < GONE_KEEP:
                    continue
                jobs.pop(k)                 # ended while the PC ran: kept with how long it ran, for the line's rough end time
                try:
                    with open(ENDED, "a", encoding="utf-8") as f:
                        f.write(json.dumps({"cmd": j.get("cmd"), "started": j.get("started"), "ended": j["gone"], "exit": j.get("exit")}) + "\n")
                except OSError:
                    pass
            _write(JOBS, jobs)
        self.state["lost"] = sorted([j for j in jobs.values() if j.get("lost")], key=lambda j: j.get("started") or 0)

        # 1. every heavy run in a line
        heavy = {p["pid"] for p in py if HEAVY.search(p["cmd"])}
        tops = [p for p in py if p["pid"] in heavy and not any(a in heavy for a in ancestors(p["pid"]))]
        under = {x for t in tops for x in tree(t["pid"])}
        above = {a for h in heavy for a in ancestors(h)}
        hot = []
        for p in py:
            if p["pid"] in heavy or p["pid"] in under or p["pid"] in above or JOB.search(p["cmd"]):
                continue
            h = [s for s in self.cpu.get(p["pid"], []) if now - s[0] <= HOT_SECONDS + 6]
            if len(h) >= 3 and h[-1][0] - h[0][0] >= HOT_SECONDS and (h[-1][1] - h[0][1]) / (h[-1][0] - h[0][0]) >= HOT_CORES:
                if not any(a in [x["pid"] for x in hot] for a in ancestors(p["pid"])):
                    hot.append(p)
        marks = self.marks()
        marked = {m["pid"] for m in marks}
        cooking = any(p["name"].lower() == "cooker.exe" for p in procs)
        for t in tops + hot:
            if any(x in marked for x in tree(t["pid"])):
                continue
            if any(a in marked for a in ancestors(t["pid"])):
                continue        # started by a run that holds its turn (the cook's own steps, a cut's Cinemática copy): inside that turn
            created, _ = _times(t["pid"])
            if created is None:
                continue
            # "young": caught in its first seconds, before any work (the only kind the app may hold: "NÃO VAI PARAR NADA NO MEIO")
            m = {"pid": t["pid"], "created": created, "arrived": now, "kind": "cut" if re.search(r"video_sprite\.py", t["cmd"], re.I) else "matte",
                 "what": _short(t["cmd"]), "governor": True, "paused": False, "young": now - (t.get("start") or 0) < 20,
                 "_path": os.path.join(DIR, f"{t['pid']}.json")}
            self.save(m)
            marks.append(m)
            marked.add(m["pid"])
            log(f"came in outside the line: {m['kind']} pid {m['pid']} ({m['what']})")
        tree_of = {m["pid"]: tree(m["pid"]) for m in marks}
        self.state["pausedpids"] = {x for m in marks if m.get("paused") for x in tree_of[m["pid"]]}
        # a run the app held whose own child has since taken its place in the line itself (the venv launcher of hair_hr_matte.py and
        # the real python under it): one job, one place; the app lets go of the launcher so the child waits its turn by itself
        own = {m["pid"] for m in marks if not m.get("governor")}
        for m in [m for m in marks if m.get("governor") and any(x in own for x in tree_of[m["pid"]] if x != m["pid"])]:
            if m.get("paused"):
                _pause(tree_of[m["pid"]], False)
            try:
                os.remove(m["_path"])
            except OSError:
                pass
            marks.remove(m)
            log(f"pid {m['pid']}: its child took its own place in the line, one place for the job ({m['what']})")
        # the job each run belongs to (shown on the page)
        for m in marks:
            owner = next((by[a]["cmd"] for a in reversed(ancestors(m["pid"])) if a in by and JOB.search(by[a].get("cmd") or "")), "")
            mm = JOB.search(owner)
            m["_job"] = os.path.basename(mm.group(0)) if mm else ""

        # 2. THE LINE IS THE USER'S, JOB BY JOB ("eu quero controle total de toda a fila"): every job (a queue script, or a heavy run
        # no queue script started) has a place in order.json "jobs"; new ones at the end in the order they started; his buttons move
        # them; each matte and cut takes its turn by its job's place; a job he holds is paused whole
        job_of = {}
        for key, jpid, pids_, started in live_jobs:
            for x in pids_:
                job_of[x] = key
        for m in marks:
            m["_jobkey"] = job_of.get(m["pid"]) or f"run: {key_of(m)}"
        with _lock:
            order = load_order()
            entries = order["jobs"]
            keys = [e["key"] for e in entries]
            cands = [(started, key) for key, _, _, started in live_jobs] + \
                    [(m.get("arrived") or now, m["_jobkey"]) for m in marks if m["_jobkey"].startswith("run: ")]
            # A JOB KEEPS ITS PLACE WHEN IT CHANGES NAME (the user, 12-11 6:15 AM: "toda hora o card que eu quero desce para ultimo e algum
            # monstro passa para frente"): a script going from its mattes to its cut enters the line again as "cut ..." and went to the
            # end (Garam at 215, the Neera test at 213); the new name takes the old one's place in his order: the same process, or the
            # same unit [tag] of a remake
            if not hasattr(self, "pidkey"):
                self.pidkey = {k: v for k, v in (_read(PIDKEYS, {}) or {}).items() if isinstance(v, str)}
            changed = False
            for m in marks:
                k = m["_jobkey"]
                if not k.startswith("run: "):
                    continue
                if k not in keys:
                    old = self.pidkey.get(str(m["pid"]))
                    if not (old and old in keys):
                        tag = re.search(r"\[[\w.\-]+\]", k)
                        old = next((x for x in keys if tag and tag.group(0) in x and x != k and x.startswith("run: ")
                                    and not any(x == mm["_jobkey"] for mm in marks)), None)
                    if old and old in keys:
                        i = keys.index(old)
                        entries[i]["key"] = k
                        keys[i] = k
                        if old in self.started and k not in self.started:
                            self.started[self.started.index(old)] = k
                            _write(STARTED, self.started)
                        if old in order["held"]:
                            order["held"] = [k if x == old else x for x in order["held"]]
                        log(f"the same job under a new name keeps its place {i + 1} in the line: {k[-70:]}")
                if self.pidkey.get(str(m["pid"])) != k:
                    self.pidkey[str(m["pid"])] = k
                    changed = True
            if changed:
                alive = {str(m["pid"]) for m in marks}
                self.pidkey = {p: v for p, v in self.pidkey.items() if p in alive}
                _write(PIDKEYS, self.pidkey)
            for _, key in sorted(cands):
                if key not in keys:
                    entries.append({"key": key})
                    keys.append(key)
                    # NOTHING STARTS ON ITS OWN (the user, 2026-12-14: "EU somente eu aperto start"): a new job enters held;
                    # a LIGHT script never (the user, 2026-12-15, Isolde's roster script held 35 min: "esse tipo de script não tem que
                    # pedir permissão nem esperar fila, tem que rodar na hora"): no matte, cut, 3D or build in it, only data / roster
                    if key not in order["held"] and "cook-button" not in key and not key.lower().startswith(("run: cook", "cook")) \
                            and _line_job(key):
                        order["held"].append(key)
                        log(f"new job enters held, waits for his start: {key[-100:]}")
            live = {k for _, k in cands}
            # the process too (the user, 12-11 6:05 AM, Garam's remake: its mattes done, its cut waited for the cut hour under a new name,
            # "cut remake do zero: ..."): the same script going on is the same started job, matte and cut, to its end
            live |= {f"pid:{m['pid']}" for m in marks}
            ended = [k for k in self.started if k not in live]       # a started job that ended leaves the list
            if ended and live:
                self.started = [k for k in self.started if k in live]
                _write(STARTED, self.started)
            for e in entries:
                e["live"] = e["key"] in live
                if e["live"]:
                    e["seen"] = now
            order["jobs"] = [e for e in entries if e.get("live") or now - (e.get("seen") or now) < 12 * 3600]
            jpos = {e["key"]: n for n, e in enumerate(order["jobs"])}
            live_keys = {j[0] for j in live_jobs}
            held = set(order["held"])
            # the held jobs: every process of them paused; released ones resumed
            for key, jpid, pids_, _ in live_jobs:
                was = self.held_now.get(key)
                if key in held and not was:
                    _pause(pids_, True)
                    self.held_now[key] = True
                    log(f"held by the user: {key}")
                elif key not in held and was:
                    _pause([x for x in pids_ if x not in self.state.get("pausedpids", set())], False)   # the line's own waits stay
                    self.held_now.pop(key, None)
                    log(f"released by the user: {key}")
            for key in [k for k in self.held_now if k not in {j[0] for j in live_jobs}]:
                self.held_now.pop(key, None)
            self.state["jobpids"] = {x: key for key, jpid, pids_, _ in live_jobs for x in pids_}
            # a run no queue script started is a job of its own ("run: ..."): its card gets that key too, so he can drag it, pause it
            # and play it like any other (the user, 2026-12-07: "os novos itens da fila ficam travados no final e não me permite mover")
            for m in marks:
                if m["_jobkey"].startswith("run: "):
                    for x in tree_of.get(m["pid"]) or [m["pid"]]:
                        self.state["jobpids"].setdefault(x, m["_jobkey"])
                    for a in ancestors(m["pid"]):       # its launcher (the venv python above hair_hr_matte.py): the same card
                        if a not in by or JOB.search(by[a].get("cmd") or "") or not re.search(r"python", by[a].get("name") or "", re.I):
                            break
                        self.state["jobpids"].setdefault(a, m["_jobkey"])
            self.state["jobpos"] = jpos
            self.state["held"] = sorted(held)
            self.state["jobs"] = []
            runs_of = {}
            for m in marks:
                runs_of.setdefault(m["_jobkey"], []).append(m)
            for e in order["jobs"]:
                if not e.get("live"):
                    continue
                self.state["jobs"].append({"key": e["key"], "held": e["key"] in held,
                                           "runs": [{"what": m.get("what"), "kind": m.get("kind") or kind_of(m.get("what"))}
                                                    for m in runs_of.get(e["key"], [])]})
            turns = {}
            for lane in LANES:
                line_marks = [m for m in marks if (m.get("kind") or kind_of(m.get("what"))) == lane]
                entries = order[lane]
                keys = [e["key"] for e in entries]
                for m in sorted(line_marks, key=lambda m: (m.get("arrived") or 0, m["pid"])):
                    if key_of(m) not in keys:
                        entries.append({"key": key_of(m)})
                        keys.append(key_of(m))
                live = {key_of(m) for m in line_marks}
                for e in entries:
                    e["live"] = e["key"] in live
                    if e["live"]:
                        e["seen"] = now
                order[lane] = [e for e in entries if e.get("live") or now - (e.get("seen") or now) < 12 * 3600]
                pos = {e["key"]: n for n, e in enumerate(order[lane])}
                # NOT A MATTE, A CUT OR A COOK: never in the line, never held, never paused (the user, 2026-12-15: "ele só controla
                # MATTE CUT AND COOK todo os resto funciona normalmente sem fila sem esperar sem travar"): renders, ForgeForU, 3D builds
                free_runs = [m for m in line_marks if not _LINE_WHAT.search(str(m.get("what") or ""))
                             and "triposr" not in str(m.get("what") or "").lower()]
                line_marks = [m for m in line_marks if not any(m is x for x in free_runs)]
                line_marks = [m for m in line_marks if m["_jobkey"] not in held]    # a held job's runs wait for his release
                line = sorted(line_marks, key=lambda m: (jpos.get(m["_jobkey"], 1e9), pos.get(key_of(m), 1e9),
                                                          m.get("arrived") or 0, m["pid"]))
                # THE 3D (TripoSR) RUNS GO FREE (the user, 12-12 ~2:45 AM: "the 3D trippo thing should run freely whenever its on, the
                # matting line can go at the same time, when I turn to Cut its also ok to keep running the 3D its only 3 cores"): out
                # of the matte line, never paused by it nor by his hour switch; one 3D run at a time among themselves, in his order
                tripo = [m for m in line if "triposr" in str(m.get("what") or "").lower()]
                line = [m for m in line if not any(m is x for x in tripo)]
                # HIS COOK IS NEVER IN THE LINE (12-13 4:19 PM, the user: "o menu de cook não é responsivo ele pausa depois eu tenho
                # que clicar outra vez"): the cook's mark has kind "matte", and every round the pause below froze it behind MateforU
                # right after the cook block had let it go; the cook goes on its own go, never paused
                line = [m for m in line if not str(m.get("what") or "").lower().startswith("cook")]
                # 3. THE TURN = ONLY HIS COMMANDS (the user, 12-11 9:20 AM: "eu nunca consegui apertar play e funcionou sem ir e voltar
                # 10 vezes"; "eu nunca subi algo na fila sem ele regredir"; "eu não quero saber, quero que funcione"). No rule of the app
                # over his: no "started first", no "set aside after 30 s", no second cut beside, no run beside a played one.
                # His order (the sort above), his play, his hold (held runs are out of `line`), his hour switch, one matte + one cut.
                hour = mode()
                # THE LINE NEVER STANDS STILL (the user, 12-11 noon: "travou de novo e não fez nada"; "tem uma fila ali para quê?"): the
                # cut hour with no cut in the line (or the matte hour with no matte) gives the turn to the other line, in his order; a
                # job of the hour's line arriving takes the hour back at once
                if lane != hour and not any((m.get("kind") or kind_of(m.get("what"))) == hour and m["_jobkey"] not in held
                                            for m in marks if not str(m.get("what") or "").lower().startswith("cook")):
                    hour = lane
                pids = {m["pid"] for m in line}
                gpu = gpu_pids()
                working = [m for m in line if not m.get("paused") and (cores(tree_of[m["pid"]]) > 0.3 or gpu & set(tree_of[m["pid"]]))]
                prev = self.current.get(lane)
                cur = prev if prev in pids else None
                # his play: that job's run takes this line's turn and keeps it to its end; whatever had it waits, paused where it is
                nw = self.now
                if nw and lane not in nw["lanes"]:
                    # a run's own card ("run: <what>") counts too: a matte started by a script the app also knows (juntar-corpo.py) has
                    # that script's job key, and his play on its card did nothing (the user, 12-11 4:02 PM: "eu quero o Garam que está
                    # invisível")
                    pick = next((m for m in line if m["_jobkey"] in nw["keys"] or f"run: {key_of(m)}" in nw["keys"]), None)
                    if pick is not None:
                        nw["lanes"].add(lane)
                        self.played[lane] = pick["pid"]
                        _write(PLAYED, self.played)
                        log(f"play: {lane} pid {pick['pid']} runs now ({pick['what']})")
                if lane in self.played and self.played[lane] not in pids:
                    self.played.pop(lane, None)
                    _write(PLAYED, self.played)
                if self.played.get(lane) in pids:
                    cur = self.played[lane]
                # his Cook button: the cook takes the matte line (never held); a cut of a unit it packs waits
                cooks = [m for m in marks if str(m.get("what") or "").lower().startswith("cook")]
                cook_units = []
                if cooks:
                    ck = cooks[0]
                    if ck.get("paused"):
                        _pause(tree_of.get(ck["pid"]) or [ck["pid"]], False)
                        ck["paused"] = False
                        self.save(ck)
                    self.current["cook"] = ck["pid"]
                    label = re.sub(r"^cook[^:]*:", "", str(ck.get("what") or ""), flags=re.I)
                    cook_units = [u for u in (re.sub(r"[^a-z0-9]+", "-", x.strip().lower()).strip("-") for x in label.split(",")) if u]
                else:
                    self.current.pop("cook", None)
                if cur is not None:
                    head = next(m for m in line if m["pid"] == cur)     # the one running keeps the turn to its end, or the one he played
                elif working:
                    head = working[0]                                     # already working: it finishes
                elif cooking and lane == "matte":
                    head = None                                           # the cook has the graphics card
                else:
                    free = line
                    if cooking and lane == "cut":
                        free = [m for m in free if not any(u in str(m.get("what") or "").lower().replace("\\", "/") for u in cook_units)]
                    head = free[0] if free else None                      # the first in HIS order
                # HIS HOUR SWITCH: in the cut hour every matte is frozen where it is; in the matte hour no new cut starts (the cut
                # already running finishes)
                # HIS PLAY WINS OVER THE HOUR: one click on play runs that job now, in any hour (the user, 12-11 9:30 AM: "eu clico UMA
                # VEZ e tem que funcionar"; the wolves sat frozen in the cut hour after he cleared the line for them)
                # THE LINE NEVER STOPS (the user, 12-11 ~noon: "regra antiga regra nova sempre foi nunca parar"): the hour no longer
                # freezes a matte nor holds a cut back; the matte line and the cut line each run their first job, one of each, always
                mine = self.played.get(lane) if self.played.get(lane) in pids else None
                if mine is not None:
                    head = next(m for m in line if m["pid"] == mine)
                # HIS HOUR SWITCH IS HIS MATTE PAUSE (the user, 12-12 ~12 AM: "im trying to pause the matting but it wont obey": he had
                # switched to the cut hour at 11:14 PM and held Garam, and the next mattes of the line started in its place): in the cut
                # hour no matte runs, every one waits paused where it is, nothing lost; his play on a matte still runs that one
                frozen = lane == "matte" and mode() == "cut" and mine is None
                if frozen:
                    head = None
                self.current[lane] = head["pid"] if head else None
                turns[lane] = head["pid"] if head else None
                turns[lane + "Also"] = []
                for m in free_runs:     # free: goes at once, beside everything
                    if m.get("paused"):
                        _pause(tree_of.get(m["pid"]) or [m["pid"]], False)
                        m["paused"] = False
                        self.save(m)
                        log(f"runs free (no matte, cut or cook): pid {m['pid']} ({str(m.get('what'))[:80]})")
                    turns[lane + "Also"].append(m["pid"])
                th = None
                if tripo:
                    going = [m for m in tripo if not m.get("paused") and cores(tree_of[m["pid"]]) > 0.3]
                    th = going[0] if going else tripo[0]       # the one already making pieces finishes; else the first in his order
                    for m in tripo:
                        t = tree_of[m["pid"]]
                        if m is th:
                            if m.get("paused"):
                                _pause(t, False)
                                m["paused"] = False
                                self.save(m)
                                log(f"3D runs free: pid {m['pid']} goes beside the lines ({m['what'][:80]})")
                            turns[lane + "Also"].append(m["pid"])
                        elif not m.get("paused") and cores(t) > 0.3:
                            _pause(t, True)
                            m["paused"] = True
                            self.save(m)
                            log(f"3D waits for the 3D ahead of it: pid {m['pid']}, paused where it is ({m['what'][:80]})")
                if self.also.get(lane):
                    self.also[lane] = []
                    _write(PLAYED + ".also", self.also)
                # BESIDE (the user, 12-11 5:45 PM: "esses lobos ainda não acabaram? todos os recursos da máquina neles de uma vez"):
                # the runs he named in beside.json (words of their line text, e.g. "garam-wolf") all run at once beside a head that is
                # one of them; everything else keeps one run at a time
                bes_words = [str(s).lower() for s in (_read(BESIDE, []) or []) if s]

                def _bes(x):
                    w = str((x or {}).get("what") or "").lower().replace("\\", "/")
                    return bool(bes_words) and any(s in w for s in bes_words)
                # HOW MANY AT ONCE (the user, 12-11 6:10 PM: "eu quero cortar 3 de uma vez e essa merda não deixa"): at-once.json
                # {"cut": 3} lets the head and the next runs of the line, in his order, run together
                try:
                    n_once = max(1, int((_read(AT_ONCE, {}) or {}).get(lane, 1) or 1))
                except (TypeError, ValueError):
                    n_once = 1
                together = [m for m in line if m is not head][:n_once - 1] if head is not None else []

                # A CPU MATTE NEVER HOLDS THE GRAPHICS CARD (the user, 12-11 ~8:15 PM: "roda os mattes da placa de vídeo, ela tá à toa";
                # "mas um por vez"): the old BiRefNet (the pre-Sonnet video_matte on the processor, hours long) at the head lets the
                # first graphics-card matte of his line run beside it; still one at a time on the card
                def _cpu(x):
                    w = str((x or {}).get("what") or "").lower().replace("\\", "/")
                    return bool(re.match(r"video_matte\s", w)) or "presonnet/old" in w or "--device cpu" in w
                # and the other way: a graphics-card head lets the first CPU matte of his line run beside it (12-11 8:37 PM: the
                # Aparition's next BiRefNet clip came in at the end of the line behind 120 card mattes). One of each, never two on the card
                if lane == "matte" and head is not None:
                    other = next((m for m in line if m is not head and _cpu(m) != _cpu(head)), None)
                    if other is not None and not any(other is x for x in together):
                        together.append(other)
                # one run at a time: the head runs, every other run of the line waits paused where it is
                for m in line:
                    t = tree_of[m["pid"]]
                    if head is not None and m is not head and (any(m is x for x in together) or (_bes(head) and _bes(m))):
                        if m.get("paused"):
                            _pause(t, False)
                            m["paused"] = False
                            self.save(m)
                            log(f"beside: {lane} pid {m['pid']} runs beside the head ({m['what']})")
                        turns[lane + "Also"].append(m["pid"])
                        continue
                    if head is not None and m is head:
                        if m.get("paused"):
                            _pause(t, False)
                            m["paused"] = False
                            self.save(m)
                            log(f"its turn: {lane} pid {m['pid']} resumed ({m['what']})")
                    elif not m.get("paused") and (head is not None or lane == hour or frozen) and (m in working or m.get("young") or frozen):
                        _pause(t, True)
                        m["paused"] = True
                        self.save(m)
                        log(f"waits its turn: {lane} pid {m['pid']}, paused where it is ({m['what']})")
                # A PAUSED MATTE NEVER SITS ON THE GRAPHICS CARD (12-13 5:35 PM, the user pressing play on the Goose again and again:
                # "ESSA MERDA NAO ACEITA UM MALDITO COMANDO"): Refazer Invertidos' wolf matte was paused at window 7 of 8 holding 9.5 of
                # the card's 12 GB, and every matte he played waited for memory that never came. A paused run's process that holds
                # card memory goes on to the end of that matte (minutes) while the run itself stays paused: the script above it
                # starts nothing new; then the card is free for the one he played or the first of his line
                if lane == "matte" and not frozen:
                    gm = gpu_mem()
                    for m in marks:     # held runs too: his hold pauses their processes without marking the run paused
                        if head is not None and m is head:
                            continue
                        for x in tree_of.get(m["pid"], []):
                            if gm.get(x, 0) >= 2 ** 30 and x not in self.finishing:
                                sub = tree(x)
                                _pause(sub, False)
                                self.finishing.add(x)
                                log(f"finishes its matte: pid {x} holds {gm[x] / 2 ** 30:.1f} GB of the graphics card while paused; "
                                    f"it goes to the end of this matte so the card is free ({m.get('what')})")
                blocked = {}
                self.state.setdefault("lines", {})[lane] = [
                    {"key": key_of(m), "pid": m["pid"], "what": m.get("what"), "job": m.get("_job"), "arrived": m.get("arrived"),
                     "turn": head is not None and m is head, "paused": bool(m.get("paused")),
                     "idleSince": self.idle.get(m["pid"]) if head is not None and m is head else None,
                     "blocked": m["pid"] in blocked,
                     "outside": bool(m.get("governor"))} for m in line] + [
                    {"key": key_of(m), "pid": m["pid"], "what": m.get("what"), "job": m.get("_job"), "arrived": m.get("arrived"),
                     "turn": m is th, "paused": bool(m.get("paused")), "idleSince": None, "blocked": False, "free3d": True,
                     "outside": bool(m.get("governor"))} for m in tripo]
                self.state["cooking"] = cooking
            _write(ORDER, order)
            # the cook's own go (the user, 2026-12-08 1:16 AM pressed Cook while Neera's played matte had the matte turn: the cook sat
            # "waiting for the heavy turn"): a cook never waits, and what he played keeps running beside it
            _write(TURN, {"matte": turns.get("matte"), "cut": turns.get("cut"), "cook": self.current.get("cook"), "at": now,
                          "cooking": cooking, "matteAlso": turns.get("matteAlso", []), "cutAlso": turns.get("cutAlso", []),
                          "mode": mode()})
            self.state["mode"] = mode()

    def run(self):
        log("governor started: the user's order, one matte and one cut at a time, every job saved")
        # the app opens and the line runs, nothing stays paused (the user, 12-11 8 AM: "assim que eu abrir o app ele vai rodar e
        # seguir a fila, nunca para até eu desligar"; 9:25 AM: "não existe congelar nada"; the fork's "stays frozen" undone on his
        # "desfaz esse fork")
        # ... only when the PC itself started since the app last ran: a restart of the app's server alone (an agent's fix) let go of
        # every job he had held (12-13 3:43 PM: the 7 old jobs he had told to hold until his word started again)
        try:
            boot = _boot()
            last = _read(BOOT_SEEN, {}) or {}
            new_pc = abs((last.get("boot") or 0) - boot) > 120
            _write(BOOT_SEEN, {"boot": boot, "at": time.time()})
            with _lock:
                o = load_order()
                # NOTHING STARTS ON ITS OWN (the user, 2026-12-14 ~12:35 PM: "não iniciar nenhum trabalho automaticamente, EU somente
                # eu aperto start"; "nada automático"): the app opening never lets go of a held job, PC restarted or not
                if o["held"]:
                    log(f"app restarted (same PC session): his {len(o['held'])} held jobs stay held")
        except Exception as e:
            log(f"error releasing at start: {e!r}")
        first = True
        while True:
            try:
                self.step()
            except Exception as e:  # never let the page die with it
                import traceback
                where = " <- ".join(f"line {f.lineno} {f.name}" for f in reversed(traceback.extract_tb(e.__traceback__)[-3:]))
                log(f"error: {e!r} at {where}")
            if first:
                # never gives up: what the PC lost (a shutdown, a crash; marked by the first round above) starts again on its own
                # when the app opens, in its order
                first = False
                # NOTHING STARTS ON ITS OWN (12-14): what the PC lost waits in the page's lost list until he presses its button
                # (/api/relaunch-lost); the app relaunched 348 jobs on its own at 12:17 PM and their PowerShell windows took the PC
                lost_n = len([j for j in (_read(JOBS, {}) or {}).values() if j.get("lost")])
                if lost_n:
                    log(f"app opened: {lost_n} lost jobs wait for his start (nothing relaunched on its own)")
            time.sleep(2)


_g = None


def start(list_processes, pending_fn=None):
    global _g
    _g = Governor(list_processes)
    _g.pending_fn = pending_fn
    threading.Thread(target=_g.run, daemon=True).start()
    return _g


def state():
    return _g.state if _g else {"lines": {}, "lost": []}
