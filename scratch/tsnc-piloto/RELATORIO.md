# Piloto Intel TSNC no EmberEngine (2026-12-15)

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
| aerial_asphalt_01 | 16.00 → 13.97 | 6.67 → 6.32 (2.2x menor) | 3.54 → 3.25 (4.3x menor) | 45.0 / 48.2 / 46.1 | 31.4 / 32.0 / 36.7 | 29.4 / 29.9 / 34.5 |
| bark_brown_02 | 16.00 → 14.86 | 6.67 → 6.33 (2.3x menor) | 3.54 → 3.37 (4.4x menor) | 44.9 / 42.0 / 44.3 | 32.5 / 28.1 / 33.5 | 29.4 / 24.4 / 31.5 |
| bricks-076c | 16.00 → 14.47 | 6.67 → 6.34 (2.3x menor) | 3.54 → 3.37 (4.3x menor) | 43.7 / 42.3 / 46.1 | 33.7 / 28.2 / 33.4 | 31.3 / 25.3 / 30.6 |
| brown_mud_rocks_01 | 16.00 → 15.41 | 6.67 → 6.26 (2.5x menor) | 3.54 → 3.34 (4.6x menor) | 41.0 / 40.5 / 37.0 | 29.5 / 26.3 / 28.5 | 27.2 / 22.9 / 26.2 |
| coast_sand_rocks_02 | 16.00 → 14.42 | 6.67 → 6.32 (2.3x menor) | 3.54 → 3.34 (4.3x menor) | 47.4 / 42.4 / 44.8 | 36.4 / 30.0 / 36.7 | 34.0 / 25.9 / 34.1 |
| leather-030 | 16.00 → 12.69 | 6.67 → 6.20 (2.0x menor) | 3.54 → 3.25 (3.9x menor) | 47.1 / 46.6 / 45.3 | 36.8 / 30.1 / 29.7 | 31.3 / 27.9 / 28.7 |
| metal-024 | 16.00 → 11.67 | 6.67 → 6.31 (1.9x menor) | 3.54 → 3.36 (3.5x menor) | 49.2 / 55.7 / 48.2 | 40.4 / 37.0 / 37.2 | 37.4 / 36.9 / 33.4 |
| planks-037a | 16.00 → 13.45 | 6.67 → 6.25 (2.2x menor) | 3.54 → 3.30 (4.1x menor) | 44.3 / 49.2 / 50.6 | 39.0 / 34.2 / 33.2 | 35.8 / 32.2 / 31.9 |
| rock-030 | 16.00 → 14.24 | 6.67 → 6.33 (2.2x menor) | 3.54 → 3.40 (4.2x menor) | 43.1 / 35.9 / 48.2 | 31.3 / 22.4 / 35.9 | 26.8 / 20.0 / 32.9 |
| tiles-083 | 16.00 → 14.32 | 6.67 → 6.39 (2.2x menor) | 3.54 → 3.41 (4.2x menor) | 43.6 / 39.0 / 43.9 | 32.7 / 25.8 / 31.6 | 30.5 / 22.1 / 30.0 |
| **Total** | 160.00 → 139.49 | 63.05 | 33.40 | | | |

Tempo de treino por material (s): [704, 208, 686, 210, 692, 209, 679, 211, 685, 209, 690, 209, 953, 321, 694, 371, 975, 216, 714, 219]

## Testes de unidade (ctest -L Unit)
100% tests passed out of 112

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
high-fp16-flagsdomotor: FALHOU
high-fp16-16bit: FALHOU
high-fp32-16bit: FALHOU
low-fp16-16bit: FALHOU
dxil-ref: OK
```

## Leitura
- Tamanho no disco (depois do Zstd 9): TSNC High = 63 MB contra 139,5 MB de BCn nos 10 materiais (**2,2x menor**); TSNC Low = 33,4 MB
  (**4,2x menor**). O Zstd quase não reduz o `.tsnc` (5%); no BCn tira 13%.
- Qualidade (PSNR médio, mip 0): BCn 44,9 / 44,2 / 45,5 dB (cor / normal / ORM); TSNC High 34,4 / 29,4 / 33,6; TSNC Low 31,3 / 26,7 / 31,4.
  O TSNC fica uns 10 a 15 dB abaixo do BC7/BC5; a normal sofre mais (rock-030 Low: 20 dB). Abaixo de ~30 dB costuma aparecer ao
  olho; precisa de conferência visual em jogo antes de qualquer decisão.
- Treino na RTX 3060: HIGH ~12,5 min por material de 2048, LOW ~4 min (10000 passos). Decodificar na CPU: ~6 s.
- No jogo: o motor é Vulkan e o decodificador do SDK não vira SPIR-V (ver acima). Usar o TSNC exige reescrever o núcleo do decodificador
  ou decodificar na instalação/carregamento para BCn (aí a economia é só no download/disco, não na VRAM).
- Aviso: a primeira rodada do ctest (10:28 AM) foi lançada sem passar pela fila heavy_turn; todo o resto passou por ela.
