# amlx5m

Boot system for boxes with the Amlogic S905X5M, for Enigma2 images on a USB stick or SD card.
Copyright 2026 FARES3NZI. GPL-3.0-only (see `COPYING`).

- Boot menu with the systems (slots 1-4) as cards, Android, recovery; English and Arabic.
- Its own display path through KMS (`lib/amlx5m/drm.py`): the menu shows on every output mode,
  4K included, independent of the kernel's framebuffer and of the TV's first mode.
- Teaching any infrared remote key by key; the keymap is shared with Enigma2.
- Recovery: systems, boot menu (shown / hidden, timeout), remote, network (Ethernet),
  language, video firmware, power. Emergency recovery after 3 failed starts, with MENU / OK /
  Esc at the logo, with the file `amlx5m/recovery` or from Enigma2.
- Updates of itself from the X5M feed (`lib/amlx5m/update.py`, `slot/amlx5m-update`): checked
  image, the previous one kept as fallback.
- The internal eMMC (Android) is only read.

## Layout

| Path | What |
|---|---|
| `init` | /init of the initramfs |
| `lib/amlx5m/` | the boot menu and recovery (Python) |
| `share/amlx5m-font.bin` | bitmap font, built by `tools/build-font.sh` |
| `boot/aml_autoscript.txt` | vendor U-Boot script (`tools/mkscript.py` makes aml_autoscript, cfgload, cfgload_env) |
| `slot/` | scripts for the Enigma2 slots: start confirmation, clean shutdown, `amlx5m-update` |
| `tools/` | build tools (initramfs, boot image, font, script) and tests on the box |

## Build

    tools/build-initramfs.sh base-initrd.gz initrd.gz   # base: an openATV amlx4sd initramfs
    tools/mkbootimg.py kernel.gz initrd.gz kernel.img kernel
    tools/mkscript.py boot/aml_autoscript.txt out/

## Credits and licences of other works

- The way to Android's files in `lib/amlx5m/android.py` follows amlx3sd of openATV
  (GPL-3.0-only).
- The kernel and the initramfs userland (busybox, Python, libdrm) come from openATV 8.0.1
  amlx4sd; their sources are openATV's.
- `share/amlx5m-font.bin` holds glyphs of DejaVu Sans (Bitstream Vera licence) and Noto Sans
  Arabic UI (SIL Open Font License 1.1).
