import unittest

from periferic.adaptativo import Adaptativo


class Escolha(unittest.TestCase):
    def setUp(self):
        self.agora, self.tem, self.erros = 0., {"deepfilter", "rnnoise"}, set()
        self.a = Adaptativo(lambda m: m in self.tem, relogio=lambda: self.agora)

    def passar(self, ruido, carga, segundos=60, falando=False):
        for _ in range(segundos//2):
            self.agora += 2
            r = self.a.decidir(ruido, carga, falando, self.erros)
        return r

    def test_ambiente_barulhento_pede_a_mais_forte(self):
        self.assertEqual(self.passar(-40, 20), "deepfilter")

    def test_ambiente_quieto_fica_na_leve(self):
        self.assertEqual(self.passar(-65, 20), "rnnoise")

    def test_pc_ocupado_vai_para_a_mais_leve_e_volta(self):
        self.assertEqual(self.passar(-40, 88), "rnnoise")
        self.assertEqual(self.passar(-40, 99), "gator")
        self.assertEqual(self.passar(-40, 20), "deepfilter")

    def test_pico_curto_nao_troca(self):
        self.passar(-40, 20)
        self.assertEqual(self.passar(-40, 99, segundos=4), "deepfilter")

    def test_no_limite_nao_fica_indo_e_voltando(self):
        self.passar(-40, 20)
        vistos = {self.passar(ruido, 20, segundos=30) for ruido in (-54, -57, -54, -57)}
        self.assertEqual(vistos, {"deepfilter"})
        self.passar(-40, 88)
        self.assertEqual({self.passar(-40, c, segundos=30) for c in (78, 82, 78, 82)}, {"rnnoise"})

    def test_nao_troca_no_meio_da_fala(self):
        self.passar(-40, 20)
        self.assertEqual(self.passar(-40, 99, falando=True), "deepfilter")

    def test_so_usa_o_que_foi_baixado(self):
        self.tem = {"rnnoise"}
        self.assertEqual(self.passar(-40, 20), "rnnoise")
        self.tem = {"deepfilter"}
        self.assertEqual(self.passar(-65, 20), "deepfilter")  # Quieto, mas a leve não foi baixada.
        self.tem = set()
        self.assertEqual(self.passar(-40, 20), "gator")

    def test_ia_com_erro_e_trocada_na_hora(self):
        self.passar(-40, 20)
        self.erros = {"deepfilter"}
        self.assertEqual(self.passar(-40, 20, segundos=2, falando=True), "rnnoise")
        self.assertEqual(self.passar(-40, 20), "rnnoise")


if __name__ == "__main__":
    unittest.main()
