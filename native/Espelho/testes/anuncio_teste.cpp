// anuncio.exe <nome> <porta raop> <porta airplay> <id em 12 dígitos>: anuncia até a entrada fechar.
#include "../anuncio.h"
#include <cstdio>

int wmain(int n, wchar_t** a) {
    if (n != 5) return 2;
    std::wstring id = a[4], maiusculo = id, separado;
    CharUpperBuffW(maiusculo.data(), static_cast<DWORD>(maiusculo.size()));
    for (size_t i = 0; i < id.size(); i += 2) separado += (i ? L":" : L"") + id.substr(i, 2);
    Anuncio anuncio;
    DWORD erro = anuncio.publicar(maiusculo + L"@" + a[1], L"_raop._tcp", static_cast<WORD>(_wtoi(a[2])),
                                  {{L"txtvers", L"1"}, {L"cn", L"0,1,2,3"}});
    if (!erro) erro = anuncio.publicar(a[1], L"_airplay._tcp", static_cast<WORD>(_wtoi(a[3])), {{L"deviceid", separado}});
    if (erro) std::printf("erro %lu\n", erro);
    else std::puts("pronto");
    std::fflush(stdout);
    while (!erro && std::getchar() != EOF) {}
    return erro != 0;
}
