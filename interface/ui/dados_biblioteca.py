"""Configurações: apaga o que veio da HarknessHIDLib e baixa de novo, para reiniciar ou conferir a consulta."""
from PySide6.QtWidgets import QHBoxLayout, QPushButton

from .widgets import Painel, rotulo


def contar(n, um, varios):
    return f"{n} {um if n == 1 else varios}"


def limpar_e_consultar(catalogo, alvos):
    """Roda fora da tela. Com o cache vazio, qualquer dado que apareça veio do GitHub agora."""
    apagados, presos = catalogo.limpar()
    tabela = catalogo.atualizar()
    fichas = catalogo.resolver(alvos) if tabela else {}
    return dict(apagados=apagados, presos=presos, revisao=catalogo.revisao if tabela else 0,
                modelos=len({m["id"] for pares in tabela.values() for m, _ in pares}),
                conectados=len(alvos), fichas=len(fichas), imagens=sum(bool(f.foto) for f in fichas.values()),
                modelos3d=sum(bool(f.modelo3d) for f in fichas.values()))


NOMES = {"index.json": "fichas", "especificacoes.json": "especificações", "recursos.json": "modelos 3D"}


def dia(data):
    return f"{data[8:10]}/{data[5:7]}/{data[:4]}, {data[11:16]}"


def situacao(r):
    """O que a comparação com o GitHub encontrou, e as últimas mudanças da biblioteca."""
    if r is None:
        return "O GitHub não respondeu. Nada mudou neste computador. Confira a internet e tente de novo."
    local, github = r["local"] or f"revisão {r['revisao']}", r["github"] or f"revisão {r['revisao_github']}"
    local, github = (x if x.startswith("revisão") else "versão " + x for x in (local, github))
    mudou = ", ".join(NOMES[n] for n in r["diferentes"])
    texto = {"igual": f"Sua cópia está na {local}, igual ao GitHub.",
             "vazia": f"Ainda não havia cópia neste computador. Foi baixada a {github}.",
             "atrasada": f"Sua cópia estava na {local} e o GitHub está na {github}. Diferença em: {mudou}.",
             "adiantada": f"Sua cópia está na {local}, mais nova que a {github} do GitHub. Nada foi trocado. Diferença em: {mudou}."}[r["situacao"]]
    if r["situacao"] in ("vazia", "atrasada"):
        texto += " Cópia atualizada e conferida." if r["conferidos"] else " A atualização não terminou; o Harkness tenta de novo em alguns minutos."
    if not r["linha"]:
        return texto + "\nA HarknessHIDLib ainda não publica a linha do tempo das versões."
    return texto + "\n\nÚltimas mudanças:\n" + "\n".join(f"{v['versao']}  ·  {dia(v['data'])}  ·  {v['titulo']}" for v in r["linha"][:-6:-1])


def resumo(r):
    texto = contar(r["apagados"], "arquivo apagado", "arquivos apagados") + ". "
    if r["presos"]:
        texto += contar(r["presos"], "arquivo estava em uso e ficou", "arquivos estavam em uso e ficaram") + ". "
    if not r["revisao"]:
        return texto + "O GitHub não respondeu. Confira a internet e tente de novo; até lá, valem os dados que vêm com o Harkness."
    texto += f"O GitHub respondeu: revisão {r['revisao']}, com {contar(r['modelos'], 'modelo', 'modelos')}. "
    if not r["conectados"]:
        return texto + "Nenhum aparelho conectado para consultar."
    return texto + (f"Aparelhos conectados: {r['conectados']}. Baixado para eles: {contar(r['fichas'], 'ficha', 'fichas')}, "
                    f"{contar(r['imagens'], 'imagem', 'imagens')} e {contar(r['modelos3d'], 'modelo 3D', 'modelos 3D')}.")


class DadosBiblioteca(Painel):
    def __init__(self, janela):
        super().__init__("Dados da HarknessHIDLib")
        self.janela = janela
        h = QHBoxLayout()
        h.setSpacing(16)
        h.addWidget(rotulo("Fichas, imagens e modelos 3D baixados do GitHub ficam guardados neste computador. Limpar apaga essa cópia "
                           "e consulta o GitHub de novo. Seus ajustes, macros e fotos escolhidas não mudam.", wrap=True), 1)
        self.conferencia = QPushButton("Conferir versão", objectName="btn")
        self.conferencia.setToolTip("Compara cada arquivo da sua cópia com o GitHub e mostra as últimas mudanças da biblioteca.")
        self.conferencia.clicked.connect(self.comparar)
        h.addWidget(self.conferencia)
        self.botao = QPushButton("Limpar dados da biblioteca", objectName="btn")
        self.botao.setToolTip("Apaga a cópia local da HarknessHIDLib e mostra o que o GitHub respondeu.")
        self.botao.clicked.connect(self.limpar)
        h.addWidget(self.botao)
        self.lay.addLayout(h)
        self.resultado = self.add(rotulo("", "valor", True))
        self.resultado.hide()

    def mostrar(self, texto):
        self.resultado.setText(texto)
        self.resultado.show()

    def ocupar(self, sim):
        self.botao.setEnabled(not sim)
        self.conferencia.setEnabled(not sim)

    def comparar(self):
        catalogo = self.janela.catalogo_perfis
        if not catalogo:
            return self.mostrar("A simulação não usa a HarknessHIDLib.")
        self.ocupar(True)
        self.mostrar("Comparando com o GitHub…")

        def fim(r):
            self.ocupar(False)
            self.mostrar(situacao(r))
            self.janela.reler_perfis()

        def falha():
            self.ocupar(False)
            self.mostrar("Não foi possível comparar as versões. Tente de novo.")

        self.janela.executar(catalogo.comparar, fim, falha)

    def limpar(self):
        catalogo = self.janela.catalogo_perfis
        if not catalogo:
            return self.mostrar("A simulação não usa a HarknessHIDLib.")
        from periferic.compatibilidade import detectar
        alvos = detectar(self.janela.infos, self.janela.backend._rotas)
        self.ocupar(True)
        self.mostrar("Apagando e consultando o GitHub…")

        def fim(r):
            self.ocupar(False)
            self.mostrar(resumo(r))
            self.janela.reler_perfis()

        def falha():
            self.ocupar(False)
            self.mostrar("Não foi possível limpar os dados. Tente de novo.")

        self.janela.executar(lambda: limpar_e_consultar(catalogo, alvos), fim, falha)
