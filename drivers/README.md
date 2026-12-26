# X5M kernel drivers

Linux 5.15.196, built by the recipe `meta-x5m/recipes-x5m/x5m-kmods` (or `kmake.sh`).

| Folder | Module | What |
|---|---|---|
| gx1137 | gx1137_x5m.ko, x5m_nim.ko | GX1137 DVB-S2 tuner: our bridge around the vendor core, and the NIM entry for Enigma2 |
| display | x5m_display.ko | front display FD650 / HT1628 / AiP1944 |
| irwakeup | x5m_ir_wakeup.ko | the infrared power keys that wake the box from deep standby |
| seckey | x5m_seckey.ko | key table of the SC2 descrambler, from the Amlogic seckey driver |

`gx1137/gx1137-core.o_shipped` is the vendor's object, taken unchanged from its aml_media.ko. It is
not in this repository; gx1137_x5m.ko does not build without it.

Rebuilt from their public sources: autofs4, ath10k_core, ath10k_sdio (kernel), 8189fs
(jwrdegoede/rtl8189ES_linux 13bbdbc750 with openATV's two patches), 88x2cs (OE-Alliance recipe).
