#include "anuncio.h"
#include <algorithm>
#include <memory>

namespace {
constexpr DWORD PRAZO = 10000;

// O Windows pode responder depois do prazo: o pedido só é liberado quando os dois lados terminam.
struct Pedido {
    HANDLE pronto = CreateEventW(nullptr, TRUE, FALSE, nullptr);
    DWORD erro = ERROR_TIMEOUT;
    ~Pedido() { if (pronto) CloseHandle(pronto); }
};

void WINAPI terminou(DWORD erro, PVOID contexto, PDNS_SERVICE_INSTANCE copia) {
    std::unique_ptr<std::shared_ptr<Pedido>> p(static_cast<std::shared_ptr<Pedido>*>(contexto));
    if (copia) DnsServiceFreeInstance(copia);
    (*p)->erro = erro;
    SetEvent((*p)->pronto);
}

using Chamada = DWORD(WINAPI*)(PDNS_SERVICE_REGISTER_REQUEST, PDNS_SERVICE_CANCEL);

DWORD pedir(Chamada chamada, PDNS_SERVICE_INSTANCE servico) {
    auto p = std::make_shared<Pedido>();
    if (!p->pronto) return GetLastError();
    auto contexto = std::make_unique<std::shared_ptr<Pedido>>(p);
    DNS_SERVICE_REGISTER_REQUEST r{};
    r.Version = DNS_QUERY_REQUEST_VERSION1;
    r.InterfaceIndex = 0;  // Todas as redes: o iPhone pode estar no Wi-Fi, no cabo ou no ponto de acesso do PC.
    r.pServiceInstance = servico;
    r.pRegisterCompletionCallback = terminou;
    r.pQueryContext = contexto.get();
    const DWORD erro = chamada(&r, nullptr);
    if (erro != DNS_REQUEST_PENDING) return erro ? erro : ERROR_INVALID_FUNCTION;
    contexto.release();
    return WaitForSingleObject(p->pronto, PRAZO) == WAIT_OBJECT_0 ? p->erro : ERROR_TIMEOUT;
}

std::wstring nome_do_pc() {
    wchar_t nome[256];
    DWORD n = ARRAYSIZE(nome);
    return GetComputerNameExW(ComputerNameDnsHostname, nome, &n) ? std::wstring(nome, n) : L"harkness";
}
}

DWORD Anuncio::publicar(std::wstring instancia, const std::wstring& tipo, WORD porta, const Textos& textos) {
    std::replace(instancia.begin(), instancia.end(), L'.', L' ');  // O ponto separaria o nome em dois.
    std::vector<PCWSTR> chaves, valores;
    for (const auto& [chave, valor] : textos) {
        chaves.push_back(chave.c_str());
        valores.push_back(valor.c_str());
    }
    const std::wstring nome = instancia + L"." + tipo + L".local", pc = nome_do_pc() + L".local";
    auto servico = DnsServiceConstructInstance(nome.c_str(), pc.c_str(), nullptr, nullptr, porta, 0, 0,
                                               static_cast<DWORD>(chaves.size()), chaves.data(), valores.data());
    if (!servico) return ERROR_INVALID_PARAMETER;
    const DWORD erro = pedir(DnsServiceRegister, servico);
    if (erro) DnsServiceFreeInstance(servico);
    else ativos_.push_back(servico);
    return erro;
}

void Anuncio::retirar() {
    for (auto servico : ativos_) {
        pedir(DnsServiceDeRegister, servico);
        DnsServiceFreeInstance(servico);
    }
    ativos_.clear();
}

Anuncio::~Anuncio() { retirar(); }
