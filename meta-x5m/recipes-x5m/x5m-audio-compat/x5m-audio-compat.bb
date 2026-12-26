# SPDX-License-Identifier: GPL-2.0-only
# Copyright 2026 FARES3NZI.
SUMMARY = "What audio plugins expect of the box, on X5M"
DESCRIPTION = "The first sound output leads to HDMI, picture delay in RAM (device mapper), and the \
ALSA and GStreamer parts that audio plugins ask for."
HOMEPAGE = "https://github.com/3bdlios/x5m-images"
LICENSE = "GPL-2.0-only"
LIC_FILES_CHKSUM = "file://${COMMON_LICENSE_DIR}/GPL-2.0-only;md5=801f80980d171dd6425610833a22dbe6"
PACKAGE_ARCH = "${MACHINE_ARCH}"
COMPATIBLE_MACHINE = "^x5m$"
PV = "1.1"

SRC_URI = "file://first-audio-out file://83-x5m-audio.rules"
S = "${UNPACKDIR}"

do_install() {
	install -Dm0755 ${S}/first-audio-out ${D}${libdir}/x5m/first-audio-out
	install -Dm0644 ${S}/83-x5m-audio.rules ${D}${sysconfdir}/udev/rules.d/83-x5m-audio.rules
	install -d ${D}${sysconfdir}/modules-load.d
	echo dm-mod > ${D}${sysconfdir}/modules-load.d/x5m-dm.conf
}

FILES:${PN} = "${sysconfdir} ${libdir}/x5m"
DEPENDS = "virtual/kernel"
RDEPENDS:${PN} = "libasound libasound-module-pcm-oss libasound-module-ctl-oss \
	gstreamer1.0-plugins-base-volume kernel-module-dm-mod"
# Plugins depend on the feed name of these two ALSA modules.
RPROVIDES:${PN} = "alsa-plugins"
