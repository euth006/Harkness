"""Painel do Harkness Microphone, o microfone virtual usado no Discord, no OBS e nos jogos."""
import ctypes as c
import sys
from base64 import b64decode

from PySide6.QtCore import Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QComboBox, QHBoxLayout, QProgressBar, QPushButton

from contrato import ErroDispositivo
from periferic import externos, ia_voz, usbip
from periferic.microfones import VIRTUAL
from .tocar import tocar
from .widgets import Chave, Painel, rotulo

ID_TECLA = 0x4852
CTRL_ALT, SEM_REPETIR = 3, 0x4000
TECLAS = {"Ctrl + Alt + M": (CTRL_ALT, 0x4d), "Pause": (0, 0x13), "Scroll Lock": (0, 0x91),
          **{f"F{n}": (0, 0x6f+n) for n in range(13, 25)}}
CINCO_SEGUNDOS = 5*48000*2
IA = {"carregando": "Preparando a IA. A voz original segue até ela ficar pronta.",
      "erro": "A IA parou de responder, e a voz passa sem tratamento. Escolha Desligada e depois o modo para tentar de novo."}
MODOS_IA = (("Automática · Harkness Adaptive AI", "auto", "Escolhe sozinha entre as que você baixou, conforme o ruído e o uso do PC."),
            ("DeepFilterNet 3", "deepfilter", "A mais forte e a mais pesada. Em um PC ocupado, pode se atrasar."),
            ("RNNoise", "rnnoise", "Bem mais leve. Boa para jogos."),
            ("Noise Gator Hybrid · sem IA", "gator", "Só abaixa o som quando você não fala. Não tira o ruído durante a fala."))
NOMES = {m: ia_voz.MODELOS[m].titulo for m in ia_voz.MODELOS}
DUAS_VEZES = "No Discord, desligue o Krisp ou a supressão de ruído, para a voz não ser tratada duas vezes."
DESLIGADO = "Desligado. O microfone só é aberto quando você liga."


def registrar_tecla(janela, nome):
    """Troca a tecla global. Sem nome, só libera a anterior. Falso quando outro programa já a usa."""
    if sys.platform != "win32":
        return not nome
    api = c.WinDLL("user32")
    janela = c.c_void_p(janela)
    api.UnregisterHotKey(janela, ID_TECLA)
    if not nome:
        return True
    modos, vk = TECLAS[nome]
    return bool(api.RegisterHotKey(janela, ID_TECLA, modos | SEM_REPETIR, vk))


class AcaoMudo:
    """Destino de um botão do mouse. O gancho precisa responder na hora, então a troca vai para a fila da tela."""
    def __init__(self, alternar):
        self.alternar = alternar

    def acionar(self, solta, _enviar):
        if not solta:
            QTimer.singleShot(0, self.alternar)

    def parar(self):
        pass


