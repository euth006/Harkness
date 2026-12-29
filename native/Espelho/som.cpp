#include "som.h"
#include <audioclient.h>
#include <mmdeviceapi.h>
#include <wrl/client.h>
#include <algorithm>
#include <cmath>
#include <string>
using Microsoft::WRL::ComPtr;

namespace {
constexpr double ALVO = .08;    // Folga contra a oscilação do Wi-Fi, em segundos.
constexpr double MAXIMO = .3;   // Acima disso o som ficaria atrasado em relação à imagem.
}

Som::Som() : fim_(CreateEventW(nullptr, TRUE, FALSE, nullptr)), chegou_(CreateEventW(nullptr, FALSE, FALSE, nullptr)),
             linha_([this] { rodar(); }) {}

Som::~Som() {
    SetEvent(fim_);
    linha_.join();
    CloseHandle(fim_);
    CloseHandle(chegou_);
}

void Som::volume_iphone(float db) { iphone_ = db <= -100 ? 0.f : std::pow(10.f, std::min(db, 0.f) / 20.f); }

void Som::tocar(const int16_t* amostras, size_t quadros, unsigned taxa, unsigned canais) {
    if (!taxa || !canais || canais > 2) return;
    {
        std::lock_guard t(trava_);
        if (taxa != taxa_ || canais != canais_) {
            taxa_ = taxa;
            canais_ = canais;
            fila_.assign(static_cast<size_t>(taxa) * canais, 0);
            inicio_ = cheio_ = 0;
            enchendo_ = true;
        }
        const size_t cabe = taxa;
        if (quadros > cabe) return;
        if (cheio_ + quadros > static_cast<size_t>(taxa * MAXIMO)) {  // Atrasou: descarta o mais velho.
            const size_t sobra = std::min(cheio_, cheio_ + quadros - static_cast<size_t>(taxa * ALVO));
            inicio_ = (inicio_ + sobra) % cabe;
            cheio_ -= sobra;
        }
        for (size_t i = 0; i < quadros; i++)
            std::copy_n(amostras + i * canais, canais, &fila_[(inicio_ + cheio_ + i) % cabe * canais]);
        cheio_ += quadros;
    }
    SetEvent(chegou_);
}

void Som::limpar() {
    std::lock_guard t(trava_);
    cheio_ = 0;
    enchendo_ = true;
}

void Som::preencher(int16_t* saida, unsigned quadros) {
    std::lock_guard t(trava_);
    const unsigned taxa = taxa_, canais = canais_;
    std::fill_n(saida, static_cast<size_t>(quadros) * canais, int16_t{0});
    if (enchendo_ && cheio_ < static_cast<size_t>(taxa * ALVO)) return;
    enchendo_ = false;
    // Os relógios do iPhone e da placa nunca batem: acelera ou freia até 0,4%, o que não se ouve.
    const double desvio = (static_cast<double>(cheio_) / taxa - ALVO) / ALVO;
    const double velocidade = std::abs(desvio) < .5 ? 1 : 1 + std::clamp(desvio, -1., 1.) * .004;
    const float alvo = app_ * iphone_;
    for (unsigned i = 0; i < quadros; i++) {
        if (cheio_ < 2) {
            enchendo_ = true;
            return;
        }
        ganho_ += (alvo - ganho_) * .005f;  // Sem estalo ao mudar o volume.
        const size_t a = inicio_ * canais, b = (inicio_ + 1) % taxa * canais;
        for (unsigned k = 0; k < canais; k++)
            saida[i * canais + k] = static_cast<int16_t>(std::lround((fila_[a + k] * (1 - passo_) + fila_[b + k] * passo_) * ganho_));
        passo_ += velocidade;
        while (passo_ >= 1 && cheio_) {
            passo_ -= 1;
            inicio_ = (inicio_ + 1) % taxa;
            cheio_--;
        }
    }
}

// Toca até a saída sumir, a padrão mudar ou o formato mudar. Devolve false para encerrar.
bool Som::dispositivo() {
    ComPtr<IMMDeviceEnumerator> lista;
    ComPtr<IMMDevice> saida;
    ComPtr<IAudioClient> cliente;
    ComPtr<IAudioRenderClient> render;
    const unsigned taxa = taxa_, canais = canais_;
    WAVEFORMATEX f{WAVE_FORMAT_PCM, static_cast<WORD>(canais), taxa, taxa * canais * 2, static_cast<WORD>(canais * 2), 16, 0};
    UINT32 tamanho = 0;
    HANDLE pede = CreateEventW(nullptr, FALSE, FALSE, nullptr);
    std::wstring nome;
    const auto padrao = [&] {
        ComPtr<IMMDevice> d;
        LPWSTR id = nullptr;
        std::wstring n;
        if (lista && SUCCEEDED(lista->GetDefaultAudioEndpoint(eRender, eConsole, &d)) && SUCCEEDED(d->GetId(&id))) n = id;
        CoTaskMemFree(id);
        return n;
    };
    const bool abriu = SUCCEEDED(CoCreateInstance(__uuidof(MMDeviceEnumerator), nullptr, CLSCTX_ALL, IID_PPV_ARGS(&lista)))
        && SUCCEEDED(lista->GetDefaultAudioEndpoint(eRender, eConsole, &saida))
        && SUCCEEDED(saida->Activate(__uuidof(IAudioClient), CLSCTX_ALL, nullptr, &cliente))
        && SUCCEEDED(cliente->Initialize(AUDCLNT_SHAREMODE_SHARED, AUDCLNT_STREAMFLAGS_EVENTCALLBACK
               | AUDCLNT_STREAMFLAGS_AUTOCONVERTPCM | AUDCLNT_STREAMFLAGS_SRC_DEFAULT_QUALITY, 200000, 0, &f, nullptr))
        && SUCCEEDED(cliente->SetEventHandle(pede)) && SUCCEEDED(cliente->GetBufferSize(&tamanho))
        && SUCCEEDED(cliente->GetService(IID_PPV_ARGS(&render))) && SUCCEEDED(cliente->Start());
    bool segue = true;
    if (!abriu) segue = WaitForSingleObject(fim_, 1000) != WAIT_OBJECT_0;  // PC sem saída de som: tenta de novo.
    else nome = padrao();
    ULONGLONG confere = GetTickCount64() + 1000;
    HANDLE espera[] = {fim_, pede};
    while (abriu) {
        const DWORD r = WaitForMultipleObjects(2, espera, FALSE, 2000);
        if (r == WAIT_OBJECT_0) {
            segue = false;
            break;
        }
        if (r == WAIT_TIMEOUT || taxa != taxa_ || canais != canais_) break;
        UINT32 usado = 0;
        BYTE* p = nullptr;
        if (FAILED(cliente->GetCurrentPadding(&usado))) break;
        if (const UINT32 livre = tamanho - usado) {
            if (FAILED(render->GetBuffer(livre, &p))) break;
            preencher(reinterpret_cast<int16_t*>(p), livre);
            if (FAILED(render->ReleaseBuffer(livre, 0))) break;
        }
        if (GetTickCount64() > confere) {
            confere = GetTickCount64() + 1000;
            if (padrao() != nome) break;
        }
    }
    if (abriu) cliente->Stop();
    CloseHandle(pede);
    return segue;
}

void Som::rodar() {
    if (FAILED(CoInitializeEx(nullptr, COINIT_MULTITHREADED))) return;
    HANDLE espera[] = {fim_, chegou_};
    if (WaitForMultipleObjects(2, espera, FALSE, INFINITE) != WAIT_OBJECT_0)
        while (dispositivo()) {}
    CoUninitialize();
}
