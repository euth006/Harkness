# Protocolo do M719 e do ATK N9 PRO

Anotações que deram origem à leitura de bateria do Harkness, reunidas em 18/12/2026. A comunicação é derivada do OpenMouse, licenciado sob AGPL-3.0. Não inventar comando: o que não estiver nas fontes abaixo não deve ser enviado ao aparelho.

## Aparelhos

| VID:PID | Aparelho | Observação |
| --- | --- | --- |
| 25a7:fa7e | Redragon M719RGB-PRO, receptor 2,4 GHz | Chip Compx/Areson |
| 25a7:fab0 | Redragon M719RGB-PRO no cabo | Mesmo protocolo |
| 373b:11cb | ATK N9 PRO, receptor | Fora do catálogo do OpenMouse |
| 25a7:fa70 | Receptor Compx do teclado | Só listado, sem driver |

## Fontes

- Redragon — [mouse-protocol](https://github.com/OpenMouse-Project/mouse-protocol), `src/redragon/m719-pro.ts` (codec) e `src/drivers/redragon/m719-pro-hid.ts` (abertura dos canais, handshake e notificações).
- ATK — `src/atk/index.ts`, `src/drivers/atk/hid.ts`, `src/drivers/atk/products.ts`, `src/endgame-gear/wireless.ts` e `docs/atk-testing.md`, no mesmo repositório.

## Redragon M719

- Comandos: feature report 0x08, 16 bytes, no canal `usage_page` 0xff02.
- Respostas e notificações: input report 0x09, no canal 0xff01. No Windows esse canal aparece com `usage` 0x0000: filtrar só por `usage_page`. Cada coleção HID tem um caminho separado.
- Soma de verificação: (report id + soma dos 16 bytes) & 0xff == 0x55.

Vetores conferidos byte a byte com o código original:

```
GetBattery               04 00 00 00 00 00 00 00 00 00 00 00 00 00 00 49
Handshake(17 2a 3d 50)   01 00 00 00 04 17 2a 3d 50 00 00 00 00 00 00 7a
  resposta esperada      (70, 145, 7, 87)
GetConnectStatus         03 00 ... 00 4a
TellDriverStatus(1)      02 00 00 00 01 01 00 ... 00 49
Bateria 70%, carregando  04 00 00 00 02 07 01 00 00 00 00 00 00 00 00 3e
```

Notificações reais capturadas no receptor, com o report id na frente:

```
09 0a 00 00 00 0a 01 04 e2 00 00 00 00 00 00 00 51   estágio de DPI 5 (contando de 1)
09 0a 00 00 00 0a 01 03 e2 00 00 00 00 00 00 00 52   estágio de DPI 4
```

Versão do firmware: em 22/12/2026, os comandos de leitura 0x12 (mouse) e 0x1d (receptor), usados pelo OpenMouse em outros modelos Compx, foram recusados pelo M719 no receptor. O byte 1 da resposta volta como 01:

```
09 12 01 00 ... 00 39
09 1d 01 00 ... 00 2e
```

O app mostra no lugar a versão que o receptor declara no descritor USB (3.31), sem chamá-la de firmware do mouse.

## ATK N9 PRO

- Quadros de 16 bytes no report 0x08, enviados como output report e respondidos como input report (não é feature report), na coleção 0xff02/0x0002, interface 3.
- Bateria: comando 0x04. Dados a partir do byte 5: percentual, carregando, mV alto, mV baixo.
- Não decodificar nem gravar DPI sem conhecer o sensor: a codificação muda por sensor e um palpite mostra valores errados.

## Cuidados

- Aparelho sem fio dormindo não responde. O estado é desconhecido, nunca "descarregando".
- Limite de cerca de 1 s por comando e um acesso por vez a cada aparelho.
- Gravação sempre com leitura de volta para confirmar.
