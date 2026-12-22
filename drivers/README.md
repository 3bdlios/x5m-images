# X5M kernel drivers

Built for the openATV 5.15.196 kernel (oe-alliance-kernels/linux-amlogic 4b441b8979 with the
oe-alliance-core linux-gtx patches of 2026-12-20, gtxcombo_defconfig plus the amlsd options),
with openATV's own GCC 16.2.0. Build tree: /media/user/XCONN/kernel (out-1221), `kmake.sh M=<dir> modules`.

| Folder | Module | What |
|---|---|---|
| display | x5m_display.ko | front display FD650 / HT1628 (X88 Pro X5M), written by FARES3NZI |
| seckey | x5m_seckey.ko | key table for the SC2 descrambler, from the Amlogic seckey driver |
| gx1137 | gx1137_x5m.ko, x5m_nim.ko | GX1137 tuner: our bridge around the vendor core (gx1137-core.o_shipped, unchanged) |

Rebuilt from their public sources in the same tree (code identical to openATV's): autofs4,
ath10k_core, ath10k_sdio (kernel), 8189fs (jwrdegoede/rtl8189ES_linux 13bbdbc750 + openATV's two patches).
