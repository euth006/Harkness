"""Tokens do tema Emerald (padrão) do OpenMouse, convertidos para Qt.

Os valores vêm de src/styles/tokens.css e DESIGN.md do OpenMouse (AGPL-3.0).
"""
from string import Template

import json
from pathlib import Path

# Paletas de src/styles/tokens.css do OpenMouse.
TEMAS = json.loads(Path(__file__).with_name("temas.json").read_text("utf8"))
BAD, WARN, INFO = "#ff6b6b", "#ffd166", "#67d8ff"

def _hex(c):
    return "#%02x%02x%02x" % tuple(int(round(v)) for v in c)


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) for i in (1, 3, 5))


def misturar(base, topo, a):
    b, t = _rgb(base), (topo if isinstance(topo, tuple) else _rgb(topo))
    return _hex(tuple(b[i] + (t[i] - b[i]) * a for i in range(3)))


def rgba(c, a):
    return f"rgba({c[0]},{c[1]},{c[2]},{int(round(a * 255))})"


BASE = Template("""
* { font-family: "DM Sans", "Segoe UI", sans-serif; font-size: 13px; color: $t2; outline: 0; }
QMainWindow, QWidget#raiz { background: $ink1; }
QWidget#transparente, QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; border: none; }
QLabel { background: transparent; }
QLabel#titulo { font-size: 22px; font-weight: 600; color: $t1; }
QLabel#h2 { font-size: 15px; font-weight: 600; color: $t1; }
QLabel#meta { font-size: 12px; color: $t3; }
QLabel#pequeno { font-size: 11px; color: $t3; }
QLabel#valor { color: $t1; }
QLabel#ok { color: $ok; font-size: 12px; }
QLabel#marca { font-size: 15px; font-weight: 600; color: $t1; }

QFrame#lateral { background: $ink0; border-right: 1px solid $l1; }
QPushButton#categoria { text-align:left; font-size:12px; font-weight:600; color:$t3;
 background:transparent; padding:0 9px; min-height:29px; border:none; border-radius:6px; }
QPushButton#categoria:hover {background:$sup2; color:$t1;}
QPushButton#categoria:disabled {color:$t4;}
QFrame#painel { background: $painel; border: 1px solid $l1; border-top: 1px solid rgba(255,255,255,18); border-radius: 10px; }
QFrame#painel QLabel { background: transparent; }
QFrame#bloco { background: $painel; border: 1px solid $l1; border-top: 1px solid rgba(255,255,255,18); border-radius: 14px; }
QFrame#linha { background: $l1; border: none; max-height: 1px; min-height: 1px; }
QFrame#poco { background: $poco; border: 1px solid $l1; border-radius: 10px; }

QPushButton#nav { background: transparent; border: none; border-radius: 6px; padding: 0 10px; min-height: 36px;
                  text-align: left; font-weight: 500; color: $t2; }
QPushButton#nav:hover { background: rgba(214,228,240,8); color: $t1; }
QPushButton#nav:checked { background: $sup2; color: $t1; }
QPushButton#btn { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(255,255,255,24), stop:1 rgba(255,255,255,6));
                  border: 1px solid $l2; border-radius: 6px; min-height: 32px; padding: 0 14px; color: $t1; font-weight: 500; }
QPushButton#btn:hover { background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(255,255,255,36), stop:1 rgba(255,255,255,12)); }
QPushButton#btn:disabled { color: $t4; }
QPushButton#primario { background: $accent; border: none; border-radius: 6px; min-height: 32px; padding: 0 14px;
                       color: $onacc; font-weight: 600; }
QPushButton#primario:hover { background: $hover; }
QPushButton#chave { background: transparent; border: none; border-radius: 6px; min-height: 32px; padding: 0 14px;
                    color: $t2; font-weight: 500; }
QPushButton#chave:hover { color: $t1; }
QPushButton#chave:checked { color: $t1; background: qlineargradient(x1:0,y1:0,x2:0,y2:1, stop:0 rgba(255,255,255,30), stop:1 rgba(255,255,255,12)), $solid2;
                            border: 1px solid $l2; }
QPushButton#ficha { background: $poco; border: 1px solid $l1; border-radius: 3px; min-height: 28px; padding: 0 12px; color: $t2; }
QPushButton#ficha:hover { color: $t1; border-color: $l3; }
QPushButton#ficha:checked { background: $accsoft; border: 1px solid $accline; color: $accent; font-weight: 600; }

QWidget#desempenhoMouse QFrame#painel { background: $painel; border:1px solid $l2; border-radius:17px; }
QWidget#desempenhoMouse QWidget#estagioAtivo { background:$accsoft; border:1px solid $accline; border-radius:12px; }
QWidget#desempenhoMouse QWidget#estagioNormal { background:$poco; border:1px solid $l1; border-radius:12px; }
QWidget#desempenhoMouse QSpinBox { background:$solid2; color:$t1; border:1px solid $l2; border-radius:8px; padding:6px; }
QWidget#desempenhoMouse QPushButton#ficha { border-radius:8px; }
QWidget#desempenhoMouse QSlider::groove:horizontal {height:6px; border-radius:3px; background:$solid2;}
QWidget#desempenhoMouse QSlider::sub-page:horizontal {background:$accent; border-radius:3px;}
QSlider::groove:horizontal { height: 4px; background: $poco; border-radius: 2px; }
QSlider::sub-page:horizontal { background: $accent; border-radius: 2px; }
QSlider::handle:horizontal { background: $t1; width: 14px; height: 14px; margin: -5px 0; border-radius: 7px; }
QSlider::handle:horizontal:hover { background: #ffffff; }

QScrollBar:vertical { background: transparent; width: 10px; margin: 2px; }
QScrollBar::handle:vertical { background: rgba(214,228,240,40); border-radius: 3px; min-height: 30px; }
QScrollBar::add-line, QScrollBar::sub-line, QScrollBar::add-page, QScrollBar::sub-page { background: none; height: 0; }
QScrollBar:horizontal { background: transparent; height: 10px; margin: 2px; }
QScrollBar::handle:horizontal { background: rgba(214,228,240,40); border-radius: 3px; min-width: 30px; }

QLabel#aviso { background: $solid2; border: 1px solid $l2; border-radius: 10px; padding: 10px 16px; color: $t1; }
QLabel#aviso[erro="true"] { border: 1px solid rgba(255,107,107,120); }
""")
# Adaptação de home.css e shell.css do OpenMouse, AGPL-3.0.
EXTRA = """
QFrame#faixa { background: #090a0b; border-bottom: 1px solid #1a1b1d; }
QFrame#faixa QLabel { color: #eef0f2; font-size:12px; }
QFrame#cartao { background: qlineargradient(x1:0,y1:0,x2:0,y2:1,stop:0 #1b1c1e,stop:.4 #141517,stop:1 #141517);
 border:1px solid #2c2f33; border-top-color:#383a3f; border-radius:14px; }
QFrame#cartao:hover {border-color:#50555a;}
QFrame#cartao[ativo="true"] { background: qradialgradient(cx:.5,cy:.62,radius:.51,fx:.5,fy:.62,stop:0 #244b36,stop:1 #16191b);
 border:1px solid #294b39; border-radius:14px; }
QFrame#cartao[ativo="true"]:hover {border-color:#49875f;}
QLabel#selo {color:#5dde89; background:#1d3329; border:1px solid #2a4937; padding:2px 8px; border-radius:10px; font-size:11px;}
QLabel#nomeLateral {color:#eef0f2; font-size:12px; font-weight:600;}
QFrame#itemLateral {border-radius:7px; background:transparent;}
QFrame#itemLateral:hover {background:#17191c;}
QPushButton#menuDispositivo,QPushButton#seta {border:0; border-radius:6px; background:transparent; color:#aab0b7; font-size:16px;}
QPushButton#seta {background:#1d2023; border:1px solid #31363a; font-size:22px;}
QPushButton#seta:disabled {color:#565b63;}
QPushButton#menuDispositivo:hover,QPushButton#seta:hover {background:#292c30;}
QPushButton#ponto {border:none; background:#3a3f45; border-radius:3px;}
QPushButton#ponto:checked {background:#aab0b7;}
QMenu {background:#141618; border:1px solid #303338; padding:5px;}
QMenu::item {padding:7px 14px; border-radius:5px;}
QMenu::item:selected {background:#25282c;color:#eef0f2;}
"""

