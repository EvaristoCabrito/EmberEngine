#!/bin/sh
# Piloto TSNC: compila o shader de decodificação do TSNC (caminho fallback FMA, sem TSNC_LINALG_IMPLEMENTATION) para SPIR-V com o
# DXC do Vulkan SDK e as flags do motor (cmake/Shaders.cmake). Tudo em scratch/tsnc-piloto/spirv.
H=$(cd "$(dirname "$0")" && pwd)
DXC=/c/VulkanSDK/1.4.363.0/Bin/dxc.exe
OUT=$H/spirv
mkdir -p "$OUT"
LOG=$OUT/spirv-log.txt
: > "$LOG"
SRC=$H/tsnc/tools/tsnc_decoder/tsnc_decode.hlsl
INC="-I $H/tsnc/include/gpu/tsnc_shared -I $H/tsnc/include/gpu/tsnc_decompress"
ENGINE="-spirv -T cs_6_7 -E CSMain -HV 2021 -fspv-target-env=vulkan1.3 -fvk-use-scalar-layout -Zpr -O3"
COMMON="-D LATENT_COUNT=4 -D LAYER_COUNT=3 -D OUTPUT_IMAGE_COUNT=3 -D LATENT_BINDING_SLOT=t0 -D BIASES_BINDING_SLOT=t4 -D WEIGHT_BINDING_SLOT=t7 -D TSNC_FMA_IMPLEMENTATION=1"

run() {  # nome, flags extras
  name=$1; shift
  echo "=== $name: dxc $ENGINE $* " >> "$LOG"
  if $DXC $ENGINE $INC $COMMON "$@" -Fo "$OUT/$name.spv" "$SRC" >> "$LOG" 2>&1; then
    echo "$name: OK ($(wc -c < "$OUT/$name.spv") bytes)" | tee -a "$LOG"
  else
    echo "$name: FALHOU" | tee -a "$LOG"
  fi
}

# HIGH = profundidade 32, SiLU; LOW = 16, ReLU; 9 canais de saída (base + normal + ORM)
run high-fp16-flagsdomotor        -D TSNC_MODEL_LAYER1_IN=32 -D TSNC_MODEL_LAYER2_IN=32 -D TSNC_MODEL_LAYER2_OUT=9 -D TSNC_ACTIVATION_SILU=1 -D TSNC_FP16=1
run high-fp16-16bit               -D TSNC_MODEL_LAYER1_IN=32 -D TSNC_MODEL_LAYER2_IN=32 -D TSNC_MODEL_LAYER2_OUT=9 -D TSNC_ACTIVATION_SILU=1 -D TSNC_FP16=1 -enable-16bit-types
run high-fp32-16bit               -D TSNC_MODEL_LAYER1_IN=32 -D TSNC_MODEL_LAYER2_IN=32 -D TSNC_MODEL_LAYER2_OUT=9 -D TSNC_ACTIVATION_SILU=1 -D TSNC_FP32=1 -enable-16bit-types
run low-fp16-16bit                -D TSNC_MODEL_LAYER1_IN=16 -D TSNC_MODEL_LAYER2_IN=16 -D TSNC_MODEL_LAYER2_OUT=9 -D TSNC_ACTIVATION_RELU=1 -D TSNC_FP16=1 -enable-16bit-types
# o mesmo caminho para DXIL, como o próprio TSNC faz (cs_6_2), para comparar
echo "=== dxil-ref: dxc -T cs_6_2 (referência do TSNC)" >> "$LOG"
if $DXC -T cs_6_2 -E CSMain -HV 2021 -O1 $INC $COMMON -D TSNC_MODEL_LAYER1_IN=32 -D TSNC_MODEL_LAYER2_IN=32 -D TSNC_MODEL_LAYER2_OUT=9 -D TSNC_ACTIVATION_SILU=1 -D TSNC_FP32=1 -enable-16bit-types -Fo "$OUT/dxil-ref.dxil" "$SRC" >> "$LOG" 2>&1; then echo "dxil-ref: OK" | tee -a "$LOG"; else echo "dxil-ref: FALHOU" | tee -a "$LOG"; fi
for f in "$OUT"/*.spv; do
  [ -f "$f" ] && /c/VulkanSDK/1.4.363.0/Bin/spirv-val.exe --target-env vulkan1.3 --scalar-block-layout "$f" >> "$LOG" 2>&1 && echo "$(basename "$f"): spirv-val OK" | tee -a "$LOG"
done
