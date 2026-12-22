"""Gerado por tools/gerar_marcas.py. Não edite.
Fontes: ckb-next/ckb-next, src/daemon/usb.h, commit e22eaf2fba7f93764b4c6d4413bb83eeca75d10a (GPL-2.0),
e libratbag/libratbag, data/devices, commit f77322f9c8fa3d6ef27685628a5bed8080954ac9 (MIT).
"""
# Protocolo, se tem bateria e se é o receptor.
CORSAIR = {
    "1b1c:1b11": ("nxp", False, False),  # K95
    "1b1c:1b12": ("nxp", False, False),  # M65
    "1b1c:1b13": ("nxp", False, False),  # K70
    "1b1c:1b14": ("nxp", False, False),  # SABRE O
    "1b1c:1b15": ("nxp", False, False),  # STRAFE NRGB
    "1b1c:1b17": ("nxp", False, False),  # K65
    "1b1c:1b19": ("nxp", False, False),  # SABRE L
    "1b1c:1b1e": ("nxp", False, False),  # SCIMITAR
    "1b1c:1b20": ("nxp", False, False),  # STRAFE
    "1b1c:1b22": ("nxp", False, False),  # KATAR
    "1b1c:1b2d": ("nxp", False, False),  # K95 PLATINUM
    "1b1c:1b2e": ("nxp", False, False),  # M65 PRO
    "1b1c:1b2f": ("nxp", False, False),  # SABRE N
    "1b1c:1b32": ("nxp", False, False),  # SABRE O2
    "1b1c:1b33": ("nxp", False, False),  # K70 LUX
    "1b1c:1b34": ("nxp", False, False),  # GLAIVE
    "1b1c:1b35": ("nxp", True, False),  # DARK CORE
    "1b1c:1b36": ("nxp", False, False),  # K70 LUX NRGB
    "1b1c:1b37": ("nxp", False, False),  # K65 LUX
    "1b1c:1b38": ("nxp", False, False),  # K70 RFIRE
    "1b1c:1b39": ("nxp", False, False),  # K65 RFIRE
    "1b1c:1b3a": ("nxp", False, False),  # K70 RFIRE NRGB
    "1b1c:1b3c": ("nxp", False, False),  # HARPOON
    "1b1c:1b3d": ("nxp", False, False),  # K55
    "1b1c:1b3e": ("nxp", False, False),  # SCIMITAR PRO
    "1b1c:1b3f": ("nxp", False, False),  # K68 NRGB
    "1b1c:1b40": ("nxp", False, False),  # K63 NRGB
    "1b1c:1b41": ("nxp", False, False),  # K66
    "1b1c:1b44": ("nxp", False, False),  # STRAFE NRGB 2
    "1b1c:1b45": ("nxp", True, False),  # K63 NRGB WL
    "1b1c:1b48": ("nxp", False, False),  # STRAFE MK2
    "1b1c:1b49": ("nxp", False, False),  # K70 MK2
    "1b1c:1b4b": ("nxp", True, False),  # DARK CORE SE
    "1b1c:1b4c": ("bragi", True, False),  # IRONCLAW W U
    "1b1c:1b4f": ("nxp", False, False),  # K68
    "1b1c:1b50": ("nxp", True, True),  # K63 NRGB WL2
    "1b1c:1b51": ("nxp", True, True),  # DARK CORE SE WL
    "1b1c:1b55": ("nxp", False, False),  # K70 MK2LP
    "1b1c:1b5a": ("nxp", False, False),  # M65 RGB ELITE
    "1b1c:1b5c": ("nxp", False, False),  # NIGHTSWORD
    "1b1c:1b5d": ("nxp", False, False),  # IRONCLAW
    "1b1c:1b5e": ("bragi", True, False),  # HARPOON WL U
    "1b1c:1b64": ("nxp", True, True),  # DARK CORE WL
    "1b1c:1b6b": ("nxp", False, False),  # K70 MK2SE
    "1b1c:1b6e": ("bragi", True, False),  # K57 U
    "1b1c:1b70": ("bragi", False, False),  # M55 RGB PRO
    "1b1c:1b73": ("bragi", False, False),  # K70 TKL
    "1b1c:1b74": ("nxp", False, False),  # GLAIVE PRO
    "1b1c:1b75": ("nxp", False, False),  # HARPOON PRO
    "1b1c:1b7c": ("bragi", False, False),  # K100 OPTICAL
    "1b1c:1b7d": ("bragi", False, False),  # K100 MECHANICAL
    "1b1c:1b7e": ("bragi", True, False),  # DARK CORE RGB PRO SE
    "1b1c:1b7f": ("bragi", True, True),  # DARK CORE RGB PRO SE WL
    "1b1c:1b80": ("bragi", True, False),  # DARK CORE RGB PRO
    "1b1c:1b81": ("bragi", True, True),  # DARK CORE RGB PRO WL
    "1b1c:1b83": ("bragi", False, False),  # K60 PRO MONO
    "1b1c:1b89": ("bragi", False, False),  # K95 PLATINUM XT
    "1b1c:1b8b": ("nxp", False, False),  # SCIMITAR ELITE
    "1b1c:1b8c": ("nxp", True, False),  # K63 NRGB WL3
    "1b1c:1b8d": ("bragi", False, False),  # K60 PRO RGB SE
    "1b1c:1b8f": ("nxp", True, True),  # K63 NRGB WL4
    "1b1c:1b93": ("bragi", False, False),  # KATAR PRO
    "1b1c:1ba0": ("bragi", False, False),  # K60 PRO RGB
    "1b1c:1ba1": ("bragi", False, False),  # K55 PRO XT
    "1b1c:1ba4": ("bragi", False, False),  # K55 PRO
    "1b1c:1bac": ("bragi", False, False),  # KATAR PRO XT
    "1b1c:1bad": ("bragi", False, False),  # K60 PRO RGB LP
    "1b1c:1baf": ("bragi", False, False),  # K65 MINI
    "1b1c:1bb3": ("bragi", False, False),  # K70 PRO
    "1b1c:1bb9": ("bragi", False, False),  # K70 TKL CHAMP OPTIC
    "1b1c:1bc5": ("bragi", False, False),  # K100 OPTICAL VARIANT
    "1b1c:1bc7": ("bragi", False, False),  # K60 PRO TKL
    "1b1c:1bd4": ("bragi", False, False),  # K70 PRO OPTIC
    "1b1c:1be3": ("bragi", False, False),  # SCIMITAR ELITE BRAGI
    "1b1c:1bfd": ("bragi", False, False),  # K70 CORE RGB 3
    "1b1c:1bff": ("bragi", False, False),  # K70 CORE RGB 2
    "1b1c:2b0a": ("bragi", False, False),  # K70 CORE RGB
}
# Quantidade de DPIs, DPI máximo, passo dobrado, eixos separados e formato novo.
ASUS = {
    "0b05:1816": (2, 8200, False, False, False),  # ASUS ROG GX860 Buzzard Mouse
    "0b05:1845": (2, 12000, False, False, False),  # ASUS ROG Gladius II
    "0b05:1846": (2, 7200, False, False, False),  # ASUS ROG Pugio
    "0b05:1847": (2, 5000, False, False, False),  # ASUS ROG Strix Impact
    "0b05:1877": (2, 12000, True, False, False),  # ASUS ROG Gladius II Origin
    "0b05:18b4": (2, 7200, False, False, False),  # ASUS ROG Strix Carry
    "0b05:18cd": (2, 12000, True, False, False),  # ASUS ROG Gladius II Origin PNK LTD
    "0b05:18e1": (4, 6200, False, False, False),  # ASUS ROG Strix Impact II
    "0b05:18e3": (4, 16000, True, False, False),  # ASUS ROG Chakram
    "0b05:18e5": (4, 16000, True, False, False),  # ASUS ROG Chakram
    "0b05:1947": (4, 16000, False, False, False),  # ASUS ROG Strix Impact II Wireless
    "0b05:1949": (4, 16000, False, False, False),  # ASUS ROG Strix Impact II Wireless
    "0b05:1958": (4, 16000, True, False, False),  # ASUS ROG Chakram Core
    "0b05:195c": (4, 16000, True, False, False),  # ASUS ROG Keris
    "0b05:195e": (4, 16000, True, False, False),  # ASUS ROG Keris Wireless
    "0b05:1960": (4, 16000, True, False, False),  # ASUS ROG Keris Wireless
    "0b05:1977": (4, 19000, False, False, False),  # ASUS ROG Spatha X
    "0b05:1979": (4, 19000, False, False, False),  # ASUS ROG Spatha X
    "0b05:1a03": (4, 16000, False, False, False),  # ASUS TUF GAMING M4 AIR
    "0b05:1a18": (4, 36000, True, True, False),  # ASUS ROG Chakram X
    "0b05:1a1a": (4, 36000, True, True, False),  # ASUS ROG Chakram X
    "0b05:1a66": (4, 36000, False, False, False),  # ASUS ROG Keris Wireless AimPoint
    "0b05:1a68": (4, 36000, False, False, False),  # ASUS ROG Keris Wireless AimPoint
    "0b05:1a88": (4, 12000, False, False, True),  # ASUS ROG Strix Impact III
    "0b05:1a92": (4, 36000, False, False, False),  # ASUS ROG Harpe Wireless
    "0b05:1a9b": (4, 8000, False, False, False),  # ASUSTeK TUF GAMING M3 GEN II
    "0b05:1c56": (4, 12000, False, True, False),  # ASUS TUF GAMING MINI WL MOUSE MIKU
    "0b05:1c57": (4, 12000, False, True, False),  # ASUS TUF GAMING MINI WL MOUSE MIKU
}
# Versão do protocolo.
STEELSERIES = {
    "1038:1366": 1,  # SteelSeries Kinzu V2 Pro Edition
    "1038:1369": 1,  # SteelSeries Sensei Raw
    "1038:1378": 1,  # SteelSeries Kinzu V2
    "1038:1384": 1,  # SteelSeries Rival
    "1038:1388": 1,  # SteelSeries Kinzu V3
    "1038:1392": 1,  # SteelSeries Rival
    "1038:1394": 1,  # SteelSeries Rival
    "1038:1702": 1,  # SteelSeries Rival 100/105
    "1038:170a": 1,  # SteelSeries Rival 100/105
    "1038:170b": 1,  # SteelSeries Rival 100/105
    "1038:170c": 1,  # SteelSeries Rival 100/105
    "1038:1710": 1,  # SteelSeries Rival
    "1038:1712": 1,  # SteelSeries Rival
    "1038:1714": 1,  # SteelSeries Rival
    "1038:1716": 1,  # SteelSeries Rival
    "1038:1718": 1,  # SteelSeries Rival
    "1038:171a": 1,  # SteelSeries Rival
    "1038:171c": 1,  # SteelSeries Rival
    "1038:1720": 2,  # SteelSeries Rival 310
    "1038:1722": 2,  # SteelSeries Sensei 310
    "1038:1724": 3,  # SteelSeries Rival 600
    "1038:1814": 1,  # SteelSeries Rival 100/105
}
