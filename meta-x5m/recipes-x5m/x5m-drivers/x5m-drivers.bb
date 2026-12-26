# SPDX-License-Identifier: GPL-2.0-only
# Copyright 2026 FARES3NZI.
SUMMARY = "X5M tuner, front display and Wi-Fi power on S905X5M boxes"
DESCRIPTION = "Start of the GX1137 tuner (x5m-tuner), the front display (x5m-frontpanel) and the \
X5M Front Display plugin of Enigma2."
HOMEPAGE = "https://github.com/3bdlios/x5m-images"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-2.0-only;md5=801f80980d171dd6425610833a22dbe6"
PACKAGE_ARCH = "${MACHINE_ARCH}"
COMPATIBLE_MACHINE = "^x5m$"
PV = "1.2.0"

SRC_URI = "file://82-x5m-wifi.rules file://x5m-tuner file://x5m-frontpanel file://frontpanel.py file://X5MFrontDisplay/"
S = "${UNPACKDIR}"
FD = "${libdir}/enigma2/python/Plugins/SystemPlugins/X5MFrontDisplay"

do_install() {
	install -d ${D}${sysconfdir}/init.d ${D}${sysconfdir}/rcS.d ${D}${libdir}/x5m ${D}${FD}
	install -m 0755 ${S}/x5m-tuner ${S}/x5m-frontpanel ${D}${sysconfdir}/init.d/
	install -Dm0644 ${S}/82-x5m-wifi.rules ${D}${sysconfdir}/udev/rules.d/82-x5m-wifi.rules
	install -m 0755 ${S}/frontpanel.py ${D}${libdir}/x5m/frontpanel.py
	install -m 0644 ${S}/X5MFrontDisplay/* ${D}${FD}/
	ln -s ../init.d/x5m-frontpanel ${D}${sysconfdir}/rcS.d/S50x5m-frontpanel
	ln -s ../init.d/x5m-tuner ${D}${sysconfdir}/rcS.d/S81x5m-tuner
}

FILES:${PN} = "${sysconfdir} ${libdir}/x5m ${FD}"
DEPENDS = "x5m-kmods virtual/kernel"
RDEPENDS:${PN} = "x5m-base python3-core python3-fcntl kernel-module-gx1137-x5m kernel-module-x5m-nim kernel-module-x5m-display kernel-module-x5m-ir-wakeup"
RRECOMMENDS:${PN} = "rtl88x2cs rtl8189fs kernel-module-ath10k-sdio linux-firmware-ath10k-qca9377"
