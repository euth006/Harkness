import unittest
from array import array
from math import pi, sin
from random import Random

from periferic.deteccao import BLOCO, Detector, confirmador


def ruido(db, blocos, semente=1):
    r, desvio = Random(semente), 32768*10**(db/20)
    return [array("h", (int(r.gauss(0, desvio)) for _ in range(BLOCO))) for _ in range(blocos)]


def voz(db, blocos):
    """Zumbido com harmônicos, parecido com uma vogal."""
    a = 32768*10**(db/20)
    return [array("h", (int(a*sum(sin(2*pi*140*h*(k*BLOCO+i)/48000)/h for h in range(1, 12))) for i in range(BLOCO)))
            for k in range(blocos)]


class Estados(unittest.TestCase):
    def setUp(self):
        self.e_voz = False
        self.d = Detector(lambda som: self.e_voz)

    def passar(self, blocos, e_voz):
        self.e_voz = e_voz
        return [self.d.ouvir(b) for b in blocos]

    def test_silencio_deixa_a_ia_parada(self):
        self.assertEqual(set(self.passar(ruido(-65, 200), False)), {False})
        self.assertEqual(self.d.estado, "espera")

    def test_primeiro_bloco_da_fala_ja_liga(self):
        self.passar(ruido(-65, 100), False)
        self.assertTrue(self.passar(voz(-25, 1), False)[0])
        self.assertEqual(self.d.estado, "ativando")
        self.passar(voz(-25, 3), True)
        self.assertEqual(self.d.estado, "processando")

    def test_batida_que_nao_e_voz_desliga_logo(self):
        self.passar(ruido(-65, 100), False)
        r = self.passar(ruido(-25, 2)+ruido(-65, 20), False)
        self.assertTrue(r[0])
        self.assertLessEqual(sum(r), 10)

    def test_espera_um_segundo_depois_da_fala(self):
        self.passar(ruido(-65, 100), False)
        self.passar(voz(-25, 50), True)
        r = self.passar(ruido(-65, 150), False)
        self.assertEqual(sum(r), 100)
        self.assertEqual(r[99:101], [True, False])

    def test_pausa_curta_nao_desliga(self):
        self.passar(ruido(-65, 100), False)
        self.passar(voz(-25, 50), True)
        self.passar(ruido(-65, 30), False)
        self.assertEqual(self.d.estado, "encerrando")
        self.passar(voz(-25, 5), True)
        self.assertEqual(self.d.estado, "processando")

    def test_desligar_pede_menos_volume_que_ligar(self):
        self.passar(ruido(-60, 200), False)
        self.assertEqual(set(self.passar(ruido(-56, 5), True)), {False})
        self.passar(voz(-25, 10), True)
        self.passar(ruido(-56, 5), True)
        self.assertEqual(self.d.estado, "processando")

    def test_ventilador_alto_nao_segura_a_ia(self):
        r = self.passar(ruido(-34, 400), False)
        self.assertFalse(any(r[100:]))

    def test_ventilador_que_comeca_no_meio_da_fala(self):
        self.passar(ruido(-65, 100), False)
        self.passar(voz(-25, 50), True)
        r = self.passar(ruido(-40, 500), False)
        self.assertFalse(any(r[250:]))

    def test_fala_longa_continua_ligada(self):
        self.passar(ruido(-65, 100), False)
        self.assertTrue(all(self.passar(voz(-30, 10)*150, True)))


class Confirmacao(unittest.TestCase):
    def test_webrtc_separa_vogal_de_silencio(self):
        ver = confirmador()
        self.assertGreater(sum(map(ver, voz(-25, 60))), 45)
        depois = [ver(array("h", bytes(2*BLOCO))) for _ in range(40)]
        self.assertFalse(any(depois[20:]))  # Ele mesmo segura uns 100 ms.


if __name__ == "__main__":
    unittest.main()
