"""Contrato entre o BACKEND (feito pelo DeepSeek) e a INTERFACE (feita pelo Claude).

Regra de ouro: a interface só importa este arquivo. O backend implementa `Backend`.
Ninguém altera este arquivo sem avisar o outro lado. Enquanto o backend não existe,
a interface roda em cima do `BackendSimulado` que está no final.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Optional, Protocol


class EstadoBateria(str, Enum):
    CARREGANDO = "carregando"
    CHEIA = "cheia"
    DESCARREGANDO = "descarregando"
    DESCONHECIDO = "desconhecido"      # mouse dormindo/sem resposta (NÃO é o mesmo que descarregando)


class Conexao(str, Enum):
    BLUETOOTH = "bluetooth"
    SEM_FIO = "sem_fio"
    COM_FIO = "com_fio"
    DESCONHECIDA = "desconhecida"


NOME_CONEXAO = {Conexao.SEM_FIO: "Sem fio (2.4 GHz)", Conexao.COM_FIO: "Com fio (USB)",
                Conexao.BLUETOOTH: "Bluetooth", Conexao.DESCONHECIDA: "Conexão desconhecida"}


class ErroDispositivo(Exception):
    """Falha de comunicação ou valor recusado pelo dispositivo. A mensagem vai para o usuário."""


@dataclass
class InfoDispositivo:
    id: str                 # "25a7:fa7e" (vid:pid em hex minúsculo)
    marca: str              # "Redragon"
    nome: str               # "M719RGB-PRO"
    tipo: str               # "mouse" | "teclado" | "headset" | "outro"
    vid: int
    pid: int
    suportado: bool
    conexao: Conexao = Conexao.DESCONHECIDA

    container_id: str = ""
    confianca: str = "baixa"
    criterio: str = ""
    conflitos: tuple[str, ...] = ()
    driver: str = "HarknessU"
    numero: int = 0         # Posição no receptor Logitech; 0 quando o VID/PID é do próprio aparelho.
    familia: Optional[str] = None  # Protocolo do modelo, informado pelo aplicativo ou pela biblioteca.
    funcoes: tuple[str, ...] = ()  # O que o HarknessU faz pelo Windows neste aparelho.
    perfil_id: str = ""
    outros: tuple[str, ...] = ()  # ContainerID das outras conexões do mesmo aparelho.
    virtual: str = ""  # Driver que criou este controle por programa; vazio quando ele é físico.
    versao_usb: str = ""  # Declarada pelo que está na porta USB, que pode ser só o receptor.

    @property
    def dado_usb(self):
        """(nome, valor) para mostrar. Não é o firmware do aparelho quando há um receptor no meio."""
        dono = {Conexao.SEM_FIO: " do receptor", Conexao.COM_FIO: " do aparelho"}.get(self.conexao, "")
        return ("Versão USB" + dono, self.versao_usb) if self.versao_usb else None

    @property
    def rota_atual(self):
        return self.vid_pid, self.conexao, self.container_id, self.tipo

    @property
    def vid_pid(self):
        return f"{self.vid:04x}:{self.pid:04x}" if self.vid else self.id


@dataclass
class EstadoDispositivo:
    id: str
    online: bool = True
    conexao: Conexao = Conexao.DESCONHECIDA
    bateria_percent: Optional[int] = None
    bateria_estado: EstadoBateria = EstadoBateria.DESCONHECIDO
    bateria_mv: Optional[int] = None
    dpi: Optional[int] = None
    dpi_estagios: list[int] = field(default_factory=list)     # DPI de cada estágio
    estagio_ativo: Optional[int] = None                       # 1-based
    dpi_opcoes: list[int] = field(default_factory=list)       # valores aceitos
    polling_hz: Optional[int] = None
    polling_suportados: list[int] = field(default_factory=list)
    perfil_ativo: Optional[int] = None                        # 1-based
    firmware: Optional[str] = None
    avisos: list[str] = field(default_factory=list)
    # o que o dispositivo sabe fazer: "dpi", "polling", "bateria", "perfis", "iluminacao", "botoes"
    capacidades: set[str] = field(default_factory=set)
    # recursos que o dispositivo declara, mas que o aplicativo só lê neste modelo
    detectados: set[str] = field(default_factory=set)
    tecnicos: dict[str, str] = field(default_factory=dict)    # nome e valor informados pelo próprio aparelho
    cor: Optional[str] = None
    cor_estagio: Optional[str] = None
    max_estagios: int = 0
    cores_dpi: list[str] = field(default_factory=list)
    indicador: dict = field(default_factory=dict)
    luz: dict = field(default_factory=dict)
    botoes: dict[str, str] = field(default_factory=dict)
    acoes: list[str] = field(default_factory=list)
    fixos: list[str] = field(default_factory=list)
    tempo_carga: str = ""
    fonte_bateria: str = ""


@dataclass
class Evento:
    tipo: str               # "estagio_dpi" | "perfil" | "bateria" | "conectado" | "desconectado"
    id: str
    dados: dict = field(default_factory=dict)


@dataclass(frozen=True)
class EstadoBridge:
    versao: str
    limite: int


class Backend(Protocol):
    def consultar_bridge(self) -> EstadoBridge: ...
    def listar(self) -> list[InfoDispositivo]: ...
    def estado(self, id: str) -> EstadoDispositivo: ...
    def definir_quantidade(self,id: str,quantidade: int) -> EstadoDispositivo: ...
    def definir_dpi(self, id: str, dpi: int, estagio: Optional[int] = None) -> EstadoDispositivo: ...
    def definir_estagio_ativo(self, id: str, estagio: int) -> EstadoDispositivo: ...
    def definir_polling(self, id: str, hz: int) -> EstadoDispositivo: ...
    def definir_botao(self, id: str, botao: str, acao: str, *, confirmado=False) -> EstadoDispositivo: ...
    def definir_cor(self, id: str, cor: str, estagio: Optional[int] = None) -> EstadoDispositivo: ...
    def definir_indicador(self,id: str,modo: str) -> EstadoDispositivo: ...
    def definir_luz(self,id: str,ajustes: dict,*,confirmado=False) -> EstadoDispositivo: ...
    def assinar_eventos(self, callback: Callable[[Evento], None]) -> None: ...
    def fechar(self) -> None: ...


# ---------------------------------------------------------------------------
# Backend simulado: a interface roda em cima dele até o backend real ficar pronto.
# ---------------------------------------------------------------------------
class BackendSimulado:
    def __init__(self) -> None:
        self._ouvintes: list[Callable[[Evento], None]] = []
        self._cores = ["#ff5459", "#ffbb45", "#67d8ff", "#5dde89", "#a488ff"]
        self._info = [
            InfoDispositivo("25a7:fa7e", "Redragon", "M719RGB-PRO", "mouse", 0x25A7, 0xFA7E, True, conexao=Conexao.SEM_FIO),
            InfoDispositivo("373b:11cb", "ATK", "N9 PRO", "headset", 0x373B, 0x11CB, True, conexao=Conexao.SEM_FIO),
            InfoDispositivo("25a7:fa70", "Compx", "2.4G Wireless Receiver", "teclado", 0x25A7, 0xFA70, False),
        ]
        self._est = {
            "25a7:fa7e": EstadoDispositivo(
                "25a7:fa7e", conexao=Conexao.SEM_FIO, bateria_percent=70,
                bateria_estado=EstadoBateria.DESCARREGANDO, dpi=1600,
                dpi_estagios=[800, 1200, 1600, 3200, 6400], estagio_ativo=3,
                dpi_opcoes=list(range(200, 10001, 200)), polling_hz=1000,
                polling_suportados=[125, 250, 500, 1000], perfil_ativo=1,
                firmware="1.0.0", cor="#5dde89", cor_estagio="#67d8ff",
                cores_dpi=self._cores[:], max_estagios=5,
                indicador={"mode":"Static","modes":["Static","Breathing single","Off"]},
                luz={"mode":"Static","modes":["Static","Breathing single","Neon","Off"],
                     "brightness":50,"levels":list(range(10,101,10)),"colors":["Static","Breathing single"]},
                botoes={"Left (1)":"Left click","Right (2)":"Right click","Wheel click (3)":"Middle click",
                        "Forward (4)":"Forward","Back (5)":"Back","Fire (6)":"Three click",
                        "DPI up (7)":"DPI up","DPI down (8)":"DPI down"},
                acoes=["Left click","Right click","Middle click","Forward","Back","Three click",
                       "DPI up","DPI down","Volume up","Volume down","Mute","Key 1","Key 2","Key 3"],
                capacidades={"dpi", "polling", "bateria", "perfis", "estagio", "iluminacao", "cor_estagio"},
            ),
            "373b:11cb": EstadoDispositivo(
                "373b:11cb", conexao=Conexao.SEM_FIO, bateria_percent=42,
                bateria_estado=EstadoBateria.CARREGANDO, bateria_mv=3893,
                firmware="N9 PRO", capacidades={"bateria"},
            ),
        }

    def consultar_bridge(self):
        raise ErroDispositivo("Consulta indisponível no modo simulado.")

    def listar(self): return list(self._info)

    def informacoes(self, id, de_novo=False):
        from periferic.informacoes import coletar
        estado = self.estado(id)
        return estado, coletar(next(i for i in self._info if i.id == id), (), estado)

    def estado(self, id):
        if id not in self._est:
            raise ErroDispositivo("Sem driver para este dispositivo.")
        return self._est[id]

    def definir_quantidade(self,id,quantidade):
        e = self.estado(id)
        if type(quantidade) is not int or not 1<=quantidade<=e.max_estagios:
            raise ErroDispositivo("Quantidade inválida.")
        if not hasattr(self,"_valores"):
            self._valores = e.dpi_estagios[:]
        self._valores[:len(e.dpi_estagios)] = e.dpi_estagios
        e.dpi_estagios = self._valores[:quantidade]
        e.cores_dpi = self._cores[:quantidade]
        e.estagio_ativo = min(quantidade,e.estagio_ativo)
        e.dpi = e.dpi_estagios[e.estagio_ativo-1]
        e.cor_estagio = e.cores_dpi[e.estagio_ativo-1]
        return e

    def definir_indicador(self,id,modo):
        e = self.estado(id)
        if modo not in e.indicador.get("modes",[]):
            raise ErroDispositivo("Efeito indisponível.")
        e.indicador["mode"] = modo
        return e

    def definir_luz(self,id,ajustes,*,confirmado=False):
        e = self.estado(id)
        e.luz["mode"] = ajustes["mode"]
        if ajustes.get("brightness") is not None:
            e.luz["brightness"] = ajustes["brightness"]
        if ajustes.get("color"):
            e.cor = ajustes["color"]
        return e

    def definir_cor(self, id, cor, estagio=None):
        e = self.estado(id)
        if estagio is None:
            e.cor = cor
        else:
            self._cores[estagio-1] = cor
            e.cores_dpi[estagio-1] = cor
            if estagio == e.estagio_ativo:
                e.cor_estagio = cor
        return e

    def definir_dpi(self, id, dpi, estagio=None):
        e = self.estado(id)
        if dpi not in e.dpi_opcoes:
            raise ErroDispositivo(f"{dpi} DPI não é suportado.")
        i = (estagio or e.estagio_ativo or 1) - 1
        e.dpi_estagios[i] = dpi
        if i + 1 == e.estagio_ativo:
            e.dpi = dpi
        return e

    def definir_botao(self,id,botao,acao,*,confirmado=False):
        e = self.estado(id)
        if botao not in e.botoes or botao == "Left (1)" or acao not in e.acoes:
            raise ErroDispositivo("Ação indisponível.")
        e.botoes[botao] = acao
        return e

    def definir_estagio_ativo(self, id, estagio):
        e = self.estado(id)
        e.estagio_ativo, e.dpi = estagio, e.dpi_estagios[estagio - 1]
        if "cor_estagio" in e.capacidades:
            e.cor_estagio = self._cores[estagio-1]
        self._emitir(Evento("estagio_dpi", id, {"estagio": estagio}))
        return e

    def definir_polling(self, id, hz):
        e = self.estado(id)
        if hz not in e.polling_suportados:
            raise ErroDispositivo(f"{hz} Hz não é suportado.")
        e.polling_hz = hz
        return e

    def assinar_eventos(self, callback): self._ouvintes.append(callback)
    def fechar(self): self._ouvintes.clear()
    def _emitir(self, ev):
        for cb in self._ouvintes: cb(ev)

# Acesso ao perfil de teclado pela mesma fronteira da interface.
def recursos_teclado():
    from periferic.remapeamento import CODIGOS, FILAS, Motor, validar
    return CODIGOS, FILAS, Motor, validar
