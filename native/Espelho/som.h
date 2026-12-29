// Toca o som do iPhone na saída padrão do Windows.
#pragma once
#include <atomic>
#include <cstdint>
#include <mutex>
#include <thread>
#include <vector>
#include <windows.h>

class Som {
public:
    Som();
    ~Som();
    Som(const Som&) = delete;
    Som& operator=(const Som&) = delete;

    void tocar(const int16_t* amostras, size_t quadros, unsigned taxa, unsigned canais);
    void limpar();
    void volume(int porcento) { app_ = porcento / 100.f; }  // O do Harkness: vale entre conexões.
    void volume_iphone(float db);
    unsigned taxa() const { return taxa_; }
    unsigned canais() const { return canais_; }

private:
    void rodar();
    bool dispositivo();
    void preencher(int16_t* saida, unsigned quadros);

    std::mutex trava_;
    std::vector<int16_t> fila_;  // Anel com 1 s de som.
    size_t inicio_ = 0, cheio_ = 0;
    double passo_ = 0;
    bool enchendo_ = true;
    std::atomic<unsigned> taxa_ = 0, canais_ = 0;
    std::atomic<float> app_ = 1, iphone_ = 1;
    float ganho_ = 0;
    HANDLE fim_, chegou_;
    std::thread linha_;
};
