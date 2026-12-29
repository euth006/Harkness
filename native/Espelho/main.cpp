// Harkness Espelho: recebe a tela do iPhone por AirPlay e mostra na prévia do Harkness ou em janela própria.
//
// Harkness.Espelho.exe airplay <volume> <fps> <janela da prévia> <0 prévia | 1 janela | 2 OBS> <largura>
//                      <nome> <altura> <decodificador> <sem bordas> [--dados=] [--imagens=] [--anunciar=0]
// Lê comandos da entrada padrão, um por linha; "stop" ou o fim da entrada encerra.
#include "decodificador.h"
#include "receptor.h"
#include "som.h"
#include "tela.h"
#include <dwmapi.h>
#include <netfw.h>
#include <shlobj.h>
#include <windowsx.h>
#include <wrl/client.h>
#include <algorithm>
#include <atomic>
#include <condition_variable>
#include <deque>
#include <functional>
#include <mutex>
#include <string>
#include <thread>
using Microsoft::WRL::ComPtr;

namespace {
constexpr UINT AVISO_COMANDO = WM_APP + 1, AVISO_IMAGEM = WM_APP + 2, AVISO_SAIU = WM_APP + 3, AVISO_FIM = WM_APP + 4;
constexpr UINT_PTR RELOGIO = 1;

void dizer(const std::wstring& t) {
    static std::mutex trava;
    std::string s(WideCharToMultiByte(CP_UTF8, 0, t.data(), static_cast<int>(t.size()), nullptr, 0, nullptr, nullptr), 0);
    WideCharToMultiByte(CP_UTF8, 0, t.data(), static_cast<int>(t.size()), s.data(), static_cast<int>(s.size()), nullptr, nullptr);
    s += '\n';
    std::lock_guard l(trava);
    DWORD n;
    WriteFile(GetStdHandle(STD_OUTPUT_HANDLE), s.data(), static_cast<DWORD>(s.size()), &n, nullptr);
}

struct Opcoes {
    int volume = 100, modo = 0, decodificador = 0;
    unsigned fps = 60, largura = 1920, altura = 1080;
    HWND painel = nullptr;
    bool sem_bordas = true, anunciar = true;
    std::wstring nome = L"Harkness", dados, imagens;
};

std::wstring pasta(REFKNOWNFOLDERID id) {
    PWSTR p = nullptr;
    std::wstring s;
    if (SUCCEEDED(SHGetKnownFolderPath(id, 0, nullptr, &p))) s = p;
    CoTaskMemFree(p);
    return s;
}

// O Firewall do Windows deixa outro aparelho da rede chegar a este programa?
bool liberado(unsigned short porta) {
    wchar_t exe[MAX_PATH];
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    ComPtr<INetFwMgr> f;
    VARIANT pode{}, restrito{};
    BSTR nome = SysAllocString(exe);
    const bool leu = SUCCEEDED(CoCreateInstance(__uuidof(NetFwMgr), nullptr, CLSCTX_INPROC_SERVER, IID_PPV_ARGS(&f)))
        && SUCCEEDED(f->IsPortAllowed(nome, NET_FW_IP_VERSION_ANY, porta, nullptr, NET_FW_IP_PROTOCOL_TCP, &pode, &restrito));
    SysFreeString(nome);
    return !leu || pode.boolVal != VARIANT_FALSE;
}

class Programa final : Ouvinte {
public:
    explicit Programa(Opcoes o) : o_(std::move(o)), receptor_(*this) {}