class MicrofoneVirtual(Painel):
    baixando = Signal(int)

    def __init__(self, j, motor):
        super().__init__()
        self.j, self.motor = j, motor
        self.mudo = self.na_reserva = False
        self.nomes, self.reais = {}, []
        self.gravando, self.ia_estado, self.reproducao = False, None, None
        self.em_uso = self.lenta = None
        self.antes, self.depois = bytearray(), bytearray()  # Só na memória.
        motor.virtual.connect(self.receber)
        motor.caiu.connect(lambda: self.chave.ligado and self.desligar("O áudio foi interrompido. Ligue de novo."))
        cab = QHBoxLayout()
        cab.addWidget(rotulo("Harkness Microphone", "h2"))
        cab.addWidget(rotulo("Experimental", "meta"))
        cab.addStretch()
        self.chave = Chave()
        self.chave.setAccessibleName("Harkness Microphone")
        self.chave.setToolTip("Liga ou desliga o microfone virtual no Windows.")
        self.chave.mudou.connect(self.trocar)
        cab.addWidget(self.chave)
        self.lay.addLayout(cab)
        self.descricao = self.add(rotulo("", wrap=True))
        self.externo = self.add(rotulo("", wrap=True))
        self.externo.setOpenExternalLinks(True)
        self.driver = self.add(rotulo("Falta o driver USB virtual (usbip-win2 0.9.8.1, gratuito e assinado). Durante a instalação, "
                                      "os aparelhos USB 3.0 reiniciam por instantes, e depois o PC precisa ser reiniciado.", wrap=True))
        self.obter = QPushButton("Abrir a página do driver", objectName="btn")
        self.obter.setToolTip("Abre no navegador a página oficial da versão testada com o Harkness.")
        self.obter.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(usbip.SITE)))
        self.lay.addWidget(self.obter, 0)
        self.entrada = self._campo("Microfone", "O microfone que envia a sua voz.")
        self.reserva = self._campo("Reserva", "Entra no lugar do microfone escolhido quando ele é desconectado.")
        self.tecla = self._campo("Tecla do mudo", "Funciona em qualquer programa enquanto o Harkness Microphone está ligado.")
        self.tecla.addItem("Nenhuma", "")
        for nome in TECLAS:
            self.tecla.addItem(nome, nome)
        self._montar_limpeza()
        cfg = j._cfg
        self.escolhas = {"entrada": cfg.value("virtual/entrada", ""), "reserva": cfg.value("virtual/reserva", "auto"),
                         "limpeza": cfg.value("virtual/limpeza", ""), "ia": cfg.value("virtual/ia", "auto")}
        self.limpeza.setCurrentIndex(max(0, self.limpeza.findData(self.escolhas["limpeza"])))
        self.qual.setCurrentIndex(max(0, self.qual.findData(self.escolhas["ia"])))
        self.escolhas["ia"] = self.qual.currentData()
        for chave, campo in (("limpeza", self.limpeza), ("ia", self.qual)):
            campo.currentIndexChanged.connect(lambda _, k=chave, w=campo: self._trocar_limpeza(k, w))
        self.tecla.setCurrentIndex(max(0, self.tecla.findData(cfg.value("virtual/tecla", ""))))
        for chave, campo in (("entrada", self.entrada), ("reserva", self.reserva)):
            campo.currentIndexChanged.connect(lambda _, k=chave, w=campo: self._guardar(k, w.currentData()))
        self.tecla.currentIndexChanged.connect(self._trocar_tecla)
        self.nivel = self.add(QProgressBar())
        self.nivel.setRange(0, 32768)
        self.nivel.setTextVisible(False)
        self.nivel.setFixedHeight(8)
        linha = QHBoxLayout()
        self.lay.addLayout(linha)
        self.status = rotulo(DESLIGADO, wrap=True)
        linha.addWidget(self.status, 1)
        self.botao = QPushButton("Mudo", objectName="btn")
        self.botao.setToolTip("Envia silêncio ao Harkness Microphone. Também pode ser um botão do mouse, em Mapeamentos.")
        self.botao.clicked.connect(self.alternar_mudo)
        linha.addWidget(self.botao)
        self.padrao = self.add(rotulo("O Windows passou a usar o Harkness Microphone como entrada padrão. Ao desligar, ele volta ao "
                                      "microfone anterior. Para trocar agora, abra Configurações do Windows, Sistema, Som.", wrap=True))
        self.padrao.hide()
        self.mostrar_entradas([])
        self._conferir_driver()
        self._atualizar()

    def _montar_limpeza(self):
        self.limpeza = self._campo("Limpeza de voz", "Tira ventilador, teclado e outros ruídos. Tudo roda só neste PC, "
                                   "e a IA só trabalha enquanto há voz.")
        for nome, modo in (("Desligada", ""), ("Suave", "suave"), ("Forte", "forte")):
            self.limpeza.addItem(nome, modo)
        self.qual = self._campo("IA de limpeza", "Quem limpa a voz. Só a escolhida fica carregada.")
        for i, (nome, valor, dica) in enumerate(MODOS_IA):
            self.qual.addItem(nome, valor)
            self.qual.setItemData(i, dica, Qt.ToolTipRole)
        self.ia = self.add(rotulo("", wrap=True))
        self.baixar = QPushButton("", objectName="btn")
        self.baixar.setToolTip("Baixa a IA e confere o arquivo antes de usar.")
        self.baixar.clicked.connect(self._baixar)
        self.baixando.connect(lambda n: self.baixar.setText(f"Baixando a IA · {n}%"))
        self.lay.addWidget(self.baixar, 0)
        linha = QHBoxLayout()
        self.lay.addLayout(linha)
        self.comparar = QPushButton("Comparar antes e depois", objectName="btn")
        self.comparar.setToolTip("Guarda 5 segundos da sua voz na memória, com e sem a limpeza. Nada é salvo em disco.")
        self.comparar.clicked.connect(self._comparar)
        self.ouvir_antes = QPushButton("Ouvir antes", objectName="btn")
        self.ouvir_depois = QPushButton("Ouvir depois", objectName="btn")
        for botao, som in ((self.ouvir_antes, self.antes), (self.ouvir_depois, self.depois)):
            botao.setToolTip("Toca na saída padrão. Use fones, para o microfone não captar.")
            botao.clicked.connect(lambda _=False, s=som: self._ouvir(s))
        for botao in (self.comparar, self.ouvir_antes, self.ouvir_depois):
            linha.addWidget(botao)
        linha.addStretch()

    def _campo(self, titulo, dica):
        h = QHBoxLayout()
        r = rotulo(titulo, "valor")
        r.setFixedWidth(120)
        h.addWidget(r)
        campo = QComboBox()
        campo.setAccessibleName(titulo)
        campo.titulo = r
        campo.setToolTip(dica)
        h.addWidget(campo, 1)
        self.lay.addLayout(h)
        return campo

    def showEvent(self, e):
        super().showEvent(e)
        self._conferir_driver()

    def _conferir_driver(self):
        tem = usbip.programa() is not None
        self.externo.setText(externos.aviso("microfone"))
        self.driver.setVisible(not tem)
        self.obter.setVisible(not tem)
        self.chave.setEnabled(tem and not self.j.modo_simulado)

    def mostrar_entradas(self, entradas):
        """Recebe todas as entradas do Windows, inclusive a virtual."""
        virtual = next((m for m in entradas if m.usb == VIRTUAL), None)
        self.padrao.setVisible(bool(virtual and virtual.padrao))
        # O Windows pode pôr um número antes do nome.
        self.descricao.setText("Um microfone virtual para o Discord, o OBS e os jogos. Escolha neles “"
                               + (virtual.nome if virtual else "Linha (Harkness Microphone)")
                               + "” e troque de microfone só aqui.")
        self.reais = [m for m in entradas if m.usb != VIRTUAL]
        self.nomes.update({m.id: m.nome for m in self.reais})
        for chave, campo, fixos in (("entrada", self.entrada, (("Padrão do Windows", ""),)),
                                    ("reserva", self.reserva, (("Automática", "auto"), ("Nenhuma", "")))):
            campo.blockSignals(True)
            campo.clear()
            for nome, valor in fixos:
                campo.addItem(nome, valor)
            for m in self.reais:
                campo.addItem(m.nome, m.id)
            escolhido = self.escolhas[chave]
            if campo.findData(escolhido) < 0:
                campo.addItem(self.nomes.get(escolhido, "Microfone escolhido")+" · desconectado", escolhido)
            campo.setCurrentIndex(campo.findData(escolhido))
            campo.blockSignals(False)

    def _guardar(self, chave, valor):
        self.escolhas[chave] = valor
        self.j._cfg.setValue("virtual/"+chave, valor)
        self._enviar()

    def _enviar(self):
        if self.chave.ligado:
            self.motor.definir(virtual={**self.escolhas, "mudo": self.mudo, "gravar": self.gravando,
                                        "limpeza": self.escolhas["limpeza"] if self._funciona() and self.escolhas["limpeza"] else None})

    def _falta(self):
        """A IA que ainda pode ser baixada para a escolha atual."""
        escolha = self.escolhas["ia"]
        querem = ("rnnoise", "deepfilter") if escolha == "auto" else (escolha,) if escolha in NOMES else ()
        return next((m for m in querem if not ia_voz.presente(m)), None)

    def _funciona(self):
        return self.escolhas["ia"] == "auto" or not self._falta()

    def _trocar_limpeza(self, chave, campo):
        self._parar_gravacao()
        self.ia_estado = self.em_uso = self.lenta = None
        self._guardar(chave, campo.currentData())
        self._atualizar()

    def _baixar(self):
        modelo = self._falta()

        def baixar():
            try:
                ia_voz.baixar(modelo, self.baixando.emit)
            except OSError as erro:
                raise ErroDispositivo("Não foi possível baixar a IA. Confira a internet e o espaço em disco.") from erro
            except ValueError as erro:
                raise ErroDispositivo(str(erro)) from erro

        def fim(*_):
            self.baixar.setEnabled(True)
            self._enviar()
            self._atualizar()
        self.baixar.setEnabled(False)
        self.baixar.setText("Baixando a IA…")
        self.j.executar(baixar, fim, fim)

    def _comparar(self):
        self.antes.clear()
        self.depois.clear()
        self.gravando = True
        self._enviar()
        self._atualizar()

    def _parar_gravacao(self):
        """Uma gravação pela metade não serve para comparar."""
        if self.gravando:
            self.gravando = False
            self.antes.clear()
            self.depois.clear()

    def _gravar(self, dados):
        antes = b64decode(dados.get("antes", ""))
        self.antes += antes
        self.depois += b64decode(dados["pcm"])[:len(antes)]
        if len(self.antes) >= CINCO_SEGUNDOS:
            del self.antes[CINCO_SEGUNDOS:], self.depois[CINCO_SEGUNDOS:]
            self.gravando = False
            self._enviar()
        self._atualizar()

    def _ouvir(self, som):
        if not tocar(self, som, .5):
            self.j.aviso("A saída padrão não aceita o formato desta gravação.", erro=True)

    def _mostrar_ia(self, medidas=None):
        escolhida, tem, falta = bool(self.escolhas["limpeza"]), self._funciona(), self._falta()
        if medidas:
            self.em_uso, self.ia_estado = medidas["ia"], medidas.get("estado", self.ia_estado)
        m = ia_voz.MODELOS.get(falta)
        self.baixar.setVisible(escolhida and bool(m))
        if m and self.baixar.isEnabled():
            self.baixar.setText(f"Baixar {m.artigo} {m.titulo} ("+f"{m.tamanho/1e6:.1f} MB)".replace(".", ","))
        for parte in (self.qual, self.qual.titulo):
            parte.setVisible(escolhida)
        self.ia.setVisible(escolhida)
        for botao in (self.comparar, self.ouvir_antes, self.ouvir_depois):
            botao.setVisible(escolhida and tem)
        if not tem:
            texto = "IA gratuita que roda só neste PC. Até ela ser baixada, a voz passa sem tratamento."
        elif self.gravando:
            texto = f"Fale normalmente. Gravando na memória: {len(self.antes)/96000:.0f} de 5 segundos."
        elif self.chave.ligado and self.em_uso == "gator" and self.ia_estado != "carregando":
            quieto = medidas and medidas["voz"] == "espera"
            texto = "Noise Gator Hybrid   ·   "+("Som abaixado na pausa" if quieto else "Voz passando")
        elif not self.chave.ligado or not self.ia_estado:
            texto = DUAS_VEZES
        elif self.ia_estado != "pronta":
            texto = IA.get(self.ia_estado, "")
        elif medidas:
            quem = NOMES.get(self.em_uso, "IA")
            texto = "   ·   ".join((quem+(" em espera" if medidas["voz"] == "espera" else " limpando a voz"),
                                    f"Usa {medidas['uso']*100:.0f}% de um núcleo",
                                    f"Trabalhou {medidas['ativa']*100:.0f}% do último minuto"))
        else:
            texto = "IA pronta."
        if self.lenta and self.escolhas["ia"] == self.lenta != "rnnoise":
            texto += "\nO PC estava ocupado e ela se atrasou. A RNNoise é mais leve, e a Automática troca sozinha."
        self.ia.setText(texto)
        trabalha = self.ia_estado == "pronta" or self.em_uso == "gator"
        pronta = self.chave.ligado and trabalha and not self.mudo and not self.gravando
        self.comparar.setEnabled(pronta)
        tem_som = bool(self.antes) and not self.gravando
        self.ouvir_antes.setEnabled(tem_som)
        self.ouvir_depois.setEnabled(tem_som)

    def trocar(self, ligado):
        if not ligado:
            return self.desligar()
        self.mudo = self.na_reserva = False
        self.status.setText("Ligando o microfone no Windows…")
        self._enviar()
        self._prender_tecla()
        self._atualizar()

    def desligar(self, motivo=DESLIGADO):
        self.chave.definir(False)
        self.mudo = self.na_reserva = False
        self.gravando, self.ia_estado, self.em_uso, self.lenta = False, None, None, None
        self.antes.clear()
        self.depois.clear()
        self.motor.definir(virtual=None)
        registrar_tecla(int(self.j.winId()), "")
        self.nivel.setValue(0)
        self.status.setText(motivo)
        self._atualizar()

    def _atualizar(self):
        self.botao.setEnabled(self.chave.ligado)
        self.botao.setText("Reativar voz" if self.mudo else "Mudo")
        self._mostrar_ia()

    def receber(self, dados):
        if not self.chave.ligado:
            return
        if "lenta" in dados:
            self.lenta = dados["lenta"]
            return self._atualizar()
        if "ia" in dados:
            self.ia_estado = dados["ia"]
            if self.ia_estado != "pronta":
                self._parar_gravacao()
                self._enviar()
            return self._atualizar()
        if self.gravando and "pcm" in dados:
            self._gravar(dados)
        elif "limpeza" in dados:
            self._mostrar_ia(dados["limpeza"])
        situacao = dados.get("situacao")
        if situacao == "erro":
            return self.desligar(dados["erro"])
        if situacao == "ligado":
            self.status.setText("Ligado")
        elif "erro" in dados:
            self.nivel.setValue(0)
            self.status.setText(dados["erro"])
        elif "entrada" in dados:
            self.nivel.setValue(dados["pico"])
            nome = self.nomes.get(dados["entrada"], "microfone")
            if dados["reserva"] and not self.na_reserva:
                self._avisar(f"O microfone escolhido foi desconectado. Usando a reserva: {nome}.")
            self.na_reserva = dados["reserva"]
            self.status.setText("Mudo. Os outros programas recebem silêncio." if self.mudo else
                                f"Ligado   ·   {'Reserva em uso: ' if self.na_reserva else ''}{nome}")

    def tecla_apertada(self, qual):
        if qual == ID_TECLA:
            self.alternar_mudo()

    def alternar_mudo(self):
        if not self.chave.ligado:
            return
        self.mudo = not self.mudo
        self._parar_gravacao()
        self._enviar()
        self._atualizar()
        self.status.setText("Mudo. Os outros programas recebem silêncio." if self.mudo else "Ligado")
        self._avisar("Microfone mudo." if self.mudo else "Microfone ativo.", 1500)

    def _avisar(self, texto, ms=5000):
        self.j.aviso(texto)
        bandeja = getattr(self.j, "bandeja", None)
        if bandeja and bandeja.isVisible() and not self.j.isActiveWindow():
            bandeja.showMessage("Harkness Microphone", texto, bandeja.icon(), ms)

    def _trocar_tecla(self):
        self.j._cfg.setValue("virtual/tecla", self.tecla.currentData())
        if self.chave.ligado:
            self._prender_tecla()

    def _prender_tecla(self):
        if not registrar_tecla(int(self.j.winId()), self.tecla.currentData()):
            self.j.aviso(f"Outro programa já usa {self.tecla.currentText()}. Escolha outra tecla para o mudo.", erro=True)
