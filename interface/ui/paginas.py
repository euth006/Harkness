"""Páginas: início (prateleira de dispositivos), página do dispositivo e configurações."""
from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QColorDialog, QCheckBox, QFileDialog, QMessageBox
from dataclasses import asdict, replace
import json
from pathlib import Path
from periferic.controle import M719
from periferic.drivers import logitech_g203, rgb
from PySide6.QtWidgets import (QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSlider,
                               QStackedWidget, QVBoxLayout, QWidget)

from contrato import Conexao, EstadoBateria

from . import tema
from .ajustes_mouse import Estagios, Luz, Botoes
from .produto import Produto
from .widgets import ( Chave, Fichas, Figura, GraficoBateria, IconeBateria, Painel,
                      Segmentado, rotulo)

from contrato import NOME_CONEXAO
NOME_BATERIA = {EstadoBateria.CARREGANDO: "Carregando", EstadoBateria.CHEIA: "Cheia",
                EstadoBateria.DESCARREGANDO: "Descarregando", EstadoBateria.DESCONHECIDO: "Sem leitura"}


def transparente(w):
    w.setObjectName("transparente")
    return w


def pagina_rolavel(conteudo):
    """Conteúdo com 28px de topo, 32px laterais e largura máxima de 1160px."""
    conteudo.setObjectName("transparente")
    conteudo.setMaximumWidth(816 if isinstance(conteudo,PaginaConfig) else 1160)
    caixa = transparente(QWidget())
    h = QHBoxLayout(caixa)
    h.setContentsMargins(32, 28, 32, 28)
    h.addWidget(conteudo, 1, Qt.AlignTop)
    area = QScrollArea()
    area.setWidgetResizable(True)
    area.setFrameShape(QFrame.NoFrame)
    area.setWidget(caixa)
    return area


