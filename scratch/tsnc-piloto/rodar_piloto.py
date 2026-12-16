"""Piloto TSNC: toda a carga pesada (testes de GPU, treino do tsnc-encoder, BC7 Slow na CPU) numa vez só da fila da máquina
(tools/scripts/sprites/heavy_turn.py, linha do matte, fim da fila). Tudo é gravado em scratch/tsnc-piloto.
Progresso em scratch/tsnc-piloto/piloto-log.txt; resultados em scratch/tsnc-piloto/resultados.json."""
import glob
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, "..", ".."))
sys.path.insert(0, os.path.join(ROOT, "tools", "scripts", "sprites"))
import heavy_turn  # noqa: E402

BIN = os.path.join(HERE, "tsnc", "_build", "bin", "Release")
ENC = os.path.join(BIN, "tsnc_encoder.exe")
DEC = os.path.join(BIN, "tsnc_decoder.exe")
MEDIR = os.path.join(HERE, "medidor", "_build", "Release", "medir.exe")
FONTES = os.path.join(HERE, "fontes")
SAIDA = os.path.join(HERE, "saida")
LOG = os.path.join(HERE, "piloto-log.txt")
RES = os.path.join(HERE, "resultados.json")
NOWIN = 0x08000000
THREADS = "6"


def log(msg):
    line = f"{time.strftime('%I:%M:%S %p')} {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def run(args, cwd=None, tail=40):
    t0 = time.time()
    p = subprocess.run(args, cwd=cwd, capture_output=True, text=True, errors="replace", creationflags=NOWIN)
    out = (p.stdout or "") + (p.stderr or "")
    with open(LOG, "a", encoding="utf-8") as f:
        f.write("\n".join(out.splitlines()[-tail:]) + "\n")
    return p.returncode, out, time.time() - t0


def save(res):
    with open(RES, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=1)


def main():
    res = json.load(open(RES, encoding="utf-8")) if os.path.exists(RES) else {}
    log("piloto TSNC: esperando a vez na fila (heavy_turn, linha do matte)")
    heavy_turn.enter("matte tsnc-piloto (scratch): testes GPU + 10 materiais HIGH/LOW + BC7 Slow")
    log("vez recebida")

    if "ctest" not in res:
        log("1/2 ctest -L Unit (com a correção do heap de upload)")
        code, out, dt = run(["ctest", "-C", "Release", "-L", "Unit"], cwd=os.path.join(HERE, "tsnc", "_build"), tail=60)
        summary = [l for l in out.splitlines() if "tests passed" in l or "tests failed" in l]
        res["ctest"] = {"code": code, "summary": summary[-1] if summary else "", "seconds": round(dt),
                        "failed": [l.strip() for l in out.splitlines() if "(Failed)" in l or "(SEGFAULT)" in l or "(Exception)" in l]}
        save(res)
        log(f"ctest: {res['ctest']['summary']}")

    mats = sorted(os.listdir(FONTES))
    for i, m in enumerate(mats, 1):
        r = res.setdefault("materiais", {}).setdefault(m, {})
        src = [os.path.join(FONTES, m, n) for n in ("base.png", "normal.png", "orm.png")]
        if "bcn" not in r:
            log(f"material {i}/10 {m}: BC7+BC5+BC7 Slow com mips (CPU, {THREADS} threads)")
            code, out, dt = run([MEDIR, "bcn", *src, THREADS])
            try:
                r["bcn"] = json.loads(out.strip().splitlines()[-1])
                r["bcn"]["seconds"] = round(dt)
            except (ValueError, IndexError):
                r["bcn"] = {"erro": out[-400:]}
            save(res)
        for q in ("high", "low"):
            k = "tsnc_" + q
            if k in r and "erro" not in r[k]:
                continue
            od = os.path.join(SAIDA, m, q)
            os.makedirs(od, exist_ok=True)
            tf = os.path.join(od, f"{m}-{q}.tsnc")
            log(f"material {i}/10 {m}: tsnc-encoder {q.upper()} (treino na GPU, 10000 passos)")
            args = [ENC, "-f", "-S", "-Q", q, "-GMC", "-QM", "-O", tf]
            for s in src:
                args += ["-I", s]
            code, out, dt = run(args)
            if code != 0 or not os.path.exists(tf):
                r[k] = {"erro": out[-600:], "code": code}
                save(res)
                log(f"  encoder falhou ({code})")
                continue
            z = json.loads(subprocess.run([MEDIR, "zstd", tf], capture_output=True, text=True, creationflags=NOWIN).stdout)
            r[k] = {"bytes": z["raw"], "zstd": z["zstd"], "encode_seconds": round(dt),
                    "encoder_psnr_lines": [l.strip() for l in out.splitlines() if "PSNR" in l.upper()][:12]}
            log(f"  {q}: {z['raw']} bytes, zstd {z['zstd']}, {round(dt)} s; decodificando")
            dd = os.path.join(od, "decod")
            code, out, dt = run([DEC, tf, "-f", "-S", "-F", "png", "-WT", THREADS, "-O", dd])
            ps = {}
            for idx, (nm, ch) in enumerate((("base", 3), ("normal", 2), ("orm", 3))):
                png = os.path.join(dd, f"tsnc_output_{idx}_mip_0.png")
                if os.path.exists(png):
                    o = subprocess.run([MEDIR, "psnr", src[idx], png, str(ch)], capture_output=True, text=True, creationflags=NOWIN).stdout
                    ps[nm] = json.loads(o)["psnr"]
            r[k]["psnr"] = ps
            r[k]["decode_seconds"] = round(dt)
            r[k]["decoded_files"] = len(glob.glob(os.path.join(dd, "*.png")))
            save(res)
            log(f"  {q}: PSNR {ps}")
    log("piloto TSNC: fim")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        log(f"ERRO: {e!r}")
        raise
