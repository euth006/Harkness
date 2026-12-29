// Anuncia o receptor na rede local pelo próprio Windows, sem o Bonjour da Apple.
#pragma once
#include <winsock2.h>
#include <windows.h>
#include <windns.h>
#include <string>
#include <utility>
#include <vector>

using Textos = std::vector<std::pair<std::wstring, std::wstring>>;

class Anuncio {
public:
    ~Anuncio();
    Anuncio() = default;
    Anuncio(const Anuncio&) = delete;
    Anuncio& operator=(const Anuncio&) = delete;

    // tipo: "_airplay._tcp". Vale para todas as redes do PC. Devolve 0 ou o erro do Windows.
    DWORD publicar(std::wstring instancia, const std::wstring& tipo, WORD porta, const Textos& textos);
    void retirar();

private:
    std::vector<PDNS_SERVICE_INSTANCE> ativos_;
};
