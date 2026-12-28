"""Histórico por unidade. Tempos em segundos, taxas em segundos por ponto percentual."""
from contrato import EstadoBateria as B


def duracao(segundos):
    minutos = round(segundos / 60)
    if minutos < 1:
        return "menos de 1 min"
    horas, minutos = divmod(minutos, 60)
    return f"{horas}h {minutos:02}min" if horas else f"{minutos} min"


class Cargas:
    def __init__(self, dados=None):
        self.dados = dados if dados is not None else {}

    def observar(self, e, agora):
        e.tempo_carga = ""
        p = e.bateria_percent
        if not e.online or p is None or not 0 <= p <= 100 or e.bateria_estado == B.DESCONHECIDO:
            return
        d = self.dados.setdefault(e.id, {"taxas": []})
        ciclo = d.get("ciclo")
        if ciclo and (agora < ciclo["ultimo"] or agora - ciclo["ultimo"] > 150):
            # Uma lacuna não permite medir a duração integral.
            ciclo["continuo"] = False
            ciclo["pontos"] = []
        if p == 100:
            if ciclo and agora - ciclo["ultimo"] <= 150 and agora >= ciclo["ultimo"]:
                texto = ""
                if ciclo["continuo"]:
                    texto = "Tempo de carga observado: " + duracao(agora - ciclo["inicio"])
                d.pop("ciclo")
                d["fim"] = texto
                e.tempo_carga = texto
                return "Carregamento concluído"
            d.pop("ciclo", None)
            e.tempo_carga = d.get("fim", "")
            return
        if e.bateria_estado != B.CARREGANDO:
            if e.bateria_estado == B.DESCARREGANDO:
                d.pop("ciclo", None)
                d.pop("fim", None)
            return
        if "fim" in d:
            if p >= 99:
                return
            d.pop("fim")
        inicio = not ciclo or agora - ciclo["ultimo"] > 3600 or p < ciclo["nivel"] - 2
        if inicio:
            ciclo = d["ciclo"] = dict(inicio=agora, ultimo=agora, nivel=p,
                                      continuo=True, pontos=[])
        ciclo.update(ultimo=agora, nivel=p)
        pontos = ciclo["pontos"]
        if not pontos or p > pontos[-1][0]:
            pontos.append([p, agora])
            # O primeiro intervalo pode representar apenas parte de um degrau.
            if len(pontos) >= 3:
                anterior, t = pontos[-2]
                taxa = (agora - t) / (p - anterior)
                if 5 <= taxa <= 600:
                    d["taxas"] = (d["taxas"] + [taxa])[-16:]
        taxas = d["taxas"]
        if len(taxas) >= 2:
            from statistics import median  # Pesa na abertura e só serve durante uma recarga.
            taxa = median(taxas)
            validas = [v for v in taxas if abs(v - taxa) <= taxa * .35]
            if len(validas) >= max(2, len(taxas) * .65):
                taxa = median(validas)
                passo = pontos[-1][0] - pontos[-2][0] if len(pontos) > 1 else 1
                decorrido = agora - pontos[-1][1]
                restante = taxa * (100 - p) - decorrido
                if decorrido <= max(180, passo * taxa * 2) and restante > 0:
                    e.tempo_carga = "Estimativa: " + duracao(restante)
        if inicio:
            return "Carregamento iniciado"