    int rodar() {
        if (!tela_.criar()) return falhar(L"A placa de vídeo não iniciou o Direct3D 11.");
        WNDCLASSEXW c{sizeof c};
        c.lpfnWndProc = [](HWND h, UINT m, WPARAM w, LPARAM l) -> LRESULT {
            auto* p = reinterpret_cast<Programa*>(GetWindowLongPtrW(h, GWLP_USERDATA));
            return p ? p->mensagem(h, m, w, l) : DefWindowProcW(h, m, w, l);
        };
        c.style = CS_DBLCLKS;
        c.hInstance = GetModuleHandleW(nullptr);
        c.hCursor = LoadCursorW(nullptr, IDC_ARROW);
        c.hIcon = LoadIconW(c.hInstance, MAKEINTRESOURCEW(1));
        c.hbrBackground = static_cast<HBRUSH>(GetStockObject(BLACK_BRUSH));
        c.lpszClassName = L"HarknessEspelho";
        RegisterClassExW(&c);
        janela_ = CreateWindowExW(0, c.lpszClassName, L"Harkness • Captura", estilo(), CW_USEDEFAULT, CW_USEDEFAULT, 390, 700,
                                  nullptr, nullptr, c.hInstance, nullptr);
        if (!janela_) return falhar(L"O Windows não criou a janela da captura.");
        SetWindowLongPtrW(janela_, GWLP_USERDATA, reinterpret_cast<LONG_PTR>(this));
        moldura();
        if (o_.painel)
            // Desativada: o clique segue para o Harkness.
            previa_ = CreateWindowExW(WS_EX_NOPARENTNOTIFY, c.lpszClassName, L"", WS_CHILD | WS_DISABLED, 0, 0, 1, 1, o_.painel,
                                      nullptr, c.hInstance, nullptr);

        som_.volume(o_.volume);
        dec_.placa(tela_.placa());
        dec_.preferir(static_cast<Decodificador::Modo>(o_.decodificador));
        video_ = std::thread([this] { decodificar(); });
        std::thread([this] { vigiar(); }).detach();
        std::thread([this] { ler(); }).detach();

        const std::wstring erro = receptor_.iniciar(o_.nome, o_.largura, o_.altura, o_.fps, o_.dados, o_.anunciar);
        if (erro.empty()) {
            dizer(L"PORTAS|" + std::to_wstring(receptor_.porta()) + L"|" + std::to_wstring(receptor_.porta_airplay()));
            dizer(L"READY|AirPlay do Harkness pronto. No iPhone, abra Espelhar a Tela e escolha " + o_.nome + L".");
            inicio_ = GetTickCount64();
            SetTimer(janela_, RELOGIO, 100, nullptr);
            MSG m;
            while (GetMessageW(&m, nullptr, 0, 0) > 0) {
                TranslateMessage(&m);
                DispatchMessageW(&m);
            }
            dizer(L"STOPPING");
        }
        SetEvent(fim_);  // A partir daqui a vigia garante a saída.
        ShowWindow(janela_, SW_HIDE);
        if (previa_) ShowWindow(previa_, SW_HIDE);
        receptor_.parar();
        {
            std::lock_guard t(trava_);
            acabou_ = true;
        }
        acorda_.notify_one();
        video_.join();
        return erro.empty() ? 0 : falhar(erro);
    }

private:
    struct Item {
        std::vector<uint8_t> dados;
        bool config = false;
        LARGE_INTEGER chegou{};
        std::function<void()> acao;
    };

    static int falhar(const std::wstring& erro) {
        dizer(erro);
        return 1;
    }

    // --- Linhas de rede ---
    void conectou(const std::wstring& aparelho) override {
        dizer((aparelho.empty() ? L"iPhone" : aparelho) + L" conectado. Aguardando a imagem…");
        ligado_ = GetTickCount64();
    }
    void aparelho(const std::wstring& modelo, const std::wstring& sistema) override {
        dizer(L"APARELHO|" + modelo + L"|" + sistema);
    }
    void rede(const std::wstring& tipo, bool cabo) override {
        dizer(L"REDE|" + tipo + (cabo ? L"|1" : L"|0"));
    }
    void desconectou() override {
        caminho_ = -1;
        ligado_ = 0;
        som_.limpar();
        acao([this] {
            dec_.fechar();
            PostMessageW(janela_, AVISO_SAIU, 0, 0);
        });
    }
    void video(const uint8_t* dados, size_t n, bool config, double caminho) override {
        bytes_ += n;
        segurar(n);
        Item i;
        i.dados.assign(dados, dados + n);
        i.config = config;
        QueryPerformanceCounter(&i.chegou);
        if (caminho >= 0) caminho_ = caminho_ >= 0 ? caminho_ * .9 + caminho * .1 : caminho;
        colocar(std::move(i));
    }
    // O AirPlay não tem um pedido de taxa de bits. Ler mais devagar enche a conexão, e cabe ao iPhone comprimir mais.
    void segurar(size_t n) {
        const int mbps = limite_mbps_;
        const ULONGLONG agora = GetTickCount64();
        if (!mbps) return;
        livre_ = std::max<double>(livre_, static_cast<double>(agora)) + n * 8 / (mbps * 1000.);
        if (livre_ > agora + 1.) WaitForSingleObject(fim_, static_cast<DWORD>(livre_ - agora));
    }
    void som(const int16_t* a, size_t quadros, unsigned taxa, unsigned canais) override {
        som_.tocar(a, quadros, taxa, canais);
        ultimo_som_ = GetTickCount64();
    }
    void limpar_som() override { som_.limpar(); }
    void volume(float db) override { som_.volume_iphone(db); }
    void pausou(bool pausado) override {
        if (pausado) dizer(L"O iPhone pausou a imagem. Desbloqueie a tela para continuar.");
    }

