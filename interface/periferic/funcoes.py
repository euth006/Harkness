"""Nomes das funções de headsets e controles e do áudio dos microfones, como a HarknessHIDLib os publica."""
from .zonas_luz import juntar

FUNCOES = {
    "bateria": "bateria", "retorno_voz": "retorno da própria voz", "volume_microfone": "volume do microfone",
    "mistura_jogo_chat": "mistura de jogo e chat", "equalizador": "equalizador", "avisos_voz": "avisos por voz",
    "desligamento_automatico": "desligamento automático", "luzes": "luzes", "controles_cabo": "volume e mudo no cabo",
    "vibracao": "vibração", "vibracao_gatilhos": "vibração nos gatilhos", "gatilhos_adaptaveis": "gatilhos adaptáveis",
    "giroscopio": "giroscópio", "acelerometro": "acelerômetro", "touchpad": "touchpad",
    "botoes_traseiros": "botões traseiros", "botao_compartilhar": "botão de compartilhar",
}
PADROES = {"cardioide": "cardioide", "supercardioide": "supercardioide", "bidirecional": "bidirecional",
           "omnidirecional": "omnidirecional", "estereo": "estéreo"}


def resumo(d):
    return juntar((FUNCOES.get(x, x.replace("_", " ")) for x in d["lista"]), maximo=len(d["lista"]))


def resumo_audio(d):
    partes = [f"até {d['taxa_max_hz'] / 1000:g} kHz".replace(".", ",")] if "taxa_max_hz" in d else []
    if "bits_max" in d:
        partes.append(f"até {d['bits_max']} bits")
    if "padroes" in d:
        partes.append("captação " + juntar(PADROES.get(x, x.replace("_", " ")) for x in d["padroes"]))
    return ", ".join(partes)
