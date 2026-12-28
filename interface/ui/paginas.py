"""Páginas: periférico (resumo e seções) e configurações."""
import json
from dataclasses import replace
from pathlib import Path

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QFrame, QHBoxLayout, QLabel, QMessageBox,
                               QPushButton, QScrollArea, QStackedWidget, QVBoxLayout, QWidget)

from contrato import NOME_CONEXAO, Conexao, EstadoBateria
from periferic import zonas_luz
from periferic.controle import M719
from periferic.drivers import logitech_g203, rgb

from . import tema
from .ajustes_mouse import Botoes, Estagios, Frequencias, Luz
from .cena import Cena
from .icones import BotaoIcone
from .imagens import fotos
from .inicio import topo
from .mouse3d import m719
from .regua import Regua, Selo, cor_carga, milhar, selo_compatibilidade, selo_conexao
from .widgets import Chave, GraficoBateria, Painel, Segmentado, rotulo

NOME_BATERIA = {EstadoBateria.CARREGANDO: "Carregando", EstadoBateria.CHEIA: "Cheia",
                EstadoBateria.DESCARREGANDO: "Descarregando", EstadoBateria.DESCONHECIDO: "Sem leitura"}
SELO_BATERIA = {EstadoBateria.CARREGANDO: ("info", "raio"), EstadoBateria.CHEIA: ("ok", "certo"),
                EstadoBateria.DESCARREGANDO: ("neutro", "relogio"), EstadoBateria.DESCONHECIDO: ("neutro", "info")}
EFEITOS = {"Static": "Estático", "Breathing single": "Respiração", "Neon": "Neon", "Off": "Desligada"}
LARGURA = 1240


def transparente(w):
    w.setObjectName("transparente")
    return w


def abas_do(info):
    """Seções de um periférico, na ordem da barra lateral."""
    if info.tipo == "headset":
        return [("geral", "Resumo"), ("audio", "Áudio"), ("mic", "Microfone"), ("eq", "Equalizador"),
                ("bateria", "Bateria"), ("avancado", "Avançado")]
    return [("geral", "Resumo"), ("desempenho", "Desempenho"), ("botoes", "Botões"), ("luz", "Iluminação"),
            ("bateria", "Bateria"), ("avancado", "Avançado")]


def texto_firmware(info, estado):
    """A origem acompanha o número: no sem fio, a versão USB é a do receptor."""
    if estado.online and estado.firmware:
        return f"Firmware: {estado.firmware} · informado pelo aparelho"
    if info.versao_usb:
        dono = {Conexao.SEM_FIO: "receptor, ", Conexao.COM_FIO: "aparelho, "}.get(info.conexao, "")
        return f"Versão: {info.versao_usb} · {dono}via USB"
    return "Versão do firmware indisponível"


class Rolagem(QScrollArea):
    """Página rolável: 28 px no topo, 32 px nos lados e largura de leitura limitada."""
    def __init__(self, conteudo, largura=LARGURA, dona=None):
        super().__init__(dona)
        transparente(conteudo)
        conteudo.setMaximumWidth(largura)
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.caixa = transparente(QWidget())
        h = QHBoxLayout(self.caixa)
        self.setWidget(self.caixa)  # Antes do conteúdo: cada mudança de dona refaz o estilo de tudo o que vai junto.
        h.addWidget(conteudo, 1)
        self._margens()

    def _margens(self):
        m = (20, 22, 20, 22) if self.width() < 820 else (32, 28, 32, 32)
        self.caixa.layout().setContentsMargins(*m)

    def resizeEvent(self, e):
        self._margens()
        super().resizeEvent(e)


def pagina_rolavel(conteudo, dona=None):
    area = Rolagem(conteudo, 816 if isinstance(conteudo, PaginaConfig) else LARGURA, dona)
    area.caixa.layout().setAlignment(conteudo, Qt.AlignTop)
    return area


