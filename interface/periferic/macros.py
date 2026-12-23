"""Macros do mouse executadas pelo Windows. Nada é gravado no aparelho, então servem para qualquer mouse."""
from threading import Event, Lock, Thread

from .remapeamento import CODIGOS

CLIQUES = {"Clique esquerdo": -1, "Clique direito": -2, "Clique central": -3, "Clique voltar": -4, "Clique avançar": -5}
ACOES = {**CODIGOS, **CLIQUES}
MODOS = {"vezes": "Executar uma quantidade de vezes", "segurar": "Repetir enquanto o botão estiver pressionado",
         "alternar": "Ligar e desligar a cada clique"}
PASSOS, ESPERA, VEZES = 200, 10_000, 100
PAUSA = .01  # Entre repetições, para uma macro sem tempos não inundar o Windows.
PREFIXO = "Macro · "


def _inteiro(v, minimo, maximo):
    return type(v) is int and minimo <= v <= maximo


def validar(dado):
    """{"passos": [[tecla, solta, espera em ms antes]], "modo", "vezes"}. Toda tecla apertada precisa ser solta."""
    erro = ValueError("Macro inválida.")
    if (not isinstance(dado, dict) or dado.get("modo") not in MODOS or not _inteiro(dado.get("vezes"), 1, VEZES)
            or not isinstance(dado.get("passos"), list) or not 0 < len(dado["passos"]) <= PASSOS):
        raise erro
    presas = set()
    for passo in dado["passos"]:
        if not isinstance(passo, (list, tuple)) or len(passo) != 3:
            raise erro
        tecla, solta, espera = passo
        if not isinstance(tecla, str) or tecla not in ACOES or type(solta) is not bool or not _inteiro(espera, 0, ESPERA) \
                or solta != (tecla in presas):
            raise erro
        presas ^= {tecla}
    if presas:
        raise erro
    return {"passos": [list(p) for p in dado["passos"]], "modo": dado["modo"], "vezes": dado["vezes"]}


class Macro:
    """Executa em outro fio: o gancho do mouse precisa responder na hora."""

    def __init__(self, dado):
        dado = validar(dado)
        self.passos = [(ACOES[t], solta, espera/1000) for t, solta, espera in dado["passos"]]
        self.modo, self.vezes = dado["modo"], dado["vezes"]
        self.trava, self.aborta, self.fio = Lock(), Event(), None
        self.rodando = self.termina = False

    def acionar(self, solta, enviar):
        with self.trava:
            if solta:
                # Soltar encerra depois da repetição em andamento, para não deixar a sequência pela metade.
                self.termina = self.termina or self.modo == "segurar"
                return
            if self.rodando:
                self.termina = self.modo == "alternar" and not self.termina
                return
            self.rodando, self.termina, self.aborta = True, False, Event()
            self.fio = Thread(target=self._rodar, args=(enviar, self.aborta), name="macro", daemon=True)
            self.fio.start()

    def _rodar(self, enviar, aborta):
        presas, voltas = [], 0
        try:
            while True:
                for codigo, solta, espera in self.passos:
                    if (aborta.wait(espera) if espera else aborta.is_set()) or not enviar(codigo, solta):
                        return
                    presas.remove(codigo) if solta else presas.append(codigo)
                voltas += 1
                with self.trava:
                    if voltas >= self.vezes if self.modo == "vezes" else self.termina:
                        self.rodando = False
                        return
                if aborta.wait(PAUSA):
                    return
        finally:
            for codigo in reversed(presas):
                enviar(codigo, True)
            with self.trava:
                if self.aborta is aborta:
                    self.rodando = False

    def parar(self):
        """Interrompe na hora e só volta com todas as teclas soltas."""
        self.aborta.set()
        if self.fio:
            self.fio.join(2)
