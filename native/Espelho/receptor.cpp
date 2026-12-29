#include "receptor.h"
#include <bcrypt.h>
#include <dpapi.h>
#include <ws2tcpip.h>
#include <iphlpapi.h>
#include <array>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <vector>
extern "C" {
#include "airplay.h"
#include "raop.h"
}
#include "dnssdint.h"
#include "global.h"

namespace {
using Semente = std::array<unsigned char, 32>;
using Endereco = std::array<unsigned char, 6>;

std::string utf8(const std::wstring& t) {
    std::string s(WideCharToMultiByte(CP_UTF8, 0, t.data(), static_cast<int>(t.size()), nullptr, 0, nullptr, nullptr), 0);
    WideCharToMultiByte(CP_UTF8, 0, t.data(), static_cast<int>(t.size()), s.data(), static_cast<int>(s.size()), nullptr, nullptr);
    return s;
}

std::wstring largo(const char* t) {
    if (!t || !*t) return {};
    std::wstring s(MultiByteToWideChar(CP_UTF8, 0, t, -1, nullptr, 0), 0);
    MultiByteToWideChar(CP_UTF8, 0, t, -1, s.data(), static_cast<int>(s.size()));
    s.pop_back();
    return s;
}

// A identidade do receptor fica guardada, protegida pela conta do Windows: sem ela o iPhone
// veria um aparelho novo a cada abertura.
bool identidade(const std::wstring& pasta, Semente& semente) {
    const std::filesystem::path arquivo = std::filesystem::path(pasta) / L"espelho.bin";
    std::ifstream f(arquivo, std::ios::binary);
    std::vector<char> lido((std::istreambuf_iterator<char>(f)), {});
    DATA_BLOB dentro{static_cast<DWORD>(lido.size()), reinterpret_cast<BYTE*>(lido.data())}, fora{};
    if (!lido.empty() && CryptUnprotectData(&dentro, nullptr, nullptr, nullptr, nullptr, CRYPTPROTECT_UI_FORBIDDEN, &fora)) {
        const bool certa = fora.cbData == semente.size();
        if (certa) std::copy_n(fora.pbData, semente.size(), semente.begin());
        LocalFree(fora.pbData);
        if (certa) return true;
    }
    if (BCryptGenRandom(nullptr, semente.data(), static_cast<ULONG>(semente.size()), BCRYPT_USE_SYSTEM_PREFERRED_RNG)) return false;
    dentro = {static_cast<DWORD>(semente.size()), semente.data()};
    if (CryptProtectData(&dentro, L"Harkness Espelho", nullptr, nullptr, nullptr, CRYPTPROTECT_UI_FORBIDDEN, &fora)) {
        std::error_code erro;
        std::filesystem::create_directories(pasta, erro);
        std::ofstream(arquivo, std::ios::binary).write(reinterpret_cast<char*>(fora.pbData), fora.cbData);
        LocalFree(fora.pbData);
    }
    return true;
}

// Endereço local inventado a partir da identidade: não expõe o da placa de rede.
Endereco endereco(const Semente& semente) {
    unsigned char resumo[32]{};
    BCryptHash(BCRYPT_SHA256_ALG_HANDLE, nullptr, 0, const_cast<PUCHAR>(semente.data()), static_cast<ULONG>(semente.size()),
               resumo, sizeof resumo);
    Endereco e;
    std::copy_n(resumo, e.size(), e.begin());
    e[0] = static_cast<unsigned char>((e[0] | 2) & ~1);
    return e;
}

std::wstring hexa(const Endereco& e, const wchar_t* formato, const wchar_t* meio) {
    std::wstring s;
    for (auto b : e) {
        wchar_t par[3];
        swprintf_s(par, formato, b);
        s += (s.empty() ? L"" : meio) + std::wstring(par);
    }
    return s;
}

Ouvinte& de(void* p) { return *static_cast<Ouvinte*>(p); }

bool mesmo_ip(const sockaddr* a, const sockaddr* b) {
    if (a->sa_family != b->sa_family) return false;
    if (a->sa_family == AF_INET)
        return reinterpret_cast<const sockaddr_in*>(a)->sin_addr.s_addr == reinterpret_cast<const sockaddr_in*>(b)->sin_addr.s_addr;
    return !memcmp(&reinterpret_cast<const sockaddr_in6*>(a)->sin6_addr, &reinterpret_cast<const sockaddr_in6*>(b)->sin6_addr, 16);
}

// Com Wi-Fi e cabo na mesma rede, é o iPhone que escolhe. Pelo Wi-Fi do PC o vídeo passa duas vezes pelo ar.
void olhar_rede(Ouvinte& o, const sockaddr* local) {
    ULONG n = 32768;
    std::vector<uint8_t> memoria(n);
    auto* lista = reinterpret_cast<IP_ADAPTER_ADDRESSES*>(memoria.data());
    const ULONG pedir = GAA_FLAG_INCLUDE_GATEWAYS | GAA_FLAG_SKIP_ANYCAST | GAA_FLAG_SKIP_MULTICAST | GAA_FLAG_SKIP_DNS_SERVER;
    if (GetAdaptersAddresses(AF_UNSPEC, pedir, nullptr, lista, &n)) return;
    ULONG tipo = 0;
    const sockaddr *saida = nullptr;
    for (auto* a = lista; a; a = a->Next)
        for (auto* u = a->FirstUnicastAddress; u; u = u->Next)
            if (mesmo_ip(u->Address.lpSockaddr, local)) {
                tipo = a->IfType;
                saida = a->FirstGatewayAddress ? a->FirstGatewayAddress->Address.lpSockaddr : nullptr;
            }
    bool cabo = false;  // Outra placa, com fio, que sai pelo mesmo roteador.
    for (auto* a = lista; a && saida; a = a->Next)
        cabo |= a->OperStatus == IfOperStatusUp && a->IfType == IF_TYPE_ETHERNET_CSMACD && a->FirstGatewayAddress
            && mesmo_ip(a->FirstGatewayAddress->Address.lpSockaddr, saida);
    o.rede(tipo == IF_TYPE_IEEE80211 ? L"wifi" : tipo == IF_TYPE_ETHERNET_CSMACD ? L"cabo" : L"outra", tipo == IF_TYPE_IEEE80211 && cabo);
}

#define W2(x) L##x
#define W(x) W2(x)
}

