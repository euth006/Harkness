// Desenha o quadro na prévia do Harkness e na janela separada, com Direct3D 11.
#pragma once
#include <d3d11_4.h>
#include <dxgi1_3.h>
#include <wrl/client.h>
#include <string>

struct AVFrame;

class Tela {
public:
    bool criar();
    ID3D11Device* placa() const { return placa_.Get(); }
    void alvo(int i, HWND janela);  // 0: prévia; 1: janela separada. nullptr desliga.
    void cores(int brilho, int contraste, int saturacao, int gama);
    bool carregar(const AVFrame& q);
    void desenhar();
    bool salvar(const std::wstring& arquivo);
    UINT largura() const { return largura_; }
    UINT altura() const { return altura_; }

private:
    template <class T> using P = Microsoft::WRL::ComPtr<T>;
    struct Alvo {
        HWND janela = nullptr;
        P<IDXGISwapChain1> troca;
        P<ID3D11RenderTargetView> vista;
        UINT l = 0, a = 0;
    };
    bool texturas(UINT l, UINT a, bool nv12);
    void passar(ID3D11RenderTargetView* v, float x, float y, float l, float a, ID3D11PixelShader* ps);

    P<ID3D11Device> placa_;
    P<ID3D11DeviceContext> c_;
    P<IDXGIFactory2> fabrica_;
    P<ID3D11VertexShader> vs_;
    P<ID3D11PixelShader> yuv_, cor_;
    P<ID3D11SamplerState> filtro_;
    P<ID3D11Buffer> ajuste_, faixa_;
    P<ID3D11Texture2D> y_, uv_, imagem_;
    P<ID3D11ShaderResourceView> ver_y_, ver_uv_, ver_imagem_;
    P<ID3D11RenderTargetView> alvo_imagem_;
    Alvo alvos_[2];
    UINT largura_ = 0, altura_ = 0;
    bool nv12_ = false;
};
