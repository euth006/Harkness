"""Vulkan só quando a placa dá conta. Uma queda devolve o Direct3D 11 na abertura seguinte; duas, até o driver mudar."""
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

os.environ["QT_QPA_PLATFORM"] = "offscreen"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from ui import motor_grafico as m


class Cfg(dict):
    """O registro falso sobrevive entre uma "abertura" e outra."""
    def value(self, k, padrao=None):
        return self.get(k, padrao)

    def setValue(self, k, v):
        self[k] = v

    def remove(self, k):
        self.pop(k, None)

    def sync(self):
        pass


@unittest.skipUnless(sys.platform == "win32", "Windows")
class Motor(unittest.TestCase):
    def setUp(self):
        self.cfg, self.placa, self.serve = Cfg(), "Placa 1.0", True
        ambiente = {k: v for k, v in os.environ.items() if k not in ("QT_QPA_PLATFORM", "QSG_RHI_BACKEND")}
        self.enterContext(patch.dict(os.environ, ambiente, clear=True))
        self.enterContext(patch.object(m, "QSettings", lambda *_: self.cfg))
        self.enterContext(patch.object(m, "placas", lambda: self.placa))
        self.enterContext(patch.object(m, "vulkan_serve", lambda: self.serve))
        self.api = self.enterContext(patch("PySide6.QtQuick.QQuickWindow.setGraphicsApi"))
        self.addCleanup(self.limpar)

    def limpar(self):
        m._cfg, m._placas, m.em_uso = None, "", False
        m._abertas.clear()

    def test_abertura_normal(self):
        self.assertTrue(m.escolher())
        self.api.assert_called_once()
        self.assertEqual(self.cfg, {m.TENTANDO: "Placa 1.0", m.APROVADO: "Placa 1.0"})
        m.tentar("3d")
        m.confirmar("abertura")
        self.assertIn(m.TENTANDO, self.cfg)  # O 3D ainda não terminou.
        m.confirmar("3d")
        self.assertNotIn(m.TENTANDO, self.cfg)
        self.serve = False  # Mesma placa e mesmo driver: não confere de novo.
        self.assertTrue(m.escolher())
        m.confirmar()
        self.placa = "Placa 1.1"
        self.assertFalse(m.escolher())

    def test_uma_queda_descansa_uma_abertura_e_tenta_de_novo(self):
        m.escolher()  # Caiu aqui: nada foi confirmado.
        self.assertFalse(m.escolher())
        self.assertNotIn(m.TENTANDO, self.cfg)
        self.assertTrue(m.escolher())

    def test_o_3d_que_abre_zera_a_conta(self):
        m.escolher()
        m.escolher()
        self.assertTrue(m.escolher())
        m.confirmar("abertura")
        self.assertIn(m.QUEDAS, self.cfg)  # Abrir a janela não prova que o 3D funciona.
        m.tentar("3d")
        m.confirmar("3d")
        self.assertNotIn(m.QUEDAS, self.cfg)

    def test_recusa_da_versao_antiga_vale_uma_queda(self):
        self.cfg["grafico/recusado"] = "Placa 1.0"
        self.assertTrue(m.escolher())
        self.assertNotIn("grafico/recusado", self.cfg)
        self.assertFalse(m.escolher())
        self.assertFalse(m.escolher())

    def test_duas_quedas_ficam_no_direct3d_ate_o_driver_mudar(self):
        for esperado in (True, False, True, False, False, False):
            self.assertEqual(m.escolher(), esperado)
        self.assertNotIn(m.TENTANDO, self.cfg)
        self.placa = "Placa 1.1"
        self.assertTrue(m.escolher())

    def test_saida_rapida_nao_conta_como_queda(self):
        m.escolher()
        m.confirmar()
        self.assertTrue(m.escolher())

    def test_erro_avisado_pelo_qt(self):
        m.escolher()
        m.tentar("3d")
        for _ in range(3):  # Uma falha por área 3D aberta conta uma vez só.
            m.recusar()
        m.confirmar("3d")
        m.confirmar()
        self.assertFalse(m.escolher())
        self.assertTrue(m.escolher())
        m.recusar()
        m.confirmar()
        for _ in range(3):
            self.assertFalse(m.escolher())

    def test_sem_vulkan(self):
        self.serve = False
        self.assertFalse(m.escolher())
        self.api.assert_not_called()
        m.tentar("3d")
        m.recusar()
        self.assertEqual(self.cfg, {})

    def test_simulacao_nao_grava(self):
        self.assertTrue(m.escolher(gravar=False))
        m.recusar()
        self.assertEqual(self.cfg, {})

    def test_escolha_de_fora_e_respeitada(self):
        with patch.dict(os.environ, QSG_RHI_BACKEND="d3d11"):
            self.assertFalse(m.escolher())
        self.api.assert_not_called()


class Sondagem(unittest.TestCase):
    def test_sem_o_arquivo_do_vulkan(self):
        with patch.object(m.c, "WinDLL", side_effect=OSError, create=True):
            self.assertFalse(m.vulkan_serve())


if __name__ == "__main__":
    unittest.main()
