# X5M images

OpenATV images for boxes with the Amlogic S905X5M, with the amlx5m boot system and the X5M package feed.

- `feed-8.0.1/`: the opkg feed of the X5M image built from the openATV 8.0.1 sources: Enigma2, plugins,
  libraries, kernel modules and the X5M packages (`/etc/opkg/x5m-feed.conf` of that image). Do not add it to
  images made before 2026-12-25; they use `feed/`.
- `feed/`: the opkg feed of X5M (`src/gz x5m https://raw.githubusercontent.com/3bdlios/x5m-images/main/feed`,
  installed by `amlx5m-boot` as `/etc/opkg/x5m-feed.conf`):
  - `amlx5m-boot`: X5M Boot in Enigma2 (version, update, boot menu), start confirmation, clean shutdown
  - `x5m-base`: video firmware through the TEE, OSD scaling, screenshots, audio route, media disk,
    boot speed, box name; `x5m-guard` keeps these fixes in openATV files after feed updates
  - `x5m-ca`: the SC2 hardware descrambler for every softcam
  - `x5m-drivers`: tuner GX1137, front display (FD650 / HT1628 / AiP1944) with the X5M Front Display
    plugin, Wi-Fi RTL8189FS and QCA9377, autofs4 (for openATV 8.0.1, kernel 5.15.196)
- `json/`: the image list the amlx5m recovery shows under Flash online.
  The images themselves are attached to the GitHub releases of this repository.
- `amlx5m/`: sources of the amlx5m boot system (GPL-3.0-only).
- `packages/`: how the packages are built (`build.sh`, `mkipk.py`, `mkfeed.py`) and their own files.
- `drivers/`: sources of the X5M kernel drivers (see `drivers/README.md`).
- `meta-x5m/`: the OpenEmbedded layer the image is built with: machine, recipes, and every patch to the
  kernel, the media modules, Enigma2 and the tools (see `meta-x5m/README.md`, also for what is missing).
- `x5m-look/`: the look of the X5M plugins. `image/`: files for putting the disk image together.

Vendor files (video firmware, TEE files, the GX1137 core of the vendor's aml_media.ko) are shipped
unchanged; their rights stay with their owners. Copyright 2026 FARES3NZI for the X5M work.

## Fixes

**BISS fix (x5m-ca 1.0.4)** — BISS channels descramble on S905X5M boxes, on the TV and in
streams (browser, VLC). Install on the box (telnet/SSH):

    wget -qO- https://raw.githubusercontent.com/3bdlios/x5m-images/main/fixes/x5m-biss-fix.sh | sh

Boxes with the X5M feed: `opkg update && opkg upgrade x5m-ca`.

**VLC settings for X5M streams** — black screen in VLC on Intel graphics, or on 10-bit
feed channels: video decoded by the CPU, deinterlacing "Yadif 2x". Close VLC, run once, open VLC again.

- Windows: download and double-click
  [vlc-x5m.bat](https://raw.githubusercontent.com/3bdlios/x5m-images/main/fixes/vlc-x5m.bat)
- Linux: `wget -qO- https://raw.githubusercontent.com/3bdlios/x5m-images/main/fixes/vlc-x5m.sh | sh`
- Android / iPhone (VLC app): Settings → Video → Hardware acceleration: Disabled;
  Deinterlace: Yadif 2x (or Off)

**Sound for the SkyBlue422 plugin** (10-bit 4:2:2 feed channels) — its player sends the sound
to a dead output on S905X5M boxes (no sound, and the picture lags). On the box:

    wget -qO- https://raw.githubusercontent.com/3bdlios/x5m-images/main/fixes/x5m-skyblue422-audio.sh | sh
