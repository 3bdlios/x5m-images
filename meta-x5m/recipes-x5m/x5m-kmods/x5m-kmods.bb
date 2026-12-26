# SPDX-License-Identifier: GPL-2.0-only
# Copyright 2026 FARES3NZI.
SUMMARY = "X5M kernel drivers: GX1137 tuner, front display, IR power keys, SC2 key table"
DESCRIPTION = "gx1137_x5m (our bridge around the vendor GX1137 core, gx1137-core.o_shipped, unchanged), \
x5m_nim (Enigma2 NIM metadata), x5m_display (front display FD650 / HT1628 / AiP1944) and \
x5m_seckey (key table of the SC2 descrambler, from the Amlogic seckey driver)."
HOMEPAGE = "https://github.com/3bdlios/x5m-images"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-2.0-only;md5=801f80980d171dd6425610833a22dbe6"
COMPATIBLE_MACHINE = "^x5m$"
PV = "1.1.2"

SRC_URI = "file://x5m-drivers/"
S = "${UNPACKDIR}/x5m-drivers"

inherit module

# The vendor GX1137 core is a prebuilt object (gx1137-core.o_shipped). kbuild's SHIPPED rule
# copies it to gx1137-core.o but writes no .cmd file; modpost then stops. Provide the .cmd.
do_compile:prepend() {
	printf 'cmd_%s/gx1137/gx1137-core.o := cp gx1137-core.o_shipped gx1137-core.o\n' "${S}" > ${S}/gx1137/.gx1137-core.o.cmd
}

INSANE_SKIP:${PN} += "already-stripped"