class PaginaDispositivo(QWidget):
    mudou = Signal(str)

    def __init__(self, info, estado, janela):
        super().__init__(janela.pilha)  # Nasce no lugar: encaixada só no fim, o Qt refaria o estilo da tela inteira.
        self.setObjectName("transparente")
        self.info, self.janela, self.estado = info, janela, estado
        self.nome = f"{info.marca} {info.nome}".strip()
        self.mouse = info.tipo == "mouse"
        self.aba = "geral"
        fora = QVBoxLayout(self)
        fora.setContentsMargins(0, 0, 0, 0)
        fora.setSpacing(0)
        self.permissao = transparente(QWidget())
        h = QHBoxLayout(self.permissao)
        h.setContentsMargins(32, 16, 32, 0)
        self.desbloquear = QCheckBox("Permitir alterações no mouse nesta sessão")
        self.desbloquear.setChecked(getattr(janela.backend, "permitir_escrita", False))
        self.desbloquear.toggled.connect(self._permitir)
        h.addWidget(self.desbloquear)
        fora.addWidget(self.permissao)
        self.pilha = transparente(QStackedWidget(self))
        fora.addWidget(self.pilha, 1)
        self.paginas = {}
        self._aba_geral()
        if self.mouse:
            self._aba_desempenho()
            self._aba_luz()
        self._aba_bateria()
        if self.mouse:
            self._aba_botoes()
            self._barra(fora)
        else:
            janela.som.selecionar(janela.saida_headset(info))
        self._aba_avancado()
        self.atualizar(estado)

    def voltar(self, info):
        """A tela ficou guardada enquanto outro aparelho estava aberto: retoma o que é da janela inteira."""
        self.info = info
        self.desbloquear.blockSignals(True)
        self.desbloquear.setChecked(getattr(self.janela.backend, "permitir_escrita", False))
        self.desbloquear.blockSignals(False)
        if self.mouse:
            self.versoes.conferir()
        else:
            self.janela.som.selecionar(self.janela.saida_headset(info))
        for area in self.paginas.values():
            area.verticalScrollBar().setValue(0)

    def abrir(self, aba):
        if aba not in dict(abas_do(self.info)):
            aba = "geral"
        self.aba = aba
        if aba in ("audio", "mic", "eq"):
            self._abrir_audio(aba)
        else:
            self.pilha.setCurrentWidget(self.paginas[aba])
        self._pendentes()
        self.informacoes.conferir()
        self.mudou.emit(aba)

    def _abrir_audio(self, aba):
        """O áudio é um só no Windows: os painéis da janela vêm para cá enquanto o headset está aberto."""
        j = self.janela
        j.mover_audio(self.pilha)
        uid = j.saida_headset(self.info)
        if aba == "audio":
            j.som.selecionar(uid)
        else:
            mic = j.microfone_headset(uid)
            if mic and mic != j.microfone.vinculo:
                j.microfone.parar()
                j.microfone.vinculo = mic
                j.microfone.preencher()
        self.pilha.setCurrentWidget(j.paineis_audio[("audio", "mic", "eq").index(aba)])

    # ---------- seções ----------
    def _coluna(self, aba, titulo, sub="", *acoes):
        pg = QWidget()
        v = QVBoxLayout(pg)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(20)
        cab, frase = topo(titulo, sub, *acoes)
        v.addLayout(cab)
        self.paginas[aba] = Rolagem(pg, dona=self.pilha)
        self.pilha.addWidget(self.paginas[aba])
        return v, frase

    def _aba_geral(self):
        v, frase = self._coluna("geral", self.nome)
        frase.hide()
        fichas = QHBoxLayout()
        fichas.setSpacing(8)
        self.s_conexao, self.s_perfil, self.s_compat = Selo(), Selo(), Selo()
        for s in (self.s_conexao, self.s_perfil, self.s_compat):
            fichas.addWidget(s)
        fichas.addStretch()
        v.addSpacing(-8)
        v.addLayout(fichas)
        self.cena = Cena(self.info, self.nome)
        self.produto = self.cena.produto
        if self.mouse:
            from .versoes import Versoes
            self.versoes = Versoes(self, self.info, self.cena)
        v.addWidget(self.cena, 1)
        if self.mouse:
            v.addWidget(self.versoes)
        c = self.cena.leitura
        self.leituras = {}
        if self.mouse:
            for chave, titulo, aba, ancora, dir, baixo in (
                    ("dpi", "Sensibilidade", "desempenho", (.5, .22), False, False),
                    ("polling", "Frequência", "desempenho", (.78, .2), True, False),
                    ("bateria", "Bateria", "bateria", (.12, .62), False, True),
                    ("iluminacao", "Iluminação", "luz", (.5, .82), True, True)):
                self.leituras[chave] = c(titulo, ancora, lambda k=chave, t=titulo, a=aba: self.atalho(k, t, a), dir, baixo)
        else:
            for chave, titulo, aba, ancora, dir, baixo in (
                    ("bateria", "Bateria", "bateria", (.42, .38), False, False),
                    ("audio", "Volume", "audio", (.8, .45), True, False),
                    ("mic", "Microfone", "mic", (.2, .75), False, True)):
                self.leituras[chave] = c(titulo, ancora, lambda a=aba: self.abrir(a), dir, baixo)
        self.l_avisos = rotulo("", "meta", True)
        v.addWidget(self.l_avisos)
        self.rapido = None
        if self.mouse:
            self.rapido = Painel()
            linha = QHBoxLayout()
            linha.addWidget(rotulo("Ajuste rápido de DPI", "h2"), 1)
            self.dif_rapida = rotulo("")
            linha.addWidget(self.dif_rapida)
            self.rapido.lay.addLayout(linha)
            self.p_dpi = Estagios(self)
            self.rapido.add(self.p_dpi.nova_regua())
            v.addWidget(self.rapido)

    def atalho(self, chave, titulo, aba):
        from .recursos import verificar
        if chave == "bateria" or verificar(self, self.info, self.janela.estados.get(self.info.id), chave, titulo):
            self.abrir(aba)

    def dpi_mudou(self):
        """Mantém a frase do resumo junto da régua que está sendo arrastada."""
        if self.rapido:
            d = self.p_dpi.rascunho-self.p_dpi.gravado
            self.dif_rapida.setText(f"{milhar(abs(d))} {'acima' if d > 0 else 'abaixo'} do gravado" if d else "Gravado no mouse")
            self.leituras["dpi"].definir(f"{milhar(self.p_dpi.rascunho)} DPI" if self.p_dpi.rascunho else "", self.leituras["dpi"].nota)

    def _aba_desempenho(self):
        v, self.sub_dpi = self._coluna("desempenho", "Desempenho", " ")
        v.addWidget(self.p_dpi)
        self.p_hz = Painel("Frequência")
        self.p_hz.lay.setSpacing(6)
        self.p_hz.add(rotulo("Mais envios por segundo deixam o ponteiro mais preciso e gastam mais bateria.", wrap=True))
        self.p_hz.lay.addSpacing(6)
        self.seg_hz = None
        v.addWidget(self.p_hz)
        self.l_sem_ajuste = rotulo("", "texto", True)
        v.addWidget(self.l_sem_ajuste)
        from .ponteiro import Ponteiro
        v.addWidget(Ponteiro(self.janela.modo_simulado))
        v.addStretch(1)

    def _aba_luz(self):
        v, self.sub_luz = self._coluna("luz", "Iluminação", "A prévia muda na hora. O mouse só muda quando você gravar.")
        self.zonas = Segmentado([("principal","Mouse"),("indicador","Indicador de DPI")],"principal")
        self.zonas.botoes["principal"].setToolTip("Abre os ajustes de iluminação do corpo do mouse.")
        self.zonas.mudou.connect(lambda _:self.atualizar(self.janela.estados[self.info.id]))
        v.addWidget(self.zonas)
        # Zonas que a HarknessHIDLib conhece neste modelo, enquanto o Harkness só mostra a prévia.
        self.zonas_modelo, self.luzes_previa = None, {}
        self.lugar_zonas = QVBoxLayout()
        v.addLayout(self.lugar_zonas)
        self.editor_luz = Luz(self)
        v.addWidget(self.editor_luz)
        self.sem_cor = rotulo("", "texto", True)
        v.addWidget(self.sem_cor)
        v.addStretch()

    def _aba_bateria(self):
        v, _ = self._coluna("bateria", "Bateria")
        p = Painel()
        p.lay.setContentsMargins(1, 1, 1, 1)
        p.lay.setSpacing(0)
        cab = QVBoxLayout()
        cab.setContentsMargins(21, 19, 21, 0)
        cab.setSpacing(4)
        cab.addWidget(rotulo("Carga do " + self.info.nome))
        linha = QHBoxLayout()
        linha.setSpacing(3)
        self.percentual = rotulo("", "percentual")
        linha.addWidget(self.percentual)
        self.unidade = rotulo("%", "unidade")
        linha.addWidget(self.unidade, 0, Qt.AlignBottom)
        linha.addSpacing(10)
        self.s_carga = Selo()
        linha.addWidget(self.s_carga, 0, Qt.AlignVCenter)
        linha.addStretch()
        self.detalhe_carga = rotulo("")
        linha.addWidget(self.detalhe_carga, 0, Qt.AlignVCenter)
        cab.addLayout(linha)
        p.lay.addLayout(cab)
        self.grafico = p.add(GraficoBateria())
        self.grafico.setMinimumHeight(330)
        v.addWidget(p, 1)
        a = Painel()
        linha = QHBoxLayout()
        textos = QVBoxLayout()
        textos.setSpacing(4)
        textos.addWidget(rotulo("Aviso de bateria baixa", "h2"))
        self.l_aviso = rotulo("", "meta", True)
        textos.addWidget(self.l_aviso)
        linha.addLayout(textos, 1)
        self.ch_aviso = Chave(self.janela.avisos_ligados)
        self.ch_aviso.setAccessibleName("Aviso de bateria baixa")
        self.ch_aviso.setToolTip("Liga ou desliga o aviso de bateria baixa para todos os dispositivos.")
        self.ch_aviso.mudou.connect(self._ligar_aviso)
        linha.addWidget(self.ch_aviso, 0, Qt.AlignTop)
        a.lay.addLayout(linha)
        self.r_aviso = a.add(Regua(range(5, 51, 5), 20, "Aviso em", lambda v: f"{v}%", cor_carga, tracos=46))
        self.r_aviso.setToolTip("Define o aviso deste dispositivo. O limite geral fica em Configurações.")
        self.r_aviso.escolhido.connect(self._limite)
        v.addWidget(a)

    def _aba_botoes(self):
        self.botoes_mouse = Botoes(self)
        mapear = QPushButton("Abrir macros e mapeamentos", objectName="btn")
        mapear.clicked.connect(lambda: self.janela.abrir_mapa("mouse", self.info.id))
        v, self.sub_botoes = self._coluna("botoes", "Botões", " ", self.botoes_mouse.reverter)
        v.addWidget(self.botoes_mouse)
        self.sem_botoes = rotulo("O mouse não informou as funções dos botões. Você ainda pode mapeá-los no Windows.", "texto", True)
        v.addWidget(self.sem_botoes)
        v.addWidget(mapear, 0, Qt.AlignLeft)
        v.addStretch()

    def _aba_avancado(self):
        v, _ = self._coluna("avancado", "Avançado", "Perfis, identificação e registros técnicos deste dispositivo." if self.mouse
                            else "Identificação e registros técnicos deste dispositivo.")
        if self.mouse:
            from .perfis import Perfis
            self.perfis = Perfis(self)
            v.addWidget(self.perfis)
        painel = Painel("Identificação")
        self.resumo_id = painel.add(rotulo("", "valor", True))
        self.l_fw = painel.add(rotulo("", "meta", True))
        self.diagnostico = painel.add(rotulo("", wrap=True))
        v.addWidget(painel)
        from .informacoes import Informacoes
        self.informacoes = Informacoes(self)
        v.addWidget(self.informacoes)
        from .diagnostico import Tecnico
        self.tecnico = Tecnico(self)
        v.addWidget(self.tecnico)
        v.addStretch()

    def _barra(self, fora):
        """Alterações à espera de confirmação. No Desempenho, o próprio cartão do DPI faz esse papel."""
        self.barra = QFrame(objectName="faixa")
        linha = QHBoxLayout(self.barra)
        linha.setContentsMargins(18, 10, 12, 10)
        linha.setSpacing(10)
        self.l_barra = rotulo("", "valor")
        linha.addWidget(self.l_barra, 1)
        self.ver = QPushButton(objectName="btn")
        self.ver.clicked.connect(self.mostrar_pendentes)
        self.b_descartar = QPushButton("Descartar", objectName="btn")
        self.b_descartar.clicked.connect(self.p_dpi._descartar)
        self.b_gravar = BotaoIcone("Gravar no mouse", "atualizacoes", "primario", acao=self.p_dpi._gravar)
        for b in (self.ver, self.b_descartar, self.b_gravar):
            linha.addWidget(b)
        self.moldura_barra = transparente(QWidget())
        m = QVBoxLayout(self.moldura_barra)
        m.setContentsMargins(20, 6, 20, 16)
        m.addWidget(self.barra)
        fora.addWidget(self.moldura_barra)

    def mostrar_pendentes(self):
        QMessageBox.information(self, "Alterações pendentes", self.janela.monitor.descricao())

    def _pendentes(self):
        if not self.mouse or not hasattr(self, "barra"):
            return
        m = self.janela.monitor
        meu = self.info.id == m.id
        n, gravando = len(m.pendentes) if meu else 0, meu and bool(m.ocupado or m.fila)
        no_cartao = self.aba == "desempenho" and not self.p_dpi.isHidden()
        self.moldura_barra.setVisible(bool(n or gravando) and not no_cartao)
        self.l_barra.setText("Gravando no mouse" if gravando and not n else
                             "1 alteração não gravada" if n == 1 else f"{n} alterações não gravadas")
        self.ver.setText(f"Ver alterações ({n})")
        for b in (self.ver, self.b_descartar, self.b_gravar):
            b.setVisible(bool(n))

    # ---------- ações (rodam fora da thread da tela) ----------
    def _permitir(self, ativo):
        self.janela.backend.permitir_escrita = ativo
        self.atualizar(self.janela.estados.get(self.info.id))

    def _exportar(self):
        dados = self.tecnico.dados()
        caminho,_ = QFileDialog.getSaveFileName(self,"Baixar diagnóstico",
                    "diagnostico-harkness.json","JSON (*.json)")
        if caminho:
            try:
                Path(caminho).write_text(json.dumps(dados,ensure_ascii=False,indent=2,
                                                       default=sorted),encoding="utf8")
            except OSError as exc:
                QMessageBox.warning(self,"Diagnóstico",str(exc))

    def _ajustar(self, funcao, *args):
        self.janela.monitor.ajustar(self.info.id,funcao,args)

    def _estagio(self, n):
        self._ajustar(self.janela.backend.definir_estagio_ativo, n)

    def _polling(self, hz):
        self._ajustar(self.janela.backend.definir_polling, hz)

    def _ligar_aviso(self, ligado):
        self.janela.definir_avisos(ligado)

    def _limite(self, valor):
        self.janela.notificacoes.definir_limite(self.info.id, valor)
        self._dizer_aviso()

    def _dizer_aviso(self):
        limite = self.janela.notificacoes.limite(self.info.id)
        ligado = self.janela.avisos_ligados
        self.l_aviso.setText(f"Avisa uma vez por descarga, ao chegar em {limite}%." if ligado else
                             "Desligado. Nenhum dispositivo avisa quando a carga está baixa.")
        self.r_aviso.setEnabled(ligado)
        return limite

    # ---------- dados ----------
    def atualizar(self, estado):
        if estado is None:
            return
        monitor = self.janela.monitor
        self.tecnico.registros()
        estado = self.estado = monitor.projetar(estado)
        from periferic.dispositivos import suporte
        caps = estado.capacidades
        self.s_conexao.definir(*self._conexao(estado))
        self.s_perfil.setVisible(bool(estado.online and estado.perfil_ativo))
        self.s_perfil.definir("neutro", "certo", f"Perfil {estado.perfil_ativo} ativo")
        self.s_compat.definir(*selo_compatibilidade(self.info, estado))
        self.resumo_id.setText(f"{self.nome}, {self.info.tipo}, {self.info.vid_pid.upper()}, "
                               f"suporte {suporte(self.info).split(chr(32),1)[-1].lower()}")
        self.l_fw.setText(texto_firmware(self.info, estado))
        self.informacoes.conferir()
        self.diagnostico.setText("Recursos informados pelo driver: " + (", ".join(sorted(caps)) or "nenhum")
                                 + (". Somente leitura: " + ", ".join(sorted(estado.detectados)) if estado.detectados else "")
                                 + "".join(f". {k}: {v}" for k, v in estado.tecnicos.items()))
        self.l_avisos.setText("\n".join(estado.avisos))
        self.l_avisos.setVisible(bool(estado.avisos))
        if self.info.id == M719:
            self.produto.iluminar(estado.cor)
        editar = estado.online and not self.info.conflitos and (
            self.janela.modo_simulado or self.desbloquear.isChecked())
        self.permissao.setVisible(self.mouse and not self.janela.modo_simulado
                                  and (self.info.id == M719 or self.info.vid_pid in logitech_g203.PIDS)
                                  and bool(caps - {"bateria"}))
        limite = self._bateria(estado)
        if self.mouse:
            self._mouse(estado, editar, limite)
            self.versoes.iluminar(estado)
        else:
            self._headset()
        self.cena.organizar()
        self._pendentes()

    @staticmethod
    def _conexao(estado):
        tipo, simbolo, texto, dica = selo_conexao(estado)
        return (tipo, simbolo, NOME_CONEXAO[estado.conexao] if texto == "Conectado" else texto, dica)

    def _bateria(self, estado):
        nivel = estado.bateria_percent
        self.percentual.setText(str(nivel) if nivel is not None else "Sem leitura")
        self.unidade.setVisible(nivel is not None)
        self.s_carga.definir(*SELO_BATERIA[estado.bateria_estado], NOME_BATERIA[estado.bateria_estado])
        self.s_carga.setVisible(nivel is not None)
        self.detalhe_carga.setText(", ".join(filter(None, (estado.tempo_carga, f"{estado.bateria_mv} mV" if estado.bateria_mv else ""))))
        self.grafico.situacoes = self.janela.situacoes.get(self.info.id, {})
        self.grafico.definir(self.janela.historico.get(self.info.id, []))
        self.ch_aviso.definir(self.janela.avisos_ligados)
        limite = self._dizer_aviso()
        if not self.r_aviso.isSliderDown():
            if limite not in self.r_aviso.valores:
                self.r_aviso.definir_valores([*range(5, 51, 5), limite], limite)
            self.r_aviso.definir(limite)
        nota = f"Aviso em {limite}%" if self.janela.avisos_ligados else "Aviso desligado"
        if estado.bateria_estado == EstadoBateria.CARREGANDO:
            nota = estado.tempo_carga or "Carregando"
        self.leituras["bateria"].definir(f"{nivel}%" if nivel is not None else "", nota)
        return limite

    def _headset(self):
        som = self.janela.som
        texto = som.percentual.text()
        self.leituras["audio"].definir(texto if texto.endswith("%") else "Ajustar", "Saída do Windows")
        mic = self.janela.microfone_headset(self.janela.saida_headset(self.info))
        self.leituras["mic"].definir("Integrado" if mic else "Escolher", "Testar e ajustar a voz")

    def _mouse(self, estado, editar, limite):
        caps = estado.capacidades
        self.perfis.setVisible(self.info.vid_pid not in logitech_g203.PIDS
                               and bool(caps - {"bateria"})
                               and bool(estado.dpi_opcoes or estado.botoes or estado.luz))
        n = len(estado.dpi_estagios)
        self.leituras["dpi"].definir(f"{milhar(estado.dpi)} DPI" if estado.dpi else "",
                                     f"Estágio {estado.estagio_ativo} de {n}" if estado.estagio_ativo and n > 1 else "Valor atual")
        self.leituras["polling"].definir(f"{milhar(estado.polling_hz)} Hz" if estado.polling_hz else "", "Envios por segundo")
        modo = estado.luz.get("mode")
        brilho = estado.luz.get("brightness")
        self.leituras["iluminacao"].definir(EFEITOS.get(modo, modo) if modo else (estado.cor or "").upper(),
                                            f"Brilho {brilho}%" if brilho and modo != "Off" else "Sem brilho" if modo == "Off" else "Cor atual")
        tem_dpi = "dpi" in caps and bool(estado.dpi_opcoes)
        tem_estagio = "estagio" in caps and bool(estado.dpi_estagios)
        tem_hz = "polling" in caps and bool(estado.polling_suportados)
        self.p_dpi.setVisible(tem_dpi or tem_estagio)
        self.rapido.setVisible(tem_dpi or tem_estagio)
        self.p_dpi.atualizar(estado, editar)
        exato = len(self.p_dpi.regua.valores) == self.p_dpi.regua.tracos()
        self.sub_dpi.setText("Arraste a régua ou digite o valor." + (" Cada traço é um DPI que o sensor aceita." if exato else "")
                             if tem_dpi else "Escolha um dos estágios gravados no mouse." if tem_estagio else "")
        self.sub_dpi.setVisible(tem_dpi or tem_estagio)
        self.p_hz.setVisible(tem_hz)
        self.p_hz.setEnabled(editar)
        if tem_hz:
            if self.seg_hz is None or list(self.seg_hz.botoes) != estado.polling_suportados:
                if self.seg_hz:
                    self.seg_hz.deleteLater()
                self.seg_hz = Frequencias(estado.polling_suportados, estado.polling_hz)
                self.seg_hz.mudou.connect(self._polling)
                self.p_hz.add(self.seg_hz)
            self.seg_hz.definir(estado.polling_hz)
        falta_driver = self.info.id == M719 and not getattr(self.janela.backend, "controle_ativo", True)
        self.l_sem_ajuste.setVisible(not (tem_dpi or tem_hz or tem_estagio))
        self.l_sem_ajuste.setText("Instale o driver de ajustes pela faixa no fim da janela." if falta_driver else
                                  "O Harkness lê o DPI e a frequência deste mouse, mas ainda não altera neste modelo. "
                                  "Os ajustes do Windows estão abaixo." if estado.detectados & {"dpi", "polling"} else
                                  "Este mouse não expõe ajustes de DPI nem de frequência. Os do Windows estão abaixo.")
        self.botoes_mouse.atualizar(estado, editar)
        self.sub_botoes.setText("Aponte um número no mouse para achar o botão na lista, ou o contrário." if self.botoes_mouse.mapa
                                else "Escolha a função de cada botão.")
        self.sub_botoes.setVisible(bool(estado.botoes))
        self.sem_botoes.setVisible(not estado.botoes)
        self._luz(estado, editar, falta_driver)

    def _zonas_do_modelo(self, previa):
        """Abas com as zonas de luz da biblioteca. Devolve a zona aberta, ou "" se não houver o que separar."""
        ficha = fotos().perfis.get(self.info.id)
        mapa = (getattr(ficha, "especificacoes", None) or {}).get("iluminacao", {})
        zonas = [z["zona"] for z in mapa.get("zonas", ())] if previa else []
        zonas = zonas if len(zonas) > 1 else []
        if zonas != (list(self.zonas_modelo.botoes) if self.zonas_modelo else []):
            if self.zonas_modelo:
                self.zonas_modelo.hide()
                self.zonas_modelo.deleteLater()
                self.zonas_modelo = None
            if zonas:
                self.zonas_modelo = Segmentado([(z, zonas_luz.nome(z)) for z in zonas], zonas[0])
                self.zonas_modelo.mudou.connect(lambda _: self.atualizar(self.janela.estados[self.info.id]))
                self.lugar_zonas.addWidget(self.zonas_modelo, 0, Qt.AlignLeft)
        return mapa, next((z for z in zonas if self.zonas_modelo.botoes[z].isChecked()), "")

    def _previa_por_zona(self, estado, zona):
        """Cada zona guarda a própria cor, efeito e brilho enquanto a página está aberta. Nada vai para o mouse."""
        ed = self.editor_luz
        if ed.chave and ed.chave != zona:
            self.luzes_previa[ed.chave] = ed.cor, ed.modo, ed.brilho
        padrao = "#ffffff", "Static", 100
        cor, modo, brilho = self.luzes_previa.get(zona, padrao)
        zonas = list(self.zonas_modelo.botoes)
        # A prévia tem dois lugares: a roda e o resto do mouse, que mostra a primeira zona fora da roda.
        par = next((z for z in zonas if (z == "roda") != (zona == "roda")), None)
        ed.atualizar(replace(estado, luz=dict(rgb.painel(), mode=modo, brightness=brilho), cor=cor), True, previa=True,
                     zona="roda" if zona == "roda" else "principal",
                     outra=self.luzes_previa.get(par, padrao) if par else None, chave=zona)

    def _luz(self, estado, editar, falta_driver):
        caps, luz = estado.capacidades, estado.luz
        efeitos = bool(luz.get("modes") and luz.get("levels"))
        previa = "iluminacao" not in caps and not efeitos
        if previa:
            luz = rgb.painel()
        elif not efeitos:
            luz = dict(rgb.painel(), modes=["Static"], colors=["Static"], somente_cor=True)
        mapa, zona = self._zonas_do_modelo(previa)
        led = estado.indicador
        zonas = bool(led.get("modes") or "cor_estagio" in caps)
        separada = m719(estado.id)
        self.zonas.setVisible(zonas)
        self.zonas.botoes["principal"].setText("Luz traseira" if separada else "Mouse")
        self.zonas.botoes["indicador"].setText("Luz da roda" if separada else "Indicador de DPI")
        secundario = zonas and self.zonas.botoes["indicador"].isChecked()
        principal = estado.cor or "#ffffff", luz.get("mode") or "Off", luz.get("brightness") or 100
        roda = (estado.cor_estagio or "#ffffff", led.get("mode") or "Static", 100) if zonas else None
        if secundario:
            # O indicador não tem brilho; a cor é a do estágio de DPI em uso.
            modos = led.get("modes") or ["Static"]
            ficha = dict(mode=led.get("mode") if led.get("modes") else "Static", modes=modos, brightness=100, levels=[100],
                         colors=[m for m in modos if m != "Off"] if "cor_estagio" in caps else [])
            self.editor_luz.atualizar(replace(estado, luz=ficha, cor=estado.cor_estagio), editar, zona="roda", outra=principal)
        elif zona:
            self._previa_por_zona(estado, zona)
        else:
            self.editor_luz.atualizar(replace(estado, luz=luz), editar or previa, previa=previa, outra=roda)
        self.sub_luz.setText(f"Mostra a cor do estágio de DPI em uso ({estado.estagio_ativo or 1} de {len(estado.dpi_estagios) or 1}). "
                             "Cada estágio guarda a sua cor." if secundario else
                             f"Zonas deste modelo: {zonas_luz.resumo(mapa)}. O Harkness ainda não altera a luz dele: esta é só uma prévia."
                             if previa and mapa else
                             "O mouse tem luz, mas o Harkness ainda não altera neste modelo. Esta é só uma prévia."
                             if previa and "iluminacao" in estado.detectados else
                             "Esta é só uma prévia. O mouse não muda." if previa else
                             "A prévia muda na hora. O mouse só muda quando você gravar.")
        self.sem_cor.setVisible(not previa and not efeitos and not caps & {"iluminacao", "cor_estagio"})
        self.sem_cor.setText("Instale o driver de ajustes pela faixa no fim da janela." if falta_driver else
                             "O mouse não informou controles de iluminação compatíveis.")


