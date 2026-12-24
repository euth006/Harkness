"""O aparelho que está na tela é lido mais vezes. Fora dela, o ritmo econômico continua."""
import os
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from PySide6.QtWidgets import QApplication

from contrato import EstadoBateria
from ui.monitor import Monitor


class Ritmo(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.agora = 1000.
        self.enterContext(patch("ui.monitor.monotonic", lambda: self.agora))
        self.enterContext(patch("ui.monitor.QTimer"))
        self.lidos = []
        self.nivel = 80
        self.infos = [SimpleNamespace(id=i, tipo=t, suportado=True, rota_atual=("USB",)) for i, t in
                      (("1532:0084", "mouse"), ("046d:c08b", "mouse"), ("25a7:fa7e", "mouse"))]
        self.pagina = SimpleNamespace(info=self.infos[0], isVisible=lambda: True, atualizar=Mock())
        self.j = SimpleNamespace(modo_simulado=False, infos=self.infos, estados={}, amostra={}, _coletando=False, pagina_disp=None,
                                 isVisible=lambda: True, isMinimized=lambda: False, _etapa_leitura=Mock(), _publicar=Mock(),
                                 backend=SimpleNamespace(estado=self.estado), executar=lambda f, ok, erro: ok(f()))
        self.m = Monitor(self.j)

    def estado(self, id, rapido=True):
        self.lidos.append(id)
        return SimpleNamespace(id=id, capacidades={"bateria"}, online=True, bateria_percent=self.nivel, conexao="cabo", avisos=[],
                               bateria_estado=EstadoBateria.DESCARREGANDO, dpi=800, firmware="", tempo_carga=None)

    def passar(self, segundos):
        self.lidos.clear()
        for _ in range(round(segundos*2)):
            self.agora += .5
            self.m.pulso()
        return {i.id: self.lidos.count(i.id) for i in self.infos}

    def test_fora_da_tela_segue_economico(self):
        self.m.pulso()
        lidos = self.passar(30)
        self.assertEqual((lidos["1532:0084"], lidos["046d:c08b"]), (2, 2))

    def test_na_tela_le_a_cada_cinco_segundos(self):
        self.m.pulso()
        self.j.pagina_disp = self.pagina
        lidos = self.passar(30)
        self.assertEqual((lidos["1532:0084"], lidos["046d:c08b"]), (6, 2))

    def test_sem_bateria_tambem(self):
        self.nivel = None
        self.m.pulso()
        self.j.pagina_disp = self.pagina
        lidos = self.passar(30)
        self.assertEqual((lidos["1532:0084"], lidos["046d:c08b"]), (6, 1))

    def test_janela_escondida_ou_minimizada_nao_acelera(self):
        self.m.pulso()
        self.j.pagina_disp = self.pagina
        self.j.isMinimized = lambda: True
        self.assertEqual(self.passar(30)["1532:0084"], 2)
        self.j.isMinimized, self.j.isVisible = (lambda: False), (lambda: False)
        self.assertEqual(self.passar(30)["1532:0084"], 2)
        self.j.isVisible, self.pagina.isVisible = (lambda: True), (lambda: False)
        self.assertEqual(self.passar(30)["1532:0084"], 2)

    def test_abrir_a_pagina_nao_espera_o_intervalo_antigo(self):
        self.m.pulso()
        self.passar(7)
        self.j.pagina_disp = self.pagina
        self.assertEqual(self.passar(.5)["1532:0084"], 1)

    def test_falha_respeita_a_pausa(self):
        self.j.pagina_disp = self.pagina
        self.j.executar = lambda f, ok, erro: (f(), erro())
        self.m.pulso()
        self.assertEqual(self.passar(6)["1532:0084"], 2)

    def test_m719_nao_muda(self):
        self.m.pulso()
        antes = self.passar(12)["25a7:fa7e"]
        self.pagina.info = self.infos[2]
        self.j.pagina_disp = self.pagina
        self.assertEqual(self.passar(12)["25a7:fa7e"], antes)


if __name__ == "__main__":
    unittest.main()
