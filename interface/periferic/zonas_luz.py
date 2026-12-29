"""Nomes das zonas de luz e dos efeitos que a HarknessHIDLib informa por modelo. Só descreve: nada daqui grava no aparelho."""
NOMES = {
    "logo": "Logo", "logo-esquerdo": "Logo esquerdo", "logo-direito": "Logo direito", "roda": "Roda", "corpo": "Corpo",
    "base": "Base", "base-esquerda": "Base esquerda", "base-direita": "Base direita", "apoio": "Apoio de pulso",
    "faixa": "Faixa", "faixa-esquerda": "Faixa esquerda", "faixa-direita": "Faixa direita", "barra": "Barra de luz",
    "lateral": "Lateral", "botoes": "Botões", "botoes-laterais": "Botões laterais", "teclado-lateral": "Teclas laterais",
    "frente": "Frente", "frente-esquerda": "Frente esquerda", "frente-direita": "Frente direita", "traseira": "Traseira",
    "traseira-esquerda": "Traseira esquerda", "traseira-direita": "Traseira direita", "dpi": "Indicador de DPI",
    "indicador": "Indicador", "teclas": "Teclas", "esquerda": "Esquerda", "centro": "Centro", "direita": "Direita",
    "superior": "Parte de cima", "inferior": "Parte de baixo", "fones": "Fones", "fone-esquerdo": "Fone esquerdo",
    "fone-direito": "Fone direito", "orelhas": "Orelhas", "orelha-esquerda": "Orelha esquerda",
    "orelha-direita": "Orelha direita", "jogador": "Luzes de jogador", "luz": "Luz",
}
EFEITOS = {
    "fixo": "fixo", "ligado": "ligado", "piscando": "piscando", "respiracao": "respiração", "espectro": "espectro",
    "onda": "onda", "reativo": "reativo", "ondulacao": "ondulação", "estrelas": "estrelas", "roda-de-cores": "roda de cores",
    "cometa": "cometa", "bateria": "bateria", "arco-iris": "arco-íris", "espiral": "espiral", "gotas": "gotas",
    "chuva-digital": "chuva digital", "mapa-de-calor": "mapa de calor", "respingo": "respingo",
}
MAXIMO = 5  # O painel de informações corta textos longos, e a fonte fica no fim.


def nome(zona):
    """Uma zona criada depois desta versão aparece com o próprio identificador, sem os hifens."""
    return NOMES.get(zona, zona.replace("-", " ").capitalize())


def juntar(itens, maximo=MAXIMO):
    itens = list(itens)
    if len(itens) > maximo:
        itens = [*itens[:maximo - 1], f"mais {len(itens) - maximo + 1}"]
    return " e ".join([", ".join(itens[:-1]), itens[-1]]) if len(itens) > 1 else "".join(itens)


def descrever(z):
    leds = z.get("leds", 0)
    detalhes = ([f"{leds} LEDs"] if leds > 1 else []) + (["uma cor"] if z.get("cor") == "unica" else [])
    return nome(z["zona"]) + (f" ({', '.join(detalhes)})" if detalhes else "")


def resumo(iluminacao):
    if iluminacao.get("zonas_do_aparelho"):
        return "RGB presente; o próprio aparelho informa as zonas"
    return juntar(map(descrever, iluminacao["zonas"]))


def resumo_efeitos(efeitos):
    """Os efeitos de todas as zonas, sem repetir."""
    return juntar(EFEITOS.get(e, e.replace("-", " ")) for e in dict.fromkeys(x for lista in efeitos["zonas"].values() for x in lista))
