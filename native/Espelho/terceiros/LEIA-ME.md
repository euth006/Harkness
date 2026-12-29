# Código de terceiros do Espelho

| Pasta | Origem | Licença |
|---|---|---|
| `airplay` | AirPlayServer 1.5.0, commit `622f1ab8f6883043eb1a70bb4931184be25e5908` | MIT, em `airplay/LICENSE-MIT.txt`; `playfair` é GPL-3 |
| `ffmpeg` | Cabeçalhos públicos do FFmpeg 9.1; as DLLs vêm com o scrcpy | LGPL 2.1, em `ffmpeg/COPYING.LGPLv2.1` |

O iPhone simulado de `testes/emissor` também vem do AirPlayServer 1.5.0 (MIT) e não vai no aplicativo.

Mudanças do Harkness em `airplay`:
- `dnssd.c` e `dnssd.h` saíram: o anúncio na rede é o nosso `anuncio.cpp`.
- `raop_rtp_mirror.c` calcula o atraso pelo relógio do iPhone e informa por qual endereço o vídeo chegou; `netutils_ack_at_once()` confirma cada pacote na hora.
- `raop_set_display_fps()` define os FPS anunciados ao iPhone.

Mudanças em `ffmpeg`: `avconfig.h` e os arquivos `.def` foram escritos para usar as DLLs do scrcpy.