std::wstring Receptor::iniciar(const std::wstring& nome, unsigned largura, unsigned altura, unsigned fps,
                               const std::wstring& pasta, bool anunciar) {
    Semente semente;
    if (!identidade(pasta, semente)) return L"O Windows não criou a identidade do receptor.";
    const Endereco id = endereco(semente);
    const auto* mac = reinterpret_cast<const char*>(id.data());

    raop_callbacks_t c{};
    c.cls = &ouvinte_;
    c.connected = [](void* p, const char* n, const char*) { de(p).conectou(largo(n)); };
    c.pairing_request = [](void* p, const char*, const char*, const char* modelo, const char*, const char* sistema, const char*,
                           const char*, const char*) {
        de(p).aparelho(largo(modelo), largo(sistema));
        return 1;
    };
    c.disconnected = [](void* p, const char*, const char*) { de(p).desconectou(); };
    c.video_process = [](void* p, h264_decode_struct* d, const char*, const char*) {
        if (d->data_len <= 4) return;
        const bool config = (d->data[4] & 31) == 7;
        if (config) olhar_rede(de(p), static_cast<const sockaddr*>(d->local));
        de(p).video(d->data, static_cast<size_t>(d->data_len), config, d->lag_us < 0 ? -1 : d->lag_us / 1000.);
    };
    c.audio_process = [](void* p, pcm_data_struct* d, const char*, const char*) {
        if (d->bits_per_sample == 16 && d->channels)
            de(p).som(reinterpret_cast<const int16_t*>(d->data), static_cast<size_t>(d->data_len) / 2 / d->channels, d->sample_rate, d->channels);
    };
    c.video_set_sender_paused = [](void* p, int pausado, const char*, const char*) { de(p).pausou(pausado != 0); };
    c.audio_flush = [](void* p, void*, const char*, const char*) { de(p).limpar_som(); };
    c.audio_set_volume = [](void* p, void*, float db, const char*, const char*) { de(p).volume(db); };

    airplay_ = airplay_init_with_seed(10, semente.data());
    raop_ = raop_init_with_seed(10, &c, semente.data());
    SecureZeroMemory(semente.data(), semente.size());
    if (!airplay_ || !raop_) return L"O receptor AirPlay não iniciou.";
    raop_set_log_level(raop_, RAOP_LOG_ERR);
    airplay_set_log_level(airplay_, RAOP_LOG_ERR);
    raop_set_display_size(raop_, largura, altura);
    raop_set_display_fps(raop_, fps);
    raop_set_identity(raop_, utf8(nome).c_str(), mac, static_cast<int>(id.size()));

    // Primeiro as portas de costume; se outro programa as usa, qualquer uma livre.
    int r = 0;
    for (const unsigned short porta : std::initializer_list<unsigned short>{5001, 0}) {
        porta_ = porta;
        raop_set_port(raop_, porta);
        if ((r = raop_start(raop_, &porta_)) == 1) break;
    }
    if (r != 1) return L"Nenhuma porta de rede livre para o AirPlay.";
    raop_set_port(raop_, porta_);
    for (const unsigned short porta : std::initializer_list<unsigned short>{7001, 0}) {
        porta_airplay_ = porta;
        if ((r = airplay_start(airplay_, &porta_airplay_, mac, static_cast<int>(id.size()))) == 1) break;
    }
    if (r != 1) return L"Nenhuma porta de rede livre para o AirPlay.";
    if (!anunciar) return {};

    wchar_t recursos[32];
    swprintf_s(recursos, L"0x%X,0x%X", GLOBAL_FEATURES_1, GLOBAL_FEATURES_2);
    DWORD erro = anuncio_.publicar(hexa(id, L"%02X", L"") + L"@" + nome, L"_raop._tcp", porta_, {
        {L"txtvers", W(RAOP_TXTVERS)}, {L"ch", W(RAOP_CH)}, {L"cn", W(RAOP_CN)}, {L"et", W(RAOP_ET)}, {L"sv", W(RAOP_SV)},
        {L"da", W(RAOP_DA)}, {L"sr", W(RAOP_SR)}, {L"ss", W(RAOP_SS)}, {L"pw", L"false"}, {L"vn", W(RAOP_VN)},
        {L"tp", W(RAOP_TP)}, {L"md", W(RAOP_MD)}, {L"vs", W(GLOBAL_VERSION)}, {L"sm", W(RAOP_SM)}, {L"ek", W(RAOP_EK)},
        {L"sf", W(RAOP_SF)}, {L"ft", recursos}, {L"am", W(GLOBAL_MODEL)}});
    if (!erro) erro = anuncio_.publicar(nome, L"_airplay._tcp", porta_airplay_, {
        {L"srcvers", W(GLOBAL_VERSION)}, {L"deviceid", hexa(id, L"%02x", L":")}, {L"features", recursos},
        {L"model", W(GLOBAL_MODEL)}, {L"flags", W(RAOP_SF)}, {L"pw", L"false"}, {L"vv", W(RAOP_VV)}});
    if (erro) return L"O Windows não anunciou o receptor na rede (erro " + std::to_wstring(erro) + L").";
    return {};
}

void Receptor::parar() {
    anuncio_.retirar();  // Primeiro some da rede; depois encerra as conexões.
    if (airplay_) airplay_destroy(airplay_);
    if (raop_) raop_destroy(raop_);
    airplay_ = nullptr;
    raop_ = nullptr;
}
