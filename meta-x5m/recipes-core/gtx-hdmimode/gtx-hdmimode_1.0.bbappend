# SPDX-License-Identifier: MIT
# X5M: a change of the HDMI mode waits for the display. Copyright 2026 FARES3NZI.
FILESEXTRAPATHS:prepend:x5m := "${THISDIR}/gtx-hdmimode-x5m:"
SRC_URI:append:x5m = " file://0001-wait-for-the-display.patch file://0002-colour-that-fits-the-mode.patch"
PR:append:x5m = ".2"
