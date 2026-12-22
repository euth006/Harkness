import json
import queue
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from contrato import ErroDispositivo, EstadoDispositivo
from periferic import controle
from periferic.backend import BackendHid
from periferic.hid_io import Canal
from test_hid import HidFalso

M = controle.M719


class Ajustes(unittest.TestCase):
    def test_bloqueios(self):
        h = HidFalso()
        b = BackendHid(h)
        b.controle_ativo = True
        with self.assertRaises(ErroDispositivo):
            b.definir_cor(M, "#ffaa22")
        b.permitir_escrita = True
        with self.assertRaises(ErroDispositivo):
            b.definir_cor(M, "cor")
        with self.assertRaises(ErroDispositivo):
            b.definir_dpi("373b:11cb", 800, 1)
        self.assertFalse(h.abertos or h.envios)

    def test_rele_antes_de_confirmar(self):
        h = HidFalso()
        b = BackendHid(h, permitir_escrita=True)
        b.controle_ativo = True
        for valor in (800,1600):
            with patch.object(controle, "executar", side_effect=[{"sent":True},{"stages":[800,valor]}]) as executar:
                with patch.object(b, "estado", return_value=EstadoDispositivo(M, dpi=valor)):
                    if valor == 800:
                        with self.assertRaises(ErroDispositivo):
                            b.definir_dpi(M, 1600, 2)
                    else:
                        self.assertEqual(b.definir_dpi(M, 1600, 2).dpi, valor)
                self.assertEqual(executar.call_count, 2)
                self.assertIsNot(executar.call_args_list[0].args[0], executar.call_args_list[1].args[0])
                self.assertFalse(h.abertos)

    def test_integridade(self):
        with patch.object(controle, "instalado", return_value=False), patch.object(controle, "urlopen") as abrir, patch.object(shutil,"which",return_value="node"):
            abrir.return_value.__enter__.return_value.read.return_value = b"arquivo invalido"
            with self.assertRaises(ErroDispositivo):
                controle.instalar()

    @unittest.skipUnless(shutil.which("node"), "Node ausente")
    def test_transporte_node_com_driver_falso(self):
        with tempfile.TemporaryDirectory() as pasta, patch.object(controle,"PASTA", Path(pasta)):
            base = Path(pasta)
            shutil.copy(Path(controle.__file__).with_name("mouse.mjs"), base)
            mod = base/"node_modules/@openmouse/protocol"
            mod.mkdir(parents=True)
            (mod/"package.json").write_text(json.dumps({"type":"module","exports":{
                "./drivers/registry":"./mock.js","./drivers/redragon/m719-pro-hid":"./mock.js"}}))
            (mod/"mock.js").write_text("""
export function createSupportedClient(d){return new RedragonM719ProHidClient(d)}
export function deviceBrand(){return "Redragon"}
export function clientSupportScore(d){return d.collections[0].usagePage===0xff02 ? 14 : 10}
export class RedragonM719ProHidClient{
 constructor(d){this.device=d}
 async open(){await this.device.open()}
 async close(){await this.device.close()}
 getDpiOptions(){return [800,1600]}
 async setDpiStageValue(i,d){if(i!==1 || d!==800)throw Error("dpi")}
 async setLighting(l){if(l.color!=="#ffaa77")throw Error("color")}
 async readStatus(){
   const [,rx]=await navigator.hid.getDevices();
   const event=new Promise(r=>rx.addEventListener("inputreport",r,{once:true}));
   await this.device.sendFeatureReport(8,new Uint8Array([4,...Array(14).fill(0),73]));
   if((await event).reportId!==9) throw Error("input");
   return {dpiStages:[800,1600],activeDpiStage:1,lighting:{colorModes:[1],mode:1,color:"#ffaa22"}};
 }
}""")
            h = HidFalso()
            fila = queue.Queue()
            with Canal(h,h.enumerate()[:2],False) as canal:
                def enviar(dados):
                    fila.put(bytes([9,4]))
                    return len(dados)
                def ler(*_):
                    try:
                        return fila.get(timeout=.05)
                    except queue.Empty:
                        return []
                canal.entrada.read = ler
                canal.saida.send_feature_report = enviar
                e = EstadoDispositivo(M)
                leitura = controle.executar(canal)
                self.assertIsNone(leitura["firmware"])
                controle.preencher(e, leitura)
                self.assertTrue({"dpi", "iluminacao"} <= e.capacidades)
                self.assertEqual((e.estagio_ativo,e.dpi,e.cor),(2,1600,"#ffaa22"))
                self.assertTrue(controle.executar(canal,"dpi",800,1)["sent"])
                self.assertTrue(controle.executar(canal,"color","#ffaa77")["sent"])
                with self.assertRaises(ErroDispositivo):
                    controle.executar(canal,"dpi",900,1)