    // --- Vídeo: uma linha só decodifica e desenha ---
    void colocar(Item i) {
        {
            std::lock_guard t(trava_);
            if (!i.acao && !i.config) pacotes_++;
            fila_.push_back(std::move(i));
        }
        acorda_.notify_one();
    }
    void acao(std::function<void()> f) {
        Item i;
        i.acao = std::move(f);
        colocar(std::move(i));
    }
    void decodificar() {
        const HRESULT com = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
        LARGE_INTEGER ritmo;
        QueryPerformanceFrequency(&ritmo);
        for (;;) {
            Item i;
            bool atrasado;
            {
                std::unique_lock t(trava_);
                acorda_.wait(t, [this] { return acabou_ || !fila_.empty(); });
                if (acabou_) break;
                i = std::move(fila_.front());
                fila_.pop_front();
                if (!i.acao && !i.config) pacotes_--;
                atrasado = pacotes_ > 0;
            }
            if (i.acao) i.acao();
            else if (i.config) dec_.configurar(i.dados.data(), i.dados.size());
            else if (const AVFrame* q = dec_.quadro(i.dados.data(), i.dados.size(), i.chegou.QuadPart)) {
                quadros_++;
                // Todo pacote é decodificado, pois o próximo depende dele; com atraso, só o mais novo aparece.
                if (atrasado || !tela_.carregar(*q)) continue;
                const uint64_t tamanho = static_cast<uint64_t>(tela_.largura()) << 32 | tela_.altura();
                const bool mudou = tamanho_.exchange(tamanho) != tamanho;
                if (mudou || dec_.gpu() != na_placa_) {
                    na_placa_ = dec_.gpu();
                    dizer(na_placa_ ? L"VIDEO|placa" : L"VIDEO|processador");
                }
                if (mudou) PostMessageW(janela_, AVISO_IMAGEM, 0, 0);
                tela_.desenhar();
                LARGE_INTEGER agora;
                QueryPerformanceCounter(&agora);
                const double ms = (agora.QuadPart - q->pts) * 1000. / ritmo.QuadPart;
                atraso_ = atraso_ ? atraso_ * .9 + ms * .1 : ms;
            }
        }
        tela_.alvo(0, nullptr);
        tela_.alvo(1, nullptr);
        dec_.fechar();
        if (SUCCEEDED(com)) CoUninitialize();
    }
    void redesenhar() { acao([this] { tela_.desenhar(); }); }

    // --- Entrada e encerramento ---
    void ler() {
        std::string resto;
        char b[512];
        DWORD n;
        while (ReadFile(GetStdHandle(STD_INPUT_HANDLE), b, sizeof b, &n, nullptr) && n) {
            resto.append(b, n);
            for (size_t f; (f = resto.find('\n')) != std::string::npos; resto.erase(0, f + 1)) {
                std::string linha = resto.substr(0, f);
                while (!linha.empty() && linha.back() == '\r') linha.pop_back();
                if (linha == "stop") {
                    PostMessageW(janela_, AVISO_FIM, 0, 0);
                    SetEvent(fim_);
                    return;
                }
                PostMessageW(janela_, AVISO_COMANDO, 0, reinterpret_cast<LPARAM>(new std::string(std::move(linha))));
            }
        }
        PostMessageW(janela_, AVISO_FIM, 0, 0);
        SetEvent(fim_);
    }
    // Se o Harkness sumir, ou se o encerramento travar, o processo sai e as portas ficam livres.
    void vigiar() {
        DWORD pid = 0;
        if (o_.painel) GetWindowThreadProcessId(o_.painel, &pid);
        const HANDLE dono = pid ? OpenProcess(SYNCHRONIZE, FALSE, pid) : nullptr;
        HANDLE espera[] = {fim_, dono};
        WaitForMultipleObjects(dono ? 2 : 1, espera, FALSE, INFINITE);
        PostMessageW(janela_, AVISO_FIM, 0, 0);
        Sleep(3000);
        TerminateProcess(GetCurrentProcess(), 0);
    }

