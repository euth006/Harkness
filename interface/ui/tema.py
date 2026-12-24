"""Tema único do Harkness: vidro fosco sobre luz violeta, medidas em régua e verde só para o que está ativo.

Estrutura adaptada do OpenMouse (AGPL-3.0). Não há outras paletas: mude as cores aqui.
"""
from pathlib import Path
from string import Template

INK0, INK1, SOLID1, SOLID2 = "#07080c", "#0b0c12", "#13141b", "#282932"
TEXT1, TEXT2, TEXT3, TEXT4 = "#f5f5f7", "#bfc0c9", "#abadb9", "#7d7f8b"
OK, BAD, WARN, INFO = "#1fc878", "#ff5449", "#ff9a1f", "#4aa8ff"
ACCENT, ON_ACCENT = OK, "#06140c"
PAINEL, POCO, TRACO, NEUTRO = "#1a1b22", "#0f1016", "#484955", "#a5a7b3"
CLARO, SOBRE_CLARO, REALCE = "#f2f2f6", "#111218", "#383943"
OPACO = "#1d1e27"
FONTE, FONTE_FORTE = "Segoe UI Variable Text", "Segoe UI Variable Text Semibold"
FONTE_TITULO = "Segoe UI Variable Display Semibold"


def fonte_base():
    """Fonte dos textos desenhados à mão, que não passam pela folha de estilo."""
    from PySide6.QtGui import QFont
    f = QFont()
    f.setFamilies([FONTE, "Segoe UI", "DM Sans"])
    f.setPixelSize(14)
    return f


def _hex(c):
    return "#%02x%02x%02x" % tuple(int(round(v)) for v in c)


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def misturar(base, topo, a):
    b, t = _rgb(base), (topo if isinstance(topo, tuple) else _rgb(topo))
    return _hex(tuple(b[i] + (t[i] - b[i]) * a for i in range(3)))


def rgba(c, a):
    return f"rgba({c[0]},{c[1]},{c[2]},{int(round(a * 255))})"


BRANCO = (255, 255, 255)
LINHA1, LINHA2, LINHA3 = rgba(BRANCO, .075), rgba(BRANCO, .14), rgba(BRANCO, .24)
SUP2, SUP3 = rgba(BRANCO, .06), rgba(BRANCO, .10)
ALTO, ALTO2, FUNDO_POCO = rgba(BRANCO, .10), rgba(BRANCO, .16), rgba((0, 0, 0), .28)
ACCENT_RGB = _rgb(ACCENT)
ACCENT_SOFT, ACCENT_LINE = rgba(ACCENT_RGB, .15), rgba(ACCENT_RGB, .55)

