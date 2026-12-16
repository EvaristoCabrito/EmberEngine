"""Piloto TSNC: monta scratch/tsnc-piloto/RELATORIO.md a partir de resultados.json e spirv/spirv-log.txt."""
import json
import os

H = os.path.dirname(os.path.abspath(__file__))
r = json.load(open(os.path.join(H, "resultados.json"), encoding="utf-8"))


def mb(b):
    return f"{b / 1048576:.2f}"


def ps(d):
    if not d:
        return "—"
    return " / ".join(f"{d.get(k, float('nan')):.1f}" for k in ("base", "normal", "orm"))


rows, tot = [], {"bcn": 0, "high": 0, "low": 0, "bcn_raw": 0}
for m, v in sorted(r.get("materiais", {}).items()):
    b = v.get("bcn", {})
    bz = sum(b[k]["zstd"] for k in ("base", "normal", "orm")) if "base" in b else 0
    braw = sum(b[k]["raw"] for k in ("base", "normal", "orm")) if "base" in b else 0
    bp = {k: b[k]["psnr"] for k in ("base", "normal", "orm")} if "base" in b else {}
    cells = [m, f"{mb(braw)} → {mb(bz)}"]
    for q in ("high", "low"):
        t = v.get("tsnc_" + q, {})
        if "zstd" in t:
            cells.append(f"{mb(t['bytes'])} → {mb(t['zstd'])} ({bz / max(t['zstd'], 1):.1f}x menor)")
            tot[q] += t["zstd"]
        else:
            cells.append("falhou")
    cells += [ps(bp), ps(v.get("tsnc_high", {}).get("psnr")), ps(v.get("tsnc_low", {}).get("psnr"))]
    tot["bcn"] += bz
    tot["bcn_raw"] += braw
    rows.append("| " + " | ".join(cells) + " |")

ct = r.get("ctest", {})
spv = open(os.path.join(H, "spirv", "spirv-log.txt"), encoding="utf-8").read() if os.path.exists(os.path.join(H, "spirv", "spirv-log.txt")) else ""
enc_times = [v.get("tsnc_" + q, {}).get("encode_seconds") for v in r.get("materiais", {}).values() for q in ("high", "low")]

