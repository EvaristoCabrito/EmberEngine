// cópia do tsnc_decode.hlsl com [unroll] no laço que monta o TsncModel (piloto EmberEngine)
// Copyright (C) 2026 Intel Corporation

// Permission is hereby granted, free of charge, to any person obtaining a copy
// of this software and associated documentation files (the "Software"),
// to deal in the Software without restriction, including without limitation
// the rights to use, copy, modify, merge, publish, distribute, sublicense,
// and/or sell copies of the Software, and to permit persons to whom
// the Software is furnished to do so, subject to the following conditions:

// The above copyright notice and this permission notice shall be included
// in all copies or substantial portions of the Software.

// THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS
// OR IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
// FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL
// THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES
// OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE,
// ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE
// OR OTHER DEALINGS IN THE SOFTWARE.

#include "tsnc_core.hlsl"
#include "tsnc_inference.hlsl"

// Upper bound on the latent count, matching TSNC_TEXTURE_BUNDLE_MAX_LATENTS on the host.
#define TSNC_DECODE_MAX_LATENTS (4)

// Thread group extents. The host derives the dispatch size from these.
#define TSNC_DECODE_GROUP_WIDTH  (8)
#define TSNC_DECODE_GROUP_HEIGHT (8)

Texture2D       latentSpace[LATENT_COUNT] : register(LATENT_BINDING_SLOT);
TsncBufferReal  layerBiases[LAYER_COUNT]  : register(BIASES_BINDING_SLOT);
TsncBufferReal  layerWeight[LAYER_COUNT]  : register(WEIGHT_BINDING_SLOT);

// Decoded RGBA8 pixels for every output image, packed as image slices of outputWidth * outputHeight.
RWStructuredBuffer<TsncUInt32> outputPixels : register(u0);

SamplerState pointSampler : register(s0);

cbuffer DecodeConstants : register(b0)
{
    TsncUInt32 g_outputWidth;
    TsncUInt32 g_outputHeight;
    TsncUInt32 g_outputImageCount;
    TsncUInt32 g_reserved;

    // Per latent: x = first mip level, y = second mip level, z = blend factor between them.
    TsncFloat4 g_latentMipSelection[TSNC_DECODE_MAX_LATENTS];
};

// Quantize to RGBA8 using the same rounding the host decoder applies, so both backends agree.
TsncUInt32 tsncPackColor(TSNC_PARAMETER_IN TsncFloat3 color)
{
    const TsncFloat3 quantized = floor(saturate(color) * 255.0f + 0.5f);

    return (TsncUInt32)quantized.x | ((TsncUInt32)quantized.y << 8) | ((TsncUInt32)quantized.z << 16) | (255u << 24);
}

[numthreads(TSNC_DECODE_GROUP_WIDTH, TSNC_DECODE_GROUP_HEIGHT, 1)]
void CSMain(uint3 dispatchThreadId : SV_DispatchThreadID)
{
    if ((dispatchThreadId.x >= g_outputWidth) || (dispatchThreadId.y >= g_outputHeight))
    {
        return;
    }

    TsncModel model;

    [unroll]
    for (TsncUInt32 layerIndex = 0u; layerIndex < LAYER_COUNT; ++layerIndex)
    {
        model.layers[layerIndex].biasesBuffer = layerBiases[layerIndex];
        model.layers[layerIndex].weightBuffer = layerWeight[layerIndex];
    }

    TsncChannels channels;

    for (TsncUInt32 clearIndex = 0u; clearIndex < TSNC_MAX_CHANNELS; ++clearIndex)
    {
        channels.data[clearIndex] = (TsncReal)0.0f;
    }

    // Pixel-centre mapping into the output surface. Point sampling with clamp addressing then
    // selects the covering texel at each latent's own resolution.
    const TsncFloat2 sampleUv = TsncFloat2(((float)dispatchThreadId.x + 0.5f) / (float)g_outputWidth, ((float)dispatchThreadId.y + 0.5f) / (float)g_outputHeight);

    [unroll]
    for (TsncUInt32 latentIndex = 0u; latentIndex < LATENT_COUNT; ++latentIndex)
    {
        const TsncFloat4 mipSelection = g_latentMipSelection[latentIndex];
        const TsncFloat4 mip0Sample   = latentSpace[latentIndex].SampleLevel(pointSampler, sampleUv, mipSelection.x);
        const TsncFloat4 mip1Sample   = latentSpace[latentIndex].SampleLevel(pointSampler, sampleUv, mipSelection.y);

        // Blend in 8-bit space to match the host decoder exactly.
        const TsncFloat4 blendedSample = floor(lerp(mip0Sample, mip1Sample, mipSelection.z) * 255.0f + 0.5f) * (1.0f / 255.0f);

        tsncSetChannelData(channels, (latentIndex * 3u) + 0u, (TsncReal)blendedSample.r);
        tsncSetChannelData(channels, (latentIndex * 3u) + 1u, (TsncReal)blendedSample.g);
        tsncSetChannelData(channels, (latentIndex * 3u) + 2u, (TsncReal)blendedSample.b);
    }

    tsncDecode(channels, model);

    const TsncUInt32 imageStride = g_outputWidth * g_outputHeight;
    const TsncUInt32 pixelIndex  = (dispatchThreadId.y * g_outputWidth) + dispatchThreadId.x;

    [unroll]
    for (TsncUInt32 imageIndex = 0u; imageIndex < OUTPUT_IMAGE_COUNT; ++imageIndex)
    {
        const TsncUInt32 channelOffset = imageIndex * 3u;
        const TsncFloat3 color         = TsncFloat3((float)channels.data[channelOffset + 0u], (float)channels.data[channelOffset + 1u], (float)channels.data[channelOffset + 2u]);

        outputPixels[(imageIndex * imageStride) + pixelIndex] = tsncPackColor(color);
    }
}
