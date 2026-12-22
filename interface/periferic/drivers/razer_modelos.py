"""Gerado por tools/gerar_razer.py. Não edite.
Fonte GPL-2.0-or-later: openrazer/openrazer, driver/, commit d2ef6275b0a4b8accc30df10993dd0c2ed7f26dd.
"""
from typing import NamedTuple, Optional


class Modelo(NamedTuple):
    espera: float  # Segundos entre a pergunta e a resposta.
    firmware: int  # Este e os próximos são números de transação; None quando não há a consulta.
    bateria: Optional[int] = None
    carga: Optional[int] = None
    taxa: Optional[int] = None
    taxa_nova: bool = False
    dpi: Optional[int] = None
    dpi_formato: object = None  # "byte" usa uma escala que muda por modelo.
    sem_fio: Optional[bool] = None


MODELOS = {
    "1532:0015": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato="byte"),  # NAGA
    "1532:001f": Modelo(espera=0.0006, firmware=0xff, bateria=0xff, carga=0xff, taxa=0xff, dpi=0xff, dpi_formato="byte"),  # NAGA_EPIC
    "1532:0020": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato="byte"),  # ABYSSUS_1800
    "1532:0024": Modelo(espera=0.0006, firmware=0xff, bateria=0xff, carga=0xff, taxa=0xff, dpi=0xff, dpi_formato=0, sem_fio=False),  # MAMBA_2012_WIRED
    "1532:0025": Modelo(espera=0.0006, firmware=0xff, bateria=0xff, carga=0xff, taxa=0xff, dpi=0xff, dpi_formato=0, sem_fio=True),  # MAMBA_2012_WIRELESS
    "1532:002e": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato="byte"),  # NAGA_2012
    "1532:002f": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=1),  # IMPERATOR
    "1532:0032": Modelo(espera=0.0006, firmware=0xff, bateria=0xff, carga=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # OUROBOROS
    "1532:0034": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # TAIPAN
    "1532:0036": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato="byte"),  # NAGA_HEX_RED
    "1532:0037": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato="byte"),  # DEATHADDER_2013
    "1532:0038": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato="byte"),  # DEATHADDER_1800
    "1532:0039": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=1),  # OROCHI_2013
    "1532:003e": Modelo(espera=0.0006, firmware=0xff, bateria=0xff, carga=0xff, taxa=0xff, dpi=0xff, dpi_formato=0, sem_fio=False),  # NAGA_EPIC_CHROMA
    "1532:003f": Modelo(espera=0.0006, firmware=0xff, bateria=0xff, carga=0xff, taxa=0xff, dpi=0xff, dpi_formato=0, sem_fio=True),  # NAGA_EPIC_CHROMA_DOCK
    "1532:0040": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # NAGA_2014
    "1532:0041": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato="byte"),  # NAGA_HEX
    "1532:0042": Modelo(espera=0.0006, firmware=0xff, taxa=0xff),  # ABYSSUS
    "1532:0043": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # DEATHADDER_CHROMA
    "1532:0044": Modelo(espera=0.0006, firmware=0xff, bateria=0xff, carga=0xff, taxa=0xff, dpi=0xff, dpi_formato=0, sem_fio=False),  # MAMBA_WIRED
    "1532:0045": Modelo(espera=0.0006, firmware=0xff, bateria=0xff, carga=0xff, taxa=0xff, dpi=0xff, dpi_formato=0, sem_fio=True),  # MAMBA_WIRELESS
    "1532:0046": Modelo(espera=0.0006, firmware=0xff, dpi=0xff, dpi_formato=0, sem_fio=False),  # MAMBA_TE_WIRED
    "1532:0048": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0, sem_fio=False),  # OROCHI_CHROMA
    "1532:004c": Modelo(espera=0.0006, firmware=0xff, dpi=0xff, dpi_formato=0),  # DIAMONDBACK_CHROMA
    "1532:004f": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # DEATHADDER_2000
    "1532:0050": Modelo(espera=0.0006, firmware=0x3f, taxa=0x3f, dpi=0x3f, dpi_formato=0),  # NAGA_HEX_V2
    "1532:0053": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # NAGA_CHROMA
    "1532:0054": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # DEATHADDER_3500
    "1532:0059": Modelo(espera=0.0006, firmware=0x3f, bateria=0x3f, carga=0x3f, taxa=0x3f, dpi=0x3f, dpi_formato=0, sem_fio=False),  # LANCEHEAD_WIRED
    "1532:005a": Modelo(espera=0.0006, firmware=0x3f, bateria=0x3f, carga=0x3f, taxa=0x3f, dpi=0x3f, dpi_formato=0, sem_fio=True),  # LANCEHEAD_WIRELESS
    "1532:005b": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # ABYSSUS_V2
    "1532:005c": Modelo(espera=0.0006, firmware=0x3f, taxa=0x3f, dpi=0x3f, dpi_formato=0),  # DEATHADDER_ELITE
    "1532:005e": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # ABYSSUS_2000
    "1532:005f": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # DEATHADDER_2000_ALT
    "1532:0060": Modelo(espera=0.0006, firmware=0x3f, taxa=0x3f, dpi=0x3f, dpi_formato=0, sem_fio=False),  # LANCEHEAD_TE_WIRED
    "1532:0064": Modelo(espera=0.0006, firmware=0x3f, taxa=0x3f, dpi=0x3f, dpi_formato=0),  # BASILISK
    "1532:0065": Modelo(espera=0.0006, firmware=0x3f, taxa=0x3f, dpi=0x3f, dpi_formato=0),  # BASILISK_ESSENTIAL
    "1532:0067": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # NAGA_TRINITY
    "1532:006a": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # ABYSSUS_ELITE_DVA_EDITION
    "1532:006b": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # ABYSSUS_ESSENTIAL
    "1532:006c": Modelo(espera=0.0006, firmware=0x1f, taxa=0xff, dpi=0x1f, dpi_formato=0, sem_fio=False),  # MAMBA_ELITE
    "1532:006e": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # DEATHADDER_ESSENTIAL
    "1532:0070": Modelo(espera=0.031, firmware=0x3f, bateria=0x1f, carga=0x1f, taxa=0x3f, dpi=0x3f, dpi_formato=0, sem_fio=False),  # LANCEHEAD_WIRELESS_WIRED
    "1532:0071": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # DEATHADDER_ESSENTIAL_WHITE_EDITION
    "1532:0073": Modelo(espera=0.031, firmware=0x3f, bateria=0x3f, carga=0x3f, taxa=0x3f, dpi=0x3f, dpi_formato=0, sem_fio=False),  # MAMBA_WIRELESS_WIRED
    "1532:0078": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # VIPER
    "1532:007a": Modelo(espera=0.0599, firmware=0xff, bateria=0xff, carga=0xff, taxa=0xff, dpi=0xff, dpi_formato=0, sem_fio=False),  # VIPER_ULTIMATE_WIRED
    "1532:007b": Modelo(espera=0.0599, firmware=0xff, bateria=0xff, carga=0xff, taxa=0xff, dpi=0xff, dpi_formato=0, sem_fio=True),  # VIPER_ULTIMATE_WIRELESS
    "1532:007c": Modelo(espera=0.0599, firmware=0x3f, bateria=0x3f, carga=0x3f, taxa=0x3f, dpi=0x3f, dpi_formato=0, sem_fio=False),  # DEATHADDER_V2_PRO_WIRED
    "1532:007d": Modelo(espera=0.0599, firmware=0x3f, bateria=0x3f, carga=0x3f, taxa=0x3f, dpi=0x3f, dpi_formato=0, sem_fio=True),  # DEATHADDER_V2_PRO_WIRELESS
    "1532:0080": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # PRO_CLICK_WIRED
    "1532:0083": Modelo(espera=0.031, firmware=0xff, bateria=0xff, taxa=0xff, dpi=0xff, dpi_formato=0, sem_fio=True),  # BASILISK_X_HYPERSPEED
    "1532:0084": Modelo(espera=0.0006, firmware=0x3f, taxa=0x3f, dpi=0x3f, dpi_formato=0),  # DEATHADDER_V2
    "1532:0085": Modelo(espera=0.0006, firmware=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0),  # BASILISK_V2
    "1532:0086": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0xff, dpi=0x1f, dpi_formato=0, sem_fio=False),  # BASILISK_ULTIMATE_WIRED
    "1532:008a": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # VIPER_MINI
    "1532:008c": Modelo(espera=0.0006, firmware=0x3f, taxa=0x3f, dpi=0x3f, dpi_formato=0),  # DEATHADDER_V2_MINI
    "1532:008d": Modelo(espera=0.0006, firmware=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0),  # NAGA_LEFT_HANDED_2020
    "1532:008f": Modelo(espera=0.0006, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # NAGA_PRO_WIRED
    "1532:0090": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # NAGA_PRO_WIRELESS
    "1532:0091": Modelo(espera=0.0006, firmware=0xff, taxa=0x1f, taxa_nova=True, dpi=0xff, dpi_formato=0),  # VIPER_8K
    "1532:0095": Modelo(espera=0.4, firmware=0x1f, bateria=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # OROCHI_V2_BLUETOOTH
    "1532:0096": Modelo(espera=0.0006, firmware=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0),  # NAGA_X
    "1532:0098": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # DEATHADDER_ESSENTIAL_2021
    "1532:0099": Modelo(espera=0.0006, firmware=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0),  # BASILISK_V3
    "1532:009c": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # DEATHADDER_V2_X_HYPERSPEED
    "1532:009e": Modelo(espera=0.0599, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, taxa_nova=True, dpi=0x1f, dpi_formato=0, sem_fio=False),  # VIPER_MINI_SE_WIRED
    "1532:009f": Modelo(espera=0.0599, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, taxa_nova=True, dpi=0x1f, dpi_formato=0, sem_fio=True),  # VIPER_MINI_SE_WIRELESS
    "1532:00a1": Modelo(espera=0.0006, firmware=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0),  # DEATHADDER_V2_LITE
    "1532:00a3": Modelo(espera=0.0006, firmware=0xff, taxa=0xff, dpi=0xff, dpi_formato=0),  # COBRA
    "1532:00a5": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # VIPER_V2_PRO_WIRED
    "1532:00a6": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # VIPER_V2_PRO_WIRELESS
    "1532:00a7": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # NAGA_V2_PRO_WIRED
    "1532:00a8": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # NAGA_V2_PRO_WIRELESS
    "1532:00aa": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # BASILISK_V3_PRO_WIRED
    "1532:00ab": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # BASILISK_V3_PRO_WIRELESS
    "1532:00af": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # COBRA_PRO_WIRED
    "1532:00b0": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # COBRA_PRO_WIRELESS
    "1532:00b2": Modelo(espera=0.0006, firmware=0x1f, taxa=0x1f, taxa_nova=True, dpi=0x1f, dpi_formato=0),  # DEATHADDER_V3
    "1532:00b6": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # DEATHADDER_V3_PRO_WIRED
    "1532:00b7": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # DEATHADDER_V3_PRO_WIRELESS
    "1532:00b8": Modelo(espera=0.0599, firmware=0x1f, bateria=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # VIPER_V3_HYPERSPEED
    "1532:00b9": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # BASILISK_V3_X_HYPERSPEED
    "1532:00be": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, taxa_nova=True, dpi=0x1f, dpi_formato=0, sem_fio=False),  # DEATHADDER_V4_PRO_WIRED
    "1532:00bf": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, taxa_nova=True, dpi=0x1f, dpi_formato=0, sem_fio=True),  # DEATHADDER_V4_PRO_WIRELESS
    "1532:00c0": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # VIPER_V3_PRO_WIRED
    "1532:00c1": Modelo(espera=0.0599, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, taxa_nova=True, dpi=0x1f, dpi_formato=0, sem_fio=True),  # VIPER_V3_PRO_WIRELESS
    "1532:00c2": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # DEATHADDER_V3_PRO_WIRED_ALT
    "1532:00c3": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, taxa_nova=True, dpi=0x1f, dpi_formato=0, sem_fio=True),  # DEATHADDER_V3_PRO_WIRELESS_ALT
    "1532:00c4": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # DEATHADDER_V3_HYPERSPEED_WIRED
    "1532:00c5": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # DEATHADDER_V3_HYPERSPEED_WIRELESS
    "1532:00c7": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # PRO_CLICK_V2_VERTICAL_EDITION_WIRED
    "1532:00c8": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # PRO_CLICK_V2_VERTICAL_EDITION_WIRELESS
    "1532:00cb": Modelo(espera=0.0006, firmware=0x1f, bateria=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0),  # BASILISK_V3_35K
    "1532:00cc": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # BASILISK_V3_PRO_35K_WIRED
    "1532:00cd": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # BASILISK_V3_PRO_35K_WIRELESS
    "1532:00d0": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # PRO_CLICK_V2_WIRED
    "1532:00d1": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # PRO_CLICK_V2_WIRELESS
    "1532:00d3": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # BASILISK_MOBILE_WIRED
    "1532:00d6": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # BASILISK_V3_PRO_35K_PHANTOM_GREEN_EDITION_WIRED
    "1532:00d7": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # BASILISK_V3_PRO_35K_PHANTOM_GREEN_EDITION_WIRELESS
    "1532:00da": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # COBRA_HYPERSPEED_WIRED
    "1532:00db": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # COBRA_HYPERSPEED_WIRELESS
    "1532:00de": Modelo(espera=0.031, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=False),  # VIPER_V3_PRO_SE_WIRED
    "1532:00df": Modelo(espera=0.0599, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, dpi=0x1f, dpi_formato=0, sem_fio=True),  # VIPER_V3_PRO_SE_WIRELESS
    "1532:00e5": Modelo(espera=0.0599, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, taxa_nova=True, dpi=0x1f, dpi_formato=0, sem_fio=False),  # VIPER_V4_PRO_WIRED
    "1532:00e6": Modelo(espera=0.0599, firmware=0x1f, bateria=0x1f, carga=0x1f, taxa=0x1f, taxa_nova=True, dpi=0x1f, dpi_formato=0, sem_fio=True),  # VIPER_V4_PRO_WIRELESS
    "1532:010d": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_ULTIMATE_2012
    "1532:010e": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_STEALTH_EDITION
    "1532:010f": Modelo(espera=0.0006, firmware=0xff),  # ANANSI
    "1532:0118": Modelo(espera=0.0006, firmware=0xff),  # DEATHSTALKER_ESSENTIAL
    "1532:011a": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_ULTIMATE_2013
    "1532:011b": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_STEALTH
    "1532:011c": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_TE_2014
    "1532:0202": Modelo(espera=0.0006, firmware=0xff),  # DEATHSTALKER_EXPERT
    "1532:0203": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_CHROMA
    "1532:0204": Modelo(espera=0.0006, firmware=0xff),  # DEATHSTALKER_CHROMA
    "1532:0205": Modelo(espera=0.0006, firmware=0xff),  # BLADE_STEALTH
    "1532:0209": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_CHROMA_TE
    "1532:020f": Modelo(espera=0.0006, firmware=0xff),  # BLADE_QHD
    "1532:0210": Modelo(espera=0.0006, firmware=0xff),  # BLADE_PRO_LATE_2016
    "1532:0211": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_OVERWATCH
    "1532:0214": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_ULTIMATE_2016
    "1532:0216": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_X_CHROMA
    "1532:0217": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_X_ULTIMATE
    "1532:021a": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_X_CHROMA_TE
    "1532:021e": Modelo(espera=0.0006, firmware=0xff),  # ORNATA_CHROMA
    "1532:021f": Modelo(espera=0.0006, firmware=0xff),  # ORNATA
    "1532:0220": Modelo(espera=0.0006, firmware=0xff),  # BLADE_STEALTH_LATE_2016
    "1532:0221": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_CHROMA_V2
    "1532:0224": Modelo(espera=0.0006, firmware=0xff),  # BLADE_LATE_2016
    "1532:0225": Modelo(espera=0.0006, firmware=0xff),  # BLADE_PRO_2017
    "1532:0226": Modelo(espera=0.0006, firmware=0xff),  # HUNTSMAN_ELITE
    "1532:0227": Modelo(espera=0.0006, firmware=0xff),  # HUNTSMAN
    "1532:0228": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_ELITE
    "1532:022a": Modelo(espera=0.0006, firmware=0xff),  # CYNOSA_CHROMA
    "1532:022c": Modelo(espera=0.0006, firmware=0xff),  # CYNOSA_CHROMA_PRO
    "1532:022d": Modelo(espera=0.0006, firmware=0xff),  # BLADE_STEALTH_MID_2017
    "1532:022f": Modelo(espera=0.0006, firmware=0xff),  # BLADE_PRO_2017_FULLHD
    "1532:0232": Modelo(espera=0.0006, firmware=0xff),  # BLADE_STEALTH_LATE_2017
    "1532:0233": Modelo(espera=0.0006, firmware=0xff),  # BLADE_2018
    "1532:0234": Modelo(espera=0.0006, firmware=0xff),  # BLADE_PRO_2019
    "1532:0235": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_LITE
    "1532:0237": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_ESSENTIAL
    "1532:0239": Modelo(espera=0.0006, firmware=0xff),  # BLADE_STEALTH_2019
    "1532:023a": Modelo(espera=0.0006, firmware=0xff),  # BLADE_2019_ADV
    "1532:023b": Modelo(espera=0.0006, firmware=0xff),  # BLADE_2018_BASE
    "1532:023f": Modelo(espera=0.0006, firmware=0xff),  # CYNOSA_LITE
    "1532:0240": Modelo(espera=0.0006, firmware=0xff),  # BLADE_2018_MERCURY
    "1532:0241": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_2019
    "1532:0243": Modelo(espera=0.0006, firmware=0xff),  # HUNTSMAN_TE
    "1532:0245": Modelo(espera=0.0006, firmware=0xff),  # BLADE_MID_2019_MERCURY
    "1532:0246": Modelo(espera=0.0006, firmware=0xff),  # BLADE_2019_BASE
    "1532:024a": Modelo(espera=0.0006, firmware=0xff),  # BLADE_STEALTH_LATE_2019
    "1532:024b": Modelo(espera=0.0006, firmware=0xff),  # BLADE_ADV_LATE_2019
    "1532:024c": Modelo(espera=0.0006, firmware=0xff),  # BLADE_PRO_LATE_2019
    "1532:024d": Modelo(espera=0.0006, firmware=0xff),  # BLADE_STUDIO_EDITION_2019
    "1532:024e": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_V3
    "1532:0252": Modelo(espera=0.0006, firmware=0xff),  # BLADE_STEALTH_EARLY_2020
    "1532:0253": Modelo(espera=0.0006, firmware=0xff),  # BLADE_15_ADV_2020
    "1532:0255": Modelo(espera=0.0006, firmware=0xff),  # BLADE_EARLY_2020_BASE
    "1532:0256": Modelo(espera=0.0006, firmware=0xff),  # BLADE_PRO_EARLY_2020
    "1532:0257": Modelo(espera=0.0006, firmware=0xff),  # HUNTSMAN_MINI
    "1532:0258": Modelo(espera=0.0006, firmware=0xff, bateria=0x1f, carga=0x1f, sem_fio=False),  # BLACKWIDOW_V3_MINI_HYPERSPEED_WIRED
    "1532:0259": Modelo(espera=0.0006, firmware=0xff),  # BLADE_STEALTH_LATE_2020
    "1532:025a": Modelo(espera=0.0006, firmware=0xff, bateria=0x3f, carga=0x3f, sem_fio=False),  # BLACKWIDOW_V3_PRO_WIRED
    "1532:025c": Modelo(espera=0.0049, firmware=0xff, bateria=0x9f, carga=0x9f, sem_fio=True),  # BLACKWIDOW_V3_PRO_WIRELESS
    "1532:025d": Modelo(espera=0.0006, firmware=0xff),  # ORNATA_V2
    "1532:025e": Modelo(espera=0.0006, firmware=0xff),  # CYNOSA_V2
    "1532:0266": Modelo(espera=0.0006, firmware=0xff),  # HUNTSMAN_V2_ANALOG
    "1532:0268": Modelo(espera=0.0006, firmware=0xff),  # BLADE_LATE_2020_BASE
    "1532:0269": Modelo(espera=0.0006, firmware=0xff),  # HUNTSMAN_MINI_JP
    "1532:026a": Modelo(espera=0.0006, firmware=0xff),  # BOOK_2020
    "1532:026b": Modelo(espera=0.0006, firmware=0xff, taxa=0x1f, taxa_nova=True),  # HUNTSMAN_V2_TENKEYLESS
    "1532:026c": Modelo(espera=0.0006, firmware=0xff, taxa=0x1f, taxa_nova=True),  # HUNTSMAN_V2
    "1532:026d": Modelo(espera=0.0006, firmware=0xff),  # BLADE_15_ADV_EARLY_2021
    "1532:026e": Modelo(espera=0.0006, firmware=0xff),  # BLADE_17_PRO_EARLY_2021
    "1532:026f": Modelo(espera=0.0006, firmware=0xff),  # BLADE_15_BASE_EARLY_2021
    "1532:0270": Modelo(espera=0.0006, firmware=0xff),  # BLADE_14_2021
    "1532:0271": Modelo(espera=0.0049, firmware=0xff, bateria=0x9f, carga=0x9f, sem_fio=True),  # BLACKWIDOW_V3_MINI_HYPERSPEED_WIRELESS
    "1532:0276": Modelo(espera=0.0006, firmware=0xff),  # BLADE_15_ADV_MID_2021
    "1532:0279": Modelo(espera=0.0006, firmware=0xff),  # BLADE_17_PRO_MID_2021
    "1532:0282": Modelo(espera=0.0006, firmware=0xff),  # HUNTSMAN_MINI_ANALOG
    "1532:0287": Modelo(espera=0.0006, firmware=0xff, taxa=0x1f, taxa_nova=True),  # BLACKWIDOW_V4
    "1532:028a": Modelo(espera=0.0006, firmware=0xff),  # BLADE_15_ADV_EARLY_2022
    "1532:028b": Modelo(espera=0.0006, firmware=0xff),  # BLADE_17_2022
    "1532:028c": Modelo(espera=0.0006, firmware=0xff),  # BLADE_14_2022
    "1532:028d": Modelo(espera=0.0006, firmware=0xff, taxa=0x1f, taxa_nova=True),  # BLACKWIDOW_V4_PRO
    "1532:028f": Modelo(espera=0.0006, firmware=0xff),  # ORNATA_V3_ALT
    "1532:0290": Modelo(espera=0.0049, firmware=0xff, bateria=0x9f, carga=0x9f, sem_fio=True),  # DEATHSTALKER_V2_PRO_WIRELESS
    "1532:0292": Modelo(espera=0.0006, firmware=0xff, bateria=0x1f, carga=0x1f, sem_fio=False),  # DEATHSTALKER_V2_PRO_WIRED
    "1532:0293": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_V4_X
    "1532:0294": Modelo(espera=0.0006, firmware=0xff),  # ORNATA_V3_X
    "1532:0295": Modelo(espera=0.0006, firmware=0xff),  # DEATHSTALKER_V2
    "1532:0296": Modelo(espera=0.0049, firmware=0xff, bateria=0x9f, carga=0x9f, sem_fio=True),  # DEATHSTALKER_V2_PRO_TKL_WIRELESS
    "1532:0298": Modelo(espera=0.0006, firmware=0xff, bateria=0x1f, carga=0x1f, sem_fio=False),  # DEATHSTALKER_V2_PRO_TKL_WIRED
    "1532:029d": Modelo(espera=0.0006, firmware=0xff),  # BLADE_14_2023
    "1532:029e": Modelo(espera=0.0006, firmware=0xff),  # BLADE_15_2023
    "1532:029f": Modelo(espera=0.0006, firmware=0xff),  # BLADE_16_2023
    "1532:02a0": Modelo(espera=0.0006, firmware=0xff),  # BLADE_18_2023
    "1532:02a1": Modelo(espera=0.0006, firmware=0xff),  # ORNATA_V3
    "1532:02a2": Modelo(espera=0.0006, firmware=0xff),  # ORNATA_V3_X_ALT
    "1532:02a3": Modelo(espera=0.0006, firmware=0xff),  # ORNATA_V3_TENKEYLESS
    "1532:02a5": Modelo(espera=0.0006, firmware=0xff, taxa=0x1f, taxa_nova=True),  # BLACKWIDOW_V4_75PCT
    "1532:02a6": Modelo(espera=0.0006, firmware=0xff),  # HUNTSMAN_V3_PRO
    "1532:02a7": Modelo(espera=0.0006, firmware=0xff),  # HUNTSMAN_V3_PRO_TKL
    "1532:02b0": Modelo(espera=0.0006, firmware=0xff),  # HUNTSMAN_V3_PRO_MINI
    "1532:02b6": Modelo(espera=0.0006, firmware=0xff),  # BLADE_14_2024
    "1532:02b8": Modelo(espera=0.0006, firmware=0xff),  # BLADE_18_2024
    "1532:02b9": Modelo(espera=0.0006, firmware=0xff, bateria=0x1f, carga=0x1f, sem_fio=False),  # BLACKWIDOW_V4_MINI_HYPERSPEED_WIRED
    "1532:02ba": Modelo(espera=0.0049, firmware=0xff, bateria=0x9f, carga=0x9f, sem_fio=True),  # BLACKWIDOW_V4_MINI_HYPERSPEED_WIRELESS
    "1532:02c5": Modelo(espera=0.0006, firmware=0xff),  # BLADE_14_2025
    "1532:02c6": Modelo(espera=0.0006, firmware=0xff),  # BLADE_16_2025
    "1532:02c7": Modelo(espera=0.0006, firmware=0xff),  # BLADE_18_2025
    "1532:02cd": Modelo(espera=0.0006, firmware=0xff, bateria=0x1f, carga=0x1f),  # JORO
    "1532:02cf": Modelo(espera=0.0006, firmware=0xff),  # HUNTSMAN_V3_PRO_8KHZ
    "1532:02d2": Modelo(espera=0.0049, firmware=0xff, bateria=0x9f, carga=0x9f, taxa=0x9f, taxa_nova=True, sem_fio=True),  # BLACKWIDOW_V4_LOW_PROFILE_TENKEYLESS_HYPERSPEED_WIRELESS
    "1532:02d4": Modelo(espera=0.0006, firmware=0xff, bateria=0x1f, carga=0x1f, taxa=0x1f, taxa_nova=True, sem_fio=False),  # BLACKWIDOW_V4_LOW_PROFILE_TENKEYLESS_HYPERSPEED_WIRED
    "1532:02d5": Modelo(espera=0.0049, firmware=0xff, bateria=0x9f, carga=0x9f, taxa=0x9f, taxa_nova=True, sem_fio=True),  # BLACKWIDOW_V4_TENKEYLESS_HYPERSPEED_WIRELESS
    "1532:02d7": Modelo(espera=0.0006, firmware=0xff, bateria=0x1f, carga=0x1f, taxa=0x1f, taxa_nova=True, sem_fio=False),  # BLACKWIDOW_V4_TENKEYLESS_HYPERSPEED_WIRED
    "1532:02e0": Modelo(espera=0.0006, firmware=0xff),  # BLADE_16_2026
    "1532:02e1": Modelo(espera=0.0006, firmware=0xff),  # BLADE_18_2026
    "1532:02e3": Modelo(espera=0.0006, firmware=0xff),  # RECLUSA_X_MINI_65PCT
    "1532:02ea": Modelo(espera=0.0006, firmware=0xff),  # HUNTSMAN_V3_HE_MAGNETIC_TKL_8KHZ
    "1532:0a24": Modelo(espera=0.0006, firmware=0xff),  # BLACKWIDOW_V3_TK
    "1532:0f19": Modelo(espera=0.0006, firmware=0x1f),  # KRAKEN_KITTY_EDITION
}
# Headsets que guardam a versão na memória e usam outro formato de relatório.
KRAKEN = ("1532:0501", "1532:0504", "1532:0506", "1532:0510", "1532:0520", "1532:0527", "1532:0560")
