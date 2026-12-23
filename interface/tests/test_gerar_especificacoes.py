import importlib.util
from pathlib import Path
import unittest

ARQUIVO = Path(__file__).resolve().parents[2] / "tools/gerar_especificacoes.py"
spec = importlib.util.spec_from_file_location("gerar_especificacoes", ARQUIVO)
g = importlib.util.module_from_spec(spec)
spec.loader.exec_module(g)


class Libratbag(unittest.TestCase):
    def test_arquivo_com_faixa_e_botoes(self):
        r = g.ler_device("[Device]\nDeviceMatch=usb:1038:1384;usb:1038:1392\nDeviceType=mouse\nDriver=steelseries\n"
                         "[Driver/steelseries]\nButtons=6\nDpiRange=50:6500@50\n", "a.device")
        self.assertEqual(set(r), {"1038:1384", "1038:1392"})
        self.assertEqual(r["1038:1384"]["dpi"],
                         {"minimo": 50, "maximo": 6500, "passo": 50, "fonte": "libratbag", "arquivo": "a.device"})
        self.assertEqual(r["1038:1384"]["botoes"]["configuraveis"], 6)
        self.assertEqual(r["1038:1384"]["taxa_hz"]["valores"], [125, 250, 500, 1000])

    def test_lista_de_dpi(self):
        r = g.ler_device("[Device]\nDeviceMatch=usb:046d:c041\nDeviceType=mouse\nDriver=hidpp10\n"
                         "[Driver/hidpp10]\nDpiList=400;800;1600;2000\n", "a")["046d:c041"]
        self.assertEqual(r["dpi"]["valores"], [400, 800, 1600, 2000])
        self.assertNotIn("taxa_hz", r)

    def test_faixa_que_comeca_em_zero_fica_para_outra_fonte(self):
        r = g.ler_device("[Device]\nDeviceMatch=usb:046d:c068\nDeviceType=mouse\nDriver=hidpp10\n"
                         "[Driver/hidpp10]\nDpiRange=0:5700@23.53\n", "a")
        self.assertEqual(r, {})

    def test_ignora_o_que_nao_e_mouse(self):
        self.assertEqual(g.ler_device("[Device]\nDeviceMatch=usb:046d:c333\nDeviceType=keyboard\nDriver=hidpp20\n", "a"), {})


class OpenRazer(unittest.TestCase):
    FONTE = ("class Base:\n    pass\n"
             "class Cabo(Base):\n    USB_PID = 0x00C0\n    DPI_MAX = 35000\n    POLL_RATES = [125, 500, 1000]\n"
             "    METHODS = ['get_dpi_xy', 'set_poll_rate']\n"
             "class SemFio(Cabo):\n    USB_PID = 0x00C1\n    METHODS = Cabo.METHODS + ['x']\n"
             "class Antigo(Base):\n    USB_PID = 0x0016\n    DPI_MAX = 3500\n    AVAILABLE_DPI = [450, 3500]\n"
             "    METHODS = ['get_dpi_xy', 'set_poll_rate']\n"
             "class SemTaxa(Base):\n    USB_PID = 0x0046\n    DPI_MAX = 16000\n    METHODS = ['get_dpi_xy']\n"
             "class Nada(Base):\n    USB_PID = 0x0042\n    METHODS = []\n")

    def test_heranca_padrao_e_ausencia(self):
        r = g.ler_openrazer(self.FONTE)
        self.assertEqual(r["1532:00c1"]["dpi"]["maximo"], 35000)
        self.assertEqual(r["1532:00c1"]["taxa_hz"]["valores"], [125, 500, 1000])
        self.assertEqual(r["1532:0016"]["dpi"]["valores"], [450, 3500])
        self.assertEqual(r["1532:0016"]["taxa_hz"]["valores"], [125, 500, 1000])
        self.assertNotIn("taxa_hz", r["1532:0046"])
        self.assertNotIn("1532:0042", r)


class Ckb(unittest.TestCase):
    def test_conta_botoes_sem_a_roda_e_sem_luzes(self):
        usb_c = ("const dpi_list mouse_dpi_list[] = {\n    { P_M65, 8200 },\n    { 0, 0 },\n};\n"
                 'const char* product_str(ushort product){\n    if(product == P_M65 || product == P_M65_PRO)\n        return "m65";\n}\n')
        usb_h = "#define P_M65                0x1b12\n#define P_M65_PRO  0x1b2e\n"
        keymap = ('static const Key M65Keys[] = {\n    {nullptr,  "Left Mouse", "mouse1", 8, 0, 14, 32, false, true},'
                  ' {nullptr,  "Wheel Up", "wheelup", 22, 4, 8, 5, false, true},\n'
                  '    {nullptr,  "Logo", "back", 20, 54, NS, true, false}, {nullptr, "DPI", "dpiup", 0, 0, 1, 1, false, true  }\n};\n')
        r = g.ler_ckb(usb_c, usb_h, keymap)
        self.assertEqual(r["1b1c:1b12"]["dpi"]["maximo"], 8200)
        self.assertEqual(r["1b1c:1b12"]["botoes"]["configuraveis"], 2)
        self.assertNotIn("dpi", r["1b1c:1b2e"])


class Wikipedia(unittest.TestCase):
    TEXTO = ('===Gaming mice===\n{| class="wikitable"\n|-\n!Product title !! Release year !! Buttons !! Resolution (dpi) !! Wireless\n!Weight\n|-\n'
             "!G9x\n| 2008 || 7 || 200-5700 || {{no | Wired}}\n|\n|-\n"
             "!Novo\n|2022\n|{{yes | Free <small>(x)</small>}}\n|100–25600\n|\n|-\n"
             "!G5\n| 2005 || 8/9(SE) || 400-1600 (A) 400-1800 (B) ||\n|-\n"
             "!M570\n| 2010 || 5 || 540{{efn-lr|resolution of 400&nbsp;DPI}} ||\n|-\n"
             "!G3\n| 2005 || 6 || ?-2000 ||\n|}\n")

    def test_so_aceita_valor_sem_ambiguidade(self):
        t = g.ler_wikipedia(self.TEXTO)
        self.assertEqual(t["G9x"], [{"botoes": 7, "dpi": (200, 5700)}])
        self.assertEqual(t["Novo"], [{"botoes": None, "dpi": (100, 25600)}])
        self.assertEqual(t["G5"], [{"botoes": None, "dpi": None}])
        self.assertEqual(t["M570"], [{"botoes": 5, "dpi": (None, 540)}])
        self.assertEqual(t["G3"], [{"botoes": 6, "dpi": (None, 2000)}])


class Juncao(unittest.TestCase):
    def test_a_primeira_fonte_vence_e_o_resto_completa(self):
        a = {"1:2": {"dpi": {"maximo": 1, "fonte": "a"}}}
        b = {"1:2": {"dpi": {"maximo": 2, "fonte": "b"}, "botoes": {"total": 3, "fonte": "b"}}, "9:9": {"dpi": {}}}
        self.assertEqual(g.juntar([a, b], {"1:2"}),
                         {"1:2": {"dpi": {"maximo": 1, "fonte": "a"}, "botoes": {"total": 3, "fonte": "b"}}})


if __name__ == "__main__":
    unittest.main()