class PaginaDispositivo(QWidget):
    def __init__(self, info, estado, janela):
        super().__init__()
        self.setObjectName("transparente")
        self.info, self.janela = info, janela
        self.estado = estado
        raiz = QHBoxLayout(self)
        raiz.setContentsMargins(32, 28, 32, 28)
        raiz.setSpacing(16)

        # trilho do dispositivo: caminho, nome, conexão e a arte sozinha na página
        trilho = transparente(QWidget())
        trilho.setFixedWidth(274)
        r = QVBoxLayout(trilho)
        r.setContentsMargins(0, 0, 0, 0)
        r.setSpacing(6)
        voltar = QPushButton("Dispositivos")
        voltar.setObjectName("nav")
        voltar.setCursor(Qt.PointingHandCursor)
        voltar.setStyleSheet("QPushButton#nav { min-height: 20px; padding: 0; font-size: 11px; color: %s; }" % tema.TEXT3)
        voltar.clicked.connect(janela.mostrar_home)
        r.addWidget(voltar, 0, Qt.AlignLeft)
        nome = QLabel(f"{info.marca} {info.nome}")
        nome.setObjectName("titulo")
        nome.setWordWrap(True)
        r.addWidget(nome)
        self.conexao = QLabel()
        self.conexao.setObjectName("ok")
        r.addWidget(self.conexao)
        self.produto = Produto(info.id, tipo=info.tipo,nome=f"{info.marca} {info.nome}")
        self.produto.setFixedHeight(300)
        r.addWidget(self.produto)
        r.addStretch()
        raiz.addWidget(trilho)

        # área de trabalho: abas em poço de 40px e painéis
        area = transparente(QWidget())
        w = QVBoxLayout(area)
        w.setContentsMargins(0, 0, 0, 0)
        w.setSpacing(16)
        opcoes = [("geral", "Visão geral")]
        if info.tipo == "mouse":
            opcoes.extend([("desempenho", "Desempenho"), ("botoes","Botões"), ("luz", "Iluminação"),
                           ("avancado","Avançado")])
        opcoes.append(("bateria", "Bateria"))
        if info.tipo=="headset":
            opcoes.extend([("audio","Áudio"),("mic","Microfone"),("eq","Equalizador"),("avancado","Avançado")])
        self.abas = abas = Segmentado(opcoes, "geral")
        abas.setStyleSheet("QPushButton#chave { padding:0 7px; }")
        w.addWidget(abas, 0, Qt.AlignLeft)
        self.desbloquear = QCheckBox("Permitir alterações no mouse nesta sessão")
        self.desbloquear.setChecked(getattr(janela.backend, "permitir_escrita", False))
        self.desbloquear.toggled.connect(self._permitir)
        w.addWidget(self.desbloquear)
        self.pilha = QStackedWidget()
        self.pilha.setObjectName("transparente")
        w.addWidget(self.pilha, 1)
        if info.tipo=="mouse":
            self.barra = QFrame(objectName="painel")
            linha = QHBoxLayout(self.barra)
            self.ver = QPushButton(objectName="btn")
            self.ver.clicked.connect(lambda:QMessageBox.information(self,"Alterações pendentes",janela.monitor.descricao()))
            linha.addWidget(self.ver)
            linha.addStretch()
            for texto,fn in [("Descartar",janela.monitor.descartar),("Aplicar alterações",janela.monitor.aplicar)]:
                b = QPushButton(texto,objectName="primario" if texto.startswith("Aplicar") else "btn")
                b.clicked.connect(fn)
                linha.addWidget(b)
            w.addWidget(self.barra)
        ordem=("geral","desempenho","luz","bateria")+(("audio","mic","eq","avancado") if info.tipo=="headset" else ("botoes","avancado"))
        abas.mudou.connect(lambda k:self.pilha.setCurrentIndex(ordem.index(k)))
        area.setMaximumWidth(864)
        raiz.insertStretch(0,1)
        raiz.addWidget(area, 1000)
        raiz.addStretch(1)

        self._aba_geral()
        self._aba_desempenho()
        self._aba_luz()
        self._aba_bateria()
        if info.tipo == "mouse":
            v = self._coluna()
            self.botoes_mouse = Botoes(self)
            v.addWidget(self.botoes_mouse)
            mapear = QPushButton("Abrir mapeamentos do Windows",objectName="btn")
            mapear.clicked.connect(lambda: janela.abrir_mapa("mouse",info.id))
            v.addWidget(mapear,0,Qt.AlignLeft)
            v.addStretch()
            v = self._coluna()
            painel = Painel("Diagnóstico")
            painel.add(rotulo(f"{info.marca} {info.nome}", "valor"))
            self.identificador = painel.add(rotulo(""))
            self.diagnostico = painel.add(rotulo("",wrap=True))
            v.addWidget(painel)
            from .diagnostico import Tecnico
            self.tecnico=Tecnico(self)
            v.addWidget(self.tecnico)
            from .perfis import Perfis
            self.perfis = Perfis(self)
            v.addWidget(self.perfis)
            v.addStretch()
        if info.tipo == "headset":
            for k in ("audio","mic","eq","avancado"):
                abas.botoes[k].hide()
            uid=janela.saida_headset(info)
            janela.som.selecionar(uid)
            coluna=self.pilha.widget(0).widget().layout()
            coluna.insertWidget(1,janela.som)
            janela.som.show()
            mic=janela.microfone_headset(uid)
            if mic:
                janela.microfone.parar()
                janela.microfone.vinculo=mic
                janela.microfone.preencher()
                janela.pag_microfone.setMinimumHeight(415)
                coluna.insertWidget(2,janela.pag_microfone)
                janela.pag_microfone.show()
                eq=QPushButton("Equalizador de voz",checkable=True,objectName="btn")
                eq.setToolTip("Expande os ajustes de voz do microfone associado a este headset.")
                coluna.insertWidget(3,eq)
                coluna.insertWidget(4,janela.pag_eq)
                janela.pag_eq.setMinimumHeight(345)
                janela.pag_eq.hide()
                eq.toggled.connect(janela.pag_eq.setVisible)
            from .diagnostico import Tecnico
            self.tecnico=Tecnico(self)
            detalhes=QPushButton("Diagnóstico do headset",checkable=True,objectName="btn")
            detalhes.setToolTip("Mostra os dados técnicos do headset.")
            coluna.insertWidget(coluna.count()-1,detalhes)
            coluna.insertWidget(coluna.count()-1,self.tecnico)
            self.tecnico.hide()
            detalhes.toggled.connect(self.tecnico.setVisible)
            # Mantém a navegação interna de versões anteriores.
            def abrir_secao(k):
                if k in ("audio","mic","eq"):
                    janela.mover_audio(self.pilha)
                    self.pilha.setCurrentWidget(janela.paineis_audio[("audio","mic","eq").index(k)])
            abas.mudou.connect(abrir_secao)
        self.atualizar(estado)

    # ---------- abas ----------
    def _coluna(self):
        pg = transparente(QWidget())
        v = QVBoxLayout(pg)
        v.setContentsMargins(0, 0, 0, 0)
        v.setSpacing(16)
        area = QScrollArea()
        area.setFrameShape(QFrame.NoFrame)
        area.setWidgetResizable(True)
        area.setWidget(pg)
        self.pilha.addWidget(area)
        return v

    def _aba_geral(self):
        v = self._coluna()
        self.atual = p = Painel("Configuração atual")
        self.resumo_id = p.add(rotulo("",wrap=True))
        figs = QHBoxLayout()
        figs.setSpacing(40)
        self.f_dpi, self.f_hz, self.f_bat = Figura("Sensibilidade"), Figura("Taxa de polling"), Figura("Bateria")
        for f in (self.f_dpi, self.f_hz, self.f_bat):
            figs.addWidget(f,1)
        p.lay.addLayout(figs)
        self.fichas_geral = Fichas()
        self.fichas_geral.escolheu.connect(self._estagio)
        p.add(self.fichas_geral)
        v.addWidget(p)
        baixo = QHBoxLayout()
        graf = Painel("Bateria ao longo do tempo")
        self.resumo_grafico = graf.add(GraficoBateria())
        baixo.addWidget(graf,1)
        self.p_fw = Painel("Firmware")
        baixo.addWidget(self.p_fw,1)
        v.addLayout(baixo)
        self.l_fw = rotulo("–", "valor")
        self.p_fw.add(self.l_fw)
        self.l_avisos = rotulo("", "meta", wrap=True)
        self.p_fw.add(self.l_avisos)
        self.p_fw.lay.addStretch()
        v.addStretch(1)

    def _aba_desempenho(self):
        v = self._coluna()
        v.parentWidget().setObjectName("desempenhoMouse")
        v.setSizeConstraint(QVBoxLayout.SetMinAndMaxSize)
        v.setSpacing(12)
        self.metricas = {}
        if self.info.tipo=="mouse":
            faixa = QHBoxLayout()
            faixa.setSpacing(10)
            for chave,titulo in (("dpi","Sensibilidade"),("hz","Frequência"),("estagio","Estágio ativo")):
                bloco = Painel()
                bloco.lay.setContentsMargins(14,10,14,10)
                bloco.lay.setSpacing(2)
                bloco.add(rotulo(titulo,"meta"))
                self.metricas[chave] = bloco.add(rotulo("—","h2"))
                faixa.addWidget(bloco,1)
            v.addLayout(faixa)
            from .mouse3d import Mouse3D
            v.addWidget(Mouse3D(self.info.id))
        self.p_dpi = Estagios(self)
        v.addWidget(self.p_dpi)

        self.p_hz = Painel("Frequência de reporte")
        self.hz_atual = self.p_hz.add(rotulo("","valor"))
        self.p_hz.add(rotulo("Taxas maiores atualizam o cursor com mais frequência e podem consumir mais bateria.",wrap=True))
        self.seg_hz = None
        self.v_hz = self.p_hz.lay
        v.addWidget(self.p_hz)
        self.l_sem_ajuste = rotulo("Este dispositivo não expõe ajustes de DPI nem de taxa por aqui.", "meta", wrap=True)
        v.addWidget(self.l_sem_ajuste)
        if self.info.tipo == "mouse":
            from .ponteiro import Ponteiro
            v.addWidget(Ponteiro(self.janela.modo_simulado))
        v.addStretch(1)

    def _aba_luz(self):
        v = self._coluna()
        self.zonas = Segmentado([("principal","Mouse"),("indicador","Indicador de DPI")],"principal")
        self.zonas.botoes["principal"].setToolTip("Abre os ajustes de iluminação do corpo do mouse.")
        self.zonas.mudou.connect(lambda _:self.atualizar(self.janela.estados[self.info.id]))
        v.addWidget(self.zonas)
        self.indicador = Painel("Iluminação do indicador de DPI")
        self.modos_led = None
        v.addWidget(self.indicador)
        self.editor_luz = Luz(self)
        v.addWidget(self.editor_luz)
        self.luzes = {}
        for chave, titulo in [("cor_estagio", "Indicador do estágio de DPI")]:
            painel = Painel(titulo)
            linha = QHBoxLayout()
            amostra = QLabel()
            amostra.setFixedSize(36, 36)
            linha.addWidget(amostra)
            valor = rotulo("", "valor")
            linha.addWidget(valor, 1)
            escolher = QPushButton("Escolher cor", objectName="btn")
            escolher.clicked.connect(lambda _, k=chave: self._cor(k))
            linha.addWidget(escolher)
            painel.lay.addLayout(linha)
            self.luzes[chave] = painel, amostra, valor
            v.addWidget(painel)
        self.sem_cor = rotulo("O mouse não informou controles de iluminação compatíveis.", wrap=True)
        v.addWidget(self.sem_cor)
        v.addStretch()

    def _permitir(self, ativo):
        self.janela.backend.permitir_escrita = ativo
        self.atualizar(self.janela.estados.get(self.info.id))

    def _cor(self, chave):
        etapa = self.estado.estagio_ativo if chave == "cor_estagio" else None
        atual = self.estado.cor_estagio if etapa else self.estado.cor
        cor = QColorDialog.getColor(QColor(atual or tema.ACCENT), self, "Aplicar cor ao mouse")
        if cor.isValid():
            self._ajustar(self.janela.backend.definir_cor, cor.name(), etapa)

    def _exportar(self):
        dados = self.tecnico.dados()
        caminho,_ = QFileDialog.getSaveFileName(self,"Baixar diagnóstico",
                    "diagnostico-openperiferic.json","JSON (*.json)")
        if caminho:
            try:
                Path(caminho).write_text(json.dumps(dados,ensure_ascii=False,indent=2,
                                                       default=sorted),encoding="utf8")
            except OSError as exc:
                QMessageBox.warning(self,"Diagnóstico",str(exc))

    def _ajustar(self, funcao, *args):
        self.janela.monitor.ajustar(self.info.id,funcao,args)

    def _aba_bateria(self):
        v = self._coluna()
        p = Painel("Bateria nos últimos 7 dias")
        linha = QHBoxLayout()
        self.icone_carga = IconeBateria()
        linha.addWidget(self.icone_carga)
        self.detalhe_carga = rotulo("", "meta", True)
        linha.addWidget(self.detalhe_carga, 1)
        p.lay.addLayout(linha)
        self.grafico = GraficoBateria()
        p.add(self.grafico)
        v.addWidget(p)
        a = Painel("Aviso de bateria baixa")
        self.l_aviso = rotulo("", "meta", wrap=True)
        a.add(self.l_aviso)
        v.addWidget(a)
        v.addStretch(1)

    # ---------- ações (rodam fora da thread da tela) ----------
    def _estagio(self, n):
        self._ajustar(self.janela.backend.definir_estagio_ativo, n)

    def _polling(self, hz):
        self._ajustar(self.janela.backend.definir_polling, hz)

    # ---------- dados ----------
    def atualizar(self, estado):
        if estado is None:
            return
        monitor = self.janela.monitor
        if hasattr(self,"tecnico"):
            self.tecnico.registros()
        estado = monitor.projetar(estado)
        self.estado = estado
        if hasattr(self,"barra"):
            self.barra.setVisible(bool(monitor.pendentes) and self.info.id==monitor.id)
            self.ver.setText(f"Ver alterações ({len(monitor.pendentes)})")
        from periferic.dispositivos import suporte
        self.resumo_id.setText(f"{self.info.marca} {self.info.nome}   ·   {self.info.tipo.capitalize()}   ·   "
                               f"{self.info.vid_pid.upper()}   ·   {suporte(self.info).split(chr(32),1)[-1]}")
        if hasattr(self, "identificador"):
            self.identificador.setText(f"VID / PID     {self.info.vid_pid.upper()}")
        if self.info.id == M719:
            self.produto.iluminar(estado.cor)
        caps = estado.capacidades
        if self.info.tipo == "mouse":
            self.perfis.setVisible(self.info.vid_pid not in logitech_g203.PIDS
                                   and bool(estado.dpi_opcoes or estado.botoes or estado.luz))
            recursos = ", ".join(sorted(caps)) or "Nenhum"
            self.diagnostico.setText("Recursos informados pelo driver     " + recursos + "\n" +
                                     "\n".join(estado.avisos))
        editar = self.janela.modo_simulado or self.desbloquear.isChecked()
        self.desbloquear.setVisible(not self.janela.modo_simulado
                                    and (self.info.id == M719 or self.info.vid_pid in logitech_g203.PIDS)
                                    and bool(caps - {"bateria"}))
        self.p_hz.setEnabled(editar)
        if self.metricas:
            valores = {"dpi":f"{estado.dpi} DPI" if estado.dpi else "—",
                       "hz":f"{estado.polling_hz} Hz" if estado.polling_hz else "—",
                       "estagio":f"{estado.estagio_ativo} / {len(estado.dpi_estagios)}" if estado.estagio_ativo and estado.dpi_estagios else "—"}
            for chave, campo in self.metricas.items():
                campo.setText(valores[chave])
                campo.parentWidget().setVisible(valores[chave]!="—")
        self.p_dpi.atualizar(estado,editar)
        luz = estado.luz
        efeitos = bool(luz.get("modes") and luz.get("levels"))
        previa = self.info.tipo == "mouse" and "iluminacao" not in caps and not efeitos
        if previa:
            luz = rgb.painel()
        elif "iluminacao" in caps and not efeitos:
            luz = dict(rgb.painel(), modes=["Static"], colors=["Static"], somente_cor=True)
        self.editor_luz.atualizar(replace(estado, luz=luz), editar or previa, previa=previa)
        led = estado.indicador
        zonas = bool(led.get("modes") or "cor_estagio" in caps)
        self.zonas.setVisible(zonas)
        secundario = zonas and self.zonas.botoes["indicador"].isChecked()
        if secundario:
            self.editor_luz.hide()
        self.indicador.setVisible(secundario and bool(led.get("modes")))
        self.indicador.setEnabled(editar)
        if led.get("modes"):
            if not self.modos_led or list(self.modos_led.botoes)!=led["modes"]:
                if self.modos_led:
                    self.modos_led.deleteLater()
                nomes = {"Static":"Estático","Breathing single":"Respiração simples","Off":"Desligado"}
                self.modos_led = Segmentado([(k,nomes.get(k,k)) for k in led["modes"]],led["mode"])
                self.modos_led.mudou.connect(lambda m:self._ajustar(self.janela.backend.definir_indicador,m))
                self.indicador.add(self.modos_led)
            self.modos_led.definir(led["mode"])
        if self.info.tipo == "mouse":
            self.botoes_mouse.atualizar(estado,editar)
        self.fichas_geral.setEnabled(editar and "estagio" in caps)
        for chave, (painel, amostra, valor) in self.luzes.items():
            painel.setVisible(secundario and chave in caps)
            painel.setEnabled(editar)
            cor = estado.cor_estagio
            valor.setText(cor.upper() if cor else "Sem cor definida")
            amostra.setStyleSheet(f"background: {cor or tema.SOLID2}; border-radius: 8px;")
        self.sem_cor.setVisible(not previa and not efeitos and "iluminacao" not in caps and not caps.intersection(self.luzes))
        if self.info.id == M719 and not getattr(self.janela.backend, "controle_ativo", True):
            self.l_sem_ajuste.setText("Instale o driver de ajustes pela faixa superior.")
            self.sem_cor.setText(self.l_sem_ajuste.text())
        else:
            self.l_sem_ajuste.setText("Ajustes indisponíveis. Consulte os detalhes na visão geral.")
            self.sem_cor.setText("O mouse não informou controles de iluminação compatíveis.")
        self.conexao.setText(f"Conectado | {NOME_CONEXAO[estado.conexao]}" if estado.online else "Desconectado")
        if not estado.online and not estado.capacidades:
            self.conexao.setText(f"Sem leitura | {NOME_CONEXAO[estado.conexao]}")
        self.f_dpi.setVisible(self.info.tipo=="mouse")
        self.f_hz.setVisible(self.info.tipo=="mouse")
        self.f_dpi.definir(f"{estado.dpi:,}".replace(",",".") if estado.dpi else "—", "DPI" if estado.dpi else "",
                           f"Estágio {estado.estagio_ativo} de {len(estado.dpi_estagios)}" if estado.dpi_estagios else "")
        self.f_hz.definir(estado.polling_hz or "—", "Hz" if estado.polling_hz else "",
                          f"Até {max(estado.polling_suportados)} Hz" if estado.polling_suportados else "")
        self.hz_atual.setText(f"{estado.polling_hz} Hz" if estado.polling_hz else "")
        self.fichas_geral.setVisible(bool(estado.dpi_estagios))
        self.fichas_geral.definir(estado.dpi_estagios, estado.estagio_ativo)
        carregando = estado.bateria_estado == EstadoBateria.CARREGANDO
        meta = NOME_BATERIA[estado.bateria_estado]
        if estado.tempo_carga:
            meta += " · " + estado.tempo_carga
        if estado.bateria_mv:
            meta += f" · {estado.bateria_mv} mV"
        self.icone_carga.definir(estado.bateria_percent, carregando)
        percentual = f"{estado.bateria_percent}% · " if estado.bateria_percent is not None else ""
        self.detalhe_carga.setText(percentual + meta)
        self.f_bat.m.setWordWrap(True)
        self.f_bat.definir(estado.bateria_percent if estado.bateria_percent is not None else "–",
                           "%" if estado.bateria_percent is not None else "", meta)
        self.resumo_grafico.situacoes=self.grafico.situacoes=self.janela.situacoes.get(self.info.id,{})
        self.resumo_grafico.definir(self.janela.historico.get(self.info.id, []))
        self.l_fw.setText(estado.firmware or "Versão não informada")
        self.l_avisos.setText("\n".join(estado.avisos))
        self.l_avisos.setVisible(bool(estado.avisos))

        tem_dpi = "dpi" in estado.capacidades and bool(estado.dpi_opcoes)
        tem_hz = "polling" in estado.capacidades and bool(estado.polling_suportados)
        tem_estagio = "estagio" in caps and bool(estado.dpi_estagios)
        self.p_dpi.setVisible(tem_dpi or tem_estagio)
        self.p_hz.setVisible(tem_hz)
        self.l_sem_ajuste.setVisible(not (tem_dpi or tem_hz or tem_estagio))
        if tem_hz:
            opcoes = [(hz, f"{hz} Hz") for hz in estado.polling_suportados]
            if self.seg_hz is None or list(self.seg_hz.botoes) != estado.polling_suportados:
                if self.seg_hz:
                    self.seg_hz.deleteLater()
                from .ajustes_mouse import Frequencias
                self.p_hz.setMaximumWidth(max(424,84*len(opcoes)+48))
                self.seg_hz = Frequencias(opcoes,estado.polling_hz)
                self.seg_hz.mudou.connect(self._polling)
                self.v_hz.addWidget(self.seg_hz, 0, Qt.AlignLeft)
            self.seg_hz.definir(estado.polling_hz)
        self.grafico.definir(self.janela.historico.get(self.info.id, []))
        self.l_aviso.setText(
            f"O app avisa quando a carga chegar a {self.janela.notificacoes.limite(self.info.id)}%. Você muda isso em Configurações."
            if self.janela.avisos_ligados else "Os avisos de bateria baixa estão desligados em Configurações.")