    // --- Janelas ---
    DWORD estilo() const { return o_.sem_bordas || cheia_ ? WS_POPUP | WS_MINIMIZEBOX | WS_SYSMENU : WS_OVERLAPPEDWINDOW; }
    void moldura() {
        SetWindowLongPtrW(janela_, GWL_STYLE, estilo() | (IsWindowVisible(janela_) ? WS_VISIBLE : 0));
        const bool sem = o_.sem_bordas || cheia_;
        const int canto = sem ? DWMWCP_DONOTROUND : DWMWCP_DEFAULT;
        const COLORREF cor = sem ? DWMWA_COLOR_NONE : DWMWA_COLOR_DEFAULT;
        DwmSetWindowAttribute(janela_, DWMWA_WINDOW_CORNER_PREFERENCE, &canto, sizeof canto);
        DwmSetWindowAttribute(janela_, DWMWA_BORDER_COLOR, &cor, sizeof cor);
        SetWindowPos(janela_, nullptr, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE | SWP_FRAMECHANGED);
    }
    RECT monitor(bool util) const {
        MONITORINFO m{sizeof m};
        GetMonitorInfoW(MonitorFromWindow(janela_, MONITOR_DEFAULTTONEAREST), &m);
        return util ? m.rcWork : m.rcMonitor;
    }
    // Posição da janela para a área do vídeo ter este retângulo.
    void colocar_area(RECT r) {
        AdjustWindowRectExForDpi(&r, estilo(), FALSE, 0, GetDpiForWindow(janela_));
        SetWindowPos(janela_, nullptr, r.left, r.top, r.right - r.left, r.bottom - r.top, SWP_NOZORDER | SWP_NOACTIVATE);
    }
    RECT area() const {
        RECT r;
        GetClientRect(janela_, &r);
        MapWindowPoints(janela_, nullptr, reinterpret_cast<POINT*>(&r), 2);
        return r;
    }
    void ajustar() {
        const uint64_t t = tamanho_;
        const double l = static_cast<double>(t >> 32), a = static_cast<double>(t & 0xffffffff);
        if (!l || !a) return;
        ajustar_ao_voltar_ = cheia_;  // O iPhone também pode girar em tela cheia.
        if (cheia_ || IsZoomed(janela_) || IsIconic(janela_)) return;
        const RECT m = monitor(true);
        const double lm = m.right - m.left, am = m.bottom - m.top, e = std::min(.85 * am / a, .85 * lm / l);
        const LONG nl = std::max(1L, std::lround(l * e)), na = std::max(1L, std::lround(a * e));
        const LONG x = m.left + (static_cast<LONG>(lm) - nl) / 2, y = m.top + (static_cast<LONG>(am) - na) / 2;
        colocar_area({x, y, x + nl, y + na});
    }
    void tela_cheia(bool liga) {
        if (liga == cheia_) return;
        if (IsZoomed(janela_) || IsIconic(janela_)) ShowWindow(janela_, SW_RESTORE);
        if (liga) normal_ = area();
        cheia_ = liga;
        moldura();
        if (liga) {
            const RECT m = monitor(false);
            SetWindowPos(janela_, nullptr, m.left, m.top, m.right - m.left, m.bottom - m.top, SWP_NOZORDER);
        } else {
            colocar_area(normal_);
            if (ajustar_ao_voltar_) ajustar();
        }
    }
    void mostrar_previa(bool liga) {
        if (!previa_ || liga == previa_ligada_) return;
        previa_ligada_ = liga;
        const HWND h = previa_;
        if (liga) {
            acompanhar();
            ShowWindow(h, SW_SHOWNA);
            dizer(L"PANEL");
        } else ShowWindow(h, SW_HIDE);
        acao([this, liga, h] {
            tela_.alvo(0, liga ? h : nullptr);
            tela_.desenhar();
        });
    }
    void mostrar_janela(bool ativa) {
        if (!janela_ligada_) {
            janela_ligada_ = true;
            ajustar();
            acao([this] {
                tela_.alvo(1, janela_);
                tela_.desenhar();
            });
        }
        ShowWindow(janela_, IsIconic(janela_) ? SW_RESTORE : ativa ? SW_SHOW : SW_SHOWNA);
        if (ativa) SetForegroundWindow(janela_);
    }
    void acompanhar() {
        RECT p, h;
        if (!previa_ || !GetClientRect(o_.painel, &p)) return;
        GetClientRect(previa_, &h);
        if (p.right != h.right || p.bottom != h.bottom) SetWindowPos(previa_, HWND_TOP, 0, 0, p.right, p.bottom, SWP_NOACTIVATE);
    }
    void imagem() {
        if (!com_imagem_) {
            com_imagem_ = true;
            mostrar_previa(true);
            if (o_.modo || !previa_) mostrar_janela(false);
        }
        ajustar();
        redesenhar();
        proxima_ = 0;
    }
    void saiu() {
        if (com_imagem_) {
            com_imagem_ = false;
            tela_cheia(false);
            ShowWindow(janela_, SW_HIDE);
            janela_ligada_ = false;
            mostrar_previa(false);
            acao([this] { tela_.alvo(1, nullptr); });
        }
        tamanho_ = 0;
        inicio_ = GetTickCount64();
        dizer(L"ESPERA|O iPhone desconectou. Para voltar, abra Espelhar a Tela e escolha " + o_.nome + L".");
    }
    void relogio() {
        acompanhar();
        const ULONGLONG agora = GetTickCount64(), ligado = ligado_;
        if (!ligado && inicio_ && agora - inicio_ > 20000) {
            inicio_ = 0;
            if (o_.anunciar && !liberado(receptor_.porta()))
                dizer(L"O Firewall do Windows está bloqueando o Harkness Espelho. Permita o acesso à rede para o iPhone conectar.");
        }
        if (!com_imagem_ || agora < proxima_) return;
        const double tempo = proxima_ ? (agora - ultima_) / 1000. : 0;
        const unsigned total = quadros_;
        const double fps = tempo > 0 ? (total - contados_) / tempo : 0;
        contados_ = total;
        const uint64_t bytes = bytes_;
        const double mbps = tempo > 0 ? (bytes - bytes_contados_) * 8 / tempo / 1e6 : 0;
        bytes_contados_ = bytes;
        ultima_ = agora;
        proxima_ = agora + 500;
        const uint64_t t = tamanho_;
        const bool ouvindo = agora - ultimo_som_ < 2000;
        wchar_t s[160];
        swprintf_s(s, L"STATS|%u|%u|%.1f|%.1f|%u|%u|%.1f|%.0f", static_cast<unsigned>(t >> 32), static_cast<unsigned>(t), fps,
                   static_cast<double>(atraso_), ouvindo ? som_.taxa() : 0, ouvindo ? som_.canais() : 0, mbps,
                   caminho_ < 0 ? -1. : caminho_ + atraso_);
        if (t) dizer(s);
    }
    void capturar() {
        SYSTEMTIME h;
        GetLocalTime(&h);
        wchar_t nome[64];
        swprintf_s(nome, L"Harkness-%04d%02d%02d-%02d%02d%02d-%03d.png", h.wYear, h.wMonth, h.wDay, h.wHour, h.wMinute, h.wSecond, h.wMilliseconds);
        acao([this, nome = std::wstring(nome)] {
            dizer(o_.imagens.empty() ? L"Pasta Imagens indisponível." : tela_.salvar(o_.imagens + L"\\" + nome)
                  ? L"Imagem salva em Imagens / " + nome : L"Não foi possível salvar a imagem.");
        });
    }
    void comando(const std::string& c) {
        int v = 0, k = 0, s = 0, g = 0;
        if (c == "shot") capturar();
        else if (c == "borderless 0" || c == "borderless 1") {
            const RECT antes = area();
            o_.sem_bordas = c.back() == '1';
            moldura();
            if (!cheia_ && !IsZoomed(janela_) && !IsIconic(janela_)) colocar_area(antes);
        } else if (c == "panel 0" || c == "panel 1") {
            if (com_imagem_ && janela_ligada_) mostrar_previa(c.back() == '1');
        } else if (c == "window" || c == "full") {
            if (!com_imagem_) return;
            mostrar_janela(true);
            tela_cheia(c == "full");
        } else if (sscanf_s(c.c_str(), "decoder %d", &v) == 1 && v >= 0 && v <= 2) {
            acao([this, v] { dec_.preferir(static_cast<Decodificador::Modo>(v)); });
            dizer(L"O decodificador novo entra na próxima vez que o iPhone girar ou conectar.");
        } else if (sscanf_s(c.c_str(), "color %d %d %d %d", &v, &k, &s, &g) == 4) {
            if (v >= -100 && v <= 100 && k >= 0 && k <= 200 && s >= 0 && s <= 200 && g >= 50 && g <= 200)
                acao([this, v, k, s, g] {
                    tela_.cores(v, k, s, g);
                    tela_.desenhar();
                });
        } else if (sscanf_s(c.c_str(), "bitrate %d", &v) == 1 && v >= 0 && v <= 200) limite_mbps_ = v;
        else if (sscanf_s(c.c_str(), "volume %d", &v) == 1 && v >= 0 && v <= 100) som_.volume(v);
    }
    void menu(POINT p) {
        const HMENU m = CreatePopupMenu();
        AppendMenuW(m, MF_STRING, 1, cheia_ ? L"Voltar à janela\tF11" : L"Tela cheia\tF11");
        AppendMenuW(m, MF_STRING, 2, L"Ajustar janela ao vídeo");
        SetForegroundWindow(janela_);
        const int r = TrackPopupMenu(m, TPM_RETURNCMD | TPM_RIGHTBUTTON, p.x, p.y, 0, janela_, nullptr);
        DestroyMenu(m);
        if (r == 1) tela_cheia(!cheia_);
        if (r == 2) {
            tela_cheia(false);
            if (IsZoomed(janela_)) ShowWindow(janela_, SW_RESTORE);
            ajustar();
        }
    }
    LRESULT mensagem(HWND h, UINT m, WPARAM w, LPARAM l) {
        switch (m) {
        case AVISO_COMANDO: {
            const std::unique_ptr<std::string> c(reinterpret_cast<std::string*>(l));
            comando(*c);
            return 0;
        }
        case AVISO_IMAGEM: imagem(); return 0;
        case AVISO_SAIU: saiu(); return 0;
        case AVISO_FIM: case WM_CLOSE: PostQuitMessage(0); return 0;
        case WM_TIMER: relogio(); return 0;
        case WM_SIZE: redesenhar(); return 0;
        case WM_ERASEBKGND: return 1;
        case WM_KEYDOWN:
            if (w == VK_F11) tela_cheia(!cheia_);
            if (w == VK_ESCAPE) cheia_ ? tela_cheia(false) : PostQuitMessage(0);
            return 0;
        case WM_LBUTTONDBLCLK: tela_cheia(!cheia_); return 0;
        case WM_NCLBUTTONDBLCLK:
            if (o_.sem_bordas && w == HTCAPTION) {
                tela_cheia(!cheia_);
                return 0;
            }
            break;
        case WM_NCRBUTTONUP:
            if (!o_.sem_bordas || w != HTCAPTION) break;
            [[fallthrough]];
        case WM_RBUTTONUP: {
            POINT p;
            GetCursorPos(&p);
            menu(p);
            return 0;
        }
        case WM_NCHITTEST: {
            // Arrastar e redimensionar sem desenhar moldura.
            const LRESULT r = DefWindowProcW(h, m, w, l);
            if (!o_.sem_bordas || cheia_ || r != HTCLIENT) return r;
            POINT p{GET_X_LPARAM(l), GET_Y_LPARAM(l)};
            ScreenToClient(h, &p);
            RECT a;
            GetClientRect(h, &a);
            const int x = p.x < 6 ? 0 : p.x >= a.right - 6 ? 2 : 1, y = p.y < 6 ? 0 : p.y >= a.bottom - 6 ? 2 : 1;
            constexpr LRESULT mapa[3][3] = {{HTTOPLEFT, HTTOP, HTTOPRIGHT}, {HTLEFT, HTCAPTION, HTRIGHT}, {HTBOTTOMLEFT, HTBOTTOM, HTBOTTOMRIGHT}};
            return mapa[y][x];
        }
        }
        return DefWindowProcW(h, m, w, l);
    }