ESTILO = Template("""
* { font-family: "$fonte", "Segoe UI", sans-serif; font-size: 14px; color: $t2; outline: 0; }
QMainWindow, QWidget#raiz { background: $ink0; }
QWidget#transparente, QWidget#mesa, QStackedWidget, QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QDialog, QMessageBox { background: $solid1; color: $t1; }
QToolTip { background: $opaco; color: $t1; border: 1px solid $l2; padding: 6px 9px; font-size: 13px; }

/* Texto. O peso vem da família: trocar font-weight em Qt borra o desenho da Segoe UI Variable. */
QLabel { background: transparent; }
QLabel#titulo { font-family: "$ftitulo", "Segoe UI Semibold"; font-size: 26px; color: $t1; }
QLabel#tituloPainel { font-family: "$fforte", "Segoe UI Semibold"; font-size: 18px; color: $t1; }
QLabel#h2, QLabel#marca { font-family: "$fforte", "Segoe UI Semibold"; font-size: 15px; color: $t1; }
QLabel#marcaApp { font-family: "$fforte", "Segoe UI Semibold"; font-size: 16px; color: $t1; }
QLabel#nomeLateral { font-size: 13px; color: $t1; }
QLabel#meta { font-size: 13px; color: $t3; }
QLabel#pequeno { font-size: 12px; color: $t3; }
QLabel#texto { color: $t2; }
QLabel#valor { color: $t1; }
QLabel#ok { color: $ok; font-size: 13px; }
QLabel#cargaCartao { font-family: "$fforte", "Segoe UI Semibold"; font-size: 20px; color: $t1; }
QLabel#leitura { font-family: "$ftitulo", "Segoe UI Semibold"; font-size: 28px; color: $t1; }
QLabel#percentual { font-family: "$ftitulo", "Segoe UI Semibold"; font-size: 44px; color: $t1; }
QLabel#unidade { font-family: "$ftitulo", "Segoe UI Semibold"; font-size: 22px; color: $t3; }

/* Superfícies */
QFrame#superficie, QFrame#molduraTrilho { background: transparent; border: none; }
QFrame#area { background: rgba(255,255,255,3); border: 1px solid rgba(255,255,255,15); border-radius: 18px; }
/* Os cartões são pintados em widgets.Painel, com ui/vidro.py. */
QFrame#painel { background: transparent; border: none; }
QFrame#linha { background: $l1; border: none; max-height: 1px; min-height: 1px; }
QFrame#poco { background: $poco; border: 1px solid $l1; border-radius: 12px; }
QFrame#faixa { background: $sup2; border: 1px solid $l1; border-radius: 14px; }
QFrame#faixa QLabel { color: $t2; font-size: 13px; }
/* O desenho é de retorno.Aviso; aqui ficam as medidas e a fonte. */
QLabel#aviso { background: $opaco; border: 1px solid $l2; border-radius: 14px; padding: 11px 18px 11px 43px; color: $t1; }

/* Botões */
QPushButton#btn, QPushButton#trocaAmbiente { background: $alto; border: 1px solid $l1; border-radius: 12px;
 min-height: 36px; padding: 0 15px; color: $t1; }
QPushButton#btn:hover, QPushButton#trocaAmbiente:hover { background: $alto2; }
QPushButton#btn:pressed { background: $sup2; }
QPushButton#btn:checked { background: $alto2; border-color: $l3; }
QPushButton#btn:disabled, QPushButton#trocaAmbiente:disabled { color: $t4; background: $sup2; }
QPushButton#primario { font-family: "$fforte", "Segoe UI Semibold"; background: $claro; border: none; border-radius: 12px; min-height: 38px; padding: 0 16px;
 color: $sclaro; }
QPushButton#primario:hover { background: #ffffff; }
QPushButton#primario:pressed { background: #d6d6de; }
QPushButton#primario:disabled { background: $sup3; color: $t4; }
QPushButton#btn:focus, QPushButton#trocaAmbiente:focus, QPushButton#ficha:focus, QPushButton#redondo:focus, QPushButton#nav:focus { border: 1px solid $t2; }
QPushButton#primario:focus { border: 2px solid $t3; }
QPushButton#perigo { background: $alto; border: 1px solid $l1; border-radius: 12px; min-height: 36px; padding: 0 15px; color: #ff8a82; }
QPushButton#perigo:hover { background: rgba(255,84,73,51); border-color: $bad; color: $t1; }
QPushButton#perigo:pressed { background: rgba(255,84,73,82); }
QPushButton#perigo:focus { border: 1px solid $t2; }
QPushButton#perigo:disabled { color: $t4; background: $sup2; }
QPushButton#ficha { background: $poco; border: 1px solid $l1; border-radius: 10px; min-height: 30px; padding: 0 13px; color: $t2; }
QPushButton#ficha:hover { color: $t1; background: $sup2; }
QPushButton#ficha:checked { background: $alto; border: 1px solid $accline; color: $t1; }
QPushButton#nav { background: transparent; border: 1px solid transparent; border-radius: 10px; padding: 0 10px;
 min-height: 36px; text-align: left; color: $t2; }
QPushButton#nav:hover { background: $sup2; color: $t1; }
QPushButton#nav:checked { background: $alto; color: $t1; }
QPushButton#redondo { background: transparent; border: 1px solid transparent; border-radius: 10px; padding: 0; color: $t3; }
QPushButton#redondo:checked { background: $alto; color: $t1; }
QPushButton#redondo:hover { background: $alto; color: $t1; }
QPushButton#fecharHalo { background: $alto; border: 1px solid transparent; border-radius: 17px; padding: 0; }
QPushButton#fecharHalo:hover { background: $alto2; }
QPushButton#fecharHalo:focus { border: 1px solid $t2; }
QPushButton#ligacao { background: transparent; border: none; color: $t2; padding: 4px 0; text-align: left; }
QPushButton#ligacao:hover, QPushButton#ligacao:focus { color: $t1; text-decoration: underline; }
QPushButton#ajusteRapido { background: transparent; border: none; color: $t1; padding: 4px 0; }
QPushButton#menuDispositivo, QPushButton#seta { border: 1px solid transparent; border-radius: 10px; background: transparent; color: $t2; font-size: 16px; }
QPushButton#menuDispositivo:hover, QPushButton#seta:hover { background: $sup3; color: $t1; }
QPushButton#menuDispositivo:focus { border: 1px solid $t2; }

QPushButton#chip { background: rgba(10,11,16,150); border: 1px solid $l1; border-radius: 10px; padding: 6px 12px; color: $t2; }
QPushButton#chip:hover { background: $sup3; color: $t1; }
QPushButton#chip:checked { background: $alto2; border-color: $l3; color: $t1; }
QPushButton#chip:focus { border-color: $accent; }

/* Segmentos: a peça clara desliza por baixo, pintada em widgets.Segmentado */
QFrame#capsula { background: $poco; border: 1px solid $l1; border-radius: 12px; }
QPushButton#chave { background: transparent; border: 1px solid transparent; border-radius: 9px; min-height: 28px;
 padding: 0 13px; color: $t3; font-size: 13px; }
QPushButton#chave:hover, QPushButton#chave:checked { color: $t1; }
QPushButton#chave:focus { border: 1px solid $t3; }
QPushButton#chave:disabled { color: $t4; }

/* Campos */
QLineEdit, QPlainTextEdit, QSpinBox, QComboBox { background: $poco; color: $t1; border: 1px solid $l2;
 border-radius: 10px; padding: 6px 10px; min-height: 20px; selection-background-color: $accent; selection-color: $onacc; }
QLineEdit:focus, QPlainTextEdit:focus, QSpinBox:focus, QComboBox:focus { border-color: $t2; }
QComboBox:hover, QLineEdit:hover, QSpinBox:hover { border-color: $l3; }
QLineEdit:disabled, QSpinBox:disabled, QComboBox:disabled { color: $t4; }
QLineEdit#numero { font-family: "$ftitulo", "Segoe UI Semibold"; font-size: 48px; background: transparent; border: none;
 border-bottom: 1px solid $l2; border-radius: 0; padding: 0 0 4px 0; min-height: 56px; }
QLineEdit#numero:focus { border-bottom: 1px solid $t1; }
QComboBox::drop-down { border: none; width: 26px; }
QComboBox::down-arrow { image: url("$seta"); width: 11px; height: 11px; }
QComboBox QAbstractItemView { background: $opaco; color: $t1; border: 1px solid $l2; padding: 4px;
 selection-background-color: $realce; selection-color: $t1; }
QSpinBox::up-button, QSpinBox::down-button { border: none; background: transparent; width: 20px; }
QSpinBox::up-arrow { image: url("$sobe"); width: 9px; height: 9px; }
QSpinBox::down-arrow { image: url("$seta"); width: 9px; height: 9px; }
QListWidget { background: $poco; border: 1px solid $l1; border-radius: 14px; padding: 4px; }
QListWidget::item { padding: 11px 12px; border-radius: 10px; color: $t1; }
QListWidget::item:hover { background: $sup2; }
QListWidget::item:selected { background: $alto; color: $t1; }
QCheckBox { spacing: 9px; color: $t1; }
QCheckBox::indicator { width: 18px; height: 18px; border-radius: 6px; border: 1px solid $l3; background: $poco; }
QCheckBox::indicator:hover, QCheckBox::indicator:focus { border-color: $t1; }
QCheckBox::indicator:checked { background: $accent; border-color: $accent; image: url("$visto"); }
QCheckBox:disabled { color: $t4; }
QMenu { background: $opaco; border: 1px solid $l2; padding: 6px; }
QMenu::item { padding: 8px 15px; border-radius: 8px; color: $t1; }
QMenu::item:selected { background: $realce; }
QMenu::item:disabled { color: $t4; }

/* Deslizantes, barras e rolagem */
QSlider:horizontal { min-height: 22px; }
QSlider::groove:horizontal { height: 6px; background: rgba(255,255,255,46); border-radius: 3px; }
QSlider::sub-page:horizontal { background: $accent; border-radius: 3px; }
QSlider::sub-page:horizontal:disabled { background: rgba(255,255,255,30); }
QSlider::handle:horizontal { background: $claro; width: 18px; height: 18px; margin: -6px 0; border-radius: 9px; }
QSlider::handle:horizontal:hover, QSlider::handle:horizontal:focus { background: #ffffff; }
QSlider::handle:horizontal:disabled { background: $t4; }
QProgressBar { background: rgba(255,255,255,40); border: 0; border-radius: 3px; color: $t1; text-align: center; }
QProgressBar::chunk { background: $accent; border-radius: 3px; }
QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: rgba(255,255,255,42); border-radius: 3px; min-height: 30px; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: rgba(255,255,255,42); border-radius: 3px; min-width: 30px; }
QScrollBar::handle:hover { background: rgba(255,255,255,80); }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background: none; height: 0; width: 0; }

/* Estágios de DPI */
QWidget#estagioAtivo { background: $alto; border: 1px solid $l2; border-radius: 14px; }
QWidget#estagioNormal { background: $poco; border: 1px solid $l1; border-radius: 14px; }
""").substitute(
    fonte=FONTE, fforte=FONTE_FORTE, ftitulo=FONTE_TITULO, realce=REALCE, claro=CLARO, sclaro=SOBRE_CLARO,
    ink0=INK0, solid1=SOLID1, opaco=OPACO, alto=ALTO, alto2=ALTO2, poco=FUNDO_POCO, t1=TEXT1, t2=TEXT2, t3=TEXT3, t4=TEXT4,
    accent=ACCENT, onacc=ON_ACCENT, accsoft=ACCENT_SOFT, accline=ACCENT_LINE,
    ok=OK, bad=BAD, l1=LINHA1, l2=LINHA2, l3=LINHA3, sup2=SUP2, sup3=SUP3,
    sobe=Path(__file__).with_name("sobe.svg").as_posix(),
    seta=Path(__file__).with_name("seta.svg").as_posix(),
    visto=Path(__file__).with_name("visto.svg").as_posix(),
)