class PaginaConfig(QWidget):
    mudou = Signal()

    def __init__(self, janela):
        super().__init__()
        self.setObjectName("transparente")
        self.janela = janela
        janela.pagina_config = self
        v = QVBoxLayout(self)
        v.setSpacing(16)
        v.setContentsMargins(0, 0, 0, 0)
        t = QLabel("Configurações")
        t.setObjectName("titulo")
        v.addWidget(t)
        from .comportamento import Comportamento,Compartilhar
        janela.preferencias=Comportamento(janela)
        janela.compartilhar=Compartilhar(janela)
        v.addWidget(janela.preferencias)
        v.addWidget(janela.compartilhar)
        from .dados_biblioteca import DadosBiblioteca
        self.dados_biblioteca = DadosBiblioteca(janela)
        v.addWidget(self.dados_biblioteca)
        from .notificacoes import Notificacoes
        janela.notificacoes = Notificacoes(janela)
        v.addWidget(janela.notificacoes)
        from .administrador import PainelAdministrador
        self.administrador = PainelAdministrador(janela)
        v.addWidget(self.administrador)

        p = Painel("Aviso de bateria baixa")
        linha = QHBoxLayout()
        txt = QVBoxLayout()
        txt.setSpacing(2)
        titulo_aviso = rotulo("Notificar quando a bateria estiver baixa", "valor")
        titulo_aviso.setToolTip("Ativa ou desativa o aviso de bateria baixa para os dispositivos monitorados.")
        txt.addWidget(titulo_aviso)
        txt.addWidget(rotulo("Mostra uma notificação do Windows uma vez por descarga."))
        linha.addLayout(txt, 1)
        self.chave = Chave(janela.avisos_ligados)
        self.chave.setToolTip('Mostra uma notificação de bateria baixa uma vez por descarga.')
        self.chave.mudou.connect(self._ligar)
        linha.addWidget(self.chave)
        p.lay.addLayout(linha)
        sep = QFrame()
        sep.setObjectName("linha")
        p.add(sep)
        self.l_lim = rotulo("", "valor")
        p.add(self.l_lim)
        valores = {*range(5, 51, 5), min(50, max(5, janela.limite))}
        self.regua = p.add(Regua(valores, janela.limite, "Limite do aviso", lambda v: f"{v}%", cor_carga, tracos=46))
        self.regua.setToolTip('Escolha a porcentagem de carga que dispara o aviso padrão de bateria baixa.')
        self.regua.escolhido.connect(self._limite)
        self._limite(janela.limite)
        v.addWidget(p)

        ponte = Painel("Importar limite de uma instalação anterior")
        self.status = rotulo("O Harkness usa HID direto. Só consulte se quiser importar o limite de uma instalação anterior.",wrap=True)
        ponte.add(self.status)
        acoes = QHBoxLayout()
        self.verificar = QPushButton("Consultar serviço local")
        self.verificar.setEnabled(not janela.modo_simulado)
        self.verificar.clicked.connect(self._consultar)
        self.copiar = QPushButton("Usar limite")
        self.copiar.hide()
        self.copiar.clicked.connect(self._importar)
        for btn in (self.verificar,self.copiar):
            btn.setObjectName("btn")
            btn.setCursor(Qt.PointingHandCursor)
            acoes.addWidget(btn)
        acoes.addStretch()
        ponte.lay.addLayout(acoes)
        v.addWidget(ponte)

        s = Painel("Sobre")
        s.add(rotulo(janela.windowTitle(), "valor"))
        s.add(rotulo("Gerenciamento de periféricos e monitoramento do computador. GNU AGPL-3.0", "meta",wrap=True))
        creditos=QPushButton("Créditos e licenças",objectName="btn")
        creditos.setToolTip("Exibe autoria, avisos de licença e componentes de captura.")
        creditos.clicked.connect(self.creditos)
        s.add(creditos)
        v.addWidget(s)
        v.addStretch(1)

    def creditos(self):
        from PySide6.QtWidgets import QDialog,QPlainTextEdit
        from .creditos import avisos
        caixa=QDialog(self)
        caixa.setWindowTitle("Créditos e licenças")
        caixa.resize(680,480)
        v=QVBoxLayout(caixa)
        texto=QPlainTextEdit(readOnly=True)
        v.addWidget(texto)
        texto.setPlainText(avisos())
        caixa.exec()
        caixa.deleteLater()

    def _consultar(self):
        self.copiar.hide()
        self.verificar.setEnabled(False)
        self.status.setText("Consultando serviço local…")
        self.janela.executar(self.janela.backend.consultar_bridge,self._resultado,self._falha)

    def _resultado(self,estado):
        self.verificar.setEnabled(True)
        self.limite_bridge = estado.limite
        self.status.setText(f"Versão {estado.versao}, alerta em {estado.limite}%")
        self.copiar.setVisible(5 <= estado.limite <= 50)

    def _importar(self):
        self.regua.definir_valores({*range(5, 51, 5), self.limite_bridge}, self.limite_bridge)
        self._limite(self.limite_bridge)

    def _falha(self):
        self.verificar.setEnabled(True)
        self.status.setText("Serviço local indisponível. O monitoramento USB funciona de forma independente.")

    def _ligar(self, ligado):
        self.janela.avisos_ligados = ligado
        self.janela.salvar_config()

    def _limite(self, valor):
        self.janela.limite = valor
        self.l_lim.setText(f"Avisar quando a bateria chegar a {valor}%")
        self.janela.salvar_config()
