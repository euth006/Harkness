#include "decodificador.h"
#include <condition_variable>
#include <deque>
#include <mutex>
extern "C" {
#include <libavutil/hwcontext_d3d11va.h>
}

struct Decodificador::Motor {
    AVCodecContext* c = nullptr;
    AVFrame *lido = av_frame_alloc(), *pronto = av_frame_alloc();
    AVPacket* p = av_packet_alloc();
    const bool gpu;

    explicit Motor(ID3D11Device* placa) : gpu(placa != nullptr) {
        const AVCodec* codec = avcodec_find_decoder(AV_CODEC_ID_H264);
        c = codec ? avcodec_alloc_context3(codec) : nullptr;
        if (!c || !lido || !pronto || !p) return;
        c->flags |= AV_CODEC_FLAG_LOW_DELAY;
        c->max_pixels = 8192LL * 4320;
        c->thread_type = FF_THREAD_SLICE;  // Por fatia: dividir por quadro atrasaria a imagem.
        c->thread_count = gpu ? 1 : 4;
        if ((gpu && !ligar(placa)) || avcodec_open2(c, codec, nullptr) < 0) avcodec_free_context(&c);
    }
    ~Motor() {
        avcodec_free_context(&c);
        av_frame_free(&lido);
        av_frame_free(&pronto);
        av_packet_free(&p);
    }
    Motor(const Motor&) = delete;
    Motor& operator=(const Motor&) = delete;

    bool ligar(ID3D11Device* placa) {
        AVBufferRef* hw = av_hwdevice_ctx_alloc(AV_HWDEVICE_TYPE_D3D11VA);
        if (!hw) return false;
        placa->AddRef();
        static_cast<AVD3D11VADeviceContext*>(reinterpret_cast<AVHWDeviceContext*>(hw->data)->hwctx)->device = placa;
        if (av_hwdevice_ctx_init(hw) < 0) {
            av_buffer_unref(&hw);
            return false;
        }
        c->hw_device_ctx = hw;
        c->extra_hw_frames = 4;
        c->get_format = [](AVCodecContext*, const AVPixelFormat* f) {
            for (; *f != AV_PIX_FMT_NONE; f++)
                if (*f == AV_PIX_FMT_D3D11) return *f;
            return AV_PIX_FMT_NONE;
        };
        return true;
    }
    const AVFrame* decodificar(const Dados& pacote) {
        if (!c) return nullptr;
        p->data = const_cast<uint8_t*>(pacote.bytes.data());
        p->size = static_cast<int>(pacote.bytes.size() - AV_INPUT_BUFFER_PADDING_SIZE);
        p->pts = pacote.pts;
        const int r = avcodec_send_packet(c, p);
        p->data = nullptr;
        p->size = 0;
        bool veio = false;
        while (avcodec_receive_frame(c, lido) >= 0) {
            std::swap(lido, pronto);
            veio = true;
        }
        return r >= 0 && veio ? pronto : nullptr;
    }
};

// O driver pode levar quase 1 s para abrir um formato novo. Enquanto isso o processador mostra a imagem,
// e a placa decodifica os mesmos pacotes desde o início até alcançar.
struct Decodificador::Subida {
    std::mutex trava;
    std::condition_variable acorda;
    std::deque<Pacote> fila;
    bool ocupada = true, falhou = false, fim = false;
    std::unique_ptr<Motor> motor;

    void rodar(ID3D11Device* placa) {
        auto m = std::make_unique<Motor>(placa);
        for (std::unique_lock t(trava);;) {
            ocupada = false;
            acorda.wait(t, [this] { return fim || !fila.empty(); });
            if (fim) break;
            const Pacote p = std::move(fila.front());
            fila.pop_front();
            ocupada = true;
            t.unlock();
            const bool ok = m->decodificar(*p) != nullptr;
            t.lock();
            if (!ok) {
                falhou = true;
                break;
            }
        }
        motor = std::move(m);
    }
};

Decodificador::Decodificador() = default;

Decodificador::~Decodificador() {
    fechar();
    for (auto& l : velhas_) l.join();
}

bool Decodificador::gpu() const { return motor_ && motor_->gpu; }

// Desiste da preparação em curso sem esperar o driver.
void Decodificador::largar() {
    if (!subida_) return;
    {
        std::lock_guard t(subida_->trava);
        subida_->fim = true;
    }
    subida_->acorda.notify_one();
    velhas_.push_back(std::move(linha_));
    subida_.reset();
}

void Decodificador::fechar() {
    largar();
    motor_.reset();
}

void Decodificador::configurar(const uint8_t* dados, size_t n) {
    config_.assign(dados, dados + n);
    novo_ = true;
}

const AVFrame* Decodificador::quadro(const uint8_t* dados, size_t n, int64_t pts) {
    if (config_.empty()) return nullptr;
    auto novo = std::make_shared<Dados>();
    novo->pts = pts;
    auto* b = &novo->bytes;
    b->reserve(config_.size() + n + AV_INPUT_BUFFER_PADDING_SIZE);
    if (novo_) *b = config_;
    b->insert(b->end(), dados, dados + n);
    b->resize(b->size() + AV_INPUT_BUFFER_PADDING_SIZE);
    const Pacote pacote = std::move(novo);
    if (novo_) {
        // Formato novo (início, giro da tela): recomeça só o decodificador.
        novo_ = false;
        fechar();
        motor_ = std::make_unique<Motor>(nullptr);
        if (modo_ != Software && placa_) {
            subida_ = std::make_shared<Subida>();
            linha_ = std::thread([s = subida_, placa = placa_] { s->rodar(placa); });
        }
    }
    if (subida_) {
        bool alcancou, falhou;
        {
            std::lock_guard t(subida_->trava);
            falhou = subida_->falhou;
            alcancou = !falhou && !subida_->ocupada && subida_->fila.empty() && motor_->pronto->width;
            if (alcancou) subida_->fim = true;
            else if (!falhou) subida_->fila.push_back(pacote);
        }
        subida_->acorda.notify_one();
        if (alcancou) {
            linha_.join();
            motor_ = std::move(subida_->motor);
            subida_.reset();
        } else if (falhou) largar();
    }
    return motor_ ? motor_->decodificar(*pacote) : nullptr;
}
