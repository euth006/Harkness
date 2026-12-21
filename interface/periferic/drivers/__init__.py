"""OpenPeriferic, AGPL-3.0."""
from contrato import Conexao, EstadoBateria


def bateria(estado, percentual, carregando):
    if not 0 <= percentual <= 100:
        raise ValueError("Nível de bateria inválido.")
    estado.bateria_percent = percentual
    estado.bateria_estado = (EstadoBateria.CARREGANDO if carregando and percentual < 100 else
                             EstadoBateria.CHEIA if percentual == 100 else
                             EstadoBateria.DESCONHECIDO if estado.conexao == Conexao.COM_FIO else
                             EstadoBateria.DESCARREGANDO)
