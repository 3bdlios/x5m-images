# SPDX-License-Identifier: GPL-3.0-only
# X5M fixes in Enigma2. Copyright 2026 FARES3NZI.
FILESEXTRAPATHS:prepend:x5m := "${THISDIR}/enigma2:"
# GE2D: the 32-bit framebuffer address stays unsigned (hardware blits of the OSD).
SRC_URI:append:x5m = " file://0020-x5m-ge2d-fb-unsigned-address.patch"
# The TV button and MultiBoot know the box as x5m.
SRC_URI:append:x5m = " file://0021-x5m-box-name.patch"
# Winding with pictures in recordings and timeshift, no hang on a pause right after a resume,
# timeshift starts at its own buffer, the picture runs on while a plugin plays its own sound,
# and the second picture (PiP) runs evenly. Transparent pictures without a box behind them, no
# HLG on SDR channels, no picture of a stopped channel, and smooth icons in every size.
SRC_URI:append:x5m = " file://0022-gtx-wind-with-key-pictures.patch \
	file://0023-filepush-pause-after-resume.patch \
	file://0024-timeshift-start-of-a-new-buffer.patch \
	file://0025-gtx-keep-pcr-without-tv-sound.patch \
	file://0026-gpixmap-blend-rows.patch \
	file://0027-gtx-pip-clock.patch \
	file://0028-x5m-specifications.patch \
	file://0029-gtx-ge2d-blend-background.patch \
	file://0030-x5m-hdmi-config-is-no-hdr-setting.patch \
	file://0031-servicedvb-release-the-decoder-at-stop.patch \
	file://0032-gpixmap-filter-scaled-pictures.patch"
# The boot disk is locked in the storage manager, the wizards and the slot managers.
SRC_URI:append:x5m = " file://0033-boot-disk-is-never-formatted.patch"
# Zap mode (black or hold screen) and the HDR type of the HDMI output.
SRC_URI:append:x5m = " file://0034-x5m-zap-mode-hdr-type.patch"
# A 2160p channel as the second picture keeps its shape.
SRC_URI:append:x5m = " file://0035-x5m-pip-2160p-size.patch"
# MPEG2 channels that send the two fields of a picture apart stuttered or stayed black.
SRC_URI:append:x5m = " file://0036-gtx-pair-the-fields-of-a-picture.patch"
# Updates of the image 2026-12-25: the same Enigma2 revision, a higher package release.
SRCREV:x5m = "df8a8b15c09b0af5dfd235a39ffd49446e0677ef"
PR:append:x5m = ".4"
# Start script: no sync, it held the start. The kernel scales the OSD (0103), and streams and
# recordings share the PIDs of the live channel there (0100): no X5M library in Enigma2.
do_install:append:x5m() {
	sed -i -e '/^sync$/d' ${D}${bindir}/enigma2.sh
}

# The commit logs of the sources are no part of the X5M system (they name other machines).
do_install:append:x5m() {
	rm -f ${D}${sysconfdir}/e2-git.log ${D}${sysconfdir}/oe-git.log
}
