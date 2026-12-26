# SPDX-License-Identifier: GPL-2.0-only
# X5M: the mosaic decoders (four pictures). Copyright 2026 FARES3NZI.
FILESEXTRAPATHS:prepend := "${THISDIR}/gtx-mosaic-x5m:"
SRC_URI:append:x5m = " file://0001-make-proc-stb-vmpeg.patch"
PR:append:x5m = ".1"