def selecionar(nome):
    global INK0, INK1, SOLID1, SOLID2, TEXT1, TEXT2, TEXT3, TEXT4, ACCENT, ON_ACCENT
    global TINT, ACCENT_RGB, PAINEL, POCO, LINHA1, LINHA2, LINHA3, SUP2, SUP3
    global ACCENT_SOFT, ACCENT_LINE, ESTILO, OK
    INK0, INK1, SOLID1, SOLID2, TEXT1, TEXT2, TEXT3, TEXT4, ACCENT, ON_ACCENT = TEMAS[nome]
    TINT = (25,30,35) if nome=="light" else (214,228,240)
    ACCENT_RGB = _rgb(ACCENT)
    OK = "#127844" if nome=="light" else "#5dde89"
    PAINEL = misturar(INK1, TINT, 0.045)          # surface-1 sobre ink-1, opaco
    POCO = misturar(PAINEL, (0, 0, 0), 0.06 if nome=="light" else 0.30)       # well
    LINHA1, LINHA2, LINHA3 = rgba(TINT, 0.07), rgba(TINT, 0.11), rgba(TINT, 0.18)
    SUP2, SUP3 = rgba(TINT, 0.06), rgba(TINT, 0.09)
    ACCENT_SOFT, ACCENT_LINE = rgba(ACCENT_RGB, 0.14), rgba(ACCENT_RGB, 0.45)

    ESTILO = BASE.substitute(
        hover=misturar(ACCENT,TEXT1,.18),
        ink0=INK0, ink1=INK1, solid2=SOLID2, t1=TEXT1, t2=TEXT2, t3=TEXT3, t4=TEXT4,
        accent=ACCENT, onacc=ON_ACCENT, ok=OK, painel=PAINEL, poco=POCO,
        l1=LINHA1, l2=LINHA2, l3=LINHA3, sup2=SUP2,
        accsoft=ACCENT_SOFT, accline=ACCENT_LINE,
    )


    extra = EXTRA
    if nome!="emerald":
        import re
        cores = dict(zip(TEMAS["emerald"],TEMAS[nome]))
        cores.update({"#090a0b":INK0,"#1b1c1e":SOLID2,"#141517":SOLID1,
                      "#244b36":misturar(SOLID1,ACCENT,.21),"#16191b":SOLID1,
                      "#294b39":misturar(SOLID1,ACCENT,.3),"#49875f":ACCENT,
                      "#1d3329":misturar(SOLID1,ACCENT,.12),"#2a4937":LINHA2,
                      "#17191c":SOLID2,"#1d2023":SOLID2,"#292c30":SUP3,"#25282c":SUP3})
        extra = re.sub(r"#[0-9a-f]{6}",lambda m:cores.get(m[0],LINHA3),EXTRA)
    ESTILO += extra
    ESTILO += f"""
    QWidget[central="true"] QComboBox, QWidget[central="true"] QSpinBox,
    QWidget[central="true"] QLineEdit, QWidget[central="true"] QPlainTextEdit,
    QDialog QPlainTextEdit {{
        background: {SOLID2}; color: {TEXT1}; border: 1px solid {LINHA2};
        border-radius: 8px; padding: 7px; selection-background-color: {ACCENT};
        selection-color: {ON_ACCENT};
    }}
    QWidget[central="true"] QComboBox QAbstractItemView {{
        background: {SOLID1}; color: {TEXT1}; selection-background-color: {ACCENT};
        selection-color: {ON_ACCENT};
    }}
    QWidget[central="true"] QComboBox:hover, QWidget[central="true"] QLineEdit:focus {{
        border-color: {ACCENT};
    }}
    """
    ESTILO += "QDialog,QMessageBox,QToolTip {background:"+SOLID1+";color:"+TEXT1+";}"

selecionar("emerald")
