#include "tela.h"
#include <d3dcompiler.h>
#include <wincodec.h>
#include <algorithm>
#include <cstring>
extern "C" {
#include <libavutil/frame.h>
}
using Microsoft::WRL::ComPtr;

namespace {
const char SHADER[] = R"(
Texture2D t0 : register(t0);
Texture2D t1 : register(t1);
SamplerState s : register(s0);
cbuffer Cores : register(b0) { float brilho, contraste, saturacao, gama; }
cbuffer Faixa : register(b1) { float4 y; float4 uv; }  // y: soma, ganho; uv: Cr>R, Cb>G, Cr>G, Cb>B
struct V { float4 p : SV_Position; float2 t : TEXCOORD; };
V vs(uint i : SV_VertexID) {
    V v; v.t = float2((i << 1) & 2, i & 2);
    v.p = float4(v.t * float2(2, -2) + float2(-1, 1), 0, 1); return v;
}
float4 yuv(V v) : SV_Target {
    float l = (t0.Sample(s, v.t).r + y.x) * y.y;
    float2 c = t1.Sample(s, v.t).rg - 128.0 / 255.0;
    return float4(saturate(float3(l + uv.x * c.y, l + uv.y * c.x + uv.z * c.y, l + uv.w * c.x)), 1);
}
float4 cor(V v) : SV_Target {
    float3 c = t0.Sample(s, v.t).rgb;
    c = lerp(dot(c, float3(.2126, .7152, .0722)).xxx, c, saturacao);
    return float4(pow(saturate((c - .5) * contraste + .5 + brilho), 1 / gama), 1);
})";

ComPtr<ID3DBlob> compilar(const char* funcao, const char* tipo) {
    ComPtr<ID3DBlob> b;
    D3DCompile(SHADER, sizeof SHADER - 1, nullptr, nullptr, nullptr, funcao, tipo, D3DCOMPILE_OPTIMIZATION_LEVEL3, 0, &b, nullptr);
    return b;
}
}

bool Tela::criar() {
    const UINT opcoes = D3D11_CREATE_DEVICE_BGRA_SUPPORT;
    if (FAILED(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_HARDWARE, nullptr, opcoes | D3D11_CREATE_DEVICE_VIDEO_SUPPORT, nullptr, 0,
                                 D3D11_SDK_VERSION, &placa_, nullptr, &c_))
        && FAILED(D3D11CreateDevice(nullptr, D3D_DRIVER_TYPE_WARP, nullptr, opcoes, nullptr, 0, D3D11_SDK_VERSION, &placa_, nullptr, &c_)))
        return false;
    ComPtr<ID3D11Multithread> linhas;
    if (SUCCEEDED(c_.As(&linhas))) linhas->SetMultithreadProtected(TRUE);
    ComPtr<IDXGIDevice1> d;
    ComPtr<IDXGIAdapter> a;
    if (FAILED(placa_.As(&d)) || FAILED(d->GetAdapter(&a)) || FAILED(a->GetParent(IID_PPV_ARGS(&fabrica_)))) return false;
    d->SetMaximumFrameLatency(1);
    auto vs = compilar("vs", "vs_4_0"), yuv = compilar("yuv", "ps_4_0"), cor = compilar("cor", "ps_4_0");
    if (!vs || !yuv || !cor
        || FAILED(placa_->CreateVertexShader(vs->GetBufferPointer(), vs->GetBufferSize(), nullptr, &vs_))
        || FAILED(placa_->CreatePixelShader(yuv->GetBufferPointer(), yuv->GetBufferSize(), nullptr, &yuv_))
        || FAILED(placa_->CreatePixelShader(cor->GetBufferPointer(), cor->GetBufferSize(), nullptr, &cor_))) return false;
    CD3D11_SAMPLER_DESC f(D3D11_DEFAULT);
    f.Filter = D3D11_FILTER_ANISOTROPIC;
    f.MaxAnisotropy = 4;
    CD3D11_BUFFER_DESC b(16, D3D11_BIND_CONSTANT_BUFFER), b2(32, D3D11_BIND_CONSTANT_BUFFER);
    if (FAILED(placa_->CreateSamplerState(&f, &filtro_)) || FAILED(placa_->CreateBuffer(&b, nullptr, &ajuste_))
        || FAILED(placa_->CreateBuffer(&b2, nullptr, &faixa_))) return false;
    cores(0, 100, 100, 100);
    return true;
}