out = f"""# Piloto Intel TSNC no EmberEngine (2026-12-15)

Tudo em `scratch/tsnc-piloto`. Nada do motor, de content, tools, shaders, build nem MateforU foi alterado.
Carga pesada (testes de GPU, treino do tsnc-encoder, BC7 Slow) rodou numa vez da fila `heavy_turn` (linha do matte).

## Material e método
- 10 materiais 2048x2048: polyhaven aerial_asphalt_01, bark_brown_02, brown_mud_rocks_01, coast_sand_rocks_02; ambientcg bricks-076c,
  metal-024, planks-037a, rock-030, tiles-083, leather-030. Fontes em `fontes/<material>/base.png, normal.png, orm.png`
  (ORM = R oclusão, G rugosidade, B metal; mapa que falta = AO 255 / metal 0).
- BCn: mesmos codificadores e mesma redução de mip do `tools/TextureCooker.cpp` (bc7e_scalar **Slow** como o cooker de materiais,
  BC7 sRGB perceptual na cor, BC5 hq na normal XY, BC7 linear no ORM), mips até 1x1. Zstd nível **9** (`tools/PakWriter.h`), um
  bloco por textura. Medidor: `medidor/medir.cpp`.
- TSNC: `tsnc_encoder -Q high|low -GMC` (mips gerados, 9 canais: cor RGB + normal RGB + ORM RGB), `.tsnc` inteiro passado pelo
  mesmo Zstd 9; decodificado com `tsnc_decoder` (CPU) para PNG.
- PSNR (dB) no mip 0 contra a fonte: cor RGB, normal só XY (RG, o que o BC5 guarda), ORM RGB.

## Resultado (MB; "→" = depois do Zstd 9)

| Material | BC7+BC5+BC7 (cru → zstd) | TSNC High (→ zstd) | TSNC Low (→ zstd) | PSNR BCn cor/normal/ORM | PSNR High | PSNR Low |
|---|---|---|---|---|---|---|
{chr(10).join(rows)}
| **Total** | {mb(tot['bcn_raw'])} → {mb(tot['bcn'])} | {mb(tot['high'])} | {mb(tot['low'])} | | | |

Tempo de treino por material (s): {enc_times}

## Testes de unidade (ctest -L Unit)
{ct.get('summary', 'não rodou')}{(chr(10) + 'Falharam: ' + ', '.join(f.split(' - ')[1].split(' (')[0] for f in ct.get('failed', []))) if ct.get('failed') else ''}

## Duas correções na cópia do TSNC (só em scratch/tsnc-piloto/tsnc)
O SDK 1.0 não roda nesta RTX 3060 sem elas:
1. Os buffers de envio usam `D3D12_HEAP_TYPE_GPU_UPLOAD`, que exige Resizable BAR; aqui o driver nega (`CreateCommittedResource` falha,
   erro TSNC 0x80000014 já no `tsncCompressContextCreate`). Correção: consulta `D3D12_OPTIONS16.GPUUploadHeapSupported` e cai para
   `D3D12_HEAP_TYPE_UPLOAD`.
2. Com UPLOAD comum, um buffer com `ALLOW_UNORDERED_ACCESS` não pode ser criado (o GPU_UPLOAD aceitava). Correção: o buffer de envio
   sai sem a flag de UAV (o da GPU continua com ela).
Também: o log interno do TSNC vai para stderr quando existe `TSNC_PILOT_LOG` (no Release ele era vazio).

## Shader de decodificação para SPIR-V
DXC do Vulkan SDK 1.4.363 (1.9.5512), flags do motor (`cmake/Shaders.cmake`: `-spirv -T cs_6_7 -HV 2021 -fspv-target-env=vulkan1.3
-fvk-use-scalar-layout -Zpr -O3`), caminho fallback `TSNC_FMA_IMPLEMENTATION` (sem `TSNC_LINALG_IMPLEMENTATION`), com o
`tools/tsnc_decoder/tsnc_decode.hlsl` do próprio SDK incluindo `tsnc_inference.hlsl`:
- **Não compila para SPIR-V.** O mesmo arquivo compila para DXIL (`cs_6_2`) sem erro.
- Sem `-enable-16bit-types` (flags exatas do motor) com FP16: `unknown type name 'float16_t'` (o motor teria de ganhar essa flag).
- Com `-enable-16bit-types`, FP16 e FP32, depth 16 e 32: `generated SPIR-V is invalid: In Logical addressing, variables can only
  allocate a pointer to the StorageBuffer or Workgroup storage classes` (o `TsncModel` é uma struct com `StructuredBuffer` dentro,
  montada num laço).
- Contornos tentados em cópias (`spirv/contorno/`): `[unroll]` no laço; buffers separados em vez de array. Os dois mudam o erro para
  `The result pointer storage class and base pointer storage class in OpAccessChain do not match` (o buffer chega à função dentro da
  struct). Sem `-fvk-use-scalar-layout` e com `-O0`, o mesmo erro.
- Conclusão: para Vulkan é preciso trocar o núcleo do decodificador (o SDK prevê isso com `TSNC_TYPES_ONLY`): funções que leem os
  pesos de buffers globais, sem passar recurso por struct. É um trabalho de integração, não uma flag.

Log completo: `spirv/spirv-log.txt`.

```
{chr(10).join(l for l in spv.splitlines() if l.endswith(('OK', 'FALHOU')) or 'OK (' in l)}
```
"""
open(os.path.join(H, "RELATORIO.md"), "w", encoding="utf-8").write(out)
print("RELATORIO.md gravado")
