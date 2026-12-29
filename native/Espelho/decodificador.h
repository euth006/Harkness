// H.264 do iPhone em quadros, pela placa de vídeo ou pelo processador.
#pragma once
#include <d3d11.h>
#include <cstdint>
#include <memory>
#include <thread>
#include <vector>
extern "C" {
#include <libavcodec/avcodec.h>
}

class Decodificador {
public:
    enum Modo { Automatico, Gpu, Software };
    ~Decodificador();
    Decodificador();
    Decodificador(const Decodificador&) = delete;
    Decodificador& operator=(const Decodificador&) = delete;

    void placa(ID3D11Device* d) { placa_ = d; }
    void preferir(Modo m) { modo_ = m; }  // Vale a partir da próxima configuração.
    void configurar(const uint8_t* dados, size_t n);
    // Entrega o quadro mais novo do pacote, ou nullptr. Vale até a próxima chamada.
    // O pts do quadro é o do pacote dele: mostra se o decodificador segura imagens.
    const AVFrame* quadro(const uint8_t* dados, size_t n, int64_t pts);
    void fechar();
    bool gpu() const;

private:
    struct Dados { std::vector<uint8_t> bytes; int64_t pts; };
    using Pacote = std::shared_ptr<const Dados>;
    struct Motor;
    struct Subida;
    void largar();

    ID3D11Device* placa_ = nullptr;
    Modo modo_ = Automatico;
    bool novo_ = false;
    std::vector<uint8_t> config_;
    std::unique_ptr<Motor> motor_;
    std::shared_ptr<Subida> subida_;  // A placa se preparando em paralelo.
    std::thread linha_;
    std::vector<std::thread> velhas_;
};
