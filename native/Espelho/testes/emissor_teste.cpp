// emissor.exe <porta>: finge ser um iPhone neste PC. Lê um pedido por linha e responde "ok" ou "erro".
//   filme <arquivo .h264 com AUD> <fps> | ligar | video L A | foto L A Y U V | som N | volume | pausa 0|1 | info | sair
#include <winsock2.h>
#include <cmath>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>
#include "emissor/fake_sender.h"

using Bytes = std::vector<unsigned char>;

std::vector<Bytes> pecas(const std::string& arquivo) {
    std::ifstream f(arquivo, std::ios::binary);
    const Bytes b((std::istreambuf_iterator<char>(f)), {});
    std::vector<Bytes> r;
    size_t de = 0;
    for (size_t i = 0; i + 3 <= b.size(); i++) {
        const bool fim = i + 3 == b.size(), corte = !b[i] && !b[i + 1] && b[i + 2] == 1;
        if (!fim && !corte) continue;
        size_t ate = fim ? b.size() : i;
        while (!fim && ate > de && !b[ate - 1]) ate--;
        if (de) r.emplace_back(b.begin() + de, b.begin() + ate);
        de = i + 3;
    }
    return r;
}

bool mandar(fake_sender_t* e, const Bytes& nals, int tipo, uint64_t us, bool cifrar) {
    unsigned char h[128]{};
    h[4] = static_cast<unsigned char>(tipo);
    if (tipo == 1) h[6] = 0x16, h[7] = 1;
    const uint64_t ntp = ((us / 1000000 + 1) << 32) | (us % 1000000 * 4295);
    std::memcpy(h + 8, &ntp, 8);
    return fake_sender_send_mirror_packet(e, h, nals.data(), static_cast<int>(nals.size()), cifrar) == 0;
}

// Transmite como o iPhone: a configuração uma vez, depois um quadro a cada 1/fps.
bool filme(fake_sender_t* e, const std::string& arquivo, int fps) {
    Bytes sps, pps, quadro;
    LARGE_INTEGER ritmo, inicio, agora;
    QueryPerformanceFrequency(&ritmo);
    QueryPerformanceCounter(&inicio);
    int i = 0;
    const auto enviar = [&] {
        if (quadro.empty()) return true;
        const uint64_t us = static_cast<uint64_t>(i) * 1000000 / fps;
        do QueryPerformanceCounter(&agora);
        while ((agora.QuadPart - inicio.QuadPart) * 1000000 / ritmo.QuadPart < static_cast<LONGLONG>(us) && (Sleep(1), true));
        i++;
        const bool ok = mandar(e, quadro, 0, us, true);
        quadro.clear();
        return ok;
    };
    for (const auto& p : pecas(arquivo)) {
        const int tipo = p[0] & 31;
        if (tipo == 9 && !enviar()) return false;
        if (tipo == 7) sps = p;
        if (tipo == 8) {
            pps = p;
            Bytes c{1, sps[1], sps[2], sps[3], 0xff, 0xe1, static_cast<unsigned char>(sps.size() >> 8), static_cast<unsigned char>(sps.size())};
            c.insert(c.end(), sps.begin(), sps.end());
            c.insert(c.end(), {1, static_cast<unsigned char>(pps.size() >> 8), static_cast<unsigned char>(pps.size())});
            c.insert(c.end(), pps.begin(), pps.end());
            if (!mandar(e, c, 1, 0, false)) return false;
        }
        if (tipo == 1 || tipo == 5) {
            const auto t = static_cast<unsigned>(p.size());
            quadro.insert(quadro.end(), {static_cast<unsigned char>(t >> 24), static_cast<unsigned char>(t >> 16), static_cast<unsigned char>(t >> 8), static_cast<unsigned char>(t)});
            quadro.insert(quadro.end(), p.begin(), p.end());
        }
    }
    return enviar();
}

int main(int n, char** a) {
    if (n != 2) return 2;
    WSADATA wsa;
    if (WSAStartup(MAKEWORD(2, 2), &wsa)) return 3;
    fake_sender_t* e = nullptr;
    int fase = 0;
    for (std::string linha; std::getline(std::cin, linha);) {
        std::istringstream s(linha);
        std::string p;
        s >> p;
        bool ok = false;
        if (p == "sair") break;
        if (p == "ligar") {
            if (e) fake_sender_destroy(e);
            e = fake_sender_create(static_cast<unsigned short>(std::atoi(a[1])), "iPhone de teste", "02:00:00:00:00:09");
            ok = e && fake_sender_pair(e) == 0 && fake_sender_setup_session(e) == 200;
        } else if (!e) {
        } else if (p == "video") {
            int l = 0, t = 0;
            s >> l >> t;
            ok = (fase & 1 || fake_sender_setup_mirror(e) == 200) && fake_sender_send_codec(e, l, t) == 0;
            fase |= 1;
        } else if (p == "filme") {
            std::string arquivo;
            int fps = 60;
            s >> arquivo >> fps;
            ok = (fase & 1 || fake_sender_setup_mirror(e) == 200) && filme(e, arquivo, fps);
            fase |= 1;
        } else if (p == "foto") {
            // Metade de cima na cor pedida; a de baixo, em cinza-médio: mostra se a imagem saiu virada.
            int l = 0, t = 0, y = 0, u = 0, v = 0;
            s >> l >> t >> y >> u >> v;
            std::vector<unsigned char> py(l * t, 126), pu(l * t / 4, 128), pv(l * t / 4, 128);
            std::fill_n(py.begin(), l * t / 2, static_cast<unsigned char>(y));
            std::fill_n(pu.begin(), l * t / 8, static_cast<unsigned char>(u));
            std::fill_n(pv.begin(), l * t / 8, static_cast<unsigned char>(v));
            ok = fake_sender_send_picture(e, l, t, py.data(), pu.data(), pv.data()) == 0;
        } else if (p == "som") {
            int pacotes = 0;
            s >> pacotes;
            ok = fase & 2 || fake_sender_setup_audio(e, 1, 352) == 200;
            fase |= 2;
            for (int i = 0; ok && i < pacotes; i++) {
                std::vector<short> x(352 * 2, 0);  // Silêncio: o teste não deve fazer barulho.
                ok = fake_sender_send_pcm(e, x.data(), 352) == 0;
                Sleep(8);
            }
        } else if (p == "volume") {
            const char corpo[] = "volume: -20.0\r\n";
            ok = fake_sender_request(e, "SET_PARAMETER", "/stream", "text/parameters", corpo, sizeof(corpo) - 1, nullptr) == 200;
        } else if (p == "pausa") {
            int liga = 0;
            s >> liga;
            ok = fake_sender_send_pause(e, liga) == 0;
        } else if (p == "info") {
            fake_response_t r{};
            ok = fake_sender_request(e, "GET", "/info", nullptr, nullptr, 0, &r) == 200;
            for (int i = 0; i < r.body_length; i++) std::printf("%02x", r.body[i]);
            std::puts("");
            fake_response_free(&r);
        } else if (p == "desligar") {
            fake_sender_destroy(e);
            e = nullptr;
            fase = 0;
            ok = true;
        }
        std::puts(ok ? "ok" : "erro");
        std::fflush(stdout);
    }
    if (e) fake_sender_destroy(e);
    return 0;
}