void Tela::alvo(int i, HWND janela) {
    if (alvos_[i].janela == janela) return;
    c_->OMSetRenderTargets(0, nullptr, nullptr);
    alvos_[i] = {};
    alvos_[i].janela = janela;
}

void Tela::cores(int brilho, int contraste, int saturacao, int gama) {
    const float v[4] = {brilho / 100.f, contraste / 100.f, saturacao / 100.f, gama / 100.f};
    c_->UpdateSubresource(ajuste_.Get(), 0, nullptr, v, 0, 0);
}

bool Tela::texturas(UINT l, UINT a, bool nv12) {
    if (imagem_ && l == largura_ && a == altura_ && nv12 == nv12_) return true;
    y_.Reset(), uv_.Reset(), imagem_.Reset();
    const UINT l2 = (l + 1) & ~1u, a2 = (a + 1) & ~1u;
    CD3D11_TEXTURE2D_DESC d(nv12 ? DXGI_FORMAT_NV12 : DXGI_FORMAT_R8_UNORM, nv12 ? l2 : l, nv12 ? a2 : a, 1, 1, D3D11_BIND_SHADER_RESOURCE,
                            nv12 ? D3D11_USAGE_DEFAULT : D3D11_USAGE_DYNAMIC, nv12 ? 0 : D3D11_CPU_ACCESS_WRITE);
    if (FAILED(placa_->CreateTexture2D(&d, nullptr, &y_))) return false;
    CD3D11_SHADER_RESOURCE_VIEW_DESC vy(D3D11_SRV_DIMENSION_TEXTURE2D, DXGI_FORMAT_R8_UNORM), vuv(D3D11_SRV_DIMENSION_TEXTURE2D, DXGI_FORMAT_R8G8_UNORM);
    if (nv12) uv_ = y_;
    else {
        CD3D11_TEXTURE2D_DESC duv(DXGI_FORMAT_R8G8_UNORM, l2 / 2, a2 / 2, 1, 1, D3D11_BIND_SHADER_RESOURCE, D3D11_USAGE_DYNAMIC, D3D11_CPU_ACCESS_WRITE);
        if (FAILED(placa_->CreateTexture2D(&duv, nullptr, &uv_))) return false;
    }
    // Níveis menores já prontos: a prévia pequena não fica serrilhada.
    CD3D11_TEXTURE2D_DESC di(DXGI_FORMAT_B8G8R8A8_UNORM, l, a, 1, 0, D3D11_BIND_SHADER_RESOURCE | D3D11_BIND_RENDER_TARGET);
    di.MiscFlags = D3D11_RESOURCE_MISC_GENERATE_MIPS;
    if (FAILED(placa_->CreateShaderResourceView(y_.Get(), &vy, ver_y_.ReleaseAndGetAddressOf()))
        || FAILED(placa_->CreateShaderResourceView(uv_.Get(), &vuv, ver_uv_.ReleaseAndGetAddressOf()))
        || FAILED(placa_->CreateTexture2D(&di, nullptr, &imagem_))
        || FAILED(placa_->CreateShaderResourceView(imagem_.Get(), nullptr, ver_imagem_.ReleaseAndGetAddressOf()))
        || FAILED(placa_->CreateRenderTargetView(imagem_.Get(), nullptr, alvo_imagem_.ReleaseAndGetAddressOf()))) {
        imagem_.Reset();
        return false;
    }
    largura_ = l, altura_ = a, nv12_ = nv12;
    return true;
}

void Tela::passar(ID3D11RenderTargetView* v, float x, float y, float l, float a, ID3D11PixelShader* ps) {
    const D3D11_VIEWPORT janela{x, y, l, a, 0, 1};
    ID3D11Buffer* b[] = {ajuste_.Get(), faixa_.Get()};
    c_->OMSetRenderTargets(1, &v, nullptr);
    c_->RSSetViewports(1, &janela);
    c_->IASetPrimitiveTopology(D3D11_PRIMITIVE_TOPOLOGY_TRIANGLELIST);
    c_->VSSetShader(vs_.Get(), nullptr, 0);
    c_->PSSetShader(ps, nullptr, 0);
    c_->PSSetSamplers(0, 1, filtro_.GetAddressOf());
    c_->PSSetConstantBuffers(0, 2, b);
    c_->Draw(3, 0);
    ID3D11ShaderResourceView* nada[2] = {};
    c_->PSSetShaderResources(0, 2, nada);
    c_->OMSetRenderTargets(0, nullptr, nullptr);
}

