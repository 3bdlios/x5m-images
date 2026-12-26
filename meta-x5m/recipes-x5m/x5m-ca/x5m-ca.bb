# SPDX-License-Identifier: GPL-2.0-only
# Copyright 2026 FARES3NZI.
SUMMARY = "X5M hardware descrambler for every softcam on S905X5M boxes"
DESCRIPTION = "The SC2 key table (x5m_seckey) and the CA bridge (libx5m-ca-sc2.so) that every \
softcam start script gets (x5m-ca adds it, also to softcams installed later). BISS: the null \
ECM PID filter is accepted (the SC2 demux refuses PID 0x1FFF)."
HOMEPAGE = "https://github.com/3bdlios/x5m-images"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-2.0-only;md5=801f80980d171dd6425610833a22dbe6"
PACKAGE_ARCH = "${MACHINE_ARCH}"
COMPATIBLE_MACHINE = "^x5m$"
PV = "1.1.0"

SRC_URI = "file://src/ca-sc2.c file://x5m-ca"
FILESEXTRAPATHS:prepend := "${THISDIR}/../x5m-base/files:"
SRC_URI += "file://src/copyright.c"
S = "${UNPACKDIR}"

do_compile() {
	${CC} ${CFLAGS} ${LDFLAGS} -shared -fPIC -o libx5m-ca-sc2.so ${S}/src/ca-sc2.c ${S}/src/copyright.c
}

do_install() {
	install -d ${D}${libdir}/x5m/ca ${D}${sysconfdir}/init.d ${D}${sysconfdir}/rcS.d
	install -m 0755 libx5m-ca-sc2.so ${D}${libdir}/x5m/ca/
	install -m 0755 ${S}/x5m-ca ${D}${sysconfdir}/init.d/x5m-ca
	ln -s ../init.d/x5m-ca ${D}${sysconfdir}/rcS.d/S39x5m-ca
}

FILES:${PN} = "${libdir}/x5m/ca ${sysconfdir}"
INSANE_SKIP:${PN} = "ldflags"
DEPENDS = "x5m-kmods"
RDEPENDS:${PN} = "x5m-base kernel-module-x5m-seckey"
