#include <d3d12.h>
#include <cstdio>
#pragma comment(lib,"d3d12.lib")
int main(){ ID3D12Device* d=nullptr; HRESULT h=D3D12CreateDevice(nullptr,D3D_FEATURE_LEVEL_11_0,IID_PPV_ARGS(&d)); printf("device %08lx\n",h); if(!d) return 1;
 for(int f=0;f<2;f++){ D3D12_COMMAND_QUEUE_DESC q{}; q.Type=D3D12_COMMAND_LIST_TYPE_COMPUTE; q.Flags=f?D3D12_COMMAND_QUEUE_FLAG_DISABLE_GPU_TIMEOUT:D3D12_COMMAND_QUEUE_FLAG_NONE; ID3D12CommandQueue* c=nullptr; h=d->CreateCommandQueue(&q,IID_PPV_ARGS(&c)); printf("queue flag=%s -> %08lx\n", f?"DISABLE_GPU_TIMEOUT":"NONE", h); if(c) c->Release(); }
 D3D12_FEATURE_DATA_SHADER_MODEL sm{D3D_SHADER_MODEL_6_6}; h=d->CheckFeatureSupport(D3D12_FEATURE_SHADER_MODEL,&sm,sizeof sm); printf("SM check %08lx highest=0x%x\n",h,sm.HighestShaderModel); d->Release(); }