bool Tela::carregar(const AVFrame& q) {
    const UINT l = static_cast<UINT>(q.width), a = static_cast<UINT>(q.height);
    const bool gpu = q.format == AV_PIX_FMT_D3D11;
    if (!l || !a || (!gpu && q.format != AV_PIX_FMT_YUV420P && q.format != AV_PIX_FMT_YUVJ420P) || !texturas(l, a, gpu)) return false;
    if (gpu) {
        const D3D11_BOX caixa{0, 0, 0, (l + 1) & ~1u, (a + 1) & ~1u, 1};
        c_->CopySubresourceRegion(y_.Get(), 0, 0, 0, 0, reinterpret_cast<ID3D11Texture2D*>(q.data[0]),
                                  static_cast<UINT>(reinterpret_cast<intptr_t>(q.data[1])), &caixa);
    } else {
        D3D11_MAPPED_SUBRESOURCE m;
        if (FAILED(c_->Map(y_.Get(), 0, D3D11_MAP_WRITE_DISCARD, 0, &m))) return false;
        for (UINT i = 0; i < a; i++) std::memcpy(static_cast<uint8_t*>(m.pData) + i * m.RowPitch, q.data[0] + static_cast<ptrdiff_t>(i) * q.linesize[0], l);
        c_->Unmap(y_.Get(), 0);
        if (FAILED(c_->Map(uv_.Get(), 0, D3D11_MAP_WRITE_DISCARD, 0, &m))) return false;
        for (UINT i = 0; i < (a + 1) / 2; i++) {
            auto* o = static_cast<uint8_t*>(m.pData) + i * m.RowPitch;
            const uint8_t *u = q.data[1] + static_cast<ptrdiff_t>(i) * q.linesize[1], *v = q.data[2] + static_cast<ptrdiff_t>(i) * q.linesize[2];
            for (UINT k = 0; k < (l + 1) / 2; k++) o[2 * k] = u[k], o[2 * k + 1] = v[k];
        }
        c_->Unmap(uv_.Get(), 0);
    }
    const bool cheia = q.color_range == AVCOL_RANGE_JPEG || q.format == AV_PIX_FMT_YUVJ420P;
    const bool sd = q.colorspace == AVCOL_SPC_SMPTE170M || q.colorspace == AVCOL_SPC_BT470BG;
    const float kr = sd ? .299f : .2126f, kb = sd ? .114f : .0722f, kg = 1 - kr - kb, g = cheia ? 1.f : 255.f / 224;
    const float f[8] = {cheia ? 0.f : -16.f / 255, cheia ? 1.f : 255.f / 219, 0, 0,
                        2 * (1 - kr) * g, -2 * kb * (1 - kb) / kg * g, -2 * kr * (1 - kr) / kg * g, 2 * (1 - kb) * g};
    c_->UpdateSubresource(faixa_.Get(), 0, nullptr, f, 0, 0);
    ID3D11ShaderResourceView* v[] = {ver_y_.Get(), ver_uv_.Get()};
    c_->PSSetShaderResources(0, 2, v);
    passar(alvo_imagem_.Get(), 0, 0, static_cast<float>(l), static_cast<float>(a), yuv_.Get());
    c_->GenerateMips(ver_imagem_.Get());
    return true;
}