class PaginaConfig(QWidget):
    mudou = Signal()

    def __init__(self, janela):
        super().__init__()
        self.setObjectName("transparente")
        self.janela = janela
        v = QVBoxLayout(self)
        v.setSpacing(16)
        v.setContentsMargins(0, 0, 0, 0)
        t = QLabel("Configurações")
        t.setObjectName("titulo")
        v.addWidget(t)
        from .preferencias import Aparencia
        v.addWidget(Aparencia(janela))
        from .comportamento import Comportamento,Compartilhar
        janela.preferencias=Comportamento(janela)
        janela.compartilhar=Compartilhar(janela)
        v.addWidget(janela.preferencias)
        v.addWidget(janela.compartilhar)
        from .notificacoes import Notificacoes
        janela.notificacoes = Notificacoes(janela)
        v.addWidget(janela.notificacoes)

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
        self.slider = QSlider(Qt.Horizontal)
        self.slider.setToolTip('Escolha a porcentagem de carga que dispara o aviso padrão de bateria baixa.')
        self.slider.setRange(5, 50)
        self.slider.setValue(janela.limite)
        self.slider.valueChanged.connect(self._limite)
        p.add(self.slider)
        self._limite(janela.limite)
        v.addWidget(p)

        ponte = Painel("Importar limite do OpenMouse Bridge · opcional")
        self.status = rotulo("O OpenPeriferic usa HID direto. Só consulte se quiser importar o limite de uma instalação anterior.",wrap=True)
        ponte.add(self.status)
        acoes = QHBoxLayout()
        self.verificar = QPushButton("Consultar Bridge")
        self.verificar.setEnabled(not janela.modo_simulado)
        self.verificar.clicked.connect(self._consultar)
        self.copiar = QPushButton("Usar limite")
        self.copiar.hide()
        self.copiar.clicked.connect(lambda: self.slider.setValue(self.limite_bridge))
        for btn in (self.verificar,self.copiar):
            btn.setObjectName("btn")
            btn.setCursor(Qt.PointingHandCursor)
            acoes.addWidget(btn)
        acoes.addStretch()
        ponte.lay.addLayout(acoes)
        v.addWidget(ponte)

        s = Painel("Sobre")
        s.add(rotulo(janela.windowTitle(), "valor"))
        s.add(rotulo(
            "OpenPeriferic é uma obra derivada do OpenMouse (visual e protocolos), "
            "licenciada sob a GNU AGPL-3.0. Se você distribuir este programa, mantenha a licença, "
            "os créditos ao OpenMouse e o código-fonte disponível. A fonte DM Sans usa a licença SIL OFL 1.1.",
            "meta", wrap=True))
        creditos=QPushButton("Créditos e licenças de terceiros",objectName="btn")
        creditos.setToolTip("Exibe autoria, avisos de licença e componentes de captura.")
        creditos.clicked.connect(self.creditos)
        s.add(creditos)
        v.addWidget(s)
        v.addStretch(1)

    def creditos(self):
        from PySide6.QtWidgets import QDialog,QPlainTextEdit
        from .creditos import RESET
        caixa=QDialog(self)
        caixa.setWindowTitle("Créditos e licenças de terceiros")
        caixa.resize(680,480)
        v=QVBoxLayout(caixa)
        texto=QPlainTextEdit(readOnly=True)
        v.addWidget(texto)
        licenca=Path(__file__).resolve().parents[1]/"runtime/scrcpy/LICENSE.txt"
        texto.setPlainText("ResetExplode · referência de diagnóstico\n"+RESET+
            "\niPhoneMirror · RayrenSX · GPLv3 · integração local opcional via API 18\n"+
            "https://github.com/RayrenSX/iPhoneMirror/tree/v1.8.3\n"+
            "OpenMouse · AGPL-3.0 · referência sonora\nscrcpy · Genymobile · Apache-2.0\n"+
            (licenca.read_text("utf8",errors="replace") if licenca.is_file() else "Pacote não instalado."))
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
        self.status.setText(f"Versão {estado.versao}  ·  Alerta em {estado.limite}%")
        self.copiar.setVisible(self.slider.minimum() <= estado.limite <= self.slider.maximum())

    def _falha(self):
        self.verificar.setEnabled(True)
        self.status.setText("Bridge indisponível. O monitoramento USB funciona de forma independente.")

    def _ligar(self, ligado):
        self.janela.avisos_ligados = ligado
        self.janela.salvar_config()

    def _limite(self, valor):
        self.janela.limite = valor
        self.l_lim.setText(f"Avisar quando a bateria chegar a {valor}%")
        self.janela.salvar_config()
