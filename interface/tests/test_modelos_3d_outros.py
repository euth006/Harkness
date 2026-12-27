"""Os recursos do 3D valem para qualquer mouse, e o M719 continua exatamente como estava."""
import json
import os
import shutil
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace as Ficha
from unittest.mock import patch
os.environ.setdefault("QT_QPA_PLATFORM","offscreen")

from PySide6.QtWidgets import QApplication, QVBoxLayout, QWidget
from ui import mouse3d
from ui.imagens import fotos
from ui.mouse3d import Mouse3D, luz_da_roda, manifesto, mapa, modelo_pronto, zonas_de_luz

M719, OUTRO = "25a7:fa7e", "046d:4074"
GLB = mouse3d.MODELOS/"redragon-m719rgb-pro-56f9298256.glb"
SEM_TELA = os.environ.get("QT_QPA_PLATFORM")=="offscreen"


class Outros(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        pasta = TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(pasta.cleanup)
        self.pasta = Path(pasta.name)
        antes = fotos().perfis
        self.addCleanup(lambda:setattr(fotos(),"perfis",antes))
        self.ficha()

    def ficha(self,modelo="Logitech Mouse de Teste",**espec):
        fotos().perfis = {OUTRO:Ficha(modelo=modelo,modelo3d=None,foto=None,especificacoes={"botoes":{"total":6},**espec})}

    def guardar(self,pecas,modelo="Mouse de Teste"):
        """Um modelo de outro mouse, com a malha do M719 emprestada só para o teste, numa pasta temporária."""
        shutil.copy(GLB,self.pasta/"teste.glb")
        (self.pasta/"teste.parts.json").write_text(json.dumps(
            {"marca":"Logitech","modelo":modelo,"credito":"Teste","pecas":pecas}),"utf8")
        return patch.object(mouse3d,"MODELOS",self.pasta)

    SEM_LUZ = [{"node":"body_core","cor":"#1b1c1e","acabamento":"fosco-grosso"},
               {"node":"shell_body","cor":"#222326","acabamento":"fosco"},
               {"node":"btn_01_left","botao":1,"cor":"#222326","acabamento":"fosco"},
               {"node":"btn_02_right","botao":2,"cor":"#222326","acabamento":"fosco"},
               {"node":"btn_03_wheel","botao":3,"cor":"#2b2c2e","acabamento":"borracha","giro":[1,0,0]},
               {"node":"btn_05_back","botao":4,"cor":"#0e0f10","acabamento":"brilhante"},
               {"node":"btn_04_forward","botao":5,"cor":"#0e0f10","acabamento":"brilhante"},
               {"node":"btn_07_dpi_up","botao":6,"nome":"DPI","cor":"#161719","acabamento":"acetinado"}]

    def test_modelo_guardado_no_pc_so_serve_ao_proprio_mouse(self):
        with self.guardar(self.SEM_LUZ):
            self.assertEqual(modelo_pronto(OUTRO),(self.pasta/"teste.glb","Teste"))
            self.ficha("Logitech Mouse de Teste X")
            self.assertIsNone(modelo_pronto(OUTRO))
            fotos().perfis = {}
            self.assertIsNone(modelo_pronto(OUTRO))
        self.ficha("Redragon Outro")
        self.assertIsNone(modelo_pronto(OUTRO))

    def test_nome_do_botao_vem_do_modelo(self):
        self.assertEqual(mapa(OUTRO)[6],"Botão 6")
        with self.guardar(self.SEM_LUZ):
            self.assertEqual(mapa(OUTRO),{1:"Esquerdo",2:"Direito",3:"Central",4:"Voltar",5:"Avançar",6:"DPI"})

    def test_campo_invalido_some_sem_derrubar_a_peca(self):
        with self.guardar([{"node":"a","cor":"red","acabamento":"ouro","nome":"<b>x</b>","botao":1},{"node":"b","nome":7}]):
            self.assertEqual(manifesto(self.pasta/"teste.glb"),[{"node":"a","botao":1},{"node":"b"}])

    def test_zonas_da_biblioteca_viram_as_do_3d(self):
        with self.guardar([{"node":"a","zona_rgb":"roda"},{"node":"b","zona_rgb":"faixa"},{"node":"c","zona_rgb":"logo"}]):
            self.assertEqual([p["zona_rgb"] for p in manifesto(self.pasta/"teste.glb")],["wheel","strip","logo"])
        self.assertIsNone(zonas_de_luz(OUTRO))
        self.ficha(iluminacao={"zonas":[{"zona":"logo"},{"zona":"roda"}]})
        self.assertEqual(zonas_de_luz(OUTRO),{"logo","wheel"})
        self.ficha(iluminacao={"zonas_do_aparelho":True})
        self.assertIsNone(zonas_de_luz(OUTRO))

    def controles(self,uid):
        with patch.dict(os.environ,QT_QPA_PLATFORM="windows"):  # Sem tela, o app não oferece o 3D.
            m = Mouse3D(uid,iluminacao=True)
        self.addCleanup(m.deleteLater)
        return m,not m.luzes.isHidden(),{z for z,c in m.caixas_luz.items() if not c.isHidden()}

    def test_controles_de_luz_so_das_zonas_que_existem(self):
        with self.guardar(self.SEM_LUZ):
            m,luzes,_ = self.controles(OUTRO)
            self.assertFalse(luzes)
            self.assertEqual(m.nota.text(),"3D: Teste.")
        with self.guardar([{"node":"rgb_logo","zona_rgb":"logo"}]):
            _,luzes,caixas = self.controles(OUTRO)
            self.assertTrue(luzes)
            self.assertEqual(caixas,{"logo"})
        _,luzes,caixas = self.controles(OUTRO)  # Ninguém informa: continua como antes.
        self.assertTrue(luzes)
        self.assertEqual(caixas,{"logo","wheel"})

    def test_luz_propria_da_roda_pede_confirmacao_no_modelo(self):
        e = Ficha(id=OUTRO,cor_estagio="#ff0000",indicador={"mode":"Static"})
        roda = {"node":"btn_03_wheel","botao":3,"zona_rgb":"roda"}
        with self.guardar([roda]):
            self.assertIsNone(luz_da_roda(e))
        with self.guardar([{**roda,"luz_propria":True}]):
            self.assertEqual(luz_da_roda(e),("#ff0000","Static"))
            self.assertIsNone(luz_da_roda(Ficha(id=OUTRO,cor_estagio=None,indicador={"mode":"Static"})))

    def test_m719_nao_usa_nada_disto(self):
        fotos().perfis = {}
        bruto = json.loads(GLB.with_suffix(".parts.json").read_text("utf8"))["pecas"]
        self.assertEqual(manifesto(GLB),bruto)
        self.assertFalse([p for p in bruto if {"cor","acabamento","nome","luz_propria"}&set(p)])
        self.assertEqual(modelo_pronto(M719)[0],GLB)
        self.assertEqual(mapa(M719),mouse3d.INVADER)
        self.assertEqual(luz_da_roda(Ficha(id=M719,cor_estagio="#ff0000",indicador={"mode":"Static"})),("#ff0000","Static"))
        m,luzes,caixas = self.controles(M719)
        self.assertTrue(luzes)
        self.assertEqual(caixas,{"logo","wheel"})
        self.assertIn("As luzes seguem",m.nota.text())

    @unittest.skipIf(SEM_TELA,"o carregador 3D precisa de uma tela")
    def test_cada_peca_recebe_o_seu_acabamento(self):
        from PySide6.QtTest import QTest
        with self.guardar(self.SEM_LUZ):
            j = QWidget()
            QVBoxLayout(j).addWidget(m:=Mouse3D(OUTRO))
            j.setGeometry(-3000,100,1000,560)  # Fora da tela, para não atrapalhar quem está usando o PC.
            j.show()
            try:
                for _ in range(500):
                    if m.quick and m.quick.rootObject().property("bound") and m.quick.rootObject().property("settled"):
                        break
                    QTest.qWait(20)
                r = m.quick.rootObject()
                self.assertTrue(r.property("finished"))
                self.assertFalse(r.property("whiteShell"))
                lados = r.property("sides")
                lados = lados.toVariant() if hasattr(lados,"toVariant") else lados
                self.assertEqual([[int(n) for n in l] for l in lados],[[1,6,5,4],[2,3]])  # Avançar fica à frente de Voltar.
                v = r.property("whites")
                v = v.toVariant() if hasattr(v,"toVariant") else v
                self.assertEqual(len(v),len(self.SEM_LUZ))
                lisos = {(round(x.property("roughness"),2),x.property("baseColor").name()) for x in v if x.property("tom") is None}
                graos = {(x.property("densidade"),x.property("tom").name()) for x in v if x.property("tom") is not None}
                self.assertEqual(lisos,{(.9,"#2b2c2e"),(.18,"#0e0f10"),(.45,"#161719")})
                self.assertEqual(graos,{(1000,"#1b1c1e"),(1500,"#222326")})
                r.setProperty("physical",4)  # O botão apertado muda de cor sem perder o brilho.
                pretos = lambda: {(round(x.property("roughness"),2),x.property("baseColor").name()) for x in v if x.property("tom") is None}
                for _ in range(40):  # O primeiro desenho da tela pode segurar a animação.
                    QTest.qWait(50)
                    if (.18,"#ffb448") in pretos():
                        break
                self.assertIn((.18,"#ffb448"),pretos())
                r.setProperty("physical",0)
                QTest.qWait(400)
                if os.environ.get("HARKNESS_FOTO"):
                    m.quick.grabFramebuffer().save(os.environ["HARKNESS_FOTO"])
            finally:
                j.close()
                j.deleteLater()


if __name__=="__main__":
    unittest.main()