void Tela::desenhar() {
    for (auto& t : alvos_) {
        RECT r;
        if (!t.janela || !imagem_ || !GetClientRect(t.janela, &r) || r.right < 1 || r.bottom < 1) continue;
        const UINT l = static_cast<UINT>(r.right), a = static_cast<UINT>(r.bottom);
        if (!t.troca) {
            DXGI_SWAP_CHAIN_DESC1 d{};
            d.Width = l, d.Height = a, d.Format = DXGI_FORMAT_B8G8R8A8_UNORM, d.SampleDesc.Count = 1;
            d.BufferUsage = DXGI_USAGE_RENDER_TARGET_OUTPUT, d.BufferCount = 2, d.SwapEffect = DXGI_SWAP_EFFECT_FLIP_DISCARD;
            d.Scaling = DXGI_SCALING_NONE;
            if (FAILED(fabrica_->CreateSwapChainForHwnd(placa_.Get(), t.janela, &d, nullptr, nullptr, &t.troca))) continue;
            fabrica_->MakeWindowAssociation(t.janela, DXGI_MWA_NO_WINDOW_CHANGES | DXGI_MWA_NO_ALT_ENTER);
        } else if (l != t.l || a != t.a) {
            t.vista.Reset();
            if (FAILED(t.troca->ResizeBuffers(0, l, a, DXGI_FORMAT_UNKNOWN, 0))) {
                t.troca.Reset();
                continue;
            }
        }
        t.l = l, t.a = a;
        if (!t.vista) {
            ComPtr<ID3D11Texture2D> fundo;
            if (FAILED(t.troca->GetBuffer(0, IID_PPV_ARGS(&fundo))) || FAILED(placa_->CreateRenderTargetView(fundo.Get(), nullptr, &t.vista))) continue;
        }
        const float preto[4] = {0, 0, 0, 1}, escala = std::min(static_cast<float>(l) / largura_, static_cast<float>(a) / altura_);
        const float fl = largura_ * escala, fa = altura_ * escala;
        c_->ClearRenderTargetView(t.vista.Get(), preto);
        c_->PSSetShaderResources(0, 1, ver_imagem_.GetAddressOf());
        passar(t.vista.Get(), (l - fl) / 2, (a - fa) / 2, fl, fa, cor_.Get());
        const HRESULT h = t.troca->Present(0, 0);
        if (h == DXGI_ERROR_DEVICE_REMOVED || h == DXGI_ERROR_DEVICE_RESET) t.vista.Reset(), t.troca.Reset();
    }
}

bool Tela::salvar(const std::wstring& arquivo) {
    if (!imagem_) return false;
    CD3D11_TEXTURE2D_DESC d(DXGI_FORMAT_B8G8R8A8_UNORM, largura_, altura_, 1, 1, 0, D3D11_USAGE_STAGING, D3D11_CPU_ACCESS_READ);
    ComPtr<ID3D11Texture2D> copia;
    D3D11_MAPPED_SUBRESOURCE m;
    if (FAILED(placa_->CreateTexture2D(&d, nullptr, &copia))) return false;
    c_->CopySubresourceRegion(copia.Get(), 0, 0, 0, 0, imagem_.Get(), 0, nullptr);
    if (FAILED(c_->Map(copia.Get(), 0, D3D11_MAP_READ, 0, &m))) return false;
    ComPtr<IWICImagingFactory> w;
    ComPtr<IWICStream> s;
    ComPtr<IWICBitmapEncoder> png;
    ComPtr<IWICBitmapFrameEncode> q;
    ComPtr<IWICBitmap> bits;
    const bool ok = SUCCEEDED(CoCreateInstance(CLSID_WICImagingFactory, nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&w)))
        && SUCCEEDED(w->CreateBitmapFromMemory(largura_, altura_, GUID_WICPixelFormat32bppBGR, m.RowPitch, m.RowPitch * altura_, static_cast<BYTE*>(m.pData), &bits))
        && SUCCEEDED(w->CreateStream(&s)) && SUCCEEDED(s->InitializeFromFilename(arquivo.c_str(), GENERIC_WRITE))
        && SUCCEEDED(w->CreateEncoder(GUID_ContainerFormatPng, nullptr, &png)) && SUCCEEDED(png->Initialize(s.Get(), WICBitmapEncoderNoCache))
        && SUCCEEDED(png->CreateNewFrame(&q, nullptr)) && SUCCEEDED(q->Initialize(nullptr))
        && SUCCEEDED(q->WriteSource(bits.Get(), nullptr)) && SUCCEEDED(q->Commit()) && SUCCEEDED(png->Commit());
    c_->Unmap(copia.Get(), 0);
    return ok;
}
