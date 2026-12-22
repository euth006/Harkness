"""Obra derivada de OpenMouse/mouse-protocol, AGPL-3.0.
Fontes e vetores em docs/protocolo-m719-atk.md e no README do projeto.
"""


def pacote(comando, dados, atk=False):
    # Lista fechada de consultas e mensagens de sessão, sem gravação de ajustes.
    permitidos = {(4, b"")}
    if not atk:
        permitidos.update({(3, b""), (1, bytes.fromhex("17 2a 3d 50")), (2, b"\x01")})
    if (comando, dados) not in permitidos:
        raise ValueError("Operação HID não autorizada.")
    bruto = bytes([8, comando, 0, 0, 0, len(dados)]) + dados
    bruto = bruto.ljust(16, b"\x00")
    return bruto + bytes([(0x55 - sum(bruto)) & 255])


def validar(bruto, report_id):
    if len(bruto) < 17 or bruto[0] != report_id or sum(bruto[:17]) % 256 != 0x55:
        return None
    return bruto[1:17]