    Opcoes o_;
    Tela tela_;
    Decodificador dec_;
    Som som_;
    HWND janela_ = nullptr, previa_ = nullptr;
    const HANDLE fim_ = CreateEventW(nullptr, TRUE, FALSE, nullptr);

    std::mutex trava_;
    std::condition_variable acorda_;
    std::deque<Item> fila_;
    int pacotes_ = 0;
    bool acabou_ = false;
    std::thread video_;
    bool na_placa_ = false;  // Só da linha do vídeo.
    std::atomic<uint64_t> tamanho_ = 0;
    std::atomic<unsigned> quadros_ = 0;
    std::atomic<uint64_t> bytes_ = 0;
    std::atomic<double> caminho_ = -1;  // ms do iPhone até o PC.
    std::atomic<int> limite_mbps_ = 0;  // 0: sem limite.
    double livre_ = 0;                  // Só da linha de rede do vídeo.
    std::atomic<double> atraso_ = 0;
    std::atomic<ULONGLONG> ligado_ = 0, ultimo_som_ = 0;

    // Só da linha das janelas.
    bool com_imagem_ = false, previa_ligada_ = false, janela_ligada_ = false, cheia_ = false, ajustar_ao_voltar_ = false;
    RECT normal_{};
    ULONGLONG inicio_ = 0, proxima_ = 0, ultima_ = 0;
    unsigned contados_ = 0;
    uint64_t bytes_contados_ = 0;
    Receptor receptor_;  // Por último: sai primeiro, antes do que ele chama.
};
}

