// Recebe o AirPlay do iPhone: protocolo da biblioteca em terceiros/airplay, anúncio e identidade nossos.
#pragma once
#include "anuncio.h"
#include <cstdint>
#include <string>

struct airplay_s;
struct raop_s;

// Chamado pelas linhas de rede: nenhum destes pode demorar.
struct Ouvinte {
    virtual void conectou(const std::wstring& aparelho) = 0;
    virtual void aparelho(const std::wstring& modelo, const std::wstring& sistema) = 0;  // Ex.: iPhone16,1 e 27.0.
    virtual void desconectou() = 0;
    // caminho: ms desde o carimbo do iPhone até a chegada, ou -1.
    virtual void video(const uint8_t* dados, size_t n, bool config, double caminho) = 0;
    virtual void rede(const std::wstring& tipo, bool cabo_disponivel) = 0;
    virtual void som(const int16_t* amostras, size_t quadros, unsigned taxa, unsigned canais) = 0;
    virtual void limpar_som() = 0;
    virtual void volume(float db) = 0;
    virtual void pausou(bool pausado) = 0;
protected:
    ~Ouvinte() = default;
};

class Receptor {
public:
    explicit Receptor(Ouvinte& ouvinte) : ouvinte_(ouvinte) {}
    ~Receptor() { parar(); }
    Receptor(const Receptor&) = delete;
    Receptor& operator=(const Receptor&) = delete;

    // Devolve o motivo da falha, ou vazio.
    std::wstring iniciar(const std::wstring& nome, unsigned largura, unsigned altura, unsigned fps,
                         const std::wstring& pasta, bool anunciar);
    void parar();
    unsigned short porta() const { return porta_; }
    unsigned short porta_airplay() const { return porta_airplay_; }

private:
    Ouvinte& ouvinte_;
    raop_s* raop_ = nullptr;
    airplay_s* airplay_ = nullptr;
    Anuncio anuncio_;
    unsigned short porta_ = 0, porta_airplay_ = 0;
};
