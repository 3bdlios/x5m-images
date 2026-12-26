# meta-x5m

The OpenEmbedded layer of the X5M image: openATV 8.0.1 for boxes with the Amlogic S905X5M (S7D).
Copyright 2026 FARES3NZI for the X5M work; each file names its licence, patches follow the licence of
the project they change.

It sits on the OE-Alliance build environment, branch 6.0, commit `0bbf162f` (21 December 2026) with
oe-alliance-core `d3c15d5d`, and is linked as `meta-oe-alliance/meta-brands/meta-x5m`. One file of
that tree is changed for build hosts whose /bin/sh is dash: `../image/oe-alliance-enigma-info-posix-sh.patch`.

    make MACHINE=x5m DISTRO=openatv BBLAYERS="... meta-amlogic meta-x5m" init
    bitbake oea-enigma2-image

The revisions of the kernel, the media modules, Enigma2 and some plugins are pinned at the end of
`conf/machine/x5m.conf`. The links in `recipes-x5m/*/files` lead to `amlx5m/`, `drivers/` and
`x5m-look/` of this repository: keep the folders together.

## Not in this repository

Files that are not ours to publish as source; the recipes need them in the place named:

| File | Where it belongs | What it is |
|---|---|---|
| `gx1137-core.o_shipped` | `drivers/gx1137/` | GX1137 demodulator core, taken unchanged from the vendor's aml_media.ko |
| video firmware, TEE application, supplicant, loader (6 files) | `recipes-x5m/x5m-video-firmware/files/` | Amlogic / OP-TEE, as shipped for the S905X5M |
| `libx5m-record-route.so` | `recipes-x5m/x5m-base/files/prebuilt/` | built library of ours; its exact source is still to be matched |

Still to come, so the layer does not build as it is: `0021-x5m-box-name.patch` (Enigma2),
the bbappends of oe-alliance-branding and oe-alliance-remote, and the image assembler `mkimage-src.py`.