int wmain(int n, wchar_t** a) {
    if (n < 11 || std::wstring(a[1]) != L"airplay") return 1;
    // O FFmpeg é o mesmo do scrcpy, na pasta ao lado; nada é procurado fora do Harkness.
    wchar_t exe[MAX_PATH];
    GetModuleFileNameW(nullptr, exe, MAX_PATH);
    std::wstring dlls(exe);
    dlls.erase(dlls.find_last_of(L'\\'));
    SetDefaultDllDirectories(LOAD_LIBRARY_SEARCH_DEFAULT_DIRS);
    Opcoes o;
    o.volume = std::clamp(_wtoi(a[2]), 0, 100);
    o.fps = static_cast<unsigned>(std::clamp(_wtoi(a[3]), 24, 120));
    o.painel = reinterpret_cast<HWND>(static_cast<LONG_PTR>(_wtoi64(a[4])));
    o.modo = std::clamp(_wtoi(a[5]), 0, 2);
    o.largura = static_cast<unsigned>(std::clamp(_wtoi(a[6]), 320, 5120));
    if (*a[7]) o.nome = a[7];
    o.altura = static_cast<unsigned>(std::clamp(_wtoi(a[8]), 320, 5120));
    o.decodificador = std::clamp(_wtoi(a[9]), 0, 2);
    o.sem_bordas = std::wstring(a[10]) == L"1";
    std::wstring ffmpeg = dlls + L"\\..\\scrcpy";
    for (int i = 11; i < n; i++) {
        const std::wstring x = a[i];
        const auto valor = [&](const wchar_t* chave, std::wstring& s) {
            const size_t t = wcslen(chave);
            if (x.compare(0, t, chave) == 0) s = x.substr(t);
        };
        std::wstring anunciar;
        valor(L"--dados=", o.dados);
        valor(L"--imagens=", o.imagens);
        valor(L"--ffmpeg=", ffmpeg);
        valor(L"--anunciar=", anunciar);
        if (anunciar == L"0") o.anunciar = false;
    }
    if (o.painel && !IsWindow(o.painel)) o.painel = nullptr;
    wchar_t cheio[MAX_PATH];
    if (!GetFullPathNameW(ffmpeg.c_str(), MAX_PATH, cheio, nullptr) || !AddDllDirectory(cheio)
        || !LoadLibraryExW(L"avcodec-63.dll", nullptr, LOAD_LIBRARY_SEARCH_DEFAULT_DIRS)) {
        dizer(L"Falta o decodificador de vídeo do Harkness. Reinstale o aplicativo.");
        return 1;
    }
    WSADATA wsa;
    if (FAILED(CoInitializeEx(nullptr, COINIT_APARTMENTTHREADED)) || WSAStartup(MAKEWORD(2, 2), &wsa)) return 1;
    if (o.dados.empty()) o.dados = pasta(FOLDERID_LocalAppData) + L"\\OpenPeriferic";
    if (o.imagens.empty()) o.imagens = pasta(FOLDERID_Pictures);
    int r;
    {
        auto p = std::make_unique<Programa>(std::move(o));
        r = p->rodar();
        // Som e receptor fecham no destrutor.
    }
    WSACleanup();
    ExitProcess(static_cast<UINT>(r));
}
